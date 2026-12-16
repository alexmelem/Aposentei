#====================================================================================================
# START - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

# THIS SECTION CONTAINS CRITICAL TESTING INSTRUCTIONS FOR BOTH AGENTS
# BOTH MAIN_AGENT AND TESTING_AGENT MUST PRESERVE THIS ENTIRE BLOCK

# Communication Protocol:
# If the `testing_agent` is available, main agent should delegate all testing tasks to it.
#
# You have access to a file called `test_result.md`. This file contains the complete testing state
# and history, and is the primary means of communication between main and the testing agent.
#
# Main and testing agents must follow this exact format to maintain testing data. 
# The testing data must be entered in yaml format Below is the data structure:
# 
## user_problem_statement: {problem_statement}
## backend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.py"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## frontend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.js"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## metadata:
##   created_by: "main_agent"
##   version: "1.0"
##   test_sequence: 0
##   run_ui: false
##
## test_plan:
##   current_focus:
##     - "Task name 1"
##     - "Task name 2"
##   stuck_tasks:
##     - "Task name with persistent issues"
##   test_all: false
##   test_priority: "high_first"  # or "sequential" or "stuck_first"
##
## agent_communication:
##     -agent: "main"  # or "testing" or "user"
##     -message: "Communication message between agents"

# Protocol Guidelines for Main agent
#
# 1. Update Test Result File Before Testing:
#    - Main agent must always update the `test_result.md` file before calling the testing agent
#    - Add implementation details to the status_history
#    - Set `needs_retesting` to true for tasks that need testing
#    - Update the `test_plan` section to guide testing priorities
#    - Add a message to `agent_communication` explaining what you've done
#
# 2. Incorporate User Feedback:
#    - When a user provides feedback that something is or isn't working, add this information to the relevant task's status_history
#    - Update the working status based on user feedback
#    - If a user reports an issue with a task that was marked as working, increment the stuck_count
#    - Whenever user reports issue in the app, if we have testing agent and task_result.md file so find the appropriate task for that and append in status_history of that task to contain the user concern and problem as well 
#
# 3. Track Stuck Tasks:
#    - Monitor which tasks have high stuck_count values or where you are fixing same issue again and again, analyze that when you read task_result.md
#    - For persistent issues, use websearch tool to find solutions
#    - Pay special attention to tasks in the stuck_tasks list
#    - When you fix an issue with a stuck task, don't reset the stuck_count until the testing agent confirms it's working
#
# 4. Provide Context to Testing Agent:
#    - When calling the testing agent, provide clear instructions about:
#      - Which tasks need testing (reference the test_plan)
#      - Any authentication details or configuration needed
#      - Specific test scenarios to focus on
#      - Any known issues or edge cases to verify
#
# 5. Call the testing agent with specific instructions referring to test_result.md
#
# IMPORTANT: Main agent must ALWAYS update test_result.md BEFORE calling the testing agent, as it relies on this file to understand what to test next.

#====================================================================================================
# END - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================



#====================================================================================================
# Testing Data - Main Agent and testing sub agent both should log testing data below this section
#====================================================================================================
## Iteration 91 (main agent) — cadastro de profissionais, termos, consentimento, mural sem telefone, honorários, dossiê de compliance
- POST /api/auth/signup-pro (advogado/médico entram com approved=False; só aparecem no diretório/mural após /api/admin/pros/{kind}/{id}/aprovar)
- GET/POST /api/consent/pro (texto + selfie conferida por IA; POST /api/mural exige consentimento -> 428)
- /api/termos, /api/termo-profissional sem venda de planos; cláusula de contratação eletrônica e título executivo
- Mural/diretório: sem número de telefone; botões WhatsApp (system_whatsapp_url, contact.whatsapp_url)
- Advogado: fee_mode adiantado|resultado + fee_value em PUT /api/pro/settings; GET /api/pro/fee-suggestion só para advogado; diretório mostra fee_mode/fee_value, nunca a sugestão
- GET /api/admin/compliance.pdf (admin) — dossiê gerado por scripts/compliance_pdf.py

