"""Prompt A — inventário classificado (sem alterar código). Gera /app/backend/docs/auditoria_etapas.docx."""
import docx
from docx.shared import Pt

D = docx.Document()
D.styles["Normal"].font.size = Pt(10)
D.add_heading("Aposentei! — Prompt A: auditoria e inventário classificado", 0)
D.add_paragraph("Data: 3 de dezembro de 2026. Base: guia 'Reaproveitamento e Adaptação no Emergent — Dezesseis Etapas v1'. "
                "Nenhuma linha de código foi alterada para produzir este relatório. Classificações: COMPATÍVEL, ADAPTÁVEL, INCOMPATÍVEL, AUSENTE.")


def table(head, rows):
    t = D.add_table(rows=1, cols=len(head))
    t.style = "Light Grid Accent 1"
    for i, h in enumerate(head):
        t.rows[0].cells[i].text = h
    for r in rows:
        c = t.add_row().cells
        for i, v in enumerate(r):
            c[i].text = str(v)


D.add_heading("1. Estrutura do projeto", 1)
table(["Item", "Situação atual"], [
    ["Front", "Expo / React Native (SDK com expo-router), 73 telas em frontend/app e 58 componentes em frontend/src/components; versão web exportada em backend/webapp"],
    ["Servidor", "Python + FastAPI + Pydantic, arquivo único backend/server.py (12.043 linhas), 329 rotas"],
    ["Banco", "MongoDB (Motor, orientado a documento), 72 coleções, sem migrações (esquema livre)"],
    ["Fila", "Laços assíncronos em memória no próprio servidor (lembretes, Drive, Autentique, cobranças); não há fila em tabela com bloqueio por linha"],
    ["Armazenamento", "Emergent Object Storage + cópia no Google Drive da equipe; links com token e prazo"],
    ["Integrações", "Asaas (cobrança), Autentique (assinatura), Google Drive, Resend (e-mail), Z-API (WhatsApp), IA Claude Sonnet 5.5 (Gemini próprio opcional)"],
    ["Testes", "195 arquivos em backend/tests (pytest, chamadas HTTP reais), relatórios em /app/test_reports até a iteração 100"],
    ["Variáveis de ambiente", "MONGO_URL, DB_NAME, EMERGENT_LLM_KEY, JWT_SECRET, ADMIN_EMAIL/PASSWORD, ASAAS_*, AUTENTIQUE_API_TOKEN, PROTOCOL_VAULT_KEY, DOSSIE_LINK_TOKEN, ZAPI_* e outras"],
])

D.add_heading("2. Entidades de banco", 1)
D.add_paragraph("Nenhuma coleção tem chave de escritório. Todas são ligadas ao usuário (user_id) ou ao profissional (lawyer_id / doctor_id).")
table(["Coleção", "Uso", "Chave de escritório"], [
    ["users", "contas (papéis: user, admin, lawyer, doctor)", "não"],
    ["lawyers / doctors", "cadastro de profissionais do marketplace", "não"],
    ["documents", "arquivos do cliente (CNIS, PPP, laudos, gerados)", "não"],
    ["conferences / triages / quizzes", "conferência CNIS/PPP, triagem e análise de benefício", "não"],
    ["credit_ledger / ledger_uc / pro_payouts", "créditos do consumidor, UCs e repasses", "não"],
    ["procuracoes / laudo_orders / pro_sessions / mural_posts", "fluxos do marketplace", "não"],
    ["audit_log / consents", "registro de ações da equipe e aceites", "não"],
    ["demais 50+ coleções", "notificações, mensagens, agendamentos, pagamentos legados", "não"],
])

D.add_heading("3. Rotas de API", 1)
table(["Papel exigido", "Qtde", "Verificação de escritório"], [
    ["logado (qualquer conta)", "153", "não existe; isolamento por user_id no servidor"],
    ["admin", "94", "não existe"],
    ["público", "55", "não se aplica"],
    ["médico", "14", "isolamento por doctor_id"],
    ["advogado", "13", "isolamento por lawyer_id"],
])
D.add_paragraph("Principais grupos: admin (96), auth (16), doctor (15), lawyer (13), pro (9), chats (21), cnis/ppp/conference (14), procuracoes (5), billing (6), webhooks (4).")

D.add_heading("4. Telas", 1)
D.add_paragraph("73 telas. Densidade: a home do consumidor tem 6 a 9 cartões na primeira dobra e várias telas usam alvo de toque de 48 a 56 px; "
                "telas de admin usam 44 px. Não há tela de escritório, contábil ou empresa, nem a tela de planos em três faixas.")

D.add_heading("5. Testes", 1)
D.add_paragraph("195 arquivos de teste, todos de chamada HTTP contra o servidor de preview. A última rodada (iteração 100) passou 13/13. "
                "Não existe teste de dois escritórios, de imutabilidade de versão, de análise estática do módulo de juros nem de contagem por protocolo.")

