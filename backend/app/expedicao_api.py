"""Entrada do módulo Expedição. Operações serão definidas em etapas futuras."""
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from .access_control import has_access


class ExpedicaoEntrada(BaseModel):
    modulo: str
    titulo: str


def create_expedicao_router(authenticated):
    router = APIRouter(prefix="/expedicao", tags=["Expedição"])

    @router.get("/", response_model=ExpedicaoEntrada, summary="Acessar módulo Expedição")
    def entry(response: Response, user=Depends(authenticated)):
        if not has_access(user, "expedicao", "view"):
            raise HTTPException(403, "Acesso não autorizado ao módulo Expedição.")
        response.headers["Cache-Control"] = "no-store"
        return {"modulo": "expedicao", "titulo": "Expedição"}

    return router
