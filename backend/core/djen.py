from __future__ import annotations
import asyncio
import re
from dataclasses import dataclass
from datetime import date, timedelta
import httpx
from core import precos as P
import os
# API pública do CNJ (Swagger cnj/pcp 1.0.0): GET /api/v1/comunicacao (consulta, sem login) e GET /api/v1/comunicacao/{hash}/certidao.
# POST /api/v1/login, POST e DELETE /api/v1/comunicacao são só para tribunais que publicam: o app não usa.
# Servidor no Brasil: DJEN_RELAY_URL aponta para o repasse (scripts/djen_relay.py) rodando numa máquina com IP brasileiro;
# DJEN_RELAY_TOKEN é a senha combinada entre o app e o repasse. Sem eles, chama o CNJ direto.
CNJ = "https://comunicaapi.pje.jus.br"


def _repasse() -> tuple[str, str]:
    """Repasse com IP no Brasil: DJEN_RELAY_URL próprio ou, se não houver, o mesmo repasse do eSocial (rota /djen na VPS)."""
    dj = (os.environ.get("DJEN_RELAY_URL") or "").strip().rstrip("/")
    if not dj.startswith(("http://", "https://")):
        dj = ""  # valor que não é endereço de site é ignorado
    if dj.startswith("https://"):
        return dj, os.environ.get("DJEN_RELAY_TOKEN") or os.environ.get("EMENSAGERIA_RELAY_TOKEN") or ""  # mesmo token do repasse
    if proxy():
        return CNJ, ""  # proxy no Brasil configurado: chama o CNJ direto por ele
    em = (os.environ.get("EMENSAGERIA_RELAY_URL") or "").strip().rstrip("/")
    if not em.startswith(("http://", "https://")):
        em = ""
    if em.startswith("https://"):
        return (em[:-3] if em.endswith("/em") else em) + "/djen", os.environ.get("EMENSAGERIA_RELAY_TOKEN") or ""  # nginx encaminha /djen/ ao repasse
    return (os.environ.get("DJEN_HOST") or CNJ).rstrip("/"), ""


def proxy() -> str | None:
    """Proxy de saída com IP no Brasil (ex.: http://usuario:senha@ip:porta): DJEN_PROXY_URL ou, se não houver, o da eMensageria."""
    from urllib.parse import urlparse
    for k in ("DJEN_PROXY_URL", "EMENSAGERIA_PROXY_URL"):
        p = (os.environ.get(k) or "").strip()
        try:
            if p.startswith(("http://", "https://", "socks5://")) and urlparse(p).port is not None:
                return p
        except ValueError:
            pass
    return None


def base() -> str:
    b = _repasse()[0]
    return b if b.endswith("/api/v1/comunicacao") else b + "/api/v1/comunicacao"  # aceita o endpoint completo ou só a raiz


def _cab() -> dict:
    h = {"Accept": "application/json"}
    tk = _repasse()[1]
    if tk:
        h["X-Relay-Token"] = tk
    return h