## Iteration 92 (main agent) — correções iter91 + dossiê v7
- Corrigidos: recusar sai da fila (rejected_at), aviso "em análise" (/api/pro/status), clientes do mural como Ativos, consent upsert + 503 armazenamento, honorário adiantado R$0 recusado, checkbox no ConsentPro, textos de plano (quiz/help/home)
- Chatbot /api/support/chat com Gemini 3 Flash (prefer), marcas [INTERESSE]/[MODALIDADE] -> message.interest/mode e users.pro_interest
- Piso OAB por UF (config oab_floor_by_uf), _pro_min
- Agenda privada B2B: POST/GET /api/pro/sessions, cancel, webhook -> pago, ledger_uc, pro_payouts (sem carteira), GET /api/sessao/{token}, GET /api/pro/ledger; motor _uc_calc
- Mural: uf + optin_contato obrigatório
- Procuração: POST /api/lawyer/logo, POST /api/lawyer/clients/{id}/procuracao, GET /api/procuracoes, GET /api/procuracoes/{id}/pdf, POST /api/procuracoes/{id}/assinada (pyhanko gov.br)
- Pedido automatizado: GET/POST /api/protocolo, admin /api/admin/protocolo/{uid}/credenciais e /concedido; tarefa protocolo_srv
- Termos v7; dossiê /api/dossie/{DOSSIE_LINK_TOKEN}/compliance_aposentei_v7.pdf

## Iteration 93 (main agent)
- Lembretes 3d/24h/1h (_session_reminders_once) para pro_sessions pagas (e-mail + WhatsApp; 1h reenvia o link) e appointments (3d/24h; 1h já existia + WhatsApp)
- _phone_send via Z-API (ZAPI_INSTANCE_ID/TOKEN/CLIENT_TOKEN da equipe ou instância do profissional); sem config fica em phone_outbox status aguardando_whatsapp
- GET /api/whatsapp/qr, PUT /api/whatsapp/instance
- Caso marcado deferido (/admin/clients/{uid}/case) chama _protocolo_grant: modo pos cria 10 boletos na hora
- Procuração: POST /api/procuracoes/{id}/autentique (alternativa ao gov.br), poll _proc_autentique_poll_once
- Privacidade/Isenção/Termos v7 sem "apoio administrativo", "conveniados" (só em negação), "benefício adequado"; dossiê sem localhost

## Iteration 110 (main agent) — leitura automática, resultado no caso, PDF com marca, feriados locais
- POST /api/office/leitura/ia (multipart file+documento CNIS|PPP_FORMAL+PPP_CONTEUDO): IA sugere estado/âncora/confiança por ponto (teto por natureza); nada gravado
- POST /api/office/cases/{case_id}/ferramentas {ferramenta: leitura_cnis|leitura_ppp|ppp_analise|prova_substituta|guia_empresa|auditoria_empresa, entrada}: recalcula no servidor, cobra serviço 1x por caso (chave caso:{id}:{servico}), grava nova versão
- GET/POST /api/office/marca, POST /api/office/marca/logo (logo/cor só com marca_propria ativa na assinatura)
- POST /api/office/versions/{id}/pdf-link -> {url:/api/office/pdf/{ticket 5 min}}; GET baixa PDF e registra entrega
- GET /api/admin/normas/feriados?uf=, POST /api/admin/normas/feriados/conferir; carga scripts/carga_feriados.py (27 UFs + 25 capitais, 2025-2027)
- Frontend: office-tools (botão "Ler o documento com IA", confirmação, CaseSaveBar), office-empresa (CaseSaveBar), escritorio (BrandCard), admin/normas (FeriadosPanel)

