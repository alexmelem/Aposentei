# RevenueCat — integrated (2026-12-10)
Memória da integração via integration proxy (nunca chamar a API REST do RevenueCat).

## Identifiers
- rc_project_id: proja7ca67e8
- apple_app_id: app17f0a26404
- play_app_id: appd7be23839c
- entitlement_lookup_key: pro
- offering_lookup_key: default
- Pacotes (Android/web usam também o Asaas; iPhone só a loja):
  - $rc_monthly -> prod5a854d6c52 (BRL 49,90 / P1M)
  - $rc_six_month -> prodb1043f00fb (BRL 269,46 / P6M, 10% off)
  - $rc_annual -> prodb69a1a8242 (BRL 479,04 / P1Y, 20% off)
- Dashboard: https://app.revenuecat.com/projects/proja7ca67e8
- bundle/package: com.aposentei

## Status: GET $INTEGRATION_PROXY_URL/internal/revenuecat/projects/ea43497d-258f-4a56-a389-3ac416dfcaa8/status
## Updates: POST .../products (upsert, amount_micros = price*1e6); DELETE .../products/%24rc_monthly; re-run /setup to recover ids.

## Store-side (usuário): credenciais .p8 e JSON do Play no dashboard; criar produtos com os mesmos IDs no App Store Connect e Play Console; testar via TestFlight/teste interno.
## App: src/utils/revenuecat.tsx (SubscriptionProvider/useSubscription), init no _layout.tsx, logIn no AuthProvider, tela app/assinar-loja.tsx.
- iPhone: o que a App Store não vende (Intermediário, Pró, créditos, usuários extras, Pix/boleto) mostra aviso + "Abrir o site para pagar" (PagarNoSite, rota /api/web/<tela>). SemCompraIos também oferece o site.
- PENDENTE: compra na loja não libera plano/créditos no backend (playbook gerenciado proíbe webhook/estado no servidor).
- Pacotes extras (entitlement pro): intermediario_mensal prodb6c458e0d0 (149,90), intermediario_semestral prod5129f4cddb (809,46), intermediario_anual prod800ffe56bc (1439,04), pro_mensal prodbebe387c78 (229,90), pro_semestral prode767af59ad (1241,46), pro_anual prod200ddc1185 (2207,04).
- iPhone Brasil (iOS 26.5, acordo Apple/CADE): aviso do site só como TEXTO estático (sem link acionável). Link acionável exige entitlement com.apple.developer.storekit.custom-purchase-link.allowed-regions = br + StoreKit External Purchase (showNotice) + relatório mensal à Apple — não implementado.
- 2026-12-10: upsert BRL+USD dos 9 pacotes ok na API do proxy, mas a Test Store só tem produto para $rc_monthly e $rc_annual (pro.six_month, pro.intermediario_*, pro.pro_* sem "product data"). Possível defeito de provisionamento — escalar ao suporte.
- 2026-12-10 (regra Apple Brasil): src/utils/compras.ts resolve o modo no iPhone (canMakePayments -> canOpen/canPresent/isEligible via expo-iap). "externo" = só Asaas (abrirPagamento com aviso da Apple + token salvo em POST /api/compra-externa/token, coleção apple_compra_externa); "apple" = só RevenueCat; "nenhum" = sem compras. Android/web = Asaas. RevenueCat só no iPhone (rcEnabled). Entitlement custom-purchase-link.allowed-regions=["br"] + plugin expo-iap em app.config.js. Selo oficial assets/images/apple-compra-no-app-*.png.
- Google Play saiu: Android só Asaas (RevenueCat só iPhone). abrirPagamento usa expo-iap openExternalPurchaseLink (aviso + token). Modo: isExternalPurchaseLinkAvailable.
- Falta: envio mensal dos tokens à Apple (External Purchase Server API) — não implementado.
- 2026-12-10: preços da loja +15% (Básico 57,38/309,88/550,90; Intermediário 172,38/930,88/1654,90; Pró 264,38/1427,68/2538,10). Asaas mantém o preço normal.
- Servidor: backend/lojas.py + POST /api/loja/confirmar (confere na Apple/Google e cria servico_pedidos pago, pedido_id apple_<origTx>/google_<token>), POST /api/loja/apple/notificacoes (Server Notifications V2 -> renova/reembolso), loop _relatorios_lojas_loop (Apple até dia 15 do mês seguinte; Google externalTransactions), GET /api/admin/lojas/relatorios.
- Segredos: APPLE_ISSUER_ID, APPLE_KEY_ID, APPLE_PRIVATE_KEY, GOOGLE_PLAY_SA_JSON (opcional APPLE_AMBIENTE=sandbox).
- Android voltou a ter Google Play (RevenueCat) além do Asaas; Asaas no Android via openExternalPurchaseLink (token Play).
- 2026-12-10 chaves: APPLE_* salvas, mas a Apple responde 401 (provável chave que não é "In-App Purchase" do App Store Connect ou app com.aposentei em outra conta). APPLE_PRIVATE_KEY veio só com o miolo do .p8 (lojas._p8 monta o PEM). GOOGLE_PLAY_SA_JSON salvo é uma API key (não JSON); fallback GOOGLE_SERVICE_ACCOUNT_JSON autentica, mas o projeto 367681394420 não tem a Google Play Android Developer API ativada.
- 2026-12-11: Apple OK (chave Compra dentro do app WYLQ68L5YB; sandbox responde 404 p/ transação falsa = autenticado; produção 401 até o app ter vendas ao vivo -> lojas.apple_transacao cai no sandbox em 401/404). Google: API ativada, conta inss-facil-google-drive@... (GOOGLE_SERVICE_ACCOUNT_JSON, fallback) responde 401 sem permissão -> falta convite no Play Console.
