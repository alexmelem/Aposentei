#!/bin/bash
# Gera a versão web do app (servida pelo backend em /api/web) — rodar após qualquer mudança no frontend.
set -e
cd /app/frontend
rm -rf /tmp/webapp
EXPO_WEB_BASE=/api/web EXPO_PUBLIC_BACKEND_URL= npx expo export -p web --output-dir /tmp/webapp > /tmp/webexport.log 2>&1
cd /tmp/webapp
sed -i 's#<html lang="en">#<html lang="pt-BR">#' index.html
sed -i 's#<title>[^<]*</title>#<title>Aposentei! — Peça seu benefício do INSS pelo site ou pelo celular</title><meta name="description" content="Análise grátis do seu direito no INSS em 2 minutos: auxílio-doença, BPC, pensão por morte, salário-maternidade e aposentadorias. Você só paga depois de receber.">#' index.html
# Google Tag Manager (anúncios Google) — GTM-PC5PPXT9
sed -i 's#<head>#<head><script async src="https://www.googletagmanager.com/gtm.js?id=GTM-PC5PPXT9"></script><script>window.dataLayer = window.dataLayer || [];function gtag(){dataLayer.push(arguments);}gtag(\x27js\x27, new Date());</script>#' index.html
rm -rf /app/backend/webapp
cp -r /tmp/webapp /app/backend/webapp
echo "web build ok"
