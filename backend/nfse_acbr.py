"""ACBr API (conta da plataforma): cadastro do emitente, certificado A1, configuração e emissão de NFS-e.
Cada chamada à API custa R$ 0,48 à plataforma; o app converte em créditos (1 crédito = USOS_POR_CREDITO chamadas)."""
import os
import time

import httpx

TOKEN_URL = "https://auth.acbr.api.br/realms/ACBrAPI/protocol/openid-connect/token"
CUSTO_USO = 0.48
PRECO_CREDITO = 9.98
USOS_POR_CREDITO = int(PRECO_CREDITO // CUSTO_USO)  # 20 usos por crédito (só o custo, sem margem)
_tok: dict = {}


class AcbrErro(Exception):
    def __init__(self, status: int, mensagens: list):
        super().__init__(status)
        self.status, self.mensagens = status, mensagens


def ativo() -> bool:
    return bool(os.environ.get("ACBR_CLIENT_ID") and os.environ.get("ACBR_CLIENT_SECRET"))


def producao() -> bool:
    return (os.environ.get("ACBR_AMBIENTE") or "").lower().startswith("prod")


def base() -> str:
    return "https://prod.acbr.api.br" if producao() else "https://hom.acbr.api.br"


async def _token() -> str:
    if _tok.get("v") and time.time() < _tok["ate"] - 60:
        return _tok["v"]
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(TOKEN_URL, data={"grant_type": "client_credentials", "client_id": os.environ["ACBR_CLIENT_ID"],
                                          "client_secret": os.environ["ACBR_CLIENT_SECRET"], "scope": "empresa nfse conta"})
    if r.status_code != 200:
        raise AcbrErro(r.status_code, ["Credencial da ACBr recusada."])
    x = r.json()
    _tok.update(v=x["access_token"], ate=time.time() + int(x.get("expires_in", 300)))
    return _tok["v"]


def _msgs(r: httpx.Response) -> list:
    try:
        j = r.json()
    except ValueError:
        return [r.text[:300]] if r.text else []
    err = j.get("error") if isinstance(j, dict) else None
    out = []
    if isinstance(err, dict):
        out.append(str(err.get("message") or ""))
        out += [str(e.get("message") or e) for e in (err.get("errors") or []) if e]
    for m in (j.get("mensagens") or []) if isinstance(j, dict) else []:
        out.append(str(m.get("descricao") or m.get("mensagem") or m) if isinstance(m, dict) else str(m))
    return [m for m in out if m][:8]


async def chamar(metodo: str, caminho: str, json: dict | None = None, bruto: bool = False):
    """Uma chamada (um uso cobrado). bruto=True devolve bytes (PDF/XML)."""
    t = await _token()
    async with httpx.AsyncClient(base_url=base(), timeout=60) as c:
        r = await c.request(metodo, caminho, json=json, headers={"Authorization": f"Bearer {t}", "Accept": "*/*" if bruto else "application/json"})
    if r.status_code >= 400:
        raise AcbrErro(r.status_code, _msgs(r))
    return r.content if bruto else (r.json() if r.content else {})


async def cota() -> dict:
    """Créditos pré-pagos da conta ACBr da plataforma (consulta da conta, não é uso de nota)."""
    return await chamar("GET", "/conta/cotas/prepago")


def dps(emit: dict, nota: dict, numero: int, agora_iso: str) -> dict:
    """DPS do padrão nacional da NFS-e (a ACBr converte para o provedor do município)."""
    doc = "".join(ch for ch in nota["tomador_doc"] if ch.isdigit())
    toma = {("CNPJ" if len(doc) == 14 else "CPF"): doc, "xNome": nota["tomador_nome"]}
    if nota.get("tomador_email"):
        toma["email"] = nota["tomador_email"]
    trib = {"tribMun": {"tribISSQN": 1, "tpRetISSQN": 2 if nota.get("iss_retido") else 1}, "totTrib": {"indTotTrib": 0}}
    if nota.get("aliquota"):
        trib["tribMun"]["pAliq"] = round(float(nota["aliquota"]), 2)
    return {"tpAmb": 1 if producao() else 2, "dhEmi": agora_iso, "verAplic": "Aposentei 1.0", "serie": str(emit.get("serie") or "1"), "nDPS": str(numero),
            "dCompet": nota["competencia"], "tpEmit": 1, "cLocEmi": emit["codigo_municipio"],
            "prest": {"CNPJ": emit["cnpj"], "regTrib": {"opSimpNac": 3 if emit.get("regime") == "simples" else 2 if emit.get("regime") == "mei" else 1, "regEspTrib": 0}},
            "toma": toma,
            "serv": {"locPrest": {"cLocPrestacao": emit["codigo_municipio"]}, "cServ": {"cTribNac": nota["codigo_servico"], "xDescServ": nota["descricao"][:2000]}},
            "valores": {"vServPrest": {"vServ": round(float(nota["valor"]), 2)}, "trib": trib}}


def _msgs_doc(d: dict) -> list:
    out = []
    for m in (d or {}).get("mensagens") or []:
        out.append(str(m.get("descricao") or m.get("mensagem") or m.get("correcao") or m) if isinstance(m, dict) else str(m))
    return [m for m in out if m][:8]
