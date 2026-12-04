"""
Google Ads API. As credenciais são da agência (uma vez só, no .env) e valem para todos os
clientes; cada cliente só precisa do customer_id, acessível pela conta de administrador (MCC).
"""

import os

from . import PlatformError, require_env


def summary_query(start, end):
    return ("SELECT customer.descriptive_name, customer.currency_code, metrics.cost_micros, "
            "metrics.impressions, metrics.clicks, metrics.conversions "
            f"FROM customer WHERE segments.date BETWEEN '{start}' AND '{end}'")


def campaigns_query(start, end):
    return ("SELECT campaign.id, campaign.name, campaign.status, metrics.cost_micros, "
            "metrics.impressions, metrics.clicks, metrics.conversions "
            f"FROM campaign WHERE segments.date BETWEEN '{start}' AND '{end}' "
            "ORDER BY metrics.cost_micros DESC")


def get_client():
    from google.ads.googleads.client import GoogleAdsClient
    token, client_id, secret, refresh = require_env(
        "GOOGLE_ADS_DEVELOPER_TOKEN", "GOOGLE_ADS_CLIENT_ID", "GOOGLE_ADS_CLIENT_SECRET", "GOOGLE_ADS_REFRESH_TOKEN")
    cfg = {"developer_token": token, "client_id": client_id, "client_secret": secret,
           "refresh_token": refresh, "use_proto_plus": True}
    if os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID"):
        cfg["login_customer_id"] = os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID").replace("-", "")
    return GoogleAdsClient.load_from_dict(cfg)


def _rows(customer_id, query, client=None):
    service = (client or get_client()).get_service("GoogleAdsService")
    for batch in service.search_stream(customer_id=customer_id, query=query):
        yield from batch.results


def accumulate(rows):
    """Soma as linhas da consulta de resumo. Separado para ser testável sem a API."""
    out = {"spend": 0.0, "impressions": 0, "clicks": 0, "conversions": 0.0, "currency": None, "name": None}
    for row in rows:
        out["spend"] += row.metrics.cost_micros / 1_000_000
        out["impressions"] += row.metrics.impressions
        out["clicks"] += row.metrics.clicks
        out["conversions"] += row.metrics.conversions
        out["currency"] = row.customer.currency_code
        out["name"] = row.customer.descriptive_name
    return out


def summary(account, start, end, client=None):
    customer_id = account.get("customer_id")
    if not customer_id:
        raise PlatformError("google_ads.customer_id não configurado para este cliente")
    return accumulate(_rows(customer_id, summary_query(start, end), client))


def campaigns(account, start, end, client=None):
    return [{"id": r.campaign.id, "name": r.campaign.name, "status": r.campaign.status.name,
             "spend": r.metrics.cost_micros / 1_000_000, "impressions": r.metrics.impressions,
             "clicks": r.metrics.clicks, "conversions": r.metrics.conversions}
            for r in _rows(account["customer_id"], campaigns_query(start, end), client)]


def accessible_customers(client=None):
    """IDs de todas as contas que as credenciais da agência enxergam (para conferir o acesso)."""
    service = (client or get_client()).get_service("CustomerService")
    return [name.split("/")[-1] for name in service.list_accessible_customers().resource_names]


def daily_query(start, end):
    return ("SELECT segments.date, metrics.cost_micros, metrics.impressions, metrics.conversions "
            f"FROM customer WHERE segments.date BETWEEN '{start}' AND '{end}'")


STATUS_QUERY = "SELECT customer.currency_code, customer.status FROM customer"
DISAPPROVED_QUERY = ("SELECT ad_group_ad.ad.id FROM ad_group_ad "
                     "WHERE ad_group_ad.policy_summary.approval_status = 'DISAPPROVED' "
                     "AND ad_group_ad.status = 'ENABLED' AND campaign.status = 'ENABLED'")


def parse_daily(rows):
    """No Google Ads, 'leads' são as conversões da conta."""
    return sorted(({"date": r.segments.date, "spend": r.metrics.cost_micros / 1_000_000,
                    "impressions": r.metrics.impressions, "leads": r.metrics.conversions} for r in rows),
                  key=lambda d: d["date"])


def daily(account, start, end, client=None):
    from .meta import fill_days
    customer_id = account.get("customer_id")
    if not customer_id:
        raise PlatformError("google_ads.customer_id não configurado para este cliente")
    return fill_days(parse_daily(_rows(customer_id, daily_query(start, end), client)), start, end)


def status(account, client=None):
    """Sem saldo: o orçamento de conta do Google Ads ainda não é consultado."""
    client = client or get_client()
    customer_id = account["customer_id"]
    info = next(iter(_rows(customer_id, STATUS_QUERY, client)), None)
    state = info.customer.status.name if info else "UNKNOWN"
    return {"currency": info.customer.currency_code if info else None, "balance": None,
            "problem": None if state == "ENABLED" else f"status {state}",
            "disapproved": sum(1 for _ in _rows(customer_id, DISAPPROVED_QUERY, client))}
