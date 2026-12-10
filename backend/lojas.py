"""Lojas (Apple e Google): confirmação de assinatura no servidor e relatórios de compras feitas fora da loja.

Apple  — App Store Server API (transações e notificações) e External Purchase Server API (relatório mensal até o dia 15).
Google — Play Developer API: purchases.subscriptionsv2 (assinatura) e externalTransactions (compras pelo Asaas no Android).
Chaves (segredos): APPLE_ISSUER_ID, APPLE_KEY_ID, APPLE_PRIVATE_KEY (.p8), GOOGLE_PLAY_SA_JSON (conta de serviço).
APPLE_AMBIENTE / GOOGLE: "producao" (padrão) ou "sandbox".
"""
import base64
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone

import httpx
import jwt

BUNDLE = os.environ.get("APPLE_BUNDLE_ID", "com.aposentei")
PACOTE_ANDROID = os.environ.get("GOOGLE_PACKAGE_NAME", "com.aposentei")


def _sandbox() -> bool:
    return os.environ.get("APPLE_AMBIENTE", "producao").lower().startswith("s")


def apple_configurada() -> bool:
    return all(os.environ.get(k) for k in ("APPLE_ISSUER_ID", "APPLE_KEY_ID", "APPLE_PRIVATE_KEY"))


def _sa_json() -> dict | None:
    """Conta de serviço do Google Play (JSON). Se a chave salva não for JSON, tenta a conta de serviço geral do projeto."""
    for k in ("GOOGLE_PLAY_SA_JSON", "GOOGLE_SERVICE_ACCOUNT_JSON"):
        try:
            d = json.loads(os.environ.get(k) or "")
            if d.get("client_email") and d.get("private_key"):
                return d
        except Exception:
            continue
    return None


def google_configurada() -> bool:
    return _sa_json() is not None


def _p8(v: str) -> str:
    """Aceita o .p8 completo ou só o miolo (sem as linhas BEGIN/END, com espaços ou quebras)."""
    v = v.replace("\\n", "\n").strip()
    if "BEGIN" in v:
        return v
    corpo = re.sub(r"\s+", "", v)
    return "-----BEGIN PRIVATE KEY-----\n" + "\n".join(corpo[i:i + 64] for i in range(0, len(corpo), 64)) + "\n-----END PRIVATE KEY-----\n"


def _apple_jwt() -> str:
    agora = int(time.time())
    chave = _p8(os.environ["APPLE_PRIVATE_KEY"])
    return jwt.encode({"iss": os.environ["APPLE_ISSUER_ID"], "iat": agora, "exp": agora + 1200, "aud": "appstoreconnect-v1", "bid": BUNDLE},
                      chave, algorithm="ES256", headers={"kid": os.environ["APPLE_KEY_ID"], "typ": "JWT"})


def _payload_jws(jws: str) -> dict:
    """Conteúdo de um JWS da Apple. Só é usado sobre respostas buscadas direto na Apple (HTTPS), nunca sobre dado do celular."""
    return jwt.decode(jws, options={"verify_signature": False})


async def apple_transacao(transaction_id: str) -> dict:
    base = "https://api.storekit-sandbox.itunes.apple.com" if _sandbox() else "https://api.storekit.itunes.apple.com"
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(f"{base}/inApps/v1/transactions/{transaction_id}", headers={"Authorization": f"Bearer {_apple_jwt()}"})
        if r.status_code in (401, 404) and not _sandbox():  # compra de teste (TestFlight) cai no sandbox
            r = await c.get(f"https://api.storekit-sandbox.itunes.apple.com/inApps/v1/transactions/{transaction_id}", headers={"Authorization": f"Bearer {_apple_jwt()}"})
        r.raise_for_status()
        return _payload_jws(r.json()["signedTransactionInfo"])


def apple_purchase_id(token: str) -> str | None:
    """O token de compra externa é base64url de um JSON com externalPurchaseId."""
    try:
        return json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))["externalPurchaseId"]
    except Exception:
        return None