SUFIXOS_OAB = ("", "-O", "-A", "-N", "-B", "-S", "-E")
PAGINA_MAX = 50
COUNT_TETO = 9500
BACKOFF = (1, 2, 4, 8)
_TAG_PERIGOSA = re.compile(r"<\s*/?\s*(script|style|iframe|object|embed|link|meta)\b[^>]*>", re.I)
_ATRIBUTO = re.compile(r"\s(class|style|id|on\w+)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)
_QUALQUER_TAG = re.compile(r"<[^>]+>")
def sanitizar(html: str) -> str:
    """Publicacao e HTML de dezenas de tribunais: tratar como hostil.
    Remover class e style evita UI redressing com CSS utilitario global."""
    t = re.sub(r"<(script|style|iframe|object)\b[^>]*>.*?</\1\s*>", " ", html or "", flags=re.I | re.S)  # some com o conteúdo
    t = _TAG_PERIGOSA.sub(" ", t)
    t = _ATRIBUTO.sub("", t)
    t = _QUALQUER_TAG.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()
def normalizar_oab(numero: str) -> str:
    return re.sub(r"\D", "", numero or "")
@dataclass(frozen=True)
class Oab:
    numero: str
    uf: str
    def variantes(self) -> tuple:
        n = normalizar_oab(self.numero)
        return tuple(n + s for s in SUFIXOS_OAB)
@dataclass(frozen=True)
class Publicacao:
    id: str
    processo: str
    tribunal: str
    orgao: str
    tipo: str
    disponibilizacao: date
    texto: str
    oab: str
    uf: str
    link: str = ""
    hash: str = ""
def _item(bruto: dict, oab: Oab):
    """Campos da resposta oficial: id, data_disponibilizacao, siglaTribunal, tipoComunicacao, nomeOrgao, texto, numero_processo, link, hash."""
    try:
        dia = bruto.get("data_disponibilizacao") or bruto.get("datadisponibilizacao") or bruto.get("dataDisponibilizacao")
        return Publicacao(
            id=str(bruto.get("id") or ""),
            processo=str(bruto.get("numeroprocessocommascara") or bruto.get("numero_processo") or ""),
            tribunal=str(bruto.get("siglaTribunal") or ""),
            orgao=str(bruto.get("nomeOrgao") or ""),
            tipo=str(bruto.get("tipoComunicacao") or ""),
            disponibilizacao=date.fromisoformat(str(dia)[:10]),
            texto=sanitizar(str(bruto.get("texto") or "")),
            oab=oab.numero, uf=oab.uf,
            link=str(bruto.get("link") or ""), hash=str(bruto.get("hash") or ""))
    except (ValueError, TypeError):
        return None


def certidao_url(hash_: str) -> str:
    return f"https://comunicaapi.pje.jus.br/api/v1/comunicacao/{hash_}/certidao" if hash_ else ""  # certidão: link público do CNJ (abre no navegador do usuário, no Brasil)


async def _pagina(cli, oab: Oab, de: date, ate: date, pagina: int, sufixo: str, filtro: dict | None = None) -> dict:
    params = {
        **(filtro or {"numeroOab": sufixo, "ufOab": oab.uf}),
        "dataDisponibilizacaoInicio": de.isoformat(),
        "dataDisponibilizacaoFim": ate.isoformat(),
        "pagina": pagina, "itensPorPagina": PAGINA_MAX,
    }
    for espera in (0,) + BACKOFF:
        if espera:
            await asyncio.sleep(espera)
        try:
            r = await cli.get(base(), params=params, headers=_cab(), timeout=30)
        except httpx.HTTPError:
            continue
        if r.status_code in (301, 302, 307, 308, 401, 404) and _repasse()[0] != CNJ:
            raise PermissionError("djen_repasse: o repasse no Brasil ainda não tem a rota do DJEN")
        if r.status_code == 403:
            raise PermissionError("djen_geo_bloqueado: execute de IP brasileiro")
        if r.status_code >= 500:
            continue
        if r.status_code == 200:
            try:
                return r.json()
            except ValueError:  # página HTML no lugar do JSON (repasse antigo ou CNJ mandou para o navegador PJe)
                raise PermissionError("djen_repasse: resposta sem JSON")
    raise ConnectionError("djen_indisponivel")
async def coletar(oab: Oab, de: date, ate: date) -> tuple:
    vistos = {}
    metricas = {"requisicoes": 0, "paginas_vazias": 0, "particionado": 0}
    async with httpx.AsyncClient(proxy=proxy()) as cli:
        for sufixo in oab.variantes():
            dia = de
            while dia <= ate:
                pagina = 1
                while True:
                    j = await _pagina(cli, oab, dia, dia, pagina, sufixo)
                    metricas["requisicoes"] += 1
                    count = int(j.get("count") or 0)
                    itens = j.get("items") or []
                    if count > COUNT_TETO:
                        metricas["particionado"] += 1
                        break
                    if not itens:
                        if pagina == 1:
                            metricas["paginas_vazias"] += 1
                        elif pagina * PAGINA_MAX < count:
                            continue
                        break
                    for bruto in itens:
                        p = _item(bruto, oab)
                        if p and p.id:
                            vistos[p.id] = p
                    if pagina * PAGINA_MAX >= count:
                        break
                    pagina += 1
                dia += timedelta(days=1)
    return list(vistos.values()), metricas
async def coletar_nome(nome: str, de: date, ate: date) -> tuple:
    """Contabilidade e empresa: publicações em que o nome aparece como parte (sem OAB)."""
    vistos, metricas, ref = {}, {"requisicoes": 0, "paginas_vazias": 0, "particionado": 0}, Oab("", "NM")
    async with httpx.AsyncClient(proxy=proxy()) as cli:
        dia = de
        while dia <= ate:
            pagina = 1
            while True:
                j = await _pagina(cli, ref, dia, dia, pagina, "", {"nomeParte": nome})
                metricas["requisicoes"] += 1
                count, itens = int(j.get("count") or 0), j.get("items") or []
                if count > COUNT_TETO:
                    metricas["particionado"] += 1
                    break
                for bruto in itens:
                    pub = _item(bruto, ref)
                    if pub and pub.id:
                        vistos[pub.id] = pub
                if not itens or pagina * PAGINA_MAX >= count:
                    metricas["paginas_vazias"] += 0 if itens else 1
                    break
                pagina += 1
            dia += timedelta(days=1)
    return list(vistos.values()), metricas
def pode_monitorar(plano: str, ativas: int, nova: bool = True) -> dict:
    limite = P.oabs_do_plano(plano)
    total = ativas + (1 if nova else 0)
    excedente = max(0, total - limite)
    return {"permitido": total <= limite, "ativas": ativas, "limite": limite,
            "excedente": excedente, "valor_excedente": P.q(P.OAB_EXTRA * excedente)}
def prazo_sugerido(pub: Publicacao, dias_uteis: int = 15) -> date:
    d, n = pub.disponibilizacao, 0
    while n < dias_uteis:
        d += timedelta(days=1)
        n += d.weekday() < 5
    return d
