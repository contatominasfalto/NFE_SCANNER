"""Excel de usuários: permissões efetivas, dados seguros e ausência de escrita."""
import importlib
from io import BytesIO
from types import SimpleNamespace
import unittest

from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import event, select

from metas_fixture import PACKAGE, access, create_fixture, models

module = importlib.import_module(f"{PACKAGE}.users_excel")


class UsersExcelTests(unittest.TestCase):
    def setUp(self):
        self.app, self.engine, self.sessions = create_fixture()
        models.User.__table__.create(self.engine)

        def authenticated(request: Request):
            role = request.headers.get("X-Test-Role")
            if not role:
                raise HTTPException(401)
            return SimpleNamespace(username="operador", role=role,
                module_access=access.serialize_modules(request.headers.get("X-Test-Modules", "users").split(","), custom_admin=True))

        self.app.include_router(module.create_users_excel_router(authenticated))
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def add(self, username, role="user", modules=None, active=True):
        with self.sessions() as db:
            db.add(models.User(username=username,role=role,module_access=modules,active=active,
                               password_hash="HASH_NUNCA_EXPORTAR",salt="SALT_NUNCA_EXPORTAR"))
            db.commit()

    def export(self, role="admin", modules="users"):
        return self.client.get("/faturistas/exportar/excel/",headers={"X-Test-Role":role,"X-Test-Modules":modules})

    def test_all_users_including_inactive_and_effective_permissions(self):
        self.add("adm","admin",access.serialize_modules([],custom_admin=True))
        self.add("limitado","admin",access.serialize_modules(["notes"],custom_admin=True),False)
        self.add("legado","user",'["expedicao"]')
        self.add("padrao")
        response=self.export();self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["cache-control"],"no-store")
        book=load_workbook(BytesIO(response.content));sheet=book["Usuários e acessos"]
        headers=[c.value for c in sheet[1]];rows={row[0].value:[c.value for c in row] for row in list(sheet.rows)[1:]}
        self.assertEqual(len(rows),4)
        self.assertEqual(rows["limitado"][:3],["limitado","Admin","Inativo"])
        self.assertEqual(rows["limitado"][headers.index("Notas Fiscais")],"Sim")
        self.assertEqual(rows["limitado"][headers.index("Usuários")],"Não")
        self.assertEqual(rows["adm"][headers.index("Usuários")],"Sim")
        self.assertEqual(rows["legado"][headers.index("Expedição/Expedição-PRU")],"Sim")
        self.assertEqual(rows["legado"][headers.index("Expedição/Relatório-PRU")],"Sim")
        self.assertEqual(rows["padrao"][1],"Standard")
        self.assertEqual(sheet.freeze_panes,"D2")
        self.assertTrue(sheet.auto_filter.ref)

    def test_authentication_and_module_required_for_every_profile(self):
        self.assertEqual(self.client.get("/faturistas/exportar/excel/").status_code,401)
        for role in ["admin","user","viewer"]:
            self.assertEqual(self.export(role).status_code,200)
            self.assertEqual(self.export(role,"notes").status_code,403)
        self.assertEqual(access.request_scope("/faturistas/exportar/excel/","GET"),("users","download"))
        viewer=SimpleNamespace(username="consulta",role="viewer",module_access='["users"]')
        self.assertFalse(access.has_access(viewer,"users","manage"))

    def test_no_passwords_or_salts_queried_exported_or_changes_written(self):
        self.add("teste")
        statements=[]
        def record(conn,cursor,statement,parameters,context,executemany):
            statements.append(statement.lower())
        event.listen(self.engine,"before_cursor_execute",record)
        try:response=self.export()
        finally:event.remove(self.engine,"before_cursor_execute",record)
        self.assertTrue(statements)
        self.assertTrue(all(s.lstrip().startswith("select") for s in statements))
        self.assertTrue(all("password_hash" not in s and "salt" not in s for s in statements))
        book=load_workbook(BytesIO(response.content))
        values=" ".join(str(c.value) for sheet in book for row in sheet for c in row)
        self.assertNotIn("HASH_NUNCA_EXPORTAR",values);self.assertNotIn("SALT_NUNCA_EXPORTAR",values)
        with self.sessions() as db:self.assertEqual(len(db.scalars(select(models.User)).all()),1)

    def test_formula_like_username_stays_literal(self):
        self.add("=1+1")
        book=load_workbook(BytesIO(self.export().content),data_only=False)
        self.assertEqual(book["Usuários e acessos"]["A2"].value,"=1+1")
        self.assertEqual(book["Usuários e acessos"]["A2"].data_type,"s")
        self.assertTrue(all(c.data_type!="f" for sheet in book for row in sheet for c in row))

    def test_empty_table_exports_headers(self):
        book=load_workbook(BytesIO(self.export().content))
        self.assertEqual(book["Usuários e acessos"].max_row,1)
        self.assertEqual(book["Usuários e acessos"].max_column,4+len(access.MODULES))
