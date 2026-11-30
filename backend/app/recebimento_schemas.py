from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RecebimentoFiltros(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bip_inicio: date | None = None
    bip_fim: date | None = None
    emissao_inicio: date | None = None
    emissao_fim: date | None = None
    gerado_em_cliente: datetime | None = None

    @model_validator(mode="after")
    def validar_periodos(self):
        for prefix, label in (("bip", "Bip"), ("emissao", "Emissão")):
            start, end = getattr(self, prefix + "_inicio"), getattr(self, prefix + "_fim")
            if bool(start) != bool(end):
                raise ValueError(f"Preencha as datas inicial e final de {label}.")
            if start and start > end:
                raise ValueError(f"A data inicial de {label} deve ser anterior ou igual à final.")
            if start and (start.year < 2000 or end.year > 2100):
                raise ValueError("Use datas entre 2000 e 2100.")
        if not self.bip_inicio and not self.emissao_inicio:
            raise ValueError("Preencha ao menos um período completo de Bip ou Emissão.")
        if self.gerado_em_cliente and self.gerado_em_cliente.tzinfo is None:
            raise ValueError("O horário do computador deve incluir o fuso horário.")
        return self

    @property
    def referencia(self):
        return "bip" if self.bip_inicio else "emissao"

    @property
    def inicio(self):
        return self.bip_inicio or self.emissao_inicio

    @property
    def fim(self):
        return self.bip_fim or self.emissao_fim


class RecebimentoRealizado(BaseModel):
    grupo: Literal["a1br", "a2br", "a2br_pru"]
    notas: int = Field(ge=0)
    toneladas: Decimal
    notas_sem_peso_valido: int = Field(ge=0)


class RecebimentoMeta(BaseModel):
    unidade: Literal["A1BR", "A2BR"]
    toneladas: Decimal | None
    dias_informados: int = Field(ge=0)
    dias_sem_meta: int = Field(ge=0)
    dias_com_ajuste: int = Field(ge=0)
    dias_meta_negativa: int = Field(ge=0)


class RecebimentoMensalUnidade(BaseModel):
    unidade: Literal["A1BR", "A2BR"]
    realizado_ton: Decimal
    notas: int = Field(ge=0)
    meta: RecebimentoMeta
    faltam_ton: Decimal | None
    excedente_ton: Decimal | None
    percentual: Decimal | None


class RecebimentoMes(BaseModel):
    ano: int
    mes: int
    realizado_inicio: date
    realizado_fim: date
    unidades: list[RecebimentoMensalUnidade]
    notas_nao_classificadas: int = Field(ge=0)
    notas_sem_peso_valido: int = Field(ge=0)


class RecebimentoRelatorio(BaseModel):
    referencia: Literal["bip", "emissao"]
    filtros: RecebimentoFiltros
    gerado_em: datetime
    previa: list[RecebimentoRealizado]
    metas_periodo: list[RecebimentoMeta]
    meses: list[RecebimentoMes]
    notas_nao_classificadas: int = Field(ge=0)
    notas_sem_peso_valido: int = Field(ge=0)
