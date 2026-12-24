"""Etapa 7: cobrança, consumo e estorno (MongoDB, sem transação).

P2 débito condicional: a suficiência de saldo vai no filtro e o decremento no mesmo comando.
P3 idempotência: chave gravada com índice único; a repetição é detectada pelo erro de chave duplicada.
Fatura: linhas só de inserção (plano, taxa, pacote, estorno); o estorno entra como linha negativa.
"""
import asyncio
import hashlib
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Optional

from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

PLANOS = {  # planilha v12 (dez/2026): crédito proporcional ao preço (preço ÷ 40, mínimo 3); processo completo = 27 créditos; anual com 20% de desconto
    "escritorio": {"nome": "Plano Escritório", "creditos": 200, "assentos": 2, "casos": 7, "processos_mes": 14, "mensal": 399.0, "anual": 3830.40},
    "pro": {"nome": "Plano Pro", "creditos": 600, "assentos": 6, "casos": 22, "processos_mes": 34, "mensal": 949.0, "anual": 9110.40},
    "multi": {"nome": "Plano Multi", "creditos": 1200, "assentos": 12, "casos": 44, "processos_mes": 82, "mensal": 1549.0, "anual": 14870.40},
}
ASSENTO_EXTRA = {"escritorio": 49.90, "pro": 49.90, "multi": 49.90}  # por assento, por mês (v12)
ADICIONAL_MES = 49.90  # dez/2026: cada serviço adicional custa o valor da menor assinatura (Básico), por mês
TAXAS = {"marca_propria": ("White Label (marca própria)", ADICIONAL_MES), "ia": ("Adicional de IA: usar os serviços conversando com a IA (150 conversas por mês)", ADICIONAL_MES),
         "assento": ("Usuário extra", 49.90),
         "folha": ("Folha de pagamento: adicional da Assinatura (cadastro, cálculo, documentos e envio ao cliente)", ADICIONAL_MES)}
TAXAS["peca"] = ("Peças judiciais: adicional da Assinatura (minutas de peças para os casos)", ADICIONAL_MES)
FOLHA_KINDS = ("escritorio", "contabil", "empresa")  # dez/2026: o mesmo escritório para todos os perfis
PECA_KINDS = ("escritorio", "contabil", "empresa")  # dez/2026: à venda para todos; a minuta completa exige OAB (sem OAB vira relatório simplificado)  # adicional de peça judicial: só na assinatura jurídico (advogado e escritório)
TESTE_PLANO = {"escritorio": "ilim_escritorio", "contabil": "ilim_contador", "empresa": "ilim_empresa"}  # link de teste de 24 h  # adicional da folha: só na assinatura do contador e da empresa
IA_FRANQUIA = 150
CREDITO_AVULSO = 9.98  # v4: preço de 1 crédito nos pacotes adicionais (5 por R$ 49,90)
# dez/2026 (v3): todos os perfis com as mesmas três assinaturas — Básico R$ 69,90, Intermediário R$ 149,90 e Pró R$ 229,90 por mês
# (anual = tabela × 12 × 0,80). Uso de IA limitado por créditos, com pacote adicional. No Pró, marca própria e peças adicionais já vêm incluídas.
# dez/2026 (especificação v1.0): planos profissionais vêm de core/precos.py (autoridade única de preço); o consumidor segue na tabela própria
from core import precos as _P  # noqa: E402
from core import servicos as _S  # noqa: E402
NIVEIS = (("", "Básico", 479.04, 1, 1), ("_inter", "Intermediário", 1439.04, 3, 3), ("_pro", "Pró", 2207.04, 5, 5))  # consumidor: sufixo, nome, anual, x créditos, assentos
BASE_KIND = {"ilim_consumidor": "consumidor", "ilim_escritorio": "escritorio", "ilim_contador": "contabil", "ilim_empresa": "empresa"}
SUFIXO = {"basico": "", "inter": "_inter", "pro": "_pro", "volume": "_volume"}
NOME_NIVEL = {"basico": "Básico", "inter": "Intermediário", "pro": "Pró", "volume": "Volume"}
ILIMITADOS = {f"ilim_consumidor{suf}": {"nome": f"Assinatura {nome}", "nivel": nome, "assentos": 1, "anual": anual, "assento_extra": 0.0, "kind": "consumidor", "multiplo": m, "legado": True}  # dez/2026: pessoa física fora da venda
              for suf, nome, anual, m, ass in NIVEIS}
for _b, _k in BASE_KIND.items():
    if _k == "consumidor":
        continue
    for _pl in _P.degraus(_k):
        ILIMITADOS[f"{_b}{SUFIXO[_pl.codigo]}"] = {"nome": f"Assinatura {NOME_NIVEL[_pl.codigo]}", "nivel": NOME_NIVEL[_pl.codigo], "assentos": _pl.assentos,
                                                  "legado": _pl.codigo == "volume",  # dez/2026: Volume saiu da venda; quem já paga segue até o fim do ciclo
                                                  "anual": float(_P.preco(_k, _pl.codigo, "anual")["total"]), "assento_extra": float(_P.ASSENTO_EXTRA), "kind": _k,
                                                  "codigo": _pl.codigo, "franquia": _P.franquia(_k, _pl.codigo), "oabs": _P.oabs_do_plano(_pl.codigo)}
# assinatura antiga: quem já paga segue no valor até o fim do ciclo; na renovação passa para a nova (com aviso)
ILIMITADOS["ilim_advogado"] = {"nome": "Assinatura Advogado (antiga)", "assentos": 1, "anual": 2690.0, "assento_extra": 199.0, "kind": "escritorio", "legado": True, "multiplo": 1}
LEGADO_PARA = {"ilim_advogado": "ilim_escritorio", **{k: "ilim_escritorio" for k in ("escritorio", "pro", "multi")}}
LEGADO_PARA.update({"ilim_contador_volume": "ilim_contador_pro", "ilim_empresa_volume": "ilim_empresa_pro"})  # dez/2026: Volume renova como Pró
INCLUI_PRO = ("marca_propria", "peca")  # já vêm na assinatura Pró


def plano_renovacao(plano: Optional[str]) -> Optional[str]:
    return LEGADO_PARA.get(plano or "", plano)


def eh_pro(plano: Optional[str]) -> bool:
    return bool(plano) and (plano.endswith("_pro") or plano.endswith("_volume")) and plano in ILIMITADOS
CICLOS = {"mensal": (1, 0), "semestral": (6, 10), "anual": (12, 20)}  # dez/2026: semestral −10% e anual −20% como incentivo para ciclos longos
CICLOS_ANTIGOS = {"trimestral": (3, 10)}  # só para quem já paga trimestral: na renovação passa para o mensal
_ciclo = lambda c: CICLOS.get(c) or CICLOS_ANTIGOS[c]  # meses e desconto (%) sobre o preço de tabela
# uso justo (dez/2026): "Assinatura" = acesso a qualquer serviço do perfil sem cobrar por serviço; o processamento com IA tem limite mensal
# por uso de dados. Passou do limite: pacote de usos adicionais, a preço proporcional ao plano (tabela mensal ÷ limite).
LIMITE_MES: dict = {}  # créditos por mês, calculados abaixo pelo catálogo (o maior serviço do consumidor cabe 1, 3 ou 5 vezes)
PF_PLANOS = ("ilim_consumidor", "ilim_consumidor_inter", "ilim_consumidor_pro")
PACOTES_PF = (397, 794, 1191)  # créditos adicionais do consumidor, ao preço proporcional do plano
TOLERANCIA_DIAS_UTEIS = 5  # atraso maior que 5 dias úteis bloqueia o uso de serviços (entrar, ver e baixar continuam)
_C = Decimal("0.01")


