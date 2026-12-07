"""Etapa 7: cobrança, consumo e estorno (MongoDB, sem transação).

P2 débito condicional: a suficiência de saldo vai no filtro e o decremento no mesmo comando.
P3 idempotência: chave gravada com índice único; a repetição é detectada pelo erro de chave duplicada.
Fatura: linhas só de inserção (plano, taxa, pacote, estorno); o estorno entra como linha negativa.
"""
import asyncio
import hashlib
from datetime import datetime, timedelta, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Optional

from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

PLANOS = {  # planilha v12 (dez/2026): crédito proporcional ao preço (preço ÷ 40, mínimo 3); processo completo = 27 créditos; anual com 20% de desconto
    "escritorio": {"nome": "Plano Escritório", "creditos": 200, "assentos": 2, "casos": 7, "processos_mes": 14, "mensal": 399.0, "anual": 3830.40},
    "pro": {"nome": "Plano Pro", "creditos": 600, "assentos": 6, "casos": 22, "processos_mes": 34, "mensal": 949.0, "anual": 9110.40},
    "multi": {"nome": "Plano Multi", "creditos": 1200, "assentos": 12, "casos": 44, "processos_mes": 82, "mensal": 1549.0, "anual": 14870.40},
}
ASSENTO_EXTRA = {"escritorio": 89.0, "pro": 69.0, "multi": 59.0}  # por assento, por mês (v12)
PLANOS_ILIMITADOS = {"advogado": 2690.0, "contador": 3290.0, "empresa": 4290.0, "escritorio": 4990.0}  # só anual (v12) — venda ainda não ligada ao checkout
TAXAS = {"marca_propria": ("Marca própria", 149.0), "ia": ("Consulta de inteligência artificial (franquia de 150 por ciclo)", 129.0),
         "assento": ("Usuário adicional", 89.0)}
IA_FRANQUIA = 150
CREDITO_AVULSO = 7.0
BOAS_VINDAS = 10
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
import catalogo as _cat  # noqa: E402
CATALOGO = _cat.carregar()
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
    "office_ai_history": [([("office_id", ASCENDING), ("at", ASCENDING)], False)],
}


class SaldoInsuficiente(Exception):
    pass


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


def custo(servico: str, reaproveita: bool = False, perfil: str = "escritorio", funcoes: int = 0) -> int:
    return _cat.consumir_credito(CATALOGO, perfil, servico, reaproveita, funcoes)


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


async def garantir_boas_vindas(db, office_id: str) -> bool:
    """Dez créditos de boas-vindas uma única vez (índice único em grant_id absorve chamada concorrente)."""
    try:
        await db.credit_grants.insert_one({"grant_id": f"gr_bv_{office_id}", "office_id": office_id, "tipo": "boas_vindas", "prioridade": PRIORIDADE["boas_vindas"],
                                           "concedido": BOAS_VINDAS, "bonus": 0, "quantidade": BOAS_VINDAS, "valor_pago": 0.0, "origem": "boas_vindas",
                                           "ativo": True, "expira_em": None, "paid_at": now(), "at": now()})
        return True
    except DuplicateKeyError:
        return False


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


def montar_itens(plano: Optional[str], periodicidade: str, marca_propria: bool, ia: bool, assentos_extra: int, pacote_creditos: int) -> list:
    itens = []
    if plano:
        p = PLANOS[plano]
        itens.append({"tipo": "plano", "codigo": plano, "descricao": f"{p['nome']} ({periodicidade}) — {creditos_ciclo(plano, periodicidade)} créditos por ciclo",
                      "valor": p[periodicidade], "creditos": creditos_ciclo(plano, periodicidade), "periodicidade": periodicidade})
    if marca_propria:
        itens.append({"tipo": "taxa", "codigo": "marca_propria", "descricao": TAXAS["marca_propria"][0], "valor": TAXAS["marca_propria"][1]})
    if ia:
        itens.append({"tipo": "taxa", "codigo": "ia", "descricao": TAXAS["ia"][0], "valor": TAXAS["ia"][1]})
    for i in range(assentos_extra):
        itens.append({"tipo": "taxa", "codigo": "assento", "descricao": f"{TAXAS['assento'][0]} {i + 1}", "valor": ASSENTO_EXTRA.get(plano or "", TAXAS["assento"][1])})  # v12: preço do plano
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
        if it["tipo"] == "plano":
            anual = it["periodicidade"] == "anual"
            await conceder(db, oid, "plano", it["creditos"], round(it["valor"] / 12, 2) if anual else it["valor"],
                           f"{order_id}:{i}:1", expira_em=t + (VENCE_ANUAL if anual else VENCE_MENSAL), paid_at=t, encerra_anterior=not anual)
        elif it["tipo"] == "pacote":
            await conceder(db, oid, "pacote", it["creditos"], it["valor"], f"{order_id}:{i}", bonus=int(it.get("bonus") or 0), paid_at=t)
    if primeira:
        upd = {"office_id": oid, "status": "ativa", "atualizado_em": now()}
        plano = next((it for it in o["itens"] if it["tipo"] == "plano"), None)
        if plano:
            upd.update({"plano": plano["codigo"], "periodicidade": plano["periodicidade"], "ciclo_inicio": t, "ciclo_n": 1, "order_id": order_id,
                        "pago_ate": t + timedelta(days=365 if plano["periodicidade"] == "anual" else 30)})
        if any(it["codigo"] == "ia" for it in o["itens"]):
            upd["ia"] = {"ativa": True, "franquia": IA_FRANQUIA, "restante": IA_FRANQUIA, "ciclo": ciclo}
        if any(it["codigo"] == "marca_propria" for it in o["itens"]):
            upd["marca_propria"] = True
        await db.subscriptions.update_one({"office_id": oid}, {"$set": upd}, upsert=True)
    return o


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
