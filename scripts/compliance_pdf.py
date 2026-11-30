"""Gera o dossiê de compliance do novo modelo (telas + prompts de IA + textos jurídicos).
Uso: python /app/scripts/compliance_pdf.py  ->  /app/backend/docs/compliance_aposentei.pdf
"""
import ast
import datetime as dt
import html
import re
import sys
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

BASE = "http://localhost:8001/api"
# endereço público usado nos links das páginas (nunca o localhost); em produção, defina PUBLIC_SITE_URL
PUBLIC = __import__("os").environ.get("PUBLIC_SITE_URL") or next((ln.split("=", 1)[1].strip().strip('"') for ln in open("/app/frontend/.env") if ln.startswith("EXPO_PUBLIC_BACKEND_URL=")), "")
OUT = Path("/app/backend/docs/compliance_aposentei.pdf")
SHOTS = Path("/tmp/compliance_shots")
SRC = Path("/app/backend/server.py").read_text()

USERS = {
    "cliente": ("teste@inssfacil.com", "teste123"),
    "advogado": ("advogado@aposentei.com", "Advogado2026"),
    "medico": ("medico@aposentei.com", "Medico2026"),
    "equipe": ("equipe@inssfacil.com", "EquipeINSS2026"),
}
# (título, quem, rota da versão web, explicação)
SCREENS = [
    ("Entrada / login", None, "/web/login", "Acesso do usuário; link para cadastro de advogado ou médico."),
    ("Cadastro de advogado e médico", None, "/web/cadastro-profissional", "O profissional cria a conta, informa OAB/CRM e aceita o termo profissional (data, hora e IP). Só aparece no diretório após aprovação da equipe."),
    ("Início do cliente", "cliente", "/web", "Tela principal do usuário."),
    ("Diretório e mural de profissionais", "cliente", "/web/profissionais", "Profissionais aprovados, valor definido por eles, forma de cobrança dos honorários e botão de WhatsApp do atendimento (sem exibir número)."),
    ("Conferência de CNIS e PPP", "cliente", "/web/conferencia", "Orientação sobre quando o CNIS e o PPP são exigidos e conferência item por item com base legal."),
    ("Passo a passo do Meu INSS", "cliente", "/web/govbr", "Tutorial para o próprio usuário fazer o pedido no Meu INSS."),
    ("Ajuda / perguntas frequentes", "cliente", "/web/help", "Textos de ajuda."),
    ("Documentos", "cliente", "/web/documents", "Envio de fotos e PDFs pelo usuário."),
    ("Pedido automatizado no Meu INSS (v7)", "cliente", "/web/protocolo", "Serviço opcional: R$ 1.500 até 10x (juros do cliente) ou R$ 2.000 em 10x após a concessão; senha criptografada até a concessão e a quitação."),
    ("Atendimento por IA (Claude Sonnet 5.5; Gemini próprio opcional)", "cliente", "/web/support", "Tira dúvidas, verifica interesse em contratar e a modalidade (chat/documentos ou vídeo pré-paga), sem consultoria."),
    ("Área do advogado", "advogado", "/web/lawyer", "Mural de pedidos, valores, honorários (sugestão visível só ao advogado) e carteira de recebimento direto."),
    ("Área do médico", "medico", "/web/doctor", "Mural, agenda privada (inclusive clientes de fora), cobrança por boleto/PIX e link único liberado após o pagamento."),
    ("Financeiro do advogado (Ledger de UCs)", "advogado", "/web/lawyer/finance", "Extrato de UCs por atendimento, residual do profissional, piso OAB/UF, honorários, logo para a procuração."),
    ("Painel da equipe", "equipe", "/web/admin", "Aprovação de profissionais cadastrados."),
]
PUBLIC_PAGES = [("Termos de Uso (usuário ↔ app)", "/termos"), ("Termos dos profissionais e consentimento usuário ↔ profissional", "/termo-profissional"),
                ("Política de Privacidade", "/privacidade"), ("Isenção de responsabilidade", "/isencao")]
