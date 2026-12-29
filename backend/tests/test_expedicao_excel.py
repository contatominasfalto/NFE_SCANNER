"""Arquivo XLSX, filtros, todas as páginas, permissões e textos seguros."""
from datetime import date
from decimal import Decimal
import importlib
from io import BytesIO
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

import test_expedicao_integration as fixture
from metas_fixture import PACKAGE

excel = importlib.import_module(f"{PACKAGE}.expedicao_excel")


class ExpedicaoExcelTests(unittest.TestCase):
    def setUp(self):
        fixture.ExpedicaoIntegrationTests.setUp(self)
        self.excel_clock = patch.object(excel,"local_now",return_value=fixture.NOW)
        self.excel_clock.start()

    def tearDown(self):
        self.excel_clock.stop()
        fixture.ExpedicaoIntegrationTests.tearDown(self)

    def select(self, ids):
        with self.sessions() as db:
            db.add_all([fixture.selection.ExpPruSelecao(gate_id=id,selecionado=True,versao=1,atualizado_por="teste") for id in ids])
            db.commit()

    def export(self, params=None, role="user", modules="relatorio_pru"):
        return self.client.get("/expedicao/relatorio-pru/exportar/excel/",params=params,
            headers={"X-Test-Role":role,"X-Test-Modules":modules})

    def test_exports_all_pages_and_total_with_saved_selections_only(self):
        extra=[{"id":f"extra{i}","document":f"00{i}","entrancegatedate":fixture.NOW,
                "weight":Decimal("1.25"),"product":"AREIA","key":fixture.NOW.date()} for i in range(105)]
        with self.engine.begin() as connection:connection.execute(self.table.insert(),extra)
        self.select(["1","2","4"]+[row["id"] for row in extra])
        response=self.export()
        self.assertEqual(response.status_code,200)
        self.assertIn("spreadsheetml",response.headers["content-type"])
        self.assertIn("relatorio_pru_2026-12-28_2026-12-28.xlsx",response.headers["content-disposition"])
        self.assertEqual(response.headers["cache-control"],"no-store")
        book=load_workbook(BytesIO(response.content))
        sheet=book["Relatório-PRU"]
        self.assertEqual(sheet.max_row,108)  # cabeçalho + 107 registros, mais de uma página
        headers=[cell.value for cell in sheet[1]]
        self.assertEqual(headers,["Documento","Entrada na portaria","Placa","Produto","Peso","Transportador","Entrada balança"])
        self.assertNotIn("Select",headers)
        documents={row[0].value for row in list(sheet.rows)[1:]}
        self.assertNotIn("0003",documents)  # nao selecionado, outro dia
        self.assertNotIn("0004",documents)  # entrada apos a referencia
        self.assertEqual(sheet.freeze_panes,"A2")
        summary={row[0].value:row[1].value for row in list(book["Resumo"].rows)[1:]}
        self.assertEqual(summary["Registros"],107)
        self.assertEqual(Decimal(str(summary["Peso total"])),Decimal("72261.375"))

    def test_export_uses_report_period_and_applied_reference(self):
        self.select(["1","2","3"])
        response=self.export({"data_inicial":"2026-12-27","data_final":"2026-12-27"})
        book=load_workbook(BytesIO(response.content))
        self.assertEqual(book["Relatório-PRU"].max_row,2)
        self.assertEqual(book["Relatório-PRU"]["A2"].value,"0003")
        response=self.export({"data_inicial":"2026-12-28","data_final":"2026-12-28","referencia":"2026-12-28T14:00:00+00:00"})
        book=load_workbook(BytesIO(response.content))
        self.assertEqual(book["Relatório-PRU"].max_row,2)  # referencia 11:00 em Brasilia
        self.assertEqual(book["Relatório-PRU"]["A2"].value,"0001")

    def test_document_identifiers_and_formula_like_text_remain_literal(self):
        with self.engine.begin() as connection:
            connection.execute(self.table.update().where(self.table.c.id=="1").values(document="=1+1",product="@SUM(A1:A2)"))
        self.select(["1"])
        book=load_workbook(BytesIO(self.export().content),data_only=False)
        sheet=book["Relatório-PRU"]
        self.assertEqual(sheet["A2"].value,"=1+1")
        self.assertEqual(sheet["A2"].data_type,"s")
        self.assertEqual(sheet["D2"].value,"@SUM(A1:A2)")
        self.assertTrue(all(cell.data_type!="f" for row in sheet for cell in row))
        # Pesos usam celulas numericas, nao formulas ou textos localizados.
        self.assertEqual(sheet["E2"].data_type,"n")
        self.assertEqual(Decimal(str(sheet["E2"].value)),Decimal("37130.125"))

    def test_long_ids_and_precision_above_excel_limit_are_not_lost(self):
        from openpyxl import Workbook
        book=Workbook(write_only=True);sheet=book.create_sheet("teste")
        sheet.append([excel.xlsx_cell(sheet,"0001234567890123456789","id"),
                      excel.xlsx_cell(sheet,"1234567890123456.123456789","weight")])
        output=BytesIO();book.save(output)
        read=load_workbook(BytesIO(output.getvalue()))["teste"]
        self.assertEqual(read["A1"].value,"0001234567890123456789")
        self.assertEqual(read["B1"].value,"1234567890123456.123456789")
        self.assertEqual(read["B1"].data_type,"s")

    def test_empty_report_exports_headers_and_zero_summary(self):
        book=load_workbook(BytesIO(self.export().content))
        self.assertEqual(book["Relatório-PRU"].max_row,1)
        summary={r[0].value:r[1].value for r in list(book["Resumo"].rows)[1:]}
        self.assertEqual(summary["Registros"],0)
        self.assertEqual(summary["Peso total"],0)

    def test_permissions_and_dates_are_enforced_without_writing(self):
        self.assertEqual(self.client.get("/expedicao/relatorio-pru/exportar/excel/").status_code,401)
        for role in ["admin","user","viewer"]:
            self.assertEqual(self.export(role=role).status_code,200)
            self.assertEqual(self.export(role=role,modules="exp_pru").status_code,403)
        self.assertEqual(self.export({"data_inicial":"2026-12-29","data_final":"2026-12-29"}).status_code,422)
        self.assertEqual(self.export({"referencia":"2026-12-29T00:00:00"}).status_code,422)
        self.assertEqual(fixture.access.request_scope("/expedicao/relatorio-pru/exportar/excel/","GET"),("relatorio_pru","download"))

    def test_export_limit_returns_error_instead_of_partial_file(self):
        self.select(["1","2"])
        with patch.object(excel,"MAX_EXPORT_ROWS",1):
            response=self.export()
        self.assertEqual(response.status_code,413)