def preco_uso(plano: str) -> float:
    if ILIMITADOS.get(plano, {}).get("codigo"):  # profissional: o uso além da franquia é o excedente de IA de core/precos
        return float(_P.EXCEDENTE["ia"])
    return round(tabela_mensal(plano) / LIMITE_MES[plano], 2)


def pacotes_uso(plano: Optional[str]) -> list:
    if plano not in LIMITE_MES:
        return []
    return [{"creditos": n, "usos": n, "valor": valor_pacote(plano, n), "desconto_pct": d, "unitario": round(valor_pacote(plano, n) / n, 2)} for n, d in PACOTES_AVULSOS.items()]


def inicio_mes(t: Optional[datetime] = None) -> datetime:
    """Primeiro dia do mês corrente no horário de Brasília (o limite de uso zera todo mês)."""
    b = (t or now()) - timedelta(hours=3)
    return datetime(b.year, b.month, 1, 3, tzinfo=timezone.utc)


def tabela_mensal(plano: str) -> float:
    """Preço de tabela = total anual aprovado ÷ 0,80 ÷ 12, arredondado a 2 casas (é o preço do ciclo mensal)."""
    return float((Decimal(str(ILIMITADOS[plano]["anual"])) / Decimal("0.8") / 12).quantize(_C, rounding=ROUND_HALF_UP))


def preco_ciclo(plano: str, ciclo: str) -> dict:
    """Preço no ciclo = tabela × (1 − desconto); total = preço × meses; no anual o total é o valor aprovado, fechado."""
    meses, d = _ciclo(ciclo)
    anual = ILIMITADOS[plano]["anual"]
    pm = float((Decimal(str(tabela_mensal(plano))) * (100 - d) / 100).quantize(_C, rounding=ROUND_HALF_UP))
    total = anual if ciclo == "anual" else round(pm * meses, 2)
    return {"ciclo": ciclo, "meses": meses, "desconto": d, "por_mes": round(anual / 12, 2) if ciclo == "anual" else pm, "total": total}


def dias_do_ciclo(ciclo: str) -> int:
    return 365 if _ciclo(ciclo)[0] == 12 else 30 * _ciclo(ciclo)[0]


def troca_plano(sub: dict, plano: str, ciclo: str, agora: Optional[datetime] = None) -> dict:
    """Troca no meio do ciclo (só para plano maior ou ciclo mais longo): os dias que sobram do plano atual viram desconto no novo."""
    agora = agora or now()
    cur, cc = sub.get("plano"), sub.get("periodicidade")
    if not (sub.get("ilimitado") and sub.get("status") == "ativa" and cur in ILIMITADOS and (cc in CICLOS or cc in CICLOS_ANTIGOS) and sub.get("pago_ate")):
        return {"troca": False}
    if plano == cur and ciclo == cc:
        return {"troca": False, "renovacao_antecipada": True}
    maior = tabela_mensal(plano) > tabela_mensal(cur) or (plano == cur and CICLOS[ciclo][0] > _ciclo(cc)[0])
    novo = preco_ciclo(plano, ciclo)["total"]
    restante = max(0.0, (_aware(sub["pago_ate"]) - agora).total_seconds() / 86400)
    saldo = round(preco_ciclo(cur, cc)["total"] * min(restante, dias_do_ciclo(cc)) / dias_do_ciclo(cc), 2)
    credito = min(novo, saldo)
    # saldo maior que o preço do novo ciclo: a sobra vira dias a mais no plano novo (nada do que foi pago se perde)
    dias_bonus = int((saldo - credito) / (novo / dias_do_ciclo(ciclo))) if saldo > novo else 0
    return {"troca": True, "permitida": maior, "motivo": None if maior else "Plano menor ou ciclo mais curto só na renovação.",
            "de": {"plano": cur, "nome": ILIMITADOS[cur]["nome"], "ciclo": cc}, "para": {"plano": plano, "nome": ILIMITADOS[plano]["nome"], "ciclo": ciclo},
            "dias_restantes": round(restante), "credito": credito, "preco_novo": novo, "a_pagar": round(novo - credito, 2), "dias_bonus": dias_bonus}


def ilimitados_para(kind: Optional[str] = None) -> list:
    return [{"plano": k, **p, "tabela_mensal": tabela_mensal(k), "ciclos": [preco_ciclo(k, c) for c in CICLOS],
             "limite_mes": LIMITE_MES[k], "preco_uso": preco_uso(k), "pacotes_uso": pacotes_uso(k)}
            for k, p in ILIMITADOS.items() if kind in (None, p["kind"]) and not p.get("legado")]


def assentos_do_plano(plano: Optional[str]) -> int:
    return (ILIMITADOS.get(plano or "") or PLANOS.get(plano or "") or PLANOS["escritorio"])["assentos"]


def preco_assento_extra(plano: Optional[str]) -> float:
    return ILIMITADOS[plano]["assento_extra"] if plano in ILIMITADOS else ASSENTO_EXTRA.get(plano or "", TAXAS["assento"][1])


def dias_uteis_atraso(venc: date, hoje: date) -> int:
    """Dias úteis (segunda a sexta) depois do vencimento, até hoje."""
    n, d = 0, venc
    while d < hoje:
        d += timedelta(days=1)
        n += d.weekday() < 5
    return n


TESTE_GRATIS = {"escritorio": "leitura-cnis", "contabil": "conferencia-evento-folha", "empresa": "auditoria-exposicao"}  # 1 uso sem custo por espaço
DESISTENCIA_DIAS = 7
MULTA_CANCELAMENTO = 30  # por cento do residual do plano ou dos créditos, no cancelamento após 7 dias
CREDITOS_POR_CASO = 27  # v12: CNIS (3) + vínculos (9) + projeção (15)
VENCE_MENSAL = timedelta(days=30)  # plano mensal: o crédito vence quando começa o próximo ciclo
VENCE_ANUAL = timedelta(days=60)   # plano anual: o crédito de cada mês vence em 2 ciclos
ANUAL_ACRESCIMO = Decimal("0")  # v12: o anual é 20% de desconto no preço (PLANOS[...]["anual"]), sem crédito a mais


def creditos_ciclo(plano: str, periodicidade: str) -> int:
    """AR-02: no anual, 15 a mais por 100 de crédito, arredondado para cima na menor unidade de crédito."""
    c = PLANOS[plano]["creditos"]
    return int((Decimal(c) * (1 + ANUAL_ACRESCIMO)).to_integral_value(rounding=ROUND_CEILING)) if periodicidade == "anual" else c


def exibicao_plano(plano: str, periodicidade: str) -> dict:
    """AR-05: casos completos primeiro e o excedente como crédito adicional; fração de caso nunca aparece."""
    p = PLANOS[plano]
    por_caso = CREDITOS_POR_CASO
    cr = creditos_ciclo(plano, periodicidade)
    casos, extra = divmod(cr, por_caso)
    pct = extra * 100 // por_caso  # o texto mostra o crédito que de fato é concedido
    return {"casos_completos": casos, "credito_adicional": extra, "credito_adicional_texto": f"mais crédito equivalente a {pct} por cento de um caso" if extra else None,
            "creditos": cr, "mensal": p["mensal"], "anual": p["anual"], "parcela_anual": round(p["anual"] / 12, 2)}


