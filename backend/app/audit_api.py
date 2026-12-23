from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .access_control import has_access
from .audit_service import audit_page
from .database import get_db
from .schemas import AuditLogResponse


class AuditPage(BaseModel):
    itens: list[AuditLogResponse]
    total: int
    pagina: int
    por_pagina: int
    paginas: int
    ate_id: int


def create_audit_router(authenticated):
    router = APIRouter(prefix="/auditoria", tags=["Sistema"])

    @router.get("/pagina/", response_model=AuditPage, summary="Pesquisar todo o histórico de rastreabilidade")
    def list_page(response: Response,
                  pagina: int = Query(1, ge=1),
                  por_pagina: int = Query(100, ge=1, le=500),
                  busca: str | None = Query(None, max_length=200),
                  ate_id: int | None = Query(None, ge=0),
                  user=Depends(authenticated), db: Session = Depends(get_db)):
        if not has_access(user, "audit", "view"):
            raise HTTPException(403, "Acesso não autorizado à rastreabilidade.")
        response.headers["Cache-Control"] = "no-store"
        return audit_page(db, pagina, por_pagina, busca, ate_id)

    return router
