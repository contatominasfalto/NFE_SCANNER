"""Acompanhamento de recebimento: consultas agregadas, sem gravacoes."""

import re
import unicodedata
from calendar import monthrange
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import Numeric, and_, case, cast, func, or_

from .metas_models import MetaDia, MetaMes
from .models import NotaFiscal
from .recebimento_schemas import RecebimentoFiltros


# Regra do relatorio: A1BR = AREIA 1 DE BRUCUTU; A2BR = AREIA 2 DE BRUCUTU.
# A1BR inclui todos os locais; A2BR e separado entre CDMA e PRU na previa.
PRODUCT_NAMES = {"a1br": "AREIA 1 DE BRUCUTU", "a2br": "AREIA 2 DE BRUCUTU"}
GROUPS = ("a1br", "a2br", "a2br_pru")
ZERO = Decimal("0")
KG_PER_TON = Decimal("1000")
# A consulta preserva 6 casas em kg; a conversao exata precisa de 9 em TON.
TON_PRECISION = Decimal("0.000000001")


def round_ton(value):
    rounded = value.quantize(TON_PRECISION, rounding=ROUND_HALF_UP)
    return abs(rounded) if rounded == 0 else rounded


def normalize(value):
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def classify_product(product, location):
    # Apenas nomes/abreviacoes reconhecidos, sem aproximacao com outros materiais.
    name = normalize(product)
    for group, canonical in PRODUCT_NAMES.items():
        if name in {normalize(canonical), normalize(canonical.replace(" DE ", " ")), group.upper()}:
            if group == "a2br":
                place = normalize(location)
                return {"CDMA": "a2br", "PRU": "a2br_pru"}.get(place)
            return group
    return None


def aggregate_notes(db, filters, start=None):
    # Inicio do dia ou do mes de Bip ate o clique (America/Sao_Paulo).
    valid_weight = and_(NotaFiscal.quantidade.is_not(None), NotaFiscal.quantidade >= 0, NotaFiscal.quantidade < float("inf"))
    query = db.query(
        NotaFiscal.produto, NotaFiscal.local,
        func.count(NotaFiscal.id).label("notas"),
        func.sum(case((valid_weight, cast(NotaFiscal.quantidade, Numeric(30, 6))), else_=0)).label("kg"),
        func.sum(case((valid_weight, 0), else_=1)).label("sem_peso"),
    ).filter(
        or_(NotaFiscal.erro_salvamento.is_(False), NotaFiscal.erro_salvamento.is_(None)),
        func.upper(func.trim(func.coalesce(NotaFiscal.numero_nf, ""))) != "ERRO",
    )
    query = query.filter(
        NotaFiscal.data_cadastro >= datetime.combine(start or filters.inicio, time.min),
        NotaFiscal.data_cadastro <= filters.referencia_em.replace(tzinfo=None),
    )
    return query.group_by(NotaFiscal.produto, NotaFiscal.local).all()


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
        item["toneladas"] += Decimal(str(row.kg or 0)) / KG_PER_TON
        item["notas_sem_peso_valido"] += int(row.sem_peso or 0)
    # Manter precisao integral ate a comparacao e arredondar apenas na resposta.
    return result, unknown


def effective_meta(day, unit):
    if day is None:
        return None, False
    suffix = unit.lower()
    adjusted = getattr(day, "ajuste_" + suffix)
    return (adjusted, True) if adjusted is not None else (getattr(day, "meta_" + suffix), False)


def daily_meta(day, unit, use_adjustment=True):
    value, adjusted = effective_meta(day, unit) if use_adjustment else (getattr(day, "meta_" + unit.lower(), None), False)
    informed = value is not None
    return {
        "unidade": unit, "toneladas": value,
        "dias_informados": int(informed), "dias_sem_meta": int(not informed),
        "dias_com_ajuste": int(informed and adjusted),
        "dias_meta_negativa": int(informed and value < 0),
    }


def monthly_meta(days, start, unit):
    # Mensal usa exclusivamente Meta Recebimento; ajustes sao referencia diaria.
    targets = [daily_meta(days.get(start + timedelta(days=offset)), unit, use_adjustment=False)
               for offset in range(monthrange(start.year, start.month)[1])]
    informed = [item["toneladas"] for item in targets if item["toneladas"] is not None]
    return {
        "unidade": unit, "toneladas": sum(informed, ZERO) if informed else None,
        **{key: sum(item[key] for item in targets) for key in
           ("dias_informados", "dias_sem_meta", "dias_com_ajuste", "dias_meta_negativa")},
    }


def material_totals(preview):
    # Uma unica meta A2BR para CDMA + PRU, sem duplicar a meta.
    return {
        "a1br": preview["a1br"],
        "a2br": {
            "notas": preview["a2br"]["notas"] + preview["a2br_pru"]["notas"],
            "toneladas": preview["a2br"]["toneladas"] + preview["a2br_pru"]["toneladas"],
        },
    }


