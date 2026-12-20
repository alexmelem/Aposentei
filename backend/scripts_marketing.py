"""Gera o material de marketing (Markdown + PDF) com funções, serviços, valores e adicionais de cada perfil, a partir dos dados do app."""
import sys
from pathlib import Path

sys.path.insert(0, "/app/backend")
import cobranca as c  # noqa: E402
import espacos as e  # noqa: E402

OUT = Path("/app/marketing")
OUT.mkdir(exist_ok=True)
brl = lambda v: f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
NOMES = {"escritorio": "Aposentei! Jurídico", "contabil": "Aposentei! Contador", "empresa": "Aposentei! Empresa"}
PARA = {"escritorio": "Advogados e escritórios de advocacia previdenciária e trabalhista",
        "contabil": "Contadores e escritórios de contabilidade",
        "empresa": "Empresas de qualquer porte (comércio, serviços e indústria)"}
RESUMO = {
    "escritorio": "Do primeiro atendimento à ação na Justiça: o app lê CNIS e PPP, monta o diagnóstico do caso, simula a aposentadoria, "
                  "gera pedidos, recursos e peças judiciais, acompanha prazos do DJEN e organiza clientes, agenda, CRM, honorários e notas.",
    "contabil": "A previdência e a folha dos seus clientes num só lugar: folha, ponto, eSocial, enquadramento tributário, compensações, "
                "retenções, auditorias de risco e os serviços previdenciários do trabalhador, com leitura do CNIS e emissão de notas.",
    "empresa": "A gestão do dia a dia e a previdência da equipe: PDV com caixa e leitor de código, estoque com Kardex, Ordem de Serviço, "
               "NFC-e, folha com ponto, VA e PLR, eSocial, PPP e defesa em autuações, financeiro e Conta Digital.",
}
# por perfil, os serviços liberados (padrão aprovado em dez/2026)
slugs = list(dict.fromkeys(x["slug"] for x in e.SERVICOS if x["perfil_catalogo"] != "consumidor"))
nome = {sl: next(x["nome"] for x in e.SERVICOS if x["slug"] == sl and x["perfil_catalogo"] != "consumidor").split(" — ")[0] for sl in slugs}
lig = {k: [sl for sl in slugs if e.padrao(k, sl)] for k in e.PERFIS_PRO}

L = ["# Aposentei! — Perfis, serviços e valores", "", "_Material de apoio para o marketing. Valores de tabela de dezembro de 2026._", "",
     "## Visão geral", "",
     "O Aposentei! tem três perfis profissionais independentes. Cada perfil tem a sua assinatura e mostra só as funções da profissão. "
     "Quem precisa de mais de um perfil ganha desconto: **10% no 2º perfil e 20% no 3º**.", "",
     "| Perfil | Para quem | A partir de |", "|---|---|---|"]
planos = {k: c.ilimitados_para(k) for k in e.PERFIS_PRO}
for k in e.PERFIS_PRO:
    menor = min(ci["por_mes"] for p in planos[k] for ci in p["ciclos"] if ci["ciclo"] == "anual")
    L.append(f"| **{NOMES[k]}** | {PARA[k]} | {brl(menor)}/mês no plano anual |")
L += ["", "Também há dois perfis gratuitos ligados a um espaço: **cliente** (do escritório ou da contabilidade), que envia documentos e acompanha o caso, "
      "e **funcionário** (da empresa), que bate o ponto e vê holerites, férias, documentos e as suas Ordens de Serviço.", ""]

for k in e.PERFIS_PRO:
    L += [f"## {NOMES[k]}", "", f"**Para:** {PARA[k]}.", "", f"**Resumo:** {RESUMO[k]}", "", "### Gestão do dia a dia", ""]
    L += [f"- {m['nome']}" for m in e.MODULOS if k in m["perfis"] and k not in m.get("desligado", ())]
    L += ["", f"### Serviços ({len(lig[k])})", ""]
    for sl in sorted(lig[k], key=lambda x: nome[x]):
        outros = [NOMES[o].split("! ")[1] for o in e.PERFIS_PRO if o != k and sl in lig[o]]
        L.append(f"- {nome[sl]}" + (f" _(também no {' e '.join(outros)})_" if outros else ""))
    L += ["", "### Planos", "", "| Plano | Usuários | Mensal | Semestral (−10%) | Anual (−20%) | Créditos de IA por mês |", "|---|---|---|---|---|---|"]
    for p in planos[k]:
        ci = {x["ciclo"]: x for x in p["ciclos"]}
        L.append(f"| {p['nome'].replace('Assinatura ', '')} | {p['assentos']} | {brl(ci['mensal']['total'])} | {brl(ci['semestral']['por_mes'])}/mês | "
                 f"{brl(ci['anual']['por_mes'])}/mês | {c.LIMITE_MES.get(p['plano'], 0)} |")
    L.append("")

