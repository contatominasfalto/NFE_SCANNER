"""Gate/flags em memória; sem importar main, config, .env ou bancos reais."""
from datetime import date, datetime
from decimal import Decimal
import importlib
import io
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import URLError

from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import Column, Date, DateTime, MetaData, Numeric, String, Table, select

from metas_fixture import PACKAGE, access, create_fixture, models

gate = importlib.import_module(f"{PACKAGE}.expedicao_gate")
service = importlib.import_module(f"{PACKAGE}.expedicao_service")
selection = importlib.import_module(f"{PACKAGE}.expedicao_models")
api = importlib.import_module(f"{PACKAGE}.expedicao_api")
NOW = datetime(2026, 12, 28, 12, 34, 56)


class ExpedicaoIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.app, self.engine, self.sessions = create_fixture()
        selection.ExpPruSelecao.__table__.create(self.engine)
        self.table = Table("kmm_gate_report", MetaData(),
                           Column("id", String(160)), Column("document", String(100)),
                           Column("entrancegatedate", DateTime), Column("product", String),
                           Column("weight", Numeric(20, 3)), Column("key", Date))
        self.table.create(self.engine)
        with self.engine.begin() as connection:
            connection.execute(self.table.insert(), [
                {"id":"1", "document":"0001", "entrancegatedate":NOW.replace(hour=0,minute=0,second=0), "product":"AREIA", "weight":Decimal("37130.125"), "key":NOW.date()},
                {"id":"2", "document":"0002", "entrancegatedate":NOW, "product":"AREIA 2", "weight":Decimal("35000"), "key":NOW.date()},
                {"id":"3", "document":"0003", "entrancegatedate":datetime(2026,12,27,23,59,59), "product":"ANTERIOR", "weight":Decimal("1000"), "key":date(2026,12,27)},
                {"id":"4", "document":"0004", "entrancegatedate":NOW.replace(hour=13), "product":"FUTURO", "weight":Decimal("2000"), "key":NOW.date()},
            ])
        self.store = gate.GateStore(self.engine, schema=None, writable=True)

        def authenticated(request: Request):
            role = request.headers.get("X-Test-Role")
            if not role:
                raise HTTPException(401)
            return SimpleNamespace(username="operador", role=role,
                module_access=access.serialize_modules(request.headers.get("X-Test-Modules", "").split(","), custom_admin=role == "admin"))

        self.app.include_router(api.create_expedicao_router(authenticated, lambda db:self.store))
        self.client = TestClient(self.app)
        self.clock = patch.object(service, "local_now", return_value=NOW)
        self.clock.start()

    def tearDown(self):
        self.clock.stop()
        self.client.close()
        self.engine.dispose()

    def change(self, id, flag=True, version=0):
        return api.SelecaoInput(id=id, selecionado=flag, versao=version)

    def test_default_day_midnight_and_click_are_inclusive(self):
        with self.sessions() as db:
            result = service.list_movements(db,self.store)
        self.assertEqual([row["id"] for row in result["itens"]], ["2","1"])
        self.assertEqual(result["inicio"],"2026-12-28T00:00:00")
        self.assertEqual(result["fim"],NOW.isoformat())
        self.assertEqual(result["itens"][1]["dados"]["weight"],"37130.125")
        self.assertEqual(result["itens"][1]["dados"]["document"],"0001")

    def test_past_day_excludes_next_midnight_and_validates_ranges(self):
        with self.sessions() as db:
            result=service.list_movements(db,self.store,start=date(2026,12,27),end=date(2026,12,27))
        self.assertEqual([row["id"] for row in result["itens"]],["3"])
        for start,end in [(date(2026,12,29),date(2026,12,29)),(date(2026,12,28),date(2026,12,27))]:
            with self.assertRaises(HTTPException):gate.period(start,end,NOW)

    def test_weight_total_covers_every_page_and_same_search_period(self):
        with self.sessions() as db:
            first=service.list_movements(db,self.store,size=1)
            second=service.list_movements(db,self.store,size=1,page=2)
            outside=service.list_movements(db,self.store,size=1,page=8)
            self.assertEqual(len(first["itens"]),1)
            for page in [first,second,outside]:
                self.assertEqual(Decimal(page["peso_total"]),Decimal("72130.125"))
                self.assertEqual(page["total"],2)
                self.assertIsInstance(page["peso_total"],str)
            searched=service.list_movements(db,self.store,search="0001",size=1)
            self.assertEqual(Decimal(searched["peso_total"]),Decimal("37130.125"))
            old=service.list_movements(db,self.store,start=date(2026,12,27),end=date(2026,12,27))
            self.assertEqual(Decimal(old["peso_total"]),Decimal("1000"))
            self.assertEqual(Decimal(service.list_movements(db,self.store,search="absent")["peso_total"]),0)

    def test_exp_period_accepts_same_day_and_consecutive_dates(self):
        headers={"X-Test-Role":"user","X-Test-Modules":"exp_pru"}
        for start,end in [("2026-12-20","2026-12-20"),("2026-12-20","2026-12-21"),
                          ("2025-12-31","2026-01-01"),("2024-02-28","2024-02-29")]:
            with self.subTest(start=start,end=end):
                result=self.client.get(f"/expedicao/exp-pru/movimentos/?data_inicial={start}&data_final={end}",headers=headers)
                self.assertEqual(result.status_code,200)

    def test_exp_period_rejects_more_than_one_day_for_both_date_changes(self):
        headers={"X-Test-Role":"admin","X-Test-Modules":"exp_pru"}
        for start,end in [("2026-12-20","2026-12-22"),("2026-12-19","2026-12-21"),("2025-01-01","2026-12-28")]:
            with self.subTest(start=start,end=end),patch.object(self.store,"list") as query:
                result=self.client.get(f"/expedicao/exp-pru/movimentos/?data_inicial={start}&data_final={end}",headers=headers)
                self.assertEqual(result.status_code,422)
                self.assertIn("1 dia",result.json()["detail"])
                query.assert_not_called()
        result=self.client.get("/expedicao/exp-pru/movimentos/?data_inicial=2026-12-21&data_final=2026-12-20",headers=headers)
        self.assertEqual(result.status_code,422)

    def test_exp_period_defaults_today_and_report_remains_unrestricted_by_new_rule(self):
        headers={"X-Test-Role":"user","X-Test-Modules":"exp_pru,relatorio_pru"}
        self.assertEqual(self.client.get("/expedicao/exp-pru/movimentos/",headers=headers).status_code,200)
        result=self.client.get("/expedicao/exp-pru/movimentos/?data_inicial=2026-12-26",headers=headers)
        self.assertEqual(result.status_code,422)
        result=self.client.get("/expedicao/relatorio-pru/movimentos/?data_inicial=2026-12-01&data_final=2026-12-28",headers=headers)
        self.assertEqual(result.status_code,200)

    def test_report_weight_total_uses_saved_flags_across_pages(self):
        with self.sessions() as db:
            self.assertEqual(Decimal(service.list_movements(db,self.store,report=True)["peso_total"]),0)
            service.save_selections(db,self.store,[self.change("1"),self.change("2"),self.change("3")],"teste")
            for page in [1,2]:
                result=service.list_movements(db,self.store,report=True,size=1,page=page)
                self.assertEqual(Decimal(result["peso_total"]),Decimal("72130.125"))
            service.save_selections(db,self.store,[self.change("1",False,1)],"teste")
            self.assertEqual(Decimal(service.list_movements(db,self.store,report=True)["peso_total"]),Decimal("35000"))

    def test_null_weights_do_not_remove_rows_or_pollute_weight_total(self):
        with self.engine.begin() as connection:
            connection.execute(self.table.update().where(self.table.c.id=="2").values(weight=None))
        with self.sessions() as db:
            result=service.list_movements(db,self.store)
            self.assertEqual(result["total"],2)
            self.assertEqual(Decimal(result["peso_total"]),Decimal("37130.125"))
        with self.engine.begin() as connection:
            connection.execute(self.table.update().values(weight=None))
        with self.sessions() as db:
            self.assertEqual(Decimal(service.list_movements(db,self.store)["peso_total"]),0)

    def test_search_all_columns_and_pagination(self):
        with self.sessions() as db:
            result=service.list_movements(db,self.store,search="0001")
            self.assertEqual(result["total"],1)
            self.assertEqual(service.list_movements(db,self.store,search="%") ["total"],0)
            first=service.list_movements(db,self.store,size=1)
            second=service.list_movements(db,self.store,size=1,page=2)
        self.assertEqual(first["paginas"],2)
        self.assertEqual(first["itens"][0]["id"],"2")
        self.assertEqual(second["itens"][0]["id"],"1")

    def test_selection_is_shared_persistent_and_removed_only_after_save(self):
        with self.sessions() as db:
            self.assertEqual(service.list_movements(db,self.store,report=True)["total"],0)
            service.save_selections(db,self.store,[self.change("1")],"operador")
        with self.sessions() as db:
            result=service.list_movements(db,self.store,report=True)
            self.assertEqual([r["id"] for r in result["itens"]],["1"])
            self.assertEqual(result["itens"][0]["versao"],1)
            service.save_selections(db,self.store,[self.change("1",False,1)],"outro")
            self.assertEqual(service.list_movements(db,self.store,report=True)["total"],0)
            self.assertEqual(db.scalar(select(selection.ExpPruSelecao)).atualizado_por,"outro")
            self.assertEqual(len(db.scalars(select(models.AuditLog)).all()),2)

    def test_stale_version_rolls_back_entire_batch(self):
        with self.sessions() as db:
            service.save_selections(db,self.store,[self.change("1")],"primeiro")
        with self.sessions() as db:
            with self.assertRaises(HTTPException) as error:
                service.save_selections(db,self.store,[self.change("2"),self.change("1",False,0)],"segundo")
            self.assertEqual(error.exception.status_code,409)
            self.assertIsNone(db.get(selection.ExpPruSelecao,"2"))
            self.assertTrue(db.get(selection.ExpPruSelecao,"1").selecionado)

    def test_missing_duplicate_and_deleted_movements_are_not_saved(self):
        with self.sessions() as db:
            for changes in [[self.change("missing")],[self.change("1"),self.change("1")]]:
                with self.assertRaises(HTTPException):service.save_selections(db,self.store,changes,"teste")
            self.assertEqual(db.scalars(select(selection.ExpPruSelecao)).all(),[])

    def test_refresh_uses_yesterday_midnight_and_preserves_selections_and_history(self):
        seen=[]
        def fetcher(start,cutoff):
            seen.append((start,cutoff))
            return gate.normalize_rows([
                {"id":"1","document":"0001","entranceGateDate":"2026-12-28 00:00:00","weight":"38000.125","product":"NOVO"},
                {"id":"5","document":"0005","entranceGateDate":"2026-12-27 00:00:00","weight":"100"},
            ],start,cutoff)
        with self.sessions() as db:
            service.save_selections(db,self.store,[self.change("1")],"teste")
            result=service.refresh_movements(db,self.store,"teste",fetcher=fetcher)
            self.assertEqual((result["inseridos"],result["atualizados"]),(1,1))
            result2=service.refresh_movements(db,self.store,"teste",fetcher=fetcher)
            self.assertEqual((result2["inseridos"],result2["atualizados"]),(0,2))
            self.assertEqual(service.list_movements(db,self.store,report=True)["itens"][0]["dados"]["product"],"NOVO")
        self.assertEqual(seen[0],(datetime(2026,12,27),NOW))
        with self.engine.connect() as c:self.assertEqual(len(c.execute(select(self.table)).all()),5)

    def test_refresh_year_boundary_and_empty_api_do_not_delete_rows(self):
        with self.sessions() as db:
            result=service.refresh_movements(db,self.store,"teste",now=datetime(2027,1,1,0,1),fetcher=lambda a,b:[])
        self.assertEqual(result["inicio"],"2026-12-31T00:00:00")
        self.assertEqual(result["atualizados"],0)
        with self.engine.connect() as c:self.assertEqual(len(c.execute(select(self.table)).all()),4)

    def test_read_only_store_blocks_refresh_before_calling_api(self):
        self.store.writable=False
        with self.sessions() as db:
            with self.assertRaises(HTTPException):
                service.refresh_movements(db,self.store,"teste",fetcher=lambda a,b:self.fail("API indevida"))

    def test_api_permissions_for_admin_standard_viewer_and_separate_submodules(self):
        for role in ["admin","user","viewer"]:
            for module in ["exp_pru","relatorio_pru"]:
                headers={"X-Test-Role":role,"X-Test-Modules":module}
                self.assertEqual(self.client.get("/expedicao/exp-pru/movimentos/",headers=headers).status_code,200 if module=="exp_pru" else 403)
                self.assertEqual(self.client.get("/expedicao/relatorio-pru/movimentos/",headers=headers).status_code,200 if module=="relatorio_pru" else 403)
                response=self.client.put("/expedicao/exp-pru/selecoes/",headers=headers,json={"alteracoes":[{"id":"missing","selecionado":True,"versao":0}]})
                self.assertEqual(response.status_code,409 if module=="exp_pru" and role!="viewer" else 403)
                with patch.object(api,"refresh_movements",return_value={"ok":True}):
                    response=self.client.post("/expedicao/exp-pru/refresh/",headers=headers)
                    self.assertEqual(response.status_code,200 if module=="exp_pru" and role!="viewer" else 403)
        self.assertEqual(self.client.get("/expedicao/exp-pru/movimentos/").status_code,401)

    def test_api_validates_input_and_never_accepts_row_content_from_client(self):
        headers={"X-Test-Role":"user","X-Test-Modules":"exp_pru"}
        self.assertEqual(self.client.put("/expedicao/exp-pru/selecoes/",headers=headers,json={"alteracoes":[]}).status_code,422)
        self.assertEqual(self.client.get("/expedicao/exp-pru/movimentos/?por_pagina=501",headers=headers).status_code,422)

    def test_normalization_rejects_bad_ids_weights_and_dates(self):
        base={"id":"1","entranceGateDate":NOW.isoformat(),"weight":"1.234"}
        for invalid in [{**base,"id":None},{**base,"weight":"NaN"},{**base,"entranceGateDate":None},{**base,"entranceGateDate":"bad"}]:
            with self.assertRaises(HTTPException):gate.normalize_rows([invalid],datetime(2026,12,27),NOW)
        with self.assertRaises(HTTPException):gate.normalize_rows([base,base],datetime(2026,12,27),NOW)
        rows=gate.normalize_rows([base,{**base,"id":"outside","entranceGateDate":"2026-12-29 00:00:00"}],datetime(2026,12,27),NOW)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["weight"],Decimal("1.234"))
        self.assertEqual(gate.local_timestamp("2026-12-28T03:00:00Z"),datetime(2026,12,28))

    def test_shared_gate_connection_preserves_scanner_isolation_and_refresh_switch(self):
        from sqlalchemy.engine import make_url
        for scanner in ["nfe_scanner_dev","nfe_scanner"]:
            db=SimpleNamespace(get_bind=lambda:SimpleNamespace(url=make_url(f"postgresql://x:y@localhost/{scanner}")))
            for enabled in ["false","true"]:
                with patch.dict(os.environ,{"KMM_GATE_DATABASE_URL":"postgresql://x:y@localhost/minasfalto_kmm_gate",
                                            "KMM_GATE_ALLOW_REFRESH":enabled}):
                    with patch.object(gate,"configured_store") as configured:
                        self.assertIs(gate.get_gate_store(db),configured.return_value)
                        url,writable=configured.call_args.args
                        self.assertEqual(make_url(url).database,"minasfalto_kmm_gate")
                        self.assertEqual(make_url(url).query["sslmode"],"require")
                        self.assertEqual(writable,enabled=="true")
                        self.assertEqual(db.get_bind().url.database,scanner)

    def test_gate_connection_rejects_scanner_production_db_and_unrelated_databases(self):
        from sqlalchemy.engine import make_url
        for scanner,source in [("nfe_scanner_dev","nfe_scanner"),("nfe_scanner_dev","other"),
                               ("nfe_scanner","nfe_scanner_dev"),("unknown","minasfalto_kmm_gate")]:
            db=SimpleNamespace(get_bind=lambda:SimpleNamespace(url=make_url(f"postgresql://x:y@localhost/{scanner}")))
            with patch.dict(os.environ,{"KMM_GATE_DATABASE_URL":f"postgresql://x:y@localhost/{source}"}):
                with patch.object(gate,"configured_store") as configured:
                    with self.assertRaises(HTTPException):gate.get_gate_store(db)
                    configured.assert_not_called()

    def test_duplicate_source_id_aborts_refresh_transaction(self):
        with self.engine.begin() as c:
            c.execute(self.table.insert(),{"id":"2","document":"duplicado","entrancegatedate":NOW})
        with self.assertRaises(HTTPException):
            self.store.upsert([{"id":"1","product":"NAO SALVAR"},{"id":"2","product":"ERRO"}])
        with self.engine.connect() as c:
            self.assertEqual(c.scalar(select(self.table.c.product).where(self.table.c.id=="1")),"AREIA")

    def test_kmm_request_matches_hop_contract_and_masks_connection_errors(self):
        config={"KMM_BASE_URL":"https://kmm.example.invalid/report","KMM_USERNAME":"synthetic","KMM_PASSWORD":"synthetic-secret"}
        received=[]
        def open(request,timeout):
            received.append((request,timeout))
            return io.BytesIO(json.dumps({"result":[{"id":"1","entranceGateDate":NOW.isoformat(),"weight":37.125}]}).encode())
        with patch.dict(os.environ,config),patch.object(gate,"build_opener",return_value=SimpleNamespace(open=open)):
            rows=gate.fetch_kmm(datetime(2026,12,27),NOW)
        request,timeout=received[0]
        self.assertEqual(request.method,"POST")
        self.assertEqual(json.loads(request.data),{"code":"ENTRANCE_GATE_REPORT","startDate":"27/12/2026","endDate":"28/12/2026"})
        self.assertTrue(request.get_header("Authorization").startswith("Basic "))
        self.assertEqual(timeout,40)
        self.assertEqual(rows[0]["weight"],Decimal("37.125"))
        opener=SimpleNamespace(open=lambda *a,**k:(_ for _ in ()).throw(URLError("synthetic-secret")))
        with patch.dict(os.environ,config),patch.object(gate,"build_opener",return_value=opener):
            with self.assertRaises(HTTPException) as error:gate.fetch_kmm(datetime(2026,12,27),NOW)
        self.assertNotIn("synthetic-secret",error.exception.detail)

    def test_invalid_api_response_never_updates_source(self):
        config={"KMM_BASE_URL":"https://kmm.example.invalid/report","KMM_USERNAME":"synthetic","KMM_PASSWORD":"synthetic"}
        for raw in [b'not-json',b'{"result":{}}',b'{"result":[{"id":"1","entranceGateDate":"bad"}]}']:
            opener=SimpleNamespace(open=lambda *a,**k:io.BytesIO(raw))
            with patch.dict(os.environ,config),patch.object(gate,"build_opener",return_value=opener),patch.object(self.store,"upsert") as upsert:
                with self.sessions() as db:
                    with self.assertRaises(HTTPException):service.refresh_movements(db,self.store,"teste")
                upsert.assert_not_called()

    def test_audit_failure_after_refresh_reports_committed_source_truthfully(self):
        from sqlalchemy.exc import OperationalError
        with self.sessions() as db:
            with patch.object(db,"commit",side_effect=OperationalError("audit",{},Exception())):
                result=service.refresh_movements(db,self.store,"teste",fetcher=lambda a,b:[{"id":"1","product":"ATUALIZADO"}])
            self.assertIsNotNone(result["aviso"])
            self.assertEqual(result["atualizados"],1)
        with self.engine.connect() as c:
            self.assertEqual(c.scalar(select(self.table.c.product).where(self.table.c.id=="1")),"ATUALIZADO")
