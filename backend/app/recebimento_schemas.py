from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .time_utils import SAO_PAULO_TZ, local_now


class RecebimentoFiltros(BaseModel):
    """Instantaneo diario por Bip; nenhum filtro manual de datas ou emissao."""
    model_config = ConfigDict(extra="forbid")
    referencia_em: datetime = Field(default_factory=lambda: local_now().replace(tzinfo=SAO_PAULO_TZ))

    @model_validator(mode="after")
    def validar_referencia(self):
        if self.referencia_em.tzinfo is None:
            raise ValueError("Informe o instante do clique com fuso horario.")
        self.referencia_em = self.referencia_em.astimezone(SAO_PAULO_TZ)
        if not 2000 <= self.referencia_em.year <= 2100:
            raise ValueError("Use uma referencia entre 2000 e 2100.")
        return self

    @property
    def inicio(self):
        return self.referencia_em.date()

    @property
    def fim(self):
        return self.inicio


class RecebimentoRealizado(BaseModel):
    grupo: Literal["a1br", "a2br", "a2br_pru"]
    notas: int = Field(ge=0)
    toneladas: Decimal
    notas_sem_peso_valido: int = Field(ge=0)


class RecebimentoTotal(BaseModel):
    notas: int = Field(ge=0)
    toneladas: Decimal


class RecebimentoMeta(BaseModel):
    unidade: Literal["A1BR", "A2BR"]
    toneladas: Decimal | None
    dias_informados: int = Field(ge=0)
    dias_sem_meta: int = Field(ge=0)
    dias_com_ajuste: int = Field(ge=0)
    dias_meta_negativa: int = Field(ge=0)


class RecebimentoMetaDia(RecebimentoMeta):
    realizado_ton: Decimal
    saldo_ton: Decimal | None
    pendente_ton: Decimal | None
    meta_batida: bool


class RecebimentoMensalUnidade(BaseModel):
    unidade: Literal["A1BR", "A2BR"]
    realizado_ton: Decimal
    notas: int = Field(ge=0)
    meta: RecebimentoMeta
    faltam_ton: Decimal | None
    excedente_ton: Decimal | None
    percentual: Decimal | None


class RecebimentoComparacaoTotal(BaseModel):
    notas: int = Field(ge=0)
    realizado_ton: Decimal
    meta_ton: Decimal | None
    saldo_ton: Decimal | None
    percentual: Decimal | None
    metas_sem_meta: int = Field(ge=0)


class RecebimentoMes(BaseModel):
    ano: int
    mes: int
    realizado_inicio: date
    realizado_fim: date
    unidades: list[RecebimentoMensalUnidade]
    total: RecebimentoComparacaoTotal
    notas_nao_classificadas: int = Field(ge=0)
    notas_sem_peso_valido: int = Field(ge=0)


class RecebimentoRelatorio(BaseModel):
    referencia: Literal["bip"]
    filtros: RecebimentoFiltros
    gerado_em: datetime
    previa: list[RecebimentoRealizado]
    total_dia: RecebimentoTotal
    metas_periodo: list[RecebimentoMetaDia]
    total_meta_dia: Decimal | None
    total_pendente_dia: Decimal | None
    total_excedente_dia: Decimal | None
    meta_dia_batida: bool
    meses: list[RecebimentoMes]
    notas_nao_classificadas: int = Field(ge=0)
    notas_sem_peso_valido: int = Field(ge=0)
