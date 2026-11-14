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
