"""Acesso separado ao Gate. Nunca inicializa nem migra o banco de origem."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import base64
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from fastapi import HTTPException
from sqlalchemy import MetaData, Numeric, Table, and_, cast, column, create_engine, func, or_, select, String, values as sql_values
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from .time_utils import SAO_PAULO_TZ


# Campos e tipos conferidos em Gate Flow.hpl (Normaliza Json/Filtra Colunas).
FIELDS = (
    "id", "rfid", "document", "relatedDocumentCodes", "entranceGateDate",
    "entranceGateUser", "productLot", "address", "truck", "sequencyDayGate",
    "owner", "product", "weight", "weightTruck", "stockChangeWeight",
    "documentWeight", "weightDifference", "processType", "operationAuthorizedUser",
    "operationAuthorizedDate", "entranceBalanceDate", "entranceEquipment",
    "entranceWasAutomatic", "exitBalanceDate", "exitEquipment", "exitWasAutomatic",
    "carrier", "receiver", "ticketsWeight", "integrationERPDocs", "importOrigin",
    "docKey", "shipment", "hasSchedule", "schedule",
)
DECIMALS = {"weight", "weightTruck", "stockChangeWeight", "documentWeight", "weightDifference", "ticketsWeight"}
TIMESTAMPS = {"entranceGateDate", "entranceBalanceDate", "exitBalanceDate", "schedule"}


def local_timestamp(value):
    if value is None or value == "":
        return None
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise HTTPException(502, "A KMM retornou uma data inválida.") from None
    return parsed.astimezone(SAO_PAULO_TZ).replace(tzinfo=None) if parsed.tzinfo else parsed


def period(start: date | None, end: date | None, now: datetime):
    start, end = start or now.date(), end or now.date()
    if start > end or end > now.date():
        raise HTTPException(422, "Informe um período válido, sem datas futuras.")
    if (end - start).days > 366:
        raise HTTPException(422, "Consulte no máximo 367 dias por vez.")
    beginning = datetime.combine(start, time.min)
    # Intervalo [inicio, fim) para dias fechados; hoje inclui o instante do clique.
    cutoff = now if end == now.date() else datetime.combine(end + timedelta(days=1), time.min)
    return beginning, cutoff, end == now.date()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPException(502, "A API KMM tentou redirecionar a consulta.")


def fetch_kmm(start: datetime, cutoff: datetime):
    url = os.getenv("KMM_BASE_URL", "").strip()
    username, password = os.getenv("KMM_USERNAME", ""), os.getenv("KMM_PASSWORD", "")
    if not url or not username or not password:
        raise HTTPException(503, "A integração KMM ainda não foi configurada neste ambiente.")
    from urllib.parse import urlsplit
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(503, "Configure uma URL HTTPS válida para a KMM.")
    body = {"code": "ENTRANCE_GATE_REPORT", "startDate": start.strftime("%d/%m/%Y"), "endDate": cutoff.strftime("%d/%m/%Y")}
    credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
    request = Request(url, data=json.dumps(body).encode(), method="POST",
                      headers={"Content-Type": "application/json", "Authorization": "Basic " + credentials})
    try:
        with build_opener(NoRedirect()).open(request, timeout=40) as response:
            raw = response.read(20_000_001)
            if len(raw) > 20_000_000:
                raise HTTPException(502, "A resposta KMM excedeu o limite seguro. Nenhum dado foi alterado.")
            data = json.loads(raw, parse_float=Decimal)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        raise HTTPException(502, "Falha ao consultar a KMM. Nenhum dado foi alterado.") from None
    if not isinstance(data, dict) or not isinstance(data.get("result"), list):
        raise HTTPException(502, "Resposta KMM inválida. Nenhum dado foi alterado.")
    return normalize_rows(data["result"], start, cutoff)


def normalize_rows(items, start, cutoff):
    rows, seen = [], set()
    if len(items) > 50_000:
        raise HTTPException(502, "A KMM retornou registros demais para uma atualização.")
    for item in items:
        if not isinstance(item, dict):
            raise HTTPException(502, "Movimento KMM inválido.")
        entered = local_timestamp(item.get("entranceGateDate"))
        if entered is None:
            raise HTTPException(502, "Movimento KMM sem data de entrada. Nenhum dado foi alterado.")
        if not start <= entered <= cutoff:
            continue
        gate_id = str(item.get("id") if item.get("id") is not None else "").strip()
        if not gate_id or len(gate_id) > 160 or gate_id in seen:
            raise HTTPException(502, "A KMM retornou identificadores ausentes ou duplicados.")
        seen.add(gate_id)
        row = {}
        for field in FIELDS:
            value = item.get(field)
            if field in TIMESTAMPS:
                value = local_timestamp(value)
            elif field in DECIMALS:
                try:
                    value = Decimal(str(value)) if value not in (None, "") else None
                    if value is not None and not value.is_finite():
                        raise ValueError()
                except (InvalidOperation, TypeError, ValueError):
                    raise HTTPException(502, "A KMM retornou um peso inválido. Nenhum dado foi alterado.") from None
            elif value is not None:
                value = json.dumps(value, ensure_ascii=False, default=str) if isinstance(value, (dict, list)) else str(value)
            row[field.lower()] = value
        row["id"], row["key"] = gate_id, entered.date()
        rows.append(row)
    return rows


class GateStore:
    def __init__(self, engine, schema="public", *, writable=False):
        self.engine, self.writable = engine, writable
        self.table = Table("kmm_gate_report", MetaData(), schema=schema, autoload_with=engine)
        if not {"id", "document", "entrancegatedate", "weight"}.issubset(self.table.c.keys()):
            raise HTTPException(503, "A tabela Gate não possui os campos esperados.")

    def condition(self, start, cutoff, inclusive=True):
        entered = self.table.c.entrancegatedate
        if getattr(entered.type, "timezone", False):
            start = start.replace(tzinfo=SAO_PAULO_TZ) if start.tzinfo is None else start
            cutoff = cutoff.replace(tzinfo=SAO_PAULO_TZ) if cutoff.tzinfo is None else cutoff
        return and_(entered >= start, entered <= cutoff if inclusive else entered < cutoff)

    def list(self, start, cutoff, inclusive, search, page, size, ids=None):
        t = self.table
        condition = self.condition(start, cutoff, inclusive)
        if ids is not None:
            if not ids:
                return [], 0, Decimal("0")
            condition = and_(condition, cast(t.c.id, String).in_(ids))
        if search:
            # Pesquisa literal em todas as colunas, parametrizada e sem interpretar %/_ como curingas.
            condition = and_(condition, or_(*[cast(c, String).icontains(search, autoescape=True) for c in t.c]))
        with self.engine.connect() as connection:
            if self.engine.dialect.name == "postgresql":
                connection = connection.execution_options(postgresql_readonly=True, isolation_level="REPEATABLE READ")
            # Mesma condicao e snapshot da pagina; agregacao antes de LIMIT/OFFSET.
            # NUMERIC evita somar pesos em ponto flutuante no PostgreSQL.
            total, weight = connection.execute(select(func.count(), func.coalesce(
                func.sum(cast(t.c.weight, Numeric())), 0)).select_from(t).where(condition)).one()
            rows = connection.execute(select(t).where(condition).order_by(t.c.entrancegatedate.desc(), t.c.id).offset((page-1)*size).limit(size)).mappings().all()
        return [dict(row) for row in rows], total, weight

    def find_ids(self, ids):
        if not ids:
            return set()
        with self.engine.connect() as connection:
            found = connection.execute(select(self.table.c.id).where(cast(self.table.c.id, String).in_(ids))).scalars().all()
        values = [str(value) for value in found]
        if len(values) != len(set(values)):
            raise HTTPException(409, "A origem contém IDs duplicados. A seleção não foi salva.")
        return set(values)

    def upsert(self, rows):
        if not self.writable:
            raise HTTPException(503, "Refresh bloqueado: a origem deste ambiente está em modo de leitura.")
        inserted, updated = 0, 0
        t = self.table
        with self.engine.begin() as connection:
            if self.engine.dialect.name == "postgresql":
                # Serializa as atualizacoes do painel; falha rapidamente se ocupado.
                connection.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
                connection.exec_driver_sql("LOCK TABLE public.kmm_gate_report IN SHARE ROW EXCLUSIVE MODE")
            prepared = []
            for row in rows:
                data = {key: value for key, value in row.items() if key in t.c}
                for key, value in data.items():
                    if isinstance(value, datetime) and value.tzinfo is None and getattr(t.c[key].type, "timezone", False):
                        data[key] = value.replace(tzinfo=SAO_PAULO_TZ)
                prepared.append(data)
            if self.engine.dialect.name == "postgresql":
                ids = [str(row["id"]) for row in prepared]
                found = []
                for offset in range(0, len(ids), 3000):
                    found.extend(str(value) for value in connection.execute(select(t.c.id).where(
                        cast(t.c.id, String).in_(ids[offset:offset+3000]))).scalars())
                if len(found) != len(set(found)):
                    raise HTTPException(409, "A origem contém IDs duplicados. Nenhum movimento foi atualizado.")
                existing = set(found)
                # UPDATE FROM VALUES em lotes, sem milhares de viagens ao banco.
                # CAST explicito preserva tipos mesmo em colunas inteiramente NULL.
                updates = [row for row in prepared if str(row["id"]) in existing]
                inserts = [row for row in prepared if str(row["id"]) not in existing]
                groups = {}
                for row in updates:
                    groups.setdefault(tuple(sorted(row)), []).append(row)
                for keys, group in groups.items():
                    for offset in range(0, len(group), 200):
                        batch = group[offset:offset+200]
                        incoming = sql_values(*[column(key, t.c[key].type) for key in keys], name="incoming_gate").data(
                            [tuple(row[key] for key in keys) for row in batch])
                        connection.execute(t.update().where(cast(t.c.id, String) == cast(incoming.c.id, String)).values(
                            **{key: cast(incoming.c[key], t.c[key].type) for key in keys}))
                if inserts:
                    connection.execute(t.insert(), inserts)
                return len(inserts), len(updates)
            # Caminho usado somente pelas fixtures isoladas em SQLite.
            for row, data in zip(rows, prepared):
                identity = cast(t.c.id, String) == row["id"]
                count = connection.scalar(select(func.count()).select_from(t).where(identity))
                if count > 1:
                    raise HTTPException(409, "A origem contém IDs duplicados. Nenhum movimento foi atualizado.")
                if count:
                    connection.execute(t.update().where(identity).values(**data))
                    updated += 1
                else:
                    connection.execute(t.insert().values(**data))
                    inserted += 1
        return inserted, updated


@lru_cache(maxsize=4)
def configured_store(url, writable):
    engine = create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=1, connect_args={"connect_timeout": 10})
    try:
        return GateStore(engine, writable=writable)
    except Exception:
        engine.dispose()
        raise


def get_gate_store(scanner_db):
    url = os.getenv("KMM_GATE_DATABASE_URL", "").strip()
    if not url:
        raise HTTPException(503, "Configure KMM_GATE_DATABASE_URL para carregar os movimentos PRU.")
    try:
        parsed = make_url(url.replace("postgres://", "postgresql://", 1))
        if parsed.drivername not in {"postgresql", "postgresql+psycopg2"}:
            raise ValueError()
        scanner_name = scanner_db.get_bind().url.database
        is_test = scanner_name == "nfe_scanner_dev"
        is_prod = scanner_name == "nfe_scanner"
        if not is_test and not is_prod:
            raise ValueError()
        # Gate compartilhado autorizado pelo proprietario: leitura e Refresh nos
        # dois ambientes. DATABASE_URL do Scanner e selecoes continuam separados.
        # A copia isolada permanece disponivel para testar mudancas de gravacao.
        allowed = {"nfe_scanner_dev", "minasfalto_kmm_gate_dev", "minasfalto_kmm_gate"} if is_test else {"minasfalto_kmm_gate"}
        if parsed.database not in allowed:
            raise ValueError()
        parsed = parsed.update_query_dict({"sslmode": "require"})
        writable = os.getenv("KMM_GATE_ALLOW_REFRESH", "false").casefold() == "true"
        return configured_store(parsed.render_as_string(hide_password=False), writable)
    except HTTPException:
        raise
    except (ValueError, SQLAlchemyError):
        raise HTTPException(503, "Conexão Gate indisponível ou incompatível com este ambiente. Confira a configuração segura.") from None
