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
