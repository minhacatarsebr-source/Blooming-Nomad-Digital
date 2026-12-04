"""Google Analytics 4 (Data API). Autenticação por conta de serviço: GOOGLE_APPLICATION_CREDENTIALS
aponta para o JSON, e o e-mail da conta de serviço precisa ser leitor na propriedade do cliente."""

from . import PlatformError, require_env

METRICS = ("sessions", "totalUsers", "keyEvents")


def parse(response):
    out = {m: 0.0 for m in METRICS}
    for row in response.rows:
        for metric, value in zip(METRICS, row.metric_values):
            out[metric] += float(value.value or 0)
    return {"sessions": int(out["sessions"]), "users": int(out["totalUsers"]), "key_events": out["keyEvents"]}


def summary(account, start, end, client=None):
    property_id = account.get("property_id")
    if not property_id:
        raise PlatformError("ga4.property_id não configurado para este cliente")
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import DateRange, Metric, RunReportRequest
    if client is None:
        require_env("GOOGLE_APPLICATION_CREDENTIALS")
        client = BetaAnalyticsDataClient()
    request = RunReportRequest(property=f"properties/{property_id}",
                               date_ranges=[DateRange(start_date=start, end_date=end)],
                               metrics=[Metric(name=m) for m in METRICS])
    return parse(client.run_report(request))
