"""Seleções do painel: separadas da tabela alimentada pelo HOP."""
from sqlalchemy import Boolean, Column, DateTime, Integer, String

from .database import Base
from .time_utils import local_now


class ExpPruSelecao(Base):
    __tablename__ = "exp_pru_selecoes"

    gate_id = Column(String(160), primary_key=True)
    selecionado = Column(Boolean, nullable=False, default=False)
    versao = Column(Integer, nullable=False, default=1)
    atualizado_em = Column(DateTime, nullable=False, default=local_now)
    atualizado_por = Column(String(100), nullable=False)