## Iteration 112 (main agent) — novo visual do cliente + calibração automática
- Tema: papel #FAF9F6, tinta #1A1A1A, apoio #6B7370, régua #D8D4CB, destaque #8B3A2E; raios maiores (formas da referência)
- Início do cliente: pergunta "O que você precisa fazer agora?", botão único de continuidade, 3 cartões de caminho, vitrine em 4 atos (≤3 por ato, preço em real); itens antigos em "Mais opções"
- POST /api/admin/calibracao/propor (multipart file+documento), GET /api/admin/calibracao, POST /api/admin/calibracao/aprovar {aba, codigos}; leitura IA usa pontos aprovados (provisórios)
- Admin > Normas: CalibracaoPanel

## Iteration 113 (main agent) — acesso sem senha, primeiro ato, espaços, convite, ajustes do consumidor
- Tema: papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9, destaque #D0613A; logo original fixa (Aposent preto + ei! azul #1F5FD6 + marca amarela)
- Acesso sem senha: /(auth)/acesso (contato) -> /(auth)/codigo (6 dígitos) ; POST /api/auth/codigo/solicitar {contato, dispositivo} ; POST /api/auth/codigo/confirmar {contato, codigo, dispositivo}; estados ERR-ACESSO-01..06; GET /api/auth/sessoes, POST /api/auth/sessoes/{sid}/encerrar; POST /api/auth/ajuda (suporte sem login, tela /(auth)/ajuda)
- WhatsApp sem provedor => sempre falha_no_envio (ERR-ACESSO-05). Login com senha/Google em "Outras formas de entrar"
- Espaços: POST /api/espacos {catalogo escritorio|contabil|empresa, nome, cnpj, registro}; GET /api/espacos; POST /api/espacos/ativo {office_id}; X-Office-Id IGNORADO (espaço vem da sessão); X-Superficie: app recusa espaço profissional (admin isento)
- Registro declarado: GET/POST /api/registro, /registro/{tipo}/reconfirmar|remover; tela /registro
- Travas: GET /api/espaco/servicos, /api/espaco/servico/{slug} (TR-01..05)
- Convite: GET /api/convites/{token} (público, nome só se válido), POST /aceitar (TR-06/TR-07), /recusar; tela /convite/[token]
- Escritório: primeiro ato (3 cartões + "Fui convidado para uma equipe"), seletor de espaço no topo, aba Serviços com travas
- Consumidor: Caminhos levam ao fluxo real; análise preliminar mostra só conformidade + "Como dar entrada no Meu INSS" + balões de serviços pagos; quiz pede nascimento/sexo/benefício/negativa antes; documentos reduzidos aos usados pelos serviços; aviso de documento ilegível/outro tipo no topo
- Planos -> forma de pagamento (Pix/Boleto/Cartão); admin interno sem custo

## Iteration 287 (main agent) — Visão Geral da empresa, créditos ACBr, botões de ação em destaque
- GET /api/office/gestao/visao (perfil empresa, não-apoio): saldo em caixa, variação do mês, fluxo por semana (4), a_receber/a_pagar {total,qtd,atrasados}, últimas 6 transações, atividade
- Frontend: aba Início do espaço Empresa mostra EmpresaVisao (testIDs empresa-visao, visao-saldo, visao-acao-venda|receber|nota|despesa|estoque|impostos, visao-fluxo, visao-receber, visao-pagar, visao-ver-todas, visao-ultimas); ações abrem a aba Gestão na sub-aba certa
- Créditos ACBr (conta da plataforma): GET /api/admin/acbr/cota, PUT /api/admin/acbr/cota {limite}; laço de 30 min avisa equipe (e-mail notify_email + notificação aos admins) quando créditos <= limite (padrão 50), máx 1x/24h; ACBr 402 => NF-13 (503) sem cobrar cliente. Conta real hoje = 0 créditos. Admin > Ajustes: card AcbrCreditos (testIDs acbr-creditos, acbr-limite, acbr-limite-salvar, acbr-recarregar). A ACBr não tem API de compra de créditos.
- BotaoAcao (src/components/BotaoAcao.tsx): botões de salvar/lançar/aplicar/enviar/cadastrar centralizados e em destaque em Gestão, NFS-e, CRM obrigações/prazos, marca, folha, conflitos, margem IA, transferência, office-tools

