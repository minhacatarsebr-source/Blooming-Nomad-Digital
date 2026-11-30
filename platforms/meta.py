"""Meta Ads: resumo por conta, reaproveitando a integração existente (META_ACCESS_TOKEN no .env)."""

from . import PlatformError, require_env


def parse(rows):
    out = {"spend": 0.0, "impressions": 0, "clicks": 0, "conversions": 0.0, "currency": None}
    for row in rows:
        out["spend"] += float(row.get("spend") or 0)
        out["impressions"] += int(row.get("impressions") or 0)
        out["clicks"] += int(row.get("clicks") or 0)
        out["currency"] = row.get("account_currency") or out["currency"]
    return out


def summary(account, start, end):
    ad_account_id = account.get("ad_account_id")
    if not ad_account_id:
        raise PlatformError("meta_ads.ad_account_id não configurado para este cliente")
    (token,) = require_env("META_ACCESS_TOKEN")
    from facebook_business.adobjects.adaccount import AdAccount
    from facebook_business.api import FacebookAdsApi
    FacebookAdsApi.init(access_token=token)
    rows = AdAccount(ad_account_id).get_insights(
        fields=["spend", "impressions", "clicks", "account_currency"],
        params={"time_range": {"since": start, "until": end}, "level": "account"})
    return parse(rows)
