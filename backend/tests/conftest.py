# Shared: o cadastro antigo (/api/auth/signup, e-mail + senha) saiu do app; a entrada agora é CPF + PIN.
# Os testes antigos continuam chamando /api/auth/signup: aqui a chamada vira um "Criar meu acesso" de verdade
# (/api/auth/pin/criar-conta, com CPF válido gerado e PIN 4821) e a senha do teste é gravada na conta,
# para os testes que depois entram por /api/auth/login (e-mail + senha) seguirem funcionando.
import os
import random
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")  # EXPO_PUBLIC_BACKEND_URL para os testes antigos que leem do ambiente
PIN_TESTE = "4821"
_orig_request = requests.Session.request
_db = None


def _banco():
    global _db
    if _db is None:
        from pymongo import MongoClient
        _db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    return _db


def cpf_valido() -> str:
    """CPF com dígitos verificadores corretos, que ainda não está em nenhuma conta."""
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        for k in (10, 11):
            dv = sum(a * b for a, b in zip(n, range(k, 1, -1))) * 10 % 11 % 10
            n.append(dv)
        d = "".join(map(str, n))
        if len(set(d)) > 1 and not _banco().users.find_one({"cpf": d}, {"_id": 1}):
            return d


def _signup_por_cpf(self, url: str, body: dict, kwargs: dict):
    from server import hash_password  # mesmo hash do app
    db = _banco()
    email = (body.get("email") or "").strip().lower() or None
    if email and db.users.find_one({"email": email}, {"_id": 1}):
        r = requests.Response()
        r.status_code, r._content, r.url = 400, b'{"detail":"email_in_use"}', url
        r.headers["Content-Type"] = "application/json"
        return r
    cpf = cpf_valido()
    novo = {"cpf": cpf, "nome": (body.get("name") or "TEST Usuario")[:120].ljust(3, "."), "pin": PIN_TESTE, "email": email,
            "aceite": body.get("accept_terms", True), "source": body.get("source")}
    kw = {k: v for k, v in kwargs.items() if k not in ("json", "data")}
    r = _orig_request(self, "POST", url.replace("/api/auth/signup", "/api/auth/pin/criar-conta"), json=novo, **kw)
    ultimo = db.contas_cpf_ip.find_one(sort=[("em", -1)])  # tira só o registro desta criação (o limite por IP é do app real, não da suíte)
    if ultimo:
        db.contas_cpf_ip.delete_one({"_id": ultimo["_id"]})
    if r.status_code == 200:
        upd = {"phone": body.get("phone") or "11987654321"}
        if body.get("password"):
            upd["password_hash"] = hash_password(body["password"])
        for k in ("whatsapp", "cep", "logradouro", "numero", "bairro", "cidade", "uf"):
            if body.get(k):
                upd[k] = body[k]
        db.users.update_one({"user_id": r.json()["user"]["user_id"]}, {"$set": upd})
    return r


def _pedido_sem_cobranca(self, url, args, kwargs):
    """Nunca cria cobrança real no Asaas pela suíte: o pedido de serviço do cliente vira 'aguardando_link' direto no banco."""
    import re as _re
    import uuid
    from datetime import datetime, timezone
    hdr = kwargs.get("headers") or {}
    tok = (hdr.get("Authorization") or "").replace("Bearer ", "")
    me = _orig_request(self, "GET", url.split("/api/")[0] + "/api/auth/me", headers=hdr, timeout=30) if tok else None
    u = me.json() if me is not None and me.status_code == 200 else None
    if not u or u.get("role") == "admin" or u.get("real_role") == "admin":
        return _orig_request(self, "POST", url, *args, **kwargs)  # admin é isento: não cobra
    slug = _re.search(r"/servicos/([^/]+)/pedido", url).group(1)
    pre = _orig_request(self, "GET", url.split("/api/")[0] + f"/api/catalogo?perfil=consumidor", timeout=30).json().get("itens", [])
    it = next((i for i in pre if i["slug"] == slug), None)
    if not it or it.get("modelo") == "avulso" or not (it.get("preco_centavos") or it.get("preco_mensal_centavos")):  # v4: avulso responde 409 SV-02 sem cobrar
        return _orig_request(self, "POST", url, *args, **kwargs)  # inexistente, em preparação ou gratuito: o app responde sem cobrar
    if not u.get("cpf"):
        return _orig_request(self, "POST", url, *args, **kwargs)
    doc = {"pedido_id": f"sp_{uuid.uuid4().hex[:12]}", "user_id": u["user_id"], "slug": slug, "nome": it["nome"], "centavos": int(it.get("preco_centavos") or it.get("preco_mensal_centavos")),
           "forma": (kwargs.get("json") or {}).get("forma", "PIX"), "status": "aguardando_link", "created_at": datetime.now(timezone.utc), "teste_sem_cobranca": True}
    _banco().servico_pedidos.insert_one(dict(doc))
    r = requests.Response()
    r.status_code, r.url = 200, url
    r._content = __import__("json").dumps({k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in doc.items()}).encode()
    r.headers["Content-Type"] = "application/json"
    return r


def _request(self, method, url, *args, **kwargs):
    if str(method).upper() == "POST" and str(url).rstrip("/").endswith("/api/auth/signup") and isinstance(kwargs.get("json"), dict):
        return _signup_por_cpf(self, str(url).rstrip("/"), kwargs["json"], kwargs)
    if str(method).upper() == "POST" and "/api/servicos/" in str(url) and str(url).rstrip("/").endswith("/pedido"):
        return _pedido_sem_cobranca(self, str(url), args, kwargs)
    return _orig_request(self, method, url, *args, **kwargs)


requests.Session.request = _request
