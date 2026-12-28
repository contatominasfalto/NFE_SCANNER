"""Módulo novo, permissões e persistência em banco isolado em memória."""
import importlib
import unittest
from types import SimpleNamespace

from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from metas_fixture import PACKAGE, access, create_fixture, models

api = importlib.import_module(f"{PACKAGE}.expedicao_api")
crud = importlib.import_module(f"{PACKAGE}.crud")
schemas = importlib.import_module(f"{PACKAGE}.schemas")


class ExpedicaoAccessTests(unittest.TestCase):
    def setUp(self):
        self.app, self.engine, self.sessions = create_fixture()
        models.User.__table__.create(self.engine)

        def authenticated(request: Request):
            role = request.headers.get("X-Test-Role")
            if not role:
                raise HTTPException(401, "Autenticação exigida.")
            return SimpleNamespace(username="teste", role=role, module_access=request.headers.get("X-Test-Modules"))

        self.app.include_router(api.create_expedicao_router(authenticated))
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def test_only_admin_has_default_access_for_legacy_and_explicit_lists(self):
        self.assertEqual(self.client.get("/expedicao/").status_code, 401)
        for role in ["admin", "user", "viewer"]:
            for raw in [None, "[]", '["notes"]', '["metas"]']:
                with self.subTest(role=role, modules=raw):
                    headers = {"X-Test-Role":role}
                    if raw is not None:
                        headers["X-Test-Modules"] = raw
                    response = self.client.get("/expedicao/", headers=headers)
                    self.assertEqual(response.status_code, 200 if role == "admin" else 403)
                    if response.status_code == 200:
                        self.assertEqual(response.headers["Cache-Control"], "no-store")
                        self.assertEqual(response.json(), {"modulo":"expedicao", "titulo":"Expedição"})

    def test_custom_access_can_be_granted_and_revoked_independently_of_metas(self):
        for role in ["user", "viewer"]:
            allowed = access.serialize_modules(["expedicao"])
            headers = {"X-Test-Role":role, "X-Test-Modules":allowed}
            self.assertEqual(self.client.get("/expedicao/", headers=headers).status_code, 200)
            user = SimpleNamespace(role=role, module_access=allowed)
            self.assertFalse(access.has_access(user,"metas"))
            self.assertTrue(access.permission_payload(user)["modules"]["expedicao"])
            if role == "viewer":
                self.assertFalse(access.has_access(user,"expedicao","operate"))
            headers["X-Test-Modules"] = access.serialize_modules(["metas"])
            self.assertEqual(self.client.get("/expedicao/", headers=headers).status_code, 403)

    def test_user_registration_and_edit_preserve_expedicao_permission(self):
        with self.sessions() as db:
            created = crud.create_faturista(db, schemas.FaturistaCreate(nome="teste_expedicao", senha="senha_sintetica", role="user", modulos=["expedicao"]))
            self.assertTrue(access.has_access(created,"expedicao"))
            saved_id = created.id
        with self.sessions() as db:
            current = crud.get_faturista(db,saved_id)
            self.assertTrue(access.has_access(current,"expedicao"))
            updated = crud.update_faturista(db,saved_id,schemas.FaturistaUpdate(nome=current.username,ativo=True,modulos=["notes"]))
            self.assertFalse(access.has_access(updated,"expedicao"))
            restored = crud.update_faturista(db,saved_id,schemas.FaturistaUpdate(nome=current.username,ativo=True,modulos=["notes","expedicao"]))
            self.assertTrue(access.has_access(restored,"expedicao"))

    def test_admin_custom_modules_are_persisted_and_enforced_by_api(self):
        with self.sessions() as db:
            created = crud.create_faturista(db, schemas.FaturistaCreate(
                nome="admin_personalizado", senha="senha_sintetica", role="admin", modulos=["notes"]))
            uid = created.id
            self.assertEqual(access.effective_modules(created), {"notes"})
            self.assertIn(access.ADMIN_MODULES_CUSTOM, created.module_access)
        for selected, expected in [(["expedicao", "users"], 200), (["notes"], 403), ([], 403)]:
            with self.sessions() as db:
                updated = crud.update_faturista(db, uid, schemas.FaturistaUpdate(
                    nome="admin_personalizado", ativo=True, modulos=selected))
                stored = updated.module_access
                self.assertEqual(access.effective_modules(updated), (set(selected) - {"expedicao"}) | (access.EXPEDICAO_MODULES if "expedicao" in selected else set()))
                self.assertEqual(access.has_access(updated, "users", "manage"), "users" in selected)
                permissions = access.permission_payload(updated)["modules"]
                self.assertNotIn(access.ADMIN_MODULES_CUSTOM, permissions)
            headers = {"X-Test-Role":"admin", "X-Test-Modules":stored}
            self.assertEqual(self.client.get("/expedicao/", headers=headers).status_code, expected)
        with self.sessions() as db:
            # Alterar apenas situacao/senha nao redefine a selecao anterior.
            updated = crud.update_faturista(db, uid, schemas.FaturistaUpdate(
                nome="admin_personalizado", ativo=True, senha="nova_senha_sintetica"))
            self.assertEqual(access.effective_modules(updated), set())
            self.assertTrue(crud.verify_password("nova_senha_sintetica", updated.password_hash, updated.salt))

    def test_saving_legacy_admin_enables_customization_without_changing_profile(self):
        with self.sessions() as db:
            legacy = crud.create_user(db, "admin_antigo", "senha_sintetica", role="admin", module_access='["notes"]')
            self.assertEqual(access.effective_modules(legacy), set(access.MODULES))
            updated = crud.update_faturista(db, legacy.id, schemas.FaturistaUpdate(
                nome=legacy.username, ativo=True, role="admin", modulos=["reports", "metas"]))
            self.assertEqual(updated.role, "admin")
            self.assertEqual(access.effective_modules(updated), {"reports", "metas"})
            self.assertFalse(access.has_access(updated, "users", "manage"))
            self.assertFalse(access.has_access(updated, "notes", "operate"))

    def test_protected_root_and_profile_limits_are_preserved(self):
        denied = access.serialize_modules([], custom_admin=True)
        root = SimpleNamespace(username="adm", role="admin", module_access=denied)
        self.assertTrue(access.has_access(root, "users", "manage"))
        self.assertTrue(access.has_access(root, "expedicao"))
        for role in ["user", "viewer"]:
            current = SimpleNamespace(username="teste", role=role,
                module_access=access.serialize_modules(["users", "notes"], custom_admin=True))
            self.assertFalse(access.has_access(current, "users", "manage"))
            self.assertEqual(access.has_access(current, "notes", "operate"), role == "user")

    def test_scope_and_default_protected_profiles_remain_separate(self):
        self.assertEqual(access.request_scope("/expedicao/","GET"),("expedicao","view"))
        self.assertEqual(access.request_scope("/expedicao/futura/","POST"),("expedicao","operate"))
        self.assertEqual(access.request_scope("/metas/expedicao/","GET"),("metas","view"))
        for name,role,expected in [("adm","admin",True),("BIPE","user",False),("viewer_user","viewer",False)]:
            current = SimpleNamespace(username=name,role=role,module_access=None)
            self.assertTrue(access.is_protected_user(name))
            self.assertEqual(access.has_access(current,"expedicao"),expected)


