# Hanno — tracking e consentimento

Site: https://www.hanno.nl (consultoria de hipotecas, NL, site próprio com GTM). Google Ads: conta `853-011-8929`.

## Nível 1 — Diagnóstico (2026-11-30)

O que está instalado:

| Item | Valor |
|------|-------|
| GTM | dois contêineres na mesma página: `GTM-KFC9SZD` e `GTM-WT4CX683` |
| GA4 | `G-G7GTTE1GXD` (configurado nos dois contêineres) |
| Google Ads | tag de conversão `AW-876185818`; 10 rótulos em `GTM-KFC9SZD` e 1 em `GTM-WT4CX683` |
| Meta Pixel | `3875519862589340` (via GTM) |
| Outros | Hotjar (tag no GTM), Calendly (agendamento), Typeform, Mailchimp (newsletter) |
| Eventos GA4 no GTM | `calculator_start`, `calculator_result`, `quickscan_email`, `funnel_start`, `funnel_step`, `appointment_step`, `appointment_booked`, `click_phone`, `click_whatsapp`, `click_login`, `cta_click`, `newsletter_click`, `webinar_registered`, `generate_lead`, `whatsapp_click` |

Problemas:

| # | Problema | Evidência | Gravidade |
|---|----------|-----------|-----------|
| 1 | O banner não pede consentimento: diz "Als je doorklikt, ga je hiermee akkoord" e só tem "Ok, ik begrijp het!", sem recusar | texto e botões do banner em todas as 8 páginas | Crítica (GDPR/ePrivacy) |
| 2 | GA4, Google Ads e Meta Pixel disparam e gravam cookies antes de qualquer clique | cookies `_ga`, `_ga_G7GTTE1GXD`, `_gcl_au`, `_fbp`; hits `page_view`, `gtag.config` do Ads e `fbq trackSingle` no primeiro carregamento | Crítica |
| 3 | Sem Consent Mode v2 | `gcd=13l3l3l3l1l1` antes e depois do clique no banner | Alta (afeta remarketing e conversões do Google Ads no EEE) |
| 4 | WhatsApp medido duas vezes no GA4, com nomes diferentes | um clique gerou `whatsapp_click` e `click_whatsapp` (um de cada contêiner) | Média |
| 5 | Um clique no telefone dispara duas ações de conversão do Google Ads | rótulos `TvExCMTg0JcBENqR5qED` e `spQ8CIbKx5cBENqR5qED` no mesmo clique | Média (conferir no Google Ads se as duas contam como principais) |
| 6 | Clique no WhatsApp (link `wa.me` da página de contato) não disparou conversão do Google Ads | 0 rótulos no clique; existe uma tag de conversão ligada ao gatilho `whatsapp-button` que não foi acionada por esse link | Média (a confirmar) |
| 7 | Dois contêineres GTM com GA4 e Google Ads nos dois | ambos carregam em todas as páginas | Média (origem dos itens 4 a 6; manutenção duplicada) |

O que está certo: política de privacidade ligada em todas as páginas; `page_view` não duplicado (1 por carregamento); `click_phone` dispara uma vez; funil de agendamento do Calendly já envia eventos ao `dataLayer`.

Auditoria de base (`node .claude/skills/auditing-site-tracking/scripts/audit.js clients/hanno/audit.config.json`, página `/service/contact/`): 8 de 14 passam.

Não verificado: o agendamento completo no Calendly, o Typeform e as calculadoras (não enviamos formulários nem agendamentos reais); se a tag `AW-876185818` pertence à conta `853-011-8929`.

## Nível 2 — Correção (proposta; exige acesso ao GTM)

A correção é feita no GTM, não com snippet no site:

1. Trocar o banner por um com Aceitar e Recusar (CMP certificada pelo Google, ou o banner próprio ligado ao GTM).
2. Consent Mode v2: `consent default` negado no início do contêiner e `update` conforme a escolha.
3. Exigir consentimento nas tags: GA4 e Google Ads pelo Consent Mode; Meta Pixel e Hotjar só após consentimento de marketing/analytics.
4. Unificar em um contêiner (ou remover do segundo o que duplica o primeiro): um evento de WhatsApp, uma conversão por ação.
5. No Google Ads, revisar quais ações de conversão são principais e ativar conversões otimizadas, se fizer sentido.

## Eventos de teste gerados (2026-11-30)

GA4: cerca de 11 `page_view`, 1 `whatsapp_click`, 1 `click_whatsapp`, 1 `click_phone`, 1 `scroll`. Google Ads: as duas tags de conversão do telefone dispararam uma vez (sem clique em anúncio antes, não entram como conversão no relatório). Meta: PageViews dos carregamentos.
