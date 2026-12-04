from datetime import date

from alerts import rules, run, tracking
from platforms import PlatformError, google_ads, meta
from types import SimpleNamespace as NS
import clients
import pytest


def day(d, spend, impressions=1000, leads=1):
    return {"date": f"2026-12-{d:02d}", "spend": float(spend), "impressions": impressions, "leads": float(leads)}


def names(found):
    return [a["rule"] for a in found]


def steady(n=10, spend=20, leads=2):
    return [day(i + 1, spend, 1000, leads) for i in range(n)]


def test_steady_account_has_no_alerts():
    assert rules.evaluate_daily(steady()) == []


def test_zero_spend_only_when_there_was_spend_before():
    assert names(rules.evaluate_daily(steady() + [day(11, 0, 0, 0)])) == ["gasto_zerado"]  # sem alerta redundante de queda de entrega
    assert rules.evaluate_daily([day(1, 0, 0, 0), day(2, 0, 0, 0)]) == []


def test_spend_jump_over_100_percent():
    assert "salto_de_investimento" in names(rules.evaluate_daily(steady() + [day(11, 41, 1000, 4)]))
    assert "salto_de_investimento" not in names(rules.evaluate_daily(steady() + [day(11, 40, 1000, 4)]))  # exatamente o dobro não dispara


def test_spend_jump_ignored_after_a_paused_day():
    series = steady(5) + [day(6, 2, 1000, 0), day(7, 50, 1000, 5)]
    assert "salto_de_investimento" not in names(rules.evaluate_daily(series))


def test_spend_without_lead():
    # CPL médio 10; gastar 25 sem lead dispara, 15 não
    assert "gasto_sem_lead" in names(rules.evaluate_daily(steady() + [day(11, 25, 1000, 0)]))
    assert "gasto_sem_lead" not in names(rules.evaluate_daily(steady() + [day(11, 15, 1000, 0)]))


def test_cpl_rising():
    series = steady(14, 20, 2) + [day(15, 20, 1000, 1), day(16, 20, 1000, 1), day(17, 20, 1000, 1)]
    assert "cpl_subindo" in names(rules.evaluate_daily(series))


def test_delivery_drop_needs_volume_before():
    assert "queda_de_entrega" in names(rules.evaluate_daily(steady() + [day(11, 20, 400, 2)]))
    low = [day(i + 1, 20, 50, 2) for i in range(5)] + [day(6, 20, 10, 2)]
    assert "queda_de_entrega" not in names(rules.evaluate_daily(low))


def test_monthly_budget_at_80_percent():
    assert names(rules.evaluate_budget(800, 1000)) == ["orcamento_mensal"]
    assert rules.evaluate_budget(799, 1000) == []
    assert rules.evaluate_budget(5000, None) == []


def test_status_rules():
    assert names(rules.evaluate_status({"balance": 49.99})) == ["saldo_baixo"]
    assert rules.evaluate_status({"balance": 50}) == []
    assert rules.evaluate_status({"balance": None}) == []
    assert names(rules.evaluate_status({"problem": "desativada", "disapproved": 2})) == ["conta_com_problema", "anuncio_reprovado"]


def test_thresholds_can_be_overridden_per_client():
    assert rules.evaluate_status({"balance": 80}, {"low_balance": 100}) != []


def test_meta_leads_and_daily_parsing():
    assert meta.leads_from_actions([{"action_type": "lead", "value": "3"}, {"action_type": "onsite_conversion.lead_grouped", "value": "3"}]) == 3
    assert meta.leads_from_actions([{"action_type": "onsite_conversion.lead_grouped", "value": "2"}, {"action_type": "offsite_conversion.fb_pixel_lead", "value": "1"}]) == 3
    assert meta.leads_from_actions(None) == 0
    rows = [{"date_start": "2026-12-02", "spend": "10", "impressions": "5"}, {"date_start": "2026-12-01", "spend": "4.5", "impressions": "9", "actions": [{"action_type": "lead", "value": "1"}]}]
    assert meta.parse_daily(rows)[0] == {"date": "2026-12-01", "spend": 4.5, "impressions": 9, "leads": 1.0}


def test_fill_days_adds_missing_zero_days():
    out = meta.fill_days([day(2, 10)], "2026-12-01", "2026-12-03")
    assert [d["date"] for d in out] == ["2026-12-01", "2026-12-02", "2026-12-03"]
    assert out[0]["spend"] == 0 and out[1]["spend"] == 10