def compare_month(unit, actual, target):
    # Meta ja esta em TON; realizado foi convertido de kg uma unica vez.
    # Nao inferir unidade pelo tamanho do numero nem ajustar a escala da meta.
    goal = target["toneladas"]
    valid_goal = goal is not None and not target["dias_meta_negativa"]
    return {
        "unidade": unit,
        "realizado_ton": round_ton(actual["toneladas"]), "notas": actual["notas"], "meta": target,
        "faltam_ton": round_ton(max(goal - actual["toneladas"], ZERO)) if valid_goal else None,
        "excedente_ton": round_ton(max(actual["toneladas"] - goal, ZERO)) if valid_goal else None,
        "percentual": (actual["toneladas"] * 100 / goal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if valid_goal and goal > 0 else None,
    }


def comparison_total(realized, targets):
    actual = sum((item["toneladas"] for item in realized.values()), ZERO)
    goals = [item["toneladas"] for item in targets if item["toneladas"] is not None]
    goal = sum(goals, ZERO) if goals else None
    missing = len(targets) - len(goals)
    comparable = goal is not None and not missing and not any(item["dias_meta_negativa"] for item in targets)
    return {
        "notas": sum(item["notas"] for item in realized.values()),
        "realizado_ton": round_ton(actual),
        "meta_ton": round_ton(goal) if goal is not None else None,
        "saldo_ton": round_ton(actual - goal) if comparable else None,
        # Percentual do conjunto, nunca media dos percentuais dos materiais.
        "percentual": (actual * 100 / goal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if comparable and goal > 0 else None,
        "metas_sem_meta": missing,
    }


def build_receiving_report(db, filters: RecebimentoFiltros):
    month_start = filters.inicio.replace(day=1)
    month_end = month_start.replace(day=monthrange(month_start.year, month_start.month)[1])
    rows = aggregate_notes(db, filters)
    preview, unknown = grouped_totals(rows)
    # Total do periodo de Bip no banco, inclusive outros produtos/locais.
    # Reutiliza COUNT/SUM da consulta; nao soma linhas arredondadas da tela.
    valid_rows = [row for row in rows if normalize(row.produto) != "ERRO"]
    total_day = {
        "notas": sum(row.notas for row in valid_rows),
        "toneladas": round_ton(sum((Decimal(str(row.kg or 0)) for row in valid_rows), ZERO) / KG_PER_TON),
    }
    days = {row.data: row for row in db.query(MetaDia).join(MetaMes, MetaDia.mes_id == MetaMes.id).filter(
        MetaMes.tipo == "recebimento", MetaDia.data >= month_start, MetaDia.data <= month_end,
    ).all()}
    targets = [daily_meta(days.get(filters.inicio), unit) for unit in ("A1BR", "A2BR")]
    realized = material_totals(preview)
    daily_targets = []
    for target in targets:
        actual = realized[target["unidade"].lower()]["toneladas"]
        goal = target["toneladas"]
        daily_targets.append({
            **target,
            "realizado_ton": round_ton(actual),
            # Saldo de desempenho: positivo acima da meta, negativo abaixo.
            "saldo_ton": round_ton(actual - goal) if goal is not None else None,
            # Pendente assinado por material; a linha nao e exibida no painel.
            "pendente_ton": round_ton(goal - actual) if goal is not None else None,
            "meta_batida": goal is not None and goal >= ZERO and actual >= goal,
        })
    informed_goals = [target["toneladas"] for target in targets if target["toneladas"] is not None]
    pending_values = [target["pendente_ton"] for target in daily_targets if target["pendente_ton"] is not None]
    daily_balance = round_ton(sum(pending_values, ZERO)) if pending_values else None
    daily_achieved = daily_balance is not None and daily_balance <= ZERO and not any(target["dias_meta_negativa"] for target in targets)
    monthly_preview, monthly_unknown = grouped_totals(aggregate_notes(db, filters, month_start))
    monthly_realized = material_totals(monthly_preview)
    monthly_targets = [monthly_meta(days, month_start, unit) for unit in ("A1BR", "A2BR")]
    months = [{
        "ano": filters.inicio.year, "mes": filters.inicio.month,
        "realizado_inicio": month_start, "realizado_fim": filters.fim,
        "unidades": [compare_month(target["unidade"], monthly_realized[target["unidade"].lower()], target) for target in monthly_targets],
        "total": comparison_total(monthly_realized, monthly_targets),
        "notas_nao_classificadas": monthly_unknown,
        "notas_sem_peso_valido": sum(item["notas_sem_peso_valido"] for item in monthly_preview.values()),
    }]
    result = {
        "referencia": "bip", "filtros": filters,
        "gerado_em": filters.referencia_em,
        "previa": [{**item, "toneladas": round_ton(item["toneladas"])} for item in preview.values()],
        "total_dia": total_day,
        "metas_periodo": daily_targets,
        "total_meta_dia": round_ton(sum(informed_goals, ZERO)) if informed_goals else None,
        "total_pendente_dia": max(daily_balance, ZERO) if daily_balance is not None else None,
        "total_excedente_dia": max(-daily_balance, ZERO) if daily_balance is not None else None,
        "meta_dia_batida": daily_achieved,
        "meses": months, "notas_nao_classificadas": unknown,
        "notas_sem_peso_valido": sum(item["notas_sem_peso_valido"] for item in preview.values()),
    }
    return result
