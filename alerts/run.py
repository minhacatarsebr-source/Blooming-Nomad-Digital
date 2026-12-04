"""
Roda todos os alertas para todos os clientes e grava o resultado em alerts.md.

    python -m alerts.run                 # tudo
    python -m alerts.run --no-tracking   # só campanhas
    python -m alerts.run --client hanno

Código de saída sempre 0; quem decide o que fazer com os alertas é o workflow.
"""

import argparse
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

import clients
from alerts import rules, tracking
from platforms import PlatformError, google_ads, meta

CAMPAIGN_MODULES = {"meta_ads": meta, "google_ads": google_ads}
LABEL = {"meta_ads": "Meta Ads", "google_ads": "Google Ads", "tracking": "Tracking"}


def month_spend(daily, today):
    prefix = today.strftime("%Y-%m")
    return sum(d["spend"] for d in daily if d["date"].startswith(prefix))


def campaign_alerts(client, platform, module, today):
    """Devolve (alertas, nota). A nota explica quando a plataforma foi pulada."""
    account = client["platforms"].get(platform, {})
    cfg = client.get("alerts", {})
    start = min(today - timedelta(days=21), today.replace(day=1))
    try:
        series = module.daily(account, start.isoformat(), today.isoformat())
        status = module.status(account)
    except PlatformError as e:
        if "Faltam no .env" in str(e):
            return [], f"pulado ({e})"
        return [rules.alert("erro_de_api", str(e))], None
    except Exception as e:  # permissão, token expirado, API fora: vira alerta, não derruba a rodada
        return [rules.alert("erro_de_api", f"{type(e).__name__}: {str(e)[:200]}")], None
    # regras diárias só olham dias fechados; orçamento e saldo incluem o gasto parcial de hoje
    daily = [d for d in series if d["date"] < today.isoformat()]
    currency = status.get("currency")
    found = rules.evaluate_daily(daily, cfg, currency)
    found += rules.evaluate_budget(month_spend(series, today), account.get("monthly_budget"), cfg, currency)
    found += rules.evaluate_status(status, cfg, currency)
    return found, None


def collect(selected, today, with_tracking=True, modules=CAMPAIGN_MODULES, tracking_run=tracking.run):
    report = []
    for client in selected:
        sections = []
        for platform in clients.configured(client):
            if platform in modules:
                found, note = campaign_alerts(client, platform, modules[platform], today)
                sections.append((platform, found, note))
        config = clients.CLIENTS_DIR / client["slug"] / "audit.config.json"
        if with_tracking and config.exists():
            found, fixed = tracking_run(config)
            note = f"já passam e podem sair de knownFailures: {', '.join(fixed)}" if fixed else None
            sections.append(("tracking", found, note))
        report.append((client, sections))
    return report


def render(report, today):
    total = sum(len(found) for _, sections in report for _, found, _ in sections)
    lines = [f"# Alertas {today.isoformat()}", "", f"{total} alerta(s)." if total else "Nenhum alerta.", ""]
    for client, sections in report:
        lines.append(f"## {client['name']}")
        if not sections:
            lines.append("- nada configurado para monitorar")
        for platform, found, note in sections:
            if not found:
                lines.append(f"- {LABEL[platform]}: ok" + (f" — {note}" if note else ""))
            for a in found:
                lines.append(f"- **{LABEL[platform]} · {a['rule']}** ({a['severity']}): {a['message']}")
            if found and note:
                lines.append(f"- {LABEL[platform]}: {note}")
        lines.append("")
    return "\n".join(lines), total


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--client")
    parser.add_argument("--no-tracking", action="store_true")
    parser.add_argument("--out", default="alerts.md")
    args = parser.parse_args(argv)
    load_dotenv()
    selected = [clients.load(args.client)] if args.client else clients.list_all()
    today = date.today()
    text, total = render(collect(selected, today, with_tracking=not args.no_tracking), today)
    Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"total={total}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
