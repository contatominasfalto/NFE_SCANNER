"""Exportação somente leitura dos usuários e seus módulos efetivos."""
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from .access_control import MODULES, PROFILE_LABELS, effective_modules, has_access, normalize_profile
from .database import get_db
from .models import User
from .time_utils import local_now

MODULE_LABELS = {
    "notes":"Notas Fiscais", "reports":"Relatório Standard", "tme":"Relatório TME",
    "tmac":"Relatório TMAC", "tphb":"Relatório TPHB", "tphe":"Relatório TPHE",
    "users":"Usuários", "audit":"Rastreabilidade", "swagger":"Swagger API", "metas":"Metas",
    "whatsapp_report":"Relatório WhatsApp", "exp_pru":"Expedição/Expedição-PRU",
    "relatorio_pru":"Expedição/Relatório-PRU",
}


def text_cell(sheet, value, header=False):
    cell = WriteOnlyCell(sheet, ILLEGAL_CHARACTERS_RE.sub("", str(value)))
    cell.data_type = "s"  # Nomes iniciados por =, +, - ou @ nunca viram fórmulas.
    cell.alignment = Alignment(vertical="center", wrap_text=True)
    if header:
        cell.font = Font(bold=True, color="704200")
        cell.fill = PatternFill("solid", fgColor="FFF2DE")
    return cell


def build_users_excel(db):
    # Seleção explícita: hash de senha e salt não são sequer consultados.
    order = case((User.username == "adm", 0), (User.username == "BIPE", 1),
                 (User.username == "viewer_user", 2), else_=3)
    users = db.execute(select(User.username, User.role, User.active, User.module_access)
                       .order_by(order, User.username)).all()
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Usuários e acessos")
    headers = ["Usuário", "Perfil", "Situação", "Módulos permitidos"] + [MODULE_LABELS[key] for key in MODULES]
    sheet.freeze_panes = "D2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(users)+1}"
    for index in range(1, len(headers)+1):
        sheet.column_dimensions[get_column_letter(index)].width = 65 if index == 4 else 30 if index == 1 else 24
    sheet.append([text_cell(sheet, value, True) for value in headers])
    for user in users:
        modules = effective_modules(user)
        values = [user.username, PROFILE_LABELS[normalize_profile(user.role)],
                  "Ativo" if user.active else "Inativo",
                  "; ".join(MODULE_LABELS[key] for key in MODULES if key in modules) or "Nenhum módulo"]
        values += ["Sim" if key in modules else "Não" for key in MODULES]
        sheet.append([text_cell(sheet, value) for value in values])
    summary = book.create_sheet("Resumo")
    summary.column_dimensions["A"].width = 28
    summary.column_dimensions["B"].width = 85
    reference = local_now()
    for label, value in [
        ("Informação", "Valor"), ("Gerado em (Brasília)", reference.strftime("%d/%m/%Y %H:%M:%S")),
        ("Total de usuários", len(users)), ("Ativos", sum(bool(user.active) for user in users)),
        ("Inativos", sum(not user.active for user in users)),
        ("Critério", "Todos os usuários, inclusive inativos; módulos efetivos, iguais aos da Gestão de usuários."),
        ("Permissões", "Sim indica módulo permitido. O perfil define as operações; conta inativa não pode entrar."),
    ]:
        summary.append([text_cell(summary, label), text_cell(summary, value)])
    output = BytesIO()
    book.save(output)
    output.seek(0)
    return output, f"usuarios_acessos_{reference:%Y%m%d_%H%M%S}.xlsx"


def create_users_excel_router(authenticated):
    router = APIRouter(tags=["Faturistas"])

    @router.get("/faturistas/exportar/excel/", summary="Exportar usuários e seus módulos permitidos")
    def export(user=Depends(authenticated), db: Session = Depends(get_db)):
        if not has_access(user, "users", "download"):
            raise HTTPException(403, "Sem permissão para exportar usuários.")
        content, filename = build_users_excel(db)
        return StreamingResponse(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                 headers={"Content-Disposition":f'attachment; filename="{filename}"', "Cache-Control":"no-store"})

    return router
