# INSS Fácil — PRD

## Problema original
App para ajudar pessoas (idosos, baixa escolaridade) a fazer pedido no INSS sozinhas ou com advogado. Integração (simulada) com gov.br / Meu INSS; perguntar o que a pessoa tem, se tem laudo, orientar didaticamente; ajuda jurídica com análise online de documentos e reunião Google Meet. Benefícios: auxílio-doença, auxílio-acidente, BPC, pensão por morte e todas as aposentadorias. Tipo de pedido identificado por perguntas simples e análise de documentos (foto). Envio e resposta por áudio. Logo parecido com o Meu INSS. Cobrança: só se deferido e recebido; 15% (sem advogado) / 30% (com advogado) sobre retroativo em 12 parcelas; recurso/judicial exige advogado; formulário de adesão com aceite. Asaas para boletos. Armazenar documentos.

## Escolhas do usuário
gov.br simulado (tutorial) · Claude Sonnet 5 · Google Calendar API para Meet · login email+Google · marketplace de advogados · Asaas

## Arquitetura
- Backend FastAPI + MongoDB (server.py): auth JWT + Emergent Google, triagem com regras, IA Claude Sonnet 5 (SSE), visão Gemini 2.5 Flash p/ documentos, STT gpt-4o-mini-transcribe, TTS tts-1, Emergent Object Storage, advogados (seed), agendamentos, adesão, chat.
- Frontend Expo Router: (auth) login/signup, (tabs) Início/Advogados/Mensagens/Perfil, (onboarding) triage/result/adhesion, voice, documents, govbr, appointments, billing, lawyers/[id], chat/[id].

## Implementado (2026-11-14)
- Login email/senha e Google; logout revoga token
- Triagem 1 pergunta por tela, 11 benefícios; resultado com orientação IA + botão "Ouvir"
- Atendente por voz (gravar → transcrever → identificar pedido + lista de documentos → resposta falada); fallback escrito
- Documentos: foto/galeria/PDF, armazenamento, leitura por IA (tipo, resumo, benefício, qualidade)
- Advogados, agendamento, chat; adesão 15%/30% com aceite e upgrade para advogado
- Tutorial gov.br/Meu INSS com áudio; tela de boletos informativa; logo próprio

## MOCKADO
- Link do Google Meet é gerado aleatoriamente (falta Google Calendar API)
- Resposta do advogado no chat é automática
- Boletos Asaas não integrados

## Backlog
- P0: Integração Asaas (cobrança após deferimento, 12 boletos)
- P0: Google Calendar API para criar reuniões Meet reais
- P1: Painel do advogado (login de advogado, ver clientes/documentos, responder chat)
- P1: Status do pedido no INSS (protocolo manual) e lembretes
- P2: Aumentar tamanho da fonte no app; dividir server.py

## Iteração 4 (jun/2026)
- Atendimento por IA (app/support.tsx + /api/support/chat): Claude com reserva ChatGPT, histórico salvo, botão "Falar com advogado" em negativa/recurso/pedido explícito; eventos "support.message" enviados ao CRM (webhook genérico já existente).
- Google Drive: conta de serviço (secret GOOGLE_SERVICE_ACCOUNT_JSON_B64 + pasta em Integrações; exige Drive compartilhado) OU login Google do admin; botão "Enviar arquivo de teste".
- Admin extra: alexmelem@hotmail.com.
- Validado: Claude/ChatGPT ok, /api/config sem segredos, notificações ligadas à Home.

## Iteração 5 — Concessão, financeiro e desconto
- Admin marca "Benefício aprovado" (case-update deferido) → notificação "granted" + e-mail.
- POST /admin/clients/{id}/retroativo {retroativo_value} → 1 boleto (% contrato). POST /admin/clients/{id}/mensalidades {monthly_value} → 12 boletos (% sobre cada mensalidade, venc. dia 10). Sem ASAAS_API_KEY = modo demonstração (página /api/billing/slip/{id}?s=assinatura imprimível).
- App: /billing "Meu financeiro" (resumo, imprimir/compartilhar, copiar código/PIX); /debit autorização de desconto (PrevSempre/Banco Mercantil ou boleto; titularidade, sem representante legal, UF≠AC/RO/TO, declaração de subsistência).
- Adesão exige authorize_discount; procuração e declaração com cláusula de desconto de honorários.
- PrevSempre sem API pública: integração manual (admin muda status e abre app.prevsempre.com.br).

## Iteração 6 — Contatos, pasta por cliente, Facebook/Instagram
- Contatos: /contact (WhatsApp, telefone, CEP com ViaCEP /api/cep/{cep}, endereço estruturado, melhor horário); user.contact_complete.
- Balão "Quero Análise!" na Home → /contact?next=analysis (se faltar contato) → quiz → documentos.
- Pasta individual por cliente no Drive (id salvo no usuário: drive_folder_service_account/oauth) + "Ficha do cliente.txt" atualizada a cada mudança de dados.
- Login com Facebook (OAuth no backend, ticket de uso único; botão só aparece com META_APP_ID/META_APP_SECRET).
- Leads de anúncios Meta: /api/webhooks/meta (verify token + assinatura X-Hub-Signature-256), busca lead com META_PAGE_ACCESS_TOKEN, /admin/leads (status, WhatsApp), e-mail à equipe, evento CRM lead.created.
- Links de divulgação ?origem=instagram|facebook|whatsapp|anuncio → user.source, contagem por origem no painel.
- Pendente: usuário criar app na Meta e cadastrar chaves.

## Iteração 8 — Acesso reduzido e fluxo jurídico
- Cliente: abas Advogados/Mensagens ocultas; "Falar com advogado" removido; "Preciso de ajuda" abre a atendente virtual.
- Resultado da análise: oferta de apoio jurídico (30%) x sozinho (10%), pedido do login Meu INSS com "Pular" e alerta "Informação pendente" na Home.
- Reunião com advogado só após análise + apoio jurídico aceito (backend 403 falta_analise/falta_apoio_juridico; /api/meeting-eligibility). Após aceite com advogado, abre a escolha de datas.
- Admin: aba "Reuniões agendadas" com resumo e documentos; aba Financeiro com inadimplentes; /api/ai/explain (explicar mais fácil/exemplo) no quiz.

## Iteração 9 — Escolha após a análise
- Resultado: 2 opções — "Continuar sozinho no Meu INSS" (/govbr passo a passo, grátis) ou "Continuar com a ajuda do App" (/(onboarding)/how-it-works). Escolha salva em user.path_choice (POST /api/path-choice) e aparece no resumo.
- how-it-works: vídeo (config process_video_url YouTube, editável no admin) ou animação narrada de 5 cenas; tabela de valores 10% x 30%; escolha → adesão.

## Iteração 10 — Planos com valor fixo
- Config: price_self 2500, price_lawyer 6000, price_upgrade 3000, installments 12 (fee_*_pct removidos).
- Adesão: plan guiado|juridico, price, installment_value; upgrade guiado→jurídico soma R$3.000 (total 5.500); rebaixar dá 400 ja_no_plano_completo.
- Cobrança: POST /admin/clients/{id}/cobrar (exige caso "deferido") emite 12 parcelas iguais do valor ainda não cobrado (1ª em 10 dias, depois dia 10). Upgrade após cobrança → +12 parcelas de R$250. Endpoints /retroativo e /mensalidades removidos.
- Cliente vê só parcela x quantidade (nunca total). Balão NoPayBubble "Não recebeu? Não paga!". Aviso: recurso CRPS/judicial só no plano jurídico.
