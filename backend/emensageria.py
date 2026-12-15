"""eMensageriaPro (eSocial): cliente do servidor. O token fica só aqui: vem do ambiente ou, depois de renovado, do banco cifrado.
Nunca registra em log token, senha ou PFX; os erros do servidor são devolvidos como texto seguro, sem credenciais."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import os
from typing import Any

import httpx
from cryptography.fernet import Fernet

BASE = "https://app.emensageria.com.br"
_SEGREDOS = ("token", "senha", "certificado", "password", "api_token")
_lock = asyncio.Lock()


def ambiente() -> str:
    return os.environ.get("EMENSAGERIA_ENVIRONMENT_SLUG") or "producao-restrita"  # testes em produção restrita; produção só na operação real


def tenant() -> str:
    t = (os.environ.get("EMENSAGERIA_TENANT_SLUG") or "").strip()
    if not t:
        raise ErroEm(503, {"detail": "A integração com a eMensageria ainda não foi configurada."})
    return t


def destino() -> tuple[str, dict]:
    """Direto na eMensageria ou, se configurado, pelo repasse com IP no Brasil (scripts/djen_relay.py, rota /em)."""
    url = (os.environ.get("EMENSAGERIA_RELAY_URL") or "").strip().rstrip("/")
    url = url[:-3] if url.endswith("/em") else url  # aceita o endereço com ou sem /em no final
    if url.startswith("https://"):
        return url + "/em", {"X-Relay-Token": os.environ.get("EMENSAGERIA_RELAY_TOKEN") or ""}
    return BASE, {}


def proxy() -> str | None:
    """Proxy de saída só para a eMensageria (ex.: http://usuario:senha@ip-no-brasil:porta), se configurado."""
    from urllib.parse import urlparse
    p = (os.environ.get("EMENSAGERIA_PROXY_URL") or "").strip()
    try:
        ok = p.startswith(("http://", "https://")) and urlparse(p).port is not None  # proxy de verdade tem porta; endereço de site não serve
    except ValueError:
        ok = False
    return p if ok else None


class ErroEm(Exception):
    def __init__(self, status: int, dados: Any):
        self.status, self.dados = status, dados


def _cifra() -> Fernet:
    chave = os.environ.get("EMENSAGERIA_CRYPT_KEY") or ("em:" + os.environ.get("JWT_SECRET", ""))  # chave separada do token
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(chave.encode()).digest()))


async def token_atual(db) -> str:
    doc = await db.integracoes.find_one({"_id": "emensageria_token"}, {"_id": 0, "cifrado": 1, "origem": 1})
    env = (os.environ.get("EMENSAGERIA_API_TOKEN") or "").strip()
    if doc and doc.get("cifrado") and doc.get("origem") == hashlib.sha256(env.encode()).hexdigest():
        return _cifra().decrypt(doc["cifrado"].encode()).decode()
    if not env:
        raise ErroEm(503, {"detail": "A integração com a eMensageria ainda não foi configurada."})
    return env


def limpar(d: Any) -> Any:
    """Tira credenciais e material do certificado da resposta antes de mostrar ou guardar."""
    if isinstance(d, dict):
        return {k: ("•••" if k.lower() in _SEGREDOS and isinstance(v, str) and len(v) > 20 else limpar(v)) for k, v in d.items() if k.lower() not in ("senha", "password")}
    if isinstance(d, list):
        return [limpar(x) for x in d]
    return d


def mensagens(d: Any, status: int) -> list[str]:
    """Erros em qualquer formato (detail, non_field_errors, por campo, listas, status/mensagem_erro), como texto."""
    out: list[str] = []
    def vai(x: Any, campo: str = ""):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("detail", "non_field_errors", "mensagem_erro", "message", "erro", "error"):
                    vai(v, campo)
                elif k not in ("status", "id", "code") and isinstance(v, (list, dict, str)):
                    vai(v, f"{campo}{k}: " if not campo else f"{campo}{k}.")
        elif isinstance(x, list):
            for i in x:
                vai(i, campo)
        elif x not in (None, ""):
            out.append(f"{campo}{x}"[:500])
    vai(d)
    return out or [f"A eMensageria respondeu com erro HTTP {status}."]


async def chamar(db, metodo: str, caminho: str, json: dict | None = None, params: dict | None = None) -> Any:
    """Só para o destino oficial; sem seguir redirecionamento (o token não vai para outro endereço)."""
    tk = await token_atual(db)
    base, extra = destino()
    try:
        async with httpx.AsyncClient(base_url=base, timeout=60, follow_redirects=False, http1=True, http2=False, proxy=proxy()) as c:
            r = await c.request(metodo, caminho, json=json, params=params,
                                headers={"Authorization": f"Token {tk}", "User-Agent": "Mozilla/5.0", "Accept": "application/json", **extra})
    except httpx.TimeoutException:
        raise ErroEm(504, {"detail": "A eMensageria não respondeu a tempo. O resultado não foi confirmado: confira a lista antes de enviar de novo."})
    except httpx.HTTPError:
        raise ErroEm(502, {"detail": "Falha de conexão com a eMensageria. O resultado não foi confirmado."})
    try:
        dados = r.json()
    except ValueError:
        dados = {"detail": f"A eMensageria respondeu HTTP {r.status_code} sem dados legíveis."} if "<" in (r.text or "")[:200] else {"detail": (r.text or "")[:500] or f"HTTP {r.status_code} sem conteúdo"}
    html = "html" in r.headers.get("content-type", "").lower() or (r.text or "").lstrip()[:15].lower().startswith(("<!doctype", "<html"))
    if r.status_code in (403, 503) and ("cf-ray" in r.headers or "challenge" in (r.text or "")[:3000].lower() or html):
        # Proteção anti-robô da eMensageria barrou o servidor (a chave nem chegou a ser conferida)
        raise ErroEm(r.status_code, {"detail": "A proteção de acesso da eMensageria bloqueou o servidor do Aposentei!. Peça à eMensageria a liberação do acesso da API para o servidor (não é erro do seu token)."})
    if r.status_code >= 400 or 300 <= r.status_code < 400:
        raise ErroEm(r.status_code, limpar(dados))
    return limpar(dados)


def esocial(caminho: str) -> str:
    return f"/esocial/api/{tenant()}/{ambiente()}/{caminho.lstrip('/')}"


async def renovar(db) -> dict:
    """POST refresh sem corpo; o novo token vai cifrado para o banco (o anterior vale até previous_token_valid_until)."""
    async with _lock:
        tk = await token_atual(db)
        base, extra = destino()
        async with httpx.AsyncClient(base_url=base, timeout=60, follow_redirects=False, http1=True, http2=False, proxy=proxy()) as c:
            r = await c.post(f"/api-token-auth/{tenant()}/{ambiente()}/refresh/", headers={"Authorization": f"Token {tk}", "User-Agent": "Mozilla/5.0", **extra})
        try:
            dados = r.json()
        except ValueError:
            dados = {}
        if r.status_code >= 400 or not dados.get("token"):
            raise ErroEm(r.status_code, limpar(dados) or {"detail": f"HTTP {r.status_code}"})
        env = (os.environ.get("EMENSAGERIA_API_TOKEN") or "").strip()
        await db.integracoes.update_one({"_id": "emensageria_token"}, {"$set": {"cifrado": _cifra().encrypt(dados["token"].encode()).decode(),
                                                                               "origem": hashlib.sha256(env.encode()).hexdigest(), "anterior_ate": dados.get("previous_token_valid_until")}}, upsert=True)
        return {"ok": True, "anterior_valido_ate": dados.get("previous_token_valid_until")}
