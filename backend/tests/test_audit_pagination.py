"""Integração isolada: SQLite em memória, sem app.main/config/.env."""
import importlib
import unittest
from datetime import datetime
from types import SimpleNamespace

from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from metas_fixture import PACKAGE, access, create_fixture, models

audit_api = importlib.import_module(f"{PACKAGE}.audit_api")


class AuditPaginationTests(unittest.TestCase):
    def setUp(self):
        self.app, self.engine, self.sessions = create_fixture()

        def authenticated(request: Request):
            role = request.headers.get("X-Audit-User")
            if not role:
                raise HTTPException(401, "Autenticação exigida.")
            modules = ["audit"] if request.headers.get("X-Audit-Access", "true") == "true" else []
            return SimpleNamespace(username="teste", role=role, module_access=access.serialize_modules(modules))

        self.app.include_router(audit_api.create_audit_router(authenticated))
        self.client = TestClient(self.app)
        self.headers = {"X-Audit-User":"user"}
        with self.sessions() as db:
            for i in range(425):
                db.add(models.AuditLog(created_at=datetime(2026, 12, 1, 10), usuario="BIPE",
                                       acao="Cadastrou nota", area="Notas fiscais", entidade="NotaFiscal",
                                       entidade_id=str(i), descricao="Antigo NF 987654" if i == 0 else f"Cadastro {i}",
                                       detalhes="Chave especial 50%_\\ literal" if i == 0 else None))
            db.commit()

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def get(self, **params):
        response = self.client.get("/auditoria/pagina/", params=params, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    def test_all_records_are_reachable_beyond_old_300_limit_and_ties_are_stable(self):
        first = self.get(por_pagina=50)
        self.assertEqual((first["total"], first["paginas"]), (425, 9))
        ids = [item["id"] for item in first["itens"]]
        for p in range(2, 10):
            ids.extend(item["id"] for item in self.get(pagina=p, por_pagina=50, ate_id=first["ate_id"])["itens"])
        self.assertEqual(ids, list(range(425, 0, -1)))

    def test_search_reaches_old_record_and_searches_user_action_details_and_date(self):
        for query, total in [("987654", 1), ("bipe", 425), ("Cadastrou", 425),
                             ("50%_\\", 1), ("01/12/2026", 425), ("not-found", 0)]:
            with self.subTest(query=query):
                self.assertEqual(self.get(busca=query)["total"], total)

    def test_snapshot_excludes_new_events_until_refresh(self):
        first = self.get(por_pagina=50)
        with self.sessions() as db:
            db.add(models.AuditLog(created_at=datetime(2026,12,23), usuario="adm", acao="Nova ação", area="Teste", descricao="Novo"))
            db.commit()
        same = self.get(por_pagina=50, ate_id=first["ate_id"])
        self.assertEqual(first, same)
        self.assertEqual(self.get()["total"], 426)

    def test_empty_and_excessive_page_requests_have_valid_navigation(self):
        result = self.get(pagina=999, por_pagina=50)
        self.assertEqual((result["pagina"], len(result["itens"])), (9,25))
        empty = self.get(pagina=10, busca="not-found")
        self.assertEqual((empty["pagina"],empty["paginas"],empty["total"]), (1,1,0))
        self.assertEqual(self.get(ate_id=0)["total"], 0)

    def test_authentication_modules_profiles_and_parameter_validation(self):
        self.assertEqual(self.client.get("/auditoria/pagina/").status_code, 401)
        for role in ["user", "viewer"]:
            response = self.client.get("/auditoria/pagina/", headers={"X-Audit-User":role, "X-Audit-Access":"false"})
            self.assertEqual(response.status_code, 403)
        for role in ["admin", "user", "viewer"]:
            self.assertEqual(self.client.get("/auditoria/pagina/", headers={"X-Audit-User":role}).status_code,200)
        for params in [{"pagina":0}, {"por_pagina":501}, {"ate_id":-1}, {"busca":"a"*201}]:
            self.assertEqual(self.client.get("/auditoria/pagina/", params=params, headers=self.headers).status_code,422)
