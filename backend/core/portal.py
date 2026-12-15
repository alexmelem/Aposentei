from __future__ import annotations
import os
from datetime import datetime, timedelta, timezone
import jwt
SECRETO = os.environ["JWT_SECRET"]
AUD = "portal_cliente"
DIAS = 30
def emitir(client_id: str, office_id: str, dias: int = DIAS) -> str:
    return jwt.encode({"c": client_id, "o": office_id, "aud": AUD,
                       "exp": datetime.now(timezone.utc) + timedelta(days=dias)},
                      SECRETO, algorithm="HS256")
def abrir(token: str) -> tuple:
    try:
        d = jwt.decode(token, SECRETO, algorithms=["HS256"], audience=AUD)
    except jwt.PyJWTError:
        raise PermissionError("link_invalido_ou_expirado") from None
    return d["c"], d["o"]
VISIVEL = ("nome", "status", "etapas", "prazos", "documentos", "mensagens")
def recortar(dados: dict) -> dict:
    return {k: dados.get(k) for k in VISIVEL if k in dados}