PROMPTS = [("Análise de direito (chat/onboarding)", "SYSTEM_PROMPT"), ("Leitura de documentos", "EXTRACT_PROMPT"), ("Questionário", "QUIZ_PROMPT"),
           ("Leitura de períodos do CNIS", "CNIS_PERIODS_PROMPT"), ("Atendimento automático (chatbot)", "SUPPORT_PROMPT"),
           ("Conferência de CNIS/PPP", "CONFERENCE_PROMPT"), ("Análise de PPP", "PPP_PROMPT"), ("Transcrição de PPP", "PPP_READ_PROMPT"),
           ("Conferência da foto de assinatura", "CONSENT_PHOTO_PROMPT")]
V7 = ["Pedido automatizado no Meu INSS (serviço opcional), executado pela automação ou, se ela não concluir, pela equipe de suporte técnico (aviso geral no termo).", "Senha do Meu INSS desse serviço: criptografada (AES-256-GCM) até a concessão e a quitação dos boletos; depois apagada (exceção ao cofre de 2 dias úteis, que segue valendo para a extração do CNIS).", "Agenda privada B2B: o profissional informa os dados do cliente, o app emite boleto/PIX, abate as UCs no pagamento (split fixo) e libera o link único após o pagamento; sem carteira Asaas, o app recebe e repassa o residual.", "Motor de UCs: UC_bruto = B_ref × Σ wᵢ·fᵢ (pesos 0,30/0,25/0,25/0,20); UC_final = clamp(UC_bruto × (1 − δ), L_min, L_max); faixa de 20–35% (consulta) e 40–70% (ciclo completo).", "Piso OAB por UF: tabela editável pela equipe (oab_floor_by_uf).", "Procuração advogado ↔ cliente gerada pelo app (com a logo do advogado), assinada pelo cliente no assinador gov.br e conferida pelo app (assinatura digital íntegra e emitida pela AC gov.br/ICP-Brasil).", "Mural com UF e checkbox de opt-in de contato; diretório passivo, sem recomendação; chatbot sem consultoria."]
TEXTS = [("Consentimento do usuário para contratar profissional", "CONSENT_TEXT"), ("Termos dos profissionais", "PRO_TERMS")]


def const(name: str):
    tree = ast.parse(SRC)
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            try:
                return ast.literal_eval(n.value)
            except Exception:
                return ast.get_source_segment(SRC, n.value)
    return None


def token(who: str) -> str:
    e, p = USERS[who]
    r = requests.post(f"{BASE}/auth/login", json={"email": e, "password": p}, timeout=30)
    r.raise_for_status()
    return r.json()["session_token"]


def shoot() -> list:
    SHOTS.mkdir(exist_ok=True)
    out, toks = [], {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for i, (title, who, route, note) in enumerate(SCREENS):
            ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
            page = ctx.new_page()
            if who:
                toks.setdefault(who, token(who))
                page.goto(f"{BASE}/web/login")
                page.evaluate("([t, a]) => { localStorage.setItem('inss_facil_token', JSON.stringify(t)); if (a) localStorage.setItem('aposentei_act_as', JSON.stringify(a)); }", [toks[who], "self" if who != "cliente" else None])
            page.goto(f"{BASE}{route}")
            page.wait_for_timeout(6000)
            f = SHOTS / f"{i:02d}.png"
            page.screenshot(path=str(f))
            out.append((title, who, route, note, f))
            ctx.close()
            print("ok", title)
        b.close()
    return out


def page_text(path: str) -> str:
    host = re.sub(r"^https?://", "", PUBLIC).rstrip("/")
    h = requests.get(f"{BASE}{path}", timeout=30, headers={"X-Forwarded-Host": host, "X-Forwarded-Proto": "https"}).text
    h = re.sub(r"(?is)<(script|style|head).*?</\1>", "", h)
    h = re.sub(r"(?i)<br\s*/?>|</(p|li|h1|h2|h3|div)>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", h))
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()


def esc(s: str) -> str:
    return html.escape(str(s)).replace("\n", "<br/>")


