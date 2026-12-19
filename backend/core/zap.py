"""WhatsApp por QR code pelo servidor próprio (base /api/zap, Evolution por trás). A chave fica só no backend (ZAP_API_URL, ZAP_API_KEY)."""
import os
import re
from typing import Optional

import httpx


class ZapErro(Exception):
    def __init__(self, status: int, texto: str = ""):
        super().__init__(f"{status} {texto}")
        self.status, self.texto = status, texto


def _env(nome: str) -> str:
    """Valor da variável, tolerando quando foi salvo junto com o nome (ex.: "ZAP_API_URL = https://...") ou entre aspas."""
    v = (os.environ.get(nome) or "").strip()
    v = re.sub(r"^[A-Z_]+\s*[=:]\s*", "", v).strip().strip('"').strip("'").strip()
    return v


def configurado() -> bool:
    return bool(_env("ZAP_API_URL") and _env("ZAP_API_KEY"))


def webhook_alvo() -> str:
    v = _env("ZAP_WEBHOOK_TARGET").rstrip("/")
    return ("https://" + v) if v and not v.startswith(("http://", "https://")) else v


def _base() -> str:
    b = _env("ZAP_API_URL").rstrip("/")
    if b and not b.startswith(("http://", "https://")):  # endereço salvo sem o protocolo
        b = "https://" + b
    # dez/2026: o servidor publica as rotas em /zap (ex.: https://www.aposenteiapp.com.br/zap); um endereço salvo com /api/zap também vale
    for suf in ("/api/zap", "/zap"):
        if b.endswith(suf):
            b = b[: -len(suf)]
            break
    return f"{b}/zap"


def nome_instancia(office_id: str) -> str:
    """t-<id do espaço>, só [A-Za-z0-9_-], até 64."""
    return ("t-" + re.sub(r"[^A-Za-z0-9_-]", "", office_id))[:64]


async def _req(method: str, path: str, body: Optional[dict] = None, timeout: float = 25) -> dict:
    if not configurado():
        raise ZapErro(503, "zap_nao_configurado")
    k = _env("ZAP_API_KEY")
    async with httpx.AsyncClient(timeout=timeout) as hc:
        r = await hc.request(method, _base() + path, json=body, headers={"x-api-key": k, "apikey": k, "Authorization": f"Bearer {k}"})
    if r.status_code >= 400:
        raise ZapErro(r.status_code, r.text[:300])
    try:
        return r.json() if r.content else {}
    except ValueError:
        return {}


async def criar(nome: str) -> dict:
    return await _req("POST", "/instances", {"instanceName": nome})


async def listar() -> list:
    return (await _req("GET", "/instances")).get("instances") or []


async def qr(nome: str) -> dict:
    return await _req("GET", f"/instances/{nome}/qr")


async def estado(nome: str) -> str:
    return str((await _req("GET", f"/instances/{nome}/state")).get("state") or "close")


async def enviar(nome: str, numero: str, texto: str) -> dict:
    return await _req("POST", f"/instances/{nome}/send", {"number": re.sub(r"\D", "", numero), "text": texto})


async def sair(nome: str) -> dict:
    return await _req("POST", f"/instances/{nome}/logout")


async def webhook(nome: str, url: str) -> dict:
    return await _req("POST", f"/instances/{nome}/webhook", {"url": url})


def ler_evento(b: dict) -> Optional[dict]:
    """Evento MESSAGES_UPSERT da Evolution → {phone, texto, de_mim, id, nome, ts}. Outros eventos: None."""
    ev = str(b.get("event") or "").lower().replace("_", ".")
    if ev and ev != "messages.upsert":
        return None
    d = b.get("data") or {}
    if isinstance(d, list):
        d = d[0] if d else {}
    key = d.get("key") or {}
    jid = str(key.get("remoteJid") or "")
    if not jid or "@g.us" in jid or "@newsletter" in jid or "status@" in jid:
        return None
    m = d.get("message") or {}
    texto = (m.get("conversation") or (m.get("extendedTextMessage") or {}).get("text") or (m.get("imageMessage") or {}).get("caption")
             or (m.get("documentMessage") or {}).get("fileName") or ("[áudio]" if m.get("audioMessage") else "[imagem]" if m.get("imageMessage")
             else "[documento]" if m.get("documentMessage") else "[mensagem]"))
    ts = d.get("messageTimestamp")
    midia = None  # dez/2026: foto ou documento (comprovante, contrato…) vai para a pasta do cliente
    for tipo in ("documentMessage", "imageMessage", "documentWithCaptionMessage"):
        x = m.get(tipo)
        if tipo == "documentWithCaptionMessage" and x:
            x = ((x.get("message") or {}).get("documentMessage")) or None
        if x:
            midia = {"mime": str(x.get("mimetype") or ("image/jpeg" if tipo == "imageMessage" else "application/octet-stream")).split(";")[0],
                     "nome": str(x.get("fileName") or x.get("title") or "")[:120], "base64": m.get("base64") or d.get("base64") or x.get("base64")}
            break
    return {"phone": jid.split("@")[0].split(":")[0], "texto": str(texto)[:4000], "de_mim": bool(key.get("fromMe")), "id": str(key.get("id") or ""),
            "nome": str(d.get("pushName") or "")[:120], "ts": int(ts) if str(ts or "").isdigit() else None, "midia": midia, "raw": d if midia else None}


async def midia(nome: str, raw: dict) -> dict:
    """Arquivo de uma mensagem recebida (quando o evento não trouxe o conteúdo): {base64, mimetype}."""
    return await _req("POST", f"/instances/{nome}/media", {"message": raw}, timeout=60)
