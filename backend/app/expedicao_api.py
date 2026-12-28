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

    @router.get("/exp-pru/", response_model=ExpedicaoEntrada, summary="Acessar Exp-PRU")
    def exp_pru(response: Response, user=Depends(authenticated)):
        if not has_access(user, "exp_pru", "view"):
            raise HTTPException(403, "Acesso não autorizado a Exp-PRU.")
        response.headers["Cache-Control"] = "no-store"
        return {"modulo": "exp_pru", "titulo": "Exp-PRU"}

    @router.get("/relatorio-pru/", response_model=ExpedicaoEntrada, summary="Acessar Relatório-PRU")
    def relatorio_pru(response: Response, user=Depends(authenticated)):
        if not has_access(user, "relatorio_pru", "view"):
            raise HTTPException(403, "Acesso não autorizado a Relatório-PRU.")
        response.headers["Cache-Control"] = "no-store"
        return {"modulo": "relatorio_pru", "titulo": "Relatório-PRU"}

    return router