class ExpedicaoSubmoduleTests(unittest.TestCase):
    setUp = ExpedicaoAccessTests.setUp
    tearDown = ExpedicaoAccessTests.tearDown
    def test_individual_modules_enforce_each_route_for_every_profile(self):
        routes = {"exp_pru":"/expedicao/exp-pru/", "relatorio_pru":"/expedicao/relatorio-pru/"}
        for role in ["admin", "user", "viewer"]:
            for selected in [[], ["exp_pru"], ["relatorio_pru"], ["exp_pru", "relatorio_pru"]]:
                raw = access.serialize_modules(selected, custom_admin=role == "admin")
                headers = {"X-Test-Role":role,"X-Test-Modules":raw}
                with self.subTest(role=role, modules=selected):
                    for module, route in routes.items():
                        response = self.client.get(route, headers=headers)
                        self.assertEqual(response.status_code, 200 if module in selected else 403)
                        if module in selected:
                            self.assertEqual(response.json()["modulo"], module)
                            self.assertEqual(response.headers["Cache-Control"], "no-store")
                    self.assertEqual(self.client.get("/expedicao/", headers=headers).status_code, 200 if selected else 403)
                    for module in routes:
                        self.assertEqual(access.permission_payload(SimpleNamespace(role=role,module_access=raw))["modules"][module], module in selected)
        for route in routes.values():
            self.assertEqual(self.client.get(route).status_code, 401)

    def test_legacy_permission_expands_and_resaving_only_one_revokes_other(self):
        for role in ["admin", "user", "viewer"]:
            with self.sessions() as db:
                old = '["expedicao", "!whatsapp_report"' + (', "!admin_modules_custom"' if role == "admin" else '') + ']'
                user = crud.create_user(db,"legacy_"+role,"senha_sintetica",role=role,module_access=old)
                self.assertEqual(access.effective_modules(user), access.EXPEDICAO_MODULES)
                updated = crud.update_faturista(db,user.id,schemas.FaturistaUpdate(
                    nome=user.username,ativo=True,modulos=["relatorio_pru"]))
                self.assertNotIn('"expedicao"',updated.module_access)
                self.assertEqual(access.effective_modules(updated), {"relatorio_pru"})
                updated = crud.update_faturista(db,user.id,schemas.FaturistaUpdate(
                    nome=user.username,ativo=True,modulos=["exp_pru"]))
                self.assertEqual(access.effective_modules(updated), {"exp_pru"})

    def test_scopes_include_future_child_operations_and_no_metas_overlap(self):
        for prefix,module in [("exp-pru","exp_pru"),("relatorio-pru","relatorio_pru")]:
            self.assertEqual(access.request_scope("/expedicao/"+prefix,"GET"),(module,"view"))
            self.assertEqual(access.request_scope("/expedicao/"+prefix+"/salvar/","POST"),(module,"operate"))
        self.assertEqual(access.request_scope("/metas/expedicao/","GET"),("metas","view"))
