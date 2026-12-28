"""Rotas autenticadas de Exp-PRU, seleções, Refresh e Relatório-PRU."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .access_control import has_access
from .database import get_db
from .expedicao_gate import get_gate_store
from .expedicao_service import list_movements, refresh_movements, save_selections


class ExpedicaoEntrada(BaseModel):
    modulo: str
    titulo: str


class SelecaoInput(BaseModel):
    id: str = Field(min_length=1, max_length=160)
    selecionado: bool
    versao: int = Field(ge=0)


class SelecoesInput(BaseModel):
    alteracoes: list[SelecaoInput] = Field(min_length=1, max_length=500)


def create_expedicao_router(authenticated, store_factory=get_gate_store):
    router = APIRouter(prefix="/expedicao", tags=["Expedição"])

    def allowed(module, action="view"):
        def dependency(user=Depends(authenticated)):
            if not has_access(user, module, action):
                raise HTTPException(403, "Acesso não autorizado a esta operação PRU.")
            return user
        return dependency

    @router.get("/exp-pru/movimentos/", summary="Consultar movimentos da portaria")
    def movements(response: Response, data_inicial: date | None = None, data_final: date | None = None,
                  busca: str | None = Query(None, max_length=200), pagina: int = Query(1, ge=1),
                  por_pagina: int = Query(100, ge=1, le=500),
                  user=Depends(allowed("exp_pru")), db: Session = Depends(get_db)):
        response.headers["Cache-Control"] = "no-store"
        return list_movements(db, store_factory(db), start=data_inicial, end=data_final,
                              search=busca, page=pagina, size=por_pagina)

    @router.get("/relatorio-pru/movimentos/", summary="Consultar somente movimentos selecionados e salvos")
    def report(response: Response, data_inicial: date | None = None, data_final: date | None = None,
               pagina: int = Query(1, ge=1), por_pagina: int = Query(100, ge=1, le=500),
               user=Depends(allowed("relatorio_pru")), db: Session = Depends(get_db)):
        response.headers["Cache-Control"] = "no-store"
        return list_movements(db, store_factory(db), start=data_inicial, end=data_final,
                              page=pagina, size=por_pagina, report=True)

    @router.put("/exp-pru/selecoes/", summary="Salvar flags do Relatório-PRU")
    def selections(payload: SelecoesInput, user=Depends(allowed("exp_pru", "operate")), db: Session = Depends(get_db)):
        return save_selections(db, store_factory(db), payload.alteracoes, user.username)

    @router.post("/exp-pru/refresh/", summary="Atualizar desde ontem às 00h até o clique")
    def refresh(user=Depends(allowed("exp_pru", "operate")), db: Session = Depends(get_db)):
        return refresh_movements(db, store_factory(db), user.username)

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
