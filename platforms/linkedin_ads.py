"""LinkedIn Ads (Marketing API, adAnalytics). LINKEDIN_ACCESS_TOKEN no .env; account_id por cliente."""

import os
from datetime import date

import requests

from . import PlatformError, require_env

BASE = "https://api.linkedin.com/rest/adAnalytics"
FIELDS = "costInLocalCurrency,impressions,clicks,externalWebsiteConversions"


def build_url(account_id, start, end):
    """A sintaxe Rest.li exige parênteses literais; só o URN é codificado."""
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    date_range = (f"(start:(year:{s.year},month:{s.month},day:{s.day}),"
                  f"end:(year:{e.year},month:{e.month},day:{e.day}))")
    return (f"{BASE}?q=analytics&pivot=ACCOUNT&timeGranularity=ALL&dateRange={date_range}"
            f"&accounts=List(urn%3Ali%3AsponsoredAccount%3A{account_id})&fields={FIELDS}")


def parse(payload):
    out = {"spend": 0.0, "impressions": 0, "clicks": 0, "conversions": 0.0, "currency": None}
    for el in payload.get("elements", []):
        out["spend"] += float(el.get("costInLocalCurrency") or 0)
        out["impressions"] += int(el.get("impressions") or 0)
        out["clicks"] += int(el.get("clicks") or 0)
        out["conversions"] += float(el.get("externalWebsiteConversions") or 0)
    return out


def summary(account, start, end, session=None):
    account_id = account.get("account_id")
    if not account_id:
        raise PlatformError("linkedin_ads.account_id não configurado para este cliente")
    (token,) = require_env("LINKEDIN_ACCESS_TOKEN")
    headers = {"Authorization": f"Bearer {token}", "X-Restli-Protocol-Version": "2.0.0",
               "LinkedIn-Version": os.getenv("LINKEDIN_API_VERSION", "202601")}
    response = (session or requests).get(build_url(account_id, start, end), headers=headers, timeout=30)
    response.raise_for_status()
    return parse(response.json())
