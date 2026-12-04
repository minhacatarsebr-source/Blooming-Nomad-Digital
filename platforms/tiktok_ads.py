"""TikTok Ads (Marketing API v1.3). TIKTOK_ACCESS_TOKEN no .env; advertiser_id por cliente."""

import json

import requests

from . import PlatformError, require_env

URL = "https://business-api.tiktok.com/open_api/v1.3/report/integrated/get/"
METRICS = ["spend", "impressions", "clicks", "conversion"]


def build_params(advertiser_id, start, end):
    return {"advertiser_id": advertiser_id, "report_type": "BASIC", "data_level": "AUCTION_ADVERTISER",
            "dimensions": json.dumps(["advertiser_id"]), "metrics": json.dumps(METRICS),
            "start_date": start, "end_date": end, "page_size": 1000}


def parse(payload):
    if payload.get("code") != 0:
        raise PlatformError(f"TikTok API: {payload.get('message')} (code {payload.get('code')})")
    out = {"spend": 0.0, "impressions": 0, "clicks": 0, "conversions": 0.0, "currency": None}
    for item in payload.get("data", {}).get("list", []):
        m = item.get("metrics", {})
        out["spend"] += float(m.get("spend") or 0)
        out["impressions"] += int(float(m.get("impressions") or 0))
        out["clicks"] += int(float(m.get("clicks") or 0))
        out["conversions"] += float(m.get("conversion") or 0)
    return out


def summary(account, start, end, session=None):
    advertiser_id = account.get("advertiser_id")
    if not advertiser_id:
        raise PlatformError("tiktok_ads.advertiser_id não configurado para este cliente")
    (token,) = require_env("TIKTOK_ACCESS_TOKEN")
    response = (session or requests).get(URL, params=build_params(advertiser_id, start, end),
                                         headers={"Access-Token": token}, timeout=30)
    response.raise_for_status()
    return parse(response.json())
