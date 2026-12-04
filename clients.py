"""
Cadastro de clientes e das contas de cada plataforma.

Cada cliente tem um arquivo clients/<slug>/client.json com IDs de conta (nunca credenciais;
tokens e chaves ficam no .env). Uso:

    python clients.py list
    python clients.py add hanno --name "Hanno" --website https://exemplo.com
    python clients.py set hanno google_ads customer_id=123-456-7890
    python clients.py set hanno google_ads monthly_budget=1500
    python clients.py show hanno
"""

import argparse
import json
import re
import sys
from pathlib import Path

CLIENTS_DIR = Path(__file__).parent / "clients"

# plataforma -> campo -> (regra de formato, exemplo)
PLATFORMS = {
    "google_ads": {"customer_id": (r"\d{10}", "123-456-7890")},
    "meta_ads": {"ad_account_id": (r"act_\d+", "act_1234567890")},
    "ga4": {"property_id": (r"\d+", "123456789"), "measurement_id": (r"G-[A-Z0-9]+", "G-XXXXXXXXXX")},
    "tiktok_ads": {"advertiser_id": (r"\d+", "7000000000000000000")},
    "linkedin_ads": {"account_id": (r"\d+", "512345678")},
}
# Google Ads faz parte de todo cliente: aparece como pendente enquanto não tiver ID.
REQUIRED_PLATFORMS = ("google_ads",)
MAIN_FIELD = {"google_ads": "customer_id", "meta_ads": "ad_account_id", "ga4": "property_id",
              "tiktok_ads": "advertiser_id", "linkedin_ads": "account_id"}


class ClientError(ValueError):
    pass


def normalize(platform, field, value):
    """Valida e padroniza um ID de conta. Levanta ClientError se o formato for inválido."""
    if platform not in PLATFORMS:
        raise ClientError(f"Plataforma desconhecida: {platform}. Use: {', '.join(PLATFORMS)}")
    if field == "monthly_budget" and platform != "ga4":
        try:
            budget = float(str(value).replace(",", "."))
        except ValueError:
            raise ClientError(f"{platform}.monthly_budget inválido: '{value}' (exemplo: 1500)")
        if budget <= 0:
            raise ClientError(f"{platform}.monthly_budget precisa ser maior que zero")
        return budget
    if field not in PLATFORMS[platform]:
        raise ClientError(f"Campo desconhecido para {platform}: {field}. Use: {', '.join(PLATFORMS[platform])}")
    value = str(value).strip()
    if platform == "google_ads":
        value = re.sub(r"[-\s]", "", value)
    if platform == "meta_ads" and re.fullmatch(r"\d+", value):
        value = "act_" + value
    pattern, example = PLATFORMS[platform][field]
    if not re.fullmatch(pattern, value):
        raise ClientError(f"{platform}.{field} inválido: '{value}' (exemplo: {example})")
    return value


def slugify(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise ClientError("Nome de cliente inválido")
    return slug


def _path(slug, base=None):
    return Path(base or CLIENTS_DIR) / slug / "client.json"


def load(slug, base=None):
    path = _path(slug, base)
    if not path.exists():
        raise ClientError(f"Cliente não encontrado: {slug} (crie com: python clients.py add {slug})")
    return json.loads(path.read_text(encoding="utf-8"))


def save(client, base=None):
    path = _path(client["slug"], base)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(client, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def add(slug, name=None, website=None, base=None):
    slug = slugify(slug)
    if _path(slug, base).exists():
        raise ClientError(f"Cliente já existe: {slug}")
    client = {"slug": slug, "name": name or slug, "website": website or "",
              "platforms": {p: {} for p in PLATFORMS}}
    save(client, base)
    return client


def set_account(slug, platform, fields, base=None):
    client = load(slug, base)
    account = client.setdefault("platforms", {}).setdefault(platform, {})
    for field, value in fields.items():
        account[field] = normalize(platform, field, value)
    save(client, base)
    return client


def list_all(base=None):
    root = Path(base or CLIENTS_DIR)
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("*/client.json"))]


def configured(client):
    """Plataformas que têm o ID principal preenchido."""
    return [p for p in PLATFORMS if client.get("platforms", {}).get(p, {}).get(MAIN_FIELD[p])]


def missing_required(client):
    return [p for p in REQUIRED_PLATFORMS if p not in configured(client)]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Cadastro de clientes e contas por plataforma")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("add"); p.add_argument("slug"); p.add_argument("--name"); p.add_argument("--website")
    p = sub.add_parser("show"); p.add_argument("slug")
    p = sub.add_parser("set"); p.add_argument("slug"); p.add_argument("platform"); p.add_argument("fields", nargs="+", help="campo=valor")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "list":
            for c in list_all():
                pend = missing_required(c)
                print(f"{c['slug']:32} {', '.join(configured(c)) or '(nenhuma conta)'}"
                      + (f"   PENDENTE: {', '.join(pend)}" if pend else ""))
        elif args.cmd == "add":
            c = add(args.slug, args.name, args.website)
            print(f"Cliente criado: clients/{c['slug']}/client.json")
        elif args.cmd == "show":
            print(json.dumps(load(args.slug), indent=2, ensure_ascii=False))
        elif args.cmd == "set":
            fields = dict(f.split("=", 1) for f in args.fields if "=" in f)
            if len(fields) != len(args.fields):
                raise ClientError("Use o formato campo=valor")
            set_account(args.slug, args.platform, fields)
            print(f"{args.slug}: {args.platform} atualizado")
    except ClientError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
