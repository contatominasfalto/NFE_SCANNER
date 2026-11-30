"""Acompanhamento de recebimento: consultas agregadas, sem gravacoes."""

import re
import unicodedata
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import Numeric, and_, case, cast, extract, func, or_

from .metas_models import MetaDia, MetaMes
from .models import NotaFiscal
from .recebimento_schemas import RecebimentoFiltros
from .time_utils import SAO_PAULO_TZ, local_now


GROUPS = ("a1br", "a2br", "a2br_pru")
ZERO = Decimal("0")


def round_ton(value):
    return value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def normalize(value):
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def classify_product(product, location):
    # Nomes explicitamente reconhecidos; outros materiais nao entram por aproximacao.
    name, place = normalize(product), normalize(location)
    a1 = name in {"AREIA1DEBRUCUTU", "AREIA1BRUCUTU", "A1BR"}
    a2 = name in {"AREIA2DEBRUCUTU", "AREIA2BRUCUTU", "A2BR"}
    if a1 and place == "CDMA":
        return "a1br"
    if a2 and place in {"CDMA", "PRU"}:
        return "a2br_pru" if place == "PRU" else "a2br"
    return None


def next_month(value):
    return date(value.year + (value.month == 12), value.month % 12 + 1, 1)


def month_starts(start, end):
    cursor = start.replace(day=1)
    while cursor <= end:
        yield cursor
        cursor = next_month(cursor)


def date_conditions(column, start, end):
    return (column >= datetime.combine(start, time.min), column < datetime.combine(end + timedelta(days=1), time.min))


def aggregate_notes(db, filters, *, monthly=False):
    reference = NotaFiscal.data_cadastro if filters.referencia == "bip" else NotaFiscal.data_emissao
    columns = [NotaFiscal.produto, NotaFiscal.local]
    if monthly:
        columns += [extract("year", reference).label("ano"), extract("month", reference).label("mes")]
    valid_weight = and_(NotaFiscal.quantidade.is_not(None), NotaFiscal.quantidade >= 0, NotaFiscal.quantidade < float("inf"))
    query = db.query(
        *columns,
        func.count(NotaFiscal.id).label("notas"),
        func.sum(case((valid_weight, cast(NotaFiscal.quantidade, Numeric(30, 6))), else_=0)).label("kg"),
        func.sum(case((valid_weight, 0), else_=1)).label("sem_peso"),
    ).filter(
        or_(NotaFiscal.erro_salvamento.is_(False), NotaFiscal.erro_salvamento.is_(None)),
        func.upper(func.trim(func.coalesce(NotaFiscal.numero_nf, ""))) != "ERRO",
    )
    for prefix, column in (("bip", NotaFiscal.data_cadastro), ("emissao", NotaFiscal.data_emissao)):
        start, end = getattr(filters, prefix + "_inicio"), getattr(filters, prefix + "_fim")
        if start:
            if monthly and prefix == filters.referencia:
                start = start.replace(day=1)
            query = query.filter(*date_conditions(column, start, end))
    return query.group_by(*columns).all()


def grouped_totals(rows):
    result = {key: {"grupo": key, "notas": 0, "toneladas": ZERO, "notas_sem_peso_valido": 0} for key in GROUPS}
    unknown = 0
    for row in rows:
        group = classify_product(row.produto, row.local)
        if not group:
            # Registros de erro antigos podem nao ter o flag preenchido.
            if normalize(row.produto) != "ERRO":
                unknown += row.notas
            continue
        item = result[group]
        item["notas"] += row.notas
        item["toneladas"] += Decimal(str(row.kg or 0)) / Decimal("1000")
        item["notas_sem_peso_valido"] += int(row.sem_peso or 0)
    # Manter precisao integral ate a comparacao e arredondar apenas na resposta.
    return result, unknown


def effective_meta(day, unit):
    if day is None:
        return None, False
    suffix = unit.lower()
    adjusted = getattr(day, "ajuste_" + suffix)
    return (adjusted, True) if adjusted is not None else (getattr(day, "meta_" + suffix), False)


def period_meta(days, start, end, unit):
    values = []
    adjustments = 0
    cursor = start
    while cursor <= end:
        value, adjusted = effective_meta(days.get(cursor), unit)
        if value is not None:
            values.append(value)
            adjustments += int(adjusted)
        cursor += timedelta(days=1)
    count = (end - start).days + 1
    return {
        "unidade": unit,
        "toneladas": sum(values, ZERO) if values else None,
        "dias_informados": len(values), "dias_sem_meta": count - len(values),
        "dias_com_ajuste": adjustments, "dias_meta_negativa": sum(value < 0 for value in values),
    }


def compare_month(unit, actual, target):
    goal = target["toneladas"]
    valid_goal = goal is not None and not target["dias_meta_negativa"]
    return {
        "unidade": unit,
        "realizado_ton": round_ton(actual["toneladas"]), "notas": actual["notas"], "meta": target,
        "faltam_ton": round_ton(max(goal - actual["toneladas"], ZERO)) if valid_goal else None,
        "excedente_ton": round_ton(max(actual["toneladas"] - goal, ZERO)) if valid_goal else None,
        "percentual": (actual["toneladas"] * 100 / goal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if valid_goal and goal > 0 else None,
    }


def build_receiving_report(db, filters: RecebimentoFiltros):
    preview, unknown = grouped_totals(aggregate_notes(db, filters))
    rows_by_month = {}
    for row in aggregate_notes(db, filters, monthly=True):
        rows_by_month.setdefault((int(row.ano), int(row.mes)), []).append(row)
    first_day = filters.inicio.replace(day=1)
    last_day = filters.fim.replace(day=monthrange(filters.fim.year, filters.fim.month)[1])
    days = {row.data: row for row in db.query(MetaDia).join(MetaMes, MetaDia.mes_id == MetaMes.id).filter(
        MetaMes.tipo == "recebimento", MetaDia.data >= first_day, MetaDia.data <= last_day,
    ).all()}
    months = []
    for start in month_starts(filters.inicio, filters.fim):
        end = next_month(start) - timedelta(days=1)
        totals, unclassified = grouped_totals(rows_by_month.get((start.year, start.month), []))
        combined_a2 = {
            "notas": totals["a2br"]["notas"] + totals["a2br_pru"]["notas"],
            "toneladas": totals["a2br"]["toneladas"] + totals["a2br_pru"]["toneladas"],
        }
        months.append({
            "ano": start.year, "mes": start.month,
            "realizado_inicio": start, "realizado_fim": min(end, filters.fim),
            "unidades": [
                compare_month("A1BR", totals["a1br"], period_meta(days, start, end, "A1BR")),
                compare_month("A2BR", combined_a2, period_meta(days, start, end, "A2BR")),
            ],
            "notas_nao_classificadas": unclassified,
            "notas_sem_peso_valido": sum(item["notas_sem_peso_valido"] for item in totals.values()),
        })
    result = {
        "referencia": filters.referencia, "filtros": filters,
        "gerado_em": filters.gerado_em_cliente or local_now().replace(tzinfo=SAO_PAULO_TZ),
        "previa": [{**item, "toneladas": round_ton(item["toneladas"])} for item in preview.values()],
        "metas_periodo": [period_meta(days, filters.inicio, filters.fim, unit) for unit in ("A1BR", "A2BR")],
        "meses": months, "notas_nao_classificadas": unknown,
        "notas_sem_peso_valido": sum(item["notas_sem_peso_valido"] for item in preview.values()),
    }
    return result