## Iteration 289 (main agent) — Relatório do caixa em PDF + CRM botão Personalizar
- PUT /api/office/gestao/contador {email} (empresa; CX-01 e-mail inválido 422)
- POST /api/office/gestao/caixa-pdf/link {mes?} -> {url:/api/office/gestao/caixa-pdf/{ticket 7 dias}, mes}; GET do ticket = PDF (resumo, lançamentos, atrasos, notas de fornecedor)
- POST /api/office/gestao/caixa-pdf/enviar {mes?}: e-mail ao contador com link (30 dias); CX-02 409 sem e-mail; CX-03 424 se o provedor recusar. Para teste use delivered@resend.dev
- Frontend: Gestão > Financeiro (só empresa) card RelatorioCaixa (testIDs caixa-pdf, caixa-pdf-email, caixa-pdf-enviar, caixa-pdf-compartilhar, caixa-pdf-msg)
- CRM: botão "Personalizar o CRM com a IA" (crm-ia-abrir) agora fica acima das abas do CRM para o botão flutuante "Novo cliente" não cobri-lo

## Iteration 290 (main agent) — Especificação v1.0 (APOSENTEI_ESPECIFICACAO_CONSTRUTOR.docx), fases 0,1,2,4,5,6 + DJEN pela API oficial
- backend/core/: precos.py (autoridade única de preço), custos.py, servicos.py (registro com etapas 1-6, destaques, travas; slugs ajustados aos do app), compat.py, crm.py, djen.py (campos da API oficial CNJ pcp 1.0.0), portal.py, suporte.py, motores/lacunas.py; tests/test_registro_servicos.py (22 passam); scripts/export_catalogo.py -> frontend/src/servicos.generated.ts
- Correções no código do documento: excedente_de usava chaves erradas; converter_especial usava min (fator 2,33 para 25 anos); contábil/empresa sem etapa 1 (entrou mapa-envelhecimento)
- Cobrança trocada para todos: planos profissionais 69,90/149,90/229,90 e Volume 399,00 (contábil/empresa) via core/precos; anual -20%, semestral -10%; créditos de IA do mês = leituras da franquia (escritório 25/65/122; empresa 7/19/36/75; contábil 0); pacote de IA profissional = R$ 3,60 por leitura; consumidor inalterado. Crédito por serviço = core/servicos.credito (SEM_IA removido).
- Notas (ACBr) e declarações (Integra Contador): medidor db.franquia_mes; acima da franquia lança excedente em invoice_lines (R$ 0,99 / R$ 3,90) com teto (cobranca_desde): ao alcançar o plano seguinte marca subscriptions.subir_para e renova nele. Sem assinatura ativa: 402 PL-01.
- Catálogo: itens com etapa, ato = nome da etapa, destaque, ordenados por etapa.
- DJEN: GET/POST/DELETE /api/office/djen..., POST /api/office/djen/coletar (424 DJEN-02: servidor fora do Brasil, 403 do CNJ), GET /api/office/djen/publicacoes, POST /api/office/djen/prazo {publicacao_id, vence} (prazo só com confirmação). Limite de OABs por plano (DJEN-01 402).
- Portal: POST /api/office/portal/link/{client_id}; GET /api/portal/{token} (HTML) e /dados (JSON); sem prazos; acessos em portal_acessos.
- Suporte IA: POST /api/suporte/ia {pergunta}; escala assunto de caso; teto 30/dia.
- Frontend: barra do Meu escritório sem "Conta" (botão Ajustes no topo, testID office-ajustes); CRM com 3 abas (crm-aba-funil, crm-aba-acompanhamento, crm-aba-canais) e subabas (crm-sub-*, crm-canal-*); botão crm-novo-lead/crm-nova-tarefa no topo (sem flutuante); Painel e Relatórios no Início (crm-inicio); DjenCard (djen-card) no Início do escritório; SuporteIA (suporte-ia) em Ajustes; PortalLink (portal-link-gerar) na ficha do cliente; ExcluirEspaco sem X-Office-Id.
- Testes antigos do modelo de pacote de usos marcados skip. test_gestao_lembrar_uma_vez falha só perto da meia-noite UTC (HOJE do teste em UTC vs servidor em Brasília).

