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


LEAD_ACTIONS = ("lead",)
LEAD_FALLBACK = ("onsite_conversion.lead_grouped", "offsite_conversion.fb_pixel_lead")
ACCOUNT_STATUS = {2: "desativada", 3: "pagamento pendente", 7: "em análise de risco", 8: "pagamento em liquidação",
                  9: "em período de carência", 100: "fechamento pendente", 101: "fechada"}


def leads_from_actions(actions):
    """Usa a ação agregada 'lead'; se não vier, soma formulário nativo + pixel."""
    values = {a.get("action_type"): float(a.get("value") or 0) for a in actions or []}
    if any(k in values for k in LEAD_ACTIONS):
        return sum(values.get(k, 0) for k in LEAD_ACTIONS)
    return sum(values.get(k, 0) for k in LEAD_FALLBACK)


def parse_daily(rows):
    return sorted(({"date": r.get("date_start"), "spend": float(r.get("spend") or 0),
                    "impressions": int(r.get("impressions") or 0), "leads": leads_from_actions(r.get("actions"))}
                   for r in rows), key=lambda d: d["date"])


def fill_days(daily, start, end):
    """A API omite dias sem entrega; preenche com zeros para as regras enxergarem o gasto zerado."""
    from datetime import date, timedelta
    by_date = {d["date"]: d for d in daily}
    day, last, out = date.fromisoformat(start), date.fromisoformat(end), []
    while day <= last:
        key = day.isoformat()
        out.append(by_date.get(key, {"date": key, "spend": 0.0, "impressions": 0, "leads": 0.0}))
        day += timedelta(days=1)
    return out


def parse_status(info, disapproved=0):
    """Saldo: só o que falta para o limite de gasto da conta (spend_cap), em unidades da moeda."""
    cap, spent = float(info.get("spend_cap") or 0), float(info.get("amount_spent") or 0)
    code = int(info.get("account_status") or 1)
    return {"currency": info.get("currency"), "balance": (cap - spent) / 100 if cap > 0 else None,
            "problem": ACCOUNT_STATUS.get(code) if code != 1 else None, "disapproved": disapproved}


def _account(account):
    ad_account_id = account.get("ad_account_id")
    if not ad_account_id:
        raise PlatformError("meta_ads.ad_account_id não configurado para este cliente")
    (token,) = require_env("META_ACCESS_TOKEN")
    from facebook_business.adobjects.adaccount import AdAccount
    from facebook_business.api import FacebookAdsApi
    FacebookAdsApi.init(access_token=token)
    return AdAccount(ad_account_id)


def daily(account, start, end):
    rows = _account(account).get_insights(
        fields=["spend", "impressions", "actions"],
        params={"time_range": {"since": start, "until": end}, "time_increment": 1, "level": "account"})
    return fill_days(parse_daily(rows), start, end)


def status(account):
    acc = _account(account)
    info = acc.api_get(fields=["currency", "account_status", "spend_cap", "amount_spent"])
    ads = acc.get_ads(fields=["id"], params={"effective_status": ["DISAPPROVED", "WITH_ISSUES"], "limit": 100})
    return parse_status(info, disapproved=len(list(ads)))
