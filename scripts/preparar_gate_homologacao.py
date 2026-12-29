"""Cópia não destrutiva Gate -> homologação. Nunca importa app.main/config/.env.

Padrão: somente conferir. Execute --executar apenas depois da simulação.
Credenciais: KMM_GATE_SOURCE_DATABASE_URL e NFE_SCANNER_TEST_DATABASE_URL.
"""
import argparse
from datetime import timedelta
import os
from pathlib import Path
import sys

from sqlalchemy import Column, MetaData, Table, create_engine, func, select
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.expedicao_gate import GateStore
from backend.app.time_utils import local_now


def safe_url(name, expected):
    raw = os.environ.get(name, "").strip()
    if not raw:
        raise ValueError(f"Configure {name} por variável segura.")
    parsed = make_url(raw.replace("postgres://", "postgresql://", 1))
    if parsed.drivername not in {"postgresql", "postgresql+psycopg2"} or parsed.database != expected:
        raise ValueError(f"{name}: banco diferente do ambiente autorizado.")
    return parsed.update_query_dict({"sslmode":"require"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executar", action="store_true")
    parser.add_argument("--dias", type=int, default=7)
    args = parser.parse_args()
    if not 1 <= args.dias <= 31:
        raise ValueError("Use entre 1 e 31 dias para a cópia inicial.")
    source_url = safe_url("KMM_GATE_SOURCE_DATABASE_URL", "minasfalto_kmm_gate")
    target_url = safe_url("NFE_SCANNER_TEST_DATABASE_URL", "nfe_scanner_dev")
    source = create_engine(source_url, connect_args={"connect_timeout":10})
    target = create_engine(target_url, connect_args={"connect_timeout":10})
    try:
        now = local_now()
        start = now.replace(hour=0,minute=0,second=0,microsecond=0) - timedelta(days=args.dias)
        origin = GateStore(source, writable=False)
        with source.connect().execution_options(postgresql_readonly=True, isolation_level="REPEATABLE READ") as connection:
            condition = origin.condition(start,now)
            total = connection.scalar(select(func.count()).select_from(origin.table).where(condition))
            if total > 50_000:
                raise ValueError("Cópia inicial excede 50.000 registros. Reduza --dias.")
            rows = [dict(row) for row in connection.execute(select(origin.table).where(condition)).mappings()]
        ids = [str(row["id"]) for row in rows]
        if any(not value or value == "None" for value in ids) or len(ids) != len(set(ids)):
            raise ValueError("A origem contém IDs vazios ou duplicados. Revisão necessária antes da cópia.")
        print(f"Origem somente leitura: minasfalto_kmm_gate/public.kmm_gate_report. Linhas: {len(rows)}.")
        print("Colunas conferidas:", ", ".join(origin.table.c.keys()))
        print("Destino exclusivo: nfe_scanner_dev/public.kmm_gate_report.")
        if not args.executar:
            print("SIMULAÇÃO: nenhuma tabela ou linha alterada. Use --executar após conferir.")
            return
        # Somente cria a tabela da copia se ausente. Sem DROP/TRUNCATE/DELETE.
        mirror = Table("kmm_gate_report", MetaData(), *[
            Column(column.name, column.type, nullable=True) for column in origin.table.c
        ], schema="public")
        mirror.create(target, checkfirst=True)
        store = GateStore(target, writable=True)
        inserted,updated = store.upsert(rows)
        print(f"Cópia concluída em homologação: {inserted} incluídos, {updated} atualizados.")
    finally:
        source.dispose()
        target.dispose()


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        # Mensagens de validacao controladas; nunca imprimir DSNs/excecoes SQL.
        print(str(error))
        raise SystemExit(2)
    except Exception as error:
        print(f"Operação interrompida ({type(error).__name__}). Confira conexão e permissões sem expor credenciais.")
        raise SystemExit(1)
