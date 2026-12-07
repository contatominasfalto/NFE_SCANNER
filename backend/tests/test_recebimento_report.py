import unittest
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import event

from metas_fixture import create_fixture, model_module, models


class RecebimentoReportTests(unittest.TestCase):
    def setUp(self):
        self.app, self.engine, self.sessions = create_fixture()
        models.NotaFiscal.__table__.create(self.engine, checkfirst=True)
        self.client = TestClient(self.app, raise_server_exceptions=False)
        self.headers = {"X-Test-User": "admin"}
        self.path = "/metas/recebimento/acompanhamento/"
        self.day = {"referencia_em": "2026-11-28T12:00:00-03:00"}
        self.sequence = 0

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def note(self, product="AREIA 1 DE BRUCUTU", local="CDMA", kg=1000, bip="2026-11-28T12:00:00", emission=None, error=False, number=None):
        self.sequence += 1
        with self.sessions() as db:
            db.add(models.NotaFiscal(
                numero_nf=number or str(self.sequence), produto=product, local=local,
                quantidade=kg, data_cadastro=datetime.fromisoformat(bip),
                data_emissao=datetime.fromisoformat(emission or bip), erro_salvamento=error,
            ))
            db.commit()

    def goals(self, year=2026, month=11, **values):
        # Uma meta isolada no dia da referencia; demais dias sem planejamento.
        rows = [{"data": date(year, month, day).isoformat(), **(values if day == 28 else {})} for day in range(1, monthrange(year, month)[1] + 1)]
        response = self.client.post("/metas/recebimento/", json={"ano": year, "mes": month, "dias": rows}, headers=self.headers)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def report(self, params=None):
        response = self.client.get(self.path, params=params or self.day, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers.get("Cache-Control"), "no-store")
        result = response.json()
        for key in ("total_pendente_dia", "total_excedente_dia"):
            if result[key] is not None:
                self.assertGreaterEqual(Decimal(result[key]), 0)
        return result

    def test_preview_has_three_groups_in_order_and_kg_are_converted_once(self):
        self.note(kg=1500)
        self.note(product="AREIA 2 DE BRUCUTU", kg=2500)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=3500)
        report = self.report()
        self.assertEqual([item["grupo"] for item in report["previa"]], ["a1br", "a2br", "a2br_pru"])
        self.assertEqual([Decimal(item["toneladas"]) for item in report["previa"]], [Decimal("1.500"), Decimal("2.500"), Decimal("3.500")])
        self.assertEqual([item["notas"] for item in report["previa"]], [1, 1, 1])

    def test_daily_total_matches_three_notes_from_cdma_and_pru(self):
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=35930)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=35010)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=35170)
        self.note(kg=900000, bip="2026-11-27T23:59:59")
        self.note(kg=900000, bip="2026-11-28T12:00:00.000001")
        total = self.report()["total_dia"]
        self.assertEqual(total["notas"], 3)
        self.assertEqual(Decimal(total["toneladas"]), Decimal("106.110"))

    def test_daily_total_includes_other_products_but_excludes_errors_and_invalid_weights(self):
        self.note(kg=1000)
        self.note(product="BRITA", kg=2500)
        self.note(product="AREIA 2 DE BRUCUTU", local=None, kg=500)
        self.note(product="BRITA", kg=None)
        self.note(kg=-200)
        self.note(error=True, kg=100000)
        self.note(number="ERRO", kg=100000)
        self.note(product="ERRO", kg=100000)
        total = self.report()["total_dia"]
        self.assertEqual(total["notas"], 5)
        self.assertEqual(Decimal(total["toneladas"]), Decimal("4.000"))

    def test_daily_total_preserves_fractional_kg_in_all_groups(self):
        self.note(kg=1000.25)
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=1000.25)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=1000.25)
        result = self.report()
        self.assertEqual(Decimal(result["total_dia"]["toneladas"]), Decimal("3.00075"))
        self.assertEqual(sum(Decimal(r["toneladas"]) for r in result["previa"]), Decimal("3.00075"))

    def test_daily_total_is_zero_without_notes(self):
        total = self.report()["total_dia"]
        self.assertEqual(total["notas"], 0)
        self.assertEqual(Decimal(total["toneladas"]), Decimal("0.000"))

    def test_goal_card_includes_daily_actual_balance_and_total_without_double_counting_pru(self):
        self.goals(meta_a1br="10", meta_a2br="20")
        self.note(kg=4000)
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=2500)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=4500)
        self.note(kg=999000, bip="2026-11-27T12:00:00")
        result = self.report()
        first, second = result["metas_periodo"]
        self.assertEqual(Decimal(first["realizado_ton"]), Decimal("4.000"))
        self.assertEqual(Decimal(first["saldo_ton"]), Decimal("-6.000"))
        self.assertEqual(Decimal(second["realizado_ton"]), Decimal("7.000"))
        self.assertEqual(Decimal(second["saldo_ton"]), Decimal("-13.000"))
        self.assertEqual(Decimal(result["total_meta_dia"]), Decimal("30.000"))

    def test_goal_card_uses_adjustment_and_signed_balance_including_zero(self):
        self.goals(meta_a1br="100", meta_a2br="200", ajuste_a1br="5", ajuste_a2br="0")
        self.note(kg=7000)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=1000)
        result = self.report()
        self.assertEqual(Decimal(result["total_meta_dia"]), Decimal("5.000"))
        self.assertEqual([Decimal(item["saldo_ton"]) for item in result["metas_periodo"]],
                         [Decimal("2.000"), Decimal("1.000")])

    def test_goal_card_missing_goals_keep_actual_but_balance_and_total_unknown(self):
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=3500)
        result = self.report()
        self.assertIsNone(result["total_meta_dia"])
        self.assertTrue(all(item["saldo_ton"] is None for item in result["metas_periodo"]))
        self.assertEqual(Decimal(result["metas_periodo"][1]["realizado_ton"]), Decimal("3.500"))
        self.goals(meta_a1br="0")
        result = self.report()
        self.assertEqual(Decimal(result["total_meta_dia"]), Decimal("0.000"))
        self.assertIsNone(result["metas_periodo"][1]["saldo_ton"])

    def test_goal_card_zero_balance_when_goal_is_achieved(self):
        self.goals(meta_a1br="1.250", meta_a2br="2.750")
        self.note(kg=1250)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=2750)
        result = self.report()
        self.assertEqual(Decimal(result["total_meta_dia"]), Decimal("4.000"))
        self.assertTrue(all(Decimal(item["saldo_ton"]) == 0 for item in result["metas_periodo"]))

    def test_product_normalization_ignores_location_without_matching_other_materials(self):
        self.note(product=" areia  1 - de brucutu ", local=" cdma ")
        self.note(product="AREIA 10 DE BRUCUTU")
        self.note(product="AREIA 1 DE BRUCUTU", local="PRU")
        self.note(product="BRITA")
        self.note(product="AREIA 1 DE BRUCUTU; OUTRO PRODUTO")
        report = self.report()
        self.assertEqual(report["previa"][0]["notas"], 2)
        self.assertEqual(report["notas_nao_classificadas"], 3)

    def test_a2br_separates_sectors_without_duplicating_notes_or_the_goal(self):
        self.goals(meta_a2br="10")
        self.note(product="AREIA 2 DE BRUCUTU", local=" cdma ", kg=2500)
        self.note(product="AREIA 2 DE BRUCUTU", local="pru", kg=3500)
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=1000)
        for location in [None, "OUTRO"]:
            self.note(product="AREIA 2 DE BRUCUTU", local=location, kg=999000)
        result = self.report()
        self.assertEqual([row["notas"] for row in result["previa"]], [0, 2, 1])
        self.assertEqual([Decimal(row["toneladas"]) for row in result["previa"]],
                         [Decimal("0"), Decimal("3.500"), Decimal("3.500")])
        self.assertEqual(result["notas_nao_classificadas"], 2)
        monthly = result["meses"][0]["unidades"][1]
        self.assertEqual(monthly["notas"], 3)
        self.assertEqual(Decimal(monthly["realizado_ton"]), Decimal("7"))
        self.assertEqual(Decimal(monthly["meta"]["toneladas"]), Decimal("10"))
        self.assertEqual(Decimal(monthly["percentual"]), Decimal("70"))
        self.assertEqual(Decimal(monthly["faltam_ton"]), Decimal("3"))

    def test_pru_decimal_weights_are_summed_before_comparing_with_goal(self):
        self.goals(meta_a2br="2.001")
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=1000.5)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=1000.5)
        monthly = self.report()["meses"][0]["unidades"][1]
        self.assertEqual(Decimal(monthly["realizado_ton"]), Decimal("2.001"))
        self.assertEqual(Decimal(monthly["percentual"]), Decimal("100"))
        self.assertEqual(Decimal(monthly["faltam_ton"]), 0)

    def test_a1br_keeps_all_locations_and_a2br_requires_cdma_or_pru(self):
        self.note(local=None)
        self.note(local="OUTRO")
        self.note(product="AREIA 2 DE BRUCUTU", local="")
        result = self.report()
        self.assertEqual([row["notas"] for row in result["previa"]], [2, 0, 0])
        self.assertEqual(result["notas_nao_classificadas"], 1)

    def test_error_notes_are_excluded_and_invalid_weight_keeps_only_note_count(self):
        self.note(error=True)
        self.note(number="ERRO")
        self.note(product="ERRO")
        self.note(kg=1000)
        for weight in [None, -100, float("inf"), float("nan")]:
            self.note(kg=weight)
        result = self.report()
        self.assertEqual(result["previa"][0]["notas"], 5)
        self.assertEqual(Decimal(result["previa"][0]["toneladas"]), Decimal("1"))
        self.assertEqual(result["notas_sem_peso_valido"], 4)
        self.assertEqual(result["notas_nao_classificadas"], 0)

    def test_adjustment_overrides_original_and_zero_is_not_treated_as_blank(self):
        self.goals(meta_a1br="10", meta_a2br="20")
        with self.sessions() as db:
            day = db.query(model_module.MetaDia).filter_by(data=date(2026, 11, 28)).one()
            day.ajuste_a1br = Decimal("12.125")
            day.ajuste_a2br = Decimal("0")
            db.commit()
        result = self.report()
        self.assertEqual(Decimal(result["metas_periodo"][0]["toneladas"]), Decimal("12.125"))
        self.assertEqual(Decimal(result["metas_periodo"][1]["toneladas"]), Decimal("0"))
        self.assertEqual(result["metas_periodo"][0]["dias_com_ajuste"], 1)
        monthly = result["meses"][0]["unidades"]
        self.assertEqual(Decimal(monthly[0]["meta"]["toneladas"]), Decimal("10"))
        self.assertEqual(Decimal(monthly[1]["meta"]["toneladas"]), Decimal("20"))

    def test_original_is_used_when_adjustment_is_blank(self):
        self.goals(meta_a1br="4.250", meta_a2br="3.125")
        targets = self.report()["metas_periodo"]
        self.assertEqual(Decimal(targets[0]["toneladas"]), Decimal("4.250"))
        self.assertEqual(targets[0]["dias_com_ajuste"], 0)

    def test_absent_goal_is_distinct_from_zero_and_does_not_create_percentage(self):
        self.note()
        result = self.report()
        self.assertIsNone(result["metas_periodo"][0]["toneladas"])
        item = result["meses"][0]["unidades"][0]
        self.assertIsNone(item["percentual"])
        self.assertIsNone(item["faltam_ton"])
        self.assertEqual(item["meta"]["dias_sem_meta"], 30)
        self.goals(meta_a1br="0")
        item = self.report()["meses"][0]["unidades"][0]
        self.assertEqual(Decimal(item["meta"]["toneladas"]), Decimal("0"))
        self.assertIsNone(item["percentual"])

    def test_negative_adjustment_is_daily_only_and_does_not_change_monthly_goal(self):
        self.goals(meta_a1br="10", ajuste_a1br="-1")
        item = self.report()["meses"][0]["unidades"][0]
        self.assertEqual(item["meta"]["dias_meta_negativa"], 0)
        self.assertEqual(Decimal(item["meta"]["toneladas"]), Decimal("10"))
        self.assertEqual(Decimal(item["percentual"]), 0)
        self.assertEqual(Decimal(item["excedente_ton"]), 0)
        self.assertEqual(Decimal(self.report()["metas_periodo"][0]["toneladas"]), -1)

    def test_all_notes_are_aggregated_without_ui_pagination_limit(self):
        with self.sessions() as db:
            db.add_all([models.NotaFiscal(numero_nf=str(i), produto="AREIA 2 DE BRUCUTU", local="CDMA", quantidade=1000, data_cadastro=datetime(2026, 11, 28), data_emissao=datetime(2026, 11, 28)) for i in range(725)])
            db.commit()
        result = self.report()
        self.assertEqual(result["previa"][1]["notas"], 725)
        self.assertEqual(Decimal(result["previa"][1]["toneladas"]), Decimal("725"))
        self.assertEqual(result["total_dia"]["notas"], 725)
        self.assertEqual(Decimal(result["total_dia"]["toneladas"]), Decimal("725"))

    def test_percentage_can_exceed_100_and_excess_does_not_show_negative_remaining(self):
        self.goals(meta_a1br="0")
        with self.sessions() as db:
            day = db.query(model_module.MetaDia).filter_by(data=date(2026, 11, 28)).one()
            day.meta_a1br = Decimal("1")
            db.commit()
        self.note(kg=2000)
        item = self.report()["meses"][0]["unidades"][0]
        self.assertEqual(Decimal(item["percentual"]), Decimal("200"))
        self.assertEqual(Decimal(item["excedente_ton"]), Decimal("1"))
        self.assertEqual(Decimal(item["faltam_ton"]), Decimal("0"))

    def test_half_goal_shows_50_percent_and_remaining_weight(self):
        self.goals(meta_a1br="4")
        self.note(kg=2000)
        item = self.report()["meses"][0]["unidades"][0]
        self.assertEqual(Decimal(item["percentual"]), Decimal("50.00"))
        self.assertEqual(Decimal(item["faltam_ton"]), Decimal("2.000"))

    def test_goal_is_always_tonnes_without_automatic_scale_inference(self):
        self.goals(meta_a1br="1000")
        self.note(kg=1000)
        item = self.report()["meses"][0]["unidades"][0]
        self.assertEqual(Decimal(item["percentual"]), Decimal("0.10"))
        self.assertEqual(Decimal(item["faltam_ton"]), Decimal("999.000"))

    def test_decimal_precision_is_preserved_after_aggregation(self):
        self.note(kg=1000.25)
        self.note(kg=1000.25)
        self.assertEqual(Decimal(self.report()["previa"][0]["toneladas"]), Decimal("2.0005"))

    def test_report_permission_is_independent_of_metas_for_all_profiles(self):
        self.assertEqual(self.client.get(self.path, params=self.day).status_code, 401)
        for role in ["admin", "user", "viewer"]:
            with self.subTest(role=role):
                self.assertEqual(self.client.get(self.path, params=self.day, headers={"X-Test-User": role}).status_code, 200)
                self.assertEqual(self.client.get(self.path, params=self.day, headers={"X-Test-User": role, "X-Test-Metas": "false"}).status_code, 200)
                self.assertEqual(self.client.get(self.path, params=self.day, headers={"X-Test-User": role, "X-Test-WhatsApp": "false"}).status_code, 403)

    def test_click_cutoff_is_inclusive_and_emission_is_ignored(self):
        for stamp in ["2026-11-27T23:59:59", "2026-11-28T00:00:00", "2026-11-28T12:00:00", "2026-11-28T12:00:00.000001", "2026-11-29T00:00:00"]:
            self.note(bip=stamp, emission="2026-10-01T00:00:00")
        result = self.report()
        self.assertEqual(result["previa"][0]["notas"], 2)
        self.assertEqual(result["referencia"], "bip")
        self.assertEqual(result["gerado_em"], self.day["referencia_em"])

    def test_timezone_changes_day_at_sao_paulo_midnight(self):
        self.note(bip="2026-11-27T23:59:00")
        self.note(bip="2026-11-28T00:00:00")
        result = self.report({"referencia_em": "2026-11-28T02:59:30Z"})
        self.assertEqual(result["meses"][0]["realizado_inicio"], "2026-11-01")
        self.assertEqual(result["previa"][0]["notas"], 1)

    def test_manual_dates_and_naive_timestamps_are_rejected(self):
        for params in [{"bip_inicio":"2026-11-28"}, {"emissao_inicio":"2026-11-28"},
                       {"referencia_em":"2026-11-28T12:00:00"}, {"referencia_em":"invalido"}]:
            self.assertEqual(self.client.get(self.path, params=params, headers=self.headers).status_code,422)

    def test_default_reference_uses_current_sao_paulo_day(self):
        result = self.client.get(self.path,headers=self.headers)
        self.assertEqual(result.status_code,200)
        stamp=datetime.fromisoformat(result.json()["gerado_em"])
        self.assertIsNotNone(stamp.tzinfo)
        self.assertEqual(result.json()["meses"][0]["realizado_inicio"], stamp.date().replace(day=1).isoformat())

    def test_monthly_includes_previous_days_while_daily_remains_separate(self):
        self.goals(meta_a1br="1.250",meta_a2br="2.750")
        self.note(kg=1250)
        self.note(product="AREIA 2 DE BRUCUTU",local="PRU",kg=2750)
        self.note(kg=9000,bip="2026-11-27T12:00:00")
        for item in self.report()["meses"][0]["unidades"]:
            self.assertEqual(Decimal(item["realizado_ton"]), Decimal("10.250") if item["unidade"] == "A1BR" else Decimal("2.750"))
            self.assertEqual(Decimal(item["faltam_ton"]),0)
            self.assertEqual(item["meta"]["dias_informados"],1)

    def test_comparison_total_uses_weighted_percentage(self):
        self.goals(meta_a1br="10", meta_a2br="90")
        self.note(kg=5000)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=9000)
        total = self.report()["meses"][0]["total"]
        self.assertEqual(Decimal(total["realizado_ton"]), 14)
        self.assertEqual(Decimal(total["meta_ton"]), 100)
        self.assertEqual(Decimal(total["saldo_ton"]), -86)
        self.assertEqual(Decimal(total["percentual"]), 14)

    def test_comparison_reconciles_fractional_kg_without_rounding_loss(self):
        self.goals(meta_a1br="1.001", meta_a2br="1.000")
        self.note(kg=1000.25)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=1000.5)
        result = self.report()
        total = result["meses"][0]["total"]
        self.assertEqual(Decimal(total["realizado_ton"]), Decimal("2.00075"))
        self.assertEqual(Decimal(total["saldo_ton"]), Decimal("-0.00025"))
        self.assertEqual(total["realizado_ton"], result["total_dia"]["toneladas"])
        self.assertEqual(sum(Decimal(i["saldo_ton"]) for i in result["metas_periodo"]), Decimal(total["saldo_ton"]))

    def test_missing_total_goal_has_no_percentage_or_balance(self):
        total = self.report()["meses"][0]["total"]
        self.assertIsNone(total["meta_ton"])
        self.assertIsNone(total["saldo_ton"])
        self.assertIsNone(total["percentual"])
        self.goals(meta_a1br="0", meta_a2br=None)
        total = self.report()["meses"][0]["total"]
        self.assertEqual(Decimal(total["meta_ton"]), 0)
        self.assertEqual(total["metas_sem_meta"], 1)
        self.assertIsNone(total["saldo_ton"])
        self.assertIsNone(total["percentual"])

    def test_december_month_includes_yesterday_but_not_previous_month_or_future(self):
        for product, local, kg, stamp in [
            ("AREIA 2 DE BRUCUTU", "CDMA", 35930, "2026-12-01T10:00:00"),
            ("AREIA 2 DE BRUCUTU", "PRU", 35010, "2026-12-01T11:00:00"),
            ("AREIA 2 DE BRUCUTU", "PRU", 35170, "2026-12-01T12:00:00"),
            ("AREIA 1 DE BRUCUTU", "CDMA", 1000.25, "2026-12-02T12:00:00"),
            ("AREIA 1 DE BRUCUTU", "CDMA", 9000, "2026-11-30T23:59:59"),
            ("AREIA 1 DE BRUCUTU", "CDMA", 9000, "2026-12-02T12:00:00.000001"),
            ("AREIA 1 DE BRUCUTU", "CDMA", 9000, "2026-12-03T00:00:00"),
        ]:
            self.note(product=product, local=local, kg=kg, bip=stamp, emission="2026-10-01T00:00:00")
        result = self.report({"referencia_em": "2026-12-02T15:00:00Z"})
        self.assertEqual(result["total_dia"]["notas"], 1)
        self.assertEqual(Decimal(result["total_dia"]["toneladas"]), Decimal("1.00025"))
        month = result["meses"][0]
        self.assertEqual(month["realizado_inicio"], "2026-12-01")
        self.assertEqual(month["realizado_fim"], "2026-12-02")
        self.assertEqual(month["total"]["notas"], 4)
        self.assertEqual(Decimal(month["total"]["realizado_ton"]), Decimal("107.11025"))
        self.assertEqual(Decimal(month["unidades"][1]["realizado_ton"]), Decimal("106.110"))

    def test_monthly_goal_sums_complete_month_original_columns_ignoring_adjustments(self):
        self.goals(meta_a1br="5", meta_a2br="10")
        with self.sessions() as db:
            for day in db.query(model_module.MetaDia).all():
                if day.data.day == 1:
                    day.meta_a1br, day.ajuste_a1br = Decimal("99"), Decimal("2")
                    day.meta_a2br, day.ajuste_a2br = Decimal("99"), Decimal("0")
                if day.data.day == 30:
                    day.meta_a1br, day.meta_a2br = Decimal("3"), Decimal("4")
            db.commit()
        self.note(kg=5000)
        result = self.report()
        self.assertEqual(Decimal(result["total_meta_dia"]), 15)
        self.assertEqual(Decimal(result["meses"][0]["total"]["meta_ton"]), 220)
        self.assertEqual(Decimal(result["meses"][0]["total"]["saldo_ton"]), -215)
        self.assertEqual(Decimal(result["meses"][0]["total"]["percentual"]), Decimal("2.27"))
        a1, a2 = result["meses"][0]["unidades"]
        self.assertEqual(Decimal(a1["meta"]["toneladas"]), 107)
        self.assertEqual(Decimal(a2["meta"]["toneladas"]), 113)
        self.assertEqual(a1["meta"]["dias_sem_meta"], 27)
        self.assertEqual(a2["meta"]["dias_com_ajuste"], 0)

    def test_monthly_percentages_and_remaining_use_original_goals_daily_uses_adjusted(self):
        self.goals(meta_a1br="100", meta_a2br="200", ajuste_a1br="5", ajuste_a2br="30")
        self.note(kg=20000)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=10000)
        report = self.report()
        a1, a2 = report["meses"][0]["unidades"]
        self.assertEqual(Decimal(a1["percentual"]), 20)
        self.assertEqual(Decimal(a2["percentual"]), 5)
        self.assertEqual(Decimal(a1["faltam_ton"]), 80)
        self.assertEqual(Decimal(a2["faltam_ton"]), 190)
        self.assertEqual(Decimal(report["meses"][0]["total"]["meta_ton"]), 300)
        self.assertEqual(Decimal(report["meses"][0]["total"]["percentual"]), 10)
        self.assertEqual([Decimal(i["pendente_ton"]) for i in report["metas_periodo"]], [-15, 20])

    def test_monthly_does_not_fall_back_to_adjustment_when_original_is_missing(self):
        self.goals(meta_a1br=None, ajuste_a1br="5", meta_a2br="0", ajuste_a2br="100")
        self.note(kg=1000)
        report = self.report()
        a1, a2 = report["meses"][0]["unidades"]
        self.assertIsNone(a1["meta"]["toneladas"])
        self.assertIsNone(a1["percentual"])
        self.assertEqual(Decimal(a2["meta"]["toneladas"]), 0)
        self.assertIsNone(a2["percentual"])
        self.assertEqual(Decimal(report["metas_periodo"][0]["pendente_ton"]), 4)

    def test_monthly_rollover_uses_local_sao_paulo_month(self):
        self.note(kg=2000, bip="2026-11-30T23:59:00")
        self.note(kg=3000, bip="2026-12-01T00:00:00")
        before = self.report({"referencia_em": "2026-12-01T02:59:30Z"})
        after = self.report({"referencia_em": "2026-12-01T03:00:00Z"})
        self.assertEqual(before["meses"][0]["realizado_inicio"], "2026-11-01")
        self.assertEqual(Decimal(before["meses"][0]["total"]["realizado_ton"]), 2)
        self.assertEqual(after["meses"][0]["realizado_inicio"], "2026-12-01")
        self.assertEqual(Decimal(after["meses"][0]["total"]["realizado_ton"]), 3)

    def test_pending_day_is_goal_minus_realized_in_tonnes_and_a2br_combines_sectors(self):
        self.goals(meta_a1br="80", meta_a2br="80")
        self.note(kg=80000)
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=34190)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=35990)
        self.note(kg=9000, bip="2026-11-27T12:00:00")
        result = self.report()
        self.assertEqual([Decimal(i["pendente_ton"]) for i in result["metas_periodo"]], [Decimal("0"), Decimal("9.820")])
        self.assertEqual(Decimal(result["total_pendente_dia"]), Decimal("9.820"))
        self.assertEqual(Decimal(result["total_meta_dia"]), 160)
        self.assertEqual(Decimal(result["meses"][0]["total"]["realizado_ton"]), Decimal("159.180"))

    def test_pending_day_respects_adjustment_zero_missing_and_positive_balance(self):
        self.goals(meta_a1br="100", ajuste_a1br="0", meta_a2br=None)
        self.note(kg=1000.25)
        result = self.report()
        self.assertEqual(Decimal(result["metas_periodo"][0]["pendente_ton"]), Decimal("-1.00025"))
        self.assertIsNone(result["metas_periodo"][1]["pendente_ton"])
        self.assertEqual(Decimal(result["total_pendente_dia"]), Decimal("0"))

    def test_pending_day_without_goals_is_not_invented_as_zero(self):
        self.note(kg=80000)
        result = self.report()
        self.assertIsNone(result["total_pendente_dia"])
        self.assertTrue(all(item["pendente_ton"] is None for item in result["metas_periodo"]))

    def test_daily_goal_labels_change_at_equality_and_balance_increases_above_goal(self):
        self.goals(meta_a1br="80", meta_a2br="80")
        below = self.report()
        self.assertFalse(below["meta_dia_batida"])
        self.assertEqual(Decimal(below["total_pendente_dia"]), 160)
        self.note(kg=80000)
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=34190)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=45810)
        equal = self.report()
        self.assertTrue(equal["meta_dia_batida"])
        self.assertEqual(Decimal(equal["total_pendente_dia"]), 0)
        self.assertEqual(Decimal(equal["total_excedente_dia"]), 0)
        for item in equal["metas_periodo"]:
            self.assertTrue(item["meta_batida"])
            self.assertEqual(Decimal(item["realizado_ton"]), 80)
            self.assertEqual(Decimal(item["pendente_ton"]), 0)
        self.note(kg=10000)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=20000)
        above = self.report()
        self.assertTrue(above["meta_dia_batida"])
        self.assertEqual(Decimal(above["total_excedente_dia"]), 30)
        self.assertEqual(Decimal(above["total_pendente_dia"]), 0)
        self.assertEqual([Decimal(i["realizado_ton"]) for i in above["metas_periodo"]], [90, 100])
        self.assertEqual([Decimal(i["pendente_ton"]) for i in above["metas_periodo"]], [-10, -20])

    def test_daily_achievement_uses_exact_values_not_two_digit_display(self):
        self.goals(meta_a1br="80")
        self.note(kg=79999.75)
        report = self.report()
        self.assertFalse(report["metas_periodo"][0]["meta_batida"])
        self.assertFalse(report["meta_dia_batida"])
        self.assertEqual(Decimal(report["total_pendente_dia"]), Decimal("0.00025"))

    def test_daily_missing_and_negative_goals_are_not_marked_achieved(self):
        self.note(kg=80000)
        report = self.report()
        self.assertFalse(report["meta_dia_batida"])
        self.assertFalse(report["metas_periodo"][0]["meta_batida"])
        self.goals(meta_a1br="10", ajuste_a1br="-1")
        report = self.report()
        self.assertFalse(report["meta_dia_batida"])
        self.assertFalse(report["metas_periodo"][0]["meta_batida"])

    def test_daily_total_compares_sum_of_realized_with_sum_of_known_goals(self):
        self.goals(meta_a1br="80", meta_a2br="80")
        self.note(kg=100000)
        self.note(product="AREIA 2 DE BRUCUTU", local="CDMA", kg=60000)
        report = self.report()
        self.assertTrue(report["meta_dia_batida"])
        self.assertEqual(Decimal(report["total_pendente_dia"]), 0)
        self.assertEqual([item["meta_batida"] for item in report["metas_periodo"]], [True, False])

    def test_report_has_three_selects_and_no_writes(self):
        statements=[]
        def capture(_c,_cur,statement,_p,_ctx,_many): statements.append(statement.strip())
        event.listen(self.engine,"before_cursor_execute",capture)
        try: self.report()
        finally: event.remove(self.engine,"before_cursor_execute",capture)
        self.assertEqual(len(statements),3)
        self.assertTrue(all(s.upper().startswith("SELECT") for s in statements))

if __name__ == "__main__":
    unittest.main()