## Iteration 293 (main agent) — conciliação bancária, envio automático do caixa, DJEN via repasse, custos fixos, franquia final do contábil
- POST /api/office/gestao/extrato (multipart file OFX/CSV; EX-01 413 >3MB; EX-02 422 sem movimentos): marca sozinho a conta única de mesmo valor e vencimento de -45 a +10 dias; dúvidas e sem par ficam em GET /api/office/gestao/extrato; POST /api/office/gestao/extrato/resolver {chave, lanc_id?|ignorar?} (sem lanc_id lança já pago; EX-03 409 se a conta já foi paga). Reimportar não repete (chave = FITID ou hash).
- Frontend: Gestão > Financeiro card Conciliacao (testIDs conciliacao, conciliacao-importar, conciliacao-resumo, conc-{chave}-{lanc_id}, conc-{chave}-lancar, conc-{chave}-ignorar)
- Envio automático: PUT /api/office/gestao/contador {email, auto}; Switch caixa-pdf-auto no card do relatório; rotina _caixa_auto_mensal no dia 1 (mês anterior), trava por mês, avisa o dono.
- DJEN: core/djen usa DJEN_RELAY_URL + DJEN_RELAY_TOKEN (cabeçalho X-Relay-Token) quando existir; scripts/djen_relay.py para a VPS no Brasil. Usuário ainda não tem VPS.
- Admin: GET/PUT /api/admin/custos-fixos (require_admin) com ponto de equilíbrio pelo mix real de assinaturas; card CustosFixos (custos-fixos, custo-{chave}, custo-{chave}-ok, custos-salvar, custos-equilibrio) em Admin > Ajustes.
- Franquia final do contábil (tabela do dono): IA 8/30/60/100, notas 38/77/137/330, declarações 4/9/17/42 (core/precos.FRANQUIA_TABELA).

## Iteration 294 (main agent) — pasta do cliente: abrir/baixar, link de compartilhamento, resumo mensal; correção do QR do Pix Automático
- POST /api/office/clients/{cid}/docs/{doc_id}/abrir -> {url:/api/pasta/arquivo/{doc_id}?e&s} (assinado 10 min; &baixar=1 = attachment). Assinatura errada 403.
- Links: POST/GET /api/office/clients/{cid}/pasta/links {dias 1-90, so_fiscal, mes?}; DELETE .../links/{token}; público GET /api/pasta/p/{token} (HTML por mês) e /api/pasta/p/{token}/{doc_id}[?baixar=1]; desativado/vencido 404. Máx 20 ativos (PL-01 429).
- Resumo: PUT /api/office/clients/{cid}/pasta/resumo {ativo}; POST .../pasta/resumo/enviar {mes?} (mês passado; PR-01 sem e-mail, PR-02 sem arquivos, PR-03 429 em 5 min). Rotina _pasta_resumo_mensal no loop (1x por mês, até 8 por volta). E-mail traz links (o e-mail gerenciado não anexa arquivos).
- Frontend: PastaCliente (pasta-abrir-{doc}, pasta-baixar-{doc}, pasta-compartilhar-abrir) + PastaCompartilhar (pasta-link-escopo-fiscal/tudo, pasta-link-dias-7/30/90, pasta-link-criar, pasta-link-{token}, pasta-link-desativar-{token}, pasta-resumo-switch, pasta-resumo-agora, pasta-compartilhar-msg).
- Pix Automático: _pix_automatico agora lê payload/encodedImage do topo da resposta do Asaas (antes vinham vazios). Chave CNPJ ativa no Asaas.

