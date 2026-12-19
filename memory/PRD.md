# Aposentei! (antigo INSS Fácil) — PRD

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

## Iteração 11
- Login Meu INSS só pedido após contratar (card na adesão concluída; alerta na Home só com adesão).
- "Tirar dúvidas por escrito" → "Atendimento e Suporte". "Descobrir de novo" removido; /analysis mostra resultado salvo (GET /api/triage/history) e permite mudar de ideia.
- Chamadas automáticas (_nudge_once no loop horário): análise positiva, sem adesão, triagem >2 dias → até 3 avisos (app+e-mail) a cada 4 dias. POST /api/admin/notifications/run-nudges.
- Estúdio IA (admin, aba "Estúdio IA"): gera rascunhos de textos do app, orientações/perguntas da análise (config quiz_guidance, privado, injetado no QUIZ_PROMPT) e pedidos de melhoria com especificação + prompt para o Emergent + como aplicar. Publicar/Descartar; nada muda até publicar. Endpoints /api/admin/ai-studio/*.

## Iteração 12
- DELETE /api/admin/clients/{id} (apaga usuário e dados relacionados; admin não pode ser excluído) + botão "Excluir cliente" com confirmação.
- Cadastros de teste (@example.com) removidos do banco de preview (33). Produção é outro banco.
- Aba "Reuniões agendadas": alternância Calendário/Lista com calendário mensal e marcações (MeetingsCalendar).
- Pendente: chaves ASAAS_API_KEY, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET.
- Plano guiado agora também gera documentos para assinar: Procuração para requerimento administrativo (empresa como outorgada, sem CRPS/judicial, com autorização de desconto), Termo de representação, Declaração do plano guiado e Termo de autorização de débito PrevSempre (kind autorizacao_desconto, também gerado no plano jurídico).
- Fix: assinatura (POST /api/legal-docs/sign) usa plano/valor da adesão (guiado ou jurídico). Status ordenado; nomes de arquivo com INSS/PrevSempre.
- Status das integrações: ativas = IA (Emergent key), e-mail (Emergent managed), ViaCEP, storage. Sem chave = Asaas (demo), Google Agenda/Meet/Drive, Autentique, Meta. PrevSempre manual. gov.br simulado.

## Status integrações (verificado)
- Asaas: ATIVO (sandbox), testado: cliente + 12 boletos reais criados (tests/asaas_sandbox_check.py).
- Google Agenda/Drive: código pronto (OAuth admin ou conta de serviço), GOOGLE_CLIENT_ID/SECRET ausentes → não conectado.
- Drive: pasta por cliente agora "Nome - CPF 000.000.000-00" (fallback nome+email); envio automático em upload, assinatura, selfie, gov.br e resumo.

## Identidade visual (nova)
- Logo vetorial (react-native-svg) em src/components/LogoMark.tsx + Logo.tsx: quadrado amarelo #FFC928 com sombra/contorno preto e check; "INSS" preto, "Fácil" azul.
- Paleta: primária azul #1F5FD6, secundária preta #111318, terciária amarelo claro #FFF4CC, accent amarelo #FFC928.
- Ícones do app/splash/favicon gerados por frontend/scripts/render_icons.py.
- Pendente: GOOGLE_SERVICE_ACCOUNT_JSON salvo incorretamente (só o ID da chave) — reenviar JSON completo + link da pasta em Admin > Configurações.

## Reuniões e Asaas (novo)
- Toda reunião recebe link automático: Google Meet se o Google Agenda estiver conectado; senão sala Jitsi (meet.jit.si/INSSFacil-...). Reuniões antigas sem link foram preenchidas.
- Admin/advogado pode trocar o link: POST /api/admin/appointments/{id}/meet-link (tela admin/request/[id]) — cliente é notificado.
- Aviso de pagamento Asaas: POST /api/admin/asaas/webhook-setup (botão em Integrações). Já registrado para o preview; no app publicado, clicar o botão uma vez.
- Lembrete de reunião: _reminder_loop (a cada 5 min) envia e-mail + aviso no app ~1h antes, uma vez por reunião (reminder_sent_at). Testado (tests/reminder_payment_check.py).
- Agradecimento de parcela paga: webhook Asaas PAYMENT_CONFIRMED/RECEIVED → aviso no app + e-mail, sem duplicar. Testado.
- Asaas produção: definir no slot LIVE ASAAS_API_KEY (chave real) e ASAAS_ENV=production; depois publicar e clicar "Ativar aviso de pagamento".
- Asaas: ambiente agora detectado pelo prefixo da chave ($aact_prod → produção). Chave de produção validada (leitura). ASAAS_API_KEY é "shared" → preview e publicado usam a mesma chave real. Usuário colocou a chave sandbox no campo ASAAS_ENV por engano (corrigir para "production").
- GOOGLE_SERVICE_ACCOUNT_JSON continua inválido (não foi atualizado).

## Escolha pós-análise (novo)
- Componente PlanChooser (src/components/PlanChooser.tsx) com 3 opções: Guia grátis (→ /govbr), Plano de Apoio do App (R$2.500, → adhesion lawyer=0), Apoio Jurídico (R$6.000, → adhesion lawyer=1). Usado em quiz (resultado), result, analysis, how-it-works. Telas encurtadas, sem repetição.
- "Uso Guiado do App" renomeado para "Plano de Apoio do App" (app + documentos).
- Recibo PDF com logo: GET /api/billing/receipt/{id}?s= (só parcelas pagas), botão em Meu financeiro, link no e-mail de agradecimento.
- Lembrete de vencimento 3 dias antes (e-mail + aviso), uma vez por boleto.
- Confirmar/remarcar reunião pelos links do e-mail de lembrete: GET /api/appointments/{id}/rsvp?a=confirm|reschedule&s=; admin vê a resposta; remarcação avisa e-mail da equipe.
- Login Google (Emergent): troca do session_id centralizada no AuthProvider (web: lê #session_id ao abrir e limpa a URL; celular: listener de deep link + getInitialURL; guarda contra envio duplo). Backend /api/auth/session conforme playbook.
- Claude atualizado para claude-sonnet-5-5 (fallback gpt-5.2). Testado: ambos "ok".
- Limpeza: boletos de demonstração antigos apagados (db.billings mode=demo).
- Tela de resultado: AskBox (src/components/AskBox.tsx) — cliente responde/pergunta à IA (/api/ai/ask com contexto da orientação).
- Remarcar no app: botão "Remarcar" em Minhas reuniões → /help?reschedule=ID → POST /api/appointments/{id}/reschedule (valida horário, move evento Google se conectado, reseta lembrete, avisa cliente e equipe). Link do e-mail "Preciso remarcar" orienta a usar esse botão.
- Planos pós-análise: NoPayBubble no topo ("INSS negou? Você não paga nada!"), cartões "Faça você mesmo" (grátis), "Plano de Apoio do App" (guiado + protocolo pela equipe), "Apoio Jurídico" (análise jurídica, INSS até Justiça), selo "Só paga se o INSS aprovar".
- Responder falando: MicButton (src/components/MicButton.tsx) no AskBox; webm no web, m4a no celular; fluxo de permissão com Abrir configurações.
- Cancelar reunião: POST /api/appointments/{id}/cancel (dono; libera horário; remove evento Google; avisa equipe). Cartão cancelado esconde "Entrar na reunião".
- Drive: GOOGLE_SERVICE_ACCOUNT_JSON válido (inss-facil-google-drive@project-30d6ae0b-...). Pasta "INSS Facil - Clientes" (1tU13j8KGRqYmDOmxBgm2W6zmiLLBTNjz) é do Gmail pessoal alexmelem@gmail.com → upload falha: "Service Accounts do not have storage quota". Precisa Drive compartilhado (Workspace) OU OAuth do admin. drive_folder_id já salvo na config.
- Armazenamento: usuário escolheu Emergent Object Storage (já em uso). Admin > cliente: "Baixar pasta do cliente (ZIP)" → GET /api/admin/clients/{id}/pasta.zip (pasta "Nome - CPF" com ficha + todos os documentos). Drive fica opcional (exige Drive compartilhado Workspace).
- PlanChooser: nos planos pagos, tocar no cartão abre as 2 confirmações + "Quero este plano" dentro do próprio cartão (POST /adhesion). Letra pequena: "Análise preliminar. Documentos adicionais podem ser solicitados." Quem já tem plano é levado à tela do plano.
- Upgrade p/ Apoio Jurídico: só aparece para quem tem Plano de Apoio do App (tela do plano / analysis / LegalOfferBubble com oferta "Quero migrar"). Textos de upgrade removidos para quem não tem plano.
- Agendamento (/help): botão "Mandar áudio" (MicButton) — grava, salva o áudio no armazenamento (documento kind=audio_agendamento, visível ao advogado) e escreve a transcrição na observação.
- Drive desligado (drive_folder_id vazio) — arquivos ficam no armazenamento Emergent + ZIP por cliente no admin.
- Pós-análise agora tem SÓ 2 balões (PlanChooser): "Faça você mesmo" (→ /govbr) e balão amarelo "Quero ajuda" (→ nova tela /plans com PaidPlans: Apoio do App e Apoio Jurídico, confirmações dentro do cartão).
- Telas de pagamento simplificadas: adhesion (plano já contratado mostra só "Meu plano" + próximos passos, sem caixas repetidas e sem botão de débito duplicado); billing (só a próxima parcela em aberto tem botões: boleto + PIX + "Mais opções"; demais parcelas compactas; sem plano repetido).
- Vídeo animado "Como funciona o pagamento" (StoryVideo + PAYMENT_SCENES, amarelo, com narração "Ouvir") em Meu financeiro (/billing) e na tela de planos (/plans). StoryVideo é reutilizado em "Como funciona".
- Correções it.16: quem já tem plano e toca num plano em /plans vai para a tela do plano (preço de upgrade correto); "Plano Plano" corrigido; botões de "Meu plano" com largura igual.
- Débito automático: debit_discount_pct (padrão 10%, editável em Ajustes). Ao gerar as 12 parcelas (/admin/clients/{id}/cobrar), se débito PrevSempre não recusado → total com desconto. Telas de débito/financeiro/vídeo mostram o desconto. Testado (tests/discount_offer_check.py, sem Asaas).
- Simulador de parcelas (InstallmentSimulator) na tela /plans: valor do benefício → parcela, % do benefício, quanto sobra, valor com desconto automático.
- Oferta de Apoio Jurídico: ao mudar o caso para "exigencia" ou "indeferido", quem não tem advogado recebe aviso no app + e-mail (1 vez por situação; preço de mudança para quem tem Plano de Apoio do App, preço cheio para quem não tem plano).
- Salário-Maternidade: novo benefício (salario_maternidade) no catálogo, na triagem e nas IAs. Quando a análise indica esse benefício, aparecem só 2 opções: "Faça você mesmo" e balão amarelo "Quero ajuda no Salário-Maternidade" → /plans?kind=maternidade com um único plano (1 salário mínimo = R$ 1.621, pagamento único; config price_maternity / maternity_installments em Ajustes). Sem simulador, sem Apoio Jurídico/upgrade e sem ofertas de migração. Testado (tests/maternity_check.py).
- Mostrar senha: PasswordInput (olho) em login, cadastro, admin-login e gov.br.
- Admin > cliente > Andamento: novos status "Avaliação social marcada"; para perícia/avaliação aparecem campos Data/hora e Local → aviso no app + e-mail. Resultado (deferido/indeferido) também envia e-mail.
- Indeferido: oferta de Apoio Jurídico (inclusive Salário-Maternidade) com pagamento complementar = preço do Apoio Jurídico do benefício − valor já contratado. GET /api/plan-options centraliza preços por benefício, flag denied e upgrade {label, allowed}.
- Auxílio-Doença: Apoio do App = 1 salário mínimo (R$ 1.621, parcela única); Apoio Jurídico = 2 salários mínimos (R$ 3.242 em 2x). Configs price_ad_self, price_ad_lawyer, ad_lawyer_installments. Simulador oculto.
- Contrato de Adesão — Termos Gerais (contrato_adesao) gerado em toda contratação paga junto com os demais documentos, assinado com selfie.
- Salário-Maternidade: lista de documentos própria (certidão de nascimento/guarda/adoção, RG, CPF, carteira/CNIS, comprovante de residência, atestado).
- Lembrete do desconto: quem escolheu boleto recebe aviso + e-mail "Pague 10% menos" a cada 30 dias (até 3x).
- Testado: tests/iter_ad_case_contract_check.py.
- Resultado da análise (quiz e /result): só o resultado + 2 balões (Faça você mesmo / Quero ajuda). Prompt da IA não lista documentos/passos. Documentos ficam no guia /govbr (GET /api/benefit-docs, lista por benefício).
- BPC: GET /api/pending → avisos na tela inicial (home-pending-gov, home-pending-cadunico) pedindo login do Meu INSS e CadÚnico atualizado; /documents?kind=cadunico.
- Cartão de crédito: POST /api/billing/card/{payment_id} cria cobrança CREDIT_CARD com card_discount_pct (10%) e cancela o boleto; botão "Pagar com cartão (10% de desconto)" na próxima parcela.
- Contrato: CONTRATADA com CNPJ 29.242.165/0001-51, representada por Alex Albuquerque Jorge Melem, CPF 003.670.292-78 (configs company_cnpj/company_rep_name/company_rep_cpf).
- Nova análise: botão "Fazer nova análise" (analysis-new) em Minha análise; análises anteriores listadas (analysis-history) — cada quiz cria nova triagem, as antigas ficam salvas.
- Cartão: estado de carregando/erro por parcela.
- It.19 correções: aba Clientes do admin não quebra (dados limpos ao trocar aba); "Voltar" de admin cai em /admin; resultado não-elegível não aparece como "Boa notícia" (campo elegivel no resultado do quiz); /result usa as respostas do quiz; app não desloga em falha de internet (só 401/sessão inválida); análises anteriores tocáveis; página 404 em PT-BR; botão "voltar cena" desabilitado na 1ª cena.
- Login mantido sem internet (usuário salvo em AsyncStorage inss_facil_user); /triage/latest e admin usam benefit_name do resultado da IA.

## CNIS – Aposentadoria por tempo de contribuição (Jun/2026, iteração 23)
- /cnis: guia de emissão, envio do PDF (pypdf), IA lista vínculos e marca possíveis tempos especiais; usuário informa função + confirma; cálculo com todas as regras (direito adquirido, regra geral EC 103, pontos, idade progressiva, pedágio 50%/100%, idade de transição). Tempo especial só por enquadramento profissional (Dec. 53.831/64 e 83.080/79, até 28/04/1995).
- Apoio R$ 100 (Asaas, Pix/Boleto/Cartão) exige login do Meu INSS (CPF+senha) com consentimento LGPD; equipe anexa o CNIS em Admin > Cliente; cliente avisado no app e por e-mail. Webhook marca "pago".
- Consentimento LGPD obrigatório (GovConsent) e exclusão do login a qualquer momento (DELETE /api/gov-credentials) em /govbr-account e /cnis.
- Atalho na Home e no Resultado quando o benefício é aposentadoria_tempo.

## Iteração 24 (Jun/2026)
- Contrato genérico: contratada = empresa de apoio administrativo (razão social/CNPJ, assinada só pelo sócio), advogados conveniados; cláusulas Meu INSS, vencimento antecipado, cancelamento na rescisão, multa 30% (antes do deferimento) / 50% (judicial). Sem "escritório"/OAB.
- Cartão Asaas: à vista 10% desc.; parcelado até 3x com juros (card_interest_pct, tabela Price) mostrados antes de pagar, com confirmação.
- Auxílio-doença: App 1 SM único; Jurídico 2 SM em até 2x; complemento = diferença.
- /fill-data: fotos RG/CNH + comprovante → IA preenche dados → documentos regenerados.
- Admin: aba "Pedidos CNIS"; preço do apoio CNIS configurável (100). Baixa automática por consulta ao Asaas (testado com Pix real de R$5 em produção — OK).
- Alerta de aposentadoria: data da regra mais próxima salva da análise do CNIS; aviso no app + e-mail no dia.

## Iteração 25-26 (Jun/2026)
- Rescisão pelo app (/rescission): multa automática 0% (7 dias) / 0% deferido / 30% antes do deferimento / 50% status "judicial" (novo: Processo na Justiça). Cobrança da multa (Asaas) em Meu financeiro, e-mail à equipe para cancelar no INSS. Bloqueia upgrade e cobrança do plano após rescisão.
- Vencimento antecipado automático: parcela >30 dias vencida → cobrança única (restantes + 2% multa + 1% a.m. juros), parcelas antigas ANTECIPADA (webhook não sobrescreve).

## Iteração 27-28 (Jun/2026)
- /fill-data: balão individual por documento (RG/CNH, CPF, comprovante, CTPS todas as páginas, CNIS com opção paga) + extras do benefício; CTPS e CNIS sempre separados (inclusive no quiz e em /documents).
- Aviso aos 20 dias de atraso antes do vencimento antecipado.
- "Preciso de ajuda" único por página (govbr, quiz).
- Admin: aba "Tarefas pendentes" (padrão), da mais antiga para a mais nova, com "Marcar como feita".
- Texto de marketing: /app/memory/marketing_texto_app.md

## Iteração 29 (Jun/2026)
- Política de Privacidade pública: /api/privacidade (links no login, cadastro e perfil). Página de divulgação: /api/conheca (links das lojas em Ajustes).
- Aviso de IA (AiNotice) em quiz, documentos, análise, fill-data e CNIS.
- Excluir minha conta (Perfil): acesso encerrado na hora; equipe valida em Tarefas ("Validar exclusão de conta"), pode restaurar ou excluir definitivamente. Cliente não é avisado sobre a validação; e-mails param.

## Iteração 30 (Jun/2026)
- Lembrete "Está difícil fazer sozinho?" (DiyHelpReminder) em /govbr e /documents → /plans.
- Admin clientes: só ativos, filtros por situação, totais e valor pago/em atraso por cliente.
- Procuração com poderes para constituir/substabelecer advogados conveniados (ad judicia et extra + especiais INSS/CRPS/Justiça Federal).
- ErrorBoundary global; chat com denunciar/bloquear (tarefa "denuncia").
- Exclusão de conta: equipe tem 7 dias para contestar; sem contestação exclusão automática + e-mail ao cliente; contestação avisa o motivo.

## Iteração 31 (Jun/2026)
- Apoio Jurídico: + retro_pct (10%) sobre o valor retroativo (INSS ou Justiça): no contrato, nota pequena nos planos/adesão/upgrade, /api/conheca e marketing. Admin cobra na ficha (valor retroativo + confirmação), cobrança única (lock).
- Admin: exportar planilha (CSV) das tarefas pendentes via link de uso único.

## Iteração 32 (Jun/2026)
- Indicação Premiada: código por cliente (/referral), referral_bonus R$100 para quem indica e para o amigo assim que o amigo contrata; crédito abatido nas parcelas (mínimo R$5; conta no total cobrado). Campo no cadastro e /api/conheca?ref=.
- Admin: planilha CSV de clientes ativos (pago/em atraso) e de tarefas.

## Jun/2026 — Nova Landing Page (/api/conheca)
- Template em /app/backend/landing_template.html (cache em memória: reiniciar backend após editar).
- Vídeo animado (6 cenas em HTML/CSS: triagem, resultado, documentos, selfie, avisos, concedido) com pausar/avançar/voltar.
- Chamadas: "Só paga se o benefício sair" + "Descubra seu direito em 2 minutos". Público 50+ (fontes ≥19px, botões ≥56px).
- WhatsApp 5591988065060 (config `whatsapp_number` opcional), botão flutuante + CTAs. Mantém ?ref= de indicação.
- Revisão Play Store feita (relatório entregue ao usuário). Pendências: aviso "não é órgão do governo" dentro do app; URL web de exclusão de conta.

## Jun/2026 — Depoimentos + compartilhamento da Indicação
- Coleção `testimonials` (1 por cliente). Cliente com caso `deferido` escreve em /testimonial (nota, texto 20-600, consentimento); status pendente→aprovado/recusado pela aba Admin "Depoimentos". Cliente pode retirar (DELETE /api/testimonial).
- Landing /api/conheca mostra até 6 aprovados ("Quem usou, aprovou") com nome completo, cidade/UF e benefício.
- /referral: Enviar pelo WhatsApp, link visível, Copiar link, Outras formas.
- Testes: iteration_33 e 34 (backend 33/33).

## Jun/2026 — Play Store compliance + landing "app publicado"
- Componente OfficialNotice ("não somos órgão do governo") no login, início e perfil.
- Página pública /api/excluir-conta (GET/POST, e-mail+senha → _start_deletion via web; sem senha → db.deletion_requests + e-mail para equipe). Link na privacidade e no rodapé da landing. Usar essa URL na Play Console (Data safety).
- Convite de depoimento no e-mail de "deferido" com link assinado /api/depoimento?t=JWT(purpose=testimonial, 60 dias) → formulário web.
- AnalysisBubble: "Iniciar minha Análise" + selo GRÁTIS.
- Landing: selos Google Play/App Store sempre visíveis (sem link cadastrado → levam ao app web), selo "App disponível", galeria "Veja o app por dentro" com telas reais em /app/backend/static/landing (servidas por /api/landing-img/{nome}.jpg). Recapturar com /tmp/shots.py (playwright) se as telas mudarem.

## Iteração 36 — Aposentei!, parecer do PPP, requisição de documentos e data provável
- App renomeado para "Aposentei!" (telas, e-mails, landing, contrato, app.json name). Mantidos: paleta, bundle/package id, pasta raiz do Drive, prefixo de storage e cabeçalhos X-INSS-Facil-* do webhook (para não quebrar integrações).
- Aba "Análise PPP" ((tabs)/ppp.tsx): cliente envia PPP (kind=ppp), marca declaração de veracidade, POST /api/ppp gera cobrança Asaas UNDEFINED (boleto/PIX/cartão) de config.price_ppp_analysis (300). Pago (webhook, consulta ou baixa manual do admin) → IA escreve rascunho (_ppp_draft) → equipe revisa na ficha do cliente e libera (POST /admin/ppp/{id}/release). Cliente só vê o parecer liberado. Coleção ppp_analyses; aba admin "Pareceres PPP"; tarefa "ppp".
- Apoio Jurídico: POST /admin/clients/{id}/doc-request (PPP e contratos de trabalho de prefeitura/órgãos públicos) → aviso + e-mail + pendência na Home (/pending); item "recebido" quando o cliente envia documento daquele tipo. Coleção doc_requests; GET /api/doc-requests.
- Contrato: cláusula 4 (análise prévia sujeita a modificações), cláusula 12 (documentação é obrigação do contratante; declara veracidade e se responsabiliza), termo de representação idem. No app: componentes PreviewNotice e DocsResponsibility (resultado, análise, CNIS, adesão, documentos, PPP).
- Data provável: CNIS mostra cartão com a data (retirement_alerts) quando futura; POST /api/retirement/prebook reserva o pedido; adesão guarda scheduled_for; contrato ganha "PEDIDO AGENDADO"; tarefa de protocolo mostra a data; no dia o cliente é avisado.
- Aviso "não somos órgão do governo" sem a frase do Meu INSS gratuito.
- ATENÇÃO: o Asaas do preview aponta para PRODUÇÃO — POST /api/ppp cria cobrança real. A baixa manual do admin cancela a cobrança no Asaas.

## Iteração 37 — Ícone, PDF do parecer, contagem regressiva, pergunta de tempo especial, declarações IN 128
- Ícone/splash/adaptive/favicon novos com a marca "Aposentei!" (gerados por PIL; adaptive bg #1F5FD6). Landing: inicio.jpg corrigido; pontuação "Aposentei!." removida.
- Parecer PPP: liberação exige lawyer_id (nome + OAB gravados); GET /api/ppp/{id}/parecer.pdf?s=assinatura (link assinado) → botões Baixar/Compartilhar no app.
- GET /api/retirement → cartão "Falta para a sua aposentadoria: X meses e Y dias" na Home (home-countdown).
- Tempo especial: POST /api/special-work {has, professions, other} (users.special_work). CNIS: uma pergunta Sim/Não + profissões + (só se >1 vínculo) em qual trabalho; não pede mais função por vínculo. Aba PPP só oferece a análise se has=true (ou se já houver pedido); guia "Como conseguir o seu PPP"; resposta pode ser mudada a qualquer momento.
- Declarações IN 128 (/declarations + GET/POST /api/declarations; users.declarations): termo_responsabilidade (todos), declaracao_outro_regime (aposentadorias e pensão), autodeclaracao_rural (rural), declaracao_uniao_dependentes (pensão). Entram em SIGN_KINDS; /legal-docs/sign assina só os não assinados; versões antigas ficam como substituídas (sem apagar). Pendências na Home: declaracoes, assinar, certidao_casamento (pensão por morte; dispensada se declarou união estável).

## Iteração 38 — Carta do PPP, lembrete de assinatura, declaração do BPC
- POST /api/ppp/letter {empresa, funcao, periodo, empregado_atual} → PDF "Solicitação de PPP" (documento kind carta_ppp) + link assinado /api/ppp/letter/{doc}.pdf; formulário no guia da aba PPP (abrir/compartilhar).
- _sign_reminder_once (laço de lembretes + run-nudges): documentos SIGN_KINDS sem assinatura há >3 dias → aviso no app + e-mail; repete a cada 7 dias, máx. 3 (users.sign_reminder). Ignora sem adesão ativa e contas em exclusão.
- BPC: declaracao_grupo_familiar (users.declarations.grupo_familiar {renda_propria, membros[]}) com total e renda por pessoa; formulário em /declarations.
- Remetente dos e-mails fixado em "Aposentei!" (antes vinha de EMAIL_FROM_NAME = nome antigo).

## Iteração 39 — Home limpa, checklist, painel de assinaturas, revisão de lojas
- Home: um único cartão destacado de pendências (home-pending) → /checklist ("Meu pedido": falta fazer / já entregue). Ações secundárias atrás de "Mais opções". Removidos bloco de etapas e botão de ajuda duplicado.
- GET /api/checklist; GET /api/admin/signatures + aba admin "Assinaturas".
- Revisão de lojas (somente relatório): bloqueador iOS = falta "Entrar com a Apple" (há login Google/Facebook). Avisos: coleta de senha gov.br, consentimento explícito p/ IA de terceiros (Apple 5.1.2), pagamento externo do parecer PPP, usesNonExemptEncryption ausente.
- Iteração 40: aba admin Assinaturas ganhou botão 'Chamar no WhatsApp' (wa.me com mensagem pronta; usa users.whatsapp ou phone).
- Iteração 41: logo 'Aposent'+'ei!' azul (ícone com 'ei!' amarelo); quem informa que já trabalhou/contribuiu (triagem ou quiz IA: ja_trabalhou) recebe pendência/checklist 'Anexar o CNIS' e cartão no resultado.
- Iteração 42: Entrar com a Apple (POST /api/auth/apple, expo-apple-authentication, só iOS; APPLE_AUDIENCES no .env); guia do CNIS em 6 passos.
- Iteração 43: logo completo (selo + nome) em landing (barra azul), _page (privacidade/excluir-conta/depoimento), e-mails (cabeçalho em send_email), PDFs (_render_pdf); favicon /api/logo.png; mensagem WhatsApp simplificada.
- Iteração 44: logo embutido (backend/logo_data.py) servido em /api/logo.png e usado nos PDFs; botão WhatsApp nos pedidos de documentos do advogado (ficha do cliente; util src/utils/whatsapp.ts).

## Jun 2026
- Identificador Android/iOS alterado para com.aposentei; scheme 'aposentei'; APPLE_AUDIENCES inclui com.aposentei.
- Adicionado expo-asset (peer do expo-audio) e versões alinhadas ao SDK 58; expo-doctor 20/20.
- Página pública Termos de Uso em /api/termos; links no cadastro, login, perfil e na Política de Privacidade.
- Senha gov.br opcional com tela de aviso (GovWarning) + Concordo; botão Denunciar resposta (ReportAnswer, POST /api/ai/report, tarefa denuncia_ia).
- Fluxo plano pago: escolher plano -> /fill-data (documentos p/ contrato) -> /sign -> (Apoio Jurídico) /help agendar reunião.
- Aviso app privado: modal PrivateAppAck (POST/GET /api/me/private-ack) + links gov.br/inss e Meu INSS no OfficialNotice/GovWarning.
- Tutoriais StoryVideo em slides (Voltar/Próximo, arrastar, Etapa X de Y).
- Desempenho: GZip + índices extras.
- retro_pct Apoio Jurídico 20% (migração única migr_retro20).
- Reunião com advogado exige contrato assinado (falta_assinatura); reunião 'duvidas' com equipe sem exigir plano; faixa de planos na home; lembrete de planos no sininho a cada 3 dias (máx 3).
- Fase 1: áudio só no play; aceite Termos/LGPD no modal; documentos por categoria + obrigatórios/opcionais (/api/doc-requirements); leitura automática c/ dados, dica de foto e reorganização de tópico; selfie analisada (rosto + semelhança RG); fix selfie pendente; DIY sem pedir docs/senha; Mudei de ideia destacado; quiz BPC pergunta casados.
- Fase 2: médicos (/admin/doctors), laudo R$150 (/laudo), área do médico (/doctor), PIX automático Asaas ao médico, parceiros PrevDoc/Previdas sem médico cadastrado; módulo NF (Asaas /invoices) desligado (nf_enabled).
- Autentique: AUTENTIQUE_API_TOKEN válido; sandbox padrão false; webhook /api/webhooks/autentique marca signed.

## Iteração 46-47 (jun/2026)
- Agenda do médico: sem horários sobrepostos, layout corrigido, erro em vermelho
- Nota Fiscal automática no Asaas a cada pagamento confirmado (1 nota por pagamento, status por webhook INVOICE_*, lista e "tentar de novo" em Ajustes)
- Conta demo para lojas: revisao@aposentei.com / Revisao2026 (seed automático, sem e-mails reais, home mostra situação do pedido)
- Consultas médicas no Google Calendar da equipe: evento de 30 min com Meet, convite por e-mail ao médico e cliente, remarcação move o evento

## Iteração 48-50
- Consulta médica: cancelar/remarcar (cliente até 2 dias úteis antes; médico e equipe a qualquer momento), estorno Asaas, apaga evento no Google, avisos e lembrete 1 dia antes
- Repasse ao médico definido pelo admin (por médico e por consulta)
- Aba Médicos no painel; advogados com valor por reunião, % sobre cada boleto pago e PIX; tela Repasses aos advogados (PIX Asaas com 2 toques; status verificar em falha de rede)

## Iteração 51-52
- Tela inicial deslogada = criar conta (link "Já tem conta? Entrar"); login com "Esqueci minha senha" (código de 6 números por e-mail, 15 min, máx 3 pedidos/15 min, 5 tentativas; tokens antigos invalidados)
- Aba "Médico" no app do cliente, card na home e cartão de consulta médica na análise/resultado para benefícios por incapacidade/BPC

## Iteração 53-55
- Financeiro: relatório de repasses por mês (entrou, médicos, advogados, ficou com o app, a pagar)
- Balões de planos destacam "só paga depois de estar recebendo do INSS"
- Quiz: botão "Não tenho laudo médico!" com aviso do INSS e atalho para consulta pelo app
- Planos: etapas numeradas de cada plano e tabela comparativa Apoio do App x Apoio Jurídico
- Quiz/resultado: "Não sei emitir este documento" no pedido do CNIS oferece o apoio pago da equipe (abre /cnis?apoio=1 com o formulário aberto)

## Iteração 56-57
- Quiz: IA sempre pede CNIS para tempo de contribuição/último trabalho e laudo para doença/deficiência
- Termos/Privacidade/Conheça atualizados (telemedicina CFM 2.314/2022, app só agenda a consulta, cancelamento 2 dias úteis, esqueci senha, médicos parceiros, Autentique)
- Médico aceita termo de telemedicina no portal antes de abrir agenda
- Rodapé do cliente: Início, PPP e CNIS (duas análises na mesma aba), Consulta, Perfil

## Iteração 58 (lançamento)
- Site Conheça: app nas lojas a partir de jan/2027; botões levam à versão web completa em /api/web (mesma conta do app)
- Versão web: build estático do Expo em backend/webapp. REFAZER após mudar o frontend: cd frontend && EXPO_WEB_BASE=/api/web EXPO_PUBLIC_BACKEND_URL= npx expo export -p web --output-dir /tmp/webapp && rm -rf ../backend/webapp && cp -r /tmp/webapp ../backend/webapp (app.config.js só muda baseUrl quando EXPO_WEB_BASE está definido)
- SEO: canonical, robots meta, JSON-LD, /api/sitemap.xml, /api/robots.txt (Search Console: enviar sitemap)
- Limpeza única de clientes para lançamento (_launch_cleanup_once, marcador launch_cleanups "lancamento_2026_12"); mantém equipe, médicos, advogados, demo, depoimentos, ajustes. Rodou no preview por engano (56 clientes de teste apagados); teste@inssfacil.com recriado
- Vídeo comercial 30s vertical com narração: backend/scripts/make_ad.py -> media/aposentei_comercial_30s.mp4 (/api/media/aposentei_comercial_30s.mp4)

- Web: rodar /app/scripts/build_web.sh após mudanças no frontend (inclui GTM-PC5PPXT9, lang pt-BR e meta).
- Google Tag Manager GTM-PC5PPXT9 em todas as páginas (landing, _page, web app).

## Códigos de desconto (equipe) — concluído
- Painel Financeiro > Códigos de desconto: criar código com % próprio, validade, liga/desliga, nº de usos.
- Cliente usa no campo do código de indicação (cadastro) ou na escolha do plano; desconto no preço do plano e no % do retroativo; não soma com outros descontos (vale o maior).

## Atendimento médico por chat — concluído
- Chat paciente↔médico liberado após pagamento da consulta, com termo de consentimento (CFM 2.314/2022 + LGPD); texto, fotos e exames (PDF/imagem).
- Médico: abas Ativos/Inativos, não lidas, pedir documentos, link temporário (24h) da pasta de saúde, rascunho de laudo por IA ligado à análise previdenciária, parecer favorável/desfavorável, assinatura no Autentique (certificado). Ao assinar: laudo entregue, parecer gravado na análise, atendimento inativo.
- Avisos ao médico: notificação no celular (Emergent push; só no app publicado, precisa google-services.json para Android) + e-mail + aviso no app; lembrete diário no horário de atendimento cadastrado quando há atendimentos ativos.
- Equipe: vê todas as conversas (somente leitura); acessos de médico/equipe a dados de saúde ficam registrados (audit_log).

## Atendimento médico — melhorias (concluído)
- Assinatura qualificada (ICP-Brasil) no Autentique (document.qualified=true); cada médico usa o próprio certificado.
- Cadastro médico: seletor de especialidades; verificação do CRM (IA tenta o site do CFM; se bloqueado, a equipe confere pelo link e confirma). Serviço oficial do CFM exige chave contratada.
- Chat bem visível (cartão azul), aviso "texto ou áudio", áudio do paciente chega transcrito ao médico.
- Prazo de 2 dias úteis desde a abertura do chat (ou 1 dia útil após horário marcado); médico avisado 24h antes; vencido avisa equipe e paciente.
- Painel financeiro do médico (/doctor/finance).
- Laudo: IA opcional só para correlação com requisitos previdenciários; considerações e resultado final sempre do médico; confirmação de concordância antes de assinar; bloqueio de [COMPLETAR].
- Tutorial do laudo em /laudo e ciência obrigatória: consulta só para laudo previdenciário, sem tratamento/receitas (na contratação e no consentimento do chat).
- Firebase Analytics: tag /api/firebase.js em todas as páginas web (precisa FIREBASE_WEB_API_KEY). google-services.json adicionado ao app Android (push).

## Ajustes recentes
- Plano renomeado: "Contratação da Equipe de Suporte Administrativo" (antes "Apoio do App") em app, web, contratos e páginas públicas.
- Consulta médica só por chat (texto e áudio): sem Google Meet no evento, sem botão de vídeo, textos/lembretes/política atualizados.
- Pedidos de exame prontos (8) para o médico enviar com um toque.
- Troca de médico pela equipe; Analytics no celular via Measurement Protocol (GA_API_SECRET); Firebase web tag.
- Landing: botões "Clique aqui" para abrir o app no site.
- Android versionCode 10, versão 1.0.1 (iOS buildNumber 10).

## Plano Jurídico com advogado (concluído)
- Chat permanente cliente↔advogado (texto e áudio transcrito) em /juridico; termo de ciência OAB/PA obrigatório.
- Reunião por vídeo paga R$150 (PIX/cartão ou cartão 3x via Asaas); agendamento só após pagamento (402 reuniao_nao_paga); advogado marca reunião sem custo.
- Portal do advogado (/lawyer): clientes ativos/inativos, chat, reunião sem custo, financeiro (lawyer_payouts; % = success_pct definido pelo admin, vale plano + atrasados + reuniões).
- Admin: criar acesso do advogado (senha), ver chat jurídico na ficha do cliente, aba "Dúvidas sobre planos" (equipe responde; IA pausa 30 min).
- Escolha do plano: vídeo comercial novo (aposentei_planos_30s.mp4, gerado por /app/scripts/make_plans_video.py) + botão de chat de dúvidas.

## Ajustes do Plano Jurídico (it. 76-77)
- Reunião R$150: à vista ou cartão em até 3x; taxa do parcelamento (card_interest_pct) paga pelo cliente, cobrança emitida pelo Asaas; cliente pode trocar a forma antes de pagar (/legal-meetings/{id}/cancel).
- Advogado não é mais designado sozinho: a equipe recebe aviso (notificação, push e e-mail) e designa na ficha do cliente; o cliente é avisado de que o chat está ativo.
- Chat mostra nome + OAB do advogado; avisa sobre reunião gratuita a pedido do advogado; Provimento 205/2021 no termo e no chat.
- Cliente só vê o próprio advogado (/lawyers, chat antigo); equipe vê todos os chats na aba Tarefas > Chats jurídicos.
- Advogado: notificação a cada mensagem do cliente (exceto se estiver com a conversa aberta) e e-mail no máximo a cada 10 min por cliente.
- Textos da IA e resumos sem a sigla INSS (_no_inss + NO_INSS_RULE); "Meu INSS" e links permitidos; petições, laudos e parecer de PPP podem citar o INSS (doc=True).
- Advogado sugere até 5 horários de reunião gratuita (/lawyer/clients/{id}/meeting-proposal); cliente escolhe em /juridico (/legal-meetings/{id}/choose).
- Advogado tem "Pedir documento" com mensagens prontas (um toque).
- Prazo: cliente sem resposta do advogado há mais de 1 dia → equipe avisada (notificação, push, e-mail) uma vez por mensagem (_legal_sla_once no loop de 5 min); aba Chats jurídicos marca em vermelho.
- Cliente envia foto/PDF ao advogado pelo chat (/legal-chat/{key}/files) — entra em Documentos, Drive e é lido pela IA.
- Advogado: "Pasta do cliente" (/legal-chat/{key}/folder-link → /api/legal-folder/{token}, 24h, todos os documentos) e "Petição com IA" (/lawyer/petition/[id]; /lawyer/clients/{id}/petition-draft usa análise + conversa + leitura dos documentos; salvar PDF legal_internal, oculto do cliente, + Drive).
- Chat com visual mais limpo (mais espaço entre mensagens, linhas maiores, aviso discreto).
- Petições (modelo automático no Drive e petição do advogado) salvas em Word (.docx, _render_docx).
- Consulta médica R$ 250 (LAUDO_PRICE), à vista ou cartão em até 5x com taxa do parcelamento pelo cliente (_laudo_options; estorno por /installments quando parcelado).
- Chat do advogado: 4 botões numa linha (Reunião, Pedir doc., Pasta, Petição IA); horários e pedidos abrem em painel inferior.
- Troca de perfil: contas da equipe, de médico e de advogado escolhem depois do login (/choose-profile, GET /auth/profiles). Equipe entra como Equipe, Usuário ou qualquer médico/advogado com acesso; médico e advogado entram no próprio perfil ou como Usuário. Cabeçalho X-Act-As (_act_as no get_user); botão "Trocar perfil" no perfil do cliente, nas telas do médico e do advogado e no admin.
- Questionário: perguntas com claude-haiku-5-5 (~2 s), resultado final com o modelo principal.
- Equipe agindo como médico não pode aceitar o termo nem assinar/atualizar laudo (require_doctor_self, 403 so_o_proprio_medico); aviso 'Antes de começar' não aparece para contas da equipe/médico/advogado no perfil Usuário.
- Consulta médica: com médico cadastrado mostra só a consulta no app (com tutorial); sem médico, só as empresas parceiras.
- Resultado da análise: guia "Faça você mesmo" (para quem tem experiência) + comparação dos planos pagos (Suporte Administrativo x Apoio Jurídico) com preços, itens e diferenças, na mesma tela.
- Lembrete de documento: advogado pede documento (/lawyer/clients/{id}/doc-request) → legal_doc_requests; cliente recebe lembrete diário (notificação, push, e-mail) até enviar (chat ou Documentos fecham o pedido e avisam o advogado), máx. 14 dias.
- Advogado: 'Resumo do caso' (GET /lawyer/clients/{id}/summary: análise, documentos com leitura da IA, pedidos pendentes) abre sozinho na 1ª vez que abre o chat; botão Resumo. Cliente escolhe a qual pedido do advogado o documento responde (req_id); sem escolha só fecha se houver um único pedido.
- Desempenho: índices para chats/pedidos/links (TTL nos links temporários), lista de clientes do admin em lote (sem N+1), chats só atualizam com a tela aberta e o app em uso, cadeados do Drive liberados da memória.

## Compliance (Dossiê v6) — fase 1 (feita)
- Cofre volátil gov.br: senha só na memória (AES-256-GCM, _GOV_VAULT), até 2 dias úteis; destruída ao anexar CNIS (kind cnis) com aviso para trocar a senha; logs em cnis_extraction_logs sem senha; senhas antigas removidas do banco no início do servidor.
- "Excluir Meus Dados Agora" (POST /account/hard-delete): apaga na hora arquivos (sobrescritos), registros e encerra a conta.
- Cadastro exige aceite dos Termos de Uso (accept_terms) com IP + data/hora UTC (terms_accepted_at, terms_ip, terms_version).
- Rodapé em todos os PDFs: estimativas matemáticas por software, não substituem advogado.
- Conferência formal por IA com créditos pré-pagos (/conferencia; /credits, /credits/buy via Asaas, /conference; config price_conference, padrão R$ 19,90).
## Compliance — fase 2 (aguardando confirmação do usuário)
- Migração do modelo de negócio: diretório passivo + mural com opt-in + chatbot admin + sala privada; motor de UCs e ledger B2B; split Asaas fixedValue / boleto contra o profissional; piso mínimo de valor (R$150 advogado / R$250 médico). Funções atuais que sairiam: listar e pedir confirmação.
- Crédito (análise CNIS/PPP + emissão do CNIS): R$ 100 (price_conference), à vista ou cartão em até 2x com taxa do cliente. Painel da equipe: Tarefas > Créditos (GET /admin/credits: vendidos, receita, usados, saldo, em aberto, movimentos).
- Fase 2 APROVADA pelo usuário (ainda não feita): tirar planos pagos à plataforma, tirar equipe fazendo pedido no Meu INSS, tirar designação de advogado pela equipe, trocar preços fixos (valor livre do profissional, mínimo R$150 advogado / R$250 médico), trocar percentual do profissional por UCs com split Asaas; criar diretório passivo + mural com opt-in + chatbot admin (telefone fixo do sistema: campo no painel, ainda sem número) + balão de indicação + sala privada com link único; motor de UCs (pesos 0,30/0,25/0,25/0,20; bandas 20-35% consulta, 40-70% ciclo; desconto final) + Mural Financeiro Ledger B2B; boleto contra o profissional no encerramento sem boleto ao cliente.
- ATENÇÃO: o preview usa o Asaas de PRODUÇÃO (cobranças de teste são reais).

## Nov 2026 — Dossiê v6 (fase 2) + IN 128 + site
- Conferência CNIS/PPP: roda em segundo plano (POST /api/conference → 202 + conf_id; app consulta /api/credits). Itens com consequência, como corrigir, checklist de documentos (POST /api/conference/{id}/docs avisa a equipe), conclusão, reanálise (atualiza triage.ai_result), PDF (GET /api/conference/{id}/pdf).
- IN 128: verificação no portal https://portalin.inss.gov.br/in antes da conferência (cache 6h, db.legal_sources). Portal dá 403 a partir deste servidor → usa última versão conferida (12/08/2026 — IN 212/2026). POST /api/admin/in128/check.
- Regra: contribuição/vínculo exige CNIS; tempo especial exige PPP (GET /api/conference/requirements; componente CnisPppGuide no resultado e na conferência).
- Diretório + mural (/profissionais, /api/directory, /api/mural, /api/pro/mural), ProBubble na home, telefone do sistema em config system_phone.
- Planos encerrados (plans_closed); pagamento direto ao profissional com split Asaas (asaas_wallet_id), preço próprio com mínimos min_price_lawyer/min_price_doctor (PUT /api/pro/settings); admin "Encerrar todos os planos" (POST /api/admin/plans/close-all).
- Site /api/conheca reescrito no modelo SaaS (tom comercial), FAQ schema, sitemap com lastmod (SITE_UPDATED), robots atualizado.

## Iteração 92 — Dossiê v7 (nov/2026)
- Chatbot de atendimento com Gemini 3 Flash: tira dúvidas, verifica interesse (jurídico/médico) e modalidade (chat+documentos ou vídeo pré-paga), sem consultoria
- Agenda privada B2B do profissional (clientes de fora): boleto/PIX, link único após pagamento, UCs abatidas (fórmula do dossiê), repasse do residual sem carteira Asaas, Ledger
- Piso OAB por UF (config oab_floor_by_uf), honorários adiantado/no resultado, sugestão só para o advogado
- Procuração advogado↔cliente com logo, assinatura gov.br do cliente conferida (pyhanko + CPF do assinante)
- Pedido automatizado no Meu INSS: R$1.500 até 10x (juros do cliente) ou R$2.000 10x após concessão; senha criptografada até concessão+quitação
- Mural com UF + opt-in; termos v7; dossiê PDF em /api/dossie/{DOSSIE_LINK_TOKEN}/compliance_aposentei_v7.pdf e no painel (aba Créditos)
- Pendente: cobrança automática contra o profissional quando o atendimento terminar sem boleto; cadeia completa de certificados ICP-Brasil; preencher a tabela de pisos OAB por UF

## Iteração 93 (nov/2026)
- Lembretes de reunião 3 dias / 24h / 1h (último reenvia o link) por e-mail e WhatsApp; link enviado ao e-mail e ao celular após o pagamento
- WhatsApp sincronizado por QR (Z-API): equipe (ZAPI_INSTANCE_ID/ZAPI_INSTANCE_TOKEN/ZAPI_CLIENT_TOKEN — pendentes) ou instância do profissional; sem config, mensagens ficam na fila phone_outbox
- Concessão registrada (caso deferido) cria na hora os 10 boletos do pedido automatizado pós-concessão
- Valores do pedido automatizado exibidos em parcelas
- Advogado gera com IA documentos do pedido (IN 128): procuração, termo de representação, declarações (acumulação, residência, deficiência), autodeclaração rural; cliente assina pelo gov.br ou Autentique
- Análise: requisitos Cumprido/Não cumprido, valor provável, data em que cumpre o que falta; pergunta de deficiência (LC 142/2013) com data do 1º laudo
- Textos jurídicos v7 uniformizados (Privacidade, Isenção, Termos, contratos legados) — sem "apoio administrativo"/"conveniados"/endereço; dossiê sem localhost

## Iteração 95 (nov/2026) — Google Drive compartilhado
- Drive da plataforma (login Google da equipe já conectado): uma pasta por cliente, sincronização automática de documentos enviados, petições/documentos gerados (procurações, declarações IA, laudos, cartas PPP, áudios) e versões assinadas (gov.br/Autentique)
- Pasta compartilhada (editor) só com a equipe (admins) + advogado responsável + médicos dos laudos; acesso retirado quando o profissional deixa de atender; ajuste a cada ciclo do agendador (_drive_share_once)
- E-mails sem conta Google não recebem acesso (retentativa diária, campo users.drive_share_failed)
- Botão "Pasta no Google Drive" nas telas Meus clientes (advogado) e pedidos (médico)
- Política de Privacidade item 4 cita o Drive
- Ajustes iter94: nomes Autentique por tipo, documento repetido substitui pendente, card recolhível, ✓/✗ mais preciso, pergunta de deficiência obrigatória em aposentadoria

## Iteração 97 (nov/2026)
- IA da plataforma: Claude Sonnet 5.5 (texto e leitura de fotos/PDFs; PDFs viram imagens com pypdfium2). Gemini removido da plataforma.
- Gemini próprio opcional só para a equipe: Admin > Configurações > "Gemini próprio" (PUT/GET/DELETE /api/admin/ai/gemini-key, chave testada e criptografada AES-GCM com PROTOCOL_VAULT_KEY). Se falhar, Claude assume e a equipe recebe aviso (máx. 1 a cada 6h).
- Textos legados removidos do app e do site (planos, Apoio Jurídico, Suporte Administrativo, parceiro, só paga se aprovar, desconto no benefício); checklist sem etapa de plano; Indicação Premiada escondida; MedChat trata 403; billing/debit só para contrato anterior
- Sitemap 2026-11-28 (/api/sitemap.xml; cópia em /app/memory/sitemap.xml para o domínio de produção)

## Iteração 98 (nov/2026) — fim dos planos antigos + indicação da Conferência
- Limpeza única no startup (_legacy_plans_purge_once, marcador launch_cleanups "planos_antigos_2026_11"): para clientes com plano antigo cancela no Asaas as cobranças em aberto, apaga todos os registros e arquivos, e no users mantém só login (user_id, email, password_hash, provider, role, created_at, apple_sub/google_sub). Equipe/profissionais: apaga só adhesions/billings/debit_auth/rescissions. Roda sozinha na próxima publicação.
- Indicação Premiada só para a Conferência do CNIS/PPP: amigo com código ganha referral_discount_pct (padrão 20%) na 1ª compra de créditos; quando paga, quem indicou ganha 1 crédito (credit_ledger BONUS_INDICACAO)
- Correções iter97: checklist ready sem contrato, "parceiro" → "cadastrado", erro do Gemini resumido, /juridico sem advogado com botão para Profissionais, textos do /cnis
- Iter98 fixes: UserOut.name opcional (login após limpeza), checklist sem "assinar" quando não há contrato, limpeza também apaga med_folder_links/referrals, desconto de indicação só em 1 crédito e 1 compra, /adhesion 410 primeiro, Asaas customer sem nome usa e-mail
- Iter99: % da Indicação ajustável em Admin > Ajustes (cfg-referral-pct, referral_discount_pct 0–90), vale na hora sem publicar
- Iter100: emissão do CNIS exige, depois do pagamento e antes da emissão, aceite eletrônico da "Autorização de uso do Meu INSS em meu nome" (POST /api/cnis/support/authorize; registra data/hora/IP/user-agent/hash/versão 2026-12-v1); tarefa da equipe só aparece e anexo do CNIS só é aceito (409 autorizacao_pendente) após a assinatura
- PPP/CNIS: removida a menção de revisão por advogado; PDF "Análise técnica do PPP" com aviso de software (não é parecer jurídico)
- Iter101: termo usuário–profissional sem foto (aceite com data/hora/IP); foto do rosto só para procuração e contrato de honorários (POST /api/procuracoes/{id}/selfie; assinar gov.br/Autentique sem selfie => 409 selfie_obrigatoria); novo tipo contrato_honorarios no gerador IA do advogado
- PPP liberado sem advogado (sem nome/OAB); CNIS auth: hora com fuso, gravação atômica, IP do último salto do proxy (_trusted_ip), apagar o login do Meu INSS revoga a autorização ainda não usada
- /govbr: guia primeiro (passos, abrir Meu INSS/gov.br), depois documentos, cadastro gov.br, pedido automatizado e o mural de profissionais
- ProBubble = 2 balões na voz do profissional cadastrado (advogado e médico), só se o cliente ainda não contratou (GET /api/me/pros-status); abre /profissionais?tipo=lawyer|doctor

## Roteiro 16 etapas (guia v1, 3/12/2026)
- Prompt A entregue: /app/backend/docs/auditoria_etapas.docx (gerador /app/scripts/auditoria_report.py; link /api/dossie/{DOSSIE_LINK_TOKEN}/auditoria_etapas.docx). Pilha atual (Expo+MongoDB) classificada INCOMPATÍVEL com o roteiro (PostgreSQL/React-Vite) — usuário marcou migrar E manter; migração exige projeto web novo; aqui segue adaptação na pilha atual até decisão.
- Usuário escolheu usar só os perfis do arquivo (consumidor, escritório, contábil, empresa, administração); marketplace marcado para desligar quando o substituto passar (nada apagado ainda).
- Etapa 1 (RQ-001..005): coleções offices, office_members (papéis fechados proprietario/advogado/apoio/compliance/contabil), office_clients, read_log; dependência office_ctx resolve escritório+papel no servidor (header X-Office-Id só escolhe entre vínculos ativos); apoio sem conteúdo de análise; convite por e-mail com código, aceite e desativação; registro de leitura (autor, data, dispositivo, IP). Testes: backend/tests/test_etapa1_office_access.py (5/5; prova de mutação: remover o filtro faz o teste de dois escritórios falhar). Tela /escritorio + item no Perfil.
- Tecnologia: suporte Emergent confirmou que PostgreSQL/React-Vite não é stack suportada e que web não gera AAB; decisão: manter Expo+FastAPI+MongoDB e adaptar o roteiro nesta pilha.
- Etapa 2 (RQ-006..014): office_cases, artifact_versions (tipos fechados, numeração atômica via counters $inc, índice único case+tipo+versão, hash sha256 de conteúdo+memória+norma+autor), case_events encadeados (prev_hash), sem rota de edição, memória obrigatória para análise/cálculo (422), GET /office/cases/{id}/verify, /export com manifesto (409 se adulterado), POST /office/manifest/check. Testes: tests/test_etapa2_acervo.py 7/7.
- Etapa 3 (RQ-015..023): catalogs/protocolos.json (estrutura de carga PROVISÓRIA: 106 = CN48+PF30+PP28, 21 PG, 24 EX, 18 AI) e protocolos.py (total por protocolo calculado, por_bloco, buscar, blocos_sem_amostravel, avaliar com cascata documento/bloco, ausência = não verificável); rotas GET /api/protocolos, /api/protocolos/{id}, POST /api/protocolos/{id}/avaliar. Testes: tests/test_etapa3_protocolos.py 9/9 (inclui análise estática sem soma cruzada). Enunciados aguardam base curada.
- Tela /escritorio: casos com "Verificar integridade" e card dos 4 protocolos com totais separados.
- Iter102 fixes: cadeia de eventos com cabeça atômica (case_heads, troca condicionada + retry) — sem quebra sob concorrência; integridade detecta versão apagada, numeração com buraco, evento final removido e versão sem evento; códigos HMAC-SHA256 com chave derivada de JWT_SECRET; manifesto conferido também contra o gravado; contagem de versões por agregação. 39/39 testes (etapa2, etapa3, iteration102 edge + integrity gaps).
- Prompts MongoDB (4 propriedades) + Emenda duas camadas + Rotina agendada (3/12/2026):
  - Repositório _OfficeRepo/_repo(ctx): todo filtro/documento das rotas de escritório recebe office_id resolvido; sem escritório => OfficeScopeError.
  - Índices obrigatórios (REQUIRED_INDEXES) e validação $jsonSchema (VALIDATORS) aplicados no start; start falha se índice obrigatório faltar.
  - P1: contador no documento do artefato (coleção artifacts, $inc com retorno); índice único artifact_id+version; tipos fechados (calculo, analise, relatorio, roteiro, peca, mapa_revisao, conferencia_pagamento, mapa_tese, consulta, documento_cliente); norm_version obrigatória.
  - P4 em duas camadas (sem rota de edição + validação de esquema); RQ-108 NÃO IMPLEMENTADO (PD-001, ver /app/memory/pendencias_roteiro.md).
  - verificar_artefato (integro/adulterado/incompleto) + GET /api/office/artifacts/{id}/verify + integrity_checks; ancoragem GET /api/office/versions/{id}/entrega (grava deliveries).
  - Rotina agendada: integrity_round (trava atômica job_locks, cursor job_cursors por escritório, limites, alertas deduplicados integrity_alerts com índice único parcial open), integrity_stale_check (rotina parada => alerta alto), gatilho _integrity_trigger no laço de 5 min; admin GET /api/admin/integrity/alerts e POST .../resolve.
  - Testes: test_mdb_quatro_propriedades.py (T-MDB-01,02,08,09a-e, esquema, índices, ancoragem, repositório) e test_agd_rotina_verificacao.py (T-AGD-01..09).
  - Próximas: Etapa 7 (P2 débito condicional, P3 idempotência, fatura, estorno) e Etapa 14 (conflito com cadeia própria).
- 03/12/2026 (continuação do roteiro de 16 etapas; NADA publicado):
  - Botão "Desativar" do escritório corrigido (linha com e-mail + botão compacto); Tela de Avisos de integridade em /admin/integrity (Mais > Ajustes), com marcar como resolvido.
  - Etapa 6 (catálogo): backend/catalogo.py + data/catalogo_v1.csv (fonte de verdade: vitrine 9 itens em 4 atos com preço e sem crédito; prateleira 15 e empresa 6 em crédito, sem preço; contábil 8/3/6 só estrutura PROVISÓRIA, bloqueado recusado no servidor). GET /api/catalogo?perfil=. Pacotes 20/238, 55/540, 115/1000, 240/1900; escada validada.
  - Etapa 7 (cobrança): backend/cobranca.py — saldo por concessão (plano antes de boas-vindas antes de pacote), débito condicional, idempotência por índice único, boas-vindas 10 uma vez, fatura em linhas só de inserção, estorno integral/proporcional (bônus no denominador, centavo a favor do cliente), sem estorno por resultado negativo, franquia de IA 150. Rotas /api/office/billing*, /api/office/ai/*, admin /api/admin/billing/orders/{id}/paid. Cartão "Créditos e fatura" no /escritorio.
  - Etapa 4 (base normativa, Prompt 4 regravado): backend/normas.py sem nenhum valor oficial nem data de feriado no código; carga com fonte via admin (/api/admin/normas, /aprovar, /calendario, /prazos); quarentena; lacuna com lista; GET /api/normas/insumos-faltantes. Os 4 valores que eu tinha carregado por conta própria foram RETIRADOS (status retirado, sem apagar).
  - Etapa 5 (motor): backend/calculo_motor.py — média com teto por competência e excedente, reajuste no aniversário, juros por faixa, memória reconstruível, comparação de regras; POST /api/office/calculos (com case_id grava versão).
  - Etapa 11 (indicadores.py, dicionário PROVISÓRIO) e Etapa 12 (pagamento.py, 7 situações, prazo com memória): POST /api/office/cnis/indicadores e /api/office/pagamento/apurar.
  - Etapa 13 (revisao.py; enunciados R1–R13 PROVISÓRIOS): /api/revisao/hipoteses, /api/office/revisao/mapa (decisão vira versão mapa_revisao), /api/revisao/consumidor.
  - Etapa 14 (conflito.py): partes do caso, classificação confirmado/potencial/nenhum, bloqueio 423 no servidor, decisão com motivo ≥40 em cadeia (conflict_log, validação de esquema), auditoria, consentimento LGPD, pacote zip com manifesto assinado (HMAC), link de uso único, importação cria versão nova com origem. Painel "Checar conflito" em cada caso.
  - Testes: tests/test_etapa6_catalogo.py, test_etapa7_cobranca.py, test_etapa4_5_normas_motor.py, test_etapa11_12_indicadores_pagamento.py, test_etapa13_revisao.py, test_etapa14_conflito.py (+ iteration103/104 HTTP). 112 locais + 45 HTTP passando.
  - Pendente: Etapas 8, 9, 10, 15, 16; desligar marketplace; carga oficial dos insumos (ver /api/normas/insumos-faltantes); nomes do catálogo contábil; base curada (R1–R13, siglas CNIS, pontos dos protocolos); decisão: caso sem parte registrada conta como "nenhum" conflito hoje.
- 03/12/2026 (2ª parte, NADA publicado):
  - Carga oficial pesquisada (scripts/carga_oficial.py): salário mínimo 2024–2026 (Decretos 11.864/2023, 12.342/2024, 12.797/2025), teto de contribuição e maior teto 2024–2026 (Portarias Interministeriais MPS/MF 2/2024, 6/2025, 13/2026), reajuste anual 3,71% / 4,77% / 3,90%, SELIC mensal dez/2021–nov/2026 (EC 113/2021, BCB SGS 4390) — 72 itens EM QUARENTENA; feriados nacionais 2025–2027 + móveis por Páscoa; prazos de recurso/contrarrazões 30 dias (Decreto 3.048/1999 art. 305 §1º). Tela /admin/normas (Mais > Ajustes > Base normativa) para aprovar por série ou tudo.
  - Marketplace desligado: middleware responde 410 para mural, profissionais, advogado, médico, chats, reuniões, procuração, laudo e telas admin de profissionais; rotina única marketplace_shutdown_2026_12 encerrou atendimentos (status, sem apagar), cancelou cobranças Asaas em aberto, desativou advogados/médicos, avisou clientes e profissionais e mandou à equipe a lista de reembolsos/repasses. Contas de advogado/médico caem em /marketplace-encerrado. Aba Consulta, bolhas e entradas removidas.
  - Etapa 8 (captura.py), 9 e 10 (leitura.py), 15 (empresa.py) com rotas /api/office/captura/avaliar, /papel/*, /consentimento-sensivel, /leitura, /prova-substituta, /ppp/analise, /empresa/guia, /empresa/auditoria; empresa bloqueada em serviço de benefício do trabalhador. Testes: tests/test_etapas_8_9_10_15.py. Regressão: 171 passando.
  - Pendente: aprovação da carga pela equipe; feriados estaduais/municipais; Etapa 16 (telas completas); base curada (rotas RP, matriz de agentes, perguntas do guia, teses); reembolsos e repasses do marketplace a acertar manualmente.
- 03/12/2026 (3ª parte): por decisão do responsável (app não lançado; sem aviso a clientes), EXCLUÍDO o que saiu do escopo:
  - Rotina única marketplace_purge_2026_12: apagou mural_posts, pro_sessions, pro_payouts, lawyer_payouts, laudo_orders, legal_meetings, appointments, procuracoes, chats/pastas de advogado e médico, leads, lawyers, doctors, contas e sessões com papel lawyer/doctor e os avisos de encerramento; cancelou cobranças Asaas em aberto de laudo.
  - Telas e componentes removidos: lawyer/, doctor/, lawyers/, consulta/, chat/, juridico, plans, profissionais, appointments, laudo, messages, aba Consulta, admin doctors/lawyer/lawyer-payouts/leads/med-chat/legal-chat, cadastro-profissional, ProBubble, PlanChooser, LegalOfferBubble, ProMural, ProSessions, ProLedger, ProSettings, DoctorAgenda, ProcuracaoCard, MedChat, DiyHelpReminder.
  - Rotas antigas respondem 410 (MARKETPLACE_OFF_PREFIXES + /api/chat e */legal-docs). Termos/privacidade/ajuda/IA sem diretório, mural ou contratação de profissional. /help ficou só para dúvidas do app.
