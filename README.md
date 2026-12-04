# Blooming Nomad Digital - Meta Ads API Integration

Connect and manage your Meta/Facebook Ads account programmatically.

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure your API token:**
   ```bash
   cp .env.example .env
   # Edit .env and add your Meta access token and ad account ID
   ```

3. **Run the connection script:**
   ```bash
   python meta_ads.py
   ```

## Features

- Connect to Meta Ads API with your access token
- List all ad accounts linked to your token
- View ad account details (balance, amount spent, currency)
- List campaigns with status and objectives

## Getting Your Ad Account ID

1. Go to [Facebook Business Settings](https://business.facebook.com/settings/ad-accounts)
2. Your Ad Account ID will be in the format `act_XXXXXXXXX`
3. Add it to your `.env` file as `META_AD_ACCOUNT_ID`

## Security

- **NEVER** commit your `.env` file
- The `.gitignore` is configured to exclude `.env` files
- Use `.env.example` as a template

## Clientes e plataformas

Cada cliente tem um arquivo `clients/<slug>/client.json` com os IDs de conta de cada plataforma: Google Ads, Meta Ads, GA4, TikTok Ads e LinkedIn Ads. As credenciais ficam só no `.env` e são da agência, não de cada cliente.

```bash
python clients.py list                                         # clientes, contas e pendências
python clients.py add hanno --name "Hanno" --website https://...
python clients.py set hanno google_ads customer_id=123-456-7890
python clients.py set hanno meta_ads ad_account_id=act_123456
python clients.py set hanno ga4 property_id=123456789
python clients.py set hanno tiktok_ads advertiser_id=7000000000000000000
python clients.py set hanno linkedin_ads account_id=512345678
```

Google Ads faz parte de todo cliente: quem ainda não tem `customer_id` aparece como `PENDENTE` na lista e no relatório.

```bash
python report.py hanno            # últimos 30 dias, todas as plataformas configuradas
python report.py --all --days 7   # todos os clientes
```

A falha de uma plataforma (credencial, permissão) aparece como erro na linha dela e não interrompe as outras.

### Credenciais necessárias

| Plataforma | O que preencher no `.env` | Acesso à conta do cliente |
|------------|---------------------------|---------------------------|
| Google Ads | developer token, client ID e secret OAuth, refresh token, ID da MCC | conta do cliente vinculada à MCC da agência |
| GA4 | caminho do JSON da conta de serviço | e-mail da conta de serviço como leitor na propriedade |
| Meta Ads | access token | conta de anúncios compartilhada com o Business da agência |
| TikTok Ads | access token | anunciante autorizado no app da agência |
| LinkedIn Ads | access token | usuário do token com papel na conta de anúncios |

### Testes

```bash
python -m pytest tests
```

Os testes cobrem o cadastro, a validação de IDs, a montagem das consultas e a leitura das respostas. As chamadas reais às APIs de Google Ads, GA4, TikTok e LinkedIn ainda não foram executadas com credenciais.

## Alertas diários

O workflow `.github/workflows/alerts.yml` roda três vezes ao dia, às 08:07, 13:07 e 18:07 no horário dos Países Baixos (07:07, 12:07 e 17:07 UTC; no horário de verão, uma hora mais tarde), e manualmente em Actions > Alertas diários > Run workflow. Campanhas são checadas nas três rodadas; o tracking só na da manhã. Quando há alerta, abre uma issue "Alertas AAAA-MM-DD"; as rodadas seguintes do mesmo dia só comentam nela se algo mudou. O resumo de toda rodada fica na página da execução.

```bash
python -m alerts.run                  # todos os clientes
python -m alerts.run --client hanno   # um cliente
python -m alerts.run --no-tracking    # só campanhas
```

Regras de campanha (Meta Ads e Google Ads), com os limites padrão de `alerts/rules.py`:

| Alerta | Regra |
|--------|-------|
| `saldo_baixo` | saldo disponível abaixo de 50 |
| `orcamento_mensal` | gasto do mês em 80% ou mais do `monthly_budget` do cliente |
| `salto_de_investimento` | gasto do dia mais de 100% acima do dia anterior (ignorado se o dia anterior gastou menos de 5) |
| `gasto_zerado` | gasto zero ontem, com gasto nos 7 dias anteriores |
| `gasto_sem_lead` | gasto do dia acima de 2 vezes o CPL médio de 14 dias, sem lead |
| `cpl_subindo` | CPL dos últimos 3 dias mais de 50% acima dos 14 dias anteriores |
| `queda_de_entrega` | impressões caíram mais de 50% de um dia para o outro |
| `conta_com_problema`, `anuncio_reprovado` | status da conta e anúncios reprovados |
| `erro_de_api` | token expirado, sem permissão ou API fora |

Para mudar um limite só para um cliente, acrescente em `clients/<slug>/client.json`: `"alerts": {"low_balance": 100}`. O orçamento mensal é por plataforma: `python clients.py set hanno google_ads monthly_budget=1500`.

Tracking: a auditoria roda em modo passivo (`--passive`: carrega a página e clica no banner, sem simular lead nem clicar em CTA) e só avisa de falhas que não estão em `knownFailures` no `audit.config.json` do cliente.

Segredos do repositório (Settings > Secrets and variables > Actions): `META_ACCESS_TOKEN`, `GOOGLE_ADS_DEVELOPER_TOKEN`, `GOOGLE_ADS_CLIENT_ID`, `GOOGLE_ADS_CLIENT_SECRET`, `GOOGLE_ADS_REFRESH_TOKEN`, `GOOGLE_ADS_LOGIN_CUSTOMER_ID`. Plataforma sem segredo é pulada, sem gerar alerta.

Limites atuais: `saldo_baixo` no Meta usa o que falta para o limite de gasto da conta (contas sem limite e saldo pré-pago não são lidos); no Google Ads o saldo ainda não é consultado. As chamadas reais às APIs ainda não rodaram com credenciais.