## Iteration 295-297 (main agent) — padrão das imagens nas abas
- ui/Etapas.tsx (FolhaModal, PassoTitulo, OpcaoCartoes, OpcoesPilula, IconeAcao) e ui/Abas.tsx (AbasTopo: pílulas numa linha, largura pelo nome; Segmentado: controle segmentado).
- Meu escritório: abas do topo AbasTopo (office-tab-{primeira aba da área}); subabas Segmentado com testID office-sub-{CRM|Clientes|Casos} (antes office-tab-*). Busca de Casos abaixo das abas.
- CRM: crm-aba-* AbasTopo; crm-sub-*, crm-canal-* Segmentado; crm-detalhe-aba-* AbasTopo. cs.tab/tabOn com contorno azul.
- Pasta do cliente redesenhada (pasta-mes-anterior/proximo/atual, pasta-filtro-*, pasta-resumo-mes); Compartilhar em folha cheia (pasta-compartilhar, pasta-compartilhar-fechar, pasta-link-escopo-true/false, pasta-link-dias-N, pasta-resumo-mes-true/false).
- Integra Contador por cliente: GradeAcoes (ic-v-grade-{vinc}, ic-v-painel-{id}, ic-v-dica-{vinc}). PedidoDocs e CrmDisparo com passos numerados.

## Iteration 298 (v6 etapa 1) — fronts 1, 2, 5 done; tests/test_iter298_v6_fiscal_servicos.py 10/10 after numbering fix (resto ordenado por grupo) and PL-01 before DPS.

## Iteration 299 (v6 etapa 2) — fronts 3,4,6,7,8 + agenda
- GET /api/office/acbr/metadados?codigo_ibge= (cache 30 dias; provedor_emissao nacional|padrao; precisa_login); cadastro de emitente usa e guarda; certificado exige prefeitura_login/senha quando precisa_login (AC-09); emissão usa provedor do emitente.
- GET /api/office/acbr/status (AC-05/AC-02/NF-11).
- chave_nfse guardada na atualização; PDF/XML guardados no 1º download (nfse_notas.arquivos).
- GET /api/office/nfse/motivos; POST /notas/{id}/cancelar {motivo 1|2|9, justificativa>=15, requisicao_id} NF-01..NF-16; POST /notas/{id}/substituir {motivo 01-05|99, campos, confirmar} prévia com 'mudou', NF-12 sem chave, NF-13 sem mudança.
- Frontend: NfEventoFolha (nf-evento, nf-evento-motivo-*, nf-evento-texto, nf-subst-*, nf-evento-enviar), NfseCard chips nf-cancelar/nf-substituir; NfeGuiada botão nfeg-confirmar sempre visível (avisos não travam).
- Agenda: GET/POST /api/office/agenda, PUT /office/agenda/{id}/status, DELETE; AG-02 choque de horário. Frontend AgendaEscritorio no Início (agenda-escritorio, agenda-novo, agenda-folha, agenda-titulo, agenda-data, agenda-hora, agenda-salvar, agenda-feito-*, agenda-cancelar-*).
- Iteration 299 fixes: NfEventoFolha remonta a cada abertura (key), reserva de requisição em db.nfse_requisicoes antes da ACBr (apaga se falhar), download com arquivo guardado ausente baixa de novo; textos só em créditos e quantidade de serviços. 33/33 (iter298+iter299).

## Iteration 300 — relatórios Legal Design, eSocial automático, FGTS Infosimples
- relatorio_pdf.py redesenhado (topo grafite + filete dourado em toda página, cartões brancos arredondados, selos cheios, linha do tempo com pontos, plano de ação numerado, rodapé centralizado). entrega_pdf.gerar e relatório CRM usam o mesmo modelo.
- eSocial: _es_atualizar + loop de 10 min (eventos sem resultado, até 7 dias); crítica nova gera 1 aviso no app (db.notifications) para quem enviou. Repasse opcional EMENSAGERIA_RELAY_URL/TOKEN (scripts/djen_relay.py rota /em). eMensageria ainda bloqueia o IP do servidor (Cloudflare 403).
- FGTS (infosimples.py): POST /api/office/fgts/consultas {tipo crf|guia_rapida|guias, cnpj, periodo, login_cpf, login_senha, confirmar}; sem confirmar = conferência; cobra 1 uso só no sucesso; GET /api/office/fgts/consultas; GET .../{cid}/doc/{i} -> link 5 min /api/fgts/doc/{ticket}. INFOSIMPLES_TOKEN ainda não informado (tela mostra fgts-nao-configurado). Frontend FgtsCard (fgts-card, fgts-tipo-*, fgts-cnpj, fgts-periodo, fgts-login-cpf, fgts-login-senha, fgts-consultar, fgts-conferencia, fgts-erro, fgts-res-*) na aba Fiscal de contabilidade/empresa.
- tests: test_infosimples.py 9/9 (100%), test_emensageria_* 15/15 (100% emensageria.py).