PACOTES = {50: 199.0, 150: 499.0, 400: 1199.0}  # v12: validade de 12 meses


# valores editáveis pelo admin (página de valores): planos por nível, usuários extras, adicionais e pacotes de IA
EXTRAS_EDITAVEIS = ("marca_propria", "peca", "folha", "ia")


def precos_atuais() -> dict:
    nivel = {p["nivel"]: k for k, p in ILIMITADOS.items() if p.get("kind") == "escritorio" and not p.get("legado")}
    return {"planos": {n: tabela_mensal(k) for n, k in nivel.items()},
            "descontos": {c: d for c, (_, d) in CICLOS.items()},
            "usuario_extra": ILIMITADOS[nivel["Básico"]]["assento_extra"],
            "extras": {k: {"nome": TAXAS[k][0].split(":")[0], "valor": TAXAS[k][1]} for k in EXTRAS_EDITAVEIS},
            "pacotes_ia": {str(n): v for n, v in PACOTES_IA.items()}}


def _valor(v, minimo: float) -> float:
    import math
    x = float(v)
    if not math.isfinite(x) or x < minimo or x > 100000:
        raise ValueError("valor_invalido")
    return round(x, 2)


def aplicar_precos(p: dict) -> None:
    """Aplica os valores salvos pelo admin. Confere tudo antes (ou aplica tudo, ou nada). O anual = mensal × 12 com 20% de desconto."""
    niveis = {pl.get("nivel") for pl in ILIMITADOS.values() if not pl.get("legado")}
    planos = {n: _valor(v, 0.01) for n, v in (p.get("planos") or {}).items() if n in niveis}
    extra = None if p.get("usuario_extra") is None else _valor(p["usuario_extra"], 0)
    extras = {k: _valor(v, 0) for k, v in (p.get("extras") or {}).items() if k in EXTRAS_EDITAVEIS}
    pacotes = {int(n): _valor(v, 0.01) for n, v in (p.get("pacotes_ia") or {}).items() if int(n) in PACOTES_IA}
    for nome, m in planos.items():
        for pl in ILIMITADOS.values():
            if pl.get("nivel") == nome and not pl.get("legado") and not pl.get("codigo"):  # profissional: só core/precos define preço
                pl["anual"] = round(m * 12 * 0.8, 2)  # tabela_mensal() devolve exatamente o mensal informado
    if extra is not None:
        for pl in ILIMITADOS.values():
            if pl.get("kind") != "consumidor" and not pl.get("legado"):
                pl["assento_extra"] = extra
        TAXAS["assento"] = (TAXAS["assento"][0], extra)
    for k, v in extras.items():
        TAXAS[k] = (TAXAS[k][0], v)
    PACOTES_IA.update(pacotes)  # só o consumidor; o profissional segue o excedente de core/precos
import catalogo as _cat  # noqa: E402
CATALOGO = _cat.carregar()
ATO_NOVO = {"Projetar o resultado": "Planejar a aposentadoria", "Agir": "Pedir e recorrer"}  # dez/2026: nomes mais claros dos grupos
for _it in CATALOGO.get("consumidor", []):
    _it["ato"] = ATO_NOVO.get(_it.get("ato") or "", _it.get("ato"))
    if _it.get("slug") == "acompanhamento-caso" and _it.get("modelo") == "assinatura":  # v4: entra na assinatura, sem mensalidade à parte
        _it.update(modelo="avulso", preco_centavos=_it.get("preco_mensal_centavos") or 1990, preco_mensal_centavos=None, preco_anual_centavos=None)
# créditos do consumidor seguem o serviço mais caro do catálogo: Básico cabe 1 vez por mês, Intermediário 3 e Pró 5
MAIOR_PF = max((int(round((i.get("preco_centavos") or 0) / 100)) for i in CATALOGO.get("consumidor", []) if i.get("modelo") == "avulso"), default=147)
# profissional: a mesma regra no crédito do perfil — o serviço de maior crédito cabe 1 (Básico), 3 (Intermediário) ou 5 (Pró) vezes por mês
MAIOR_KIND = {"consumidor": MAIOR_PF, **{k: max((int(i.get("creditos") or 0) for i in CATALOGO.get(k, [])), default=27) for k in ("escritorio", "contabil", "empresa")}}
# dez/2026 (v4): sem compra avulsa. Todas as contas: Básico 5, Intermediário 10 e Pró 20 créditos de IA por mês (não acumulam);
# cada serviço que usa IA gasta 1 crédito; serviço só de cálculo não gasta.
CREDITOS_NIVEL = {"Básico": 5, "Intermediário": 10, "Pró": 20}
# profissional: créditos de IA do mês = leituras da franquia do plano (core/precos.franquia); consumidor segue 5/10/20
LIMITE_MES.update({k: (p["franquia"].get("leituras", 0) if p.get("franquia") is not None else CREDITOS_NIVEL.get(p.get("nivel") or "", 5)) for k, p in ILIMITADOS.items()})
# link interno da equipe: 30 dias grátis com créditos limitados ao ofertado (1 do "mês" + o restante em usos extras, que não renovam)
TESTE30 = {k: f"teste30_{k}" for k in TESTE_PLANO}
for _k, _pk in TESTE30.items():
    ILIMITADOS[_pk] = {**ILIMITADOS[TESTE_PLANO[_k]], "nome": "Teste grátis (30 dias)", "legado": True, "teste": True}
    LIMITE_MES[_pk] = 1
PACOTES_IA = {5: 49.90, 10: 99.80, 20: 199.60}  # consumidor: pacote adicional de créditos de IA (vale no mês da compra)
PACOTES_PROF = {n: float(_P.q(_P.EXCEDENTE["ia"] * n)) for n in (5, 10, 20)}  # profissional: excedente de IA de core/precos (R$ 3,60 por leitura)


# dez/2026 (v13): créditos avulsos iguais para todos os planos — R$ 5,00 cada, com desconto nos pacotes grandes; valem 12 meses
CREDITO_UNIT = 5.00
PACOTES_AVULSOS = {5: 0, 10: 0, 20: 0, 50: 3, 100: 5, 500: 7, 1000: 10}  # créditos: % de desconto
PACOTE_VALIDADE = timedelta(days=365)


def valor_pacote(plano: Optional[str], n: int) -> float:
    return float((Decimal(str(CREDITO_UNIT)) * n * (100 - PACOTES_AVULSOS[n]) / 100).quantize(_C))


async def debitar_extra(db, office_id: str, n: int, motivo: str) -> str:
    """Passou dos créditos do mês: usa primeiro os créditos antigos (sem vencimento) e depois o pacote avulso que vence antes. Sem saldo: LimiteUso."""
    r = await db.subscriptions.update_one({"office_id": office_id, "usos_extras": {"$gte": n}}, {"$inc": {"usos_extras": -n}})
    if r.modified_count:
        return "ilimitado_extra"
    t = now()
    q = {"office_id": office_id, "tipo": "pacote", **_vigente(t)}
    tot = sum([int(x.get("quantidade") or 0) async for x in db.credit_grants.find(q, {"_id": 0, "quantidade": 1})])
    if tot < n:
        raise LimiteUso()
    gs = []  # o saldo pode estar em mais de um pacote: tira 1 de cada vez, do que vence antes
    for _ in range(n):
        g = await db.credit_grants.find_one_and_update({**q, "quantidade": {"$gte": 1}}, {"$inc": {"quantidade": -1}}, sort=[("expira_em", 1), ("at", 1)])
        if not g:  # outra chamada levou o saldo no meio: devolve o que já tirou
            for x in gs:
                await db.credit_grants.update_one({"grant_id": x}, {"$inc": {"quantidade": 1}})
            raise LimiteUso()
        gs.append(g["grant_id"])
    for x in gs:
        await db.credit_usos_extra.insert_one({"office_id": office_id, "grant_id": x, "motivo": motivo, "em": t})
    return "ilimitado_pacote"
