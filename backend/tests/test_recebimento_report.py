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
        self.day = {"bip_inicio": "2026-11-28", "bip_fim": "2026-11-28"}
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
        rows = [{"data": date(year, month, day).isoformat(), **values} for day in range(1, monthrange(year, month)[1] + 1)]
        response = self.client.post("/metas/recebimento/", json={"ano": year, "mes": month, "dias": rows}, headers=self.headers)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def report(self, params=None):
        response = self.client.get(self.path, params=params or self.day, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers.get("Cache-Control"), "no-store")
        return response.json()

    def test_requires_complete_pairs_and_valid_dates(self):
        invalid = [{}, {"bip_inicio": "2026-11-28"}, {"bip_fim": "2026-11-28"},
                   {"emissao_inicio": "2026-11-28"}, {**self.day, "emissao_fim": "2026-11-28"},
                   {"bip_inicio": "2026-11-29", "bip_fim": "2026-11-28"},
                   {"emissao_inicio": "2026-12-01", "emissao_fim": "2026-11-01"},
                   {"bip_inicio": "1999-01-01", "bip_fim": "2026-11-28"},
                   {"bip_inicio": "2026-11-28", "bip_fim": "2101-01-01"},
                   {"bip_inicio": "invalido", "bip_fim": "2026-11-28"}]
        for params in invalid:
            with self.subTest(params=params):
                self.assertEqual(self.client.get(self.path, params=params, headers=self.headers).status_code, 422)

    def test_preview_has_two_groups_in_order_and_kg_are_converted_once(self):
        self.note(kg=1500)
        self.note(product="AREIA 2 DE BRUCUTU", kg=2500)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=3500)
        report = self.report()
        self.assertEqual([item["grupo"] for item in report["previa"]], ["a1br", "a2br"])
        self.assertEqual([Decimal(item["toneladas"]) for item in report["previa"]], [Decimal("1.500"), Decimal("6.000")])
        self.assertEqual([item["notas"] for item in report["previa"]], [1, 2])

    def test_product_normalization_ignores_location_without_matching_other_materials(self):
        self.note(product=" areia  1 - de brucutu ", local=" cdma ")
        self.note(product="AREIA 10 DE BRUCUTU")
        self.note(product="AREIA 1 DE BRUCUTU", local="PRU")
        self.note(product="BRITA")
        self.note(product="AREIA 1 DE BRUCUTU; OUTRO PRODUTO")
        report = self.report()
        self.assertEqual(report["previa"][0]["notas"], 2)
        self.assertEqual(report["notas_nao_classificadas"], 3)

    def test_june_reconciles_all_locations_and_month_matches_preview(self):
        distributions = [("AREIA 1 DE BRUCUTU", "CDMA", 1072, 37162820),
                         ("AREIA 1 DE BRUCUTU", "PRU", 103, 3476340),
                         ("AREIA 2 DE BRUCUTU", "CDMA", 3299, 120380470),
                         ("AREIA 2 DE BRUCUTU", "PRU", 275, 9744860)]
        with self.sessions() as db:
            for product, location, count, kg in distributions:
                db.add_all([models.NotaFiscal(numero_nf=str(i), produto=product,
                    local=location, quantidade=kg if i == 0 else 0,
                    data_cadastro=datetime(2026, 7, 1), data_emissao=datetime(2026, 6, 30))
                    for i in range(count)])
            db.commit()
        result = self.report({"emissao_inicio": "2026-06-01", "emissao_fim": "2026-06-30"})
        self.assertEqual([row["notas"] for row in result["previa"]], [1175, 3574])
        self.assertEqual([Decimal(row["toneladas"]) for row in result["previa"]],
                         [Decimal("40639.160"), Decimal("130125.330")])
        self.assertEqual(result["notas_nao_classificadas"], 0)
        for preview, monthly in zip(result["previa"], result["meses"][0]["unidades"]):
            self.assertEqual(preview["notas"], monthly["notas"])
            self.assertEqual(preview["toneladas"], monthly["realizado_ton"])

    def test_product_is_classified_even_with_empty_or_other_location(self):
        self.note(local=None)
        self.note(local="OUTRO")
        self.note(product="AREIA 2 DE BRUCUTU", local="")
        result = self.report()
        self.assertEqual([row["notas"] for row in result["previa"]], [2, 1])
        self.assertEqual(result["notas_nao_classificadas"], 0)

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
        self.assertEqual(Decimal(monthly[0]["meta"]["toneladas"]), Decimal("12.125"))
        self.assertEqual(Decimal(monthly[1]["meta"]["toneladas"]), Decimal("0"))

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
        self.assertEqual(item["meta"]["dias_sem_meta"], 1)
        self.goals(meta_a1br="0")
        item = self.report()["meses"][0]["unidades"][0]
        self.assertEqual(Decimal(item["meta"]["toneladas"]), Decimal("0"))
        self.assertIsNone(item["percentual"])

    def test_negative_effective_goal_is_shown_without_misleading_comparison(self):
        self.goals(meta_a1br="10", ajuste_a1br="-1")
        item = self.report()["meses"][0]["unidades"][0]
        self.assertEqual(item["meta"]["dias_meta_negativa"], 1)
        self.assertEqual(Decimal(item["meta"]["toneladas"]), Decimal("-1"))
        self.assertIsNone(item["percentual"])
        self.assertIsNone(item["excedente_ton"])

    def test_month_compares_only_selected_days_and_combines_all_locations(self):
        self.goals(meta_a1br="10", meta_a2br="1")
        self.note(kg=100000, bip="2026-11-01T10:00:00")
        self.note(kg=10000)
        self.note(kg=80000, bip="2026-11-29T10:00:00")
        self.note(product="AREIA 2 DE BRUCUTU", kg=2000, bip="2026-11-01T10:00:00")
        self.note(product="AREIA 2 DE BRUCUTU", kg=500)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=1000)
        result = self.report()
        self.assertEqual(Decimal(result["previa"][0]["toneladas"]), Decimal("10"))
        first, second = result["meses"][0]["unidades"]
        self.assertEqual(Decimal(first["realizado_ton"]), Decimal("10"))
        self.assertEqual(Decimal(first["meta"]["toneladas"]), Decimal("10"))
        self.assertEqual(Decimal(first["percentual"]), Decimal("100"))
        self.assertEqual(Decimal(first["faltam_ton"]), Decimal("0"))
        self.assertEqual(Decimal(second["realizado_ton"]), Decimal("1.500"))
        self.assertEqual(second["notas"], 2)
        self.assertEqual(result["meses"][0]["realizado_fim"], "2026-11-28")

    def test_bip_and_emission_are_intersected_and_month_keeps_secondary_filter(self):
        self.note(emission="2026-11-27T10:00:00")
        self.note(emission="2026-11-26T10:00:00")
        self.note(bip="2026-11-01T10:00:00", emission="2026-11-27T10:00:00")
        filters = {**self.day, "emissao_inicio": "2026-11-27", "emissao_fim": "2026-11-27"}
        result = self.report(filters)
        self.assertEqual(result["referencia"], "bip")
        self.assertEqual(result["previa"][0]["notas"], 1)
        self.assertEqual(result["meses"][0]["unidades"][0]["notas"], 1)

    def test_emission_alone_defines_goal_period_and_month(self):
        self.goals(meta_a1br="5")
        self.note(bip="2026-12-01T10:00:00", emission="2026-11-28T10:00:00")
        result = self.report({"emissao_inicio": "2026-11-28", "emissao_fim": "2026-11-28"})
        self.assertEqual(result["referencia"], "emissao")
        self.assertEqual(result["previa"][0]["notas"], 1)
        self.assertEqual(Decimal(result["metas_periodo"][0]["toneladas"]), Decimal("5"))

    def test_start_and_end_dates_are_inclusive_without_next_day_leak(self):
        for timestamp in ["2026-10-31T23:59:59.999999", "2026-11-01T00:00:00", "2026-11-30T23:59:59.999999", "2026-12-01T00:00:00"]:
            self.note(bip=timestamp)
        result = self.report({"bip_inicio": "2026-11-01", "bip_fim": "2026-11-30"})
        self.assertEqual(result["previa"][0]["notas"], 2)

    def test_all_notes_are_aggregated_without_ui_pagination_limit(self):
        with self.sessions() as db:
            db.add_all([models.NotaFiscal(numero_nf=str(i), produto="AREIA 2 DE BRUCUTU", local="CDMA", quantidade=1000, data_cadastro=datetime(2026, 11, 28), data_emissao=datetime(2026, 11, 28)) for i in range(725)])
            db.commit()
        result = self.report()
        self.assertEqual(result["previa"][1]["notas"], 725)
        self.assertEqual(Decimal(result["previa"][1]["toneladas"]), Decimal("725"))

    def test_multiple_months_and_period_target_are_separated(self):
        self.goals(meta_a1br="1")
        self.goals(year=2026, month=12, meta_a1br="2")
        self.note(bip="2026-11-30T10:00:00")
        self.note(bip="2026-12-01T10:00:00")
        result = self.report({"bip_inicio": "2026-11-30", "bip_fim": "2026-12-01"})
        self.assertEqual([(month["ano"], month["mes"]) for month in result["meses"]], [(2026, 11), (2026, 12)])
        self.assertEqual(Decimal(result["metas_periodo"][0]["toneladas"]), Decimal("3"))
        self.assertEqual(Decimal(result["meses"][0]["unidades"][0]["meta"]["toneladas"]), Decimal("1"))
        self.assertEqual(Decimal(result["meses"][1]["unidades"][0]["meta"]["toneladas"]), Decimal("2"))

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

    def test_equal_goal_reaches_100_percent_and_zero_remaining_for_bip_and_emission(self):
        self.goals(meta_a1br="1.250", meta_a2br="2.750")
        self.note(kg=1250)
        self.note(product="AREIA 2 DE BRUCUTU", local="PRU", kg=2750)
        # Different date on the other reference must not leak into the selected period.
        self.note(kg=9000, bip="2026-11-27T12:00:00", emission="2026-11-27T12:00:00")
        for reference in ["bip", "emissao"]:
            with self.subTest(reference=reference):
                result = self.report({reference + "_inicio": "2026-11-28", reference + "_fim": "2026-11-28"})
                for item in result["meses"][0]["unidades"]:
                    self.assertEqual(Decimal(item["percentual"]), Decimal("100.00"))
                    self.assertEqual(Decimal(item["faltam_ton"]), Decimal("0.000"))
                    self.assertEqual(item["realizado_ton"], item["meta"]["toneladas"])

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

    def test_decimal_rounding_is_done_after_aggregation(self):
        self.note(kg=1000.25)
        self.note(kg=1000.25)
        self.assertEqual(Decimal(self.report()["previa"][0]["toneladas"]), Decimal("2.001"))

    def test_metas_users_and_viewers_can_read_without_notes_module(self):
        self.assertEqual(self.client.get(self.path, params=self.day).status_code, 401)
        for role in ["user", "viewer"]:
            with self.subTest(role=role):
                self.assertEqual(self.client.get(self.path, params=self.day, headers={"X-Test-User": role}).status_code, 200)
                self.assertEqual(self.client.get(self.path, params=self.day, headers={"X-Test-User": role, "X-Test-Metas": "false"}).status_code, 403)

    def test_client_timestamp_keeps_timezone_and_rejects_naive_datetime(self):
        stamp = "2026-11-30T13:47:21-03:00"
        self.assertEqual(self.report({**self.day, "gerado_em_cliente": stamp})["gerado_em"], stamp)
        response = self.client.get(self.path, params={**self.day, "gerado_em_cliente": "2026-11-30T13:47:21"}, headers=self.headers)
        self.assertEqual(response.status_code, 422)

    def test_read_only_report_uses_three_database_selects_even_for_multiple_months(self):
        self.note()
        statements = []
        def capture(_connection, _cursor, statement, _parameters, _context, _many):
            statements.append(statement.strip())
        event.listen(self.engine, "before_cursor_execute", capture)
        try:
            self.report({"bip_inicio": "2026-01-01", "bip_fim": "2026-12-31"})
        finally:
            event.remove(self.engine, "before_cursor_execute", capture)
        self.assertEqual(len(statements), 3)
        self.assertTrue(all(statement.upper().startswith("SELECT") for statement in statements))


if __name__ == "__main__":
    unittest.main()
