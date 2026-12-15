"""Auditoria (briefing v1.0, dez/2026): inventário, saúde financeira, uso e confirmação de valores. Somente leitura.
Uso: python scripts/auditoria_relatorio.py /caminho/saida.docx — mede o banco do ambiente onde roda (MONGO_URL)."""
import csv
import os
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
from pymongo import MongoClient  # noqa: E402
import docx  # noqa: E402
from core import compat, custos as C, precos as P, servicos as S  # noqa: E402
import cobranca as cob  # noqa: E402

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
DADOS = Path(__file__).resolve().parents[1] / "data"
NM = "não medido"


def csv_slugs(nome):
    out = defaultdict(list)
    p = DADOS / nome
    if p.is_file():
        txt = p.read_text(encoding="utf-8-sig")
        sep = "\t" if "\t" in txt.splitlines()[0] else ","
        for r in csv.DictReader(txt.splitlines(), delimiter=sep):
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            if r.get("slug"):
                out[r.get("perfil") or "contabil"].append(r["slug"])
    return out


def main(saida):
    d = docx.Document()
    d.add_heading("Aposentei! — Relatório de auditoria e organização", 0)
    d.add_paragraph("Data: 15/12/2026. Fonte: código do repositório e banco do ambiente de prévia (preview). "
                    "O construtor não tem acesso ao banco de produção: todo número de uso, custo e receita abaixo é da prévia, que tem contas de teste. "
                    "Para medir produção, rode este mesmo script (backend/scripts/auditoria_relatorio.py) no servidor publicado.")

    def tabela(cab, linhas):
        t = d.add_table(rows=1, cols=len(cab))
        t.style = "Light Grid Accent 1"
        for i, c in enumerate(cab):
            t.rows[0].cells[i].text = str(c)
        for ln in linhas:
            cells = t.add_row().cells
            for i, c in enumerate(ln):
                cells[i].text = str(c)

    # ---------------- 1. Inventário
    d.add_heading("1. Inventário do catálogo real", 1)
    v1, v2 = csv_slugs("catalogo_v1.csv"), csv_slugs("catalogo_contabil_v2.csv")
    reg = {p: [s.slug for s in S.CATALOGO if p in s.perfis] for p in S.PERFIS}
    carga = {p: [i["slug"] for i in cob.CATALOGO.get(p, [])] for p in S.PERFIS}
    tela = {p: [i["slug"] for i in compat.prateleira(p)] for p in ("escritorio", "contabil", "empresa")}
    d.add_paragraph("Após a Correção v3.0, a tela (aba Serviços, /api/catalogo e /api/espaco/servicos) lê de core/compat.py, que parte do registro core/servicos.py. "
                    "Os CSV continuam alimentando os detalhes de motor (nível, saída permitida, créditos da carga). GRUPOS e catalogo.prateleira() foram removidos.")
    tabela(["Perfil", "catalogo_v1.csv", "catalogo_contabil_v2.csv", "Carga (catalogo.carregar)", "Registro (core/servicos)", "Tela (compat)"],
           [[p, len(v1.get(p, [])), len(v2.get(p, [])), len(carga[p]), len(reg[p]), len(tela.get(p, [])) if p != "consumidor" else "vitrine"] for p in S.PERFIS])
    d.add_paragraph("Serviços só no registro (não estão na carga dos CSV): são as funções do espaço, que não usam motor de IA:")
    tabela(["Perfil", "Slug", "Nome", "Etapa"], [[p, s, S.obter(s).nome_em(p), S.obter(s).etapa] for p in S.PERFIS for s in reg[p] if s not in carga[p]])
    so_carga = [[p, s] for p in S.PERFIS for s in carga[p] if s not in reg[p]]
    d.add_paragraph("Serviços só na carga (fora do registro): " + (", ".join(f"{p}/{s}" for p, s in so_carga) if so_carga else "nenhum."))
    div = []
    for p in S.PERFIS:
        for it in cob.CATALOGO.get(p, []):
            if it["slug"] in S.POR_SLUG and it["nome"] != S.obter(it["slug"]).nome_em(p):
                div.append([p, it["slug"], it["nome"], S.obter(it["slug"]).nome_em(p)])
    d.add_paragraph(f"Divergência de nome entre carga e registro: {len(div)} caso(s)" + (" (a carga agora recebe o nome do registro)." if not div else ":"))
    if div:
        tabela(["Perfil", "Slug", "Carga", "Registro"], div)
    d.add_paragraph("Divergência de etapa: o registro tem uma etapa por slug, igual em todos os perfis (o import recusa divergência). Emissão de NFS-e, Consulta Receita e Integra Contador passaram da etapa 6 para a 5.")
    usados = Counter(x.get("servico") for x in db.consumos.find({}, {"_id": 0, "servico": 1}))
    usados.update(x.get("servico") for x in db.ai_custos.find({}, {"_id": 0, "servico": 1}))
    nunca = [[s.slug, s.nome, ", ".join(s.perfis)] for s in S.CATALOGO if not usados.get(s.slug)]
    d.add_paragraph(f"Serviços nunca usados na prévia (consumos + custos de IA): {len(nunca)} de {len(S.CATALOGO)}. Data de criação: {NM} (o registro não guarda data).")
    tabela(["Slug", "Nome", "Perfis"], nunca)
    d.add_paragraph("Uso por serviço na prévia (contas de teste, não representa clientes):")
    tabela(["Serviço", "Registros"], [[k or "?", n] for k, n in usados.most_common(20)])

    # ---------------- 2. Saúde financeira
    d.add_heading("2. Saúde financeira", 1)
    regs = list(db.ai_custos.find({}, {"_id": 0}))
    if regs:
        tot = sum(Decimal(str(r.get("custo_brl") or 0)) for r in regs)
        por = defaultdict(lambda: [Decimal("0"), 0])
        for r in regs:
            por[r.get("servico") or "?"][0] += Decimal(str(r.get("custo_brl") or 0))
            por[r.get("servico") or "?"][1] += 1
        pc = C.brl(tot / len(regs))
        d.add_paragraph(f"Custo real de IA (coleção ai_custos, custo gravado em reais por chamada): {len(regs)} chamadas, total R$ {C.brl(tot)}, "
                        f"R$ {pc} por chamada. Modelo assume R$ 0,60: {'ACIMA do modelo' if pc > Decimal('0.60') else 'dentro do modelo'}.")
        d.add_paragraph("Atenção: core/custos.medidor_ia lê os campos tokens_in/tokens_out e modelo, mas o banco grava tok_in/tok_out, model e custo_brl. "
                        "Rodado direto sobre o banco, medidor_ia devolve zero. A medição acima usa o custo_brl gravado na hora da chamada.")
        acima = [[s, n, f"R$ {C.brl(v / n)}", f"R$ {C.brl(v / n - Decimal('0.60'))}"] for s, (v, n) in sorted(por.items(), key=lambda x: -x[1][0] / x[1][1]) if v / n > Decimal("0.60")]
        d.add_paragraph(f"Serviços com custo por chamada acima de R$ 0,60: {len(acima)}.")
        if acima:
            tabela(["Serviço", "Chamadas", "Custo por chamada", "Desvio"], acima)
        tabela(["Serviço", "Chamadas", "Custo médio"], [[s, n, f"R$ {C.brl(v / n)}"] for s, (v, n) in sorted(por.items(), key=lambda x: -x[1][1])[:20]])
    else:
        d.add_paragraph("Custo real de IA: " + NM + " (sem registros em ai_custos).")
    nf = db.invoices.count_documents({})
    d.add_paragraph(f"Margem real por plano e clientes abaixo de 55%: {NM}. A coleção invoices tem {nf} documento(s) na prévia e as assinaturas são de teste; "
                    "falta faturamento real (pagamentos confirmados) cruzado com ai_custos e nfse_log por office_id.")
    salvos = ((db.app_settings.find_one({"key": "custos_fixos"}, {"_id": 0}) or {}).get("itens")) or {}
    fixos = C.com_valores(salvos)
    tabela(["Custo fixo", "Valor (R$)", "Confirmado"], [[c.rotulo, c.valor, "sim" if c.confirmado else "não"] for c in fixos])
    eq = C.equilibrio(C.MIX_PADRAO, fixos)
    d.add_paragraph(f"Custo fixo confirmado: R$ {eq['fixo_confirmado']}. Pendentes: {', '.join(eq['pendentes']) or 'nenhum'}.")
    if eq["pendentes"]:
        d.add_paragraph(f"Ponto de equilíbrio: não calculável. Faltam as faturas reais de: {', '.join(eq['pendentes'])} (preencher em Apoio > Custos fixos). "
                        f"Margem de contribuição por cliente no mix padrão: R$ {eq['margem_contribuicao']}; o equilíbrio será (soma dos fixos) ÷ esse valor.")
    else:
        d.add_paragraph(f"Ponto de equilíbrio: {eq['clientes_para_empatar']} clientes (receita R$ {eq['receita_no_equilibrio']}).")
    d.add_paragraph("Excedente cobrado x custo real: IA R$ 3,60 contra custo medido acima; nota R$ 0,99 contra R$ 0,15 (ACBr R$ 0,48 por uso da API); declaração R$ 3,90 contra R$ 0,96. "
                    "Observação: cada chamada à ACBr (inclusive consulta de status e PDF) conta como uso de nota no medidor atual.")

    # ---------------- 3. Facilidade de uso
    d.add_heading("3. Facilidade de uso", 1)
    lin = []
    for p in ("escritorio", "contabil", "empresa"):
        lst = compat.lista(p)
        trav = [i["slug"] for i in compat.prateleira(p) if i.get("travado")]
        fora = [i["slug"] for i in lst if S.abrir(p, "proprietario", i["slug"])["estado"] == "fora_do_perfil"]
        falt = {s.slug for s in S.CATALOGO if p in s.perfis} - {i["slug"] for i in lst}
        lin.append([p, len(lst), ", ".join(trav) or "nenhum", ", ".join(fora) or "nenhum", ", ".join(sorted(falt)) or "nenhum"])
    tabela(["Perfil", "Listados", "Travados (aparecem com motivo)", "Fora do perfil", "Do registro fora da lista"], lin)
    d.add_paragraph("Serviços listados que não abrem: nenhum erro ao abrir pelo registro. Funções do espaço sem motor (Consulta Receita e Integra Contador no escritório e na empresa) "
                    "aparecem travadas com o motivo: dependem da procuração eletrônica dada ao contador.")
    d.add_paragraph(f"Taxa de conclusão do primeiro serviço e tempo até o segundo: {NM}. O banco grava o consumo concluído (consumos), mas não grava o início abandonado; "
                    "falta um evento de 'serviço iniciado' por usuário para medir abandono.")
    d.add_paragraph("Acessibilidade: o tema usa corpo de 16 pt nos textos principais e botões com altura mínima de 44 a 56 pt. Há textos auxiliares de 10 a 14 pt "
                    "(contador de prazos no calendário, legendas e rótulos de pílula). Revisão tela a tela com leitor de contraste: " + NM + ".")

    # ---------------- 4. Organização proposta
    d.add_heading("4. Organização proposta", 1)
    d.add_paragraph("Ordem pelas seis etapas do registro (1. Entender o caso → 6. Fechar o financeiro), destaques primeiro em cada etapa. "
                    "Primeiro destaque: sem crédito de IA ou com o mínimo, conclusão rápida e margem positiva no pior caso.")
    prop = {"escritorio": ("diagnostico-caso", "leitura-cnis", "simulacao-aposentadoria"), "contabil": ("conferencia-enquadramento", "folha-pagamento", "auditoria-exposicao"),
            "empresa": ("gestao-caixa", "emissao-nfse", "folha-pagamento")}
    tabela(["Perfil", "Destaques hoje", "Proposta", "Justificativa"], [
        ["escritorio", ", ".join(S.DESTAQUES["escritorio"]), ", ".join(prop["escritorio"]), "Triagem e simulação não gastam crédito e concluem em minutos; a leitura do CNIS é o serviço com IA mais usado. Revisão e recurso ficam na etapa, sem destaque, até haver uso medido."],
        ["contabil", ", ".join(S.DESTAQUES["contabil"]), ", ".join(prop["contabil"]), "Enquadramento e folha não usam IA (margem segura) e dão a primeira vitória; a exposição por função usa IA e fica em terceiro."],
        ["empresa", ", ".join(S.DESTAQUES["empresa"]), ", ".join(prop["empresa"]), "Mantido: caixa e nota não gastam IA e são o uso diário da empresa."]])
    d.add_paragraph("A proposta não foi aplicada: depende da confirmação do dono e de uso real de produção (a prévia só tem contas de teste).")

    # ---------------- 5. Confirmação de valores
    d.add_heading("5. Confirmação da tabela de valores e da lógica de créditos", 1)
    tabela(["Item", "Custo (código)", "Excedente (código)", "Margem no excedente", "Débito usa o valor?"],
           [["IA", P.CUSTO["ia"], P.EXCEDENTE["ia"], P.EXCEDENTE["ia"] - P.CUSTO["ia"], "sim (precos.excedente_de)"],
            ["Nota", P.CUSTO["nota"], P.EXCEDENTE["nota"], P.EXCEDENTE["nota"] - P.CUSTO["nota"], "sim; a emissão debita a franquia de notas"],
            ["Declaração", P.CUSTO["declaracao"], P.EXCEDENTE["declaracao"], P.EXCEDENTE["declaracao"] - P.CUSTO["declaracao"], "sim; o Integra debita a franquia de declarações"]])
    lin = []
    for perfil in P.PERFIS:
        for p in P.degraus(perfil):
            f = P.franquia(perfil, p.codigo)
            cf = f.get("leituras", 0) * P.CUSTO["ia"] + f.get("notas", 0) * P.CUSTO["nota"] + f.get("declaracoes", 0) * P.CUSTO["declaracao"]
            lin.append([f"{perfil}/{p.codigo}", p.mensal, f, P.q(cf), p.orcamento, "OK" if cf <= p.orcamento and f.get("leituras", 0) > 0 else "ERRO"])
    tabela(["Plano", "Mensal", "Franquia", "Custo da franquia", "Orçamento", "Situação"], lin)
    casos = [("contabil", {"notas": 60, "declaracoes": 8}), ("contabil", {"notas": 500, "declaracoes": 50}), ("escritorio", {"leituras": 200}),
             ("empresa", {"notas": 400, "declaracoes": 30, "leituras": 50})]
    lin = []
    for perfil, cons in casos:
        r = P.cobranca(perfil, cons)
        ordem = P.degraus(perfil)
        i = next(n for n, x in enumerate(ordem) if x.codigo == r["plano"])
        teto = ordem[i + 1].mensal if i + 1 < len(ordem) else None
        lin.append([perfil, cons, r["plano"], r["cobranca"], r["excedente"], "sim" if teto is None or r["cobranca"] < teto else "NÃO"])
    tabela(["Perfil", "Consumo", "Plano", "Cobrança", "Excedente", "Abaixo do degrau seguinte?"], lin)
    d.add_paragraph("Erros de precos.valida(): " + (", ".join(P.valida()) or "nenhum."))
    d.add_paragraph("Regra 2 (franquia como orçamento): o código usa a tabela fechada FRANQUIA_TABELA aprovada pelo dono (8/38/4 no contábil Básico). "
                    "Escritório tem só IA (8, 30, 60). Empresa não tem tabela fechada e usa o MIX (30% IA, 15% declaração, 55% nota).")
    d.add_paragraph("Regra 3 com a mudança desta correção: esgotada a franquia de notas ou declarações, a próxima só sai depois que o dono autoriza o excedente do mês (Fiscal). "
                    "Autorizado, o excedente entra na fatura com o teto do plano seguinte (Regra 4 e 5).")
    subs = list(db.subscriptions.find({"plano": {"$ne": None}}, {"_id": 0, "plano": 1}))
    desc = sorted({s["plano"] for s in subs if s.get("plano") and s["plano"] not in cob.ILIMITADOS and s["plano"] not in cob.PLANOS})
    d.add_paragraph("Divergência código x banco (prévia): planos gravados em assinaturas que o código não reconhece: " + (", ".join(desc) if desc else "nenhum") + ". Produção: " + NM + ".")

    # ---------------- 6. Pendências
    d.add_heading("6. Pendências (o que não foi possível medir)", 1)
    for t in ("Todos os números de produção: o construtor só acessa a prévia. Rodar este script no servidor publicado.",
              "Margem real por cliente: falta faturamento pago cruzado com custo por office_id.",
              "Ponto de equilíbrio: faltam as faturas reais dos custos fixos pendentes.",
              "Abandono no primeiro serviço e tempo até o segundo: falta o evento de serviço iniciado.",
              "Taxa de erro de leitura do CNIS por tipo de documento: o log de leitura não separa falha por tipo.",
              "core/custos.medidor_ia precisa ler os campos que o banco grava (tok_in, tok_out, model ou custo_brl).",
              "Conflito entre os documentos: o briefing pede 'o CSV como fonte e o servicos.py gerado'; a Correção v3.0 pede o registro como fonte única do menu. "
              "Foi seguida a Correção v3.0; os CSV seguem como dados de motor."):
        d.add_paragraph(t, style="List Bullet")
    d.save(saida)
    print("relatorio:", saida)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/auditoria.docx")
