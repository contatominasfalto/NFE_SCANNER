"""Consultas de leitura do histórico completo, sem alteração de esquema."""
import re

from sqlalchemy import String, cast, func, or_

from .models import AuditLog


def audit_page(db, page=1, page_size=100, search=None, upper_id=None):
    # Congelar o topo mantém as páginas e a exportação estáveis enquanto entram eventos.
    if upper_id is None:
        upper_id = db.query(func.max(AuditLog.id)).scalar() or 0
    query = db.query(AuditLog).filter(AuditLog.id <= upper_id)
    term = (search or "").strip()
    if term:
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        fields = [AuditLog.usuario, AuditLog.acao, AuditLog.area, AuditLog.entidade,
                  AuditLog.entidade_id, AuditLog.descricao, AuditLog.detalhes,
                  cast(AuditLog.id, String), cast(AuditLog.created_at, String)]
        predicates = [field.ilike(pattern, escape="\\") for field in fields]
        date_term = re.sub(r"\b(\d{2})/(\d{2})/(\d{4})\b", r"\3-\2-\1", escaped)
        if date_term != escaped:
            predicates.append(cast(AuditLog.created_at, String).ilike(f"%{date_term}%", escape="\\"))
        query = query.filter(or_(*predicates))
    total = query.count()
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, pages)
    items = (query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
             .offset((page - 1) * page_size).limit(page_size).all())
    return {"itens": items, "total": total, "pagina": page,
            "por_pagina": page_size, "paginas": pages, "ate_id": upper_id}