PACOTES_PF = (MAIOR_PF, 2 * MAIOR_PF, 3 * MAIOR_PF)
DESCONTO_ANUAL_CONSUMIDOR = 15  # cliente (pessoa física): o anual é 15% de desconto sobre 12 mensalidades; crédito a mais é só nos planos profissionais
for _it in CATALOGO.get("consumidor", []):
    if _it.get("modelo") == "assinatura" and _it.get("preco_mensal_centavos"):
        _it["preco_anual_centavos"] = _it["preco_mensal_centavos"] * 12 * (100 - DESCONTO_ANUAL_CONSUMIDOR) // 100
        _it["desconto_anual"] = DESCONTO_ANUAL_CONSUMIDOR
CUSTOS = {it["slug"]: it["creditos"] for it in CATALOGO["escritorio"] + CATALOGO["empresa"]}  # crédito vem do CSV
PRIORIDADE = {"plano": 0, "boas_vindas": 1, "pacote": 2}  # crédito do plano é consumido antes do pacote
MOTIVOS = ("desistencia", "falha_tecnica", "falha_leitura", "resultado_negativo")

INDEXES = {
    "credit_grants": [("grant_id", True), ([("office_id", ASCENDING), ("ativo", ASCENDING), ("prioridade", ASCENDING)], False)],
    "consumos": [([("office_id", ASCENDING), ("key", ASCENDING)], True)],
    "invoice_lines": [("key", True), ([("office_id", ASCENDING), ("ciclo", ASCENDING)], False)],
    "billing_orders": [("order_id", True), ("asaas_payment_id", False)],
    "subscriptions": [("office_id", True)],
    "baas_contas": [("office_id", True), ("asaas_id", False)],
    "baas_eventos": [("event_id", True)],
    "baas_transacoes": [("asaas_id", False), ([("office_id", ASCENDING), ("em", ASCENDING)], False)],
    "baas_previas": [("codigo", True)],
    "teste_gratis": [("office_id", True)],
    "cobranca_avisos": [("key", True)],
    "folha_competencias": [([("office_id", ASCENDING), ("empresa_id", ASCENDING), ("competencia", ASCENDING)], True)],
    "folha_funcionarios": [([("office_id", ASCENDING), ("empresa_id", ASCENDING)], False)],
    "ai_custos": [("mes", False), ("at", False)],
    "ilim_pf_usos": [([("user_id", ASCENDING), ("slug", ASCENDING), ("mes", ASCENDING)], True)],
    "office_ai_history": [([("office_id", ASCENDING), ("at", ASCENDING)], False)],
}


class SaldoInsuficiente(Exception):
    pass


AO_USO_80 = None  # aviso ao chegar a 80% do limite do mês (o servidor liga o e-mail)


class LimiteUso(Exception):
    """Limite mensal de uso com IA do plano atingido e sem usos adicionais."""


class Bloqueado(Exception):
    """Assinatura com atraso acima da tolerância: uso de serviço recusado até o pagamento."""


class FranquiaEsgotada(Exception):
    pass


class SemEstorno(Exception):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def ciclo_de(d: datetime) -> str:
    return d.strftime("%Y-%m")


def centavos_cliente(v: Decimal) -> float:
    """Arredondamento em centavos a favor do cliente (para cima)."""
    return float(v.quantize(Decimal("0.01"), rounding=ROUND_CEILING))


def validar_escada() -> list:
    """Escada decrescente por crédito; pacote nunca abaixo do plano de entrada; taxa nunca acima do plano mais barato."""
    erros, ordem = [], sorted(PLANOS.values(), key=lambda p: p["creditos"])
    por_credito = [p["mensal"] / p["creditos"] for p in ordem]
    if any(b >= a for a, b in zip(por_credito, por_credito[1:])):
        erros.append("escada_nao_decrescente")
    ofertas = [CREDITO_AVULSO] + [v / q for q, v in sorted(PACOTES.items())] + por_credito
    if any(b >= a for a, b in zip(ofertas, ofertas[1:])):
        erros.append("escada_nao_decrescente")
    if min([CREDITO_AVULSO] + [v / q for q, v in PACOTES.items()]) < por_credito[0]:
        erros.append("pacote_abaixo_do_plano_de_entrada")
    if any(v > ordem[0]["mensal"] for _, v in TAXAS.values()):
        erros.append("taxa_acima_do_plano_mais_barato")
    return erros


CUSTO_LEITURA_IA = 1
# crédito de cada serviço = core/servicos.credito(slug) (derivado de usa_ia); o valor antigo do CSV fica em creditos_tabela_antiga
for _perfil, _itens in CATALOGO.items():
    for _it in _itens:
        if isinstance(_it, dict) and _it.get("slug") in _S.POR_SLUG:
            _it["creditos_tabela_antiga"] = _it.get("creditos")
            _it["usa_ia"] = _S.obter(_it["slug"]).usa_ia
            _it["etapa"] = _S.obter(_it["slug"]).etapa
            _it["ato"] = _S.obter(_it["slug"]).etapa_nome  # seção da tela = etapa de uso (1 Entender o caso … 6 Fechar o financeiro)
            _it["destaque"] = _it["slug"] in _S.DESTAQUES.get(_perfil, ())
            if _it.get("creditos") is not None:
                _it["creditos"] = _S.credito(_it["slug"])
            if _it.get("creditos_reaproveitamento") is not None:
                _it["creditos_reaproveitamento"] = _it.get("creditos") or 0
for _lst_ in CATALOGO.values():  # ordem da tela = etapa de uso (1 a 6), destaques primeiro dentro da etapa
    _lst_.sort(key=lambda i: (i.get("etapa") or 9, not i.get("destaque"), i.get("ordem") or 0))


CREDITOS_EMPRESA = {  # v6, Tabela 15 (a folha de pagamento é adicional mensal e não entra aqui)
    "auditoria-exposicao": 3, "diagnostico-passivo": 4, "mapa-envelhecimento": 2, "mapa-tecnico-tempo-especial": 2,
    "mapa-auto-infracao": 2, "tese-defensiva-auto": 3, "guia-orientacao-defesa": 3,
    "conferencia-evento-folha": 2, "conferencia-retencao": 1, "simulacao-desoneracao": 2,
    "conferencia-compensacao": 2, "planejamento-empresario": 2,
}