- 03/12/2026 (4ª parte): carga oficial APROVADA a pedido do responsável (69 itens: tetos 2024–2026, reajustes, SELIC dez/2021–nov/2026) -> base-12. Etapa 16 (telas): /office-tools (abas Captura, CNIS e PPP por ponto, Tempo especial, Sem PPP) e /office-empresa (guia uma pergunta por tela com "Não sei", documento com aviso antes de "Baixar documento"); Meu escritório ganhou cadastro de Escritório ou Empresa e o cartão Ferramentas.
- Iterações 108/109: correções da Etapa 16 (download do guia no navegador baixa .txt; erro de agente legível; períodos por aba com remover; captura sem 0 páginas; CPF bloqueado na própria pergunta; Responder de novo limpa). Partes do caso validam CNPJ/CPF e datas. Teste 09e estabilizado. Regressão local toda passando.

## 03/12/2026 — Iterações 110–111
- Leitura automática (POST /api/office/leitura/ia): só lê pontos calibrados na base (aba 03/04); hoje os 106 estão A_PREECHER → recusa com a lista (Manual de Carga). Verificador de qualidade da foto + guia de 4 passos.
- Resultado no caso (POST /api/office/cases/{id}/ferramentas): nova versão + cobrança 1x por caso/serviço; PDF com marca (pdf-link de 5 min); marca própria (logo/cor).
- Pontos do CNIS/PPP não aparecem na tela; só no relatório PDF.
- Feriados: 27 UFs (lib holidays, conferência pendente) + 25 capitais (decretos/compilações), 2025–2027; painel em Admin > Normas.
- Bases: backend/bases.py carrega data/Bases_Carga_Aposentei_v1.xlsx + data/catalogo_contabil_v2.csv; verificação no start; GET /api/admin/bases/verificacao. Alimenta rotas RP, matriz de agentes (provisória), R1–R13, TX-03, catálogo contábil (11 visíveis/6 bloqueados).
- PD-001: aceite do Formulário 001 registrado (empresa criadora; razão social/CNPJ a completar). RQ-108 segue não implementado.
- Layout: consumidor com 4 abas (Início, Meu caso, Documentos, Conta); grupos da prateleira e do contábil na API. Auditoria em /app/memory/auditoria_layout.md.
- Pendente: abas de escritório/contábil/empresa/admin; novo visual (aguardando imagens/vídeos do usuário); relatório de conferência do anexo "Conferência Emergent" e correções.
- 03/12 noite: Início do cliente com degradê (vinho→laranja), brilho, blocos em grade (caminhos e vitrine), tokens gradientStart/Mid/End no tema. Calibração automática (admin) com quarentena + aprovação; aprovado não é sobrescrito (índice único aba+codigo).
- 03/12 (noite 2): Acesso sem senha (código 6 dígitos, e-mail; WhatsApp aguarda provedor Twilio), 6 estados ERR-ACESSO-01..06 com textos literais, anti-enumeração (mesmo caminho/tempo), limites 5 tentativas/3 por hora/10 por dia, sessões de 30 dias por dispositivo. Primeiro ato (3 caminhos), espaços criados pelo catálogo (matriz 47 serviços em backend/data), registro declarado (Regra 05, 4 estados), recusas TR-01..08, convite com token validado antes de mostrar o escritório (/convite/[token]), seletor de espaço (TS-01..12), Regra 07: espaço vem da sessão (X-Office-Id ignorado), superfície app não opera espaço profissional. Testes: test_acesso_codigo.py (12), test_espacos_isolamento.py (13).
- Pendente: provedor WhatsApp (chaves Twilio), transferência de caso ao advogado (sentido 2), papéis Financeiro/Leitor da nova matriz, bloqueio de menor de idade, diagnóstico D1-D7 com identificação no resultado parcial.
- 04/12: Serviços do consumidor levam a /servico/[slug] (preço + Pix/Boleto/Cartão, POST /api/servicos/{slug}/pedido; admin isento). App não pede mais senha gov.br (POST /gov-credentials -> 410; cnis mostra só o guia /govbr com passos para emitir o CNIS). Aviso legal/isenção/fontes só na aba Conta. Planos: Mensal/Anual (+15% casos no anual), rádio e "Continuar com X" -> forma de pagamento. Diagnóstico gratuito sem datas/valores (prompt + saneamento _sem_datas). Telas profissionais web até 1280px.
- Especificações recebidas (texto integral em /app/memory/specs/): Contrato de Rotas do App, Módulo de Estorno, Pacote Convite/Avisos, Especificação Consolidada v2, Fechamento de Cobertura, Matriz Papéis v2, Fechamento Técnico v3, Motor de Conferência, Testes de Isolamento 24 — ainda NÃO implementados integralmente.