def main():
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], textColor=colors.HexColor("#0B5D3B"))
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=colors.HexColor("#0B5D3B"))
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=13)
    mono = ParagraphStyle("m", parent=ss["Code"], fontSize=7.5, leading=9.5)
    shots = shoot()
    st = [Paragraph("Aposentei! — Dossiê de compliance (versão 7)", h1),
          Paragraph(f"Gerado em {dt.datetime.now().strftime('%d/%m/%Y %H:%M')} · versão dos termos {const('TERMS_VERSION')} / {const('PRO_TERMS_VERSION')}", body), Spacer(1, 8),
          Paragraph("<b>Modelo:</b> a Aposentei! é empresa de tecnologia e fornece apenas software (SaaS). Não vende planos, não cobra percentual dos atrasados, "
                    "não presta advocacia, consultoria jurídica nem atendimento médico e não indica profissional (diretório passivo). O usuário escolhe um advogado ou médico "
                    "cadastrado no diretório ou no mural e contrata direto com ele; o pagamento é feito pelo app ao profissional, com abatimento das UCs de uso do software. "
                    "Profissionais se cadastram, aceitam o termo profissional e só aparecem após análise da equipe. O contato exige o termo de consentimento do usuário, com foto "
                    "conferida por IA, data, hora e IP, e cláusula de título executivo. Como serviço opcional (v7), o usuário pode contratar o pedido automatizado no Meu INSS, "
                    "sem análise jurídica.", body),
          Spacer(1, 6), Paragraph("<b>Mudanças da versão 7:</b><br/>" + "<br/>".join("• " + esc(x) for x in V7), body),
          Spacer(1, 6), Paragraph("Sumário: 1. Telas · 2. Prompts de IA · 3. Textos de consentimento · 4. Páginas públicas (termos e políticas)", body), PageBreak(),
          Paragraph("1. Telas do sistema", h1)]
    for i in range(0, len(shots), 2):
        cells = []
        for title, who, route, note, f in shots[i:i + 2]:
            cells.append([Paragraph(f"<b>{esc(title)}</b><br/>{esc(note)}<br/><font color='#666'>Perfil: {who or 'público'} · {route}</font>", body), Spacer(1, 4),
                          Image(str(f), width=7.2 * cm, height=15.6 * cm)])
        t = Table([cells], colWidths=[8.5 * cm] * len(cells))
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        st += [t, PageBreak()]
    st.append(Paragraph("2. Prompts de IA (texto integral enviado ao modelo)", h1))
    for title, name in PROMPTS:
        v = const(name)
        if v:
            st += [Paragraph(f"{esc(title)} <font size=8 color='#666'>({name})</font>", h2), Preformatted(str(v), mono, maxLineLength=110), Spacer(1, 6)]
    st += [PageBreak(), Paragraph("3. Textos de consentimento e termos profissionais", h1)]
    for nm, title in (("PROTOCOLO_CONSENT_TEXT", "Termo do pedido automatizado no Meu INSS"), ("GOV_CONSENT_TEXT", "Termo dos dados gov.br para emitir o CNIS"), ("PROC_POWERS", "Poderes da procuração advogado ↔ cliente")):
        v = const(nm)
        if v:
            st += [Paragraph(esc(title), h2), Paragraph(esc(v), body)]
    for title, name in TEXTS:
        v = const(name)
        if isinstance(v, dict):
            for k, t in v.items():
                st += [Paragraph(f"{esc(title)} — {'Advogado' if k == 'lawyer' else 'Médico'}", h2), Paragraph(esc(t), body)]
        elif v:
            st += [Paragraph(esc(title), h2), Paragraph(esc(v), body)]
    st += [PageBreak(), Paragraph("4. Páginas públicas", h1)]
    for title, path in PUBLIC_PAGES:
        st += [Paragraph(f"{esc(title)} <font size=8 color='#666'>(/api{path})</font>", h2), Paragraph(esc(page_text(path)), body), Spacer(1, 8)]
    OUT.parent.mkdir(exist_ok=True)
    SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                      title="Aposentei! — Dossiê de compliance").build(st)
    print("PDF", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    sys.exit(main())
