"""Integrações por plataforma. Cada módulo expõe summary(account, start, end) -> dict
com spend, impressions, clicks, conversions e currency (ou sessions/users no GA4)."""

import os


class PlatformError(RuntimeError):
    pass


def require_env(*names):
    """Lê variáveis obrigatórias do ambiente; erro claro se faltar alguma."""
    missing = [n for n in names if not os.getenv(n)]
    if missing:
        raise PlatformError("Faltam no .env: " + ", ".join(missing))
    return [os.getenv(n) for n in names]