## Dezembro/2026 — Motor de Conferência, Estorno, Levar ao advogado, página do serviço
- backend/conferencia.py: Motor de Conferência v1 (CF-01..12, RV-01..13, PG-01..07, ST-01..07), contrato de saída, âncora obrigatória, limiar 0,85, varredura de proibições, dispensa com motivo. Roda junto com a Conferência por IA (mesmo crédito) e grava em db.conferencias_motor (só inserção). PDF: GET /api/conferencia/motor/{id}/pdf. Admin: POST /api/admin/motor/executar, /admin/motor/rodar/{user}, /admin/motor/{id}/dispensar.
- backend/estorno.py + rotas /api/estornos*: 4 gatilhos, 7 estados, transições, valor proporcional com teto a favor do titular, 7 dias, contestação 30 dias, comprovante PDF, varredura de prazo (loop), bloqueio TE-12 de nova cobrança. Tela /estornos (Conta) e /admin/estornos.
- Levar ao advogado: /api/app/casos/meu/transferencia (código 6 dígitos, 7 dias, uso único, escopo, revogação, devolutiva); escritório: /api/office/transferencias*. Telas /levar-advogado e /office-transferencia.
- backend/exigencias.py: documento exigido por serviço. Consumidor: /servico/[slug] paga -> página do serviço com documentos (GET /api/servicos/{slug}/pagina; webhook Asaas marca servico_pedidos pago). Escritório: /espaco-servico/[slug] consome crédito (POST /api/espaco/servico/{slug}/usar) -> documentos.
- Fechamento Técnico v3 (rev.): anual = +15% de crédito arredondado para cima (cobranca.creditos_ciclo/exibicao_plano); tela de planos mostra casos completos + crédito adicional.
- Testes: backend/tests/test_motor_estorno_puro.py (22).
- Dez/2026 (2): Drive com estrutura fixa por cliente (DRIVE_SUBPASTAS 01..07, subpastas gravadas em users.drive_subs_{modo}); multa de 30% do residual no cancelamento após 7 dias (cobranca.estornar para créditos/plano do escritório; gatilho "cancelamento" para assinatura do consumidor); PIN de acesso (/api/auth/pin*, lockout 5/15min, anti-enumeração, redefinição por código no e-mail); SMS/WhatsApp retirados do acesso; tempo de contribuição do Motor (CF-01/CF-02) integrado à análise e à conferência (/api/conferencia/tempo, componente TempoConferido); serviços conectados com balões animados (OfertasPagas + CONECTADOS); correção de cobrança dupla na tela do serviço do escritório; confirmação em dois toques (desistir, cancelar acesso); índice único estornos.ativo_key.
- Pendente: peças guiadas por IA (recurso guiado, peça judicial, petição de revisão) ainda NÃO geram documento — o serviço leva só aos documentos/ferramentas.
- Dez/2026 (3): visitante sem cadastro na Início, no quiz (resultado só após cadastro: /ai/quiz/{id}/resgatar) e na página do serviço (cadastro ao pagar; apos_login devolve à tela); "Falar com o atendente" retirado; suporte para visitante em /(auth)/ajuda; IP real = antepenúltimo do X-Forwarded-For (cliente, real, Cloudflare, balanceador); planos anuais mostram 12x e total anual, crédito adicional pela fração exata (Tabela 28: Escritório 5 + 75%, Pro 11 + 50%, Multi 23); serviços únicos mostram "Pagamento único"; página do serviço com "O que você recebe".
- Divergência a decidir: AR-06 diz que o anual do consumidor é 15% de desconto (acompanhamento 12 x R$ 19,90 = R$ 238,80 -> R$ 202,98), mas o catálogo carregado tem R$ 149,00/ano.
- Dez/2026 (4): Peças guiadas por IA (backend/pecas.py; POST /api/pecas para cliente com serviço pago; POST/GET /api/office/cases/{id}/pecas para escritório com crédito consumido em 24 h, usando caso compartilhado pelo cliente ou relato; PDF/Word; versões só por inserção; [A PREENCHER] vira pendência). Comprovantes de pagamento e de estorno salvos no Drive em "06 Pagamentos e estornos". Acompanhamento anual com chamada "Anual · 15% a mais de crédito".
- Dez/2026 (5): créditos dos planos +1/3 (67/134/267; casos 6/13/26; anual 78/155/308); vencimento: mensal até o próximo ciclo (30 d, não acumula), anual cada mês vence em 2 ciclos (60 d, acumula até vencer); débito gasta o que vence antes; /office/billing traz saldo.vencimentos e vence_em_7_dias (tela de planos). Prazo do recurso: 30 dias da data da carta de negativa (lida pela IA na carta: resultado/data_carta, ou informada em POST /api/prazos/recurso); avisos 20/10/5/2/1/0 dias; cartão na Início e no serviço de recurso. Revisão pelo advogado: POST /api/office/pecas/{id}/revisar (nova versão; com caso compartilhado devolve "Versão final" ao cliente + devolutiva); minutas do cliente aparecem no caso compartilhado. Recurso do cliente = recurso guiado (assessoramento, não peça jurídica): o titular edita e pede sugestão por seção com orientação (POST /api/pecas/{id}/sugerir e /editar). Regra: um caso, uma peça por espécie de benefício (409 peca_ja_gerada); revisões ilimitadas (limite diário de sugestões 40).
- Dez/2026 (6): primeiro acesso escolhe perfil (/perfil-inicial: consumidor, escritório/advogado, contabilidade/contador, empresa; POST /api/me/perfil-inicial; profissional vai para /escritorio?perfil=X com o tipo de espaço já marcado no PrimeiroAto; "Fui convidado"); contas anteriores a 04/12/2026 03:00 UTC marcadas perfil_inicial="anterior". Login PIN = CPF + PIN; "Criar ou redefinir meu PIN" por código no e-mail da conta. Cliente: acompanhamento anual = 15% de desconto (R$ 202,98); crédito a mais só nos planos profissionais. Prazo do recurso sem duplicar (índice único user+tipo; avisos recomeçam se a data muda). Editor: botão de sugestão em coluna; confirmação após salvar; peças por espécie com seletor.
- Dez/2026 (7): iteração 123 — todos os serviços (consumidor 9, escritório 15, contábil 17, empresa 6) abrem; corrigido: loop complete-phone/perfil-inicial; CPF único (_cpf_livre em todas as gravações, 409 cpf_em_uso; PIN recusa CPF repetido); destino do visitante guardado até completar o cadastro; pedido isento não mostra estorno e não aceita estorno sem valor pago.
- Pendentes conhecidos: membro convidado sem perfil_inicial é levado à escolha fora de /escritorio; contábil/empresa entram na Início do consumidor; /office-tools e /office-transferencia abrem para consumidor (backend devolve 403); 18 contas antigas com o mesmo CPF de demonstração (não entram por PIN até corrigir).
- Dez/2026 (8): Início por perfil — contador vê painel contábil (espaço ativo, créditos, ferramentas, clientes, troca de espaço se o ativo for de outro tipo, aviso de CRC suspenso); empresa vê só os serviços da empresa; ambos têm os serviços de pessoa física no fim. No app nativo, aviso de que as ferramentas abrem no site (Regra 07).
- CNPJ opcional e declaratório em todos os perfis: sem checagem de dígito (só 14 números se informado); empresa cria espaço e usa serviços sem CNPJ (TR-03 removida).
- Dez/2026 (9): Membro convidado: aceitar convite (/convites/{token}/aceitar e rota antiga) grava perfil_inicial="membro" e ativa o espaço; na web o início dele é /escritorio. Telas /office-tools, /office-empresa e /office-transferencia (só escritório) protegidas por SoProfissional. CPFs duplicados de contas test_ limpos (revisao@ mantém).
- Dez/2026 (10): Orientação Peças e Defesas v1 + Base_Curada_IA_v1.xlsx (backend/data) → backend/base_curada.py: atos/teses/prazos/serviço×tese; modo construção (BASE_CURADA_MODO); sem tese enunciada => "Relatório de fatos e lacunas" com direito em branco + faixa "SEM FUNDAMENTAÇÃO. NÃO PROTOCOLAR"; faixa de modelo no recurso do consumidor e na defesa; G1 (peça judicial exige OAB; consumidor nunca), G2 (CNIS + carta do INSS), G4 esqueletos fixos das 3 famílias, G5 origem por parágrafo, G6 varredura bloqueante (julgado, promessa, %, norma genérica, ato fora da base, R$), G7 carimbo; lacunas gravadas em lacunas_curadoria; GET /api/admin/base-curada. Regras da base anexadas às demais IAs. Defesa de auto (tese-defensiva-auto, guia-defesa-administrativa, guia-orientacao-defesa) entrou nas peças. Aviso "Antes de gerar" no app.
- Pendente: responsável pela curadoria (nome no carimbo); preencher teses/atos na planilha (substituir backend/data/Base_Curada_IA_v1.xlsx e reiniciar); MD-05 preço da saída degradada.
- Dez/2026 (11): Questionário sem estimativa em R$ (prompt + remoção no backend). Curadoria = "Representante legal". Registro OAB/CRC declaratório e opcional: não trava serviço (TR-04/TR-05 removidos para espaços), não suspende espaço contábil; consumidor continua sem peça judicial.
- Documento Mestre v1 + Base_Curada_IA_v1-1.xlsx (substituiu backend/data/Base_Curada_IA_v1.xlsx; v1.0 em /tmp backup): base-curada-v1.1 com 57 sementes (24_teses_semente) e 15 pontos PR (25_pontos_recurso). Peças: mapa dos pontos de recurso (sustentado/levantado) e "tese candidata, sem enunciado na base" com o_que_nao_afirma (BS-01..10, nunca fundamenta); grau primeiro_grau no recurso (cabeçalho, carimbo, aviso antes do pagamento ICR-10); ciclo de vida CV-01..11: POST /pecas/{id}/validar e /office/pecas/{id}/validar (nome + aceite) trava edição/sugestão/revisão (409 CV-02); download com versão no nome e registro em peca_downloads (sha256). UI: PecaApoio.tsx (pontos, candidatas, validar/validado com textos literais).
- Pendente do Documento Mestre: tela Saúde da base / revisão automática AL-01..14, embargos, segundo grau contratável, índice de compatibilidade, órgãos recursais, pendência por cliente.
- Dez/2026 (12): Questionário do auxílio-acidente pede só mês/ano do fim do auxílio-doença (sem valor, sem cálculo; _aa_estimate removido; PDF sem "Atrasados estimados"). Espaço contábil criado sem CRC (declaração opcional com "Agora não"). Iterações 128/129 aprovadas.
- Dez/2026 (13): Saúde da base (backend/saude.py + /admin/base-curada.tsx): verificações AL-01..05, AL-11, AL-14, AL-15, AL-16, RIA-31; pendências (atos, teses, fichas, pontos); divergências em base_divergencias (abre, reincide, encerra com motivo); revisões em base_revisoes; registros bloqueantes ficam fora (_bc.BLOQUEADOS). Envio de planilha base/índice pela tela (POST /api/admin/base-curada/planilha, guardada em base_arquivos e recarregada na inicialização). Índice Mestre v2 (150 teses; fora de uso BE-09/10/23/24 nunca indicadas), Protocolo de Indicação (PROTOCOLO no prompt), Respostas Padrão (texto por estado), ressalva em toda peça, trava BASE-TRAVADA-2026-12-04 e termo TC-2026-01 no carimbo. Hoje 9 pontos PR (tese F-01..F-18 inexistente) bloqueados por AL-14.
- Segundo grau: pedido com grau=segundo_grau (mesmo preço), exige peça de 1º grau + documento decisao_junta (GR-01/GR-02); /servicos/{slug}/pagina devolve "segundo"; peça de 2º grau separada (SegundoGrau.tsx). Pedido de documento por ponto (PecaApoio) + notificação ao cliente após gerar.
- Dez/2026 (14): Teses, códigos, fichas e modo de aplicação são INTERNOS: _peca_out do cliente remove candidatas/teses/lacunas/origens e o carimbo detalhado; PDF/DOCX do cliente (paragrafos(p, interno=False)) sem mapa de pontos e sem teses, com "Documentos que ainda fortalecem o recurso". Escritório continua vendo tudo.
- Questionário de decisão (recurso-negativa): POST /api/pecas/questionario (IA lê decisão; perguntas por etapa na ordem de montagem; tipo escolha/texto; códigos só no servidor em peca_questionarios), POST /api/pecas/questionario/{q_id}/avaliar (confere escolhas com documentos), POST /api/pecas com q_id, respostas, notas (observação por pergunta) e observacoes (adições). UI Questionario.tsx: uma pergunta por vez, barra de progresso, observação opcional, etapa final de observações, conferência e "Antes de gerar".
- Dez/2026 (15): Iteração 131 + correções: códigos internos (PR/CF/BE/PAR/PA/PJ/PG/RV/CA/AL/AT/F/D-xx) removidos de tudo que o cliente vê (pecas.limpar em _peca_out e paragrafos interno=False; lacuna sem código no prompt do recurso guiado); questionário de 2º grau exige GR-01/GR-02; "Montar sem o questionário" se a IA falhar; mensagens Q-01/GR-01/GR-03. 17/17 testes do iter131 passando.
- Dez/2026 (16): Questionário no escritório (/api/office/cases/{id}/pecas/questionario, /avaliar, /progresso, /aberto; recurso-negativa e recurso-indeferimento; fatos do caso compartilhado ou relato). Retomar: progresso salvo a cada pergunta (POST .../{q_id}/progresso; GET .../aberto) e tela "Continuar de onde parei / Começar de novo". Revisão automática: upload de documento que faltava num ponto (DOC_PALAVRA) gera nova versão do recurso com as mesmas escolhas após ~90 s (máx. 3/dia; validada não muda, só avisa). Questionário ligado aos documentos do cliente (cada pergunta parte do que a decisão/notificação diz, campo fonte "Do seu documento: ..."), linguagem simples, 3 a 15 perguntas, objetivo de delimitar as teses. Campo "questionario" (códigos) nunca vai ao cliente.
- Dez/2026 (17): Questionário para TODAS as peças com IA (etapas por tipo = seções do esqueleto sem direito/valor/fecho; escritório aceita qualquer slug de peça; uma pergunta por vez, observações). Correções iter132 (grau na revisão auto, questionário do escritório só fecha após gerar, limite 30/dia por espaço, "Fonte:" neutro, relato guardado no questionário).
- Fundamentação: o "Do direito" agora é SEMPRE escrito com as teses disponíveis (enunciadas ou candidatas do índice/sementes, origem tese:<código>), sem número de ato fora dos publicados; cliente nunca vê "sem fundamentação" (degradado e faixa só no escritório). Observação/nota/resposta que bate com tese reprovada/revogada (BE-09/10/23/24) gera aviso explicando por que não usar (pecas.contra_reprovadas).
- Guia passo a passo "Como usar o resultado" em todos os serviços (GuiaUso.tsx, por tipo: recurso, petição, revisão, defesa, conferência, padrão) + "Documentos: como obter" CNIS e PPP (GuiaDocs) em serviço, espaço-serviço e Documentos.
- Dez/2026 (18): Iteração 133 + correções: guia da petição antes do recurso (peca-judicial-recurso → "Como usar a petição"); guia e "como obter CNIS/PPP" em todos os serviços do escritório (fora do bloco de peça); contra_reprovadas compara a frase inteira da tese (sem falso positivo em "trabalhei a vida toda"); cliente não vê botão de montar peça judicial (PECA_PROFISSIONAL); "resposta" removida da saída do cliente; prompt nunca usa tese revogada mesmo a pedido.
- Dez/2026 (19): Recurso do cliente: leitura do documento inteiro no app (EmitirPeca.tsx), pergunta "Quer alterar algo ou emitir?" (Alterar abre o editor; Emitir confirma e usa /pecas/{id}/validar); emitido fica travado com aviso e só baixa PDF/Word. Download do recurso guiado antes de emitir -> 409 CV-06. Lista "Documentos que devem ir junto com o recurso" (pecas.anexos: recurso, identidade, carta do INSS, CNIS, decisão da Junta no 2º grau e documentos de cada ponto, marcando os que faltam) no app e no PDF/DOCX.
- Dez/2026 (20): Base: BE-09/BE-10 (aposentadoria da pessoa com deficiência, LC 142/2013) voltaram a ACEITO_FUNDAMENTA no Indice_Mestre (cópias antigas em backend/data/_backup) e entrou o ato LC 142/2013 (PENDENTE_CURADORIA) em 04_atos. Anexos do recurso marcam falta também em identidade, carta do INSS, CNIS e decisão da Junta conforme documentos enviados (_com_kinds). Após emitir: passo a passo "Como protocolar no Meu INSS" (1º grau Recurso Ordinário, 2º grau Recurso Especial) com botão para o Meu INSS. Aviso de prazo na tela do recurso quando faltam 10 dias ou menos (os avisos por notificação 20/10/5/2/1/0 já existiam).
- Dez/2026 (21): Curadoria registrou o OK de todas as fichas: 148 APROVADA (inclui BE-09/BE-10, pessoa com deficiência), "Aprovada pela curadoria (Representante legal) em <data>" na observação e linha no 04_Controle do Indice_Mestre (cópia anterior em backend/data/_backup). BE-23/BE-24 seguem fora de uso. Atos (15 de 16) e enunciados das teses (05/06) seguem pendentes de preenchimento. Anexos: itens de pontos sem duplicar carta/protocolo/decisão e sem falta quando o tipo já foi enviado; limpar() tira colchete solto; aviso de prazo recarrega a cada versão. Testes antigos (iter127/130) ajustados às regras novas.
- Dez/2026 (22): Resposta à exigência do INSS (exigencia_inss.py): POST /api/pecas/{id}/exigencia (cliente, só após emitir, incluída no recurso) e POST /api/office/pecas/{id}/exigencia (escritório), multipart texto + arquivo opcional (carta/print); IA lê os pedidos, marca o que o cliente já enviou, monta a resposta para colar e os passos no Meu INSS (texto e passos por perfil: titular x profissional). UI Protocolo.tsx (passo a passo do protocolo + exigência) no cliente (EmitirPeca) e no escritório (PecaGuiada quando validada). Curadoria: data/propostas_curadoria.json (rascunho de 11 atos e 39 teses, scripts/gerar_propostas_curadoria.py); GET/POST /api/admin/base-curada/propostas[/{tipo}/{codigo}] aprova/recusa com edição; aprovado vira PUBLICADO/ENUNCIADA com curador "Representante legal" (db.base_aprovacoes aplicado na carga e após envio de planilha). Tela /admin/curadoria (link na Saúde da Base). AT-07/08/09/11 sem ato identificado: curadoria preenche.
- Marca própria (white label): hoje só aplica logo/cor nos PDFs de relatório das ferramentas do escritório (/office/pdf/{ticket}) quando a taxa marca_propria está paga; não aplica nas peças/recursos do escritório nem nas telas.
- Dez/2026 (23): Entrada sempre CPF + PIN (sem e-mail nem código para entrar). /(auth)/pin com modos entrar | criar (CPF com dígito verificador, nome, PIN 2x, e-mail opcional, aceite dos termos; 409 cpf_ja_cadastrado; 10 contas/IP/hora) | esqueci (código no e-mail só para trocar o PIN) | suporte. Telas antigas acesso/login/signup/codigo/forgot redirecionam. profileOk não exige e-mail; complete-phone com e-mail opcional. Correções iter136: recusar desfaz aprovação na hora (_base_recarregar), erro legível na curadoria, "apresenta/Requer" no texto do escritório, exigência do escritório exige peça validada, limite de 10 exigências por recurso, campos maiores na curadoria, botões da exigência empilhados.
- Dez/2026 (24): Marca própria nos recursos/peças do escritório (PDF e Word): logo + nome na cor do escritório no cabeçalho, título na cor e régua no topo (só com marca_propria ativa; _peca_arquivo -> _render_pdf/_render_docx marca=). Cores sugeridas pelo logo (_cores_do_logo, salvas em offices.brand_cores_sugeridas; BrandCard mostra amostras clicáveis e prévia). Curadoria aprovada pelo representante legal: 11 atos PUBLICADO e 39 teses ENUNCIADA gravados no Base_Curada_IA_v1.xlsx (cópia anterior em data/_backup) -> 12 atos citáveis, 39 teses enunciadas; AT-07/08/09/11 seguem sem ato. Exigência: prazo_ate na criação, lembretes 10/5/2/1/0 dias (_exigencias_avisar no ciclo de lembretes), botão "Já respondi no Meu INSS" (POST /api/pecas/{id}/exigencia/{ex}/cumprida) para parar os lembretes.
- Dez/2026 (25): Recurso e peça judicial passam a fundamentar com as teses F-, CF- e RV- enunciadas (além da PAR-) -> citam Lei 8.213, Decreto 3.048, IN 128/2022 e Portaria 125. Texto do cliente sem "(v1)", "a base registra", "nível de verificação". Cores sugeridas do logo com contraste WCAG >= 4,5 sobre branco. Nome do escritório editável no cartão da marca (POST /api/office/marca {nome}). Exigências antigas abertas também podem ser marcadas como respondidas.
- Dez/2026 (26): Rascunhos dos atos pendentes em data/propostas_curadoria.json para aprovação na tela /admin/curadoria: AT-07 IN CRPS 1/2022; AT-08 Resolução CRPS 13/2025 (Enunciado 19); AT-09 Resolução CRPS de 08/07/2026 (altera Enunciado 19; confirmar número); AT-11 IN RFB 2.110/2022 (confirmar data). Ainda não aprovados (atos citáveis = 12).
- Dez/2026 (27): Curadoria aprovou AT-07 (IN CRPS 1/2022), AT-08 (Res. CRPS 13/2025), AT-09 (Res. CRPS 08/07/2026), AT-11 (IN RFB 2.110/2022) gravados no Base_Curada (16 atos citáveis; cópia anterior em data/_backup). Marca nas telas do cliente do escritório: _marca_publica (nome, cor, logo em miniatura base64, só com marca_propria) em GET /api/app/casos/meu/transferencias (campo marca) e GET /api/pecas (marca_escritorio da versão final devolvida via transf_id); componente MarcaEscritorio em levar-advogado e PecaGuiada; PDF/Word da versão final devolvida ao cliente sai com a marca do escritório.
- Dez/2026 (28): Correções iter140: revisão do escritório sobre peça já emitida pelo cliente funciona (trava só para peça do escritório); marca só em compartilhamento vinculado; miniatura do logo em thread e com cache por pedido; cor de marca com contraste < 3:1 recusada (MA-02); legenda da marca com contraste. Página web /api/conheca atualizada: seção "Recurso guiado" (questionário, leitura antes de emitir, documentos, protocolo, exigência e prazos, 2º grau) e "Para escritórios" (vários clientes, marca própria com cor sugerida, compartilhamento por código), FAQ de CPF+PIN, esqueci o PIN e recurso; textos de mensalidade corrigidos (planos opcionais, anual 15%). /api/excluir-conta agora com CPF + PIN (sem PIN: equipe confirma com o titular).
- Dez/2026 (29): Página web: FAQ estruturado (Google) refeito com as perguntas novas, sem "sem mensalidade" absoluto; removidas menções ao marketplace desligado (diretório, mural, médicos) e /api/web/profissionais do sitemap; SITE_UPDATED 2026-12-05. Excluir conta: limite de 20 tentativas por conexão em 15 min (com e sem PIN). Cor da marca exige contraste 4,5:1; erro no cartão da marca em vermelho e o campo volta para a cor salva.
- Dez/2026 (30): Versão web do app (/api/web, backend/webapp) refeita com scripts/build_web.sh: inclui entrada CPF+PIN, recurso guiado com emitir/protocolo/exigência, curadoria, marca do escritório. Meta description do site sem "sem mensalidade" e sem marketplace. Produção só atualiza depois de publicar de novo.
- Dez/2026 (31): Coluna atos_apoio nas teses (05/06 do Base_Curada; cópia anterior em data/_backup): PAR-01 -> AT-07 (IN CRPS 1/2022), AT-08 e AT-09 (enunciados CRPS); F-37..F-40 -> AT-07; CF-06, CF-09, PG-01..03 -> AT-11 (IN RFB 2.110/2022). base_curada.atos_apoio + bloco_teses passam os atos de apoio publicados à IA (enunciado só quando o benefício for o do enunciado).
- Dez/2026 (32): G6 (varrer) aceita "nº 1, de 28/12/2022", "1/2022", "2.110/2022", "128/2022" e segue barrando ato fora da base. Geração de peça em segundo plano: POST /api/pecas/job e /api/office/cases/{id}/pecas/job + GET /api/pecas/job/{id} (estado gerando|pronto|erro; 1 por vez; TTL 24 h); PecaGuiada consulta a cada 4 s e mostra "Montando o seu documento...". Texto: tempestividade sem "base", observação dos atos cortada no fim da frase, IA proibida de escrever "como apoio"/"tese".
- Dez/2026 (33): Limpeza de código sem uso. Frontend: removidos SocialLogin, NoPayBubble, AnalysisBubble, ConsentPro, acesso/AcessoErro, query-client.ts, telas (auth)/acesso|login|signup|codigo|forgot, (onboarding)/how-it-works, (tabs)/analises e o login Google do auth.tsx. Backend: removidas as rotas /auth/signup, /auth/forgot, /auth/reset, /auth/codigo/*, /auth/session (Google), /auth/facebook/*, /auth/apple, /auth/providers, /auth/signup-pro e seus modelos/ajudantes. Entrada: CPF+PIN (/auth/pin/*); equipe: /auth/login. Testes antigos que criavam usuário por /auth/signup precisam usar /auth/pin/criar-conta ou inserir no banco.
- Dez/2026 (34): Perfil primeiro: depois de entrar (CPF+PIN) ou criar a conta, quem ainda não tem perfil_inicial vai direto a /perfil-inicial, antes de completar cadastro/telefone (convite pendente continua tendo prioridade); o consumidor volta ao serviço que pediu o cadastro (apos_login) depois de escolher. Serviços liberados seguem o perfil (catálogo por perfil, telas profissionais só para profissionais).
- Dez/2026 (35): Correções iter143: convite pendente tem prioridade sobre a escolha de perfil; perfil escritório (e membro) abre em /escritorio na web; conta antiga sem CPF liga CPF + PIN em "Esqueci o PIN" informando o e-mail antigo (código no e-mail; _conta_antiga; CPF gravado na confirmação); /me/perfil-inicial não troca perfil já escolhido (409 PF-01); aviso de demora ao gerar peça após 8 min.
- Dez/2026 (36): Convite guarda o e-mail convidado (convite_email) e "Criar meu acesso" já vem com ele preenchido e avisa que precisa ser esse; escritório não pergunta de novo o tipo (usa perfil_inicial); na web, escritório/membro que abre "/" vai para /escritorio.
- Dez/2026 (37): Testes: tests/conftest.py transforma POST /api/auth/signup (removido) em "Criar meu acesso" real (/api/auth/pin/criar-conta com CPF válido gerado, PIN 4821) e grava a senha/telefone do teste na conta (login de equipe por e-mail+senha segue nos testes); helper cpf_valido(). Testes que conflitavam com regras novas marcados como superados. Página pública do escritório: GET/POST /api/office/pagina (dono; slug único e não reservado, sobre ≤600, WhatsApp, e-mail, cidade, publicada) e páginas públicas /api/e/{slug} (HTML com logo/cor da marca própria, contatos, passo a passo para compartilhar o caso por código, link para o app com ref) e /api/e/{slug}/logo; PaginaCard na aba Conta do escritório (salvar, publicar, ver e copiar link).
- Dez/2026 (38): Página do escritório: índice único em offices.pagina.slug (e 409 PG-02 em corrida), página some se o escritório estiver inativo/excluído, logo com tipo certo (PNG/JPEG/WEBP), link do WhatsApp correto com ou sem 55, prévia de link (og:title/description/image); no app o endereço é limpo (sem acento/espaço), campos só leitura com outra cor, chave maior. conftest apaga só o registro de limite que ele mesmo criou. Testes antigos de marketplace, landing antiga e exclusão por e-mail marcados como superados.
- Dez/2026 (39): Ligações de cobrança: /revisao/consumidor exige servico_pedidos pago (revisao-beneficio; admin isento); ferramentas do escritório consomem crédito por _cobrar_ferramenta (idempotente pela entrada): /office/calculos e /office/simulacao (simulacao-aposentadoria | -trabalhador), /office/revisao/mapa ao concluir (analise-revisao | revisao-beneficio-trabalhador), /office/vinculos/comparar (correcao-vinculos), /office/pericia (preparacao-pericia | -trabalhador). /servicos/{slug}/pedido recusa SV-01 para serviço sem entrega (SERVICO_SEM_ENTREGA: pagamento-nao-recebido, revisao-beneficio — motor pronto, falta tela do consumidor). Novos: simulacao.py (EC 103/2019: idade, pontos, idade progressiva, pedágio 50% e 100%, projeção mês a mês, % da média) com POST /simulacao/consumidor (pago simulacao-beneficio; guarda última em db.simulacoes, GET /simulacao/consumidor/ultima) + componente Simulador; vinculos.py (CNIS x CTPS por linhas, divergências ausente_cnis/sem_fim/inicio/fim/ausente_ctps com como corrigir e documentos) + CorrecaoVinculos; pericia.py (roteiro por tipo: levar, preparo, perguntas, depois, agenda) com POST /pericia/consumidor (pago preparacao-pericia) + PreparoPericia. Pendentes: pedido de vínculos/tempo (requerimento), cobrança mensal do acompanhamento-caso, tela da revisão do consumidor.
- Dez/2026 (40): Correções iter146: calculos/mapa validam o caso antes de cobrar; /espaco/servico/{slug}/usar não cobra serviços com ferramenta (o crédito sai na ferramenta, sem cobrança dupla); /catalogo do consumidor esconde SERVICO_SEM_ENTREGA e a página do serviço mostra "em preparação" sem formas de pagamento; simulador mostra mês/ano; vínculo sem data de saída não promete meses extras. tests/conftest.py nunca cria cobrança real no Asaas: POST /servicos/{slug}/pedido de cliente vira pedido 'aguardando_link' no banco (teste_sem_cobranca). ATENÇÃO: cobrança Asaas real pay_0_rb2493qteq7zuw (boleto R$ 97) criada por teste antigo precisa ser cancelada no painel Asaas.

## Dez/2026 — Iterações 147–149
- Simulador (simulacao.py): categorias geral, especial (15/20/25), professor, PcD (LC 142), rural/híbrida, servidor federal; alimentado por CNIS (com remunerações) e CTPS via IA (POST /simulacao/consumidor/documentos); vínculo sem saída conta até a última contribuição; botão retrátil "Como conseguir" (ComoObter.tsx).
- Requerimento de vínculos (vinculos.requerimento): PDF do consumidor (GET /simulacao/consumidor/requerimento) e texto no escritório (POST /office/vinculos/requerimento, mesma chave de crédito).
- Revisão do benefício (consumidor): IA confere 12 hipóteses em segundo plano (POST /revisao/consumidor/analisar, GET /ultima, PDF). Voltou à venda.
- Pagamento não recebido (extrato.py): meses sem pagamento, a menor, repetidos, descontos sem autorização; PDF. Voltou à venda.
- Acompanhamento mensal: assinatura Asaas (/subscriptions) com renovação automática; webhook estende pago_ate; suspende após vencimento + 5 dias; cancela na operadora ao estornar.
- Vitrine por perfil: /catalogo?perfil=consumidor&para=<perfil> oculta serviços do consumidor semelhantes aos do perfil (catalogo.SEMELHANTE).
- PPP (ppp_analise.py + caepi.py): GFIP, EPI eficaz, validade do CA na base oficial CAEPI (db.caepi, atualização semanal), EPI adequado ao agente, responsável técnico/conselho, representante legal, descrição das atividades, ruído por trecho de limite; precedentes STF 555/709, STJ 694/1083/534/1090, TNU 174/208/Súmula 68; TNU 88 e CRPS Enunciado 12 aguardam conferência da curadoria (não citados ao cliente). Usado no parecer do PPP e na conferência.

## Dez/2026 — Iteração 150
- Oferta especial: ao concluir um serviço, correlatos (CORRELATOS em server.py) com 10% por 15 dias (GET /ofertas; desconto aplicado em /servicos/{slug}/pedido, só avulso). OfertaEspecial.tsx.
- PPP no escritório/contábil: POST /office/ppp/conferir (cobra antes da IA, devolve se a leitura falha) + ConferenciaPpp.tsx em /espaco-servico; botão "Usar crédito" oculto nas ferramentas que cobram sozinhas.
- Precedentes: CRPS Enunciado 12 conferido; Tema 88 da TNU removido (não trata de EPI); STJ 1090 com o texto da tese.
- Carta à empresa (ppp_analise.carta): consumidor GET /ppp/carta-correcao?ppp_id=; escritório no retorno da conferência.
- Média corrigida pelo INPC/IBGE mês a mês (correcao.py, cache em app_settings 'inpc').
- Simulador autoalimentado (lê a leitura salva ou os documentos ao abrir); lista editável de vínculos (ListaVinculos.tsx) e POST /simulacao/consumidor/tempo, que grava o tempo revisado.
- Corrigido: função _hmac sombreava o módulo hmac (links assinados e /ppp davam 500) -> _hmac_acervo.

## Dez/2026 — Iterações 151–152
- Teto do INSS por competência antes da correção (correcao.TETO_HIST desde 07/1994 + série teto_contribuicao, que prevalece).
- Carta à empresa assinada no assinador gratuito do gov.br (assinador.iti.br): POST/GET /ppp/carta-correcao/assinada; assinatura validada com pyhanko (integridade, cobertura total; gov.br/ICP-Brasil pelo certificado). CartaAssinada.tsx.
- Login: CPF + PIN ou CPF + senha (POST /auth/senha/entrar, bloqueio próprio; PUT/GET /auth/senha). Conta > PIN e senha.
- Guias GPS/carnê/DAS: pergunta no simulador; IA lê a competência; meses pagos fora do CNIS entram sozinhos (fonte 'guia'), guia sem comprovante não conta; divergência guia_ausente_cnis no requerimento. Tipo guia_inss em Documentos.
- Web: aba /ppp abre por URL (tabBarButton oculto), compartilhar no web (utils/compartilhar.ts), abas do escritório quebram em linhas no celular, sem "Voltar" no /escritorio web.

## Dez/2026 — Iteração 153
- Carnê: galeria com várias fotos de uma vez (até 30, "Enviando X de N"); PDF escaneado lido página por página (até 40, 5 em paralelo, página com falha não derruba as outras) e as leituras são somadas (_pdf_paginas_jpeg/_juntar_leituras).
- Senha esquecida: mesmo código do e-mail do PIN -> POST /auth/senha/redefinir/confirmar; tela /(auth)/pin "Com senha" > "Esqueci a senha".
- Entrega ao RH: POST /ppp/carta-correcao/enviar (e-mail com link assinado da carta), GET /carta/{eid}?k= registra abertura, GET /ppp/carta-correcao/entregas e /comprovante/{eid} (PDF com destinatário, data, id do envio, SHA-256 e aberturas). Limite 5 envios/dia.

## Dez/2026 — Iteração 154–155
- Guias pagas em dobro (mesma competência em guias diferentes) com valor a devolver e orientação de restituição (Receita Federal, e-CAC PER/DCOMP; 146/135). Valor lido em texto ("R$ 1.264,00") aceito (_valor_br).
- E-mail do código com para='pin'|'senha'.
- Prazo de 30 dias da empresa: aviso único (notificação) com próximos passos; botão "A empresa respondeu".
- E-mail ao RH: solicitação de emissão/correção do PPP, link da carta assinada (o serviço de e-mail não aceita anexo), objetivo (tempo especial no INSS, art. 58 § 4º), resumo dos pontos da conferência, documentos pedidos (LTCAT, fichas de EPI com CA), prazo de 30 dias; responder vai para o e-mail do trabalhador (contact_email).

## Dez/2026 — Iteração 156: motores dos serviços
- backend/motores.py: motores determinísticos (entrada estruturada ou lida do documento por IA) com resumo, achados, tabela, passo a passo, documentos exigidos e PDF.
  - Contador/empresa: conferencia-evento-folha, conferencia-retencao (tabela progressiva + teto + múltiplos vínculos), simulacao-desoneracao (Lei 14.973/2024), conferencia-compensacao (prescrição 5 anos), diagnostico-passivo (adicional 6/9/12%), mapa-envelhecimento, auditoria-exposicao (GFIP, EPI, Tema 555), mapa-auto-infracao (prazo 30 dias, redução de multa, decadência).
  - Advogado: conferencia-carta (coeficiente EC 103, teto/piso), conferencia-pagamento e requerimento-pagamento (extrato.py + texto do requerimento).
  - Contador — serviços do trabalhador liberados (peça para a Justiça segue bloqueada: privativa de advogado); requerimento-beneficio-trabalhador com motor.
  - Novos (consumidor R$197/197/97, escritório e contábil 2/2/1 créditos): isencao-ir-doenca-grave (desde o laudo, até 5 anos), restituicao-teto, guia-contribuicao-atraso (GPS: código, multa 0,33%/dia até 20%, juros Selic série 4390 do BCB em cache diário).
- Rotas: GET /api/motores/{slug}/esquema; POST /api/motores/{slug} (consumidor pago) e /api/office/motores/{slug} (crédito na geração, idempotente); POST .../ler (leitura e análise do documento, 40/dia); GET .../resultado/{rid}/pdf; GET /api/motores/{slug}/ultimo.
- Frontend: src/components/servico/MotorServico.tsx (formulário por esquema, leitura de documento, resultado, PDF) em /servico/[slug] e /espaco-servico/[slug].
- Iteração 157: autopreenchimento — POST /api/motores/{slug}/auto lê os documentos já enviados (o mais recente de cada tipo pedido) e preenche o formulário automaticamente na primeira abertura; /ler aceita até 6 arquivos de uma vez (campos file0..file5) e junta tudo num formulário, com análise item a item do que cada documento traz. Correções da iter156: layout das opções (largura fixa só na grade), texto das opções quebra, guia sem juros no mês do vencimento e sem data passada, IR ignora ano futuro, MO-01 com o rótulo da tela.
- Iteração 158: tabelas 2026 conferidas com a Portaria Interministerial MPS/MF nº 13/2026 (SM 1.621,00; teto 8.475,55; faixas 1.621,00/2.902,84/4.354,27/8.475,55) e citadas no aviso. Guia em atraso: GET /api/motores/resultado/{rid}/gps (e /office/...) imprime GPS no modelo oficial (campos 1–11, uma por competência; backend/gps_pdf.py) — sem código de barras (só o SAL gera). Isenção de IR: blocos "Retificadora" ano a ano com o que lançar em cada ficha (código 11 isentos, tributáveis PJ com IRRF, 13º, parcela 65 anos).
- Iteração 159: correção do PDF antigo da conferência (nomes duplicados no server.py: o bloco novo usa MotorDadosIn/_motor_res_pdf/motor_res_pdf). Guia: pagamento em fim de semana passa ao dia útil; 13º do ano do laudo isento por inteiro se o laudo for até novembro.
  - Base normativa: motores.BASE_LEGAL por serviço (no resultado e no PDF) + GET /api/motores/base-normativa. Portaria anual: coleção portarias; GET/POST /api/admin/portarias (vale na hora: aplica nas tabelas dos motores e grava salario_minimo/teto_contribuicao vigentes na base normativa). Tela: Admin > Base normativa > "Portaria anual do INSS" (PortariaPanel).
  - Planejamento previdenciário do empresário (planejamento-empresario): consumidor R$ 397, escritório/contábil/empresa 2 créditos; objetivo, data provável (simulacao.py), período restante, custo mensal e total até aposentar por forma (pró-labore/autônomo/MEI, Simples), base para a meta, média atual e valor desejado.
- Iteração 160–161: portaria retirada deixa de valer na hora (tabelas sempre reconstruídas a partir das de fábrica; POST /api/admin/portarias/{inicio}/retirar, com confirmação em dois toques na tela); planejamento corrigido para MEI (benefício = 1 salário mínimo; meta como sócio) e para quem já cumpre a regra; leitura de valores com ponto/vírgula no painel; PDF antigo da conferência sem resultado → 409 MC-09. Regressão iter156–160 aprovada.
- Iteração 162: lembrete da portaria (jan–mar, sem tabela do ano → e-mail à equipe no máximo 1x/semana; aviso no painel: falta_ano_atual); proposta de planejamento em PDF com a marca do escritório/contador (GET /api/office/motores/resultado/{rid}/pdf usa _marca; campo "cliente"); minuta de impugnação do auto (texto do motor auto com decadência, erros informados um por linha, base de cálculo, motivação e multa); revisão anual do planejamento (db.lembretes_planejamento, aviso no app + e-mail após 365 dias).
- Iteração 163: PDF do consumidor mantém o título normal (proposta só no escritório: "Proposta de planejamento previdenciário — {cliente}"); lembrete anual não avisa conta excluída/em exclusão nem escritório encerrado; índice {avisado, proximo}. Testes iter161: 16/16.
- Iteração 164: proposta por e-mail ao empresário, um ou vários (POST /api/office/motores/propostas/enviar {envios:[{rid,email}]} até 50, 200/dia; link público /api/proposta/{eid}?k= com registro de abertura; GET /api/office/motores/propostas lista planejamentos e envios; tela PropostasLista no espaço do serviço); comparação lado a lado do planejamento (GET /api/motores/planejamento-empresario/comparar e /api/office/...?rid=); minuta do auto em Word (GET /api/office/motores/resultado/{rid}/docx); mapa-auto-infracao também no escritório (advogado), além de contábil e empresa.
- White label (decisão dez/2026): só escritório/contador/empresa com a taxa de marca própria (subscriptions.marca_propria); consumidor não tem. Logo e nome em todos os documentos gerados pelo espaço: PDF dos motores, proposta, Word, GPS (gps_pdf.gerar marca), relatório de conferência da transferência (_motor_pdf marca), peças; telas dos clientes via _marca_publica.
- Iteração 165: correções do iter162 — helper _iso criado (500 em propostas/comparar); white label completo: rodapé do PDF, "Gerado em … por {escritório}", aviso da GPS e e-mail da proposta (cabeçalho e remetente com o nome/cor do escritório via send_email(marca=)); lista de propostas recarrega ao gerar novo planejamento e tem "Atualizar lista"; e-mails que falharam ficam nos campos; hora junto da data; comparação do escritório exige nome do empresário (sem_cliente). Testes iter161–162: 31/31.
- Iteração 166: logo do escritório no topo do e-mail da proposta (GET /api/marca/{office_id}/logo.png?k= assinado, só com marca própria ativa); lembrete automático da proposta não aberta em 5 dias (uma vez, mesmo link; _propostas_reenviar no loop); aceite pelo link (GET/POST /api/proposta/{eid}/aceite?k=: nome, data, IP, navegador e hash do PDF; status "aceita"; aviso a quem enviou); prazo do auto (db.prazos_auto ao gerar mapa-auto-infracao no espaço; avisos de 10 e 3 dias no app e por e-mail via _prazos_auto_avisar).
- Iteração 167: segundo aceite mostra "já foi aceita em … por …" (não finge novo registro); prazo do auto refeito com outra ciência zera os avisos; lembrete da proposta só sai com o endereço público conhecido; datas da lista no fuso do aparelho. Testes iter162–163: 23/23.
## Dez/2026 — Iteração 168: planilha aposentei-catalogo-v12 (partes 1, 2 e 3) + painel de prazos
- Parte 1: data/catalogo_v12.json (gerado da aba Catálogo da v12) sobrepõe no catalogo.carregar o nome comercial "gancho — serviço", a descrição (prateleira, vitrine, tela do serviço, página do espaço e PDF dos motores), os créditos de consumo (preço ÷ 40, mínimo 3) e o preço do consumidor. Slugs mantidos (restituicao-acima-do-teto→restituicao-teto; planejamento-previdenciario-empresa→planejamento-empresario). Serviços fora da planilha (guia-contribuicao-atraso; mapa-auto-infracao no escritório) com a mesma regra. validar(): sem nome de benefício (substituído por exigir travessão). Decisão do usuário: serviços novos continuam funcionando (não 409). Serviços do trabalhador do contador seguem liberados (decisão anterior).
- Parte 2: PLANOS v12 (Escritório 399/200 créditos/14 processos, Pro 949/600/34, Multi 1549/1200/82; anual = 12 × mensal × 0,8; sem crédito a mais no anual), PACOTES 50/199, 150/499, 400/1199, crédito avulso R$ 7, CREDITOS_POR_CASO 27, ASSENTO_EXTRA 89/69/59, PLANOS_ILIMITADOS (constantes; venda ainda não ligada ao checkout). GET /api/office/processos (casos distintos no mês, alerta 80%, excedente sem bloquear).
- Parte 3: assentos — barreira no office_ctx (db.assento_presenca, sessão viva 30 min; acima do limite → 403 AS-01); GET /api/office/seats; POST /api/office/seats/sessions/{user_id}/close (própria sessão ou proprietário).
- Painel de prazos: GET /api/office/prazos-autos (abertos do mais urgente ao mais distante; vencidos no fim). Tela: PainelEspaco no topo de /escritorio (prazos, processos do mês, assentos com "Encerrar").
- Pendente: compra do assento extra e do plano ilimitado no checkout; cobrança automática do excedente na fatura seguinte; textos de loja/landing (etapa 13).
- Iteração 169: membro barrado (AS-01) vê o aviso e "Tentar de novo" em /escritorio (não mais "Criar espaço"); /planos usa 27 créditos por processo, anual com 20% de desconto e dinheiro com 2 casas; sair (logout) e membro removido liberam o assento na hora; índices de assento_presenca; painel só na aba Carteira; "Encerrar" só para outras pessoas (proprietário); cor própria para vencido; testID duplicado corrigido. Testes iter164: 19/19.
- Iteração 170: página web (landing_template.html) com seção "Novos serviços" (consumidor, contador/empresa, advogado) e "Planos para profissionais" v12 (399/949/1.549, 200/600/1.200 créditos, 2/6/12 usuários, usuário adicional 89/69/59, anual 20%, pacotes 50/150/400, marca própria 149) — sem "casos/processos completos" (pedido do usuário). /planos, perfil e escritório mostram créditos por mês e usuários, não casos completos. "Assento" trocado por "usuário" em todas as mensagens e telas (rotas e coleções internas mantêm o nome técnico). Painel recarrega no "Tentar de novo". Domínio: apps Expo na Emergent não têm domínio personalizado (resposta do suporte); nome nas lojas = "Aposentei!".
- Iteração 167/168: visitante escolhe o perfil antes da tela inicial (/perfil-inicial, chave perfil_visitante); consumidor vê a vitrine PF; perfil profissional vê a lista de serviços do perfil + "Criar conta ou entrar"; perfil escolhido aplicado automaticamente na conta nova; chave limpa no login de conta com perfil; "Trocar perfil" na home do visitante; título do espaço por perfil (escritório/contabilidade/empresa); taxa de usuário extra pelo preço do plano.
- Iteração 168/169: prévia do serviço profissional para visitante (/previa/[slug], créditos + valor avulso vindo do backend `credito_avulso`), cartão "Perfil da conta" com Trocar na tela de cadastro (pin ?modo=criar), página web /api/conheca com serviços por perfil e planos gerados do catálogo e da cobrança.
- Iteração 169/170 (planilha de assinaturas v9): só os 4 Ilimitados à venda (cobranca.ILIMITADOS: Advogado 1 usuário R$ 2.690/ano, Escritório 2 usuários R$ 4.990, Contador 1 usuário R$ 3.290, Empresa 1 usuário R$ 4.290; preço de tabela = anual/0,8/12; ciclos mensal 0%, trimestral 10%, semestral 15%, anual 20%); usuário adicional 199/199/239/299 e marca própria 149 sempre mensais; planos por crédito e pacotes fora da venda (assinantes antigos seguem). Uso ilimitado registra consumo sem crédito. Régua: D-5 aviso + cobrança da renovação, D0, D+1, D+3, D+5; com mais de 5 dias úteis de atraso, uso de serviços bloqueado (402 bloqueio_inadimplencia), login/ver/baixar continuam; cobrança diária; pagamento desbloqueia na hora. Teste grátis por perfil substitui os 10 créditos de boas-vindas (escritório: leitura-cnis; contábil: conferencia-evento-folha; empresa: auditoria-exposicao). Visitante escolhe o perfil e vai para a tela dos serviços; grátis sem conta (triagem), demais pedem conta. Página web: menu (Serviços por perfil, Planos), planos Ilimitados por ciclo.
- Iteração 170/171: triagem do advogado (quiz ?modo=advogado: perguntas em 3ª pessoa e linguagem técnica, não grava triagem/cadastro do advogado); troca de plano Ilimitado no meio do ciclo (GET /office/billing/troca; só plano maior ou ciclo mais longo; dias restantes viram desconto, item tipo desconto; novo ciclo começa no pagamento); recibo por e-mail de cada pagamento da assinatura (_recibo_assinatura, uma vez por pedido). Consumidor: preço do serviço = créditos do serviço parecido do escritório × R$ 7 (catalogo.SIMILAR_PF), vale na hora; Plano Ilimitado Consumidor (ilim_consumidor, tabela R$ 99,90, ciclos 10/15/20%), tela /ilimitado, POST /consumidor/ilimitado/pedido (assinatura Asaas por ciclo), libera todos os serviços pagos do consumidor (_ilim_pf_ativo).
- Iteração 171/172 (uso justo): Ilimitado = acesso a qualquer serviço do perfil sem cobrar por serviço; processamento com IA com limite mensal (LIMITE_MES: Advogado 30, Contador 40, Empresa 50, Escritório 75, Consumidor 5 serviços diferentes); pacote de usos adicionais 10/25/50 a preço proporcional (tabela ÷ limite; ex. Advogado R$ 9,34/uso), usos_extras na assinatura; 402 limite_uso_mes; painel UsoIaCard; consumidor libera serviço pelo Ilimitado em POST /servicos/{slug}/usar-ilimitado (ilim_pf_usos). Adicional de IA R$ 129/mês (150 conversas) habilita o Assistente de IA (/assistente-ia, POST /office/ai/ask indica e abre serviços [[servico:slug]]); sem adicional 402 ia_nao_contratada.
- Iteração 172/173: aviso por e-mail ao titular ao chegar a 80% dos usos com IA do mês (uma vez por mês, cobranca_avisos uso80, link /escritorio e pacotes); medidor de custo de IA (envolve LlmChat._execute_completion, tokens do provedor → db.ai_custos com serviço pela rota, usuário e espaço via contextvar), tela da equipe /admin/custos-ia (GET /api/admin/custos-ia?mes=YYYY-MM: total, por serviço com custo por uso, por cliente com mensalidade e margem).
- Iteração 173/174: folha de pagamento do contador/empresa (serviço folha-pagamento): backend/folha.py (INSS 2026 progressivo, IRRF com simplificado e redução da Lei 15.270/2025, FGTS, patronal+RAT+terceiros, DSR de HE, férias com abono, 13º, rescisão com aviso proporcional e multa FGTS, PDFs reportlab); rotas /api/folha/* (empresas, funcionários, importar CSV/XLSX, competências com lançamentos, status aberta→conferida→fechada→guias_pagas — fechar conta 1 uso, PDFs holerites/resumo/guias, férias/13º/rescisão com prévia e PDF, painel mês a mês com vencimentos). Telas /folha, /folha/[eid], componente FuncDocs. Sem envio ao eSocial. Medidor de IA também em respostas em fluxo.
- Iteração 174/175: correções da folha (campos de férias/13º/rescisão sem perder foco; decimais com vírgula; validação dos lançamentos incl. NaN; ordem dos status; abono só com 30 dias; rescisão com férias proporcionais pela regra dos 15 dias, INSS/IRRF do saldo e do 13º separados, FGTS do mês com 13º e desconto da 1ª parcela do 13º já paga). 33 testes passando (test_iter173_folha.py, test_iter174_folha_edges.py).
- Iteração 175/176 (dez/2026): Folha virou adicional de R$ 100/mês no Plano Recorrente (contador e empresa; 402 folha_adicional sem ele; fechar não conta uso). Documentos novos: Receita (DCTFWeb/DARF por código 1082/1138/1646/0561 + FGTS), lançamentos contábeis (Diário em PDF e CSV com provisões). Envio ao cliente por e-mail com links seguros de 60 dias (/api/folha/doc/{token}); holerite individual a cada funcionário com e-mail. Folha recorrente (fixos copiados do mês anterior; variáveis como sugestão "último: X" e botão "Usar valores de mm/aaaa"). Alerta de férias perto de vencer o 2º período (painel + e-mail diário; recibo de férias soma dias por período, sem repetir). Comparativo individual × Recorrente só quando vantajoso (prévia e consumidor por mês). Layout tablet/computador: largura até 1040/1280 e abas na lateral a partir de 1024px. Testes: test_iter173/174/175/176 (51 passando).
- Iteração 177 (dez/2026): informe de rendimentos anual (modelo Receita, por funcionário e de todos; usa folhas fechadas + férias/13º/rescisão emitidos, coleção folha_eventos), planilha modelo XLSX (/api/folha/modelo-planilha), plano de contas por empresa (GET/PUT /folha/empresas/{eid}/plano-contas, usado no Diário/CSV), recibo de envio (folha_links com destino, aberto_em, aberturas; GET .../competencias/{comp}/envio), afastamento por benefício do INSS (B31/B91/maternidade/outro; 15 dias pela empresa, FGTS no acidente, salário-maternidade deduzido da DCTFWeb e fora da base patronal — Tema 72; sem sobreposição; datas reais; painel 'afastados'). Testes: test_iter173..177 (74 passando).
- Iteração 180/181 (dez/2026): link de teste grátis 24 h criado pela equipe (Admin > Links de teste; /teste/{token}; uso único, 7 dias p/ ativar; Recorrente completo do perfil sem cobrança; expira sozinho; compra posterior limpa o teste e os adicionais do teste). Adicional de peça judicial R$ 60/mês no Recorrente jurídico (402 peca_adicional). Chamadas comerciais por perfil na tela inicial (Vantagens) e seção "Por que o Aposentei!" na página web. Folha: férias na base do mês (INSS/FGTS/DCTFWeb), dias corridos reais, eSocial por vrCpSeg. Roteiro de troca de IA em /app/memory/ROTEIRO_TROCA_IA.md. Web rebuild feito (scripts/build_web.sh).
- Iteração 182 (dez/2026): link de teste agora aponta para /api/web/teste/{token}; visitante escolhe o perfil sem senha (perfil-inicial) e o teste fica guardado (teste_pendente) e ativa sozinho quando houver conta + espaço profissional (qualquer espaço profissional do usuário). Rescisão nas guias do mês (verbas do termo somadas a INSS/IRRF/patronal/FGTS; multa do FGTS em guia rescisória). Página web reorganizada para PC (largura 1200, vantagens em 4 cartões, serviços por perfil em 2 colunas, todos abertos). Serviços sem motor verificados: todos os profissionais têm motor/ferramenta; consumidor usa fluxos próprios. Web rebuild feito.
- Iteração 183: página /api/conheca atualizada (cartões Folha de pagamento e Peças judiciais, adicionais R$ 100 e R$ 60 nos planos, catálogo mostra 'Adicional de R$ 100 por mês', FAQ do teste grátis e ciclos com desconto).
- Links públicos (produção): página web https://inss-facil-1.emergentagent.host/api/conheca · app web https://inss-facil-1.emergentagent.host/api/web (teste grátis: /api/web/teste/{token}).
- Iteração 184 (dez/2026): /api/conheca com abas por perfil, temas em cartões expansíveis com ícones, números exemplificativos de ganho por perfil e seção "Mais rendimento e mais qualidade". Títulos dos serviços reescritos (catalogo.NOMES_CLAROS: função + ganho). Curadoria: avaliar/corrigir/autorizar atos, teses, fichas e pontos (rascunho, aprovar, recusar com curador, registro e parecer obrigatórios; histórico em base_curadoria_log; pendências da Saúde da base abrem o item na curadoria).

## dez/2026 — Textos comerciais dos serviços
- backend/data/textos_servicos.json: por perfil e serviço, descrição (sem detalhe interno), vantagem do plano, resultado para o cliente e para o profissional; rótulos por perfil.
- Aplicado em catalogo.carregar(); exibido em /api/conheca, previa/[slug] e servico/[slug] (componente ServicoBeneficios).

## dez/2026 — Gemini
- Chave própria do Google (Admin > Configurações) primeiro, com liga/desliga; falhou -> IA da Emergent.
- Flash (gemini-3-flash-preview): leitura de documentos, chat, textos curtos. Pro (gemini-3.1-pro-preview): peças/relatórios (doc=True ou texto > 6000).
- Imagens: gemini-3.1-flash-image-preview, POST/GET /api/admin/ai/imagens, salvas no object storage (coleção imagens_ia).
## dez/2026 — Textos dos serviços pelo responsável
- /admin/textos-servicos; GET/POST /api/admin/textos-servicos[/{perfil}/{slug}] (rascunho/aprovar/recusar/restaurar, TX-01..03); coleções textos_servicos e textos_servicos_log; aprovado aplicado em _cob.CATALOGO no startup e a cada decisão.

## dez/2026 — Imagens no site, registro da IA, testes obsoletos
- Imagens IA: POST /api/admin/ai/imagens/{id}/usar {local: hero|consumidor|escritorio|contabil|empresa, usar}; GET /api/admin/ai/imagens-site; públicos GET /api/site/imagens e /api/site/imagem/{local}; app_settings key imagens_site; cache _SITE_IMGS. Topo (hero) com imagem de fundo e banner .pimg em cada painel de perfil na /api/conheca; cartões de perfil-inicial no app.
- Registro da IA: _llm_send(finalidade=...) grava db.ia_registro e _IA_USO (contextvar); peça guarda corpo['ia'] e carimbo.modelo real; revisão consumidor resultado.ia; procuracoes.ia; drive_analyses.ia. GET /api/admin/ia/qualidade?dias= ; tela /admin/qualidade-ia.
- Testes: 78 arquivos movidos para backend/tests/obsoletos (ignorados por norecursedirs no pytest.ini), com LEIA-ME.

## dez/2026 — Galeria e Minhas funções
- Galeria: POST /api/admin/ai/imagens/{id}/galeria {galeria, legenda}; público GET /api/site/galeria/{id}; seção #galeria na /api/conheca (some sem imagens); chip 'Galeria' no ImagemIACard.
- Minhas funções: GET /api/minhas-funcoes (PF) e GET /api/espaco/funcoes (profissional, por caso); POST /api/minhas-funcoes/reenviar e /api/espaco/funcoes/reenviar {tipo: resultado|peca, id, email} -> link 7 dias GET /api/entrega/{token} (registra aberturas, coleção entregas_links). Relações entre serviços em backend/data/relacoes_servicos.json (usar_em + sugestões com motivo). Tela /minhas-funcoes (Perfil > Minhas funções contratadas); profissional no app nativo abre no site.

## dez/2026 — Contratar sugestão
- Em /minhas-funcoes cada sugestão tem botão Contratar (Pix/Boleto/Cartão na própria página -> POST /api/servicos/{slug}/pedido), Liberar agora (grátis, 1 toque) e Liberar pelo plano Recorrente (usar-ilimitado). Profissional: Usar agora.
- Recusa da Asaas agora vira 422 PG-01/PG-02 (Pix indisponível) em vez de 502. Liberações pelo plano (ilim_pf_usos) aparecem em Minhas funções.
- ATENÇÃO: a conta Asaas configurada é de produção e não tem chave Pix cadastrada.

## dez/2026 — Combo e pagar juntos
- Combo: 10% (COMBO_PCT) no serviço avulso sugerido quando um serviço de origem (relacoes_servicos.json) está PAGO (pedido pago não isento ou uso do Recorrente). Não soma com oferta especial (vale o maior). Pedido guarda combo {origem, desconto_pct}. Sugestões trazem preco_combo_centavos/combo_de.
- Pagar juntos: POST /api/servicos/pagar-juntos {pedido_ids>=2, forma} -> uma cobrança Asaas (externalReference lote:{id}), apaga as cobranças antigas, todos os pedidos recebem o novo payment_id; _servico_on_paid libera todos do lote. Coleção pedido_lotes. Componente PagarJuntos em /minhas-funcoes.
- Gemini próprio salvo e testado (Flash e Pro). Push (expo-notifications + EMERGENT_PUSH_KEY + google-services.json) e Analytics (FIREBASE_WEB_API_KEY, GA_API_SECRET) já estavam integrados; o arquivo admin SDK do Firebase não é usado.

## dez/2026 — Assinaturas (antigo Recorrente)
- 'Recorrente' virou 'Assinatura' em todo o app/site. Profissionais: só assinatura; vantagem_plano por serviço removida dos perfis profissionais (banner .inc 'Tudo incluído na assinatura' em cada painel profissional da /api/conheca).
- Consumidor: avulso em reais + 3 assinaturas: ilim_consumidor (Básico 49,90), ilim_consumidor_inter (149,90), ilim_consumidor_pro (229,90); créditos/mês = 1x, 3x, 5x o serviço mais caro (MAIOR_PF, hoje 147); 1 crédito = R$1 do preço avulso; ilim_pf_usos.creditos; pacotes adicionais POST /api/consumidor/ilimitado/creditos (slug creditos-extra-pf, valem no mês pago). Pedido da assinatura guarda plano.
- Margem IA: GET /api/admin/ia/margem (ai_custos 30d por perfil x receita mensal), acima de 30% sugere preço; POST /api/admin/ia/margem/aplicar {perfil, mensal, responsavel} grava app_settings precos_planos + precos_planos_log; carregado no startup. Card MargemIA em /admin/qualidade-ia.
- Combo profissional: ADICIONAL_LIGADO (folha/peca/ia) -> 10% no adicional se o escritório usou serviço ligado nos últimos 90 dias (office_billing_order e espaco_funcoes).
- Aba Meu caso = Minhas funções.

## dez/2026 — Aviso de créditos e revisão das assinaturas do cliente
- _aviso_creditos: após usar-ilimitado, se restante <= 20% do limite ou < MAIOR_PF, 1x por mês (pf_avisos_creditos): notificação kind creditos + e-mail com link /api/web/ilimitado. /api/minhas-funcoes plano traz uso, creditos_baixos, pacotes; componente CreditosAviso compra o pacote na página.
- _margem_planos_pf: por assinatura do consumidor (assinantes pagantes, receita, custo IA dos assinantes 30d, dias de dados); sugere preço ou créditos só com >=30 dias e >30%. POST /api/admin/ia/margem/creditos {plano, creditos, responsavel} (app_settings precos_planos.creditos, carregado no startup). Card em MargemIA.

## dez/2026 — Cancelamento de assinatura
- Cliente: POST /api/assinaturas/{pedido_id}/cancelar {motivo} (assinatura do consumidor e acompanhamento): apaga a assinatura na Asaas, grava cancelado_em, acesso até pago_ate; 409 CA-01 repetido. Avisa cliente e equipe.
- Profissional (só proprietario): POST /api/office/assinatura/cancelar {motivo} (CA-02/CA-03/CA-01) -> subscriptions.cancelada_em; _renovacao_criar não gera nova cobrança; cobranças de renovação em aberto canceladas. POST /api/office/assinatura/reativar desfaz.
- UI: componente CancelarAssinatura (confirmação + motivo) no cartão do plano em /minhas-funcoes e nas assinaturas de cada função; 'Desfazer cancelamento' para o profissional.

## dez/2026 — Fluxo contínuo do serviço
- Envio de documento na própria página do serviço (EnviarDoc: foto/PDF + leitura), status 'Ainda falta enviar' / 'Todos recebidos' e botão 'Ir para o relatório (já pago)'. Serviços com ferramenta/peça não mandam para outra aba.
- Sem cobrança dupla: conferência (/conferencia) incluída no serviço pago (relatorio-caso, -especial, revisao-beneficio, pagamento-nao-recebido) ou usado pela assinatura: 2 conferências por serviço (CONF_POR_SERVICO); GET /api/credits devolve 'incluidas'.
- CPF na hora do pagamento (CpfNaHora) no serviço e na conferência; segue o pagamento sem sair da tela.
- Preço 'a partir de' da assinatura vem de /api/consumidor/ilimitado (igual ao site, R$ 49,90/mês); site sem valor fixo.
- Documento já enviado não é pedido de novo (GuiaDocs/CnisPppGuide usam o que foi enviado).
- Tela inicial: botão 'Trocar perfil' para todos (visitante e logado), acima dos serviços.
- Correções iter185: conferência incluída não grava débito no histórico; CNIS/PPP só contam como recebidos depois de lidos (analysis); EnviarDoc avisa quando não conseguiu ler; removido botão que levava a Documentos na conferência; CPF com dígito verificador.
- Mini questionário (QuizPerfil) no início do perfil: até 4 perguntas por perfil (consumidor, escritório, contábil, empresa), indica o serviço principal e abre a página dele; resultado guardado (refazer). Na tela inicial e no /escritorio (aba Carteira).

## dez/2026 — Assinaturas iguais, vitrine por objetivo, próximo passo, relatórios e posicionamento
- Preços: todos os perfis com Básico R$ 49,90, Intermediário R$ 149,90 e Pró R$ 229,90 (cobranca.NIVEIS; chaves ilim_{consumidor,escritorio,contador,empresa}{,_inter,_pro}). Créditos = maior serviço do perfil × 1/3/5 (consumidor 147/441/735; escritório e contábil 21/63/105; empresa 27/81/135). Consumo profissional soma custo_normal em créditos (creditos_usados_mes); pacotes = 1/2/3 × crédito do Básico. Pró inclui marca própria e peças (INCLUI_PRO). Usuário adicional R$ 49,90.
- Ciclos: mensal, semestral −10
## dez/2026 — Assinaturas iguais, vitrine por objetivo, próximo passo, relatórios e posicionamento
- Preços: todos os perfis com Básico R$ 49,90, Intermediário R$ 149,90 e Pró R$ 229,90 (cobranca.NIVEIS). Créditos = maior serviço do perfil x 1/3/5. Consumo profissional soma créditos (creditos_usados_mes). Pró inclui marca própria e peças. Usuário adicional R$ 49,90.
- Ciclos: mensal, semestral -10%, anual -20% (trimestral legado renova no mensal). ilim_advogado e planos por crédito = legado, renovam no ilim_escritorio.
- Removidos: boas-vindas, PLANOS_ILIMITADOS, PACOTES_USO, testes antigos de planos por crédito.
- Vitrine por objetivo (cartões + serviços deslizantes). Minhas funções: "Seu próximo passo" + passo X de 4; ofertas só na função concluída; pacote de créditos na página do serviço.
- Aba Clientes no /escritorio. Relatórios: planejamento do empresário completo; conferência com resumo, tempo, cenários e plano de ação; "Resumo do resultado" em todos os motores.
- Posicionamento por perfil (site EIXO e app Vantagens) com rodapé do que o produto não faz. Preços não mudaram com o posicionamento (decisão do usuário).

## Iter 190 (dez/2026)
- Todo relatório tem a seção "Passo a passo de aplicação": nos motores (_res usa um roteiro padrão quando o motor não traz um), na conferência CNIS/PPP (_plano_conf: plano da IA ou montado a partir dos pontos pendentes, sempre terminando com os passos de pedido no Meu INSS), no regra por regra, no PPP, na revisão e nos pagamentos (PDF e tela).
- Carrossel da home: painel escuro com o nome do objetivo e "N opções · deslize para ver"; o 1º serviço tem destaque e o selo "Comece por aqui".

## Iter 191–194 (dez/2026)
- Escritório: seletor de espaço no topo, nome em 2 linhas, formulário de novo cliente na própria aba Clientes. Advogado conveniado e Apoio Jurídico removidos (o POST /adhesion com advogado devolve 410).
- Passos que se marcam (PassosMarcaveis, /api/passos/{ref}) nos relatórios, com o progresso "faltam N para pedir o benefício".
- Avisos para assinantes (no app e push): relatório pronto, documento ou passo parado há 3 dias, prazo e créditos acabando (_acompanhamento_once, acomp_avisos). O push só funciona no app publicado.
- Planejamento: pcd (com critérios de grau e um mini-questionário), professor ou rural, e o tempo especial vindo dos vínculos lidos (CNIS e carteira), com o PPP de cada vínculo, a ressalva e a comparação com e sem o tempo especial. A pergunta do Simples ficou em linguagem simples.
- Novo serviço conferencia-enquadramento (enquadramento.py), nos perfis contábil e empresa: notas, anexo, Fator R, alíquota, Simples x Presumido x Real e a cartilha.
- Isenção de IR: bloco de exigências (malha, intimação e prazo) e as retificadoras de cada ano.
- Serviços só de cálculo (cobranca.SEM_IA) não gastam créditos na assinatura; a leitura por IA gasta 1 crédito.
- Dez/2026 (iter196): página /api/conheca retirada (301 para /api/web/, mantém ?ref=); Search Console meta agora no /api/web; links do rodapé, sitemap, robots e indicação apontam para /api/web/. Apoio (support.tsx) ganhou "Termos e formulários" (Termos, Privacidade, Isenção, Fale conosco, Excluir conta).
- Restituição acima do teto: campos situacao_receita/prazo_exigencia, bloco "Exigências da Receita e retificações" (DIRPF, DCTFWeb/eSocial, manifestação de inconformidade) e passos com norma.
- Guias: PPP digital (Meu INSS/eSocial) em como_obter; CTPS pede confirmar vínculos fora do CNIS; planejamento tem coluna no_cnis e alerta + passo "Atualização de vínculos".
- Reforma tributária/IR: enquadramento com bloco da reforma (teste 2026, CBS 2027, fim do regime de caixa no Simples, opção IBS/CBS por fora e prazos Res. CGSN 194/2026), campos clientes e lucros_mes (IRRF 10% acima de R$ 50 mil/mês e imposto mínimo — Lei 15.270/2025); isenção IR cita isenção até R$ 5 mil de 2026; cada passo cita a norma.
- Atendente virtual (SUPPORT_PROMPT): lista de serviços do catálogo do consumidor + regra de serviços encerrados (mural, advogado/médico, Apoio Jurídico, consulta médica); resumo do cliente sem plano jurídico antigo; avisos antigos de mural/médico apagados.
- Planejamento em linguagem simples: "trabalho com risco à saúde (tempo especial)", "formulário da empresa sobre os riscos (PPP)", "extrato do INSS (CNIS)"; coluna PPP só aparece quando o emprego tem risco.
- Documentos: exigencias.ESSENCIAL (o documento que é o objeto do serviço) é o único que trava; os demais obrigatórios liberam com aceite (POST /api/servicos/{slug}/seguir-sem-docs {aceito:true}, coleção docs_aceites; componente SemDocsAceite com caixa "Entendi..." e aviso de distorção e comprovação).
- Iter198: glossário automático em todo relatório (motores._res, GLOSSARIO); lembrete de documento (aviso ao seguir sem doc, lembrete 3 dias depois em _semdocs_lembrar, aviso "refaça o resultado" quando o doc chega em _semdocs_recebido); documento já enviado vale para todos os serviços, com "Enviar arquivo novo (atualizar)"; DTC/DTS (órgão público no RGPS) e CTC (RPPS, pode trazer parte) no planejamento com comparação "vale a pena?" e guias retráteis (GuiaDocs e "Como conseguir" do MotorServico); tempo de sócio sem INSS: só conta pagando em atraso (art. 45-A, sem presunção para sócio), não conta carência, gera passivo para a empresa — cenário e bloco no planejamento.
- Iter200: planejamento com quadro "Sócio que não trabalha na empresa: contribuir como facultativo" (socio_remunerado=nao: 11% e 20% do mínimo, meta, teto, custo até aposentar e benefício estimado; códigos 1406/1473). Pedido pronto ao órgão (pedidos_orgao.py; POST /api/pedidos-orgao {tipo dtc|ctc,...}, GET /api/pedidos-orgao/{pid}/docx; componente PedidoOrgao na página do serviço quando pede DTC/CTC).
- Iter201: guia de atraso com categoria "Sócio com pró-labore" (1007) e estimativa de indenização (art. 45-A) para meses com mais de 5 anos (campo media_indenizacao); planejamento indica o serviço guia-contribuicao-atraso (passo e oferta conectada); lembrete único de cobrar o RH/instituto 30 dias após o pedido de DTC/CTC sem documento (_pedidos_orgao_cobrar).
- Iter202: AppLinks (Meu INSS e Carteira de Trabalho Digital: loja iOS/Android, site na web) nos guias retráteis de documento (GuiaDocs e 'Como conseguir'); CNIS sempre 'com remunerações' (Relações Previdenciárias e Remunerações) nos rótulos e passos.
- Iter203 (cobrança v4): sem compra avulsa (POST /servicos/{slug}/pedido de item avulso -> 409 SV-02). Todas as contas: Básico 5, Intermediário 10, Pró 20 créditos de IA/mês (não acumulam), R$ 49,90 / 149,90 / 229,90; semestral -10%, anual -20%. 1 crédito por serviço que usa IA (SEM_IA = 0). Pacotes adicionais iguais para todos: 5/R$49,90, 10/R$99,80, 20/R$199,60. Catálogo do consumidor traz creditos_ia; telas mostram "Na assinatura · 1 crédito". Serviços adicionais = peças e documentos extras (TAXAS/peça do profissional).
- Iter204: grupos renomeados (Projetar o resultado -> Planejar a aposentadoria; Agir -> Pedir e recorrer) via cobranca.ATO_NOVO; acompanhamento-caso entrou na assinatura (sem mensalidade à parte, 0 crédito); pacote do escritório com preço fixo PACOTES_IA; textos de avulso removidos.
- Iter205: redesign do relatório (RelatorioTopo: faixa escura com marca e selo, ficha do cliente, RESUMO em grade com ícones e borda terracota; SecaoCard; PassoBarra 'Passo X de 3' e botão em degradê 'Ver resultado' no MotorServico) e PDF novo em backend/relatorio_pdf.py (fallback para _render_pdf).
- Iter206: correções do relatório (passo 1 com formulário vazio, selo com pontos de atenção, cliente e data iguais no app e PDF via r.cliente/r.em, PDF com plural e cabeçalho repetido); espaço: botão voltar sempre (também na web) e 'Excluir este espaço' (POST /api/office/excluir {confirmar:'EXCLUIR'}, só proprietário, bloqueia com assinatura ativa) no tab Conta.
- Iter207: caixa de destaque 'Comece por aqui: o app preenche para você' com botão principal de envio e dica de foto; '+ Incluir trabalho' nas tabelas de empregos; voltar do escritório vai para o Perfil; data do relatório em horário de Brasília; espaço excluído fica active=False.
- Iter205 fix: falha de leitura mostra aviso e permite nova tentativa (?tentar=1); caixa de autopreenchimento acima do card de documentos; 'Trabalho N', '+ Incluir trabalho' também em ListaVinculos; confirmação após excluir espaço.
- Iter208: tema trocado do laranja para o azul do logo (#24396B; apoio verde-azulado #4F8C8A; dourado #E9B23C), também nos PDFs; 'Planejamento Previdenciário do Empresário'; campos em cartões com balão de dica (CampoForm); cartões de serviço com texto completo, 'O que faz' e botão lâmpada 'Mais informações'; painel do carrossel com fundo claro; foto guiada com moldura (expo-camera).
- Iter209: pílula verde 'Mais seguro: preencher lendo o CNIS' nos campos que vêm do CNIS/CTPS e cartão na tabela de trabalhos; um balão de dica aberto por vez (sem erro de renderização).
- Iter211: página de valores (admin) só com assinaturas + extras editáveis (GET/PUT /api/admin/precos, validação total); 'Usuários extras'; Estúdio IA sem 'Melhoria do app'; meses 1 a 12; avisos de acompanhamento só para assinatura ativa e NÃO cancelada (_assinante/_espaco_ativo em todos os lembretes).
- Iter211 fix: _espaco_assinatura_ativa (renomeada; exclui teste 24h); folha (férias/retorno) e resumo semanal também só com assinatura ativa; lembrete anual do planejamento chega a contas sem e-mail; PUT /admin/precos recusa tipos inválidos.
- Iter212: Conferência guiada (ConferenciaGuiada.tsx) depois da leitura: um dado por vez, 'Está certo'/'Corrigir', progresso; convite gentil de volta 3 dias após o cancelamento (_retorno_avisar: app+celular+e-mail, uma vez, não envia se já voltou).
- Iter212 fix: correção de campos de opção com botões; 'Conferir depois' mostra 'Confira no formulário'; correção só conta se mudou; convite de volta 1 por pessoa e só para cancelamentos de até 60 dias.
- Iter213: comparação carteira x CNIS na leitura (chave comparacao; cartão ComparaCnis com o que fazer); oferta de volta 10% na 1ª mensalidade (users.desconto_retorno, 30 dias; marcado como usado só depois do pedido gravado; banner em /ilimitado).
- Iter214: divergência carteira x CNIS: leitura usa o dado mais vantajoso (início mais antigo, fim mais recente) e grava 'divergencia' na linha; relatório do planejamento alerta e manda comprovar no Meu INSS (Atualização de vínculos).
- Iter214: tempo especial pela função (ENQ_FUNCOES até 28/04/1995 entra no cálculo; RISCO_FUNCOES pede PPP com autoleitura; avisos na tabela); 'Pedido pronto' de acerto do CNIS por trabalho (botão Copiar pedido); valor estimado da aposentadoria no requerimento de benefício (contábil) com dados do CNIS.
- Iter215: requerimento de benefício liberado ao cliente (slug requerimento-beneficio, sem crédito no cálculo) com valor estimado por regra de transição (simulacao.simular; mínimo/teto; regras após 80 anos ocultas); botão 'Anexar o PPP deste trabalho' marca o PPP só depois da leitura, com 'Desmarcar'; título da tabela do resultado vem do motor.
- Iter216: regra especial (25 anos + pontos/idade mínima) no requerimento; gráfico 'Compare as regras' em barras deitadas (valor completo no celular, selos Chega antes/Maior valor); requerimento-beneficio sem crédito (SEM_IA).
- Iter218: base normativa (NORMAS_INSS: IN 128 + IN 170/188/203, Portarias DIRBEN 990-999, IN 138, IN 74) nas BASE_LEGAL e no prompt da conferência; direito adquirido (86/96, tempo com fator, idade antiga, especial antiga) em simulacao.simular; aposentadoria da pessoa com deficiência no requerimento (LC 142); 'A regra mais vantajosa' (carência, tempo, idade tem x precisa, valor) na tela e no PDF; gráfico 'Compare as regras' no PDF; datas pelo dia do aniversário; tempo especial 15/20/25 + aviso do que falta + pontos do LTCAT; serviços novos BPC/LOAS e auxílio-acidente com selo Novo.
- Iter218 fix: resumo usa a 1ª regra com valor (regra com fator não mostra R$ 0); idade nas simulações conta no mês do aniversário (datas exatas); Portaria 995 e LC 142 incluídas; cartão 'A regra mais vantajosa' logo após o resumo.
- Iter219: proporcional EC 20/1998, professor 81/91 e com fator, idade rural antiga (direito adquirido); conversão do tempo especial até 2019 (1,4/1,2; 1,75/1,5; 2,33/2,0) somada às regras gerais no requerimento; requerimento com professor, rural e híbrida (tempo de magistério/rural; rural = 1 salário mínimo; carência soma atividade rural).
- Iter219 fix: proporcional usa tempo até 16/12/1998 informado (campo tempo_1998_anos); híbrida/rural não contam o mês duas vezes; conversão só do tempo especial até 2019 (inclui direito adquirido convertido); adq_rural = salário mínimo; resumo do relatório sem corte de texto.

## Dez/2026 — iter 220/221
- Fator previdenciário (Lei 8.213/91, art. 29 §7º-9º; sobrevida IBGE aproximada) aplicado em pedágio 50%, direito adquirido por tempo, proporcional EC 20/1998 e professor (com fator). Tabela mostra "xx,x% (fator 0,xxx)" + valor.
- requerimento_beneficio: campo tempo_2019_anos (lido do CNIS, com limite mínimo) e tempo_1998_anos (tempo/professor); leitura do CNIS preenche ambos; cache de autoleitura versionado pelo esquema.
- Rural sem média: estimativa de 1 salário mínimo.
- Meu escritório redesenhado: aba Início (saudação, KPIs, ações rápidas, atualizações recentes), Clientes em cartões (iniciais, filtros, WhatsApp/ligar, ficha com etapas, abrir caso para o cliente), Casos em cartões com escolha do cliente.
- iter 222: Ficha do cliente (escritório): checklist de documentos (office_client_docs; foto guiada/galeria/PDF; status pendente/enviado/validado), linha do tempo do CNIS (POST /api/office/clients/{cid}/cnis/ler, 1 crédito de leitura; vínculos com cor ok/alerta/erro, pendências PEXT/data fim/sem contribuição/abaixo do mínimo, ações e "marcar como regularizado"), remunerações mês a mês com filtros. Lógica em backend/ficha_cliente.py.
- iter 223: Usar no cálculo (GET /api/office/clients/{cid}/calculo-dados → prefill da simulação e do pedido de benefício via /espaco-servico/[slug]?cliente=cid), pedido de acerto pronto por vínculo com pendência (campo pedido), PDF de pendências (GET /api/office/clients/{cid}/pendencias.pdf?token=).
- iter 224: Lâmpada 'Não sei qual escolher' (AjudaEscolha.tsx / AJUDA_OPCOES) em campos de escolha técnicos (benefício, categoria, grau especial, grau deficiência, sexo) no CampoForm e no Simulador; dicas detalhadas de tempo especial/magistério/rural/1998/PcD. Média do calculo-dados soma vínculos por mês e exclui abaixo do mínimo pós-2019; tempo com 2 casas.
- iter 226: Ajuda clicável (tocar na explicação escolhe a opção; chips somem enquanto o painel está aberto). Novo serviço do escritório 'requerimento-beneficio-cliente' (motor requerimento_beneficio), usado pelo botão da ficha.
- iter 228/229: Releitura do CNIS na ficha quando a leitura anterior veio sem vínculos (cache só com vínculos). Tempo até 13/11/2019 do CNIS usado como está (_tempo_reforma em motores.py, também no planejamento), com avisos: contribuição contínua, meses vazios após a Reforma, tempo maior que o total; sem o dado, estimativa contínua com aviso. Anos→meses com round().
- iter 230: Créditos das tabelas = cobrança real (0 sem IA / 1 com IA; antigo em creditos_tabela_antiga); usuário extra R$ 49,90 (migração única em config.precos). Troca de perfil livre (/me/perfil-inicial sem 409; ativa espaço do mesmo tipo), botão 'Trocar perfil' no Meu escritório; assinatura vale para a conta (ctx cobra_office_id: espaço sem assinatura usa o espaço assinado; assinatura de espaço libera serviços pessoais somando o uso). Página pública /api/assinar; web /api/web refeita; apos_login guarda planos/billing/servico/escritorio. Guia: scripts/guia_pdf.py.
- iter 231: Saldo único (ilim_pf_usos.office_id; creditos_usados_mes soma pessoais), leituras IA do escritório cobram cobra_office_id. Serviços dos outros perfis recolhidos (OutrosPerfis.tsx) na Início e no Meu escritório > Serviços (Usar troca perfil e abre). Apoio: GuiaFuncoes. Telas largas maxWidth 1800. Curadoria: AnaliseItem (texto, aplicação jurídica, lógica de aprovação), NovoItemBase (incluir tese/norma, leitura por anexo: POST /api/admin/base-curada/novo e /anexo; db.base_itens_novos carregado no startup).

## Dez/2026 — iterações 232–234
- Temas TNU 213, 211, 383 e 317 na análise do PPP (ppp_analise.py) e semeados como pendentes na curadoria (TS-01..04); só decisões aprovadas podem ser citadas nas peças (base_curada.DECISOES).
- Peças mostram "Teses e normas usadas neste documento" (fundamentos: título, decisão, texto, norma).
- Serviço de outro perfil sem espaço: cria o espaço e abre o serviço sozinho (escritorio?perfil=&servico=).
- Ajuda e suporte (/help): mensagem para a equipe (POST/GET /api/suporte/pedidos; admin em Tarefas > Pedidos de suporte), guia, código para o advogado, atendente. Conversa por vídeo removida.
- Removidos restos do marketplace: assinatura de procuração (/sign redireciona), repasses, chats jurídicos, perfis médico/advogado.
- Telas mais leves: serviços do escritório e documentos em grupos recolhíveis; "Meu caso" com área segura.
- Caso compartilhado por código mostra os resultados de serviços do cliente com PDF.

## Dez/2026 — iteração 235+ (exigências da Apple e página grátis)
- Telefone opcional (só nome obrigatório). Aceite da IA: /consentimento-ia + POST /api/me/consentimento-ia; middleware _ia_consent_mw devolve 428 nas rotas de IA sem aceite; app abre a tela ao receber 428 (api.ts e stream.ts). Conta > Uso de inteligência artificial permite retirar.
- iPhone: COMPRA_NO_APP (src/utils/compras.ts) esconde compras/pagamentos; rotas planos/ilimitado/billing/debit/referral mostram SemCompraIos.
- gov.br: formulário de senha removido do CNIS; /protocolo e /gov-credentials retornam 410; senhas guardadas apagadas no startup; emissão do CNIS pela equipe removida do quiz.
- Página pública /gratis reúne os serviços grátis sem conta (link na tela de entrada e no Início do visitante); /govbr passou a ser pública.

## Dez/2026 — RevenueCat (App Store / Google Play)
- iPhone: /ilimitado e Conta > Assinatura pela loja abrem AssinarLoja (só App Store, sem link externo).
- Android: Asaas completo (Pix, boleto, cartão) em todas as telas + opção "pagar pelo Google Play" (/assinar-loja).
- Web: só Asaas. Pacotes BRL: mensal 49,90, semestral 269,46, anual 479,04 (ver memory/revenuecat.md).
- PENDENTE: assinatura feita na loja ainda não libera o plano/créditos no backend (playbook gerenciado não prevê webhook). Semestral não aparece na Test Store; Test Store mostra preços em dólar.

## Dez/2026 — Pagamentos (regra da Apple no Brasil, iOS 26.5)
- Reais pelo Asaas (Pix, boleto, cartão) em Android, web e no iPhone quando a Apple libera compra externa; Compra no App com a Apple (RevenueCat, inclusive compras em dólar fora do Brasil) quando não libera. Google Play removido.
- Ordem da Apple em src/utils/compras.ts (canMakePayments -> API de compra externa -> Apple). Aviso da Apple + token via expo-iap openExternalPurchaseLink (src/utils/pagamento.ts); tokens em apple_compra_externa.
- Entitlement com.apple.developer.storekit.custom-purchase-link.allowed-regions=["br"] e plugin expo-iap em app.config.js. Selo oficial BR-PT em assets/images.
- PENDENTE: relatório mensal dos tokens à Apple; compra pela Apple não libera créditos no backend.

## CRM (dez/2026)
- Meu escritório > aba CRM: funil por etapa (Triagem, Proposta, Contrato, Em curso, Concluído), cadastro em 3 passos (dados, caso/processo, documentos), mover etapa, WhatsApp/ligar, ficha com histórico de contatos, serviços do app usados (casos, peças, documentos, CNIS) e tarefas; Tarefas e prazos por categoria com lembrete no app e e-mail (loop 30 min). Dono vê tudo; equipe vê só os seus.
- Área da equipe > Clientes > Usuários e assinaturas: plano + origem (Asaas/App Store/Google Play), ajuste de créditos com motivo, bloquear/reativar (get_user devolve 403 conta_bloqueada). Pedidos de suporte com etapa "Em atendimento" (assumir/reabrir).
- APIs: /api/office/crm/{funil,clientes,clientes/{cid},clientes/{cid}/contatos,tarefas,tarefas/{tid}}, /api/admin/crm/usuarios[/{uid}[/creditos|/bloqueio]], /api/admin/suporte/pedidos/{id}/etapa
- CRM por perfil (CRM_MODELOS: escritorio/contabil/empresa): mesmos recursos, nomes de funis/etapas/categorias/áreas/termos do perfil. Dois funis: captação -> trabalho (botão de passagem no último estágio).
- CRM cobra 2 créditos/mês do saldo único do espaço (POST /office/crm/ativar, renovação automática no 1º acesso após vencer; /office/crm/estado; isento grátis). Rotas /office/crm/* e /office/whatsapp/* exigem CRM ativo (402 crm_inativo).
- WhatsApp no CRM (só web): cada espaço conecta a própria Z-API (PUT /office/whatsapp {instance_id, instance_token, client_token}; token cifrado AES-GCM; webhook /api/whatsapp/entrada/{office_id}/{segredo}); caixa de conversas, resposta, IA sugere nome/área/etapa/resumo (1 crédito, estorno se falhar), cadastrar/vincular e conversa salva no histórico; mensagens seguintes de conversa vinculada entram no histórico.
- Respostas prontas do WhatsApp (GET/PUT /office/crm/respostas; padrão por perfil; {nome} e {espaco}); um toque coloca o texto na resposta; dono edita.
- Painel do funil (GET /office/crm/painel?meses=3|6|12, só dono/isento): novos e contratados por mês, conversão, honorários contratados e em andamento, por etapa e por responsável. Aba "Painel" no CRM.
- 3º funil "pos" por perfil (Pós-atendimento/Relacionamento/Histórico): Clientes ativos + Processos finalizados (chave concluido). Contratação = sair de captação pela 1ª vez.
- WhatsApp do CRM: só Z-API (conta do próprio espaço, sem custo extra no app). Evolution API removida a pedido do usuário (dez/2026).
- Disparo em massa (web, só dono): /office/crm/disparos/previa, POST /office/crm/disparos {texto, etapas} (até 300, 1 por vez), worker _disp_loop envia 1 msg a cada 6-12 s por disparo, cancelar; mensagens vão para conversas e histórico.

## Dez/2026 — iterações 248–250 (documentos, tempo especial, outros perfis)
- Primeiro anexa, depois analisa: espaços individuais de anexo já antes da contratação (servico-docs-antes); LeituraDocs não lê sozinho.
- Simulação: modo "Anexar documentos" (leitura por IA, 1 crédito via _cobrar_leitura_ia) ou "Preencher os vínculos" (sem custo, salvo com upsert). Escolha Melhor tempo / Confiar no CNIS / Confiar na carteira (tempo.so_carteira; divergência com melhor/meses).
- Tempo especial (tempo_especial.py): CNIS + CTPS + PPP obrigatórios, LTCAT opcional; /tempo-especial/consumidor e /office/tempo-especial (segundo plano, PDF). Análise a favor do segurado, relatório padronizado (base legal, Cumprido/Não Cumprido, conclusão), parecer jurídico no espaço kind=escritorio, pedidos só favoráveis.
- Critérios fixos por documento/pedido (criterios.py), todos respondidos com favorável/desfavorável/não verificado (conferência e tempo especial).
- Requerimento ao INSS e carta PPP só pedem correções favoráveis (vinculos.favoravel).
- Espaços usam serviços dos outros perfis sem criar outro espaço (espacos.servico_permitido outro_perfil; _perfil_servico).
- Relatório PDF genérico /relatorio (Simulador, Perícia, Correção de vínculos), sem crédito extra.
- Entrada sem conta em destaque (pin-gratis-destaque, home-gratis). QuizPerfil some depois do primeiro uso.
- Iter251+: parecer para download em Word (editável) e PDF — tempo especial (jurídico no escritório com linha OAB; técnico para contabilidade, empresa e consumidor) e conferência de documentos (/conference/{id}/parecer).
- Critérios (criterios.py) agora têm a exigência legal fixa de cada um (Lei 8.213/91, Decreto 3.048/99, EC 103/2019, IN 128/2022, temas), usada no prompt e como base_legal padrão.
- Deploy independente (VPS/Dokploy): ia_compat (LiteLLM público) no lugar de emergentintegrations; DATABASE_URL; STORAGE_MODE=local; Resend; Procfile/Dockerfiles; .env.example; DEPLOY_DOKPLOY.md.
- (CANCELADO pelo usuário) Servidor único no VPS. DECISÃO FINAL: app + banco ficam na Emergent; Hostinger só hospeda o site aposenteiapp.com.br, cujo botão leva à versão web https://inss-facil-1.emergentagent.host/api/web/?origem=site. Antes: Site de apresentação: aposenteiapp.com.br (Hostinger), botão -> https://api.aposenteiapp.com.br/api/web/. App usa EXPO_PUBLIC_SERVIDOR_URL (ainda NÃO definida: definir só depois da migração).
- Migração: /api/admin/migracao/{colecoes,dados,arquivo} (só ADMIN_EMAIL) + backend/scripts/migrar_de_emergent.py (roda no VPS, upsert por _id, copia arquivos). Testado localmente: 397 usuários idênticos.

- Painel da equipe por canal: /admin/canais (site, web, Android, iPhone), header X-Canal; ?origem=site marca quem veio do site.

## Dez/2026 — Relatórios no estilo novo, regras, LTCAT e documentos já enviados (iter 263)
- PDF (relatorio_pdf.gerar): faixa azul com a marca, cartão CLIENTE com CPF mascarado e selo de status, números em destaque, pontos com selos e barra, próximos passos, faixa amarela de provas, rodapé informativo; fonte DejaVu em backend/fonts. Tempo especial usa o mesmo modelo (_te_rel). Tela: RelatorioTopo no mesmo estilo (cores report* no theme.ts).
- Todas as regras (motores._regras_analise -> regras_analise): cumpre ou não, quando, artigo de cada regra (ART_REGRA) e de cada requisito, não cumpridos com o que falta, média usada (100% dos salários; direito adquirido com media_80 = 80% maiores). Tela: RegrasAnalise.tsx.
- LTCAT: campo ltcat (Favorável/Prejudicial/Neutro, motivo, base legal, pontos) e 8 critérios sempre no tempo especial. Tela: LtcatCard.tsx.
- CNIS sem data de saída: fim = dia 1º do mês da última remuneração, com aviso (ficha, simulação, conferência CF-01/CF-04).
- Documentos já enviados (docs_enviados.py, _kinds_pasta): o relatório não pede de novo; mostra "já na pasta do cliente"; prompts de TE e conferência recebem a lista.

## Dez/2026 — Campanhas, rateio de códigos, revisão na DIB e análise mista (iter 264–266)
- CNIS lido direto do texto do extrato (cnis_texto.py): sem cortar extratos longos, agrupamento de contratantes somado por mês; usado em _ler_doc para PROMPT_CNIS e SIM_CNIS_PROMPT.
- Ficha: Pasta do cliente (documentos, envio e leitura); análise mista — PUT /office/clients/{cid}/cnis/vinculos (corrigir/tirar/incluir; manual:true para os incluídos) e PUT .../vinculos/{vid}/remuneracoes (mês a mês, AJUSTE-MANUAL).
- PDF: comparação lado a lado data x valor (★ MELHOR). Cliente direto: media_80 automática do CNIS (_medias_do_cnis).
- Campanhas grátis (db.campanhas, campanha_usos único por code+cpf): admin /admin/campanhas, público /campanhas/{code}, resgate libera 1 serviço por dias_acesso (campanha_ate respeitado em _pago e telas). Rota app /campanha/[code].
- Códigos com dono: parceiro_nome, parceiro_wallet, rateio_pct; split Asaas em assinaturas, serviços e cobranças (_rateio_split, só com código ativo); db.rateios pelo webhook; cliente vincula em /planos (POST /promo/vincular).
- Revisão (motor carta): com nascimento e médias, refaz todas as regras na DIB e indica POSITIVO PARA A REVISÃO quando a melhor regra paga mais que a carta.

## Iteração 268
- Convite do parceiro: equipe envia link (e-mail + compartilhar) /parceiro-convite/<token>, válido 30 dias, uso único, só para a conta do e-mail do código (conta sem e-mail recebe o do convite); código já ligado não recebe novo convite (PA-04).
- Remunerações mês a mês também no modo "Preencher os vínculos" (depois de usar os vínculos).

## Dez/2026 (iter 278–279) — Escritório contábil: assistente, CRM contábil e relatórios
- Assistente de preenchimento (backend/assistente_contabil.py; POST /api/office/motores/{slug}/assistente/preencher e /revisar): completa só campos vazios com ficha do cliente, Integra Contador, CNIS da ficha, último serviço do cliente e documentos lidos; revisão em tempo real com sugestões (erro/alerta/dica, "Usar X" ou "Manter o meu"); nunca bloqueia nem cobra. Front: AssistenteContabil.tsx dentro de MotorServico (office).
- CRM contábil (backend/rotina_contabil.py + server.py "CRM do contador"): regime (area) + porte + tem_funcionarios na ficha; obrigações do mês geradas por regime (office_obrigacoes, idempotente, dispensa automática ao mudar regime); agenda de vencimentos com avisos 3 dias/no dia/atraso; rotinas mensais (office_crm_rotinas -> tarefas com chave única); relatórios de acompanhamento (atos realizados e pendências) em JSON, PDF cliente/escritório e e-mail; fechamento mensal automático no dia 1 (office_crm_fechamentos) com aviso ao dono.
- Integra Contador ligado em restituicao-teto e isencao-ir-doenca-grave (pagamentos, comprovantes, Caixa Postal, situação fiscal). PER/DCOMP e declaração do IR continuam no e-CAC.
- Testes: tests/test_iter278_assistente_contabil.py (25), tests/test_iter279_crm_contabil.py (19).
- Iter 280: Conferir no Serpro (POST /api/office/crm/obrigacoes/conferir-serpro + rotina diária, DAS/PGDAS-D/DCTFWeb; confirmação só por campo de período e tipo de documento; nunca desfaz o contador); relatório pelo WhatsApp (POST /api/office/crm/relatorio/whatsapp, PDF com legenda via Z-API); trilha do Integra Contador por client_id/vinc_id/doc_hash (não mais 4 dígitos). Testes: tests/test_iter280_serpro_whatsapp.py.
- Iter 281–283: painel da carteira (em dia/pendência/atraso), guia do DAS pelo WhatsApp (manual e automática N dias antes; checa WhatsApp antes de emitir), relatório mensal automático pelo WhatsApp no dia 1 (GET/PUT /api/office/crm/automacoes); espaçamento revisado no CRM e assistente.
- Reforma tributária nas obrigações (rotina_contabil.VIGENCIA/DICAS): 2026 destaque CBS 0,9%/IBS 0,1% (teste) + PIS/Cofins/ICMS/ISS; 2027+ CBS no lugar de PIS/Cofins e IBS 0,1%; 2029–2032 ICMS/ISS 90/80/70/60% e IBS crescendo; 2033 só CBS/IBS. "Não se aplica" do mês anterior é repetido; contador pode mudar o prazo (PATCH vencimento). Desoneração avisa que CBS/IBS não entram na receita bruta da CPRB.
- Iter 284–285: NFS-e pela ACBr API (conta da plataforma; nfse_acbr.py; secrets ACBR_CLIENT_ID/SECRET/AMBIENTE=producao): /api/office/nfse/{estado,emitentes,emitentes/{cnpj}/certificado,notas,notas/{id}/{pdf|xml},notas/{id}/cancelar}; cada chamada = 1 uso (R$0,48), 1 crédito = 20 usos (nfse_pacote). Prévia com avisos antes de emitir (confirmar=true emite nota real). Nota emitida vira conta a receber.
- Aba "Gestão" no Meu escritório (GestaoCard): financeiro para todos os perfis (gestao_lanc, fluxo de caixa, ligado a client_id do CRM, avisos diários); empresa: notas de fornecedor (viram conta a pagar), estoque com mínimo, agenda de impostos pelo regime (gestao_cfg). CRM da empresa virou clientes e vendas. CRM personalizado pela IA: POST/DELETE /api/office/crm/personalizar (2 créditos; offices.crm_custom troca só nomes).
- Opção semestral IBS/CBS do Simples (set/mar; 30/10/2026), prazos por cliente (uf/municipio/prazos + "usar nos próximos meses"), conferência de destaque CBS/IBS nas notas do Enquadramento e no assistente.
- Iter 286: espaço Empresa com atividade (servico/comercio/ambos; PUT /api/office/gestao/atividade): Gestão mostra NFS-e e/ou Estoque; estoque com preço e 'Vender' (lança a receber) e aviso ao chegar no mínimo; CRM da empresa troca etapas/áreas pela atividade. Correções: pacote NFS-e só abre com crédito cobrado, 401/403 da ACBr = NF-12, client_id checado antes de emitir, CR-01 na concorrência, confirmações para cancelar nota e excluir lançamento.
- Iter 287/288: Visão Geral da empresa (GET /api/office/gestao/visao) no Início; atalho Venda abre estoque em modo venda; aviso de créditos ACBr à equipe (e-mail + app, 1x/24h, limite editável em Admin > Ajustes; ACBr sem API de compra); BotaoAcao centralizado e em destaque nos botões de salvar/lançar/enviar; correção de /api/espaco/funcoes (marca_propria bool).
- Iter 289: Relatório do caixa em PDF (Gestão > Financeiro da empresa): envio ao e-mail do contador (link 30 dias, trava de 2 min) e compartilhar (link 7 dias); botão Personalizar o CRM acima das abas.
- Iter 290: especificação v1.0 aplicada (core/, preços novos para todos, franquia/excedente/teto, catálogo por etapas, CRM 3 abas, Ajustes no topo, DJEN pela API oficial do CNJ — bloqueado fora do Brasil, portal do cliente, suporte IA, lacunas EC20/41/47/PCD só como módulo CONFERIR). Pausados: conciliação bancária (extrato_banco.py pronto, sem rotas/tela) e tela do envio automático do caixa (backend _caixa_auto_mensal pronto, PUT /office/gestao/contador aceita auto).
- Iter 291: correções do teste 286: trava de serviço (TR-SV) aplicada em /espaco/servicos e no uso; Serviços agrupados pelas 6 etapas; Link do portal em todos os perfis; Volume com CRM; textos de planos; rótulos dos balões sem quebrar palavra; DJEN só no escritório (DJEN-04); suporte responde dúvidas de uso com 'prazo'.
- Iter 292: layout: abas e botões dividem a linha inteira na web e no celular (quebram de linha, nunca a palavra); botão sozinho ocupa a linha toda e centralizado; etapas do funil/tarefas em grade; suporte IA respeita o limite diário também nas dúvidas de uso; Volume nos textos do CRM.
- Iter 293: conciliação bancária (OFX/CSV) com tela; envio automático do caixa no dia 1 com chave na tela; DJEN pronto para repasse numa VPS no Brasil (scripts/djen_relay.py; sem VPS ainda); tabela de custos fixos e ponto de equilíbrio no painel de apoio; franquia final do contábil com IA 8/30/60/100.
- Iter 294: correções do teste 288 (linhas iguais no extrato, índice único, resolver com trava e conferência de tipo/valor, card de custos no celular, acentos, e-mail do contador salvo ao sair do campo com envio automático ligado). Repasse DJEN: backend/scripts/instalar_relay_djen.sh para a VPS 189.11.183.199 (porta 8080); falta o dono rodar e informar DJEN_RELAY_URL/DJEN_RELAY_TOKEN.
- Iter 295: DJEN consultado do próprio aparelho do usuário (src/utils/djen.ts: OAB+UF e nome do advogado, todos os tribunais, 50/página, 500 ms), unido por hash/id e enviado a POST /api/office/djen/sincronizar (limpa HTML, não repete). Cadastro da OAB aceita o nome do advogado. VPS: usuário pulou; repasse continua opcional.
- Iter 296: aviso no app (sininho) para a equipe do espaço quando chegam publicações novas do DJEN (aparelho ou repasse); escritório com franquia de IA 8/30/60 (core/precos.FRANQUIA_TABELA).
- Iter 297: e-mail para cada advogado da equipe junto com o aviso de publicação nova do DJEN; calendário do mês dos prazos do DJEN (GET /api/office/djen/prazos?mes=) com cores por urgência no Início do escritório (DjenCalendario).
- Iter 298: busca diária do DJEN no celular com o app fechado (expo-background-task + expo-task-manager; src/utils/djenTarefa.ts; tarefa definida em app/_layout; liga sozinha quando há OAB; 1 vez por dia, últimos 3 dias; precisa do app instalado — não roda no Expo Go nem na web). app.json: plugin expo-background-task e UIBackgroundModes processing/fetch. Repasse da VPS: DJEN_RELAY_URL salvo sem http:// e DJEN_RELAY_TOKEN vazio — pendente.

- Dez/2026: Calendário do DJEN — toque no dia mostra os prazos com botão "Marcar como feito"/"Desfazer" (POST /api/office/djen/prazos/{tid}/feito, só prazos origem djen do próprio espaço, apoio bloqueado). Prazos apagados não aparecem no calendário.

- Dez/2026: Calendário do DJEN mostra Responsável (nome) e "Feito por X em dd/mm/aaaa". feito_por também gravado pelo PATCH do CRM. Sem responsável / Ex-integrante quando não houver nome.

- Dez/2026 Correção v3.0: menu único (core/servicos -> core/nomes -> core/compat.prateleira/grupos); GRUPOS e catalogo.prateleira removidos; NFS-e/Receita/Integra na etapa 5 nos 3 perfis (travado com motivo quando não se aplica); barra por perfil (Escritório: Início, Atendimento, Serviços, Financeiro; Contábil: Início, Serviços, Clientes, Fiscal; Empresa: + Financeiro); Equipe em Ajustes. core/fiscal.py + /api/office/fiscal e /api/office/fiscal/excedente (só dono): acabou a franquia -> 402 FISCAL-01 até liberar créditos extras. Só a emissão conta nota. Franquia fiscal mostrada só em créditos e quantos usos libera (sem R$). Relatório de auditoria: backend/scripts/auditoria_relatorio.py (mede o banco onde roda).

- Dez/2026: Integra Contador com o catálogo completo do Serpro (117 serviços; novos com dados em JSON; Declarar exige tela de conferência + confirmar). ACBr completa (217 operações, /api/office/acbr/operacoes e /executar, só emitentes e documentos do espaço; emissão usa 1 crédito de nota; inutilização e eventos checados). Créditos extras de nota/declaração saem do pacote comprado (FISCAL-03 sem pacote); pacote vence em 12 meses. Padrão de tela com muitas opções: busca + Ações frequentes + Todas as ações em grade 2 colunas (GradeAcoes, ServicosEspaco, IcVinculados). Fluxo Emitir -> Conferência -> Confirmar emissão; sem frases "de verdade".

- Dez/2026: Pedido de documentos ao cliente (link com passo a passo por e-mail + WhatsApp; página /api/pedido/{token}; lista por perfil; modelos editáveis/novos em doc_modelos; página do cliente com marca Aposentei, a do escritório só com marca própria). NF-e/NFC-e guiada (/api/office/acbr/nfe-guiada + autopreencher cliente/estoque/última/XML só por pedido do usuário; conferência obrigatória). PDF/XML de notas e recibos do Integra vão sozinhos para a pasta do cliente (kind fiscal). Fontes oficiais .gov.br (Google Play) em área recolhível no fim de cada área + faixa OfficialBanner. Pix Automático (Asaas /pix/automatic/authorizations, SUBSCRIPTION) nas mensalidades; a conta Asaas está SEM chave Pix ativa (Pix e Pix Automático falham até cadastrar).

- Dez/2026: lembrete automático do pedido de documentos (_pedido_lembrar no loop diário: a cada 3 dias, até 2 vezes; reenvia e-mail e avisa o escritório). Pasta do cliente com notas/guias/recibos fiscais separados por mês (fiscal/mes em _pasta_cliente). Pix Automático não testado: conta Asaas sem chave Pix ativa.

## Dez/2026 — Pasta do cliente (abrir/baixar, link, resumo mensal) e Pix Automático
- Pasta do cliente: botões Abrir/Baixar por arquivo (endereço assinado 10 min); compartilhar por link (só fiscais ou pasta inteira; 7/30/90 dias; contador de aberturas; desativar); resumo mensal por e-mail (liga/desliga por cliente, "Enviar resumo agora" mês passado/este mês; links seguros 30 dias, sem anexos).
- Pix Automático: chave CNPJ ativa no Asaas; autorização criada e cancelada em teste (sem cobrança); corrigido QR Code que vinha vazio. Falta o teste real de assinatura de baixo valor paga pelo app do banco.
- Dez/2026: padrão visual das imagens de referência: abas do topo em pílulas numa linha e subabas em controle segmentado (escritório e CRM); Pasta do cliente com mês por setas, filtros e ícones por formato; Compartilhar em folha cheia com passos numerados; Integra Contador por cliente em busca + Ações frequentes + grupos.
- Dez/2026 (Guia de telas): ScreenHeader azul em todas as telas (logo/voltar, título 1 linha, até 2 ícones); escritório com barra inferior de 4 áreas (BarraInferior) e um único seletor de subseção no topo (Segmentado; subseção não repete o nome da área: "Cadastro"); empresa: Financeiro dentro de Início. Pendentes: segunda fileira interna do CRM (Funil/Acompanhamento/Canais) e do Financeiro da empresa; /planos e /(auth)/ajuda com cabeçalho próprio.
- Dez/2026 Especificação v6 (memory/especificacao_v6.md) — etapa 1 feita: frentes 1 (empresa em 4 grupos + 5 serviços novos + "Funções do espaço"; numeração romana/2 dígitos contínua em todos os perfis), 2 (core/credito_fiscal.py: 1 crédito = 20 usos = 2000 UC; ACBr por documento, 1º download grátis; Integra 1/1,33/1,67/0; saldo do mês = notas×100 + declarações×167; pacote 2000 UC por crédito; frases corrigidas) e 5 (aba Serviços com pesos zero/leve/alto/off). Pendentes: 3 metadados/provedor, 4 chave_nfse + XML na pasta, 6 rotas AC/IC, 7 botão confirmar NfeGuiada, 8 cancelar/substituir NFS-e, agenda do escritório (para a empresa usar com os clientes dela), documento de Marketing.
- Dez/2026 v6 etapa 2: metadados da cidade (provedor nacional/padrão, login da prefeitura), status ACBr, chave da NFS-e e PDF/XML guardados no 1º download, cancelar e substituir NFS-e (motivos do manual, conferência, NF-16 com reserva), botão de confirmar da NF-e guiada sem beco sem saída, Agenda de atendimentos no Início (para a empresa usar com os próprios clientes).
- Regra de exibição (pedido do dono): nunca mostrar R$ por emissão/guia; mostrar só créditos e quantos serviços liberam (1 crédito = 20 notas ou consultas, 15 guias ou 12 declarações).
- Pendente: documento de Marketing (entregar depois das melhorias), créditos por serviço da tabela 15 (seção 18) não aplicados.
- Dez/2026: créditos da Tabela 15 (v6) no perfil empresa (cobranca.CREDITOS_EMPRESA; cartão e cobrança iguais); agenda com calendário (ui/CalendarioMes), horários 07:00–18:00 e aviso ao cliente por e-mail na marcação e no cancelamento; documento de Marketing em /app/docs/Aposentei_Guia_Marketing.docx (gerador /tmp/mkt.py — regerar se preços mudarem).
- Dez/2026 eSocial pela eMensageria (conta única do Aposentei!; produção restrita por padrão via EMENSAGERIA_ENVIRONMENT_SLUG): backend/emensageria.py (token do cofre ou renovado e guardado cifrado em db.integracoes; sem seguir redirecionamento; erros como texto, sem segredos) e rotas /api/office/esocial/{resumo,certificados,transmissores,eventos,eventos/{id}} + /api/admin/esocial/{saldo,renovar-token}. Separação por espaço em db.em_cadastros/db.em_eventos. Envio consome crédito fiscal (1 crédito = 20 eventos). Frontend EsocialCard em Fiscal (contábil e empresa). Testes: tests/test_emensageria_cliente.py (100% linhas e ramos do cliente) e tests/test_emensageria_rotas.py. Pendente: chaves EMENSAGERIA_API_TOKEN e EMENSAGERIA_TENANT_SLUG; teste real em produção restrita.
- eMensageria BLOQUEADA: Cloudflare da eMensageria devolve 403 "Just a moment" (desafio anti-robô) para o IP do servidor (prévia 34.16.56.64; produção tem outro IP e pode mudar). Até o próprio site responde 403 daqui. Pedir à eMensageria liberar as rotas /api-token-auth/ e /esocial/api/ (e /api/credits/) sem desafio, ou usar relay no Brasil. Mensagem clara já tratada no cliente. Nenhuma chamada real foi concluída; token não foi validado.
- Dez/2026 iter300: relatórios PDF no modelo Legal Design (relatorio_pdf.py; entrega_pdf e CRM usam o mesmo). eSocial: status automático a cada 10 min + aviso no app na crítica; repasse opcional EMENSAGERIA_RELAY_URL/TOKEN (scripts/djen_relay.py /em). FGTS Infosimples (infosimples.py, FgtsCard): CRF, guia rápida, guias; 1 uso por consulta concluída; INFOSIMPLES_TOKEN pendente. DJEN_RELAY_URL contém texto inválido (sem VPS ativa).
- iter301: FGTS com client_id opcional -> PDF vai sozinho para a pasta do cliente (_pasta_guardar, nome "Guia FGTS MM-AAAA"/"CRF FGTS ..."); FG-06 cliente de outro espaço. eMensageria: HTTP/1.1 forçado, cabeçalhos de navegador, proxy de saída EMENSAGERIA_PROXY_URL (http/https). Testado: cabeçalhos e HTTP/1.1 continuam 403 (bloqueio por IP). Infosimples token OK (saldo 100); CRF real do CNPJ 29242165000151 devolveu 615 (Caixa fora do ar, não cobrado) em 2 tentativas.
- iter302: EMENSAGERIA_PROXY_URL informado é um site (nginx na VPS Hostinger São Paulo), não proxy -> proxy() agora exige porta (ignora). Criado scripts/emensageria_relay.py p/ rodar na VPS (rota /em, X-Relay-Token). Falta usuário instalar e informar EMENSAGERIA_RELAY_URL/TOKEN. Nenhum evento enviado.
- iter303: lembrete CRF (_crf_lembretes, loop 6h): aviso no app 10 dias antes e quando vence, 1x cada, só a consulta mais nova por CNPJ. CRF real ainda 615 (Caixa fora). VPS: /em/saude 403 (repasse não instalado; EMENSAGERIA_RELAY_* não informados).
- iter304: memória de cálculo no PDF de restituição acima do teto (bloco 'Memória de cálculo' em motores.restituicao_teto: tabela, data, documento/página de origem, alíquota, Selic, itens). Tela nova salva em frontend/src/screens/AposenteiTelaServicosTrilha.tsx, ainda NÃO ligada: usuário vai enviar modelos da nova estrutura; decisões: substituir lista de serviços do escritório E início do consumidor; caso = cada atendimento aberto (office_cases); protocolo = enviar direto ao órgão (só serviços com integração real); ligar créditos/documentos/vínculos/parecer ao existente. Repasse eSocial: app f8a01a84 (28 chars) ainda 401 na VPS.
- iter305: tela Serviços e Trilha ligada (Início do consumidor logado = meu-caso; escritório aba Serviços -> CasosTrilha -> /trilha). Backend /api/casos/... trilha/avancar/acoes(409 sem canal)/status(404), /api/operacoes/{slug}/consumir-lote (não cobra). Repasse VPS funcionando; token eMensageria é de PRODUÇÃO -> precisa token de produção restrita p/ teste.
- iter306: FGTS aceita certificado A1 (infosimples.certificado, AES-GCM aes-bridge, INFOSIMPLES_CHAVE_CRIPTO pendente); trilha do escritório: IntegraNaTrilha (GET/POST /api/casos/{caso}/servicos/{codigo}/integra) usa procuração e-CAC do cliente do caso (_TRILHA_IC). Etapas Início/Meio/Fim viraram indicador. Falta token eMensageria produção restrita.
- iter307: Selecionar rola até a trilha no celular; mudar de etapa também volta ao indicador.
- iter308: web largo usa toda a largura; trilha sticky com rolagem própria (maxHeight calc(100vh-96px)); DJEN agora sai pelo repasse do eSocial (core/djen._repasse: DJEN_RELAY_URL https ou EMENSAGERIA_RELAY_URL/djen + EMENSAGERIA_RELAY_TOKEN); rota /djen adicionada em scripts/emensageria_relay.py — falta atualizar o arquivo e o nginx na VPS (hoje /djen/saude 403).
- iter310: tempo de contribuição com especial por grau (15/20/25), deficiência (LC 142, art. 70-E) por período e pretendida, projeção com/sem no card e PDF; botão relatório em destaque.
- iter311: deficiência por período com data de início (antes = índice sem deficiência; depois = grau), tipos Professor e Rural, avaliação de regras (idade urbana, rural, híbrida, professor, especial, deficiência por tempo e por idade) com melhor opção, dicas 💡, datas inexistentes -> TP-05, CNIS 'ultima' mm/aaaa.
- iter312: tela Salários de contribuição (/salarios?caso=): mês a mês, lote com reajuste anual/piso mínimo/teto, colar MM/AAAA;valor, soma de vínculos na competência, média por regra (EC103 100%, direito adquirido 80%, PcD 80%, rural SM), acima do teto guardado como digitado + estimativa de restituição, lacunas de vínculo -> salário mínimo com autorização do cliente, desconsiderar vínculo (vale em tempo e salários), PDF. Backend: salarios.py + rotas /api/casos/{id}/salarios*. Correções iter309 do Tempo de contribuição.
- iter313: elegibilidade por regra na tela de Salários (✓/○ + aviso), correções iter310 (restaurar sem documento não apaga, teto pela soma, mínimo não soma sobre salário, desconsiderar segue o período, decimal com ponto, cartões 390px). Limpeza: removidas ~96 rotas e ~90 funções de médicos/laudos, agendamentos antigos, contratação de advogado (reuniões, repasses, diretório), mural/sessões de profissionais, pedido automatizado; telas govbr-account/protocolo/sign. Mantidos: petição/peças, Autentique. Novo: /office-assinaturas (Autentique p/ escritório e contabilidade, 1 crédito fiscal por documento; POST/GET /api/office/assinaturas). Dados apagados no preview; produção: POST /api/admin/limpeza/servicos-retirados {confirmo:'APAGAR SERVIÇOS RETIRADOS'}.
- iter314: preenchimento automático de alíquota (tabela da competência; 11% antes de 2019) e Selic (BCB série 4390 desde 07/1994; mês seguinte ao vencimento até o anterior ao evento + 1%) na Restituição acima do teto, pela Data do evento (novo campo); GET /api/indices/sugestao. Assinatura: confere plano antes de enviar, links por e-mail, papel apoio bloqueado, remover signatário, largura máx.
- iter315: GET /api/creditos/painel (saldo do espaço ativo ou da conta); correção monetária dos salários até a DIB (INPC série 188; IGP-DI 190 de 05/1996 a 01/2004; IPC-r aproximado por INPC até 06/1995), PUT /api/casos/{id}/salarios/dib, média corrigida na tela e no PDF; POST /api/motores/{slug}/sugerir: multa 75% e juros Selic no auto de infração, médias vindas da tela de Salários nos motores com media_atual/media_80; MotorServico preenche sozinho sem sobrescrever o digitado.
- iter316: salários do CNIS do consumidor entram sozinhos (documento cnis, leitura de texto sem IA) + botão Importar do CNIS (POST /api/casos/{id}/salarios/importar-cnis, mantém os manuais); comparativo de regras com valor estimado (EC103 art. 26 60%+2%, especial, PcD tempo 100%/idade 70%+1%, rural SM, direito adquirido 80% maiores sem fator) com piso/teto da DIB e melhor destacada; no PDF também.
- iter317: fator previdenciário com tábuas completas do IBGE 2017-2025 (backend/dados/tabua_ibge.json; tábua do ano X vale a partir de 1º/12 de X+1); comparativo de Salários inclui regras de transição (pontos, idade progressiva, pedágio 50% com fator e 100%, especial/professor) e direito adquirido com fator via simulacao.simular; outros benefícios (auxílio por incapacidade temporária 91% limitado à média dos 12 últimos, auxílio-acidente 50%, pensão 50%+10% por dependente sobre a incapacidade permanente) com qualidade de segurado e carência; dependentes via PUT /salarios/dib.
- iter318: Melhor data do pedido (_sal_melhor_data: 60 meses, maior valor entre regras cumpridas, meses para compensar a espera, primeira data); duração da pensão do cônjuge (art. 77, § 2º, V; nascimento do cônjuge e anos de união via PUT /salarios/dib); regra proporcional EC 20/1998 com tempo até 16/12/1998 (ec98 no _per_resumo -> extra tc98); motores isencao_ir e restituicao_teto ativos (esquema ok); interligação: /motores/{slug}/sugerir preenche nascimento, sexo, tempos (total, 1998, 2019, especial, magistério, rural, PcD), grau, médias e, na restituição acima do teto, as linhas acima do teto vindas dos Salários do caso.
- iter319: carta ao cliente em PDF (POST /api/casos/{id}/salarios/carta-link -> GET /api/salarios/carta/{ticket}), botão sal-carta; isenção de IR lê todos os informes de rendimentos enviados (até 5 anos) e até 2 declarações no autopreenchimento; correções iter318 (restituição: só competências com 2+ vínculos nos últimos 5 anos, com empregador; sugerir só campos vazios; SC-10 cônjuge; série compacta).
- iter320: carta simples (carta_pdf.py, com escape), recomendação de data (agora se a espera leva >120 meses para se pagar; quem não cumpre: primeira data), isenção IR com laudo + 4 informes + 1 declaração, coluna Empregador na restituição, erro do cônjuge junto aos campos.
- iter321: Painel do caso (/painel-caso?caso=, GET /api/casos/{id}/painel: tempo, salários, melhor regra, cumpridas, outros benefícios, pendências e pedido guiado no Meu INSS com serviço e documentos por regra), envio da carta por WhatsApp (wa.me com link de 7 dias) e e-mail real (send_email/Resend) via POST /salarios/carta-enviar; isenção IR: com mais de 4 informes devolve 'escolha' e a tela deixa marcar até 4 (?docs=).
- iter322: checklist de documentos no pedido guiado (enviado/falta por tipo, documentos do consumidor ou da pasta do cliente); tons suaves do logo nos relatórios e na carta (grafite #3A4350/#4A5462, ouro suave #C7A44E/#E2C878, creme #FBF5E3); aba Serviços do escritório agora mostra o catálogo do perfil com busca + escolha do caso, e abre a trilha já no serviço (?servico=); sem caso: botão Abrir um caso no CRM.

## Dez/2026 — Auditoria de recursos ausentes (iter 323–324)
- Criado GET /api/casos/{caso_id}/parecer-hibrido (pendências críticas dos vínculos: datas faltando/invertidas, nenhum vínculo). Trilha "Recurso, Perícia e Parecer" lista os motivos; bloqueio do servidor não pode ser desfeito pelo botão; backend recusa concluir com 409 CS-05.
- Removido código morto: aba Pedidos/calendário de reuniões do admin (agendamentos antigos), seção "Advogado do Plano Jurídico" e link /admin/legal-chat na ficha do cliente, cartões de advogado, chamadas de API inexistentes (vínculos/confirmar-pagamento) na trilha.
- Corrigidos estilos com chaves inexistentes no tema (admin/canais, CampanhasPanel, PromoCodesPanel).
- Topo das telas (dez/2026): tema ganhou header #4A5462 (grafite), onHeader branco e headerAccent #E2C878 (filete dourado de 3px). Aplicado em ScreenHeader, /periodos, /salarios, /painel-caso (agora usam ScreenHeader, voltar seguro), no topo do painel da equipe e nas 4 telas de admin que estavam sem cabeçalho.
- Anexar documentos nas telas (dez/2026): POST /api/casos/{caso}/documentos (consumidor → Meus documentos; escritório → pasta do cliente; CNIS lido na hora). Prévias conferíveis: GET periodos/previa-cnis + POST periodos/incluir-cnis (vínculos marcados + nascimento do CNIS), GET salarios/previa-cnis + importar-cnis. GET dados-documentos preenche campos vazios da trilha. Nada do CNIS é gravado sem confirmação (GET de períodos/salários não semeia mais). Componentes: CnisAnexo (Tempo/Salários), EnviarDoc(caso) no Painel do caso e na trilha.
- Barra inferior do advogado (escritório): Início (Visão geral/Financeiro), Atendimento (CRM/Clientes/Casos/Serviços), Tempo (períodos por caso), Vínculos (ficha do cliente com linha do tempo do CNIS). Contabilidade/empresa sem mudança.
- Planejamento previdenciário (dez/2026): /planejamento?caso= (backend planejamento.py + GET/PUT /casos/{caso}/planejamento, PDF via relatorio-link). Cenários (parar, individual 20%, empregado progressiva, simplificado 11%, MEI 5%, baixa renda 5%): data em que cumpre cada regra, valor estimado (média futura), custo até lá, comparativo e PDF.
- BPC/LOAS por caso (dez/2026): /bpc?caso= (backend bpc_caso.py + GET/PUT /casos/{caso}/bpc, PDF). Avalia idade 65+/deficiência (longo prazo + laudos), renda por pessoa (1/4 SM; até 1/2 SM com gastos de saúde fora do SUS, art. 20-B), CadÚnico (≤24 meses), gastos, moradia → relatório social e documentos. Consumidor reaproveita a família de /familia.
- Atalhos: trilha, Painel do caso, aba Tempo do advogado, serviço bpc-loas e simulacao-aposentadoria do consumidor.
- Catálogo unificado (dez/2026): src/catalogoUnificado.ts — EQUIVALENTE (slug antigo de cada perfil → serviço da trilha) e ATALHOS (sem correspondente: Planejamento, BPC, triagem, auxílio-acidente, pedidos, planejamento do sócio, contribuições em atraso, peças judiciais, folha/eSocial/fiscalização) em 3 famílias novas. Aba Serviços do espaço (CasosTrilha) agrupa por família, começa recolhida, títulos em destaque; busca abre as famílias. Atalhos abrem /espaco-servico/[slug] (ou /planejamento, /bpc) com o caso.
- Campos de valor (BPC/Planejamento) aceitam vírgula ou ponto decimal; relatório social sem "Moradia" vazia.
- Home do consumidor logado (AposenteiTelaServicosTrilha): famílias começam recolhidas, títulos 22px, testIDs familia-<id>, famílias extras do catalogoUnificado por perfil (fora do espaço, atalhos profissionais abrem /previa/<slug>). Busca de atalhos ignora acentos. Vitrine com objetivos iguais ao "ato" do catálogo.
- BPC com documentos (dez/2026): avaliação devolve documentos [{kind,titulo,enviado}] (rg_cpf, residencia, cadunico, renda, laudos se PcD, receitas se gastos); tela BPC anexa cada um (EnviarDoc caso) e marca ✓. Ficha do escritório ganhou tipos opcionais cadunico, renda, receitas.
- Planejamento: PUT/DELETE /casos/{caso}/planejamento/alvo (regra escolhida + e-mail do cliente); laço _plan_alertas_loop (6h) avisa 3 meses antes: notificação no app a quem marcou + e-mail ao cliente, uma vez. POST /planejamento/carta-enviar (whatsapp link / e-mail real) com resumo do melhor cenário e PDF de 7 dias.
- Navegação (dez/2026): todos os perfis começam na página inicial ((tabs)/index; profissional vê "Painel do escritório/contabilidade/empresa"); aba "Escritório" ((tabs)/espaco → /escritorio) só para perfis profissionais. Barra inferior do espaço virou menu rápido deslizante com todas as áreas (App, Início, Clientes, Serviços, CRM, Casos, Tempo, Vínculos, Financeiro/Fiscal, Equipe, Conta).
- Serviços do espaço começam pelo cliente (CasosTrilha): 1) consultar ou cadastrar cliente, 2) escolher serviço (famílias), 3) trilha no caso aberto do cliente ou caso novo criado automaticamente. Trilha termina com "Sequência do pedido" em cartões (Tempo, Salários, Painel); Planejamento e BPC ficam só no catálogo de serviços.
- Topo: azul-marinho #1B2A44 com filete amarelo #F2C230; em telas largas o título mostra APOSENT+EI! (amarelo).
- Trilha: botões de etapa dizem só 'Avançar' (sem nome da etapa).
- Apoio: consulta/cadastra clientes, vê serviços sem resultados; Ficha do cliente (GET /api/office/clients/{cid}/resumo): casos, serviços em andamento, documentos, cartas enviadas (e-mail e WhatsApp).
- Clientes: editar, duplicar (cadastro+documentos), apagar → lixeira 30 dias com restaurar (apoio não apaga); links públicos de cliente na lixeira deixam de abrir.
- Microfone: texto sem 'médico'. DJEN só para advogado/proprietário de escritório (_so_advogado em todas /office/djen*). Coleta real bloqueada: DJEN só responde a IP brasileiro. Ajustes de toque ≥44px e textos cortados.
- DJEN: proxy DJEN_PROXY_URL opcional; repasse VPS via /em/djen (script atualizado, precisa subir na VPS); celular como reserva. Android: digital só Google Play (MODO google), serviços da equipe via Asaas (compraEquipe). PaginaCard chave grande.
- DJEN: mensagens internas (proxy/IP/celular diário) removidas da tela; só aviso neutro para tocar em Buscar agora. Botão: servidor primeiro, celular como reserva. Prazo idempotente.
- DJEN_RELAY_URL = endpoint completo /djen/api/v1/comunicacao (token fallback EMENSAGERIA_RELAY_TOKEN). Repasse VPS responde /djen/saude 200, mas consulta retorna 308 do CNJ: relay v2 (follow_redirects) precisa ser instalado na VPS.
- Aviso 3 dias: _djen_aviso_3dias (e-mail + aviso no app, uma vez, campo aviso3d_em). Relay v3: UA não-navegador (CNJ redirecionava p/ HTML PJe com Mozilla).
- DJEN resumo do dia (DjenResumo, novas_hoje) e prazo no calendário do celular (expo-calendar/legacy, agenda.ts).
- DJEN: vínculo publicação→cliente/caso por dígitos do processo (_djen_vinculos); clique automático diário (buscaAutomaticaDoDia, chave aposentei_djen_auto_dia, 1 tentativa/dia).
- Trilha com 7 etapas tocáveis (Início/Meio/Fim/Tempo/Salários/Painel/Planejamento) embutidas (VistaEtapa); PainelCasoConteudo em src/components/PainelCaso.tsx; escritório web ≥1024 menu à esquerda (BarraInferior lateral); número do processo no caso (PUT /office/cases/{id}/processo, ProcessoCaso).
- Trilha: balões com lâmpada de orientação (AJUDA_CAMPO), opções por toque (OPCOES_CAMPO), autopreenchimento recolhido com 1 anexo por documento (AutoPreenchimento). Catálogo: tabela única por área sem repetir, compatíveis com o perfil no topo (selo 'Para o seu perfil'), sem seletor de perfil.
- Trilha sem 'Meio/Fim': etapas = Início, Tempo, Salários, Dados complementares/Dados da empresa, Resumo do caso, [Cenários], <nome do serviço> (etapasDoServico).
- Leitura de documentos por IA: 1º chave Gemini própria (app_settings gemini_own), 2º chave Emergent (_analyze_image_ai/_ler_gemini_proprio e leitura de PDF com texto).
- Acesso: todos os perfis acessam todos os serviços (_FUNCAO_TRAVA vazio; TR-01/TR-02 viram pode=true). Única trava pontual: peça/ação/parecer sem advogado nem OAB → relatório simplificado (_relatorio_simplificado, PecaGuiada mostra cartão).
- Dez/2026 (iter351): relatório simplificado salvo em db.relatorios_simplificados (GET /api/office/cases/{id}/relatorio-simplificado?slug=), sem questionário, textos próprios, sem guia de petição; texto limpo de markdown.
- Dez/2026 (iter352): menu lateral web (MenuLateral) com Serviços/Clientes/CRM/Calendário/Calculadoras para todos os perfis (/escritorio?aba=); serviços 50/50; relatórios simplificados com histórico, PDF com marca própria, envio ao cliente (resumo + link /api/r/{rel_id}/pdf?t=, 30 dias), ficha do cliente; trilha recurso-pericia-e-parecer gera relatório simplificado sem OAB.
- Dez/2026 (iter353): consumidor saiu da apresentação (perfil-inicial sem consumidor; contas consumidor → escolher perfil); perfil 'cliente' = acesso simples (ClienteInicio: documentos + andamento via transferências); Início com EscolhaInicio (Estou começando → /comecar guiado; Ir ao Escritório, opção 'ir direto' em Conta); trilha: botão Acesso rápido virou Ir ao Escritório; escritório: faixa Acesso rápido (últimas 5 funções, AsyncStorage acesso_rapido), Adicionais (/adicionais: créditos + planos) nos menus; lâmpada DocLampada (src/utils/docGuia.ts) nos documentos pedidos; logo do escritório no e-mail do relatório; menu da esquerda na tela de criar espaço.
- Dez/2026 (iter354): login de todos vai a /(tabs) (escolha Estou começando/Ir ao Escritório); 'ir direto' por usuário (chave ir_direto_escritorio:<user_id>); MenuLateral usa router.navigate quando falta navigation; /trilha?perfil=contabil → Contador.
- Dez/2026 (iter355): convite do cliente (POST /api/office/clients/{cid}/convite → e-mail + link /convite-cliente/{token}; aceitar cria transferência vinculada documentos+relatório e perfil cliente); tour da 1ª vez no escritório (TourEscritorio, chave tour_escritorio:<uid>, /escritorio?tour=1); lâmpada em Documentos do cliente; barra do celular com 'App' e 'Adicionais' no início.
- Dez/2026 (iter356): pedido de documentos ao cliente (GET/PUT /api/office/clients/{cid}/pedido-docs, aviso via _notify); painel do cliente GET /api/app/cliente/painel (pedidos, andamento das trilhas por etapa amigável, novidades); tour rola a barra e destaca Adicionais.
- Dez/2026 Fase 1 (iter357): escritório único para todos os perfis (AREAS_TODOS); serviços em carrossel por tipo (prev/cont/adm, TIPO_FAMILIA em CasosTrilha; Ler CNIS e PPP, assinatura digital, guia empresa, caso por código viraram serviços); toque no serviço sem cliente guarda e abre após escolher o cliente; menu lateral com Serviços previdenciários/contábeis/administrativos (?aba=Serviços&tipo=); tour só no acesso guiado (?tour=1); Adicionais no fim com destaque; CreditosPill; sem quiz; sem Protocolo de pontos; Fiscal um serviço por vez (FISCAL_SERVICOS); fonte menor (theme fontSize por plataforma).
- Dez/2026 (iter358): espaço criado sozinho com a conta (escritorio load → POST /offices com nome do usuário); NF-e 'Preencher igual à última' (AsyncStorage nfe_ultima); Integra Contador liberado para todos e lista os serviços (ic-servicos-lista); Fiscal com descrição do que tem dentro; serviço pendente sobrevive ao cadastro de cliente novo; rotina do escritório em Administrativos.
- iter358 fixes: nfe_ultima por usuário+CNPJ; POST /offices devolve espaço recém-criado (60s) em pedido repetido; lista do Integra Contador recolhida.
- Dez/2026 Fases 2/3 (iter359): aba Casos = CasosCliente (cliente → casos → cálculo, média/RMI, edição manual /trilha, relatório /painel-caso, pareceres/peças, painel; integridade só para apoio); Tempo de contribuição com cliente→caso, ResumoTempo (regra indicada, pendências, prévia RMI via /casos/{id}/painel), autopreenchimento embaixo, dicas recolhidas (ui/Dica), idade exata (anos, meses, dias, falta e data que atinge); 'Vínculos' virou 'Média e rendimentos' (SalariosContribuicao). Adicionais: GET /api/office/adicionais + AdicionaisLista (ia, folha, peça, marca própria, usuário extra, compra isolada); folha e peça liberadas para todos os perfis (peça avisa que exige OAB).
- iter359 fixes: idade com relativedelta; prévia RMI usa projeção 'primeira' quando nenhuma regra cumprida; msg limpa ao ir de Casos para Tempo.
- Dez/2026 Fases 4/5/6 (iter360): calendário 24h com tipos (tarefa, audiência, reunião, atendimento, prazo, perícia, outro) e 'com quem' (cliente ativo, escolher, cadastrar novo, só o nome → pessoa_nome); faixa 'Cliente: X · Trocar' (cliAtivo) nas abas Casos/Tempo/Média/Calendário/Serviços; serviços novos (peças adm/judicial prev e fiscal, recursos adm/judicial, parecer exigência/MOB, orientação perícia, análise documental com objetivo → relatório) em espacos.SERVICOS + pecas.SLUG_TIPO + CasosTrilha PROPRIOS; juridicos novos em SERVICOS_JURIDICOS; Financeiro Asaas do escritório (PUT/DELETE /api/office/financeiro/asaas, GET /api/office/financeiro, chave cifrada AESGCM derivada de JWT_SECRET); Equipe 'Adicionar usuário' com perfis prontos (ROLE_DESC); Guia do DAS (CrmAutomacoes) dentro do Fiscal > Notas e guias e Integra.
- Dez/2026 (iter361): CRM 'trabalho' com 11 etapas administrativas e judiciais (prep_adm … recursos), rótulos por perfil; etapas antigas mapeadas em _CRM_ANTIGAS; Financeiro no menu lateral; fixes iter360 (agenda com key do cliente ativo, Serviços usa cliente ativo, nome no modo 'novo', DAS some sem plano CRM, layout dos cartões).
- iter361 fixes: rótulos empresa servico/comercio nas novas chaves; rótulos contábeis mais curtos; chips do CRM encolhem; Serviços acompanha troca de cliente; migração única das etapas antigas (office_clients/office_crm_contatos).

## Dez/2026 – iter362: Tempo de contribuição refeito
- Ações da tabela abrem em janela (modal); sem "Todos" no cliente; um só seletor de deficiência (Dados do segurado).
- Tabela + ações + cartões Tempo/Carência/Idade num único painel; seção Resultados abaixo (regra indicada, regras, relatório). Removidos atalhos Planejamento/BPC/Painel.
- Autopreenchimento recolhido (AutoDocsTempo): CNIS, PPP, LTCAT, DTS, DTC, CTC, CTPS, laudo, com lâmpada e vários arquivos; leitura aplica no tempo (especial divide vínculo; certidões/CTPS incluem; laudo marca deficiência).
- Sincronização automática (_tempo_sync): CNIS e documentos lidos em qualquer lugar entram em períodos e salários, uma vez por arquivo.
- Endpoints: GET /api/casos/{id}/tempo-docs, POST /api/casos/{id}/tempo-docs/{doc_id}/ler.

## Dez/2026 – iter363-365
- Histórico das mudanças por documento com Desfazer (POST /api/casos/{id}/periodos/historico/{hid}/desfazer; 409 TH-03 se mudança mais nova depende).
- Média e rendimentos usa os mesmos espaços de documentos (AutoDocsTempo).
- Página inicial usa o mesmo catálogo da aba Serviços (CatalogoServicos compartilhado).
- Aposentadoria por incapacidade permanente: regra no Tempo (_regra_invalidez: laudo total/permanente, carência 12 antes da DII salvo acidente/doença grave, qualidade de segurado com graça 12/24/36), valor na Média (60%+2% ou 100% acidente; +25% ajuda de terceiro, art. 45), card de incapacidade (PUT /api/casos/{id}/periodos/incapacidade) e leitura do laudo preenchendo DII e marcações.
- iter366: auxílio-doença como regra no Tempo (mesma DII/laudo), invalidez e auxílio calculados só até a DII, card próprio do adicional de 25%, PDF da invalidez (POST /api/casos/{id}/invalidez/relatorio-link), regras do Tempo e valores da Média entram no relatório simplificado (_regras_caso_txt).
- Pendente: auxílio-acidente ainda só como valor em Média (outros), sem regra no Tempo.
- iter367: regra do auxílio-acidente no Tempo (sequela, categoria, data do acidente, qualidade; laudo preenche), regras do caso no parecer/peças com OAB, nome+CPF (mascarado) no PDF da invalidez, Cancelar serviço pendente.
- iter368-369: Início em seções (pendências hoje/amanhã via GET /api/office/pendencias, resumo + PDF do panorama POST /api/office/panorama/relatorio-link, atualizações, funil CRM, plano); Casos dentro de Clientes; nova ordem do menu; sem "Início do app"; perícia/prorrogação no calendário (_pericia_agenda); auxílio-acidente 50% até a data do acidente; aviso e rolagem quando falta cliente em Serviços.
- iter370-371: guia "Estou começando" em etapas (GuiaEtapas + src/utils/guia.ts, avança sozinho), menu lateral do app na ordem do escritório, excluir caso (DELETE /api/office/cases/{id}, soft delete), aba Publicações (DJEN) só para escritório/advogado, serviços das integrações no catálogo (Contábeis/Administrativos), pacote web gerado com scripts/build_web.sh (backend/webapp) — RODAR após mudanças no frontend antes de publicar.
- iter372: e-mail ao cliente 2 dias antes da perícia (_pericia_aviso_2dias), prazos dos 7 dias com urgência no Início, escolha da regra no Tempo (PUT /api/casos/{id}/periodos/regra), aviso de crédito na leitura, web 80% (CSS injetado em app/_layout.tsx; +html.tsx não vale em output single).
- PENDENTE (pedido do usuário): catálogo completo do Integra Contador e demais integrações (um cartão por serviço, com busca); tour por perfil (contábil e empresa); redesenho da tabela de Média e rendimentos; média adaptada ao benefício escolhido; pensão por morte com média do instituidor; glossário nas lâmpadas (RMI, DIP, DII...); envio de documentos individualizado em todas as telas de serviço com preenchimento em lote opcional; fontes menores nas partes informativas; regras de transição/direito adquirido na lista do Tempo.

## Dez/2026 — iter373/374
- Catálogo das integrações (GET /api/office/integracoes/catalogo): Integra Contador (117), ACBr (217), Infosimples (3), eMensageria (22), um cartão por serviço com busca e grupos (CatalogoIntegracoes.tsx) em Serviços > Contábeis e na aba Fiscal.
- Média e rendimentos redesenhada: faixa de totais, tabela por ano (recolhível) com Salário/Corrigido/Na média, linha de total; no celular, linhas compactas.
- Pensão por morte com instituidor: PUT /api/casos/{id}/periodos/pensao; média e tempo só até o óbito; aposentado usa o valor recebido; acidente de trabalho 100%.
- Melhor regra = maior RMI entre as cumpridas na DER (_per_resumo_rmi); regra escolhida no Tempo ajusta a regra da Média.
- EtapasCalculo liga Tempo e Média (resultado final só com os dois preenchidos).
- Glossário (src/utils/glossario.ts) nas lâmpadas via Dica termos=[...].

## Dez/2026 — iter375/376
- Cartão do catálogo abre o serviço exato (src/utils/servicoAlvo.ts: definirAlvo/tomarAlvo) em ACBr, Integra Contador, eSocial e FGTS; GradeAcoes abre o grupo do serviço escolhido.
- Tour por perfil (TourEscritorio kind): advocacia (atual), contabilidade (DAS pelo Integra Contador), empresa (NFS-e).
- Pensão: dependentes um a um (PensaoIn.dependentes), direito por classe (art. 16) e 21 anos, rateio igual, duração por dependente; PDF POST /api/casos/{id}/pensao/relatorio-link.

## Dez/2026 — iter377
- Pensão: leitura da certidão de óbito (POST /api/casos/{id}/pensao/obito/{doc_id}/ler, 1 crédito, preenche só o vazio); pedido no Meu INSS com passos, prazo 90/180 dias e documentos por dependente (GET /pensao/pedido); carta por e-mail (POST /pensao/enviar, link do PDF 30 dias, marca do escritório) e WhatsApp (POST /pensao/whatsapp). Componente PensaoExtras.tsx. Novos espaços na pasta do cliente: certidao_obito, certidoes_familia, uniao_estavel, dependencia.

## Dez/2026 — iter378
- Pensão: lembrete no Calendário do fim dos 90 dias (e 180 com filho menor de 16) — _pensao_agenda; e-mail ao responsável 7 e 2 dias antes (_pensao_aviso_prazo no loop). Lembrete apagado pelo usuário não volta na mesma data.
- Documentos por pessoa: dependentes com id estável (did), itens do pedido com alvo inst:/dep-<did>:, POST /pensao/pedido/marcar.
- Certidão de nascimento: POST /pensao/nascimento/{doc}/ler {pessoa} preenche o nascimento (1 crédito, cache).

## Dez/2026 — iter379–381
- Contador de créditos (ContadorCreditos.tsx) em Serviços e Fiscal; /office/uso devolve usados_total, restam, por_servico, custos; selo de crédito em cada cartão de serviço.
- Menu por perfil: advocacia e contabilidade com "Administrador" (CRM, Financeiro, Equipe, Publicações); contabilidade sem Tempo/Média; empresa igual. Peças repetidas (acao-justica, peca-judicial-recurso) fora do previdenciário.
- Início: atalhos por perfil, gráfico de 6 meses. Empresa: EmpresasGrupo (sede/filiais/grupo, empresa ativa, visão somada) — /api/office/empresas*, Financeiro filtrado pela empresa ativa (gestao_lanc.eid).

## Dez/2026 — iter382
- Menu Empresa = Contabilidade (sem Tempo/Média, com Administrador).
- Conciliação bancária por empresa ativa (gestao_extrato.eid; chave com eid nas filiais).
- Fiscal por empresa ativa: _empresa_ativa_info/_nf_cnpj_q filtram emitentes, notas, acbr/status; NF-16 (CNPJ de outra empresa), NF-17 (cadastro com CNPJ diferente da ativa).
- Aviso 20% de créditos por e-mail (_aviso_creditos_once no loop horário; 1x/mês; lembretes_enviados cred20:*).
- Lâmpadas de crédito: glossário "Crédito" e "Leitura de documento"; CNIS PDF do Meu INSS lido pelo motor não cobra (_LEU_MOTOR, também no cache).
- Rótulo "Sem crédito" → "Uso livre".

## Dez/2026 — iter383
- Botão de serviços com CNIS: "Usar N crédito · análise com IA" + lâmpada recolhida "O que o crédito paga?" (só quando cobra).
- Relatório mensal do grupo (PDF): POST /api/office/empresas/relatorio-link → GET /api/office-grupo/pdf/{ticket} (notas, faturado, recebido, pago, a receber, a pagar por empresa + total). Botão em EmpresasGrupo (abrirRelatorio).
- Visual: cartões/tabelas/lâmpadas com borda e leve sombra; cabeçalhos de seção com divisória.

## Dez/2026 — iter384
- Menus v2: Advocacia (Início, Clientes, Acompanhamento, Serviços, Peças e análises, Tempo, Média, Fiscal, Calendário, CRM, Relatórios, Administrador[Fluxo de caixa e gestão, Equipe, Publicações], Conta); Contabilidade (sem Tempo/Média/Peças); Empresa (sem Acompanhamento). Adicionais em dourado.
- Início: "Escolher cliente" e "Relatórios do escritório" (RelatoriosEscritorio). Cliente/caso guardados (AsyncStorage office_cliente_caso) e usados nos serviços.
- Acompanhamento: GET /api/office/clients/{cid}/linha-do-tempo. Relatórios: GET /api/office/clients/{cid}/relatorios.
- Rascunho dos formulários (MotorServico): GET/PUT /api/office/cases/{case_id}/rascunhos/{slug} (form_rascunhos).
- DJEN por nome para contabil/empresa: POST /api/office/djen/nomes (uf "NM"); core/djen.coletar_nome (nomeParte).
- Tour do escritório v2 (chave tour_escritorio:v2) e "Estou começando" atualizados ao menu novo.
- Resumo "O que falta fazer" no Acompanhamento: GET /api/office/clients/{cid}/a-fazer (prazos atrasados/7 dias, publicações sem prazo, serviços parados, documentos ilegíveis/sem leitura, CNIS com pendência, caso sem serviço, cadastro incompleto) — ResumoAFazer.tsx.

## Dez/2026 — iter385 (cobrança v13)
- Planos à venda: Básico, Intermediário, Pró (Volume e pessoa física = legado; Volume renova como Pró).
- Adicionais: usuário extra e White Label. Folha, peças e conversa com IA incluídas em todos os planos (IA: 1 crédito por pergunta, "ia-conversa").
- Créditos avulsos: R$ 5,00; pacotes 5/10/20/50(-3%)/100(-5%)/500(-7%)/1000(-10%); valem 12 meses (credit_grants tipo pacote); debitar_extra usa usos_extras antigos e depois pacotes; devolver_uso em falha.
- Regra única: motor = uso livre; IA ou serviço externo = crédito.

## Dez/2026 — iter386/387
- Extrato de créditos: GET /api/office/creditos/extrato; página /creditos-extrato (links em Adicionais e no contador).
- Usuário extra na Equipe (UsuarioExtra.tsx): POST /office/billing/orders {assentos_extra:n}; exige plano ativo (AD-02).
- WhatsApp: Z-API removida. core/zap.py fala com o servidor próprio (ZAP_API_URL base /api/zap, ZAP_API_KEY; opcional ZAP_WEBHOOK_TARGET, ZAP_EQUIPE_INSTANCIA). Instância do espaço t-<office_id>; webhook /api/whatsapp/entrada/{oid}/{segredo} (Evolution MESSAGES_UPSERT/CONNECTION_UPDATE).
- Integração: CRM (caixa, disparos, PDFs por link /api/wa-pdf/{t}), Calendário (lembrete ao cliente na véspera, _agenda_wa_clientes_once), pedidos de documentos e cartas saem direto pelo WhatsApp conectado (_wa_mandar); sem conexão, link wa.me.
- Menu: item WhatsApp (CrmWhatsApp) em todos os perfis, no menu do escritório e no menu lateral. core/zap tolera valor salvo com 'NOME = ' e sem https.
- Resposta automática do WhatsApp: GET/PUT /api/office/whatsapp/auto (offices.wa_auto); _wa_auto no webhook (palavra-chave 1x/h, fora do horário 1x a cada intervalo_h, boas-vindas no 1º contato; {nome} {escritorio} {horario} {link_documentos} {link}). Tela WaAutoResposta no WhatsApp. Servidor ZAP (www.aposenteiapp.com.br/api/zap) responde 404 'no backend for this host' — depende do usuário.
- ZAP: base agora <host>/zap (aceita valor salvo com /api/zap); instância da equipe 'aposentei' (estado open); webhook sempre para o próprio backend (PUBLIC_BASE). QR do espaço testado: PUT /office/whatsapp → QR; DELETE → logout. Fixes iter wa: docs_kinds padrão rg_cpf/residencia validados, link_extra só https, palavra inteira, auto.<tipo> só após envio, boas-vindas vazia 422, msgErro e Switch salva sozinho.
- Modelos de mensagem WhatsApp: categorias documentos/prazos/cobrancas/geral em /office/crm/respostas (campo categoria, padrao por perfil, até 40), editáveis pelo dono; chips por categoria na conversa e no Disparo; {data}/{valor}/{link}/{documento} viram [..] e o envio é bloqueado (422) enquanto houver colchete.
- Cobrança preenchida: GET /office/crm/respostas?client_id= devolve "conta" (próxima conta a receber em aberto: vencida mais antiga ou a mais próxima) e os modelos de cobrança preenchem {valor}/{data}; no Disparo, {valor}/{data} saem por pessoa (quem não tem conta em aberto fica de fora: sem_conta).
- Robô WhatsApp (menu fixo): core/wabot.py + GET/PUT /office/whatsapp/bot, POST /office/whatsapp/conversas/{phone}/robo. "Passar para a equipe" cria cliente no CRM (etapa/área da opção), nota, tarefa "Responder no WhatsApp", fila=True; robô calado por pausa_h após equipe responder. UI: WaRobo.tsx.
- Cumprimento de sentença (advocacia): core/cumprimento.py (motor livre: Manual JF/EC 113/Lei 14.905/CPC 523/534, Súmula 111) + /office/cumprimentos (POST novo, GET lista/detalhe, POST {id}/documentos (IA, 1 crédito, servico "cumprimento-sentenca" em cobranca.custo), POST {id}/calcular, GET {id}/pdf). Tela app/cumprimento-sentenca.tsx, card no Catálogo (PROPRIOS).
- Conta Digital (Asaas BaaS, dez/2026): subconta por espaço aberta pela conta-pai da plataforma (ASAAS_API_KEY, produção). Rotas /api/office/conta-digital (GET ?atualizar=true, POST abrir PF/PJ só dono, POST /pix-chave, POST /cobrancas com split % (app_settings key "baas": taxa_pct padrão 2, wallet_mestre via GET /wallets), POST /transferencias/previa + /transferencias (só dono, código de 5 min, uso único), GET /extrato) e webhook POST /api/baas/webhooks (header asaas-access-token = ASAAS_WEBHOOK_TOKEN, idempotente por event id). Chave da subconta cifrada (AES-GCM, _fin_aes, aad "baas:<office>"). Tela app/conta-digital.tsx + components/conta/*. Menu lateral "Conta Digital". NUNCA abrir subconta real em teste (produção).
- iter389 fixes: botão Conta Digital em Gestão (celular), trava CRIANDO >5min liberada e sem 500, validação local da abertura, CNPJ com DV, webhook JSON inválido 400 e evento gravado só após processar, um botão por pendência com link.
- Taxa Conta Digital editável: GET/PUT /api/admin/baas (taxa_pct 0-20, app_settings key baas); card TaxaContaDigital em Admin > Integrações (Asaas).
- Cobrança no Financeiro: POST /office/gestao/lancamentos/{lid}/cobrar {forma, cpfCnpj?} (usa CPF/CNPJ do cliente; vencida -> amanhã; 1 cobrança ativa por conta, CD-19). Webhook /api/baas/webhooks baixa a conta (pago_em=paymentDate, baixa="conta_digital"). UI CobrarLanc.tsx no GestaoCard.
- Petição de cumprimento: GET /office/cumprimentos/{id}/peticao (DOCX, arts. 534/535 ou 523, com anexo da memória mês a mês); botão cs-peticao.
- iter390 fixes: nome do pagador no CobrarLanc, compartilhar() no web, cobrança cancelada libera nova, taxa vazia recusada, webhook só mexe na cobrança atual (cobranca.asaas_id), baixa manual/exclusão cancela cobrança aberta no Asaas (DELETE /payments), Desfazer limpa baixa, conta checada antes do nome.
- Lembrete de pagamento (dez/2026): _baas_lembretes no _reminder_loop (a partir das 9h, TZ): cobranças COBRANCA PENDING que vencem amanhã, com client_id e WhatsApp do escritório → envia Pix copia e cola / linha + PDF / link; lembrete_em atômico, lembrete_status enviado|falhou|sem_whatsapp. Transação guarda copia_cola, linha, pdf, pago_em.
- Admin: GET /admin/baas/taxas (por mês e escritório), GET /admin/resumo (KPIs), GET /admin/escritorios?q=&teste=, GET /admin/escritorios/{oid} (ficha), POST /admin/escritorios/{oid}/creditos (cortesia avulso 12 meses com motivo), POST /admin/escritorios/{oid}/ativo (suspender: office_ctx recusa ES-01 para não-admin). Telas: aba Resumo (abertura), Clientes > Espaços (ficha), /admin/conta-digital (taxas + ajuste); menu agrupado Resumo/Atendimento/Clientes/Serviços/Financeiro/Configurações.
- iter391 fixes: cortesia = pacote valor 0 (12 meses); suspensão usa offices.suspenso (ES-09), não 'active'; KPIs excluem espaços TEST por nome (_ids_teste), créditos vendidos = pacote pago; taxa sobre valor líquido (netValue) quando houver; lembrete só 9h–20h; confirmação + motivo próprio para suspender; papéis com nome.

## Dez/2026 — Acertos da Conta Digital (Asaas BaaS)
- Conferência diária 6h Asaas x app x Financeiro (`_baas_conciliar_conta`): marca pagamentos sem aviso, baixa conta a receber, importa cobrança feita fora do app, aponta "pago só no app" e baixa sem pagamento; confere split da plataforma (taxa_ausente/cancelada/diferente → aviso à equipe).
- Fechamento mensal (dia 1, 7h) por /financialTransactions + PDF (`/office/conta-digital/fechamentos/{mes}`, pdf-link).
- Saque automático Pix (diário/semanal/mensal, valor a manter, mínimo), ligado com prévia + código; 1 por dia (trava saque.ultimo_dia), 10h–17h.
- Admin `/admin/baas/contas` (status, pendências, saldo com cache 10 min, bloqueio, divergências), bloqueio/desbloqueio com motivo (423 CD-20), `/admin/baas/conciliacoes`, conciliar todas.
- Telas: aba "Acertos" em /conta-digital (só dono); cartão "Contas Digitais" em /admin/conta-digital.
- Testes: tests/sim_baas_acertos.py (Asaas simulado) e tests/test_baas_acertos.py (rodar com -n 0 após ui_setup_iter336_apoio.py setup).
- Situação: chave Asaas de PRODUÇÃO aprovada; webhook ativo; 0 subcontas abertas ainda.
- Painel de saques automáticos (equipe): GET /api/admin/baas/saques?mes=YYYY-MM (coleção baas_saques: enviado/falhou/sem_saldo; situação final do Asaas via baas_transacoes); cartão 'Saques automáticos' em /admin/conta-digital.