def custo(servico: str, reaproveita: bool = False, perfil: str = "escritorio", funcoes: int = 0) -> int:
    if servico == "crm-ia":  # CRM personalizado montado pela IA
        return 2
    if servico == "cumprimento-sentenca":  # dez/2026: leitura de cada documento do processo pela IA (o cálculo do motor é livre)
        return 1
    if servico == "ia-conversa":  # dez/2026: conversa com a IA do escritório (antes era adicional): 1 crédito por pergunta
        return 1
    if servico in ("integra-contador", "nfse"):  # pacotes de requisições (Serpro: integra_contador.REQ_POR_CREDITO; ACBr: nfse_acbr.USOS_POR_CREDITO)
        return 1
    if perfil == "empresa" and servico in CREDITOS_EMPRESA:  # Especificação v6, Tabela 15: créditos próprios do perfil empresa
        if any(i["slug"] == servico for i in CATALOGO.get("empresa", [])):
            _cat.consumir_credito(CATALOGO, perfil, servico, reaproveita, funcoes)
        return CREDITOS_EMPRESA[servico]
    _cat.consumir_credito(CATALOGO, perfil, servico, reaproveita, funcoes)  # valida (serviço existe, não está bloqueado nem provisório)
    return _S.credito(servico)  # única função de crédito: core/servicos.credito (1 se usa IA, 0 se não)


async def ensure_indexes(db):
    for coll, specs in INDEXES.items():
        for keys, unique in specs:
            await db[coll].create_index(keys if isinstance(keys, list) else [(keys, ASCENDING)], unique=unique, sparse=(keys == "asaas_payment_id"))


# ---------------------------------------------------------------- concessão
async def conceder(db, office_id: str, tipo: str, creditos: int, valor_pago: float, origem: str, bonus: int = 0,
                   expira_em: Optional[datetime] = None, paid_at: Optional[datetime] = None, encerra_anterior: bool = True) -> dict:
    """Concessão idempotente pela origem. Crédito de plano não acumula: o novo ciclo encerra o anterior."""
    gid = "gr_" + hashlib.sha256(f"{office_id}|{origem}".encode()).hexdigest()[:20]
    doc = {"grant_id": gid, "office_id": office_id, "tipo": tipo, "prioridade": PRIORIDADE[tipo], "concedido": creditos, "bonus": bonus,
           "quantidade": creditos + bonus, "valor_pago": float(valor_pago), "origem": origem, "ativo": True, "expira_em": expira_em,
           "paid_at": paid_at or now(), "at": now()}
    try:
        await db.credit_grants.insert_one(dict(doc))
    except DuplicateKeyError:
        return await db.credit_grants.find_one({"grant_id": gid}, {"_id": 0})
    if tipo == "plano" and encerra_anterior:  # mensal não acumula; anual mantém os meses anteriores até o vencimento de cada um
        await db.credit_grants.update_many({"office_id": office_id, "tipo": "plano", "ativo": True, "grant_id": {"$ne": gid}},
                                           {"$set": {"ativo": False, "encerrado_em": now(), "encerrado_por": gid}})
    return doc


async def creditos_usados_mes(db, office_id: str) -> int:
    """Créditos da assinatura já usados no mês (cada serviço consome o seu custo em créditos)."""
    r = await db.consumos.aggregate([{"$match": {"office_id": office_id, "status": "ilimitado", "at": {"$gte": inicio_mes()}}},
                                     {"$group": {"_id": None, "t": {"$sum": {"$ifNull": ["$custo_normal", 1]}}}}]).to_list(1)
    pf = await db.ilim_pf_usos.aggregate([{"$match": {"office_id": office_id, "mes": inicio_mes()}},  # serviços pessoais pagos pela assinatura deste espaço (saldo único da conta)
                                          {"$group": {"_id": None, "t": {"$sum": {"$ifNull": ["$creditos", 0]}}}}]).to_list(1)
    return (int(r[0]["t"]) if r else 0) + (int(pf[0]["t"]) if pf else 0)


def _vigente(t: datetime) -> dict:
    return {"ativo": True, "bloqueado": {"$ne": True}, "$or": [{"expira_em": None}, {"expira_em": {"$gt": t}}]}


async def saldo(db, office_id: str) -> dict:
    t = now()
    rows = await db.credit_grants.find({"office_id": office_id, **_vigente(t)}, {"_id": 0}).sort([("prioridade", 1), ("expira_em", 1), ("at", 1)]).to_list(200)
    venc = sorted(({"grant_id": r["grant_id"], "tipo": r["tipo"], "quantidade": r["quantidade"], "vence_em": r["expira_em"]} for r in rows if r.get("expira_em") and r["quantidade"] > 0),
                  key=lambda x: x["vence_em"])
    em7 = sum(v["quantidade"] for v in venc if _aware(v["vence_em"]) <= t + timedelta(days=7))
    return {"total": sum(r["quantidade"] for r in rows), "por_tipo": {k: sum(r["quantidade"] for r in rows if r["tipo"] == k) for k in PRIORIDADE}, "concessoes": rows,
            "vencimentos": venc, "vence_em_7_dias": em7}


# ---------------------------------------------------------------- débito e consumo
async def debitar(db, office_id: str, n: int) -> str:
    """Débito condicional (P2): a condição de saldo está no filtro do mesmo comando que decrementa. Sem débito parcial."""
    t = now()
    cands = await db.credit_grants.find({"office_id": office_id, "quantidade": {"$gte": n}, **_vigente(t)}, {"_id": 0, "grant_id": 1}).sort(
        [("prioridade", 1), ("expira_em", 1), ("at", 1)]).to_list(50)  # gasta primeiro o que vence antes
    for c in cands:  # a lista só ordena a tentativa; quem garante o saldo é o filtro abaixo
        r = await db.credit_grants.update_one({"grant_id": c["grant_id"], "quantidade": {"$gte": n}, **_vigente(t)}, {"$inc": {"quantidade": -n}})
        if r.modified_count:
            return c["grant_id"]
    raise SaldoInsuficiente()


def _out(c: dict, repetido: bool = False) -> dict:
    return {"key": c["key"], "status": c["status"], "servico": c.get("servico"), "creditos": c.get("creditos", 0), "grant_id": c.get("grant_id"), "repetido": repetido}