async def apple_relatorio(external_purchase_id: str, itens: list | None) -> tuple[int, str]:
    """Send External Purchase Report: LINE_ITEM com as vendas ou NO_LINE_ITEM quando o cliente não comprou."""
    base = "https://api.storekit-sandbox.apple.com" if _sandbox() else "https://api.storekit.apple.com"
    corpo = {"requestIdentifier": str(uuid.uuid4()), "externalPurchaseId": external_purchase_id, "status": "LINE_ITEM" if itens else "NO_LINE_ITEM"}
    if itens:
        corpo["lineItems"] = itens
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.put(f"{base}/externalPurchase/v1/reports", json=corpo, headers={"Authorization": f"Bearer {_apple_jwt()}"})
        return r.status_code, r.text[:500]


def linha_apple(pedido: dict) -> dict:
    """Uma venda do Asaas no formato de linha do relatório da Apple (assinatura em reais, valor sem imposto)."""
    quando = pedido.get("paid_at") or datetime.now(timezone.utc)
    return {"lineItemId": pedido["pedido_id"], "creationDate": int(quando.timestamp() * 1000), "eventType": "BUY", "productType": "SUBSCRIPTION",
            "productIdentifier": f"{pedido.get('plano')}.{pedido.get('periodicidade') or 'mensal'}", "currency": "BRL",
            "amountTaxExclusive": int(pedido.get("centavos") or 0) * 10000, "amountTaxInclusive": int(pedido.get("centavos") or 0) * 10000,
            "subscriptionId": pedido["pedido_id"], "taxCountry": "BR"}


async def _google_token() -> str:
    from google.oauth2 import service_account
    import google.auth.transport.requests as gtr
    cred = service_account.Credentials.from_service_account_info(_sa_json(),
                                                                 scopes=["https://www.googleapis.com/auth/androidpublisher"])
    cred.refresh(gtr.Request())
    return cred.token


async def google_assinatura(purchase_token: str) -> dict:
    url = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{PACOTE_ANDROID}/purchases/subscriptionsv2/tokens/{purchase_token}"
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(url, headers={"Authorization": f"Bearer {await _google_token()}"})
        r.raise_for_status()
        return r.json()


async def google_transacao_externa(pedido: dict, token: str) -> tuple[int, str]:
    """Informa ao Google uma venda do Asaas feita a partir do app Android (cobrança alternativa)."""
    tid = re.sub(r"[^A-Za-z0-9_-]", "", pedido["pedido_id"])[:60]
    micros = str(int(pedido.get("centavos") or 0) * 10000)
    corpo = {"originalPreTaxAmount": {"currency": "BRL", "priceMicros": micros}, "originalTaxAmount": {"currency": "BRL", "priceMicros": "0"},
             "transactionTime": (pedido.get("paid_at") or datetime.now(timezone.utc)).isoformat(), "userTaxAddress": {"regionCode": "BR"},
             "recurringTransaction": {"externalTransactionToken": token, "externalSubscription": {"subscriptionType": "RECURRING"}}}
    url = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{PACOTE_ANDROID}/externalTransactions?externalTransactionId={tid}"
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(url, json=corpo, headers={"Authorization": f"Bearer {await _google_token()}"})
        return r.status_code, r.text[:500]


def plano_do_produto(product_id: str) -> tuple[str, str]:
    """Produto da loja -> (plano do consumidor, ciclo). Ex.: pro.intermediario_anual -> (ilim_consumidor_inter, anual)."""
    p = (product_id or "").lower()
    plano = "ilim_consumidor_inter" if "intermediario" in p else "ilim_consumidor_pro" if re.search(r"(^|[._])pro_(mensal|semestral|anual)", p) else "ilim_consumidor"
    ciclo = "anual" if re.search(r"anual|annual|year", p) else "semestral" if re.search(r"semestral|six|6m", p) else "mensal"
    return plano, ciclo
