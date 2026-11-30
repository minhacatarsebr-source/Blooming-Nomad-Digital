"""
Relatório resumido de um cliente em todas as plataformas configuradas.

    python report.py hanno              # últimos 30 dias
    python report.py hanno --days 7
    python report.py --all
"""

import argparse
import sys
from datetime import date, timedelta

from dotenv import load_dotenv

import clients
from platforms import PlatformError, ga4, google_ads, linkedin_ads, meta, tiktok_ads

MODULES = {"google_ads": google_ads, "meta_ads": meta, "ga4": ga4,
           "tiktok_ads": tiktok_ads, "linkedin_ads": linkedin_ads}


def period(days, today=None):
    end = (today or date.today()) - timedelta(days=1)
    return (end - timedelta(days=days - 1)).isoformat(), end.isoformat()


def collect(client, start, end, modules=MODULES):
    """Roda cada plataforma configurada; a falha de uma não impede as outras."""
    results = {}
    for platform in clients.configured(client):
        try:
            results[platform] = modules[platform].summary(client["platforms"][platform], start, end)
        except Exception as e:  # erro de credencial, permissão ou API: reportar e seguir
            results[platform] = {"error": f"{type(e).__name__}: {e}"}
    for platform in clients.missing_required(client):
        results[platform] = {"error": "conta não cadastrada (python clients.py set ...)"}
    return results


def format_line(platform, data):
    if "error" in data:
        return f"  {platform:13} ERRO: {data['error']}"
    if platform == "ga4":
        return f"  {platform:13} sessões {data['sessions']:>8}  usuários {data['users']:>8}  eventos-chave {data['key_events']:>8.0f}"
    cur = data.get("currency") or ""
    return (f"  {platform:13} gasto {data['spend']:>10.2f} {cur:3}  impressões {data['impressions']:>9}"
            f"  cliques {data['clicks']:>7}  conversões {data['conversions']:>7.1f}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Relatório por cliente em todas as plataformas")
    parser.add_argument("slug", nargs="?")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--days", type=int, default=30)
    args = parser.parse_args(argv)
    load_dotenv()
    try:
        selected = clients.list_all() if args.all else [clients.load(args.slug or "")]
    except clients.ClientError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    start, end = period(args.days)
    for client in selected:
        print(f"\n{client['name']}  ({start} a {end})")
        for platform, data in collect(client, start, end).items():
            print(format_line(platform, data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