async def consumir(db, office_id: str, key: str, servico: str, reaproveita: bool = False, rascunho: bool = False, autor: Optional[str] = None,
                   perfil: str = "escritorio", funcoes: int = 0) -> dict:
    """Consumo idempotente (P3). Rascunho não consome. Saldo insuficiente não debita nada."""
    n = custo(servico, reaproveita, perfil, funcoes)
    if rascunho:
        return {"key": key, "status": "rascunho", "servico": servico, "creditos": 0, "custo_previsto": n, "repetido": False}
    doc = {"office_id": office_id, "key": key, "servico": servico, "creditos": n, "reaproveita": reaproveita, "status": "pendente", "autor": autor, "at": now()}
    sub = await db.subscriptions.find_one({"office_id": office_id}, {"_id": 0, "bloqueado": 1, "ilimitado": 1, "status": 1, "plano": 1, "teste_24h": 1, "pago_ate": 1}) or {}
    if sub.get("teste_24h") and sub.get("pago_ate") and _aware(sub["pago_ate"]) < now():
        sub = {}  # teste de 24 h acabou
    if sub.get("bloqueado"):
        raise Bloqueado()
    if sub.get("ilimitado") and sub.get("status") == "ativa":  # plano ilimitado: registra o uso, sem crédito, dentro do limite mensal
        prev = await db.consumos.find_one({"office_id": office_id, "key": key}, {"_id": 0})
        if prev:
            return _out(prev, True)
        if servico in _S.POR_SLUG and not _S.obter(servico).usa_ia:  # só cálculo: liberado na assinatura, não conta no uso de IA
            n = 0
        lim = LIMITE_MES.get(sub.get("plano"), 0)
        usados = await creditos_usados_mes(db, office_id)
        st = "ilimitado"
        if lim and usados + n > lim:  # passou dos créditos do mês: usa os créditos avulsos comprados em pacote
            st = await debitar_extra(db, office_id, n, servico)
        g = {**doc, "creditos": 0, "status": st, "custo_normal": n}
        try:
            await db.consumos.insert_one(dict(g))
        except DuplicateKeyError:
            return _out(await db.consumos.find_one({"office_id": office_id, "key": key}, {"_id": 0}), True)
        if lim and st == "ilimitado" and usados + n >= -(-lim * 8 // 10) and AO_USO_80:  # 80% do mês: um aviso por mês (deduplicado no servidor)
            import asyncio
            asyncio.get_running_loop().create_task(AO_USO_80(office_id, usados + 1, lim))
        return _out(g)
    if n and TESTE_GRATIS.get(perfil) == servico and not await db.consumos.find_one({"office_id": office_id, "key": key}, {"_id": 1}):
        try:  # primeiro uso do serviço de teste do perfil: sem custo, uma única vez por espaço (índice único em office_id)
            await db.teste_gratis.insert_one({"office_id": office_id, "servico": servico, "key": key, "autor": autor, "at": now()})
            g = {**doc, "creditos": 0, "status": "teste_gratis", "custo_normal": n}
            await db.consumos.insert_one(dict(g))
            return _out(g)
        except DuplicateKeyError:
            pass
    try:
        await db.consumos.insert_one(dict(doc))
    except DuplicateKeyError:
        # recusado antes (sem saldo) pode tentar de novo: a retomada é uma troca atômica de estado, só uma chamada vence
        doc = await db.consumos.find_one_and_update({"office_id": office_id, "key": key, "status": "recusado"},
                                                     {"$set": {"status": "pendente", "creditos": n, "servico": servico, "retentado_em": now()}},
                                                     projection={"_id": 0}, return_document=ReturnDocument.AFTER)
        if not doc:
            for _ in range(30):  # a outra chamada com a mesma chave ainda está processando: devolve o resultado dela
                prev = await db.consumos.find_one({"office_id": office_id, "key": key}, {"_id": 0})
                if prev["status"] != "pendente":
                    return _out(prev, True)
                await asyncio.sleep(0.1)
            return _out(prev, True)
    try:
        gid = await debitar(db, office_id, n)
    except SaldoInsuficiente:
        await db.consumos.update_one({"office_id": office_id, "key": key, "status": "pendente"}, {"$set": {"status": "recusado", "recusado_em": now()}})
        raise
    await db.consumos.update_one({"office_id": office_id, "key": key, "status": "pendente"}, {"$set": {"status": "debitado", "grant_id": gid, "debitado_em": now()}})
    return {**_out({**doc, "status": "debitado", "grant_id": gid})}


async def devolver_uso(db, office_id: str, key: str, uso: dict) -> None:
    """Falha técnica logo após o consumo: desfaz o registro e devolve o crédito ao lugar de onde saiu."""
    c = await db.consumos.find_one_and_delete({"office_id": office_id, "key": key})
    if not c:
        return
    n = int(c.get("custo_normal") or c.get("creditos") or 0)
    if c["status"] == "ilimitado_extra":
        await db.subscriptions.update_one({"office_id": office_id}, {"$inc": {"usos_extras": n}})
    elif c["status"] == "ilimitado_pacote":
        u = await db.credit_usos_extra.find_one_and_delete({"office_id": office_id, "motivo": c.get("servico")}, sort=[("em", -1)])
        if u:
            await db.credit_grants.update_one({"grant_id": u["grant_id"]}, {"$inc": {"quantidade": n}})
    elif c["status"] == "debitado" and c.get("grant_id"):
        await db.credit_grants.update_one({"grant_id": c["grant_id"]}, {"$inc": {"quantidade": n}})


# ---------------------------------------------------------------- franquia de IA
async def ia_debitar(db, office_id: str):
    r = await db.subscriptions.update_one({"office_id": office_id, "status": "ativa", "ia.ativa": True, "ia.restante": {"$gte": 1}}, {"$inc": {"ia.restante": -1}})
    if not r.modified_count:
        raise FranquiaEsgotada()


async def ia_devolver(db, office_id: str):
    """Falha técnica na resposta: devolve a consulta da franquia."""
    await db.subscriptions.update_one({"office_id": office_id, "ia.ativa": True}, {"$inc": {"ia.restante": 1}})


# ---------------------------------------------------------------- fatura e pedido
async def lancar(db, office_id: str, ciclo: str, tipo: str, descricao: str, valor: float, key: str, ref: Optional[str] = None) -> dict:
    line = {"line_id": "ln_" + hashlib.sha256(key.encode()).hexdigest()[:16], "key": key, "office_id": office_id, "ciclo": ciclo, "tipo": tipo,
            "descricao": descricao, "valor": round(float(valor), 2), "ref": ref, "at": now()}
    try:
        await db.invoice_lines.insert_one(dict(line))
        return line
    except DuplicateKeyError:
        return await db.invoice_lines.find_one({"key": key}, {"_id": 0})


def montar_itens(plano: Optional[str], periodicidade: str, marca_propria: bool, ia: bool, assentos_extra: int, pacote_creditos: int, folha: bool = False, peca: bool = False) -> list:
    itens = []
    if plano in ILIMITADOS:
        pc = preco_ciclo(plano, periodicidade)
        itens.append({"tipo": "plano", "codigo": plano, "descricao": f"{ILIMITADOS[plano]['nome']} ({periodicidade}) — acesso a qualquer serviço do perfil", "valor": pc["total"],
                      "creditos": 0, "periodicidade": periodicidade, "meses": pc["meses"], "ilimitado": True})
    elif plano:
        p = PLANOS[plano]
        itens.append({"tipo": "plano", "codigo": plano, "descricao": f"{p['nome']} ({periodicidade}) — {creditos_ciclo(plano, periodicidade)} créditos por ciclo",
                      "valor": p[periodicidade], "creditos": creditos_ciclo(plano, periodicidade), "periodicidade": periodicidade})
    if eh_pro(plano):  # incluídos no Pró: não cobra à parte
        marca_propria = peca = False
    if marca_propria:
        itens.append({"tipo": "taxa", "codigo": "marca_propria", "descricao": TAXAS["marca_propria"][0], "valor": TAXAS["marca_propria"][1]})
    if ia:
        itens.append({"tipo": "taxa", "codigo": "ia", "descricao": TAXAS["ia"][0], "valor": TAXAS["ia"][1]})
    if peca:
        itens.append({"tipo": "taxa", "codigo": "peca", "descricao": TAXAS["peca"][0], "valor": TAXAS["peca"][1]})
    if folha:
        itens.append({"tipo": "taxa", "codigo": "folha", "descricao": TAXAS["folha"][0], "valor": TAXAS["folha"][1]})
    for i in range(assentos_extra):
        itens.append({"tipo": "taxa", "codigo": "assento", "descricao": f"{TAXAS['assento'][0]} {i + 1} (mensal)", "valor": preco_assento_extra(plano)})  # v9: preço por plano, sempre mensal
    if pacote_creditos:
        valor = PACOTES.get(pacote_creditos, round(CREDITO_AVULSO * pacote_creditos, 2))
        itens.append({"tipo": "pacote", "codigo": f"pacote_{pacote_creditos}" if pacote_creditos in PACOTES else "avulso",
                      "descricao": f"Pacote de {pacote_creditos} créditos" if pacote_creditos in PACOTES else f"{pacote_creditos} crédito(s) avulso(s)",
                      "valor": valor, "creditos": pacote_creditos})
    return itens


async def pagar_pedido(db, order_id: str) -> Optional[dict]:
    """Pagamento confirmado: lança as linhas da fatura e concede os créditos. Repetição não duplica (chaves únicas)."""
    o = await db.billing_orders.find_one_and_update({"order_id": order_id, "status": "aguardando_pagamento"}, {"$set": {"status": "pago", "paid_at": now()}},
                                                     projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    primeira = bool(o)
    o = o or await db.billing_orders.find_one({"order_id": order_id, "status": "pago"}, {"_id": 0})
    if not o:
        return None
    t, oid, ciclo = _aware(o["paid_at"]), o["office_id"], ciclo_de(_aware(o["paid_at"]))
    for i, it in enumerate(o["itens"]):
        await lancar(db, oid, ciclo, it["tipo"], it["descricao"], it["valor"], f"{order_id}:{i}", order_id)
        if it["tipo"] == "plano" and it.get("ilimitado"):
            pass  # ilimitado não concede crédito: o uso é registrado sem débito
        elif it["tipo"] == "plano":
            anual = it["periodicidade"] == "anual"
            await conceder(db, oid, "plano", it["creditos"], round(it["valor"] / 12, 2) if anual else it["valor"],
                           f"{order_id}:{i}:1", expira_em=t + (VENCE_ANUAL if anual else VENCE_MENSAL), paid_at=t, encerra_anterior=not anual)
        elif it["tipo"] == "pacote":
            await conceder(db, oid, "pacote", it["creditos"], it["valor"], f"{order_id}:{i}", bonus=int(it.get("bonus") or 0), paid_at=t,
                          expira_em=t + timedelta(days=365))  # pacote de créditos vence em 12 meses
    if primeira:
        upd = {"office_id": oid, "status": "ativa", "atualizado_em": now()}
        plano = next((it for it in o["itens"] if it["tipo"] == "plano"), None)
        adic = [it for it in o["itens"] if it["codigo"] in ("assento", "marca_propria", "ia", "folha", "peca")]
        for i, it in enumerate(o["itens"]):  # créditos avulsos: valem 12 meses e são usados depois dos créditos do mês
            if it["tipo"] == "pacote_usos" and int(it.get("usos") or 0):
                await conceder(db, oid, "pacote", int(it["usos"]), it["valor"], f"{order_id}:{i}:avulso", paid_at=t, expira_em=t + PACOTE_VALIDADE)
        sub = await db.subscriptions.find_one({"office_id": oid}, {"_id": 0}) or {}
        # renovação ou nova compra soma ao tempo já pago; na troca de plano o tempo restante já virou desconto, então começa no pagamento
        base = lambda k: t if (o.get("troca") and k == "pago_ate") else max(_aware(sub[k]), t) if sub.get(k) and sub.get("ilimitado") else t
        if plano and plano.get("ilimitado"):
            upd.update({"plano": plano["codigo"], "periodicidade": plano["periodicidade"], "ilimitado": True, "ciclo_inicio": t, "order_id": order_id,
                        "pago_ate": base("pago_ate") + timedelta(days=(365 if plano["meses"] == 12 else 30 * plano["meses"]) + int(o.get("dias_bonus") or 0)), "bloqueado": False, "aviso_cobranca": None})
        if not o.get("renovacao") and adic and (plano is None or plano.get("ilimitado")):  # compra nova soma usuários e liga a marca própria
            upd.update({"assentos_extra": int(sub.get("assentos_extra") or 0) + sum(1 for it in adic if it["codigo"] == "assento"),
                        "marca_propria": bool(sub.get("marca_propria")) or any(it["codigo"] == "marca_propria" for it in adic)})
        if adic and (plano is None or plano.get("ilimitado")):
            novo = max(base("adicionais_pago_ate"), t) + timedelta(days=30) if o.get("renovacao") else max(_aware(sub["adicionais_pago_ate"]) if sub.get("adicionais_pago_ate") else t, t + timedelta(days=30))
            upd.update({"adicionais_pago_ate": novo, "bloqueado": False, "aviso_cobranca": None})
        if o.get("renovacao"):  # pagou a cobrança em atraso: desbloqueio na hora (a régua bloqueia de novo se outra conta seguir em atraso)
            upd.update({"bloqueado": False, "aviso_cobranca": None})
        if plano and plano.get("ilimitado"):
            pass
        elif plano:
            upd.update({"plano": plano["codigo"], "periodicidade": plano["periodicidade"], "ciclo_inicio": t, "ciclo_n": 1, "order_id": order_id,
                        "pago_ate": t + timedelta(days=365 if plano["periodicidade"] == "anual" else 30)})
        if any(it["codigo"] == "ia" for it in o["itens"]):
            upd["ia"] = {"ativa": True, "franquia": IA_FRANQUIA, "restante": IA_FRANQUIA, "ciclo": ciclo}
        if sub.get("teste_24h") and plano and plano.get("ilimitado"):  # comprou depois do teste: vira assinatura normal; adicionais só os comprados
            upd["teste_24h"] = False
            upd["folha"] = {"ativa": False}
            upd["peca"] = {"ativa": False}
        if plano and plano.get("ilimitado") and eh_pro(plano["codigo"]):  # Pró: marca própria e peças adicionais incluídas
            upd["marca_propria"] = True
            upd["peca"] = {"ativa": True, "desde": (sub.get("peca") or {}).get("desde") or t, "incluida": True}
        if any(it["codigo"] == "peca" for it in o["itens"]):
            upd["peca"] = {"ativa": True, "desde": (sub.get("peca") or {}).get("desde") or t}
        if any(it["codigo"] == "folha" for it in o["itens"]):
            upd["folha"] = {"ativa": True, "desde": (sub.get("folha") or {}).get("desde") or t}
        if any(it["codigo"] == "marca_propria" for it in o["itens"]):
            upd["marca_propria"] = True
        await db.subscriptions.update_one({"office_id": oid}, {"$set": upd, **({"$unset": {"subir_para": "", "subir_em": ""}} if plano and plano.get("ilimitado") else {})}, upsert=True)
    return o


ETAPAS_ATRASO = {1: "D+1", 3: "D+3", 5: "D+5"}


async def ciclo_cobranca(db, criar, avisar, hoje: Optional[date] = None) -> int:
    """Régua da v9: D−5 aviso (e a cobrança da renovação), D0 vencimento, D+1, D+3 e D+5 lembretes; depois de 5 dias úteis, bloqueio
    do uso de serviços e cobrança diária. O plano e os adicionais (sempre mensais) têm cada um o seu vencimento; no mensal vencem juntos."""
    hoje = hoje or (now() - timedelta(hours=3)).date()
    n = 0
    async for s in db.subscriptions.find({"ilimitado": True, "status": "ativa", "teste_24h": {"$ne": True}}, {"_id": 0}):  # teste grátis não gera cobrança
        contas = [("plano", s.get("pago_ate"))]
        if s.get("periodicidade") != "mensal" and (s.get("assentos_extra") or s.get("marca_propria") or (s.get("ia") or {}).get("ativa") or (s.get("folha") or {}).get("ativa") or (s.get("peca") or {}).get("ativa")):
            contas.append(("adicionais", s.get("adicionais_pago_ate")))
        bloquear = False
        for conta, venc in contas:
            if not venc:
                continue
            vd = (_aware(venc) - timedelta(hours=3)).date()
            falta = (vd - hoje).days
            if falta > 5:
                continue
            chave = f"{s['office_id']}:{conta}:{vd.isoformat()}"
            ordem = await db.billing_orders.find_one({"renovacao_chave": chave}, {"_id": 0}) or await criar(s, conta, chave, vd)
            if not ordem or ordem.get("status") == "pago":
                continue
            atraso = dias_uteis_atraso(vd, hoje) if falta < 0 else 0
            etapa = "D-5" if falta > 0 else "D0" if falta == 0 else ETAPAS_ATRASO.get(atraso) if atraso <= TOLERANCIA_DIAS_UTEIS else "bloqueio"
            if atraso > TOLERANCIA_DIAS_UTEIS:
                bloquear = True
            for e in ([etapa] if etapa else []) + ([f"pendente:{hoje.isoformat()}"] if etapa == "bloqueio" else []):
                try:
                    await db.cobranca_avisos.insert_one({"key": f"{chave}:{e}", "office_id": s["office_id"], "etapa": e, "order_id": ordem.get("order_id"), "at": now()})
                except DuplicateKeyError:
                    continue
                await avisar(s, e.split(":")[0], ordem, vd)
                n += 1
                break  # um aviso por dia: o bloqueio no primeiro dia, a cobrança diária depois
        if bloquear and not s.get("bloqueado"):
            await db.subscriptions.update_one({"office_id": s["office_id"]}, {"$set": {"bloqueado": True, "bloqueado_em": now()}})
    return n


async def renovar_anuais(db) -> int:
    """Plano anual: a cada 30 dias concede o crédito do novo ciclo; o de cada mês vence em 2 ciclos."""
    t, n = now(), 0
    async for s in db.subscriptions.find({"status": "ativa", "periodicidade": "anual", "pago_ate": {"$gt": t}}, {"_id": 0}):
        k = int((t - _aware(s["ciclo_inicio"])).days // 30) + 1
        if k <= int(s.get("ciclo_n") or 1):
            continue
        r = await db.subscriptions.update_one({"office_id": s["office_id"], "ciclo_n": s.get("ciclo_n")}, {"$set": {"ciclo_n": k}})
        if r.modified_count:
            p = PLANOS[s["plano"]]
            await conceder(db, s["office_id"], "plano", creditos_ciclo(s["plano"], "anual"), round(p["anual"] / 12, 2), f"{s['order_id']}:0:{k}", expira_em=t + VENCE_ANUAL, paid_at=t, encerra_anterior=False)
            if (s.get("ia") or {}).get("ativa"):
                await db.subscriptions.update_one({"office_id": s["office_id"]}, {"$set": {"ia.restante": IA_FRANQUIA, "ia.ciclo": ciclo_de(t)}})
            n += 1
    return n


# ---------------------------------------------------------------- estorno
async def estornar(db, office_id: str, motivo: str, grant_id: Optional[str] = None, consumo_key: Optional[str] = None) -> dict:
    """Sem transação: grava primeiro a linha negativa com chave única e só depois ajusta o saldo; repetição nunca estorna em dobro."""
    if motivo == "resultado_negativo":
        raise SemEstorno("resultado_negativo_e_entrega")
    t, ciclo = now(), ciclo_de(now())
    if motivo in ("falha_tecnica", "falha_leitura"):
        c = await db.consumos.find_one({"office_id": office_id, "key": consumo_key, "status": {"$in": ["debitado", "estornado_falha"]}}, {"_id": 0})
        if not c:
            raise SemEstorno("consumo_nao_encontrado")
        line = await lancar(db, office_id, ciclo, "estorno", f"Devolução integral de {c['creditos']} crédito(s): {motivo.replace('_', ' ')}", 0.0,
                            f"estorno_falha:{office_id}:{consumo_key}", consumo_key)
        r = await db.consumos.update_one({"office_id": office_id, "key": consumo_key, "status": "debitado"}, {"$set": {"status": "estornado_falha", "estornado_em": t, "motivo": motivo}})
        if r.modified_count:
            await db.credit_grants.update_one({"grant_id": c["grant_id"]}, {"$inc": {"quantidade": c["creditos"]}})
        return {"tipo": "creditos", "creditos": c["creditos"], "valor": 0.0, "linha": line, "repetido": not r.modified_count}
    # desistência: congela a concessão (débito passa a recusar) antes de calcular
    g = await db.credit_grants.find_one_and_update({"grant_id": grant_id, "office_id": office_id, "tipo": {"$in": ["plano", "pacote"]}, "valor_pago": {"$gt": 0}},
                                                   {"$set": {"bloqueado": True}}, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    if not g:
        raise SemEstorno("concessao_nao_encontrada")
    key = f"estorno:{grant_id}"
    prev = await db.invoice_lines.find_one({"key": key}, {"_id": 0}) if g.get("estornado") else None
    if prev:
        return {"tipo": "valor", "valor": -prev["valor"], "linha": prev, "repetido": True}
    denom, rest = g["concedido"] + g["bonus"], g["quantidade"]  # bônus entra no denominador
    pago = Decimal(str(g["valor_pago"]))
    no_prazo = (t - _aware(g["paid_at"])) <= timedelta(days=DESISTENCIA_DIAS)
    integral = rest == denom and no_prazo
    residual = pago if integral else Decimal(str(centavos_cliente(pago * rest / denom)))  # sem desconto da taxa do meio de pagamento
    multa = Decimal(0) if no_prazo else (residual * MULTA_CANCELAMENTO / 100).quantize(Decimal("0.01"), rounding=ROUND_FLOOR)  # após 7 dias: 30% do residual
    valor = float(residual - multa)
    desc = f"Estorno {'integral' if integral else 'proporcional'}: {rest} de {denom} crédito(s) não usados" + (f" (multa de 30% do residual: R$ {multa:.2f})".replace(".", ",") if multa else "")
    line = await lancar(db, office_id, ciclo, "estorno", desc, -valor, key, grant_id)
    await db.credit_grants.update_one({"grant_id": grant_id}, {"$set": {"quantidade": 0, "ativo": False, "estornado": True, "estorno_valor": -line["valor"], "estornado_em": t}})
    return {"tipo": "valor", "valor": -line["valor"], "multa": float(multa), "residual": float(residual), "integral": integral, "restante": rest, "concedido": denom, "linha": line, "repetido": False}


async def fatura(db, office_id: str, ciclo: Optional[str] = None) -> dict:
    q = {"office_id": office_id, **({"ciclo": ciclo} if ciclo else {})}
    lines = await db.invoice_lines.find(q, {"_id": 0}).sort([("ciclo", -1), ("at", 1)]).to_list(500)
    ciclos = {}
    for ln in lines:
        c = ciclos.setdefault(ln["ciclo"], {"ciclo": ln["ciclo"], "linhas": [], "total": 0.0})
        c["linhas"].append(ln)
        c["total"] = round(c["total"] + ln["valor"], 2)
    return {"ciclos": list(ciclos.values())}