## Iteration 305 — Tela Serviços e Trilha ligada
- frontend/src/screens/AposenteiTelaServicosTrilha.tsx (arquivo do usuário) agora é o Início do consumidor logado (app/(tabs)/index.tsx, casoId="meu-caso"); visitante e perfis contabil/empresa seguem com a home antiga.
- Escritório > aba Serviços: CasosTrilha (office-casos-trilha, office-caso-{case_id}) lista casos abertos -> /trilha?caso=..&perfil=.. (app/trilha.tsx; sem caso -> trilha-sem-caso).
- Backend: GET /api/casos/{caso}/servicos/{codigo}/trilha, POST .../avancar (etapa só avança; concluir exige conferência CS-03), POST .../acoes -> 409 CS-05 "Nenhum protocolo foi gerado" (sem canal oficial ligado), GET .../acoes/status -> 404 CS-06, POST /api/operacoes/{slug}/consumir-lote (registra, não cobra). Caso de outro -> 404 CS-01. tests/test_casos_trilha.py 3/3.
- eMensageria: repasse da VPS OK; token da eMensageria é do ambiente "producao" (producao-restrita 401 "Token does not match URL environment"). Nenhum evento enviado.

## Iteration 309 — Tempo de contribuição por caso (todos os perfis)
- Tela /periodos?caso=... (app/periodos.tsx + src/components/PeriodosContribuicao.tsx), aberta pelo botão trilha-abrir-periodos na tela Serviços e Trilha (consumidor meu-caso e casos do escritório/contabilidade/empresa).
- testIDs: periodos, per-modo-periodos/direto, per-direto, per-linha-N, per-restaurar-N, per-incluir, per-alterar, per-dividir, per-excluir, per-limpar, per-ajustar, per-relatorio, per-form, per-f-empresa/inicio/fim, per-f-tipo-comum/especial, per-f-ind-{1.4...}, per-f-salvar/cancelar, per-div-corte, per-div-inicio2 (preencher um completa o outro: +/- 1 dia), per-div-tipo1/2-*, per-div-ind1/2-*, per-nasc, per-sexo-F/M, per-ec103, per-c-tempo/carencia/idade, per-erro.
- Backend: GET/PUT /api/casos/{caso}/periodos, POST .../periodos/restaurar[?pid], POST .../periodos/relatorio-link -> /api/periodos/pdf/{ticket}. Caso do escritório começa pelo CNIS lido do cliente (origem Documento CNIS pág.). tests/test_casos_trilha.py 6/6.
- iter310: especial escolhido pelo tempo exigido (per-f-grau-15/20/25, per-div-grau1/2-*; índice sai da tabela por sexo, só até 13/11/2019); deficiência por período (per-f-def-*, per-div-def1/2-*) e aposentadoria da pessoa com deficiência pretendida (per-alvo-leve/moderada/grave): aplica tabela art. 70-E inclusive aos vínculos sem deficiência; Tempo card com projeção + per-c-tempo-sem; botão per-relatorio em destaque (verde, acima dos cartões); PDF com e sem projeção. Corrigidos: CNIS DD/MM/AAAA e vínculo aberto, per-nasc/per-direto salvam no web (onChange/onBlur), 2ª metade da divisão herda tipo/grau, metades sem lacuna.
