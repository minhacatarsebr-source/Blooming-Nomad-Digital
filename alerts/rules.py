"""
Regras de alerta de campanha. Funções puras: recebem a série diária de uma conta
(lista de dicts com date, spend, impressions, leads, em ordem crescente de data; o último
item é o dia mais recente fechado) e devolvem uma lista de alertas.
"""

DEFAULTS = {
    "low_balance": 50.0,            # saldo abaixo de X na moeda da conta
    "monthly_budget_pct": 0.80,     # gasto do mês chegou a X do orçamento mensal
    "spend_jump_pct": 1.00,         # gasto subiu mais de X de um dia para o outro (1.00 = dobrou)
    "spend_jump_min_previous": 5.0, # ignora o salto se o dia anterior gastou menos que isso
    "no_lead_cpl_multiple": 2.0,    # gasto acima de X vezes o CPL médio, sem lead no dia
    "cpl_rise_pct": 0.50,           # CPL dos últimos 3 dias X acima da média dos 14 dias anteriores
    "delivery_drop_pct": 0.50,      # impressões caíram mais de X de um dia para o outro
    "delivery_min_previous": 100,   # ignora a queda se o dia anterior teve menos impressões que isso
}


def alert(rule, message, severity="alta"):
    return {"rule": rule, "severity": severity, "message": message}


def _cpl(days):
    spend = sum(d["spend"] for d in days)
    leads = sum(d["leads"] for d in days)
    return spend / leads if leads else None


def money(value, currency):
    return f"{value:,.2f} {currency or ''}".strip()


def evaluate_daily(daily, cfg=None, currency=None):
    """Regras que dependem da série diária."""
    cfg = {**DEFAULTS, **(cfg or {})}
    out = []
    if len(daily) < 2:
        return out
    today, prev = daily[-1], daily[-2]
    history = daily[:-1]

    if today["spend"] == 0 and any(d["spend"] > 0 for d in history[-7:]):
        out.append(alert("gasto_zerado", f"Gasto zero em {today['date']} (havia gasto nos 7 dias anteriores)."))

    if prev["spend"] >= cfg["spend_jump_min_previous"] and today["spend"] > prev["spend"] * (1 + cfg["spend_jump_pct"]):
        pct = (today["spend"] / prev["spend"] - 1) * 100
        out.append(alert("salto_de_investimento",
                         f"Gasto subiu {pct:.0f}% de um dia para o outro: {money(prev['spend'], currency)} → {money(today['spend'], currency)}."))

    base_cpl = _cpl(history[-14:])
    if base_cpl and today["leads"] == 0 and today["spend"] > base_cpl * cfg["no_lead_cpl_multiple"]:
        out.append(alert("gasto_sem_lead",
                         f"Gastou {money(today['spend'], currency)} em {today['date']} sem nenhum lead (CPL médio: {money(base_cpl, currency)})."))

    if len(daily) >= 6:
        recent, before = _cpl(daily[-3:]), _cpl(daily[-17:-3])
        if recent and before and recent > before * (1 + cfg["cpl_rise_pct"]):
            out.append(alert("cpl_subindo",
                             f"CPL dos últimos 3 dias ({money(recent, currency)}) está {(recent / before - 1) * 100:.0f}% acima da média anterior ({money(before, currency)}).", "média"))

    if today["spend"] > 0 and prev["impressions"] >= cfg["delivery_min_previous"] and today["impressions"] < prev["impressions"] * (1 - cfg["delivery_drop_pct"]):
        pct = (1 - today["impressions"] / prev["impressions"]) * 100
        out.append(alert("queda_de_entrega",
                         f"Impressões caíram {pct:.0f}%: {prev['impressions']} → {today['impressions']}.", "média"))
    return out


def evaluate_budget(month_spend, monthly_budget, cfg=None, currency=None):
    cfg = {**DEFAULTS, **(cfg or {})}
    if not monthly_budget:
        return []
    pct = month_spend / monthly_budget
    if pct >= cfg["monthly_budget_pct"]:
        return [alert("orcamento_mensal",
                      f"Gasto do mês em {pct * 100:.0f}% do orçamento: {money(month_spend, currency)} de {money(monthly_budget, currency)}.")]
    return []


def evaluate_status(status, cfg=None, currency=None):
    """status: dict com balance (ou None), active (bool), problem (texto ou None), disapproved (int)."""
    cfg = {**DEFAULTS, **(cfg or {})}
    out = []
    balance = status.get("balance")
    if balance is not None and balance < cfg["low_balance"]:
        out.append(alert("saldo_baixo", f"Saldo disponível de {money(balance, currency)} (limite do alerta: {money(cfg['low_balance'], currency)})."))
    if status.get("problem"):
        out.append(alert("conta_com_problema", f"Conta com problema: {status['problem']}.", "crítica"))
    if status.get("disapproved"):
        out.append(alert("anuncio_reprovado", f"{status['disapproved']} anúncio(s) reprovado(s) ou com problema."))
    return out