D.add_heading("6. Catálogos e protocolos", 1)
table(["Catálogo", "Hoje", "Roteiro"], [
    ["Documental (CNIS + PPP)", "Conferência por IA com itens livres por documento; sem códigos CN/PF/PP e sem total declarado", "106 pontos: CN-01..48, PF-01..30, PP-01..28"],
    ["Pagamento", "ausente", "21 pontos PG-01..21"],
    ["Exposição ocupacional", "ausente", "24 pontos EX-01..24"],
    ["Auto de infração", "ausente", "18 pontos AI-01..18"],
    ["Planos", "planos antigos encerrados; consumidor compra créditos avulsos (R$ 100) e pedido automatizado", "3 planos: 50/100/200 créditos (R$ 349/649/1.149) + taxas"],
])

D.add_heading("7. Classificação", 1)
table(["Item", "Classificação", "Motivo"], [
    ["Pilha (Expo + MongoDB)", "INCOMPATÍVEL", "o roteiro fixa PostgreSQL 16 + SQLAlchemy assíncrono + React/Vite e proíbe operador de banco orientado a documento"],
    ["Autenticação JWT com expiração (30 dias) e sessões revogáveis", "COMPATÍVEL", "já tem expiração e lista de tokens revogados"],
    ["Papéis (user, admin, lawyer, doctor)", "ADAPTÁVEL", "converter em lista fechada: proprietário, advogado, apoio, compliance, contábil + perfis consumidor, escritório, contábil, empresa, administração"],
    ["Isolamento por usuário no servidor", "ADAPTÁVEL", "estrutura certa, falta a chave de escritório e o filtro injetado"],
    ["Registro de leitura de conteúdo sensível", "AUSENTE", "audit_log registra ações da equipe, não leituras"],
    ["Escritório, convite e desativação de usuário", "AUSENTE", "não existe entidade de escritório"],
    ["Documentos com hash", "ADAPTÁVEL", "procurações e laudos têm sha256 só do conteúdo; falta memória, versão normativa, autor e cadeia de eventos"],
    ["Versão imutável de cálculo/análise", "AUSENTE", "análises são sobrescritas no mesmo registro"],
    ["Conferência CNIS/PPP por IA", "ADAPTÁVEL", "regras e prompts úteis; falta catálogo fechado 48 + 58 pontos com âncora de página"],
    ["Base normativa", "ADAPTÁVEL", "salário mínimo e juros do cartão estão em configuração, mas sem vigência nem norma; prazos de 7 dias no código"],
    ["Motor de cálculo (juros, reajuste, teto)", "AUSENTE", "não existe cálculo de RMI/atrasados; há estimativas simples"],
    ["Cobrança Asaas com idempotência por webhook", "COMPATÍVEL", "eventos asaas_events com event_id único"],
    ["Estorno proporcional", "AUSENTE", "não há política de estorno no código"],
    ["Marketplace (mural, contratação direta, repasse, procurações)", "INCOMPATÍVEL", "você escolheu usar apenas os perfis do arquivo"],
    ["Pedido automatizado no Meu INSS e guarda de senha", "INCOMPATÍVEL", "o roteiro proíbe o consumidor de receber peça/pedido; avaliar desligamento"],
    ["Laços de fundo em memória", "INCOMPATÍVEL", "o roteiro exige fila em tabela com bloqueio por linha, tempo limite e reprocessamento"],
])

D.add_heading("8. Divergências", 1)
table(["Hoje", "Roteiro exige", "Ação proposta"], [
    ["MongoDB", "PostgreSQL 16 sem operador de documento", "substituir em projeto novo (não roda neste projeto de celular); aqui, manter até o substituto passar"],
    ["sem escritório", "chave de escritório em toda entidade + middleware", "Etapa 1: criar escritório e filtro injetado"],
    ["4 papéis livres", "lista fechada de papéis", "Etapa 1"],
    ["análise sobrescrita", "versão imutável com hash de conteúdo + memória", "Etapa 2"],
    ["conferência livre", "4 protocolos separados (106/21/24/18)", "Etapa 3"],
    ["valores no código/config sem vigência", "base normativa com vigência e quarentena", "Etapa 4"],
    ["créditos avulsos do consumidor", "3 planos por crédito + taxas + estorno proporcional", "Etapas 6 e 7"],
    ["consumidor recebe declarações/pedido", "consumidor só recebe modelo sugestivo com faixa", "Etapa 16"],
])

D.add_heading("9. Itens a desligar (premissa contrária)", 1)
for x in ["Mural e contratação direta consumidor–profissional (escolha: apenas os perfis do arquivo).",
          "Pedido automatizado no Meu INSS e guarda da senha do cliente.",
          "Geração de declarações e documentos para o consumidor sem a faixa de modelo sugestivo.",
          "Qualquer texto com promessa de resultado ou percentual (ex.: 'chance', 'garantido')."]:
    D.add_paragraph(x, style="List Bullet")
D.add_paragraph("Regra de ouro: nada é apagado antes de o substituto passar no teste. Os itens acima ficam ligados até a etapa que os substitui ser aprovada.")
D.save("/app/backend/docs/auditoria_etapas.docx")
print("ok")
