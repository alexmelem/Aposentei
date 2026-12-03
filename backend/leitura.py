"""Etapas 9 e 10: leitura por âncora (48 pontos do CNIS e 58 do PPP), gate de dado sensível, prova substituta
e análise de tempo especial. Rotas (aba 11) e matriz de agentes (aba 09, provisória) vêm da carga das bases.

Posição fixa nunca é critério (só âncora). Ausência vira não verificável. Ausência de PPP nunca encerra o caso.
Agente fora da matriz é erro declarado, nunca lista vazia. Assinatura ilegível não é assinatura ausente.
"""
from datetime import date, timedelta

import protocolos

ESTADOS_LEITURA = ("ok", "falha", "impedido", "nao_verificavel")
import unicodedata

import bases as _b


def _slug(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower().strip().replace(" ", "_")


# rotas de prova substituta (aba 11, FECHADO): cada uma declara o que prova e o que não prova; nenhuma é garantida
ROTAS = [{"rota": r["codigo"], "nome": r["rota"], "prova": r["o_que_prova"], "limite": r["o_que_nao_prova"], "obtido_com": r["documento_obtido_com"]}
         for r in _b.ativos("11_rotas_prova")]
# matriz de agentes (aba 09, PROVISORIO com curadoria pendente): agente -> exige especificação da substância
_AGENTES = {_slug(r["agente"]): r for r in _b.ativos("09_matriz_agentes")}
MATRIZ = {k: r["exige_especificacao_substancia"] == "SIM" for k, r in _AGENTES.items()}
for _k in list(MATRIZ):  # aceita singular e sem o prefixo "agentes_" (ex.: solvente, biologico)
    for _al in {_k.removeprefix("agentes_"), _k.removeprefix("agentes_").rstrip("s")}:
        MATRIZ.setdefault(_al, MATRIZ[_k])
        _AGENTES.setdefault(_al, _AGENTES[_k])
PPP_CAPTURA = [f"PF-{i}" for i in range(21, 31)]  # dez pontos de captura (digitalização): não se aplicam a documento nativo


class AgenteForaDaMatriz(Exception):
    pass


def leitura(protocolo_doc: str, leituras: dict) -> dict:
    """leituras = {codigo: {"ancora": "texto âncora encontrado", "estado": ..., "confianca": "0.9"}}. Sem âncora = não verificável."""
    pts = [p for p in protocolos._pontos("documental") if p["documento"] in protocolo_doc.split("+")]
    estados = {}
    for p in pts:
        lt = leituras.get(p["codigo"]) or {}
        estados[p["codigo"]] = lt.get("estado") if (lt.get("ancora") and lt.get("estado") in ESTADOS_LEITURA) else "nao_verificavel"
    av = protocolos.avaliar("documental", estados)
    res = {c: av["estados"][c] for c in estados}
    return {"total": len(res), "estados": res, "nulos": [c for c, v in res.items() if not v]}


def gate_sensivel(consentimento: dict, hoje: date) -> bool:
    """Consulta com dado sensível só com registro válido: finalidade, aceite, sem revogação e dentro da validade."""
    c = consentimento or {}
    return bool(c.get("aceite") and c.get("finalidade") and not c.get("revogado_em") and (not c.get("valido_ate") or hoje.isoformat() <= c["valido_ate"]))


def mapa_prova(periodos: list) -> dict:
    """Para cada período sem perfil profissiográfico, as sete rotas com o limite de cada uma. O caso nunca encerra por falta de PPP."""
    out = []
    for p in periodos:
        if p.get("tem_ppp"):
            out.append({**p, "rotas": [], "situacao": "com_ppp"})
        else:
            out.append({**p, "rotas": [{**r, "garantida": False} for r in ROTAS], "situacao": "prova_substituta"})
    return {"periodos": out, "entregue": True, "encerrado_por_falta_de_ppp": False}


def agente(nome: str, especificacao: str = "") -> dict:
    a = _slug(nome)
    if a not in MATRIZ:
        raise AgenteForaDaMatriz(nome)
    if MATRIZ[a] and not (especificacao or "").strip():
        return {"agente": a, "situacao": "falta_especificacao", "exige_especificacao": True, "provisorio": _AGENTES[a]["provisorio"]}
    return {"agente": a, "situacao": "ok", "exige_especificacao": MATRIZ[a], "especificacao": especificacao or None,
            "categoria": _AGENTES[a]["categoria"], "tecnica": _AGENTES[a]["tecnica_avaliacao"], "provisorio": _AGENTES[a]["provisorio"]}


def analisar_ppp(periodos: list, natureza: str, pontos: dict) -> dict:
    """periodos: [{"inicio","fim","funcoes":[...],"agentes":[{"nome","especificacao"}]}]; pontos: {codigo: estado}; assinatura: 'presente'|'ilegivel'|'ausente'."""
    achados, analise = [], []
    ordenados = sorted(periodos, key=lambda p: p["inicio"])
    for i, p in enumerate(ordenados):
        if len(p.get("funcoes") or []) > 1:
            achados.append({"tipo": "mudanca_de_funcao_nao_separada", "periodo": f"{p['inicio']} a {p['fim']}"})
        if i and date.fromisoformat(p["inicio"]) > date.fromisoformat(ordenados[i - 1]["fim"]) + timedelta(days=1):
            achados.append({"tipo": "descontinuidade_interna", "entre": f"{ordenados[i - 1]['fim']} e {p['inicio']}"})
        analise.append({"periodo": f"{p['inicio']} a {p['fim']}", "agentes": [agente(a["nome"], a.get("especificacao", "")) for a in p.get("agentes") or []]})
    aplic = {}
    for p in protocolos._pontos("documental"):
        if p["documento"].startswith("PPP"):
            aplic[p["codigo"]] = "nao_aplicavel" if (natureza == "nativo" and p["codigo"] in PPP_CAPTURA) else (pontos.get(p["codigo"]) or "nao_verificavel")
    pedidos = [c for c, v in aplic.items() if v in ("falha", "nao_verificavel") and c not in PPP_CAPTURA]  # ponto de captura não vira pedido ao empregador
    return {"periodos": analise, "achados": achados, "pontos": aplic, "pedidos_ao_empregador": pedidos}


def assinatura(estado: str) -> str:
    return {"presente": "presente", "ilegivel": "ilegivel_presente", "ausente": "ausente"}.get(estado, "nao_verificavel")