L += ["## O que todos os perfis têm", "",
      "- **Preenchimento automático:** envie a foto ou o PDF dos documentos e o app preenche os campos; você só confere.",
      "- **Lâmpada de dicas** em cada campo e em cada tela, explicando o que é e onde encontrar a informação.",
      "- **Tudo integrado:** o que é preenchido num serviço fica no caso do cliente e aparece nos próximos serviços, relatórios e peças.",
      "- **Leitura com IA econômica:** 1 crédito cobre várias leituras de documento; o app mostra quantas ainda restam.",
      "- **Agenda, CRM, WhatsApp conectado, relatórios em PDF, assinatura eletrônica e Conta Digital.**",
      "- **App no celular:** a Empresa usa PDV, caixa e Ordem de Serviço no app instalado, mesmo sem internet (sincroniza quando volta).", "",
      "## Grátis para experimentar", "",
      "- Criar o espaço, cadastrar clientes e organizar a agenda.",
      "- **1 cálculo grátis em cada perfil**, feito pelo motor do app (sem IA), sem gastar crédito.", "",
      "## Adicionais", "",
      f"- **Usuário extra:** {brl(c.ASSENTO_EXTRA['escritorio'])} por usuário/mês.",
      f"- **Serviço adicional fora do plano:** {brl(c.ADICIONAL_MES)}/mês por serviço.",
      "- **Pacotes de créditos (validade de 12 meses):** " + "; ".join(f"{n} créditos por {brl(v)}" for n, v in c.PACOTES.items()) + ".",
      "- **Créditos de IA extras no mês:** " + "; ".join(f"{n} por {brl(v)}" for n, v in c.PACOTES_PROF.items()) + ".",
      "- **Combo:** 10% de desconto no serviço sugerido quando o serviço de origem já foi pago.", "",
      "## Descontos", "",
      "- **Mais de um perfil:** 2º perfil com 10% e 3º com 20% de desconto.",
      "- **Ciclo:** semestral com 10% e anual com 20% sobre o mensal.", "",
      "## Frases curtas para campanhas", "",
      "- Aposentei! Jurídico: \"Do CNIS à petição, sem digitar duas vezes.\"",
      "- Aposentei! Contador: \"Folha, eSocial e previdência dos seus clientes num lugar só.\"",
      "- Aposentei! Empresa: \"Venda, estoque, OS e folha no mesmo app — até sem internet.\"", ""]

md = "\n".join(L)
(OUT / "Aposentei_Perfis_Marketing.md").write_text(md, encoding="utf-8")

# PDF simples a partir do Markdown
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle  # noqa: E402
from reportlab.lib import colors as rc  # noqa: E402
import re  # noqa: E402

st = getSampleStyleSheet()
fmt = lambda t: re.sub(r"_(.+?)_", r"<i>\1</i>", re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t.replace("&", "&amp;").replace("<", "&lt;")))
story, tab = [], []
def fecha_tab():
    global tab
    if tab:
        t = Table([[Paragraph(fmt(c_), st["BodyText"]) for c_ in r] for r in tab], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, rc.grey), ("BACKGROUND", (0, 0), (-1, 0), rc.HexColor("#E8EEF9")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.extend([t, Spacer(1, 8)])
        tab = []
for ln in L:
    if ln.startswith("|"):
        if not set(ln.replace("|", "").strip()) <= set("-"):
            tab.append([x.strip() for x in ln.strip("|").split("|")])
        continue
    fecha_tab()
    if ln.startswith("# "):
        story.append(Paragraph(fmt(ln[2:]), st["Title"]))
    elif ln.startswith("## "):
        story.append(Paragraph(fmt(ln[3:]), st["Heading1"]))
    elif ln.startswith("### "):
        story.append(Paragraph(fmt(ln[4:]), st["Heading3"]))
    elif ln.startswith("- "):
        story.append(Paragraph("• " + fmt(ln[2:]), st["BodyText"]))
    elif ln.strip():
        story.append(Paragraph(fmt(ln), st["BodyText"]))
    else:
        story.append(Spacer(1, 4))
fecha_tab()
SimpleDocTemplate(str(OUT / "Aposentei_Perfis_Marketing.pdf"), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                  title="Aposentei! — Perfis, serviços e valores").build(story)
print("ok", len(md))
