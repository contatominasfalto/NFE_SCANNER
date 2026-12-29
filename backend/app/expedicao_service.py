"""Listagem Gate e seleção compartilhada, preservada entre atualizações."""
from datetime import date, datetime, timedelta
from decimal import Decimal
import logging

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .expedicao_gate import FIELDS, fetch_kmm, local_timestamp, period
from .expedicao_models import ExpPruSelecao
from .models import AuditLog
from .time_utils import local_now

logger = logging.getLogger(__name__)


def cell(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, datetime):
        return local_timestamp(value).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def list_movements(db, store, *, start=None, end=None, search=None, page=1, size=100, report=False, now=None):
    now = now or local_now()
    if not report and ((end or now.date()) - (start or now.date())).days > 1:
        raise HTTPException(422, "No Expedição-PRU, a diferença entre a data inicial e a final deve ser de no máximo 1 dia.")
    beginning, cutoff, inclusive = period(start, end, now)
    selected_ids = db.scalars(select(ExpPruSelecao.gate_id).where(ExpPruSelecao.selecionado.is_(True))).all() if report else None
    try:
        rows, total, weight = store.list(beginning, cutoff, inclusive, search, page, size, selected_ids)
    except SQLAlchemyError:
        raise HTTPException(503, "Não foi possível consultar a tabela Gate. Tente novamente.") from None
    ids = [str(row["id"]) for row in rows]
    if any(row["id"] is None or not str(row["id"]).strip() or len(str(row["id"])) > 160 for row in rows) or len(ids) != len(set(ids)):
        raise HTTPException(409, "A origem contém IDs vazios, inválidos ou duplicados e precisa ser conferida.")
    selections = {row.gate_id: row for row in db.scalars(select(ExpPruSelecao).where(ExpPruSelecao.gate_id.in_(ids))).all()} if ids else {}
    items = []
    for row in rows:
        row = {key: cell(value) for key, value in row.items()}
        gate_id = str(row["id"])
        selection = selections.get(gate_id)
        items.append({"id": gate_id, "selecionado": bool(selection and selection.selecionado),
                      "versao": selection.versao if selection else 0, "dados": row})
    return {"itens": items, "total": total, "peso_total": format(Decimal(str(weight)), "f"), "pagina": page, "por_pagina": size,
            "paginas": max(1, (total+size-1)//size), "inicio": beginning.isoformat(), "fim": cutoff.isoformat(),
            "referencia": now.isoformat(), "colunas": [field.lower() for field in FIELDS] + ["key"]}


def save_selections(db, store, changes, username):
    ids = [item.id for item in changes]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Não repita o mesmo registro no salvamento.")
    try:
        found = store.find_ids(ids)
    except SQLAlchemyError:
        raise HTTPException(503, "A origem Gate está indisponível. As seleções não foram alteradas.") from None
    if found != set(ids):
        raise HTTPException(409, "Alguns movimentos não existem mais na origem. Recarregue antes de salvar.")
    now = local_now()
    try:
        for item in changes:
            if item.versao == 0:
                db.add(ExpPruSelecao(gate_id=item.id, selecionado=item.selecionado, versao=1,
                                    atualizado_em=now, atualizado_por=username))
            else:
                result = db.execute(update(ExpPruSelecao).where(
                    ExpPruSelecao.gate_id == item.id, ExpPruSelecao.versao == item.versao).values(
                    selecionado=item.selecionado, versao=item.versao+1, atualizado_em=now, atualizado_por=username))
                if result.rowcount != 1:
                    raise HTTPException(409, "Outro usuário alterou uma seleção. Recarregue e confira as flags antes de salvar.")
        db.add(AuditLog(usuario=username, acao="Salvou seleções PRU", area="Expedição",
                        entidade="ExpPruSelecao", descricao=f"Salvou {len(changes)} seleção(ões) para Relatório-PRU.",
                        detalhes=f"Marcados: {sum(item.selecionado for item in changes)} | Desmarcados: {sum(not item.selecionado for item in changes)}"))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Outro usuário alterou uma seleção. Recarregue e confira as flags.") from None
    except Exception:
        db.rollback()
        raise
    return {"salvos": len(changes), "referencia": now.isoformat(),
            "versoes": {item.id: item.versao+1 for item in changes}}


def refresh_movements(db, store, username, now=None, fetcher=fetch_kmm):
    now = now or local_now()
    beginning = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    if not store.writable:
        raise HTTPException(503, "Refresh bloqueado: a origem está em modo de leitura.")
    rows = fetcher(beginning, now)
    try:
        inserted, updated = store.upsert(rows)
    except SQLAlchemyError:
        raise HTTPException(503, "A atualização Gate falhou e foi desfeita. Nenhuma seleção foi alterada.") from None
    # Dois bancos: a atualizacao da origem nao e desfeita se a auditoria local falhar.
    warning = None
    try:
        db.add(AuditLog(usuario=username, acao="Atualizou movimentos PRU", area="Expedição",
                        entidade="KmmGateReport", descricao=f"Refresh: {inserted} incluídos e {updated} atualizados.",
                        detalhes=f"De {beginning.isoformat()} até {now.isoformat()} (Brasília)."))
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("Refresh PRU concluido; auditoria local indisponivel")
        warning = "Movimentos atualizados, mas não foi possível registrar a auditoria. Avise o administrador."
    return {"inseridos": inserted, "atualizados": updated, "inicio": beginning.isoformat(),
            "fim": now.isoformat(), "aviso": warning}
