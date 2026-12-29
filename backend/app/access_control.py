from __future__ import annotations

import json


PROFILE_ADMIN = "admin"
PROFILE_STANDARD = "user"
PROFILE_VIEWER = "viewer"
VALID_PROFILES = {PROFILE_ADMIN, PROFILE_STANDARD, PROFILE_VIEWER}
EXPEDICAO_MODULES = {"exp_pru", "relatorio_pru"}
MODULES = ("notes", "reports", "tme", "tmac", "tphb", "tphe", "users", "audit", "swagger", "metas", "whatsapp_report", "exp_pru", "relatorio_pru")
DOWNLOAD_MODULES = {"notes", "reports", "tme", "tmac", "tphb", "tphe", "relatorio_pru", "users"}
PROFILE_LABELS = {PROFILE_ADMIN: "Admin", PROFILE_STANDARD: "Standard", PROFILE_VIEWER: "Viewer"}
DEFAULT_MODULES = {
    PROFILE_ADMIN: set(MODULES),
    PROFILE_STANDARD: {"notes", "reports", "tphb", "tphe", "whatsapp_report"},
    PROFILE_VIEWER: {"notes", "reports", "tme", "tmac", "tphb", "tphe", "whatsapp_report"},
}
# Marcador interno: distingue listas antigas (acesso inicial liberado) de uma
# desativacao explicita posterior, sem migracao ou atualizacao em massa de usuarios.
WHATSAPP_DISABLED = "!whatsapp_report"
ADMIN_MODULES_CUSTOM = "!admin_modules_custom"
PROTECTED_USERS = {"adm", "bipe", "viewer_user"}


def normalize_profile(role: str | None) -> str:
    value = (role or PROFILE_STANDARD).strip().casefold()
    return value if value in VALID_PROFILES else PROFILE_STANDARD


def parse_modules(raw: str | list[str] | None, role: str) -> set[str]:
    if raw is None or raw == "":
        return set(DEFAULT_MODULES[normalize_profile(role)])
    try:
        values = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return set()
    if not isinstance(values, list):
        return set()
    modules = {value for value in values if isinstance(value, str) and value in MODULES}
    # Compatibilidade de leitura com a permissao unica anterior, sem UPDATE.
    if "expedicao" in values:
        modules.update(EXPEDICAO_MODULES)
    if WHATSAPP_DISABLED in values:
        modules.discard("whatsapp_report")
    else:
        modules.add("whatsapp_report")
    return modules


def serialize_modules(values: list[str] | set[str], *, custom_admin: bool = False) -> str:
    modules = {value for value in values if value in MODULES}
    if "expedicao" in values:
        modules.update(EXPEDICAO_MODULES)
    if "whatsapp_report" not in modules:
        modules.add(WHATSAPP_DISABLED)
    if custom_admin:
        modules.add(ADMIN_MODULES_CUSTOM)
    return json.dumps(sorted(modules), ensure_ascii=False)


def is_protected_user(username: str | None) -> bool:
    return (username or "").strip().casefold() in PROTECTED_USERS


def effective_modules(user) -> set[str]:
    role = normalize_profile(getattr(user, "role", None))
    raw = getattr(user, "module_access", None)
    selected = parse_modules(raw, role)
    if role == PROFILE_ADMIN:
        try:
            values = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            values = None
        root = (getattr(user, "username", "") or "").strip().casefold() == "adm"
        # Listas legadas nunca restringiram Admin. Somente uma selecao salva
        # explicitamente ativa a personalizacao; adm continua protegido.
        if root or not isinstance(values, list) or ADMIN_MODULES_CUSTOM not in values:
            return (set(MODULES) - {"whatsapp_report"}) | (selected & {"whatsapp_report"})
    return selected


def profile_allows(user, action: str) -> bool:
    role = normalize_profile(getattr(user, "role", None))
    if role == PROFILE_ADMIN:
        return True
    if role == PROFILE_STANDARD:
        return action in {"view", "operate", "download"}
    return action == "view"


def has_access(user, module: str, action: str = "view") -> bool:
    if module == "expedicao":
        return any(has_access(user, child, action) for child in EXPEDICAO_MODULES)
    if module not in effective_modules(user):
        return False
    if normalize_profile(getattr(user, "role", None)) == PROFILE_VIEWER and action == "download":
        return module in DOWNLOAD_MODULES
    return profile_allows(user, action)


def request_scope(path: str, method: str) -> tuple[str, str] | None:
    action = "view" if method.upper() == "GET" else "operate"
    if path.rstrip("/") == "/expedicao/exp-pru" or path.startswith("/expedicao/exp-pru/"):
        return "exp_pru", action
    if path.rstrip("/") == "/expedicao/relatorio-pru" or path.startswith("/expedicao/relatorio-pru/"):
        return "relatorio_pru", "download" if "/exportar/" in path else action
    if path.rstrip("/") == "/expedicao" or path.startswith("/expedicao/"):
        return "expedicao", action
    if path.rstrip("/") == "/metas/recebimento/acompanhamento":
        return "whatsapp_report", action
    if path.startswith("/metas/"):
        return "metas", action
    if path.startswith("/relatorios/tmac-recebimento"):
        return "tmac", "download" if "/exportar/" in path else action
    if path.startswith("/relatorios/tphb"):
        return "tphb", "download" if "/exportar/" in path else action
    if path.startswith("/relatorios/tphe"):
        return "tphe", "download" if "/exportar/" in path else action
    if path.startswith("/relatorios/tme"):
        return "tme", "download" if "/exportar/" in path else action
    if path.startswith("/relatorios/"):
        return "reports", "download" if "/exportar/" in path else action
    if path.startswith("/faturistas/"):
        if "/exportar/" in path:
            return "users", "download"
        return "users", "view" if method.upper() == "GET" else "manage"
    if path.startswith("/auditoria/"):
        return "audit", "view"
    if path.startswith("/barcode-nf/") or path.startswith("/notas/"):
        return "notes", action
    if path == "/relatorio/":
        return "notes", "download"
    return None


def permission_payload(user) -> dict:
    modules = effective_modules(user)
    role = normalize_profile(getattr(user, "role", None))
    return {
        "modules": {**{module: module in modules for module in MODULES},
                    "expedicao": bool(modules & EXPEDICAO_MODULES)},
        "actions": {
            "view": True,
            "operate": role in {PROFILE_ADMIN, PROFILE_STANDARD},
            "download": role in {PROFILE_ADMIN, PROFILE_STANDARD, PROFILE_VIEWER},
            "report_download": role in {PROFILE_ADMIN, PROFILE_STANDARD, PROFILE_VIEWER},
            "manage": role == PROFILE_ADMIN,
        },
    }
