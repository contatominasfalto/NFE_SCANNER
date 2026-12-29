"""XLSX do Relatório-PRU: seleções salvas, filtro aplicado e todas as páginas."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO

from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .expedicao_gate import DECIMALS, TIMESTAMPS, local_timestamp
from .expedicao_service import list_movements
from .time_utils import local_now

MAX_EXPORT_ROWS = 50_000
LABELS = {
    "id":"ID", "rfid":"RFID", "document":"Documento", "relateddocumentcodes":"Documentos relacionados",
    "entrancegatedate":"Entrada na portaria", "entrancegateuser":"Usuário entrada", "productlot":"Lote",
    "address":"Endereço", "truck":"Placa", "sequencydaygate":"Sequência do dia", "owner":"Proprietário",
    "product":"Produto", "weight":"Peso", "weighttruck":"Peso do veículo", "stockchangeweight":"Peso movimento estoque",
    "documentweight":"Peso do documento", "weightdifference":"Diferença de peso", "processtype":"Tipo de processo",
    "operationauthorizeduser":"Usuário autorização", "operationauthorizeddate":"Data autorização",
    "entrancebalancedate":"Entrada balança", "entranceequipment":"Equipamento entrada", "entrancewasautomatic":"Entrada automática",
    "exitbalancedate":"Saída balança", "exitequipment":"Equipamento saída", "exitwasautomatic":"Saída automática",
    "carrier":"Transportador", "receiver":"Destinatário", "ticketsweight":"Peso tickets", "integrationerpdocs":"Documentos ERP",
    "importorigin":"Origem", "dockey":"Chave documento", "shipment":"Remessa", "hasschedule":"Agendado", "schedule":"Agendamento", "key":"Data",
}
LEADING = ["document", "entrancegatedate", "truck", "product", "weight", "carrier", "receiver"]
NUMBER_FIELDS = {field.lower() for field in DECIMALS}
DATE_FIELDS = {field.lower() for field in TIMESTAMPS}


def xlsx_cell(sheet, value, field=None, header=False):
    cell = WriteOnlyCell(sheet)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if header:
        cell.font = Font(bold=True, color="704200")
        cell.fill = PatternFill("solid", fgColor="FFF2DE")
    if value is None:
        return cell
    if field in NUMBER_FIELDS or field == "peso_total":
        try:
            number = Decimal(str(value))
            if not number.is_finite():
                raise ValueError()
        except (ValueError, InvalidOperation):
            raise HTTPException(409, "Há um peso inválido no relatório. Confira a origem antes de exportar.") from None
        # Excel suporta 15 algarismos significativos; numeros maiores ficam como
        # texto para conservar a precisao, tal como IDs/documentos.
        if len(number.normalize().as_tuple().digits) <= 15:
            cell.value = number
            cell.number_format = "#,##0.###############"
            return cell
        value = format(number, "f")
    elif field in DATE_FIELDS:
        cell.value = local_timestamp(value)
        cell.number_format = "dd/mm/yyyy hh:mm:ss"
        return cell
    elif field == "key":
        try:
            cell.value = date.fromisoformat(str(value)[:10])
            cell.number_format = "dd/mm/yyyy"
            return cell
        except ValueError:
            pass
    elif isinstance(value, (int, float)):
        # Contagens do resumo sao numericas. Identificadores dos movimentos
        # usam field preenchido e devem permanecer texto.
        if field is None:
            cell.value = value
            return cell
    cell.value = ILLEGAL_CHARACTERS_RE.sub("", str(value))
    cell.data_type = "s"  # inclusive textos iniciados por =, +, - ou @
    cell.number_format = "@"
    return cell


def build_report_excel(db, store, start=None, end=None, reference=None):
    now = local_now()
    reference = local_timestamp(reference) if reference else now
    if reference > now:
        raise HTTPException(422, "A referência da exportação não pode estar no futuro.")
    data = list_movements(db, store, start=start, end=end, report=True,
                          size=MAX_EXPORT_ROWS+1, now=reference)
    if data["total"] > MAX_EXPORT_ROWS:
        raise HTTPException(413, "O Excel permite até 50.000 registros por exportação. Reduza o período e pesquise novamente.")
    columns = [key for key in LEADING if key in data["colunas"]] + [key for key in data["colunas"] if key not in LEADING]
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Relatório-PRU")
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{data['total']+1}"
    for index, key in enumerate(columns, 1):
        sheet.column_dimensions[get_column_letter(index)].width = 40 if key in {"carrier","receiver","product"} else 25
    sheet.append([xlsx_cell(sheet, LABELS.get(key, key), header=True) for key in columns])
    for item in data["itens"]:
        sheet.append([xlsx_cell(sheet, item["dados"].get(key), field=key) for key in columns])
    summary = book.create_sheet("Resumo")
    summary.column_dimensions["A"].width = 30
    summary.column_dimensions["B"].width = 70
    summary.append([xlsx_cell(summary,"Informação",header=True),xlsx_cell(summary,"Valor",header=True)])
    for label, value, field in [
        ("Início do filtro",data["inicio"],"entrancegatedate"),
        ("Fim do filtro (corte)",data["fim"],"entrancegatedate"),
        ("Referência da consulta",data["referencia"],"entrancegatedate"),
        ("Fuso horário","America/Sao_Paulo",None),
        ("Registros",data["total"],None),
        ("Peso total",data["peso_total"],"peso_total"),
        ("Unidade dos pesos","Mesma unidade da origem KMM; sem conversão.",None),
        ("Seleções","Somente registros marcados e salvos.",None),
    ]:
        summary.append([xlsx_cell(summary,label),xlsx_cell(summary,value,field)])
    output = BytesIO()
    book.save(output)
    output.seek(0)
    final_day = end or reference.date()
    filename = f"relatorio_pru_{data['inicio'][:10]}_{final_day.isoformat()}.xlsx"
    return output, filename