def test_meta_status_parsing():
    s = meta.parse_status({"currency": "EUR", "account_status": 1, "spend_cap": "100000", "amount_spent": "96000"})
    assert s == {"currency": "EUR", "balance": 40.0, "problem": None, "disapproved": 0}
    assert meta.parse_status({"account_status": 2, "spend_cap": "0"})["problem"] == "desativada"
    assert meta.parse_status({"account_status": 1, "spend_cap": "0"})["balance"] is None


def test_google_ads_daily_parsing():
    row = NS(segments=NS(date="2026-12-01"), metrics=NS(cost_micros=2_500_000, impressions=10, conversions=1.5))
    assert google_ads.parse_daily([row]) == [{"date": "2026-12-01", "spend": 2.5, "impressions": 10, "leads": 1.5}]
    assert "segments.date BETWEEN '2026-12-01' AND '2026-12-03'" in google_ads.daily_query("2026-12-01", "2026-12-03")


def test_tracking_parse_and_compare():
    out = "PASS  A1 banner de cookies visivel\nFAIL  A5 link de politica  — x\nFAIL  C3 Consent Mode v2\nSKIP  B1 botao\nPASS  C2b GA4 page_view nao duplicado\n\n3/5 PASS"
    results = tracking.parse(out)
    assert results["A5"][0] == "FAIL" and results["C2b"][0] == "PASS" and len(results) == 5
    found, fixed = tracking.compare(results, {"A5", "A1"})
    assert [a["message"].split()[0] for a in found] == ["C3"]
    assert fixed == ["A1"]


def test_monthly_budget_field():
    assert clients.normalize("google_ads", "monthly_budget", "1500,50") == 1500.5
    with pytest.raises(clients.ClientError):
        clients.normalize("meta_ads", "monthly_budget", "muito")
    with pytest.raises(clients.ClientError):
        clients.normalize("meta_ads", "monthly_budget", "0")


def fake_module(daily, status, fail=None):
    def _daily(account, start, end):
        if fail:
            raise fail
        return daily
    return NS(daily=_daily, status=lambda account: status)


def test_run_collects_and_renders():
    client = {"slug": "x", "name": "Cliente X", "platforms": {"meta_ads": {"ad_account_id": "act_1", "monthly_budget": 100.0},
                                                               "google_ads": {"customer_id": "1234567890"}}}
    series = [day(1, 20), day(2, 20), day(3, 90)]
    modules = {"meta_ads": fake_module(series, {"currency": "EUR", "balance": 10.0}),
               "google_ads": fake_module([], {}, fail=PlatformError("Faltam no .env: GOOGLE_ADS_DEVELOPER_TOKEN"))}
    report = run.collect([client], date(2026, 12, 4), with_tracking=False, modules=modules)
    text, total = run.render(report, date(2026, 12, 4))
    assert total == 3
    assert "salto_de_investimento" in text and "orcamento_mensal" in text and "saldo_baixo" in text
    assert "Google Ads: ok — pulado (Faltam no .env" in text


def test_run_turns_api_errors_into_alerts():
    client = {"slug": "x", "name": "X", "platforms": {"meta_ads": {"ad_account_id": "act_1"}}}
    modules = {"meta_ads": fake_module([], {}, fail=RuntimeError("token expirado"))}
    text, total = run.render(run.collect([client], date(2026, 12, 4), with_tracking=False, modules=modules), date(2026, 12, 4))
    assert total == 1 and "erro_de_api" in text and "token expirado" in text


def test_month_spend_only_counts_current_month():
    series = [{"date": "2026-11-30", "spend": 50.0}, {"date": "2026-12-01", "spend": 10.0}, {"date": "2026-12-02", "spend": 5.0}]
    assert run.month_spend(series, date(2026, 12, 2)) == 15.0


def test_budget_includes_today_but_daily_rules_ignore_the_open_day():
    client = {"slug": "x", "name": "X", "platforms": {"meta_ads": {"ad_account_id": "act_1", "monthly_budget": 100.0}}}
    # hoje (dia 4) ainda aberto: gasto parcial baixo não pode virar "queda" nem "gasto zerado"
    series = [day(1, 20), day(2, 20), day(3, 20), day(4, 25, 10, 0)]
    modules = {"meta_ads": fake_module(series, {"currency": "EUR"})}
    text, total = run.render(run.collect([client], date(2026, 12, 4), with_tracking=False, modules=modules), date(2026, 12, 4))
    assert total == 1 and "orcamento_mensal" in text and "85%" in text
