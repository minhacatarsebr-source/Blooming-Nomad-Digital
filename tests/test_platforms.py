from datetime import date
from types import SimpleNamespace as NS

import pytest

import report
from platforms import PlatformError, ga4, google_ads, linkedin_ads, meta, tiktok_ads


def test_google_ads_queries_use_the_period():
    q = google_ads.summary_query("2026-11-01", "2026-11-30")
    assert "FROM customer" in q and "BETWEEN '2026-11-01' AND '2026-11-30'" in q
    assert "FROM campaign" in google_ads.campaigns_query("2026-11-01", "2026-11-30")


def test_google_ads_accumulate_converts_micros():
    row = lambda cost: NS(metrics=NS(cost_micros=cost, impressions=10, clicks=2, conversions=0.5),
                          customer=NS(currency_code="EUR", descriptive_name="Hanno"))
    out = google_ads.accumulate([row(1_500_000), row(2_500_000)])
    assert out == {"spend": 4.0, "impressions": 20, "clicks": 4, "conversions": 1.0, "currency": "EUR", "name": "Hanno"}


def test_google_ads_requires_customer_id():
    with pytest.raises(PlatformError):
        google_ads.summary({}, "2026-11-01", "2026-11-30")


def test_ga4_parse():
    resp = NS(rows=[NS(metric_values=[NS(value="120"), NS(value="90"), NS(value="7")])])
    assert ga4.parse(resp) == {"sessions": 120, "users": 90, "key_events": 7.0}
    assert ga4.parse(NS(rows=[])) == {"sessions": 0, "users": 0, "key_events": 0.0}


def test_tiktok_params_and_parse():
    p = tiktok_ads.build_params("700", "2026-11-01", "2026-11-30")
    assert p["advertiser_id"] == "700" and p["start_date"] == "2026-11-01" and '"spend"' in p["metrics"]
    payload = {"code": 0, "data": {"list": [{"metrics": {"spend": "12.50", "impressions": "1000", "clicks": "30", "conversion": "2"}}]}}
    assert tiktok_ads.parse(payload) == {"spend": 12.5, "impressions": 1000, "clicks": 30, "conversions": 2.0, "currency": None}
    with pytest.raises(PlatformError):
        tiktok_ads.parse({"code": 40105, "message": "Access token is incorrect"})


def test_linkedin_url_and_parse():
    url = linkedin_ads.build_url("512", "2026-11-01", "2026-11-30")
    assert "dateRange=(start:(year:2026,month:11,day:1),end:(year:2026,month:11,day:30))" in url
    assert "accounts=List(urn%3Ali%3AsponsoredAccount%3A512)" in url
    payload = {"elements": [{"costInLocalCurrency": "40.5", "impressions": 900, "clicks": 12, "externalWebsiteConversions": 1}]}
    assert linkedin_ads.parse(payload)["spend"] == 40.5


def test_meta_parse():
    rows = [{"spend": "10.5", "impressions": "100", "clicks": "5", "account_currency": "EUR"}]
    assert meta.parse(rows) == {"spend": 10.5, "impressions": 100, "clicks": 5, "conversions": 0.0, "currency": "EUR"}


def test_period_ends_yesterday():
    assert report.period(30, today=date(2026, 11, 30)) == ("2026-10-31", "2026-11-29")


def test_collect_isolates_failures_and_flags_missing_google_ads():
    ok = NS(summary=lambda a, s, e: {"spend": 1.0})
    def boom(a, s, e): raise PlatformError("token inválido")
    client = {"platforms": {"meta_ads": {"ad_account_id": "act_1"}, "tiktok_ads": {"advertiser_id": "7"}}}
    out = report.collect(client, "a", "b", modules={"meta_ads": ok, "tiktok_ads": NS(summary=boom)})
    assert out["meta_ads"] == {"spend": 1.0}
    assert "token inválido" in out["tiktok_ads"]["error"]
    assert "não cadastrada" in out["google_ads"]["error"]


def test_format_line():
    assert "ERRO: x" in report.format_line("google_ads", {"error": "x"})
    assert "sessões" in report.format_line("ga4", {"sessions": 1, "users": 1, "key_events": 0.0})
