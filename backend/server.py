from urllib.parse import quote
import asyncio
import hmac as _hmac
import hashlib as _hashlib
import os
import logging
import uuid
import base64
import io
import json
import re
import time
from zoneinfo import ZoneInfo
import holidays as pyholidays
import secrets as pysecrets
from contextlib import suppress
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from typing import List, Optional

import bcrypt
import httpx
import jwt
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form, Request, Response
from fastapi.responses import StreamingResponse, Response
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel, ReturnDocument
from pymongo.errors import DuplicateKeyError
from pydantic import BaseModel, Field, EmailStr, field_validator

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# ---------------------------------------------------------------- Mongo
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

# ---------------------------------------------------------------- Env
JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALG = "HS256"
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
APP_NAME = "inss-facil"

# ---------------------------------------------------------------- App
app = FastAPI(title="Aposentei! API")
api = APIRouter(prefix="/api")
from logo_data import LOGO_PNG
from io import BytesIO as _io_bytes
PUBLIC_BASE = {"url": None}  # último endereço público visto (para links em e-mails enviados em segundo plano)


@app.middleware("http")
async def _remember_base(request, call_next):
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    if host and "localhost" not in host and not host.startswith(("127.", "0.0.0.0")):
        PUBLIC_BASE["url"] = f"https://{host.split(',')[0]}"
    return await call_next(request)


# Marketplace desligado (Etapa 16 / decisão do responsável em 03/12/2026): mural, contratação direta de advogado e médico,
# sessões, procuração, repasses e telas de profissionais saem do escopo. As rotas respondem 410; os dados ficam guardados.
MARKETPLACE_OFF_PREFIXES = ("/api/mural", "/api/pro/", "/api/lawyers", "/api/lawyer/", "/api/doctor/", "/api/med-chat", "/api/med-folder",
                            "/api/legal-chat", "/api/legal-folder", "/api/appointments", "/api/legal-docs", "/api/procuracoes", "/api/laudo",
                            "/api/admin/lawyer", "/api/admin/doctors", "/api/admin/pros", "/api/admin/leads", "/api/path-choice",
                            "/api/legal-meetings", "/api/meeting-eligibility", "/api/admin/laudo-orders", "/api/admin/legal-chats", "/api/admin/med-chats",
                            "/api/admin/appointments", "/api/me/pros-status", "/api/chat/", "/api/auth/signup-pro", "/api/admin/finance/split-report")


@app.middleware("http")
async def _marketplace_off(request, call_next):
    pth = request.url.path
    if pth.startswith(MARKETPLACE_OFF_PREFIXES) or pth == "/api/chat" or "/legal-docs" in pth:
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "marketplace_encerrado"}, status_code=410)
    return await call_next(request)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------- Helpers
def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False


def make_jwt(user_id: str) -> str:
    payload = {"sub": user_id, "iat": int(now_utc().timestamp()), "exp": int((now_utc() + timedelta(days=30)).timestamp())}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


# ---------------------------------------------------------------- Object Storage
_storage_key: Optional[str] = None


def _init_storage_sync() -> str:
    global _storage_key
    if _storage_key:
        return _storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_LLM_KEY}, timeout=30)
    resp.raise_for_status()
    _storage_key = resp.json()["storage_key"]
    return _storage_key


def _put_object_sync(path: str, data: bytes, content_type: str) -> dict:
    global _storage_key
    key = _init_storage_sync()
    resp = requests.put(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key, "Content-Type": content_type},
        data=data,
        timeout=120,
    )
    if resp.status_code == 503:
        _storage_key = None
        key = _init_storage_sync()
        resp = requests.put(
            f"{STORAGE_URL}/objects/{path}",
            headers={"X-Storage-Key": key, "Content-Type": content_type},
            data=data,
            timeout=120,
        )
    resp.raise_for_status()
    return resp.json()


def _get_object_sync(path: str) -> tuple[bytes, str]:
    key = _init_storage_sync()
    resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")


# ---------------------------------------------------------------- Benefits catalog
BENEFIT_INFO = {
    "auxilio_doenca": "Auxílio por Incapacidade Temporária (antigo auxílio-doença)",
    "auxilio_acidente": "Auxílio-Acidente",
    "aposentadoria_invalidez": "Aposentadoria por Incapacidade Permanente (invalidez)",
    "bpc": "BPC — Benefício de Prestação Continuada (LOAS)",
    "pensao_morte": "Pensão por Morte",
    "aposentadoria_idade": "Aposentadoria por Idade",
    "aposentadoria_tempo": "Aposentadoria por Tempo de Contribuição",
    "aposentadoria_especial": "Aposentadoria Especial (atividade perigosa / insalubre)",
    "aposentadoria_pcd": "Aposentadoria da Pessoa com Deficiência",
    "aposentadoria_professor": "Aposentadoria do Professor",
    "aposentadoria_rural": "Aposentadoria Rural (trabalhador rural)",
    "salario_maternidade": "Salário-Maternidade",
}

# ---------------------------------------------------------------- Models
class UserOut(BaseModel):
    user_id: str
    email: str
    name: str = ""  # cadastro apagado na limpeza dos planos antigos fica sem nome (só e-mail e senha)
    real_role: Optional[str] = None  # papel verdadeiro da conta quando ela entra em outro perfil
    acting_as: Optional[str] = None
    picture: Optional[str] = None
    provider: str = "email"
    role: str = "user"
    cpf: Optional[str] = None
    phone: Optional[str] = None
    rg: Optional[str] = None
    endereco: Optional[str] = None
    cidade: Optional[str] = None
    estado_civil: Optional[str] = None
    profissao: Optional[str] = None
    nacionalidade: Optional[str] = None
    whatsapp: Optional[str] = None
    cep: Optional[str] = None
    logradouro: Optional[str] = None
    numero: Optional[str] = None
    complemento: Optional[str] = None
    bairro: Optional[str] = None
    created_at: Optional[datetime] = None
    uf: Optional[str] = None
    best_time: Optional[str] = None
    source: Optional[str] = None
    contact_complete: bool = False
    created_at: datetime


TERMS_VERSION = "2026-11-v7"  # Termos de Uso (dossiê de compliance v7): aceite gravado com IP e data/hora UTC


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: str = Field(min_length=2, max_length=120, pattern=r".*\S.*\S.*")
    phone: str
    source: Optional[str] = None
    referral_code: Optional[str] = None
    accept_terms: bool = False


def _clean_source(v: Optional[str]) -> Optional[str]:
    v = re.sub(r"[^a-z0-9_-]", "", (v or "").lower())[:40]
    return v or None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class SessionIn(BaseModel):
    session_id: str
    source: Optional[str] = None


class AuthOut(BaseModel):
    session_token: str
    user: UserOut


class TriageIn(BaseModel):
    tem_doenca_ou_acidente: Optional[bool] = None
    tem_laudo_medico: Optional[bool] = None
    tempo_afastado_dias: Optional[int] = None
    trabalhou_com_carteira: Optional[bool] = None
    anos_contribuicao: Optional[int] = None
    idade: Optional[int] = None
    sexo: Optional[str] = None  # M/F
    familiar_faleceu: Optional[bool] = None
    renda_familiar_baixa: Optional[bool] = None
    tem_deficiencia: Optional[bool] = None
    acidente_no_trabalho: Optional[bool] = None
    trabalho_perigoso: Optional[bool] = None  # insalubre
    trabalho_rural: Optional[bool] = None
    professor: Optional[bool] = None
    incapacidade_permanente: Optional[bool] = None
    sintomas: Optional[str] = None


class TriageOut(BaseModel):
    triage_id: str
    answers: dict
    recommended_benefit: Optional[str] = None
    benefit_name: Optional[str] = None
    eligible: bool = True
    created_at: datetime


class AdhesionIn(BaseModel):
    with_lawyer: bool
    accepted: bool
    authorize_discount: bool = False
    plan: Optional[str] = None  # "maternidade" para o plano do salário-maternidade
    notes: Optional[str] = None
    promo_code: Optional[str] = None  # código de desconto criado pela equipe


class AdhesionOut(BaseModel):
    adhesion_id: str
    with_lawyer: bool
    plan: str = "guiado"
    price: float = 0
    installments: int = 1
    installment_value: float = 0
    upgraded: bool = False
    upgrade_installment_value: float = 0
    accepted: bool = True
    accepted_at: Optional[datetime] = None
    rescinded_at: Optional[datetime] = None
    promo_code: Optional[str] = None
    promo_pct: Optional[float] = None
    retro_pct: Optional[float] = None


class LawyerOut(BaseModel):
    lawyer_id: str
    name: str
    specialty: str
    oab: str
    rating: float
    reviews_count: int
    photo_url: str
    bio: str
    price_consultation: float


class AppointmentIn(BaseModel):
    lawyer_id: str
    scheduled_at: datetime
    topic: Optional[str] = None


class AppointmentOut(BaseModel):
    appointment_id: str
    lawyer_id: str
    lawyer_name: str
    scheduled_at: datetime
    topic: str
    meet_link: str
    status: str
    created_at: datetime


class DocumentOut(BaseModel):
    doc_id: str
    kind: str
    filename: str
    storage_path: str
    size: int
    content_type: str
    created_at: datetime
    analysis: Optional[str] = None
    detected_type: Optional[str] = None
    category: Optional[str] = None
    notice: Optional[str] = None
    laudo_check: Optional[dict] = None


def _laudo_check(text: str) -> Optional[dict]:
    """Lê a linha CHECAGEM_LAUDO da análise da IA e diz o que falta no laudo."""
    m = re.search(r"CHECAGEM_LAUDO:\s*(.+)", (text or "").replace("*", ""))
    if not m:
        return None
    vals = {k.strip().upper(): v.strip().lower() for k, v in re.findall(r"([A-Za-z_]+)\s*=\s*([^;\n]+)", m.group(1))}
    items = []
    def add(key, label, ok, hint):
        items.append({"key": key, "label": label, "ok": ok, "hint": "" if ok else hint})
    add("cid", "CID da doença", vals.get("CID", "").startswith("sim"), "Peça ao médico para escrever o CID (código da doença) no laudo.")
    data = vals.get("DATA", "")
    dm = re.search(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", data)
    if dm:
        d, mo, y = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
        y = y + 2000 if y < 100 else y
        try:
            age = (now_utc().date() - datetime(y, mo, d).date()).days
        except ValueError:
            age = None
        if age is not None and age > 183:
            add("data", f"Data recente (o laudo é de {d:02d}/{mo:02d}/{y})", False, "O laudo tem mais de 6 meses. Peça um laudo atualizado ao médico.")
        else:
            add("data", "Data de emissão", True, "")
    else:
        add("data", "Data de emissão", False, "O laudo precisa ter a data em que foi feito.")
    add("assinatura", "Assinatura do médico", vals.get("ASSINATURA", "").startswith("sim"), "O laudo precisa estar assinado pelo médico.")
    add("crm", "CRM do médico (carimbo)", vals.get("CRM", "").startswith("sim"), "O laudo precisa ter o número do CRM do médico, de preferência com carimbo.")
    origem = vals.get("ORIGEM", "nao_se_aplica")
    if not origem.startswith("nao_se") and not origem.startswith("não_se") and "aplica" not in origem:
        add("origem", "Origem do acidente", origem.startswith("sim"), "Peça ao médico para escrever no laudo como, onde e quando o acidente aconteceu e as sequelas que ficaram.")
    missing = [i["label"] for i in items if not i["ok"]]
    return {"items": items, "missing": missing, "ok": not missing}


DOC_CATEGORY = {
    "rg": "pessoais", "cnh": "pessoais", "cpf": "pessoais", "comprovante": "pessoais", "certidao_casamento": "pessoais",
    "certidao_nascimento": "pessoais", "certidao_obito": "pessoais",
    "laudo": "medicos", "atestado": "medicos", "exame": "medicos", "receita": "medicos", "foto_paciente": "medicos",
    "cnis": "comprovacao", "ctps": "comprovacao", "ppp": "comprovacao", "cadunico": "comprovacao", "cat": "comprovacao", "guia_inss": "comprovacao", "contrato_trabalho": "comprovacao",
    "carta_inss": "comprovacao", "extrato_pagamento": "comprovacao",
}
# tipo identificado pela leitura automática -> tópico (kind) do app
DETECTED_KIND = {"laudo_medico": "laudo", "laudo": "laudo", "rg": "rg", "cnh": "rg", "cpf": "cpf", "cnis": "cnis", "comprovante_residencia": "comprovante",
                 "comprovante": "comprovante", "carteira_trabalho": "ctps", "ctps": "ctps", "certidao_obito": "certidao_obito", "atestado": "atestado",
                 "receita": "receita", "exame": "exame", "ppp": "ppp", "cadunico": "cadunico", "certidao_nascimento": "certidao_nascimento",
                 "certidao_casamento": "certidao_casamento", "cat": "cat", "guia_inss": "guia_inss", "gps": "guia_inss",
                 "carta_inss": "carta_inss", "carta_concessao": "carta_inss", "carta_indeferimento": "carta_inss", "extrato_pagamento": "extrato_pagamento", "hiscre": "extrato_pagamento"}
KIND_LABEL = {"rg": "RG ou CNH", "cpf": "CPF", "comprovante": "Comprovante de residência", "laudo": "Laudo médico", "atestado": "Atestado médico",
              "exame": "Exames", "receita": "Receitas", "cnis": "CNIS (extrato do INSS)", "ctps": "Carteira de Trabalho", "ppp": "PPP (da empresa)",
              "cadunico": "CadÚnico (Folha Resumo)", "cat": "CAT (acidente de trabalho)", "contrato_trabalho": "Contrato de trabalho",
              "certidao_obito": "Certidão de óbito", "certidao_nascimento": "Certidão de nascimento (ou termo de guarda/adoção)",
              "certidao_casamento": "Certidão de casamento", "guia_inss": "Comprovante de pagamento do INSS (guia)", "foto_paciente": "Foto para o médico", "audio_paciente": "Áudio para o médico", "outros": "Outro documento",
              "carta_inss": "Carta do INSS (concessão ou negativa)", "extrato_pagamento": "Extrato de pagamento do benefício"}
SAME_KIND = {"laudo": ("laudo", "atestado"), "rg": ("rg", "cnh")}


def _doc_out(d: dict, notice: Optional[str] = None) -> "DocumentOut":
    return DocumentOut(**{k: d.get(k) for k in ["doc_id", "kind", "filename", "storage_path", "size", "content_type", "created_at", "analysis", "detected_type", "laudo_check"]},
                       category=DOC_CATEGORY.get(d.get("kind"), "outros"), notice=notice)

class ChatMessageIn(BaseModel):
    lawyer_id: str
    text: str


class ChatMessageOut(BaseModel):
    message_id: str
    lawyer_id: str
    sender: str
    text: str
    created_at: datetime


class AIAskIn(BaseModel):
    question: str
    context: Optional[str] = None


# ---------------------------------------------------------------- Auth deps
async def get_user(req: Request) -> dict:
    auth = req.headers.get("Authorization") or req.headers.get("authorization") or ""
    token = auth.replace("Bearer ", "").strip()
    if not token:
        # also accept ?token= for file downloads on web
        token = (req.query_params.get("token") or "").strip() if hasattr(req, "query_params") else ""
    if not token:
        raise HTTPException(status_code=401, detail="missing_token")
    if await db.revoked_tokens.find_one({"token": token}, {"_id": 1}):
        raise HTTPException(status_code=401, detail="revoked")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        user_id = payload.get("sub")
        if payload.get("sid"):  # sessão do acesso por código: 30 dias renovados por uso, encerrável por dispositivo
            ses = await db.acesso_sessoes.find_one({"sid": payload["sid"]}, {"_id": 0, "encerrada": 1, "expira": 1, "ultimo_uso": 1})
            if not ses or ses.get("encerrada") or (ses.get("expira") and (ses["expira"] if ses["expira"].tzinfo else ses["expira"].replace(tzinfo=timezone.utc)) < now_utc()):
                raise HTTPException(status_code=401, detail="invalid_token")
            lu = ses.get("ultimo_uso")
            if not lu or (lu if lu.tzinfo else lu.replace(tzinfo=timezone.utc)) < now_utc() - timedelta(hours=1):
                await db.acesso_sessoes.update_one({"sid": payload["sid"]}, {"$set": {"ultimo_uso": now_utc(), "expira": now_utc() + timedelta(days=30)}})
        if user_id:
            user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
            if user and user.get("deletion_requested_at"):
                raise HTTPException(status_code=401, detail="invalid_token")
            pr = (user or {}).get("password_reset_at")
            if pr and int(payload.get("iat") or 0) < int((pr if pr.tzinfo else pr.replace(tzinfo=timezone.utc)).timestamp()):
                raise HTTPException(status_code=401, detail="invalid_token")  # senha trocada: tokens antigos param de valer
            if user:
                return await _act_as(user, req.headers.get("X-Act-As") or "", req.method)
    except HTTPException:
        raise
    except Exception:
        pass
    session = await db.user_sessions.find_one({"session_token": token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="invalid_token")
    expires = session.get("expires_at")
    if expires:
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < now_utc():
            raise HTTPException(status_code=401, detail="expired")
    user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
    if not user or user.get("deletion_requested_at"):
        raise HTTPException(status_code=401, detail="user_not_found")
    return await _act_as(user, req.headers.get("X-Act-As") or "", req.method)


# ---------------------------------------------------------------- Health
@app.get("/health", include_in_schema=False)
@app.head("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


# ---------------------------------------------------------------- Auth
def _clean_phone(v: Optional[str]) -> Optional[str]:
    """Telefone brasileiro com DDD (10 ou 11 dígitos); aceita +55 na frente."""
    d = re.sub(r"\D", "", v or "")
    if len(d) in (12, 13) and d.startswith("55"):
        d = d[2:]
    return d if len(d) in (10, 11) and d[0] != "0" else None


class PhoneIn(BaseModel):
    phone: str


class ContactIn(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


@api.put("/auth/me/contact", response_model=UserOut)
async def set_my_contact(body: ContactIn, user=Depends(get_user)):
    """Completa nome, e-mail e telefone (obrigatórios para usar o app)."""
    upd = {}
    if body.name is not None:
        n = " ".join(body.name.split())
        if len(n) < 3:
            raise HTTPException(status_code=400, detail="nome_invalido")
        upd["name"] = n[:120]
    if body.email is not None:
        e = body.email.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", e):
            raise HTTPException(status_code=400, detail="email_invalido")
        if await db.users.find_one({"email": e, "user_id": {"$ne": user["user_id"]}}, {"_id": 1}):
            raise HTTPException(status_code=400, detail="email_em_uso")
        upd["email"] = e
    if body.phone is not None:
        ph = _clean_phone(body.phone)
        if not ph:
            raise HTTPException(status_code=400, detail="telefone_invalido")
        upd["phone"] = ph
        if not user.get("whatsapp"):
            upd["whatsapp"] = ph
    if upd:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": upd})
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    u["contact_complete"] = _contact_complete(u)
    return UserOut(**u)


@api.put("/auth/me/phone", response_model=UserOut)
async def set_my_phone(body: PhoneIn, user=Depends(get_user)):
    phone = _clean_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="telefone_invalido")
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"phone": phone, "whatsapp": user.get("whatsapp") or phone}})
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    u["contact_complete"] = _contact_complete(u)
    return UserOut(**u)


@api.post("/auth/signup", response_model=AuthOut)
async def signup(body: SignupIn, req: Request):
    if not body.accept_terms:
        raise HTTPException(status_code=400, detail="aceite_termos_obrigatorio")
    phone = _clean_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="telefone_invalido")
    existing = await db.users.find_one({"email": body.email.lower()}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=409, detail="email_already_exists")
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user = {
        "user_id": user_id,
        "email": body.email.lower(),
        "name": body.name.strip(),
        "phone": phone,
        "whatsapp": phone,
        "picture": None,
        "provider": "email",
        "password_hash": hash_password(body.password),
        "source": _clean_source(body.source) or "direto",
        "created_at": now_utc(),
    }
    if body.referral_code:
        ref = await db.users.find_one({"referral_code": body.referral_code.strip().upper()}, {"_id": 0, "user_id": 1})
        if ref:
            user["referred_by"] = ref["user_id"]
        elif await _promo_valid(body.referral_code):
            user["promo_code"] = _norm_code(body.referral_code)  # código de desconto da equipe no mesmo campo
    user.update({"terms_accepted_at": now_utc(), "terms_version": TERMS_VERSION,
                 "terms_ip": (req.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (req.client.host if req.client else None)})
    await db.users.insert_one(user)
    _emit_bg("client.created", {"user_id": user_id, "name": user["name"], "email": user["email"], "source": user["source"]})
    token = make_jwt(user_id)
    user_out = {k: v for k, v in user.items() if k != "password_hash"}
    return {"session_token": token, "user": UserOut(**user_out)}


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    email: EmailStr
    code: str
    password: str = Field(min_length=6, max_length=200)


@api.post("/auth/forgot")
async def auth_forgot(body: ForgotIn):
    """Esqueci a senha: manda um código de 6 números por e-mail (vale 15 minutos). Responde igual exista ou não a conta."""
    email = body.email.lower()
    u = await db.users.find_one({"email": email, "deletion_requested_at": None}, {"_id": 0, "user_id": 1, "name": 1, "is_demo": 1, "role": 1})
    ok = {"ok": True}
    if not u or u.get("is_demo") or u.get("role") == "admin":
        return ok
    since = now_utc() - timedelta(minutes=15)
    if await db.password_resets.count_documents({"email": email, "created_at": {"$gt": since}}) >= 3:
        return ok  # limite de pedidos: não revela nada
    code = f"{pysecrets.randbelow(1_000_000):06d}"
    await db.password_resets.insert_one({"email": email, "user_id": u["user_id"], "code_hash": hash_password(code), "attempts": 0, "used": False,
                                         "created_at": now_utc(), "expires_at": now_utc() + timedelta(minutes=15)})
    with suppress(Exception):
        await send_email(to=email, subject="Seu código para criar uma nova senha — Aposentei!", force=True,
                         html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>Use este código no app Aposentei! para criar uma nova senha:</p>"
                              f"<p style='font-size:32px;font-weight:bold;letter-spacing:6px'>{code}</p><p>O código vale por 15 minutos. "
                              f"Se não foi você que pediu, ignore este e-mail: sua senha continua a mesma.</p>"
                              f"<p style='font-size:12px;color:#888'>Enviado pelo Aposentei!. Nunca pedimos a sua senha por e-mail.</p>")
    return ok


@api.post("/auth/reset")
async def auth_reset(body: ResetIn):
    email = body.email.lower()
    r = await db.password_resets.find_one({"email": email, "used": False, "expires_at": {"$gt": now_utc()}}, {"_id": 1, "code_hash": 1, "attempts": 1, "user_id": 1},
                                          sort=[("created_at", DESCENDING)])
    if not r or r.get("attempts", 0) >= 5:
        raise HTTPException(status_code=400, detail="codigo_invalido")
    if not verify_password(body.code.strip(), r["code_hash"]):
        await db.password_resets.update_one({"_id": r["_id"]}, {"$inc": {"attempts": 1}})
        raise HTTPException(status_code=400, detail="codigo_invalido")
    claimed = await db.password_resets.update_one({"_id": r["_id"], "used": False}, {"$set": {"used": True, "used_at": now_utc()}})
    if not claimed.modified_count:
        raise HTTPException(status_code=400, detail="codigo_invalido")
    await db.users.update_one({"user_id": r["user_id"]}, {"$set": {"password_hash": hash_password(body.password), "password_reset_at": now_utc()}})
    await db.user_sessions.delete_many({"user_id": r["user_id"]})  # sai de todos os aparelhos
    return {"ok": True}


@api.post("/auth/login", response_model=AuthOut)
async def login(body: LoginIn):
    user = await db.users.find_one({"email": body.email.lower()}, {"_id": 0})
    if not user or user.get("deletion_requested_at") or not user.get("password_hash") or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="invalid_credentials")
    token = make_jwt(user["user_id"])
    user_out = {k: v for k, v in user.items() if k != "password_hash"}
    user_out["contact_complete"] = _contact_complete(user)
    return {"session_token": token, "user": UserOut(**user_out)}


# ---------------------------------------------------------------- Acesso sem senha (código de 6 dígitos, e-mail ou WhatsApp)
import acesso as _ac  # noqa: E402
from fastapi.responses import JSONResponse as _JSON  # noqa: E402

_AC_PEPPER = _hashlib.sha256(f"acesso:{JWT_SECRET}".encode()).hexdigest()


class CodigoPedidoIn(BaseModel):
    contato: str = Field(max_length=200)
    dispositivo: str = Field(default="", max_length=80)
    nome_dispositivo: str = Field(default="", max_length=80)


class CodigoConfirmaIn(CodigoPedidoIn):
    codigo: str = Field(max_length=12)


def _ac_ip(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (req.client.host if req.client else "")


def _ac_estado(status: int, estado: str, **extra):
    return _JSON(status_code=status, content={"estado": estado, **extra})


async def _ac_log(ck: str, dev: str, ip: str, resultado: str):
    await db.acesso_log.insert_one({"at": now_utc(), "ck": ck, "dispositivo": dev, "ip": ip, "resultado": resultado})  # nunca o código


async def _ac_enviar(tipo: str, valor: str, codigo: str) -> bool:
    try:
        if tipo == "email":
            return bool(await send_email(to=valor, subject="Seu código de acesso ao Aposentei", html=_ac.email_html(codigo), force=True))
        sid, tok, de = os.environ.get("TWILIO_ACCOUNT_SID"), os.environ.get("TWILIO_AUTH_TOKEN"), os.environ.get("TWILIO_WHATSAPP_FROM")
        if not (sid and tok and de):
            return False  # WhatsApp ainda sem provedor configurado: mesmo estado para qualquer número (falha_no_envio)
        async with httpx.AsyncClient(timeout=15) as hc:
            r = await hc.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", auth=(sid, tok),
                              data={"From": f"whatsapp:{de}", "To": f"whatsapp:+{valor}", "Body": _ac.whatsapp_texto(codigo)})
        return r.status_code < 300
    except Exception as e:
        logger.warning("acesso: envio falhou (%s)", type(e).__name__)  # sem código nem contato no log
        return False


async def _ac_equalizar(t0: float):
    falta = _ac.TEMPO_MINIMO - (time.monotonic() - t0)
    if falta > 0:
        await asyncio.sleep(falta)


async def _ac_bloqueio(ck: str):
    b = await db.acesso_bloqueios.find_one({"ck": ck, "ate": {"$gt": now_utc()}}, {"_id": 0, "ate": 1})
    return _ac_estado(429, "tentativas_excessivas", minutos=_ac.minutos_ate(b["ate"])) if b else None


@api.post("/auth/codigo/solicitar")
async def codigo_solicitar(body: CodigoPedidoIn, req: Request):
    """Mesmo caminho, mesmo registro e mesmo tempo para contato com e sem conta: a resposta nunca diz se a conta existe."""
    t0 = time.monotonic()
    try:
        n = _ac.normalizar(body.contato)
        if not n:
            return _ac_estado(400, "contato_invalido")
        tipo, valor = n
        ck, ip = _ac.chave_contato(_AC_PEPPER, valor), _ac_ip(req)
        dev = body.dispositivo.strip() or f"ip:{ip}"
        if (b := await _ac_bloqueio(ck)):
            await _ac_log(ck, dev, ip, "bloqueado")
            return b
        t = now_utc()
        hora = await db.acesso_pedidos.find({"ck": ck, "at": {"$gt": t - timedelta(hours=1)}}, {"_id": 0, "at": 1}).sort("at", ASCENDING).to_list(10)
        if len(hora) >= _ac.POR_HORA:
            await _ac_log(ck, dev, ip, "reenvio_bloqueado")
            return _ac_estado(429, "reenvio_bloqueado", minutos=_ac.minutos_ate(_ac.aware(hora[0]["at"]) + timedelta(hours=1)))
        dia = await db.acesso_pedidos.find({"$or": [{"dev": dev}, {"ip": ip}], "at": {"$gt": t - timedelta(days=1)}}, {"_id": 0, "at": 1}).sort("at", ASCENDING).to_list(60)
        if len([x for x in dia]) >= _ac.POR_DIA_DISPOSITIVO and body.dispositivo.strip():
            await _ac_log(ck, dev, ip, "limite_diario_dispositivo")
            return _ac_estado(429, "reenvio_bloqueado", minutos=_ac.minutos_ate(_ac.aware(dia[0]["at"]) + timedelta(days=1)))
        await db.acesso_pedidos.insert_one({"ck": ck, "dev": dev, "ip": ip, "at": t})
        await db.acesso_codigos.update_many({"ck": ck, "usado": False}, {"$set": {"usado": True, "substituido": True}})  # novo código invalida o anterior
        codigo, sal = _ac.novo_codigo(), pysecrets.token_hex(8)
        await db.acesso_codigos.insert_one({"ck": ck, "tipo": tipo, "sal": sal, "resumo": _ac.resumo(_AC_PEPPER, sal, valor, codigo), "tentativas": 0,
                                            "usado": False, "cancelado": False, "criado": t, "expira": t + _ac.VALIDADE})
        if not await _ac_enviar(tipo, valor, codigo):
            await db.acesso_codigos.update_many({"ck": ck, "usado": False}, {"$set": {"usado": True}})
            await _ac_log(ck, dev, ip, "falha_no_envio")
            return _ac_estado(409, "falha_no_envio")
        await _ac_log(ck, dev, ip, "codigo_enviado")
        return _ac_estado(202, "codigo_enviado", destino=_ac.mascarar(tipo, valor), validade_minutos=10)
    finally:
        await _ac_equalizar(t0)


async def _ac_usuario(tipo: str, valor: str, req: Request):
    if tipo == "email":
        u = await db.users.find_one({"email": valor, "deletion_requested_at": None}, {"_id": 0})
    else:
        u = await db.users.find_one({"$or": [{"whatsapp": {"$in": [valor, valor[2:]]}}, {"phone": {"$in": [valor, valor[2:]]}}], "deletion_requested_at": None}, {"_id": 0})
    if u:
        return u, False
    u = {"user_id": f"user_{uuid.uuid4().hex[:12]}", "email": valor if tipo == "email" else "", "name": "", "picture": None, "provider": "codigo",
         "phone": valor[2:] if tipo == "whatsapp" else None, "whatsapp": valor[2:] if tipo == "whatsapp" else None, "role": "user",
         "source": "direto", "created_at": now_utc(), "terms_accepted_at": now_utc(), "terms_version": TERMS_VERSION, "terms_ip": _ac_ip(req)}
    await db.users.insert_one(dict(u))
    _emit_bg("client.created", {"user_id": u["user_id"], "name": "", "email": u["email"], "source": "direto"})
    return u, True


@api.post("/auth/codigo/confirmar")
async def codigo_confirmar(body: CodigoConfirmaIn, req: Request):
    n = _ac.normalizar(body.contato)
    if not n:
        return _ac_estado(400, "contato_invalido")
    tipo, valor = n
    ck, ip = _ac.chave_contato(_AC_PEPPER, valor), _ac_ip(req)
    dev = body.dispositivo.strip() or f"ip:{ip}"
    if (b := await _ac_bloqueio(ck)):
        await _ac_log(ck, dev, ip, "bloqueado")
        return b
    doc = await db.acesso_codigos.find_one({"ck": ck}, sort=[("criado", DESCENDING)])
    if not doc or doc["usado"]:
        await _ac_log(ck, dev, ip, "codigo_expirado")
        return _ac_estado(400, "codigo_expirado", destino=_ac.mascarar(tipo, valor))
    if _ac.aware(doc["expira"]) <= now_utc():
        await db.acesso_codigos.update_one({"_id": doc["_id"]}, {"$set": {"usado": True}})
        await _ac_log(ck, dev, ip, "codigo_expirado")
        return _ac_estado(400, "codigo_expirado", destino=_ac.mascarar(tipo, valor))
    cod = re.sub(r"\D", "", body.codigo)
    if len(cod) != 6 or not _ac.confere(_AC_PEPPER, doc, valor, cod):
        d2 = await db.acesso_codigos.find_one_and_update({"_id": doc["_id"], "usado": False, "tentativas": {"$lt": _ac.MAX_TENTATIVAS}},
                                                        {"$inc": {"tentativas": 1}}, return_document=ReturnDocument.AFTER)
        feitas = (d2 or {}).get("tentativas", _ac.MAX_TENTATIVAS)
        if feitas >= _ac.MAX_TENTATIVAS:
            await db.acesso_codigos.update_one({"_id": doc["_id"]}, {"$set": {"usado": True, "cancelado": True}})
            await db.acesso_bloqueios.insert_one({"ck": ck, "ate": now_utc() + _ac.ESPERA, "at": now_utc()})
            await _ac_log(ck, dev, ip, "tentativas_excessivas")
            return _ac_estado(429, "tentativas_excessivas", minutos=15)
        await _ac_log(ck, dev, ip, "codigo_incorreto")
        return _ac_estado(400, "codigo_incorreto", restantes=_ac.MAX_TENTATIVAS - feitas)
    if not await db.acesso_codigos.find_one_and_update({"_id": doc["_id"], "usado": False}, {"$set": {"usado": True, "confirmado_em": now_utc()}}):
        return _ac_estado(400, "codigo_expirado", destino=_ac.mascarar(tipo, valor))  # uso único, mesmo em pedidos simultâneos
    user, novo = await _ac_usuario(tipo, valor, req)
    sid = f"ses_{uuid.uuid4().hex}"
    await db.acesso_sessoes.insert_one({"sid": sid, "user_id": user["user_id"], "dispositivo": dev, "nome": body.nome_dispositivo.strip()[:80] or None,
                                        "ip": ip, "criada": now_utc(), "ultimo_uso": now_utc(), "expira": now_utc() + timedelta(days=_ac.SESSAO_DIAS), "encerrada": False})
    await _ac_log(ck, dev, ip, "sessao_criada")
    token = jwt.encode({"sub": user["user_id"], "sid": sid, "iat": int(now_utc().timestamp()), "exp": int((now_utc() + timedelta(days=365)).timestamp())}, JWT_SECRET, algorithm=JWT_ALG)
    out = {k: v for k, v in user.items() if k != "password_hash"}
    out["contact_complete"] = _contact_complete(user)
    return {"session_token": token, "user": UserOut(**out).model_dump(), "novo": novo}


class AjudaAcessoIn(BaseModel):
    contato: str = Field(max_length=200)
    mensagem: str = Field(min_length=5, max_length=1000)
    dispositivo: str = Field(default="", max_length=80)


@api.post("/auth/ajuda")
async def acesso_ajuda(body: AjudaAcessoIn, req: Request):
    """Suporte antes de entrar (estados ERR-ACESSO-03 e 04): grava o pedido para a equipe; até 5 por dia por aparelho ou IP."""
    n = _ac.normalizar(body.contato)
    if not n:
        return _ac_estado(400, "contato_invalido")
    ip = _ac_ip(req)
    dev = body.dispositivo.strip() or f"ip:{ip}"
    if await db.acesso_ajuda.count_documents({"$or": [{"dev": dev}, {"ip": ip}], "at": {"$gt": now_utc() - timedelta(days=1)}}) >= 5:
        return _ac_estado(429, "reenvio_bloqueado", minutos=60)
    await db.acesso_ajuda.insert_one({"tipo": n[0], "contato": n[1], "mensagem": body.mensagem.strip(), "dev": dev, "ip": ip, "at": now_utc(), "status": "aberto"})
    adm = (os.environ.get("ADMIN_EMAIL") or "").strip()
    if adm:
        _emit_bg_safe = asyncio.create_task(send_email(to=adm, subject="Pedido de ajuda no acesso", html=f"<p>Contato: {_esc(n[1])}</p><p>{_esc(body.mensagem.strip())}</p>"))  # noqa: F841
    return {"ok": True}


@api.get("/auth/sessoes")
async def sessoes_listar(req: Request, user=Depends(get_user)):
    atual = (jwt.decode((req.headers.get("Authorization") or "").replace("Bearer ", "").strip(), JWT_SECRET, algorithms=[JWT_ALG], options={"verify_exp": False}) or {}).get("sid")
    rows = await db.acesso_sessoes.find({"user_id": user["user_id"], "encerrada": False, "expira": {"$gt": now_utc()}}, {"_id": 0, "ip": 0}).sort("ultimo_uso", DESCENDING).to_list(50)
    return [{**_iso_all(r), "atual": r["sid"] == atual} for r in rows]


@api.post("/auth/sessoes/{sid}/encerrar")
async def sessao_encerrar(sid: str, user=Depends(get_user)):
    r = await db.acesso_sessoes.update_one({"sid": sid, "user_id": user["user_id"]}, {"$set": {"encerrada": True, "encerrada_em": now_utc()}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


@api.post("/auth/session", response_model=AuthOut)
async def auth_session(body: SessionIn):
    async with httpx.AsyncClient(timeout=20) as hc:
        try:
            r = await hc.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": body.session_id},
            )
        except Exception as e:
            logger.error("session exchange failed: %s", e)
            raise HTTPException(status_code=401, detail="session_exchange_failed")
    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="invalid_session_id")
    data = r.json()
    email = (data.get("email") or "").lower()
    name = data.get("name") or email.split("@")[0]
    picture = data.get("picture")
    session_token = data.get("session_token")
    if not email or not session_token:
        raise HTTPException(status_code=401, detail="invalid_session_payload")
    existing = await db.users.find_one({"email": email}, {"_id": 0})
    if existing and existing.get("deletion_requested_at"):
        raise HTTPException(status_code=401, detail="invalid_session_id")
    if existing:
        user_id = existing["user_id"]
        await db.users.update_one({"user_id": user_id}, {"$set": {"name": name, "picture": picture, "provider": "google"}})
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name,
            "picture": picture,
            "provider": "google",
            "source": _clean_source(body.source) or "direto",
            "created_at": now_utc(),
        })
        _notify_admin_bg("Novo cadastro", [f"Nome: {name or '-'}", f"E-mail: {email}", "Entrou com: Google", f"Origem: {_clean_source(body.source) or 'direto'}"])
    expires_at = now_utc() + timedelta(days=7)
    await db.user_sessions.insert_one({
        "session_token": session_token,
        "user_id": user_id,
        "expires_at": expires_at,
        "created_at": now_utc(),
    })
    user_doc = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    user_doc["contact_complete"] = _contact_complete(user_doc)
    return {"session_token": session_token, "user": UserOut(**user_doc)}


@api.get("/auth/me", response_model=UserOut)
async def me(user=Depends(get_user)):
    clean = {k: v for k, v in user.items() if k != "password_hash"}
    clean["contact_complete"] = _contact_complete(user)
    return UserOut(**clean)


@api.post("/auth/logout")
async def logout(req: Request, user=Depends(get_user)):
    auth = req.headers.get("Authorization") or ""
    token = auth.replace("Bearer ", "").strip()
    await db.user_sessions.delete_one({"session_token": token})
    await db.revoked_tokens.insert_one({"token": token, "expires_at": now_utc() + timedelta(days=31)})
    return {"ok": True}


# ---------------------------------------------------------------- Triage logic
def _recommend_benefit(a: dict) -> Optional[str]:
    idade = a.get("idade") or 0
    sexo = (a.get("sexo") or "").upper()
    anos = a.get("anos_contribuicao") or 0

    if a.get("familiar_faleceu"):
        return "pensao_morte"
    if a.get("gestante_ou_teve_filho") or a.get("adotou_crianca"):
        return "salario_maternidade"
    if a.get("incapacidade_permanente") and a.get("trabalhou_com_carteira"):
        return "aposentadoria_invalidez"
    if a.get("trabalho_rural") and idade >= (55 if sexo == "F" else 60):
        return "aposentadoria_rural"
    if a.get("professor") and anos >= 25:
        return "aposentadoria_professor"
    if a.get("trabalho_perigoso") and anos >= 25:
        return "aposentadoria_especial"
    if a.get("tem_deficiencia") and a.get("trabalhou_com_carteira"):
        return "aposentadoria_pcd"
    if idade >= (62 if sexo == "F" else 65) and a.get("trabalhou_com_carteira") and anos >= 15:
        return "aposentadoria_idade"
    if anos >= (30 if sexo == "F" else 35):
        return "aposentadoria_tempo"
    if a.get("renda_familiar_baixa") and (a.get("tem_deficiencia") or idade >= 65):
        return "bpc"
    if a.get("acidente_no_trabalho") and (a.get("tempo_afastado_dias") or 0) < 15:
        return "auxilio_acidente"
    if a.get("tem_doenca_ou_acidente"):
        return "auxilio_doenca"
    return None


@api.post("/triage", response_model=TriageOut)
async def save_triage(body: TriageIn, user=Depends(get_user)):
    triage_id = f"tri_{uuid.uuid4().hex[:12]}"
    answers = body.dict(exclude_none=True)
    rec = _recommend_benefit(answers)
    doc = {
        "triage_id": triage_id,
        "user_id": user["user_id"],
        "answers": answers,
        "recommended_benefit": rec,
        "created_at": now_utc(),
    }
    await db.triages.insert_one(doc)
    return TriageOut(
        triage_id=triage_id,
        answers=answers,
        recommended_benefit=rec,
        benefit_name=BENEFIT_INFO.get(rec or "", None),
        created_at=doc["created_at"],
    )


@api.get("/triage/latest", response_model=Optional[TriageOut])
async def get_latest_triage(user=Depends(get_user)):
    doc = await db.triages.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    if not doc:
        return None
    return TriageOut(
        triage_id=doc["triage_id"],
        answers=doc.get("answers") or [],
        recommended_benefit=doc.get("recommended_benefit"),
        benefit_name=(doc.get("ai_result") or {}).get("benefit_name") or BENEFIT_INFO.get(doc.get("recommended_benefit") or "", None),
        eligible=bool(doc.get("recommended_benefit")) and (doc.get("ai_result") or {}).get("elegivel") is not False,
        created_at=doc["created_at"],
    )


# ---------------------------------------------------------------- AI
SYSTEM_PROMPT = (
    "Você é um assistente jurídico especializado em INSS no Brasil, treinado para falar com "
    "pessoas idosas e de baixa escolaridade. Fale em português simples, frases curtas, sem "
    "jargão jurídico. Use exemplos concretos. Você conhece os benefícios: Auxílio por "
    "Incapacidade Temporária (auxílio-doença), Auxílio-Acidente, Aposentadoria por Invalidez, "
    "BPC (LOAS), Pensão por Morte, Aposentadoria por Idade, por Tempo de Contribuição, "
    "Especial, da Pessoa com Deficiência, do Professor e Rural. Sempre oriente o passo-a-passo "
    "no Meu INSS e GOV.br. Nunca prometa resultado — explique que depende da análise do pedido. "
    "Seja acolhedor e paciente."
)


NO_INSS_RULE = (" REGRA DE TEXTO OBRIGATÓRIA: não use a sigla INSS para falar de benefícios ou serviços. Diga 'aposentadoria' ou 'benefício' "
                "(ex.: 'seu benefício', 'pedir a aposentadoria', 'a perícia médica', 'o pedido foi negado', 'o órgão analisa o pedido'). "
                "PODE escrever 'Meu INSS' quando se referir ao sistema/site/aplicativo do governo, e os links continuam iguais.")
_INSS_KEEP = re.compile(r"https?://\S+|\S+\.gov\.br\S*|[Mm]eu\s+INSS|INSS\s+Digital", re.I)
_INSS_SUBS = [(re.compile(r"\s*\(INSS\)"), ""),
              (re.compile(r"\b(em face d[oa]|contra o|R[ée]u:|Requerido:|R[ée]: ?)\s*INSS\b", re.I), lambda m: f"{m.group(1).replace('da', 'do')} Instituto Nacional do Seguro Social" if not m.group(1).endswith(":") else f"{m.group(1)} Instituto Nacional do Seguro Social"),
              (re.compile(r"\b(?:[Jj]unto ao|[Pp]erante o|[Pp]elo|[Dd]o|[Nn]o|[Aa]o) INSS\b"), ""),
              (re.compile(r"\bO INSS\b"), "O órgão"), (re.compile(r"\bo INSS\b"), "o órgão"), (re.compile(r"\bINSS\b"), "Previdência Social")]


def _no_inss(text, trim: bool = True):
    """Tira a sigla INSS de textos gerados (IA, resumos e documentos); mantém links e o nome do site Meu INSS."""
    if text and "eu Previdência Social" in text:
        text = re.sub(r"\b([Mm])eu Previdência Social\b", r"\1eu INSS", text)
    if not text or "INSS" not in text:
        return text
    keep = []
    t = _INSS_KEEP.sub(lambda m: keep.append(m.group(0)) or f"\x00{len(keep) - 1}\x00", text)
    for rx, rp in _INSS_SUBS:
        t = rx.sub(rp, t)
    if trim:  # no streaming os pedaços chegam com espaço nas pontas: não cortar
        t = re.sub(r"(?m)^[ \t]+", "", re.sub(r"[ \t]+(?=\n|$)", "", t))
    t = re.sub(r"[ \t]{2,}", " ", t).replace(" ,", ",").replace(" .", ".")
    return re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], t)


async def _stream_claude(session_id: str, text: str):
    from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=session_id,
        system_message=SYSTEM_PROMPT + NO_INSS_RULE,
    ).with_model("anthropic", "claude-sonnet-5-5")
    buf = ""  # junta os pedaços para não quebrar "Meu INSS" entre dois pedaços; segura as 3 últimas palavras
    try:
        async for ev in chat.stream_message(UserMessage(text=text)):
            if isinstance(ev, TextDelta):
                buf += ev.content
                cuts = [m.start() for m in re.finditer(r"\s+", buf)]
                if len(cuts) >= 3:
                    out, buf = buf[:cuts[-3]], buf[cuts[-3]:]
                    yield f"data: {_no_inss(out, False).replace(chr(10), chr(92) + 'n')}\n\n"
            elif isinstance(ev, StreamDone):
                break
        if buf:
            yield f"data: {_no_inss(buf, False).replace(chr(10), chr(92) + 'n')}\n\n"
    except Exception as e:
        logger.error("claude stream error: %s", e)
        yield f"data: [Erro: {str(e)}]\n\n"
    yield "data: [DONE]\n\n"


GEMINI_OWN_MODEL = "gemini-3-flash-preview"  # só com a assinatura própria da equipe (chave do Google AI Studio)
PLATFORM_MODEL = ("anthropic", "claude-sonnet-5-5")  # IA da plataforma (padrão)


async def _gemini_own_key() -> Optional[str]:
    """Chave Gemini própria da equipe (opcional), guardada criptografada. Sem ela, o app usa só a IA da plataforma."""
    g = await db.app_settings.find_one({"key": "gemini_own"}, {"_id": 0})
    if not g or not g.get("ct"):
        return None
    try:
        return _AESGCM(_PROT_KEY).decrypt(g["nonce"], g["ct"], b"gemini_own").decode()
    except Exception:
        return None


async def _gemini_own_failed(e: Exception):
    """A chave própria falhou: segue com a IA da plataforma e avisa a equipe (no máximo 1 aviso a cada 6 horas)."""
    logger.warning("gemini own key failed: %s", str(e)[:300])
    raw = str(e).lower()
    short = ("Chave inválida ou revogada" if any(k in raw for k in ("api key", "api_key", "authentication", "permission", "401", "403")) else
             "Limite da assinatura atingido" if any(k in raw for k in ("quota", "429", "rate", "exhausted")) else
             "Gemini fora do ar ou sem resposta")
    g = await db.app_settings.find_one({"key": "gemini_own"}, {"_id": 0, "warned_at": 1}) or {}
    upd = {"last_error": short, "last_error_at": now_utc()}
    if not g.get("warned_at") or (now_utc() - _aware(g["warned_at"])).total_seconds() > 21600:
        upd["warned_at"] = now_utc()
        _notify_admin_bg("A chave Gemini própria falhou", [f"Motivo: {short}", "O app seguiu com a IA da plataforma. Confira a chave em Admin > Configurações > IA."])
    await db.app_settings.update_one({"key": "gemini_own"}, {"$set": upd})


def _vision_images(data: bytes, mime: str) -> list:
    """Claude lê imagens: PDFs viram imagens (até 6 páginas)."""
    if mime == "application/pdf" or data[:4] == b"%PDF":
        import pypdfium2 as pdfium
        pdf, out = pdfium.PdfDocument(data), []
        for i in range(min(len(pdf), 6)):
            buf = io.BytesIO()
            pdf[i].render(scale=1.6).to_pil().convert("RGB").save(buf, "JPEG", quality=85)
            out.append(buf.getvalue())
        return out
    return [data]


async def _analyze_image_ai(image_bytes: bytes, mime: str, prompt: str, extra: Optional[list] = None) -> str:
    """Leitura de fotos e PDFs de documentos. Usa a chave Gemini própria da equipe, se houver; senão (ou se falhar) a IA da plataforma (Claude)."""
    from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContentWithMimeType, ImageContent
    files = [(image_bytes, mime)] + list(extra or [])
    own = await _gemini_own_key()
    if own:
        import tempfile
        ext_map = {"image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png", "image/webp": "webp", "application/pdf": "pdf"}
        tmps = []
        try:
            for b, m in files:
                tmp = tempfile.NamedTemporaryFile(suffix=f".{ext_map.get(m, 'bin')}", delete=False)
                tmp.write(b)
                tmp.close()
                tmps.append((tmp.name, m))
            chat = LlmChat(api_key=own, session_id=f"vision_{uuid.uuid4().hex[:8]}", system_message=SYSTEM_PROMPT).with_model("gemini", GEMINI_OWN_MODEL)
            r = await chat.send_message(UserMessage(text=prompt, file_contents=[FileContentWithMimeType(file_path=p, mime_type=m) for p, m in tmps]))
            out = (r.text if hasattr(r, "text") else str(r)).strip()
            if out:
                return out
            raise RuntimeError("resposta vazia")
        except Exception as e:
            await _gemini_own_failed(e)
        finally:
            for p, _ in tmps:
                with suppress(Exception):
                    os.unlink(p)
    imgs = []
    for b, m in files:
        imgs += await run_in_threadpool(_vision_images, b, m)
    chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"vision_{uuid.uuid4().hex[:8]}", system_message=SYSTEM_PROMPT).with_model(*PLATFORM_MODEL)
    r = await chat.send_message(UserMessage(text=prompt, file_contents=[ImageContent(base64.b64encode(x).decode()) for x in imgs[:12]]))
    return (r.text if hasattr(r, "text") else str(r)).strip()


@api.post("/ai/ask")
async def ai_ask(body: AIAskIn, user=Depends(get_user)):
    session_id = f"ai_{user['user_id']}"
    prompt = body.question
    if body.context:
        prompt = f"Contexto:\n{body.context}\n\nPergunta: {body.question}"
    gen = _stream_claude(session_id, prompt)
    return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@api.post("/ai/triage-analysis")
async def ai_triage_analysis(user=Depends(get_user)):
    triage = await db.triages.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    if not triage:
        raise HTTPException(status_code=404, detail="no_triage_found")
    ans = triage.get("answers", {})
    rec = triage.get("recommended_benefit")
    benefit_name = BENEFIT_INFO.get(rec or "", "Benefício a ser avaliado")
    if triage.get("qa"):
        qa = "\n".join(f"- {x.get('q')}: {x.get('a')}" for x in triage["qa"] if isinstance(x, dict))
        ai = triage.get("ai_result") or {}
        prompt = (f"O cliente fez a análise por perguntas. Respostas:\n{qa}\n\nConclusão da análise: {ai.get('benefit_name') or benefit_name}"
                  f" ({'tem chance de direito' if ai.get('elegivel') is not False else 'ainda não cumpre os requisitos'}). {ai.get('explicacao') or ''}\n\n"
                  "Escreva só o RESULTADO DA ANÁLISE, curto e em português bem simples: o que a pessoa provavelmente tem direito e por quê (3 a 5 frases). "
                  "NÃO liste documentos nem passo a passo. Não use títulos. Nunca prometa aprovação. Máximo 120 palavras.")
        gen = _stream_claude(f"triage_{triage['triage_id']}", prompt)
        return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    prompt = (
        f"O cliente respondeu a triagem:\n"
        f"- Idade: {ans.get('idade')} | Sexo: {ans.get('sexo')}\n"
        f"- Anos de contribuição ao INSS: {ans.get('anos_contribuicao')}\n"
        f"- Tem doença ou sofreu acidente: {ans.get('tem_doenca_ou_acidente')}\n"
        f"- Tem laudo médico: {ans.get('tem_laudo_medico')}\n"
        f"- Dias afastado do trabalho: {ans.get('tempo_afastado_dias')}\n"
        f"- Incapacidade permanente: {ans.get('incapacidade_permanente')}\n"
        f"- Contribuiu INSS (carteira assinada): {ans.get('trabalhou_com_carteira')}\n"
        f"- Tipo de deficiência: {ans.get('tipo_deficiencia') or '-'}\n"
        f"- Trabalho perigoso/insalubre: {ans.get('trabalho_perigoso')}\n"
        f"- Trabalho rural: {ans.get('trabalho_rural')}\n"
        f"- Professor: {ans.get('professor')}\n"
        f"- Familiar faleceu: {ans.get('familiar_faleceu')}\n"
        f"- Renda familiar baixa: {ans.get('renda_familiar_baixa')}\n"
        f"- Tem deficiência: {ans.get('tem_deficiencia')}\n"
        f"- Acidente no trabalho: {ans.get('acidente_no_trabalho')}\n"
        f"- Sintomas: {ans.get('sintomas')}\n\n"
        f"Benefício sugerido pelo sistema: {benefit_name}.\n\n"
        f"Escreva só o RESULTADO DA ANÁLISE, curto e em português bem simples: o que a pessoa provavelmente tem direito e por quê (3 a 5 frases). "
        f"NÃO liste documentos nem passo a passo (isso fica no guia). Nunca prometa aprovação. Máximo 120 palavras."
    )
    session_id = f"triage_{triage['triage_id']}"
    gen = _stream_claude(session_id, prompt)
    return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------- Documents
@api.post("/upload", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    kind: str = Form("outros"),
    user=Depends(get_user),
):
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty_file")
    ext = (file.filename or "file").split(".")[-1].lower() if "." in (file.filename or "") else "bin"
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    path = f"{APP_NAME}/uploads/{user['user_id']}/{doc_id}.{ext}"
    content_type = file.content_type or "application/octet-stream"
    try:
        result = await run_in_threadpool(_put_object_sync, path, data, content_type)
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else 500
        logger.error("storage put failed %s", e)
        if code == 402:
            raise HTTPException(status_code=402, detail="storage_credits_exhausted")
        raise HTTPException(status_code=500, detail="storage_upload_failed")
    doc = {
        "doc_id": doc_id,
        "user_id": user["user_id"],
        "kind": kind,
        "filename": file.filename or f"{doc_id}.{ext}",
        "storage_path": result["path"],
        "size": len(data),
        "content_type": content_type,
        "created_at": now_utc(),
        "analysis": None,
        "detected_type": None,
    }
    await db.documents.insert_one(doc)
    asyncio.create_task(_drive_save_document(user, dict(doc), data))
    asyncio.create_task(_legal_docs_received(user["user_id"], doc["filename"]))
    if kind in MED_EXAM_KINDS:
        asyncio.create_task(_notify_doctor_exam(user, doc["filename"]))
    if kind == "guia_inss":
        r = await db.users.update_one({"user_id": user["user_id"], "maternity_contrib.status": "pendente"},
                                      {"$set": {"maternity_contrib.status": "enviado", "maternity_contrib.sent_at": now_utc(), "maternity_contrib.doc_id": doc_id}})
        if r.modified_count:
            await _notify(user["user_id"], "Comprovante recebido", "Recebemos o comprovante de pagamento do INSS. Nossa equipe vai conferir. Guarde o papel original.", "info")
            _notify_admin_bg("Gestante enviou o comprovante do INSS", [f"Cliente: {user.get('name') or '-'} ({user.get('email') or '-'})", "Conferir se o pagamento foi feito em dia e antes do parto."])
    _emit_bg("document.uploaded", {"user_id": user["user_id"], "doc_id": doc_id, "kind": kind})
    return DocumentOut(**{k: doc[k] for k in ["doc_id", "kind", "filename", "storage_path", "size", "content_type", "created_at", "analysis", "detected_type"]})


@api.get("/documents", response_model=List[DocumentOut])
async def list_documents(user=Depends(get_user)):
    q = {"user_id": user["user_id"], "legal_internal": {"$ne": True}}  # petição do advogado fica só com o advogado e a equipe
    if await _personal_docs_missing(user["user_id"]):
        q["generated"] = {"$ne": True}  # contrato, termos e declarações só aparecem depois dos documentos pessoais
    cur = db.documents.find(q, {"_id": 0}).sort("created_at", DESCENDING)
    docs = await cur.to_list(200)
    return [_doc_out(d) for d in docs]


@api.get("/files/{doc_id}")
async def download_document(doc_id: str, user=Depends(get_user)):
    doc = await db.documents.find_one({"doc_id": doc_id, "user_id": user["user_id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="not_found")
    if doc.get("generated") or doc.get("kind") == "carta_ppp":
        await _require_personal_docs(user["user_id"])
    try:
        content, ctype = await run_in_threadpool(_get_object_sync, doc["storage_path"])
    except Exception as e:
        logger.error("storage get failed: %s", e)
        raise HTTPException(status_code=500, detail="storage_download_failed")
    return Response(content=content, media_type=ctype)


@api.post("/documents/{doc_id}/analyze")
async def analyze_document(doc_id: str, user=Depends(get_user)):
    doc = await db.documents.find_one({"doc_id": doc_id, "user_id": user["user_id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="not_found")
    try:
        content, ctype = await run_in_threadpool(_get_object_sync, doc["storage_path"])
    except Exception as e:
        logger.error("storage get failed: %s", e)
        raise HTTPException(status_code=502, detail="storage_unavailable")
    prompt = (
        "Analise este documento enviado pelo cliente (pode ser laudo médico, RG, CPF, CNIS, "
        "comprovante, ou outro). Em português simples para idoso:\n"
        "1) Identifique o tipo do documento em UMA palavra (laudo_medico, rg, cnh, cpf, cnis, "
        "comprovante_residencia, carteira_trabalho, certidao_obito, certidao_nascimento, certidao_casamento, atestado, receita, exame, ppp, cadunico, cat, guia_inss (guia/comprovante de pagamento do INSS - GPS), "
        "carta_concessao, carta_indeferimento, hiscre (extrato de pagamento do benefício), outros).\n"
        "2) Diga o que você entendeu dele em até 3 frases curtas.\n"
        "3) Diga qual benefício do INSS esse documento ajuda a pedir (auxílio-doença, "
        "aposentadoria por invalidez, BPC, pensão por morte, aposentadoria por idade, etc.).\n"
        "4) Diga se está legível ou se precisa tirar outra foto.\n"
        "5) Extraia os dados principais que aparecem (nome, CPF, datas, CID, empresa, valores), em uma linha.\n"
        "6) Se a foto estiver ruim, explique em 1 frase simples como tirar uma foto melhor (luz, foco, documento inteiro, sem reflexo).\n\n"
        "Responda no formato EXATO:\n"
        "TIPO: <uma_palavra>\n"
        "RESUMO: <texto curto>\n"
        "BENEFICIO: <nome do benefício>\n"
        "QUALIDADE: <boa|ruim> - <motivo>\n"
        "DADOS: <dados extraídos ou '-'>\n"
        "DICA_FOTO: <como tirar uma foto melhor, ou '-'>\n"
        "Se for laudo médico ou atestado, acrescente MAIS UMA linha, conferindo o que aparece de verdade na imagem:\n"
        "CHECAGEM_LAUDO: CID=<sim|nao>; DATA=<dd/mm/aaaa da emissão ou nao>; ASSINATURA=<sim|nao>; CRM=<sim|nao>; ORIGEM=<sim|nao|nao_se_aplica>\n"
        "(ORIGEM = o laudo explica como/onde/quando aconteceu o acidente; use nao_se_aplica quando a doença não tem relação com acidente.)"
    )
    try:
        text = await _analyze_image_ai(content, ctype, prompt)
    except Exception as e:
        logger.error("vision analyze error: %s", e)
        raise HTTPException(status_code=500, detail="ai_analysis_failed")

    detected = None
    for line in text.splitlines():
        if line.upper().startswith("TIPO:"):
            detected = line.split(":", 1)[1].strip().lower().replace(" ", "_")
            break

    upd = {"analysis": text, "detected_type": detected, "laudo_check": _laudo_check(text)}
    notice = None
    new_kind = DETECTED_KIND.get(detected or "")
    if new_kind and doc["kind"] not in SIGN_KINDS and new_kind not in SAME_KIND.get(doc["kind"], (doc["kind"],)):
        # o arquivo parece ser de outro tópico: avisa e organiza no lugar certo
        notice = (f"Este arquivo foi enviado em “{KIND_LABEL.get(doc['kind'], doc['kind'])}”, mas parece ser “{KIND_LABEL.get(new_kind, new_kind)}”. "
                  f"Nós o guardamos em “{KIND_LABEL.get(new_kind, new_kind)}”. Se o tópico “{KIND_LABEL.get(doc['kind'], doc['kind'])}” for obrigatório, envie o documento certo.")
        upd.update({"kind": new_kind, "moved_from": doc["kind"]})
        doc["kind"] = new_kind
    linhas = {ln.split(":", 1)[0].strip().upper(): ln.split(":", 1)[1].strip() for ln in text.splitlines() if ":" in ln}
    qual, dica = linhas.get("QUALIDADE", ""), linhas.get("DICA_FOTO", "-")
    problema = None
    if qual.lower().startswith("ruim"):
        problema = {"tipo": "ilegivel", "titulo": "Não deu para ler este documento",
                    "texto": "A leitura não foi feita porque o arquivo está com defeito, cortado ou sem nitidez. Nada foi cobrado.",
                    "dica": dica if dica and dica != "-" else "Use luz natural, apoie o documento numa mesa e enquadre a folha inteira, sem reflexo."}
        upd["problema"] = "ilegivel"
    elif notice:
        problema = {"tipo": "outro_documento", "titulo": "Este parece ser outro documento", "texto": notice, "dica": None}
    await db.documents.update_one({"doc_id": doc_id, "user_id": user["user_id"]}, {"$set": upd})
    doc["analysis"] = text
    doc["detected_type"] = detected
    doc["laudo_check"] = upd["laudo_check"]
    out = _doc_out(doc, notice).model_dump()
    out["problema"] = problema
    return out


# ---------------------------------------------------------------- Lawyers
LAWYER_SEED = [
    {
        "lawyer_id": "lw_ana_silva",
        "name": "Dra. Ana Silva",
        "specialty": "Direito Previdenciário",
        "oab": "OAB/SP 123.456",
        "rating": 4.9,
        "reviews_count": 187,
        "photo_url": "https://images.unsplash.com/photo-1594744803329-e58b31de8bf5?w=400",
        "bio": "Especialista em Aposentadoria e BPC. Mais de 15 anos de experiência no INSS.",
        "price_consultation": 0.0,
    },
    {
        "lawyer_id": "lw_carlos_mendes",
        "name": "Dr. Carlos Mendes",
        "specialty": "Benefícios por Incapacidade",
        "oab": "OAB/RJ 234.567",
        "rating": 4.8,
        "reviews_count": 143,
        "photo_url": "https://images.unsplash.com/photo-1560250097-0b93528c311a?w=400",
        "bio": "Atendimento humanizado para idosos. Especialista em recursos administrativos.",
        "price_consultation": 0.0,
    },
    {
        "lawyer_id": "lw_mariana_costa",
        "name": "Dra. Mariana Costa",
        "specialty": "Pensão por Morte e BPC",
        "oab": "OAB/MG 345.678",
        "rating": 5.0,
        "reviews_count": 92,
        "photo_url": "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?w=400",
        "bio": "Advogada acolhedora. Atende famílias em luto e pessoas com deficiência.",
        "price_consultation": 0.0,
    },
    {
        "lawyer_id": "lw_roberto_alves",
        "name": "Dr. Roberto Alves",
        "specialty": "Aposentadoria Especial e Acidente de Trabalho",
        "oab": "OAB/RS 456.789",
        "rating": 4.7,
        "reviews_count": 76,
        "photo_url": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400",
        "bio": "Especialista em aposentadoria especial e acidentes de trabalho. Primeira consulta gratuita.",
        "price_consultation": 0.0,
    },
]


async def _seed_lawyers():
    deleted = set(((await db.app_settings.find_one({"key": "deleted_lawyers"})) or {}).get("ids", []))
    for lw in LAWYER_SEED:
        if lw["lawyer_id"] in deleted:
            continue
        await db.lawyers.update_one({"lawyer_id": lw["lawyer_id"]}, {"$setOnInsert": lw}, upsert=True)


@api.get("/lawyers", response_model=List[LawyerOut])
async def list_lawyers(user=Depends(get_user)):
    """Cliente só vê o advogado designado a ele; a equipe vê todos."""
    q = {}
    if user.get("role") != "admin":
        u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "responsible_lawyer_id": 1})
        if not (u or {}).get("responsible_lawyer_id"):
            return []
        q = {"lawyer_id": u["responsible_lawyer_id"]}
    rows = await db.lawyers.find(q, {"_id": 0}).sort("rating", DESCENDING).to_list(50)
    return [LawyerOut(**r) for r in rows]


@api.get("/lawyers/{lawyer_id}", response_model=LawyerOut)
async def get_lawyer(lawyer_id: str, user=Depends(get_user)):
    if user.get("role") != "admin":
        u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "responsible_lawyer_id": 1})
        if (u or {}).get("responsible_lawyer_id") != lawyer_id:
            raise HTTPException(status_code=404, detail="not_found")
    r = await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 0})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    return LawyerOut(**r)


# ---------------------------------------------------------------- Admin / roles
async def _act_as(user: dict, act: str, method: str = "GET") -> dict:
    """Troca de perfil: equipe, médico ou advogado podem entrar como usuário; a equipe também entra como qualquer médico ou advogado."""
    act = (act or "").strip()
    role = user.get("role") or "user"
    if not act or role not in ("admin", "doctor", "lawyer"):
        return user
    if act == "user":
        return {**user, "role": "user", "real_role": role, "acting_as": "user"}
    if role != "admin":
        return user
    kind, _, rid = act.partition(":")
    coll = {"doctor": db.doctors, "lawyer": db.lawyers}.get(kind)
    rec = await coll.find_one({f"{kind}_id": rid}, {"_id": 0, "user_id": 1}) if coll is not None and rid else None
    target = await db.users.find_one({"user_id": rec["user_id"], "role": kind}, {"_id": 0}) if rec and rec.get("user_id") else None
    if not target:
        raise HTTPException(status_code=409, detail="perfil_sem_acesso")
    if method not in ("GET", "HEAD", "OPTIONS"):  # ações da equipe no perfil de médico/advogado ficam registradas
        await db.audit_log.insert_one({"action": "act_as", "as": act, "target_user_id": target["user_id"], "by": user["user_id"], "method": method, "created_at": now_utc()})
    return {**target, "real_role": "admin", "acting_as": act, "acting_admin_id": user["user_id"]}


@api.get("/auth/profiles")
async def auth_profiles(user=Depends(get_user)):
    """Perfis em que a conta pode entrar (tela de escolha depois do login). Vale para login por senha e por Google."""
    role = user.get("real_role") or user.get("role") or "user"
    own = {"admin": ("", "Equipe de Suporte Administrativo", "Painel da equipe")}  # perfis de médico e advogado saíram com o marketplace
    out = []
    if role in own:
        out.append({"key": "", "kind": role, "title": own[role][1], "sub": own[role][2]})
    out.append({"key": "user", "kind": "user", "title": "Usuário", "sub": "Usar o app como cliente"})
    return {"role": role, "profiles": out if role in own else []}


async def require_admin(user=Depends(get_user)) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="admin_only")
    return user


async def _seed_admin():
    email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD") or ""
    if not email or not password:
        return
    await db.users.update_one(
        {"email": email},
        {
            "$set": {"role": "admin"},
            "$setOnInsert": {
                "user_id": f"user_{uuid.uuid4().hex[:12]}",
                "email": email,
                "name": "Equipe Aposentei!",
                "picture": None,
                "provider": "email",
                "password_hash": hash_password(password),
                "created_at": now_utc(),
            },
        },
        upsert=True,
    )


class ProfileIn(BaseModel):
    rg: Optional[str] = None
    endereco: Optional[str] = None
    cidade: Optional[str] = None
    estado_civil: Optional[str] = None
    profissao: Optional[str] = None
    nacionalidade: Optional[str] = None
    name: Optional[str] = None
    cpf: Optional[str] = None
    phone: Optional[str] = None
    whatsapp: Optional[str] = None
    cep: Optional[str] = None
    logradouro: Optional[str] = None
    numero: Optional[str] = None
    complemento: Optional[str] = None
    bairro: Optional[str] = None
    uf: Optional[str] = None
    best_time: Optional[str] = None
    nascimento: Optional[str] = None


CONTACT_REQUIRED = ("whatsapp", "cep", "logradouro", "numero", "bairro", "cidade", "uf")


def _contact_complete(u: dict) -> bool:
    return all(u.get(k) for k in CONTACT_REQUIRED)


EXTRACT_PROMPT = (
    "Leia esta foto de documento brasileiro (RG, CNH, CPF, certidão, comprovante de residência ou carteira de trabalho). Extraia SOMENTE o que estiver legível. "
    'Responda SOMENTE JSON: {"tipo":"rg|cnh|cpf|certidao|comprovante|ctps|outro","profissao":"","name":"","cpf":"","rg":"","nascimento":"dd/mm/aaaa","nacionalidade":"",'
    '"estado_civil":"","cep":"","logradouro":"","numero":"","complemento":"","bairro":"","cidade":"","uf":""}. '
    "Para comprovante de residência, preencha só o endereço (o nome no comprovante pode ser de outra pessoa: não use em name). Na carteira de trabalho, use em profissao o cargo do contrato mais recente. Deixe vazio o que não aparecer."
)
EXTRACT_FIELDS = ("profissao", "name", "cpf", "rg", "nascimento", "nacionalidade", "estado_civil", "cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf")


class ExtractIn(BaseModel):
    doc_ids: List[str]


@api.post("/profile/extract")
async def profile_extract(body: ExtractIn, user=Depends(get_user)):
    """IA lê as fotos dos documentos e sugere os dados para preencher contratos, procuração e termos (o cliente confere antes de salvar)."""
    out: dict = {}
    async def _read(doc_id: str):
        d = await db.documents.find_one({"doc_id": doc_id, "user_id": user["user_id"]}, {"_id": 0})
        if not d:
            return None
        try:
            content, ctype = await run_in_threadpool(_get_object_sync, d["storage_path"])
            raw = await _analyze_image_ai(content, d.get("content_type") or ctype, EXTRACT_PROMPT)
            m = re.search(r"\{[\s\S]*\}", raw or "")
            return d, (json.loads(m.group(0)) if m else {})
        except Exception as e:
            logger.warning("extract failed %s: %s", doc_id, e)
            return None
    for res in await asyncio.gather(*[_read(i) for i in body.doc_ids[:8]]):
        if not res:
            continue
        d, data = res
        doc_id = d["doc_id"]
        addr_doc = data.get("tipo") == "comprovante"
        for k in EXTRACT_FIELDS:
            v = str(data.get(k) or "").strip()
            if not v or (addr_doc and k == "name"):
                continue
            if addr_doc and k in ("cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf"):
                out[k] = v  # endereço do comprovante tem prioridade
            else:
                out.setdefault(k, v)
        await db.documents.update_one({"doc_id": doc_id}, {"$set": {"detected_type": data.get("tipo") or d.get("kind")}})
    for k in ("cpf", "cep"):
        if k in out:
            out[k] = re.sub(r"\D", "", out[k])
    if out.get("uf"):
        out["uf"] = re.sub(r"[^A-Za-z]", "", out["uf"]).upper()[:2]
    return {"fields": out}


@api.put("/profile", response_model=UserOut)
async def update_profile(body: ProfileIn, user=Depends(get_user)):
    upd = {}
    if body.name is not None and body.name.strip():
        upd["name"] = body.name.strip()
    if body.cpf is not None:
        cpf = re.sub(r"\D", "", body.cpf)
        if cpf and len(cpf) != 11:
            raise HTTPException(status_code=400, detail="cpf_invalido")
        upd["cpf"] = cpf
    if body.phone is not None:
        upd["phone"] = re.sub(r"\D", "", body.phone)
    for k in ("whatsapp", "cep"):
        v = getattr(body, k)
        if v is not None:
            digits = re.sub(r"\D", "", v)
            if digits and ((k == "cep" and len(digits) != 8) or (k == "whatsapp" and len(digits) not in (10, 11))):
                raise HTTPException(status_code=400, detail=f"{k}_invalido")
            upd[k] = digits
    if body.uf is not None:
        upd["uf"] = re.sub(r"[^A-Za-z]", "", body.uf).upper()[:2]
    for k in ("rg", "endereco", "cidade", "estado_civil", "profissao", "nacionalidade", "logradouro", "numero", "complemento", "bairro", "best_time", "nascimento"):
        v = getattr(body, k)
        if v is not None:
            upd[k] = v.strip()[:200]
    addr_keys = ("logradouro", "numero", "complemento", "bairro", "cidade", "uf", "cep")
    if any(k in upd for k in addr_keys):
        merged = {**user, **upd}
        parts = [merged.get("logradouro"), merged.get("numero"), merged.get("complemento"), merged.get("bairro"),
                 f"{merged.get('cidade') or ''}{'/' + merged['uf'] if merged.get('uf') else ''}", f"CEP {merged['cep'][:5]}-{merged['cep'][5:]}" if merged.get("cep") else None]
        upd["endereco"] = ", ".join(x for x in parts if x)
    if upd:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": upd})
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "password_hash": 0})
    u["contact_complete"] = _contact_complete(u)
    if upd:
        asyncio.create_task(_save_client_sheet(u))
        _emit_bg("client.updated", {"user_id": u["user_id"], "name": u.get("name"), "email": u.get("email"), "whatsapp": u.get("whatsapp"),
                                    "phone": u.get("phone"), "endereco": u.get("endereco"), "best_time": u.get("best_time"), "source": u.get("source")})
    if upd and await db.documents.count_documents({"user_id": user["user_id"], "generated": True}) and not await db.documents.count_documents({"user_id": user["user_id"], "generated": True, "signed": True}):
        try:
            await _generate_legal_docs(u)
        except Exception as e:
            logger.error("regen legal docs failed: %s", e)
    return UserOut(**u)


async def _save_client_sheet(u: dict):
    """Ficha do cliente (dados e contatos) salva na pasta individual do cliente no Drive."""
    try:
        lines = [
            f"FICHA DO CLIENTE — {u.get('name')}", f"Atualizada em {datetime.now(TZ).strftime('%d/%m/%Y %H:%M')}", "",
            f"E-mail: {u.get('email')}", f"WhatsApp: {u.get('whatsapp') or '-'}", f"Telefone: {u.get('phone') or '-'}",
            f"Melhor horário para contato: {u.get('best_time') or '-'}", f"Endereço: {u.get('endereco') or '-'}",
            f"CPF: {_fmt_cpf(u.get('cpf'))}", f"RG: {u.get('rg') or '-'}", f"Estado civil: {u.get('estado_civil') or '-'}",
            f"Profissão: {u.get('profissao') or '-'}", f"Origem: {u.get('source') or '-'}", "", await _client_summary(u),
        ]
        await _drive_save(u, "Ficha do cliente.txt", "\n".join(lines).encode("utf-8"), "text/plain")
    except Exception as e:
        logger.warning("client sheet failed: %s", e)


@api.get("/cep/{cep}")
async def lookup_cep(cep: str, user=Depends(get_user)):
    c = re.sub(r"\D", "", cep)
    if len(c) != 8:
        raise HTTPException(status_code=400, detail="cep_invalido")
    try:
        async with httpx.AsyncClient(timeout=10) as hc:
            r = await hc.get(f"https://viacep.com.br/ws/{c}/json/")
        d = r.json()
    except Exception:
        raise HTTPException(status_code=502, detail="cep_indisponivel")
    if d.get("erro"):
        raise HTTPException(status_code=404, detail="cep_nao_encontrado")
    return {"cep": c, "logradouro": d.get("logradouro"), "bairro": d.get("bairro"), "cidade": d.get("localidade"), "uf": d.get("uf")}


# ---------------------------------------------------------------- Meta: login com Facebook + leads de anúncios
META_GRAPH = "https://graph.facebook.com/v21.0"


def _meta_verify_token() -> str:
    return os.environ.get("META_WEBHOOK_VERIFY_TOKEN") or _hashlib.sha256(f"meta-verify:{JWT_SECRET}".encode()).hexdigest()[:24]


def _meta_ready() -> bool:
    return bool(os.environ.get("META_APP_ID") and os.environ.get("META_APP_SECRET"))


def _return_ok(url: str, base: str) -> bool:
    return url.startswith(base + "/") or bool(re.match(r"^(frontend|exp|exps)://", url))


@api.get("/auth/facebook/start")
async def facebook_start(req: Request, return_to: str, source: str = ""):
    from fastapi.responses import RedirectResponse
    from urllib.parse import urlencode
    if not _meta_ready():
        raise HTTPException(status_code=503, detail="facebook_nao_configurado")
    base = _public_base(req)
    if not _return_ok(return_to, base):
        raise HTTPException(status_code=400, detail="retorno_invalido")
    state = pysecrets.token_urlsafe(24)
    redirect_uri = f"{base}/api/auth/facebook/callback"
    await db.oauth_states.insert_one({"state": state, "return_to": return_to, "redirect_uri": redirect_uri, "source": _clean_source(source), "created_at": now_utc()})
    q = urlencode({"client_id": os.environ["META_APP_ID"], "redirect_uri": redirect_uri, "state": state, "response_type": "code", "scope": "public_profile,email"})
    return RedirectResponse(f"https://www.facebook.com/dialog/oauth?{q}")


@api.get("/auth/facebook/callback")
async def facebook_callback(code: str = "", state: str = "", error: str = ""):
    from fastapi.responses import RedirectResponse
    st = await db.oauth_states.find_one_and_delete({"state": state}) if state else None
    if not st or st["created_at"].replace(tzinfo=timezone.utc) < now_utc() - timedelta(minutes=10):
        raise HTTPException(status_code=400, detail="state_invalido")
    sep = "&" if "?" in st["return_to"] else "?"
    if error or not code:
        return RedirectResponse(f"{st['return_to']}{sep}fb_error=cancelado")
    try:
        async with httpx.AsyncClient(timeout=15) as hc:
            t = await hc.get(f"{META_GRAPH}/oauth/access_token", params={"client_id": os.environ["META_APP_ID"], "client_secret": os.environ["META_APP_SECRET"], "redirect_uri": st["redirect_uri"], "code": code})
            t.raise_for_status()
            me = await hc.get(f"{META_GRAPH}/me", params={"fields": "id,name,email,picture.type(large)", "access_token": t.json()["access_token"]})
            me.raise_for_status()
        prof = me.json()
    except Exception as e:
        logger.error("facebook login failed: %s", e)
        return RedirectResponse(f"{st['return_to']}{sep}fb_error=falha")
    fb_id = str(prof["id"])
    email = (prof.get("email") or f"fb_{fb_id}@facebook.local").lower()
    pic = ((prof.get("picture") or {}).get("data") or {}).get("url")
    u = await db.users.find_one({"$or": [{"facebook_id": fb_id}, {"email": email}]}, {"_id": 0})
    if u:
        await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"facebook_id": fb_id, "picture": u.get("picture") or pic}})
        user_id = u["user_id"]
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({"user_id": user_id, "email": email, "name": prof.get("name") or "Cliente", "picture": pic, "provider": "facebook",
                                   "facebook_id": fb_id, "source": st.get("source") or "facebook_login", "created_at": now_utc()})
        _emit_bg("client.created", {"user_id": user_id, "name": prof.get("name"), "email": email, "source": st.get("source") or "facebook_login"})
    ticket = pysecrets.token_urlsafe(32)
    await db.oauth_tickets.insert_one({"ticket": ticket, "user_id": user_id, "created_at": now_utc()})
    return RedirectResponse(f"{st['return_to']}{sep}fb_ticket={ticket}")


class TicketIn(BaseModel):
    ticket: str


@api.post("/auth/facebook/exchange", response_model=AuthOut)
async def facebook_exchange(body: TicketIn):
    t = await db.oauth_tickets.find_one_and_delete({"ticket": body.ticket})
    if not t or t["created_at"].replace(tzinfo=timezone.utc) < now_utc() - timedelta(minutes=3):
        raise HTTPException(status_code=401, detail="ticket_invalido")
    u = await db.users.find_one({"user_id": t["user_id"]}, {"_id": 0, "password_hash": 0})
    u["contact_complete"] = _contact_complete(u)
    return {"session_token": make_jwt(u["user_id"]), "user": UserOut(**u)}


class AppleIn(BaseModel):
    identity_token: str
    name: Optional[str] = None
    source: Optional[str] = None


_apple_jwks = jwt.PyJWKClient("https://appleid.apple.com/auth/keys")


@api.post("/auth/apple", response_model=AuthOut)
async def auth_apple(body: AppleIn):
    """Entrar com a Apple (iOS): confere o token de identidade nas chaves públicas da Apple e cria/entra na conta."""
    auds = [a.strip() for a in os.environ.get("APPLE_AUDIENCES", "com.aposentei,com.emergent.inssfacil.tzyj0l,host.exp.Exponent").split(",") if a.strip()]
    try:
        key = await run_in_threadpool(_apple_jwks.get_signing_key_from_jwt, body.identity_token)
        claims = jwt.decode(body.identity_token, key.key, algorithms=["RS256"], audience=auds, issuer="https://appleid.apple.com")
    except Exception as e:
        logger.warning("apple login failed: %s", e)
        raise HTTPException(status_code=401, detail="token_apple_invalido")
    sub = claims["sub"]
    email = (claims.get("email") or f"apple_{sub}@apple.local").lower()
    u = await db.users.find_one({"apple_sub": sub}, {"_id": 0}) or await db.users.find_one({"email": email}, {"_id": 0})
    if u and u.get("deletion_requested_at"):
        raise HTTPException(status_code=401, detail="token_apple_invalido")
    if u:
        user_id = u["user_id"]
        await db.users.update_one({"user_id": user_id}, {"$set": {"apple_sub": sub}})
    else:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        name = (body.name or "").strip()[:120] or "Cliente"
        src = _clean_source(body.source) or "direto"
        await db.users.insert_one({"user_id": user_id, "email": email, "name": name, "picture": None, "provider": "apple", "apple_sub": sub, "source": src, "created_at": now_utc()})
        _emit_bg("client.created", {"user_id": user_id, "name": name, "email": email, "source": src})
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    u["contact_complete"] = _contact_complete(u)
    return {"session_token": make_jwt(user_id), "user": UserOut(**u)}


@api.get("/auth/providers")
async def auth_providers():
    return {"facebook": _meta_ready()}


@api.get("/webhooks/meta")
async def meta_verify(req: Request):
    from fastapi.responses import PlainTextResponse
    q = req.query_params
    if q.get("hub.mode") == "subscribe" and _hmac.compare_digest(q.get("hub.verify_token", ""), _meta_verify_token()):
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(status_code=403, detail="verificacao_falhou")


def _lead_fields(field_data: list) -> dict:
    f = {x.get("name"): (x.get("values") or [""])[0] for x in field_data or []}
    pick = lambda *keys: next((f[k] for k in keys if f.get(k)), None)
    return {"name": pick("full_name", "nome_completo", "nome", "first_name"), "email": pick("email", "e-mail"),
            "phone": re.sub(r"\D", "", pick("phone_number", "telefone", "whatsapp") or "") or None, "raw": f}


async def _process_lead(lead_id: str, page_id: str):
    token = os.environ.get("META_PAGE_ACCESS_TOKEN")
    if not token:
        return
    try:
        async with httpx.AsyncClient(timeout=15) as hc:
            r = await hc.get(f"{META_GRAPH}/{lead_id}", params={"fields": "created_time,id,ad_id,ad_name,form_id,platform,field_data", "access_token": token})
            r.raise_for_status()
        d = r.json()
    except Exception as e:
        logger.error("meta lead fetch %s failed: %s", lead_id, e)
        await db.leads.update_one({"leadgen_id": lead_id}, {"$set": {"error": str(e)[:160]}})
        return
    info = _lead_fields(d.get("field_data"))
    src = "instagram_anuncio" if (d.get("platform") or "").lower() in ("ig", "instagram") else "facebook_anuncio"
    await db.leads.update_one({"leadgen_id": lead_id}, {"$set": {**{k: v for k, v in info.items()}, "source": src, "ad_name": d.get("ad_name"),
                                                                "form_id": d.get("form_id"), "error": None}})
    _emit_bg("lead.created", {"leadgen_id": lead_id, "source": src, **{k: v for k, v in info.items() if k != "raw"}})
    cfg = await _get_config()
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Novo contato pelo {'Instagram' if src.startswith('instagram') else 'Facebook'}",
                             html=f"<p>Novo interessado no anúncio <b>{_esc(d.get('ad_name') or '')}</b>:</p><p>{_esc(info.get('name') or '-')}<br>{_esc(info.get('phone') or '-')}<br>{_esc(info.get('email') or '-')}</p>")


@api.post("/webhooks/meta")
async def meta_webhook(req: Request):
    raw = await req.body()
    secret = os.environ.get("META_APP_SECRET") or ""
    sig = req.headers.get("x-hub-signature-256") or ""
    if not secret or not _hmac.compare_digest(sig, "sha256=" + _hmac.new(secret.encode(), raw, _hashlib.sha256).hexdigest()):
        raise HTTPException(status_code=403, detail="assinatura_invalida")
    payload = json.loads(raw or b"{}")
    for entry in payload.get("entry", []) if payload.get("object") == "page" else []:
        for ch in entry.get("changes", []):
            v = ch.get("value") or {}
            lid = str(v.get("leadgen_id") or "")
            if ch.get("field") != "leadgen" or not lid:
                continue
            res = await db.leads.update_one({"leadgen_id": lid}, {"$setOnInsert": {"leadgen_id": lid, "lead_id": f"lead_{uuid.uuid4().hex[:10]}", "page_id": str(entry.get("id")),
                                                                                  "status": "novo", "source": "facebook_anuncio", "created_at": now_utc()}}, upsert=True)
            if res.upserted_id:
                asyncio.create_task(_process_lead(lid, str(entry.get("id"))))
    return {"ok": True}


LEAD_STATUS = {"novo": "Novo", "contatado": "Já contatado", "virou_cliente": "Virou cliente", "descartado": "Descartado"}


@api.get("/admin/leads")
async def admin_leads(admin=Depends(require_admin)):
    rows = await db.leads.find({}, {"_id": 0, "raw": 0}).sort("created_at", DESCENDING).to_list(300)
    counts = {}
    async for x in db.users.aggregate([{"$match": {"role": {"$nin": ["admin", "doctor", "lawyer"]}}}, {"$group": {"_id": {"$ifNull": ["$source", "direto"]}, "n": {"$sum": 1}}}]):
        counts[x["_id"]] = x["n"]
    return {"leads": rows, "statuses": LEAD_STATUS, "clients_by_source": counts}


class LeadStatusIn(BaseModel):
    status: str


@api.put("/admin/leads/{lead_id}")
async def admin_lead_status(lead_id: str, body: LeadStatusIn, admin=Depends(require_admin)):
    if body.status not in LEAD_STATUS:
        raise HTTPException(status_code=400, detail="status_invalido")
    r = await db.leads.update_one({"lead_id": lead_id}, {"$set": {"status": body.status, "status_by": admin["email"]}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


@api.get("/admin/marketing")
async def admin_marketing(req: Request, admin=Depends(require_admin)):
    base = _public_base(req)
    return {
        "links": [{"label": n, "source": s, "url": f"{base}/?origem={s}"} for n, s in
                  [("Instagram (bio e stories)", "instagram"), ("Facebook (página e posts)", "facebook"), ("WhatsApp", "whatsapp"), ("Anúncios", "anuncio")]],
        "facebook_login": _meta_ready(), "lead_ads": bool(_meta_ready() and os.environ.get("META_PAGE_ACCESS_TOKEN")),
        "oauth_redirect": f"{base}/api/auth/facebook/callback", "webhook_url": f"{base}/api/webhooks/meta", "verify_token": _meta_verify_token(),
    }


# ---------------------------------------------------------------- Google Calendar (team account)
GOOGLE_SCOPES = "https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/calendar.freebusy https://www.googleapis.com/auth/drive.file"
TZ_NAME = "America/Sao_Paulo"
TZ = ZoneInfo(TZ_NAME)


def _public_base(req: Request) -> str:
    host = (req.headers.get("x-forwarded-host") or req.headers.get("host") or "").split(",")[0].strip()
    proto = (req.headers.get("x-forwarded-proto") or "https").split(",")[0].strip()
    # Fora do localhost o app é sempre servido em HTTPS (o Google exige o endereço de retorno idêntico ao cadastrado).
    if not host.startswith(("localhost", "127.0.0.1")):
        proto = "https"
    return f"{proto}://{host}"


async def _google_settings() -> Optional[dict]:
    return await db.app_settings.find_one({"key": "google"}, {"_id": 0})


def _google_creds(refresh_token: str):
    from google.oauth2.credentials import Credentials
    return Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ.get("GOOGLE_CLIENT_ID"),
        client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
        scopes=GOOGLE_SCOPES.split(" "),
    )


def _calendar_service(refresh_token: str):
    from googleapiclient.discovery import build
    return build("calendar", "v3", credentials=_google_creds(refresh_token), cache_discovery=False)


# ---------------------------------------------------------------- Google Drive (team folder)
DRIVE_ROOT = "INSS Fácil - Clientes"


def _drive_service(refresh_token: str):
    from googleapiclient.discovery import build
    return build("drive", "v3", credentials=_google_creds(refresh_token), cache_discovery=False)


def _sa_info() -> Optional[dict]:
    """Conta de serviço do Google (GOOGLE_SERVICE_ACCOUNT_JSON_B64 ou GOOGLE_SERVICE_ACCOUNT_JSON com o JSON puro)."""
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON_B64") or ""
    try:
        info = json.loads(base64.b64decode(raw)) if raw else json.loads(os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON") or "null")
    except Exception:
        return None
    return info if isinstance(info, dict) and info.get("type") == "service_account" else None


def _sa_drive_service(info: dict):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    creds = service_account.Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/drive"])
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def _drive_folder_sync(svc, name: str, parent: Optional[str]) -> str:
    safe = name.replace("\\", "\\\\").replace("'", "\\'")
    q = f"name = '{safe}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    if parent:
        q += f" and '{parent}' in parents"
    r = svc.files().list(q=q, fields="files(id)", pageSize=1, supportsAllDrives=True, includeItemsFromAllDrives=True).execute()
    if r.get("files"):
        return r["files"][0]["id"]
    body = {"name": name, "mimeType": "application/vnd.google-apps.folder"}
    if parent:
        body["parents"] = [parent]
    return svc.files().create(body=body, fields="id", supportsAllDrives=True).execute()["id"]


def _drive_upload_sync(svc, root: Optional[str], client_folder: str, filename: str, data: bytes, mime: str, folder: Optional[str] = None) -> dict:
    from googleapiclient.http import MediaInMemoryUpload
    root = root or _drive_folder_sync(svc, DRIVE_ROOT, None)
    folder = folder or _drive_folder_sync(svc, client_folder, root)
    f = svc.files().create(body={"name": filename, "parents": [folder]}, media_body=MediaInMemoryUpload(data, mimetype=mime),
                           fields="id, webViewLink", supportsAllDrives=True).execute()
    return {"file_id": f["id"], "link": f.get("webViewLink"), "root_id": root, "folder_id": folder}


def _client_folder_name(user: dict) -> str:
    cpf = re.sub(r"\D", "", str(user.get("cpf") or ""))
    cpf = f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}" if len(cpf) == 11 else ""
    return f"{user.get('name') or 'Cliente'} - CPF {cpf}" if cpf else f"{user.get('name') or 'Cliente'} ({user.get('email')})"


async def _drive_mode() -> tuple[Optional[str], Optional[str]]:
    """Retorna (modo, pasta_raiz). Login Google do admin tem prioridade; senão usa a conta de serviço."""
    cfg = await _get_config()
    g = await _google_settings()
    # Login Google (OAuth) tem prioridade: a conta de serviço não tem espaço no "Meu Drive" (erro storageQuotaExceeded).
    if g and g.get("refresh_token"):
        return "oauth", g.get("drive_root_id")
    if _sa_info() and cfg.get("drive_folder_id"):
        return "service_account", cfg["drive_folder_id"]
    return None, None


_DRIVE_LOCKS: dict = {}  # user_id -> [cadeado, quantos envios usando/esperando]


async def _drive_save(user: dict, filename: str, data: bytes, mime: str) -> Optional[dict]:
    # um envio por cliente de cada vez: evita criar duas pastas com o mesmo nome em envios simultâneos
    key = user.get("user_id") or "-"
    entry = _DRIVE_LOCKS.setdefault(key, [asyncio.Lock(), 0])
    entry[1] += 1
    try:
        async with entry[0]:
            return await _drive_save_locked(user, filename, data, mime)
    finally:
        entry[1] -= 1
        if entry[1] == 0 and _DRIVE_LOCKS.get(key) is entry:
            _DRIVE_LOCKS.pop(key, None)  # só remove quando ninguém mais usa/espera (não acumula um cadeado por cliente)


async def _drive_save_locked(user: dict, filename: str, data: bytes, mime: str) -> Optional[dict]:
    mode, root = await _drive_mode()
    if not mode:
        return None
    try:
        if mode == "service_account":
            svc = await run_in_threadpool(_sa_drive_service, _sa_info())
        else:
            svc = await run_in_threadpool(_drive_service, (await _google_settings())["refresh_token"])
        key = f"drive_folder_{mode}"
        res = await run_in_threadpool(_drive_upload_sync, svc, root, _client_folder_name(user), filename, data, mime, user.get(key))
        if user.get("user_id") and user.get(key) != res["folder_id"]:
            await db.users.update_one({"user_id": user["user_id"]}, {"$set": {key: res["folder_id"]}})
        if user.get("user_id"):
            await _drive_share_client(user["user_id"], svc)
        if mode == "oauth" and not root:
            await db.app_settings.update_one({"key": "google"}, {"$set": {"drive_root_id": res["root_id"]}})
        await db.app_settings.update_one({"key": "drive_status"}, {"$set": {"key": "drive_status", "last_error": None, "last_ok": now_utc()}}, upsert=True)
        return res
    except Exception as e:
        logger.error("drive upload failed: %s", e)
        await db.app_settings.update_one({"key": "drive_status"}, {"$set": {"key": "drive_status", "last_error": str(e)[:160]}}, upsert=True)
        return None


async def _drive_team_and_pros(user_id: str) -> set:
    """Quem pode abrir a pasta do cliente no Drive: a equipe e o(s) profissional(is) do cliente (advogado responsável e médicos dos laudos)."""
    emails = {a["email"].lower() for a in await db.users.find({"role": "admin", "email": {"$ne": None}}, {"_id": 0, "email": 1}).to_list(100) if a.get("email")}
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "responsible_lawyer_id": 1, "lawyer_source": 1}) or {}
    ativo = u.get("lawyer_source") in ("mural", "direto") or bool(await db.adhesions.find_one({"user_id": user_id, "with_lawyer": True, "rescinded_at": None}, {"_id": 1}))
    if u.get("responsible_lawyer_id") and ativo:  # cliente inativo: o advogado perde o acesso à pasta
        lw = await db.lawyers.find_one({"lawyer_id": u["responsible_lawyer_id"]}, {"_id": 0, "email": 1}) or {}
        if lw.get("email"):
            emails.add(lw["email"].lower())
    for did in await db.laudo_orders.distinct("doctor_id", {"user_id": user_id, "status": {"$in": list(MED_ACTIVE)}}):  # só médicos com atendimento em andamento
        d = await db.doctors.find_one({"doctor_id": did}, {"_id": 0, "email": 1}) or {}
        if d.get("email"):
            emails.add(d["email"].lower())
    return {e for e in emails if "@" in e and not e.endswith(("@example.com", ".local"))}


def _drive_share_sync(svc, folder_id: str, add: set, remove: dict, quiet: set = frozenset()) -> tuple[dict, list]:
    out, failed = {}, []
    for e in sorted(add):
        try:  # um e-mail sem conta Google (cannotInviteNonGoogleUser) não impede os demais
            p = svc.permissions().create(fileId=folder_id, supportsAllDrives=True, sendNotificationEmail=e not in quiet,  # equipe sem e-mail a cada pasta nova
                                         body={"type": "user", "role": "writer", "emailAddress": e}, fields="id").execute()
            out[e] = p["id"]
        except Exception as ex:
            logger.warning("drive share %s: %s", e, str(ex)[:120])
            failed.append(e)
    for e, pid in remove.items():
        with suppress(Exception):
            svc.permissions().delete(fileId=folder_id, permissionId=pid, supportsAllDrives=True).execute()
    return out, failed


async def _drive_share_client(user_id: str, svc=None):
    """Compartilha a pasta do cliente só com a equipe e com o profissional dele; tira o acesso de quem deixou de atender o cliente."""
    mode, _ = await _drive_mode()
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, f"drive_folder_{mode}": 1, "drive_shared": 1, "drive_share_failed": 1}) if mode else None
    folder = (u or {}).get(f"drive_folder_{mode}")
    if not folder:
        return
    want, have = await _drive_team_and_pros(user_id), dict(u.get("drive_shared") or {})
    fail = u.get("drive_share_failed") or {}
    if any(e not in want for e in fail):  # profissional desvinculado: limpa a falha antiga (relink tenta na hora)
        fail = {e: t for e, t in fail.items() if e in want}
        await db.users.update_one({"user_id": user_id}, {"$set": {"drive_share_failed": fail}})
    retry_ok = lambda e: not fail.get(e) or (now_utc() - _aware(fail[e])).total_seconds() > 86400  # e-mail sem conta Google: tenta de novo 1x por dia
    add, remove = {e for e in want - set(have) if retry_ok(e)}, {e: p for e, p in have.items() if e not in want}
    if not add and not remove:
        return
    try:
        if svc is None:
            svc = await run_in_threadpool(_sa_drive_service, _sa_info()) if mode == "service_account" else await run_in_threadpool(_drive_service, (await _google_settings())["refresh_token"])
        team = {a["email"].lower() for a in await db.users.find({"role": "admin"}, {"_id": 0, "email": 1}).to_list(100) if a.get("email")}
        new, failed = await run_in_threadpool(_drive_share_sync, svc, folder, add, remove, team)
        have = {**{e: p for e, p in have.items() if e in want}, **new}
        fail = {**{e: t for e, t in fail.items() if e in want and e not in new}, **{e: now_utc() for e in failed}}
        await db.users.update_one({"user_id": user_id}, {"$set": {"drive_shared": have, "drive_share_failed": fail}})
    except Exception as e:
        logger.error("drive share failed: %s", e)


async def _drive_share_once():
    """A cada ciclo: ajusta o compartilhamento das pastas quando muda o advogado/médico do cliente ou a equipe."""
    mode, _ = await _drive_mode()
    if not mode:
        return
    async for u in db.users.find({f"drive_folder_{mode}": {"$nin": [None, ""]}}, {"_id": 0, "user_id": 1}):
        await _drive_share_client(u["user_id"])


async def _drive_save_for(user_id: str, doc: dict, data: bytes):
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    if u:
        await _drive_save_document(u, doc, data)


async def _drive_save_proc(p: dict, data: bytes, signed: bool):
    """Procurações e documentos do pedido (gerados e assinados) também vão para a pasta do cliente no Drive."""
    u = await db.users.find_one({"user_id": p["user_id"]}, {"_id": 0, "password_hash": 0})
    if not u:
        return
    nome = f"{p.get('tipo_label') or 'Procuração'}{' - ASSINADA' if signed else ''} - {now_utc().astimezone(TZ).strftime('%Y-%m-%d %H%M')} - {p.get('lawyer_name') or ''}.pdf"
    res = await _drive_save(u, nome, data, "application/pdf")
    if res:
        await db.procuracoes.update_one({"proc_id": p["proc_id"]}, {"$set": {"drive_signed_id" if signed else "drive_file_id": res["file_id"]}})


async def _drive_save_document(user: dict, doc: dict, data: bytes):
    if doc.get("kind") == "cnis":
        await _gov_purge(doc["user_id"], "cnis")  # CNIS chegou: destrói a senha gov.br do cofre na hora
    res = await _drive_save(user, f"{doc['kind']} - {doc['created_at'].strftime('%Y-%m-%d %H%M')} - {doc['filename']}", data, doc["content_type"])
    if res:
        await db.documents.update_one({"doc_id": doc["doc_id"]}, {"$set": {"drive_file_id": res["file_id"], "drive_link": res["link"]}})


PETITION_SYSTEM = (
    "Você é advogado previdenciarista no Brasil. Escreva um MODELO de petição inicial contra o INSS (Justiça Federal / Juizado Especial Federal), "
    "em português formal, com as seções: Endereçamento; Qualificação do autor (use os dados recebidos e [preencher] no que faltar); Dos fatos; "
    "Do direito (cite a Lei 8.213/91 ou Lei 8.742/93 conforme o benefício, e jurisprudência genérica sem inventar números de processos); "
    "Da tutela de urgência, se cabível; Dos pedidos (concessão, pagamento dos atrasados com correção, perícia se for o caso, justiça gratuita); "
    "Do valor da causa ([preencher]); Provas; local, data e campo para assinatura do advogado (OAB [preencher]). "
    "Texto puro, sem markdown, um parágrafo por linha. É um modelo para revisão do advogado."
)


async def _drive_save_analysis(user: dict, step: dict, history: list):
    """Toda análise: salva no Google Drive do cliente o resumo e um modelo de petição inicial (Word)."""
    try:
        if not (await _drive_mode())[0]:
            return
        u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0}) or user
        when = datetime.now(TZ)
        bname = step.get("benefit_name") or "Benefício"
        paras = [f"Cliente: {u.get('name') or '-'} — CPF: {u.get('cpf') or '-'} — Telefone: {u.get('phone') or '-'} — E-mail: {u.get('email') or '-'}",
                 f"Data da análise: {when.strftime('%d/%m/%Y %H:%M')}", f"Resultado: {bname} ({'possível direito' if step.get('elegivel') is not False else 'sem direito no momento'})",
                 "", "Explicação:", step.get("explicacao") or "-", "", "Documentos pedidos:"] + [f"• {d}" for d in step.get("documentos") or []] + \
                ["", "Próximos passos:"] + [f"• {d}" for d in step.get("proximos_passos") or []]
        if step.get("atrasados"):
            a = step["atrasados"]
            paras += ["", f"Atrasados estimados: {_brl(a['total'])} ({a['months']} meses, cerca de {_brl(a['monthly'])}/mês)"]
        paras += ["", "Perguntas e respostas:"] + [f"• {h.get('q')} — {h.get('a')}" for h in history]
        stamp = when.strftime("%Y-%m-%d %H%M")
        paras = [_no_inss(x) for x in paras]
        res = await _drive_save(u, f"Analise - {stamp} - {bname}.pdf", _render_pdf(f"Resumo da análise — {bname}", paras), "application/pdf")
        if res:
            await db.drive_analyses.insert_one({"user_id": u["user_id"], "kind": "resumo", "name": f"Resumo da análise — {bname}", "link": res.get("link"), "file_id": res.get("file_id"), "created_at": now_utc()})
        if step.get("elegivel") is False:
            return
        facts = "\n".join([f"Benefício: {bname}", f"Nome: {u.get('name') or '[preencher]'}", f"CPF: {u.get('cpf') or '[preencher]'}",
                            f"Endereço: {u.get('address') or '[preencher]'}", f"Explicação da análise: {step.get('explicacao') or ''}"] +
                           [f"{h.get('q')} -> {h.get('a')}" for h in history][:40])
        text = await _llm_send(PETITION_SYSTEM, facts, doc=True)
        lines = [ln.strip() for ln in (text or "").replace("**", "").splitlines()]
        res = await _drive_save(u, f"Peticao inicial (modelo) - {stamp} - {bname}.docx",
                                _render_docx(f"Modelo de petição inicial — {bname}", lines + ["", "Modelo gerado automaticamente para revisão do advogado responsável."]), DOCX_MIME)
        if res:
            await db.drive_analyses.insert_one({"user_id": u["user_id"], "kind": "peticao", "name": f"Modelo de petição inicial — {bname}", "link": res.get("link"), "file_id": res.get("file_id"), "created_at": now_utc()})
    except Exception as e:
        logger.warning("drive analysis save failed: %s", e)


# ---------------------------------------------------------------- Email (Emergent managed)
from html import escape as _esc
from html.parser import HTMLParser as _HTMLParser
from urllib.parse import urlparse as _urlparse
import ipaddress as _ipaddress

EMAIL_BASE_URL = "https://integrations.emergentagent.com"
_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        _ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(_HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan(); scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = _urlparse(low).hostname or ""
        if not _host_ok(host) or _urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = _urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} != real link host {real!r} (G3)")


async def send_email(*, to: str, subject: str, html: str, force: bool = False) -> Optional[str]:
    _assert_safe_email(subject, html)
    if not force and await db.users.find_one({"email": (to or "").lower(), "deletion_requested_at": {"$ne": None}}, {"_id": 1}):
        return None  # conta excluída pelo cliente: não envia mais nada
    if await db.users.find_one({"email": (to or "").lower(), "is_demo": True}, {"_id": 1}):
        return None  # conta de demonstração (revisores das lojas): não envia e-mail real
    if PUBLIC_BASE["url"]:  # cabeçalho com o logo completo em todos os e-mails
        html = (f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='background:#1F5FD6'><tr><td style='padding:14px 20px'>"
                f"<table role='presentation' cellpadding='0' cellspacing='0'><tr><td><img src='{PUBLIC_BASE['url']}/api/logo.png' width='40' height='40' alt='' style='display:block'></td>"
                "<td style='padding-left:10px;font-family:Arial,sans-serif;font-weight:800;font-size:24px;color:#FFFFFF'>Aposent<span style='color:#FFC928'>ei!</span></td></tr></table>"
                f"</td></tr></table>{html}")
    payload = {"to": [to], "subject": subject, "html": html, "from_name": "Aposentei!"}
    async with httpx.AsyncClient(timeout=30) as hc:
        resp = await hc.post(f"{EMAIL_BASE_URL}/api/v1/email/send", headers={"X-Email-Key": os.environ["EMERGENT_EMAIL_KEY"]}, json=payload)
    if resp.status_code >= 400:
        try:
            code = resp.json().get("code", "")
            msg = resp.json().get("message", "")
        except Exception:
            code, msg = "", resp.text[:200]
        logger.warning("email send failed %s %s %s", resp.status_code, code, msg)
        await db.app_settings.update_one({"key": "email_status"}, {"$set": {"key": "email_status", "last_error": f"{code} {msg}".strip(), "at": now_utc()}}, upsert=True)
        return None
    await db.app_settings.update_one({"key": "email_status"}, {"$set": {"key": "email_status", "last_error": None, "last_ok_at": now_utc()}}, upsert=True)
    return resp.json().get("id")


async def _after_new_request(doc: dict, user: dict):
    """Notify the internal team by e-mail and save the request summary to Google Drive."""
    when = doc["scheduled_at"].astimezone(TZ).strftime("%d/%m/%Y às %H:%M")
    summary = doc.get("summary") or ""
    try:
        res = await _drive_save(user, f"Pedido de ajuda - {doc['created_at'].astimezone(TZ).strftime('%Y-%m-%d %H%M')}.txt",
                                (f"Reunião: {when}\nEtapa: {doc.get('step')}\nObservação: {doc.get('note') or '-'}\nMeet: {doc.get('meet_link') or '-'}\n\n{summary}").encode("utf-8"), "text/plain")
    except Exception as e:
        logger.error("drive summary failed: %s", e)
        res = None
    cfg = await _get_config()
    to = (cfg.get("notify_email") or "").strip()
    if not to:
        return
    rows = "".join(f"<p style='margin:4px 0'>{_esc(line)}</p>" for line in summary.split("\n"))
    links = ""
    if doc.get("meet_link", "") and str(doc["meet_link"]).startswith("https://"):
        links += f"<p><a href='{_esc(doc['meet_link'])}'>Abrir reunião no Google Meet</a></p>"
    if res and res.get("link"):
        links += f"<p><a href='{_esc(res['link'])}'>Ver no Google Drive</a></p>"
    html = (f"<table role='presentation' width='100%'><tr><td style='padding:24px;font-family:Arial,sans-serif;color:#13233F'>"
            f"<h2 style='color:#1F3A68'>Novo pedido de ajuda</h2>"
            f"<p><strong>Cliente:</strong> {_esc(user.get('name') or '')} ({_esc(user.get('email') or '')})</p>"
            f"<p><strong>Reunião:</strong> {_esc(when)}</p>"
            f"<p><strong>Etapa:</strong> {_esc(doc.get('step') or '')}</p>"
            f"<p><strong>Observação:</strong> {_esc(doc.get('note') or '-')}</p>"
            f"<p><strong>Advogado:</strong> {_esc(doc.get('lawyer_name') or '')}</p>"
            f"<hr/>{rows}{links}"
            f"<p style='font-size:12px;color:#888'>Enviado automaticamente pelo Aposentei! Acesse o painel da equipe para encaminhar a um advogado.</p>"
            f"</td></tr></table>")
    try:
        await send_email(to=to, subject=f"Novo pedido de ajuda: {user.get('name')} — {when}", html=html)
    except Exception as e:
        logger.error("notify email failed: %s", e)


def _gcal_busy_sync(refresh_token: str, tmin: datetime, tmax: datetime) -> list:
    svc = _calendar_service(refresh_token)
    r = svc.freebusy().query(body={"timeMin": tmin.isoformat(), "timeMax": tmax.isoformat(), "timeZone": TZ_NAME, "items": [{"id": "primary"}]}).execute()
    out = []
    for cal in r.get("calendars", {}).values():
        for b in cal.get("busy", []):
            out.append((datetime.fromisoformat(b["start"].replace("Z", "+00:00")), datetime.fromisoformat(b["end"].replace("Z", "+00:00"))))
    return out


def _gcal_create_sync(refresh_token: str, title: str, description: str, start: datetime, attendees: list[str], booking_id: str, minutes: int = 60, location: str = "", meet: bool = True) -> dict:
    svc = _calendar_service(refresh_token)
    body = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start.astimezone(TZ).isoformat(), "timeZone": TZ_NAME},
        "end": {"dateTime": (start + timedelta(minutes=minutes)).astimezone(TZ).isoformat(), "timeZone": TZ_NAME},
        "attendees": [{"email": a} for a in attendees if a],
        "guestsCanInviteOthers": False,
    }
    if meet:  # reuniões com advogado/equipe têm Google Meet; consulta médica é só por chat (texto e áudio)
        body["conferenceData"] = {"createRequest": {"requestId": f"{booking_id}-{uuid.uuid4().hex[:8]}", "conferenceSolutionKey": {"type": "hangoutsMeet"}}}
    if location:
        body["location"] = location
    ev = svc.events().insert(calendarId="primary", body=body, conferenceDataVersion=1 if meet else 0, sendUpdates="all").execute()
    meet = ev.get("hangoutLink") or next((x.get("uri") for x in ev.get("conferenceData", {}).get("entryPoints", []) if x.get("entryPointType") == "video"), None)
    return {"event_id": ev["id"], "meet_url": meet, "html_link": ev.get("htmlLink")}


def _gcal_add_attendee_sync(refresh_token: str, event_id: str, email: str, extra_desc: str) -> dict:
    svc = _calendar_service(refresh_token)
    ev = svc.events().get(calendarId="primary", eventId=event_id).execute()
    att = ev.get("attendees", [])
    if email and not any(a.get("email") == email for a in att):
        att.append({"email": email})
    ev2 = svc.events().patch(calendarId="primary", eventId=event_id, body={"attendees": att, "description": (ev.get("description") or "") + "\n\n" + extra_desc}, sendUpdates="all").execute()
    return {"meet_url": ev2.get("hangoutLink")}


def _gcal_move_sync(refresh_token: str, event_id: str, start: datetime, minutes: int = 60) -> None:
    svc = _calendar_service(refresh_token)
    svc.events().patch(calendarId="primary", eventId=event_id, sendUpdates="all", body={
        "start": {"dateTime": start.astimezone(TZ).isoformat(), "timeZone": TZ_NAME},
        "end": {"dateTime": (start + timedelta(minutes=minutes)).astimezone(TZ).isoformat(), "timeZone": TZ_NAME}}).execute()


@api.get("/admin/google/status")
async def google_status(req: Request, admin=Depends(require_admin)):
    s = await _google_settings()
    mode, root = await _drive_mode()
    sa = _sa_info()
    return {
        "configured": bool((os.environ.get("GOOGLE_CLIENT_ID") or "").strip().endswith(".apps.googleusercontent.com") and os.environ.get("GOOGLE_CLIENT_SECRET")),
        "connected": bool(s and s.get("refresh_token")),
        "redirect_uri": f"{_public_base(req)}/api/google/callback",
        "asaas_configured": bool(os.environ.get("ASAAS_API_KEY")),
        "drive_mode": mode,
        "service_account_email": sa.get("client_email") if sa else None,
        "drive_error": ((await db.app_settings.find_one({"key": "drive_status"})) or {}).get("last_error"),
        "drive_folder_url": f"https://drive.google.com/drive/folders/{root}" if root else None,
        "email_error": ((await db.app_settings.find_one({"key": "email_status"})) or {}).get("last_error"),
        "asaas_env": _asaas_env(),
    }


def _gsv_value() -> str:
    v = os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip()
    m = re.search(r'content\s*=\s*["\']([^"\']+)["\']', v)
    v = (m.group(1) if m else v).strip()
    return v if re.fullmatch(r"[A-Za-z0-9_\-]{20,80}", v) else ""


@api.get("/admin/integrations/health")
async def integrations_health(admin=Depends(require_admin)):
    """Teste ao vivo (somente leitura) de cada integração — quadro verde/vermelho em Ajustes."""
    async def asaas():
        key = os.environ.get("ASAAS_API_KEY")
        if not key:
            return False, "Falta a chave do Asaas"
        base = "https://api.asaas.com/v3" if _asaas_env() == "production" else "https://api-sandbox.asaas.com/v3"
        h = {"access_token": key, "User-Agent": "Aposentei"}
        async with httpx.AsyncClient(timeout=15) as hc:
            r = await hc.get(f"{base}/finance/balance", headers=h)
            if r.status_code != 200:
                return False, f"O Asaas recusou a chave (erro {r.status_code})"
            w = await hc.get(f"{base}/webhooks", headers=h)
        hooks = (w.json() or {}).get("data", []) if w.status_code == 200 else []
        active = any(x.get("enabled") and not x.get("interrupted") for x in hooks)
        env = "produção (cobrança real)" if _asaas_env() == "production" else "teste (sandbox)"
        return active, f"Conta em {env}" + ("; aviso de pagamento ativo" if active else "; aviso de pagamento DESLIGADO — toque em Ativar aviso de pagamento")

    async def autentique():
        tok = os.environ.get("AUTENTIQUE_API_TOKEN")
        if not tok:
            return False, "Falta a chave da Autentique"
        async with httpx.AsyncClient(timeout=15) as hc:
            r = await hc.post("https://api.autentique.com.br/v2/graphql", headers={"Authorization": f"Bearer {tok}"}, json={"query": "{ me { email } }"})
        me = ((r.json() or {}).get("data") or {}).get("me") if r.status_code == 200 else None
        return (True, f"Conectada à conta {me.get('email')}") if me else (False, f"A Autentique recusou a chave (erro {r.status_code})")

    async def google():
        if not (os.environ.get("GOOGLE_CLIENT_ID") or "").strip().endswith(".apps.googleusercontent.com"):
            return False, "Faltam as chaves do Google"
        g = await _google_settings()
        if not (g and g.get("refresh_token")):
            return False, "Chaves ok — falta tocar em Conectar Google"
        try:
            creds = _google_creds(g["refresh_token"])
            from google.auth.transport.requests import Request as GReq
            await run_in_threadpool(creds.refresh, GReq())
        except Exception as e:
            return False, f"Conexão expirou ou foi revogada — toque em Reconectar Google ({str(e)[:60]})"
        try:  # chamada real à agenda: detecta a API do Google Calendar desligada no projeto
            from googleapiclient.discovery import build as _gbuild
            def _probe():
                t0 = datetime.now(timezone.utc)
                _gbuild("calendar", "v3", credentials=creds, cache_discovery=False).freebusy().query(body={
                    "timeMin": t0.isoformat(), "timeMax": (t0 + timedelta(hours=1)).isoformat(), "items": [{"id": "primary"}]}).execute()
            await run_in_threadpool(_probe)
            return True, "Conectado — consultas e reuniões entram na agenda"
        except Exception as e:
            raw = str(e) + str(getattr(e, "content", b"") or b"")
            if "accessNotConfigured" in raw or "has not been used" in raw or "SERVICE_DISABLED" in raw:
                return False, "Ative a \"Google Calendar API\" no Google Cloud (APIs e serviços > Biblioteca)"
            return False, f"Erro ao acessar a agenda ({str(e)[:80]})"

    async def drive():
        mode, root = await _drive_mode()
        st = (await db.app_settings.find_one({"key": "drive_status"})) or {}
        if not mode:
            return False, "Conecte o Google para salvar os documentos no Drive"
        if st.get("last_error"):
            return False, f"Falha no último envio: {str(st['last_error'])[:90]}"
        return True, "Salvando os documentos no Drive da conta conectada" if mode == "oauth" else "Salvando pela conta de serviço"

    async def email():
        cfg = await _get_config()
        st = (await db.app_settings.find_one({"key": "email_status"})) or {}
        if not os.environ.get("EMERGENT_EMAIL_KEY"):
            return False, "Envio de e-mail não configurado"
        if not cfg.get("notify_email"):
            return False, "Informe abaixo o e-mail da equipe para receber os avisos"
        err_newer = st.get("last_error") and (not st.get("last_ok_at") or (st.get("at") and st["at"] > st["last_ok_at"])) \
            and cfg["notify_email"].lower() in str(st.get("last_error") or "").lower()
        return (False, f"Falha no último envio: {st['last_error']}") if err_newer else (True, f"Enviando avisos para {cfg['notify_email']}")

    async def ai():
        return (True, "Análises, triagem e atendente com IA ativos") if os.environ.get("EMERGENT_LLM_KEY") else (False, "Falta a chave de IA")

    async def apple():
        return (True, "Entrar com Apple ativo") if os.environ.get("APPLE_AUDIENCES") else (False, "Entrar com Apple não configurado")

    async def search_console():
        return (True, "Código de verificação publicado na página Conheça") if _gsv_value() else (False, "Falta o código da Tag HTML do Search Console")

    checks = [("asaas", "Asaas — pagamentos", asaas), ("autentique", "Autentique — assinaturas", autentique),
              ("google", "Google Agenda", google), ("drive", "Google Drive", drive), ("email", "E-mails", email),
              ("ai", "Inteligência artificial", ai), ("apple", "Login com Apple", apple), ("search", "Google Search Console", search_console)]

    async def run(k, n, f):
        try:
            ok, detail = await f()
        except Exception as e:
            ok, detail = False, f"Não foi possível testar ({str(e)[:80]})"
        return {"key": k, "name": n, "ok": bool(ok), "detail": detail}

    items = await asyncio.gather(*(run(k, n, f) for k, n, f in checks))
    return {"items": items, "ok": all(i["ok"] for i in items), "checked_at": now_utc().isoformat()}



@api.post("/admin/drive/test")
async def admin_drive_test(admin=Depends(require_admin)):
    mode, _ = await _drive_mode()
    if not mode:
        raise HTTPException(status_code=400, detail="drive_nao_configurado")
    res = await _drive_save({"name": "Teste", "email": "equipe"}, f"Teste Aposentei! {now_utc().strftime('%Y-%m-%d %H%M')}.txt", "Arquivo de teste do Aposentei!".encode(), "text/plain")
    if not res:
        st = (await db.app_settings.find_one({"key": "drive_status"})) or {}
        quota = "storage quota" in (st.get("last_error") or "")
        raise HTTPException(status_code=400, detail="drive_sem_espaco" if quota else "drive_falhou")
    return {"ok": True, "mode": mode, "link": res.get("link")}


@api.get("/admin/google/connect-url")
async def google_connect_url(req: Request, admin=Depends(require_admin)):
    cid = (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
    if not cid.endswith(".apps.googleusercontent.com"):
        raise HTTPException(status_code=503, detail="google_not_configured")
    state = pysecrets.token_urlsafe(24)
    redirect_uri = f"{_public_base(req)}/api/google/callback"
    await db.oauth_states.insert_one({"state": state, "redirect_uri": redirect_uri, "created_at": now_utc()})
    from urllib.parse import urlencode
    q = urlencode({"client_id": cid, "redirect_uri": redirect_uri, "response_type": "code", "scope": GOOGLE_SCOPES, "access_type": "offline", "prompt": "consent", "state": state})
    return {"url": f"https://accounts.google.com/o/oauth2/v2/auth?{q}"}


@api.get("/google/callback")
async def google_callback(code: str = "", state: str = "", error: str = ""):
    from fastapi.responses import HTMLResponse
    st = await db.oauth_states.find_one_and_delete({"state": state})
    if error or not code or not st:
        return HTMLResponse("<h2>Não foi possível conectar o Google Agenda. Tente de novo pelo app.</h2>", status_code=400)
    async with httpx.AsyncClient(timeout=20) as hc:
        r = await hc.post("https://oauth2.googleapis.com/token", data={
            "code": code, "client_id": os.environ.get("GOOGLE_CLIENT_ID"), "client_secret": os.environ.get("GOOGLE_CLIENT_SECRET"),
            "redirect_uri": st["redirect_uri"], "grant_type": "authorization_code",
        })
    data = r.json() if r.content else {}
    if r.status_code != 200 or not data.get("refresh_token"):
        logger.error("google token exchange failed: %s %s", r.status_code, str(data)[:300])
        return HTMLResponse("<h2>Falha ao conectar. Remova o acesso do app na sua conta Google e tente de novo.</h2>", status_code=400)
    await db.app_settings.update_one({"key": "google"}, {"$set": {"key": "google", "refresh_token": data["refresh_token"], "connected_at": now_utc()}}, upsert=True)
    return HTMLResponse("<h2 style='font-family:sans-serif'>Google Agenda conectado com sucesso! Pode fechar esta janela e voltar ao app.</h2>")


# ---------------------------------------------------------------- Business-hour slots (BR holidays excluded)
WEEK_PT = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]


def _candidate_days(n: int = 7) -> list:
    today = datetime.now(TZ).date()
    br = pyholidays.Brazil(years=[today.year, today.year + 1])
    out, d = [], today
    while len(out) < n:
        d = d + timedelta(days=1)
        if d.weekday() < 5 and d not in br:
            out.append(d)
    return out


async def _available_slots(n_days: int = 7) -> list:
    days = _candidate_days(n_days)
    start = datetime(days[0].year, days[0].month, days[0].day, 0, 0, tzinfo=TZ)
    end = datetime(days[-1].year, days[-1].month, days[-1].day, 23, 59, tzinfo=TZ)
    booked = set()
    async for a in db.appointments.find({"scheduled_at": {"$gte": start.astimezone(timezone.utc), "$lte": end.astimezone(timezone.utc)}, "status": {"$ne": "cancelado"}}, {"_id": 0, "scheduled_at": 1}):
        s = a["scheduled_at"]
        if s.tzinfo is None:
            s = s.replace(tzinfo=timezone.utc)
        booked.add(s.astimezone(timezone.utc).replace(second=0, microsecond=0))
    busy = []
    g = await _google_settings()
    if g and g.get("refresh_token"):
        try:
            busy = await run_in_threadpool(_gcal_busy_sync, g["refresh_token"], start, end)
        except Exception as e:
            logger.warning("freebusy failed: %s", e)
    out = []
    for d in days:
        slots = []
        for h in range(9, 18):  # 09:00 .. 17:00 start, meeting ends by 18:00
            s = datetime(d.year, d.month, d.day, h, 0, tzinfo=TZ)
            e = s + timedelta(hours=1)
            if s.astimezone(timezone.utc) in booked:
                continue
            if any(s < be and e > bs for bs, be in busy):
                continue
            slots.append({"start": s.isoformat(), "label": f"{h:02d}:00"})
        if slots:
            out.append({"date": d.isoformat(), "label": f"{WEEK_PT[d.weekday()]}, {d.day:02d}/{d.month:02d}", "slots": slots})
    return out


@api.get("/slots")
async def get_slots(user=Depends(get_user)):
    return await _available_slots()


# ---------------------------------------------------------------- Meetings (help requests + lawyer bookings)
class HelpRequestIn(BaseModel):
    step: str
    slot_start: datetime
    note: Optional[str] = None
    lawyer_id: Optional[str] = None
    purpose: Optional[str] = None  # "duvidas" = tirar dúvidas sobre a contratação com a equipe


async def _client_summary(user: dict) -> str:
    lines = [f"Cliente: {user.get('name')} | E-mail: {user.get('email')} | Tel: {user.get('phone') or '-'} | CPF: {user.get('cpf') or '-'}"]
    lines.append(f"WhatsApp: {user.get('whatsapp') or '-'} | Melhor horário: {user.get('best_time') or '-'} | Origem: {user.get('source') or 'direto'}")
    if user.get("path_choice"):
        lines.append("Escolha após a análise: " + {"sozinho": "continuar sozinho no Meu INSS", "app": "Contratação da Equipe de Suporte Administrativo", "maternidade": "ajuda no salário-maternidade", "advogado": "apoio jurídico"}.get(user["path_choice"], "continuar com a ajuda do app"))
    if user.get("endereco"):
        lines.append(f"Endereço: {user['endereco']}")
    t = await db.triages.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    if t:
        lines.append(f"Benefício indicado: {BENEFIT_INFO.get(t.get('recommended_benefit') or '', 'a definir')}")
        if t.get("ai_explanation"):
            lines.append(f"Resumo da IA: {t['ai_explanation']}")
        if t.get("qa"):
            lines.append("Respostas: " + "; ".join(f"{x['q']} -> {x['a']}" for x in t["qa"][:15]))
    adh = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    if adh:
        n = adh.get("installments") or 12
        lines.append(f"Plano: {'Apoio jurídico' if adh['with_lawyer'] else 'Contratação da Equipe de Suporte Administrativo'} — {n}x de {_brl(float(adh.get('price') or 0) / n)}{' (mudou de plano)' if adh.get('upgraded') else ''}")
    docs = await db.documents.find({"user_id": user["user_id"]}, {"_id": 0, "kind": 1, "detected_type": 1}).to_list(50)
    if docs:
        lines.append("Documentos enviados: " + ", ".join(d.get("detected_type") or d["kind"] for d in docs))
    return _no_inss("\n".join(lines))


def _appt_out(r: dict) -> dict:
    r = dict(r)
    for k in ("scheduled_at", "created_at"):
        if isinstance(r.get(k), datetime) and r[k].tzinfo is None:
            r[k] = r[k].replace(tzinfo=timezone.utc)
    return {k: r.get(k) for k in ["appointment_id", "user_id", "lawyer_id", "lawyer_name", "scheduled_at", "topic", "meet_link", "status", "created_at", "step", "note", "source", "client_response"]}


async def _meeting_eligibility(user_id: str) -> dict:
    has_triage = bool(await db.triages.find_one({"user_id": user_id}, {"_id": 1}))
    adh = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    with_lawyer = bool(adh and adh.get("with_lawyer") and not adh.get("rescinded_at"))
    sdocs = await db.documents.find({"user_id": user_id, "kind": {"$in": ["procuracao", "termo_representacao", "contrato_adesao"]}, "generated": True}, {"_id": 0, "signed": 1}).to_list(10)
    signed = bool(sdocs) and all(d.get("signed") for d in sdocs)
    if not signed and with_lawyer and await db.appointments.find_one({"user_id": user_id, "source": {"$ne": "duvidas"}}, {"_id": 1}):
        signed = True  # clientes antigos que já tinham reunião com advogado antes da regra continuam podendo marcar
    reason = ("falta_analise" if not has_triage else "falta_apoio_juridico" if not with_lawyer else "falta_assinatura" if not signed else None)
    return {"eligible": reason is None, "reason": reason, "has_triage": has_triage, "with_lawyer": with_lawyer, "signed": signed}


@api.get("/meeting-eligibility")
async def meeting_eligibility(user=Depends(get_user)):
    e = await _meeting_eligibility(user["user_id"])
    e["gov_pending"] = not _gov_get(user["user_id"]) and not await db.documents.find_one({"user_id": user["user_id"], "kind": "cnis", "deleted_at": None}, {"_id": 1})
    e["legal_unpaid"] = await _legal_active(user["user_id"]) and not await db.legal_meetings.find_one({"user_id": user["user_id"], "status": "pago"}, {"_id": 1})
    return e


async def _create_meeting(user: dict, slot_start: datetime, step: str, note: Optional[str], lawyer_id: Optional[str], source: str) -> dict:
    duvidas = source == "duvidas"
    if duvidas:
        lawyer_id = None  # reunião de dúvidas sobre a contratação: atendida pela equipe, sem exigir plano nem assinatura
        if await db.appointments.find_one({"user_id": user["user_id"], "source": "duvidas", "status": {"$nin": ["cancelado", "concluido"]}, "scheduled_at": {"$gt": now_utc()}}, {"_id": 1}):
            raise HTTPException(status_code=409, detail="duvidas_ja_agendada")
    elif user.get("role") != "admin":
        e = await _meeting_eligibility(user["user_id"])
        if not e["eligible"]:
            raise HTTPException(status_code=403, detail=e["reason"])
        if await _legal_active(user["user_id"]) and not await db.legal_meetings.find_one({"user_id": user["user_id"], "status": "pago"}, {"_id": 1}):
            raise HTTPException(status_code=402, detail="reuniao_nao_paga")  # Plano Jurídico: reunião por vídeo só depois de pagar R$ 150
    if slot_start.tzinfo is None:
        slot_start = slot_start.replace(tzinfo=TZ)
    slot_utc = slot_start.astimezone(timezone.utc).replace(second=0, microsecond=0)
    valid = {datetime.fromisoformat(s["start"]).astimezone(timezone.utc) for d in await _available_slots() for s in d["slots"]}
    if slot_utc not in valid:
        raise HTTPException(status_code=409, detail="horario_indisponivel")
    lw = None
    if lawyer_id:
        lw = await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 0})
        if not lw:
            raise HTTPException(status_code=404, detail="lawyer_not_found")
    appt_id = f"apt_{uuid.uuid4().hex[:12]}"
    summary = await _client_summary(user)
    doc = {
        "appointment_id": appt_id,
        "user_id": user["user_id"],
        "lawyer_id": lawyer_id,
        "lawyer_name": lw["name"] if lw else ("Equipe Aposentei!" if duvidas else "Advogado da equipe (a definir)"),
        "scheduled_at": slot_utc,
        "topic": "Dúvidas sobre a contratação" if duvidas else f"Ajuda INSS — {step}",
        "step": step,
        "note": note,
        "source": source,
        "summary": summary,
        "meet_link": None,
        "google_event_id": None,
        "status": "confirmado" if (lw or duvidas) else "aguardando_advogado",
        "created_at": now_utc(),
    }
    g = await _google_settings()
    if g and g.get("refresh_token"):
        try:
            desc = f"Etapa: {step}\nObservação do cliente: {note or '-'}\n\n{summary}"
            res = await run_in_threadpool(_gcal_create_sync, g["refresh_token"], f"Aposentei! — {user.get('name')} — {step}", desc, slot_utc, [user.get("email"), (lw or {}).get("email")], appt_id)
            doc["google_event_id"] = res["event_id"]
            doc["meet_link"] = res.get("meet_url")
        except Exception as e:
            logger.error("gcal create failed: %s", e)
    if not doc["meet_link"]:
        doc["meet_link"] = f"https://meet.jit.si/Aposentei-{appt_id}-{pysecrets.token_hex(4)}"
    await db.appointments.insert_one(doc)
    asyncio.create_task(_after_new_request(dict(doc), user))
    _emit_bg("help_request.created", {**_appt_out(doc), "client": {"name": user.get("name"), "email": user.get("email"), "phone": user.get("phone")}, "summary": doc.get("summary")})
    return _appt_out(doc)


@api.post("/help-requests")
async def create_help_request(body: HelpRequestIn, user=Depends(get_user)):
    r = await _create_meeting(user, body.slot_start, body.step, body.note, body.lawyer_id, "duvidas" if body.purpose == "duvidas" else "help")
    await _legal_use_credit(user, r, body.purpose == "duvidas")
    return r


async def _legal_use_credit(user: dict, appt: dict, duvidas: bool = False):
    if duvidas or user.get("role") == "admin" or not await _legal_active(user["user_id"]):
        return
    await db.legal_meetings.find_one_and_update({"user_id": user["user_id"], "status": "pago"}, {"$set": {"status": "agendado", "appointment_id": (appt or {}).get("appointment_id"), "scheduled_at": now_utc()}},
                                                sort=[("paid_at", ASCENDING)])


@api.post("/appointments")
async def create_appointment(body: AppointmentIn, user=Depends(get_user)):
    r = await _create_meeting(user, body.scheduled_at, body.topic or "Consulta", None, body.lawyer_id, "lawyer")
    await _legal_use_credit(user, r)
    return r


@api.post("/appointments/{appt_id}/cancel")
async def cancel_appointment(appt_id: str, user=Depends(get_user)):
    r = await db.appointments.find_one_and_update({"appointment_id": appt_id, "user_id": user["user_id"], "status": {"$nin": ["cancelado", "concluido"]}},
                                                  {"$set": {"status": "cancelado", "cancelled_by": "cliente", "cancelled_at": now_utc()}})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    g = await _google_settings()
    if g and g.get("refresh_token") and r.get("google_event_id"):
        try:
            await run_in_threadpool(lambda: _calendar_service(g["refresh_token"]).events().delete(calendarId="primary", eventId=r["google_event_id"], sendUpdates="all").execute())
        except Exception as e:
            logger.error("gcal delete failed: %s", e)
    when = (r["scheduled_at"].replace(tzinfo=timezone.utc) if r["scheduled_at"].tzinfo is None else r["scheduled_at"]).astimezone(TZ).strftime("%d/%m às %H:%M")
    await _notify(user["user_id"], "Reunião cancelada", f"Sua reunião de {when} foi cancelada. Quando quiser, marque outra em Minhas reuniões.", "meeting")
    cfg = await _get_config()
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Cliente cancelou a reunião — {user.get('name') or ''}",
                             html=f"<p><b>{_esc(user.get('name') or '')}</b> cancelou a reunião de {when}. O horário ficou livre na agenda.</p>")
    return {"ok": True}


class RescheduleIn(BaseModel):
    slot_start: datetime


@api.post("/appointments/{appt_id}/reschedule")
async def reschedule_appointment(appt_id: str, body: RescheduleIn, user=Depends(get_user)):
    r = await db.appointments.find_one({"appointment_id": appt_id, "user_id": user["user_id"]}, {"_id": 0})
    if not r or r.get("status") in ("cancelado", "concluido"):
        raise HTTPException(status_code=404, detail="not_found")
    s = body.slot_start if body.slot_start.tzinfo else body.slot_start.replace(tzinfo=TZ)
    slot_utc = s.astimezone(timezone.utc).replace(second=0, microsecond=0)
    valid = {datetime.fromisoformat(x["start"]).astimezone(timezone.utc) for d in await _available_slots() for x in d["slots"]}
    if slot_utc not in valid:
        raise HTTPException(status_code=409, detail="horario_indisponivel")
    old = r["scheduled_at"].replace(tzinfo=timezone.utc) if r["scheduled_at"].tzinfo is None else r["scheduled_at"]
    await db.appointments.update_one({"appointment_id": appt_id}, {"$set": {"scheduled_at": slot_utc, "reminder_sent_at": None, "client_response": None, "rescheduled_from": old}})
    g = await _google_settings()
    if g and g.get("refresh_token") and r.get("google_event_id"):
        try:
            await run_in_threadpool(_gcal_move_sync, g["refresh_token"], r["google_event_id"], slot_utc)
        except Exception as e:
            logger.error("gcal move failed: %s", e)
    when_old, when_new = old.astimezone(TZ).strftime("%d/%m às %H:%M"), slot_utc.astimezone(TZ).strftime("%d/%m às %H:%M")
    await _notify(user["user_id"], "Reunião remarcada", f"Sua reunião passou para {when_new}. O link para entrar continua o mesmo.", "meeting")
    cfg = await _get_config()
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Reunião remarcada — {user.get('name') or ''}",
                             html=f"<p><b>{_esc(user.get('name') or '')}</b> remarcou a reunião de {when_old} para <b>{when_new}</b>.</p><p>Advogado: {_esc(r.get('lawyer_name') or '-')}</p>")
    r.update({"scheduled_at": slot_utc, "client_response": None})
    return _appt_out(r)


@api.get("/appointments")
async def list_appointments(user=Depends(get_user)):
    rows = await db.appointments.find({"user_id": user["user_id"]}, {"_id": 0}).sort("scheduled_at", ASCENDING).to_list(50)
    return [_appt_out(r) for r in rows]


# ---------------------------------------------------------------- Admin panel
class AssignIn(BaseModel):
    lawyer_id: str


def _pix_type_ok(v):
    if v is None:
        return v
    v = str(v).strip().upper()
    if v not in ("CPF", "CNPJ", "EMAIL", "PHONE", "EVP"):
        raise ValueError("tipo_pix_invalido")
    return v


class LawyerIn(BaseModel):
    name: str
    email: EmailStr
    specialty: str
    oab: str
    bio: Optional[str] = ""
    photo_url: Optional[str] = None
    meeting_fee: float = Field(default=0, ge=0, le=100_000)
    success_pct: float = Field(default=0, ge=0, le=100)
    pix_key: Optional[str] = ""
    pix_key_type: Optional[str] = "CPF"

    @field_validator("pix_key_type", mode="before")
    @classmethod
    def _pix_type(cls, v):
        return _pix_type_ok(v)


@api.get("/admin/requests")
async def admin_requests(admin=Depends(require_admin)):
    rows = await db.appointments.find({}, {"_id": 0}).sort("scheduled_at", ASCENDING).to_list(300)
    out = []
    for r in rows:
        u = await db.users.find_one({"user_id": r["user_id"]}, {"_id": 0, "name": 1, "email": 1, "phone": 1, "whatsapp": 1})
        o = _appt_out(r)
        o["summary"] = r.get("summary")
        o["client"] = u
        o["documents"] = await db.documents.find({"user_id": r["user_id"]}, {"_id": 0, "doc_id": 1, "kind": 1, "detected_type": 1, "filename": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(30)
        out.append(o)
    now = now_utc().isoformat()
    out.sort(key=lambda o: (o.get("status") == "cancelado", str(o.get("scheduled_at") or "") < now, str(o.get("scheduled_at") or "")))
    return out


@api.post("/admin/appointments/{appt_id}/assign")
async def admin_assign(appt_id: str, body: AssignIn, admin=Depends(require_admin)):
    r = await db.appointments.find_one({"appointment_id": appt_id}, {"_id": 0})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    lw = await db.lawyers.find_one({"lawyer_id": body.lawyer_id}, {"_id": 0})
    if not lw:
        raise HTTPException(status_code=404, detail="lawyer_not_found")
    upd = {"lawyer_id": lw["lawyer_id"], "lawyer_name": lw["name"], "status": "confirmado"}
    g = await _google_settings()
    if g and g.get("refresh_token") and r.get("google_event_id") and lw.get("email"):
        try:
            res = await run_in_threadpool(_gcal_add_attendee_sync, g["refresh_token"], r["google_event_id"], lw["email"], f"Advogado responsável: {lw['name']} ({lw['oab']})")
            if res.get("meet_url"):
                upd["meet_link"] = res["meet_url"]
        except Exception as e:
            logger.error("gcal patch failed: %s", e)
    await db.appointments.update_one({"appointment_id": appt_id}, {"$set": upd})
    if r.get("source") != "duvidas":  # o advogado da reunião fica responsável pelo cliente até o final
        res = await db.users.update_one({"user_id": r["user_id"], "responsible_lawyer_id": None},
                                        {"$set": {"responsible_lawyer_id": lw["lawyer_id"], "responsible_lawyer_name": lw["name"], "responsible_since": now_utc()}})
        if res.modified_count:
            await _legal_assigned(r["user_id"], lw)
    r.update(upd)
    return _appt_out(r)


@api.post("/admin/lawyers", response_model=LawyerOut)
async def admin_add_lawyer(body: LawyerIn, admin=Depends(require_admin)):
    doc = {
        "lawyer_id": f"lw_{uuid.uuid4().hex[:10]}",
        "name": body.name.strip(),
        "email": body.email.lower(),
        "specialty": body.specialty.strip(),
        "oab": body.oab.strip(),
        "bio": body.bio or "",
        "photo_url": body.photo_url or "https://images.unsplash.com/photo-1589829545856-d10d557cf95f?w=400",
        "rating": 5.0,
        "reviews_count": 0,
        "price_consultation": 0.0,
        "meeting_fee": round(body.meeting_fee, 2),
        "success_pct": round(body.success_pct, 2),
        "pix_key": (body.pix_key or "").strip(),
        "pix_key_type": (body.pix_key_type or "CPF").strip().upper(),
    }
    await db.lawyers.insert_one(doc)
    return LawyerOut(**doc)


@api.get("/admin/clients")
async def admin_clients(admin=Depends(require_admin)):
    out = []
    users = await db.users.find({"role": {"$nin": ["admin", "doctor", "lawyer"]}, "deletion_requested_at": None}, {"_id": 0, "password_hash": 0}).sort("created_at", DESCENDING).limit(1000).to_list(1000)
    uids = [u["user_id"] for u in users]
    cases = {c["user_id"]: c.get("status") async for c in db.cases.find({"user_id": {"$in": uids}}, {"_id": 0, "user_id": 1, "status": 1})}
    kinds_by_user: dict = {}
    async for g in db.documents.aggregate([{"$match": {"user_id": {"$in": uids}, "generated": {"$ne": True}}},
                                           {"$group": {"_id": "$user_id", "k": {"$addToSet": "$kind"}, "d": {"$addToSet": "$detected_type"}}}]):
        kinds_by_user[g["_id"]] = {str(x).lower() for x in (g.get("k") or []) + (g.get("d") or []) if x}

    def _missing(uid):
        k = kinds_by_user.get(uid, set())
        m = []
        if not k & {"rg", "cnh"}:
            m.append("RG/CNH")
        if not k & {"cpf", "cnh"}:
            m.append("CPF")
        if not k & {"comprovante", "comprovante_residencia"}:
            m.append("Comprovante")
        return m
    # Desempenho: 4 consultas em lote em vez de 4 consultas por cliente
    tri = {r["_id"]: r["t"] async for r in db.triages.aggregate([{"$match": {"user_id": {"$in": uids}}}, {"$sort": {"created_at": -1}},
                                                                  {"$group": {"_id": "$user_id", "t": {"$first": {"ai_result": "$ai_result", "recommended_benefit": "$recommended_benefit"}}}}])}
    adhs = {r["_id"]: r["a"] async for r in db.adhesions.aggregate([{"$match": {"user_id": {"$in": uids}}}, {"$sort": {"accepted_at": -1}},
                                                                    {"$group": {"_id": "$user_id", "a": {"$first": {"plan": "$plan", "with_lawyer": "$with_lawyer", "rescinded_at": "$rescinded_at"}}}}])}
    bills = {b["user_id"]: b async for b in db.billings.find({"user_id": {"$in": uids}}, {"_id": 0, "user_id": 1, "status": 1, "payments": 1})}
    ndoc = {r["_id"]: r["n"] async for r in db.documents.aggregate([{"$match": {"user_id": {"$in": uids}}}, {"$group": {"_id": "$user_id", "n": {"$sum": 1}}}])}
    for u in users:
        t, adh, bill, ndocs = tri.get(u["user_id"]), adhs.get(u["user_id"]), bills.get(u["user_id"]), ndoc.get(u["user_id"], 0)
        out.append({
            "user_id": u["user_id"], "name": u.get("name"), "email": u.get("email"), "cpf": u.get("cpf"), "phone": u.get("phone"),
            "benefit_name": ((t or {}).get("ai_result") or {}).get("benefit_name") or BENEFIT_INFO.get((t or {}).get("recommended_benefit") or "", None),
            "adhesion": {"plan": adh.get("plan"), "with_lawyer": bool(adh.get("with_lawyer"))} if adh else None,
            "billing_status": (bill or {}).get("status"), "documents": ndocs, "source": u.get("source") or "direto", "whatsapp": u.get("whatsapp"),
            "case_status": cases.get(u["user_id"]), "case_label": CASE_STATUS.get(cases.get(u["user_id"]) or "", "Sem pedido"),
            "paid": round(sum(float(p.get("value") or 0) for p in (bill or {}).get("payments", []) if p.get("status") in PAID_STATUSES), 2),
            "overdue": round(sum(float(p.get("value") or 0) for p in (bill or {}).get("payments", []) if p.get("status") == "OVERDUE"), 2),
            "rescinded": bool(adh and adh.get("rescinded_at")),
            "docs_missing": _missing(u["user_id"]) if u.get("role") != "doctor" else [],
        })
    return out


# ---------------------------------------------------------------- Asaas billing
def _asaas_env() -> str:
    """O ambiente vem do tipo da chave ($aact_prod = produção, $aact_hmlg = testes); ASAAS_ENV só vale se a chave não indicar."""
    key = os.environ.get("ASAAS_API_KEY") or ""
    if key.startswith("$aact_prod"):
        return "production"
    if key.startswith("$aact_hmlg"):
        return "sandbox"
    return "production" if os.environ.get("ASAAS_ENV") == "production" else "sandbox"


def _asaas_base() -> str:
    return "https://api.asaas.com/v3" if _asaas_env() == "production" else "https://api-sandbox.asaas.com/v3"


async def _asaas(method: str, path: str, body: Optional[dict] = None, params: Optional[dict] = None) -> dict:
    key = os.environ.get("ASAAS_API_KEY")
    if not key:
        raise HTTPException(status_code=503, detail="asaas_not_configured")
    async with httpx.AsyncClient(timeout=30) as hc:
        r = await hc.request(method, _asaas_base() + path, json=body, params=params, headers={"access_token": key, "Content-Type": "application/json", "User-Agent": "inss-facil/1.0"})
    if r.is_error:
        logger.error("asaas %s %s -> %s %s", method, path, r.status_code, r.text[:400])
        detail = "asaas_error"
        try:
            detail = r.json().get("errors", [{}])[0].get("description") or detail
        except Exception:
            pass
        raise HTTPException(status_code=502, detail=detail)
    return r.json() if r.content else {}


def _asaas_on() -> bool:
    return bool(os.environ.get("ASAAS_API_KEY"))


def _slip_sig(payment_id: str) -> str:
    return _hmac.new(JWT_SECRET.encode(), f"slip:{payment_id}".encode(), _hashlib.sha256).hexdigest()[:32]


def _payment_row(p: dict) -> dict:
    return {
        "asaas_payment_id": p["id"], "installment_number": p.get("installmentNumber"), "value": p.get("value"),
        "due_date": p.get("dueDate"), "status": p.get("status"), "invoice_url": p.get("invoiceUrl"), "bank_slip_url": p.get("bankSlipUrl"),
    }


def _due_in_months(months: int, day: int = 10) -> str:
    d = datetime.now(TZ).date()
    y, m = d.year + (d.month - 1 + months) // 12, (d.month - 1 + months) % 12 + 1
    return d.replace(year=y, month=m, day=day).isoformat()


async def _billing_ready(user_id: str) -> tuple[dict, dict]:
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    adh = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    if not adh:
        raise HTTPException(status_code=400, detail="cliente_sem_adesao")
    if _asaas_on() and not u.get("cpf"):
        raise HTTPException(status_code=400, detail="cliente_sem_cpf")
    return u, adh


async def _asaas_customer(u: dict) -> str:
    found = await _asaas("GET", "/customers", params={"cpfCnpj": u["cpf"]})
    if found.get("data"):
        return found["data"][0]["id"]
    return (await _asaas("POST", "/customers", {"name": u.get("name") or u.get("email") or "Cliente", "cpfCnpj": u["cpf"], "email": u["email"], "mobilePhone": u.get("phone") or None, "externalReference": u["user_id"]}))["id"]


async def _make_charge(u: dict, customer_id: Optional[str], kind: str, number: int, value: float, due: str, desc: str, base: str) -> dict:
    used = 0.0
    has_promo = bool(await db.adhesions.find_one({"user_id": u["user_id"], "promo_pct": {"$gt": 0}}, {"_id": 1}))  # vale só o maior desconto
    if kind == "parcela" and value > 5 and not has_promo:
        fresh = await db.users.find_one({"user_id": u["user_id"]}, {"_id": 0, "referral_credit": 1})
        credit = float((fresh or {}).get("referral_credit") or 0)
        use = round(min(credit, value - 5), 2)  # Asaas: cobrança mínima de R$ 5
        if use > 0:
            r = await db.users.update_one({"user_id": u["user_id"], "referral_credit": {"$gte": use}}, {"$inc": {"referral_credit": -use}})
            if r.modified_count:
                value = round(value - use, 2)
                used = use
                desc = f"{desc} (desconto indicação {_brl(use)})"
    if customer_id:
        try:
            p = await _asaas("POST", "/payments", {"customer": customer_id, "billingType": "BOLETO", "value": value, "dueDate": due, "description": desc, "externalReference": u["user_id"]})
        except Exception:
            if used:
                await db.users.update_one({"user_id": u["user_id"]}, {"$inc": {"referral_credit": used}})
            raise
        row = _payment_row(p)
        with suppress(Exception):
            row["digitable_line"] = (await _asaas("GET", f"/payments/{p['id']}/identificationField")).get("identificationField")
    else:
        pid = f"demo_{uuid.uuid4().hex[:12]}"
        digits = "".join(str(int(c, 16) % 10) for c in uuid.uuid4().hex + uuid.uuid4().hex)[:47]
        row = {"asaas_payment_id": pid, "value": value, "due_date": due, "status": "PENDING", "invoice_url": None,
               "digitable_line": f"{digits[:5]}.{digits[5:10]} {digits[10:15]}.{digits[15:21]} {digits[21:26]}.{digits[26:32]} {digits[32]} {digits[33:47]}"}
        row["bank_slip_url"] = f"{base}/api/billing/slip/{pid}?s={_slip_sig(pid)}"
    row.update({"kind": kind, "installment_number": number, "description": desc, "value": round(value, 2)})
    if used:
        row["referral_discount"] = used
    return row


async def _save_charges(user_id: str, rows: list, extra: dict):
    await db.billings.update_one(
        {"user_id": user_id},
        {"$set": {"user_id": user_id, "mode": "asaas" if _asaas_on() else "demo", "updated_at": now_utc(), **extra},
         "$push": {"payments": {"$each": rows}}, "$setOnInsert": {"created_at": now_utc()}},
        upsert=True,
    )
    return await db.billings.find_one({"user_id": user_id}, {"_id": 0})


async def _bill_lock(user_id: str, kind: str):
    from pymongo.errors import DuplicateKeyError
    try:
        await db.billing_locks.insert_one({"_id": f"{user_id}:{kind}", "at": now_utc()})
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="em_processamento")
    b = await db.billings.find_one({"user_id": user_id}, {"_id": 0, "payments.kind": 1}) or {}
    if any(p.get("kind") == kind for p in b.get("payments", [])):
        await db.billing_locks.delete_one({"_id": f"{user_id}:{kind}"})
        raise HTTPException(status_code=409, detail="ja_cobrado")


def _brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@api.post("/admin/clients/{user_id}/cobrar")
async def admin_bill_plan(user_id: str, req: Request, admin=Depends(require_admin)):
    """Benefício concedido → parcelas mensais iguais do valor contratado ainda não cobrado (inclui mudança de plano)."""
    u, adh = await _billing_ready(user_id)
    if adh.get("rescinded_at") and not await db.cases.find_one({"user_id": user_id, "status": "deferido"}, {"_id": 1}):
        raise HTTPException(status_code=400, detail="contrato_rescindido")
    case = await db.cases.find_one({"user_id": user_id}, {"_id": 0, "status": 1})
    if not case or case.get("status") != "deferido":
        raise HTTPException(status_code=400, detail="beneficio_nao_concedido")
    await _bill_lock(user_id, "plano")
    try:
        b = await db.billings.find_one({"user_id": user_id}, {"_id": 0}) or {}
        billed = round(sum(float(p.get("value") or 0) + float(p.get("referral_discount") or 0) for p in b.get("payments", []) if p.get("kind") in (None, "parcela")), 2)
        price = float(adh.get("price") or 0)
        dbt = await db.debit_auth.find_one({"user_id": user_id}, {"_id": 0, "method": 1, "status": 1})
        pct = float((await _get_config()).get("debit_discount_pct") or 0) if dbt and dbt.get("method") == "prevsempre" and dbt.get("status") != "recusado" else 0
        promo_pct = float(adh.get("promo_pct") or 0)
        if pct > promo_pct:  # vale só o maior desconto: débito automático no lugar do código
            price = round(float(adh.get("price_before_promo") or price) * (1 - pct / 100), 2) if promo_pct else round(price * (1 - pct / 100), 2)
        due = round(price - billed, 2)
        if due <= 0:
            raise HTTPException(status_code=409, detail="ja_cobrado")
        n = int(adh.get("installments") or 12)
        part = round(due / n, 2)
        start = len(b.get("payments", []))
        cust = b.get("asaas_customer_id") or (await _asaas_customer(u) if _asaas_on() else None)
        label = "Apoio jurídico" if adh.get("with_lawyer") else "Apoio no Salário-Maternidade" if adh.get("plan") == "maternidade" else "Contratação da Equipe de Suporte Administrativo"
        if billed > 0:
            label = "Mudança para o plano com apoio jurídico"
        if pct:
            label += f" (com {pct:g}% de desconto automático)"
        rows = []
        for i in range(n):
            v = part if i < n - 1 else round(due - part * (n - 1), 2)
            due_date = (datetime.now(TZ).date() + timedelta(days=10)).isoformat() if i == 0 else _due_in_months(i)
            rows.append(await _make_charge(u, cust, "parcela", start + i + 1, v, due_date, f"Aposentei! — {label} — parcela {i + 1}/{n}", _public_base(req)))
        doc = await _save_charges(user_id, rows, {"plan": adh.get("plan"), "price": adh.get("price"), "asaas_customer_id": cust})
    finally:
        await db.billing_locks.delete_one({"_id": f"{user_id}:plano"})
    await _notify(user_id, "Seus boletos estão disponíveis", f"Como seu benefício foi concedido, as {n} parcelas de {_brl(part)} já estão em Meu financeiro. A primeira vence em 10 dias.", "billing")
    _emit_bg("billing.created", {"user_id": user_id, "installments": n, "installment_value": part})
    return doc


@api.get("/billing")
async def my_billing(user=Depends(get_user)):
    b = await db.billings.find_one({"user_id": user["user_id"]}, {"_id": 0, "asaas_customer_id": 0})
    if not (b and b.get("payments")):
        return None
    base = PUBLIC_BASE["url"] or ""
    for p in b["payments"]:
        if p.get("status") in PAID_STATUSES:
            p["receipt_url"] = _receipt_url(p["asaas_payment_id"], base)
    return b


PAID_STATUSES = ("CONFIRMED", "RECEIVED", "RECEIVED_IN_CASH")


def _rsig(kind: str, ref: str) -> str:
    return _hmac.new(JWT_SECRET.encode(), f"{kind}:{ref}".encode(), _hashlib.sha256).hexdigest()[:32]


def _receipt_url(payment_id: str, base: str) -> str:
    return f"{base}/api/billing/receipt/{payment_id}?s={_rsig('rcpt', payment_id)}"


def _receipt_pdf(user: dict, p: dict, total: int, office: str) -> bytes:
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors as rlc
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=56, rightMargin=56, topMargin=48, bottomMargin=48, title="Recibo Aposentei!")
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=12, leading=18)
    brand = Paragraph("<font size=22><b>Aposent<font color='#1F5FD6'>ei!</font></b></font>", body)
    head = Table([[RLImage(_io_bytes(LOGO_PNG), width=54, height=54), brand]], colWidths=[66, 420])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    n = p.get("installment_number")
    paid_on = (p.get("paid_at") or now_utc()).astimezone(TZ).strftime("%d/%m/%Y")
    rows = [["Recebemos de", f"{user.get('name') or ''} — CPF {_fmt_cpf(user.get('cpf'))}"],
            ["Referente a", p.get("description") or "Honorários Aposentei!"],
            ["Parcela", f"{n} de {total}" if n else "-"],
            ["Valor", _brl(float(p.get("value") or 0))],
            ["Pago em", paid_on],
            ["Código", p["asaas_payment_id"]]]
    t = Table(rows, colWidths=[110, 376])
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 11.5), ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                           ("BACKGROUND", (0, 0), (0, -1), rlc.HexColor("#FFF4CC")), ("BOX", (0, 0), (-1, -1), 1, rlc.HexColor("#111318")),
                           ("INNERGRID", (0, 0), (-1, -1), 0.4, rlc.HexColor("#DDE3EC")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story = [head, Spacer(1, 18), Paragraph("<b>RECIBO DE PAGAMENTO</b>", ParagraphStyle("t", parent=ss["Title"], fontSize=16)), Spacer(1, 10), t, Spacer(1, 18),
             Paragraph(f"Damos plena quitação do valor acima. Obrigado pela confiança!<br/><br/>{_esc(office)}", body)]
    def _foot(cv, _d):
        cv.saveState(); cv.setFont("Helvetica", 7.5); cv.setFillGray(0.35)
        cv.drawCentredString(A4[0] / 2, 30, "Estimativas matemáticas geradas por software (Aposentei!). Não são parecer jurídico e não substituem advogado.")
        cv.restoreState()
    doc.build(story, onFirstPage=_foot, onLaterPages=_foot)
    return buf.getvalue()


@api.get("/billing/receipt/{payment_id}")
async def billing_receipt(payment_id: str, s: str = ""):
    from fastapi.responses import Response
    if not _hmac.compare_digest(s, _rsig("rcpt", payment_id)):
        raise HTTPException(status_code=404, detail="not_found")
    b = await db.billings.find_one({"payments.asaas_payment_id": payment_id}, {"_id": 0})
    p = next((x for x in (b or {}).get("payments", []) if x["asaas_payment_id"] == payment_id), None)
    if not p or p.get("status") not in PAID_STATUSES:
        raise HTTPException(status_code=404, detail="not_found")
    u = await db.users.find_one({"user_id": b["user_id"]}, {"_id": 0, "name": 1, "cpf": 1}) or {}
    cfg = await _get_config()
    pdf = await run_in_threadpool(_receipt_pdf, u, p, len(b["payments"]), cfg.get("office_name") or "Equipe Aposentei!")
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f"inline; filename=recibo-{payment_id}.pdf"})


@api.get("/billing/{payment_id}/pix")
async def my_pix(payment_id: str, user=Depends(get_user)):
    b = await db.billings.find_one({"user_id": user["user_id"], "payments.asaas_payment_id": payment_id}, {"_id": 0})
    if not b:
        raise HTTPException(status_code=404, detail="not_found")
    if payment_id.startswith("demo_"):
        return {"payload": f"00020126DEMONSTRACAO-INSSFACIL-{payment_id}", "encodedImage": None, "expirationDate": None}
    r = await _asaas("GET", f"/payments/{payment_id}/pixQrCode")
    return {"payload": r.get("payload"), "encodedImage": r.get("encodedImage"), "expirationDate": r.get("expirationDate")}


@api.get("/billing/slip/{payment_id}")
async def billing_slip(payment_id: str, s: str = ""):
    """Página do boleto de demonstração (pode imprimir/compartilhar)."""
    from fastapi.responses import HTMLResponse
    if not _hmac.compare_digest(s, _slip_sig(payment_id)):
        raise HTTPException(status_code=404, detail="not_found")
    b = await db.billings.find_one({"payments.asaas_payment_id": payment_id}, {"_id": 0})
    if not b:
        raise HTTPException(status_code=404, detail="not_found")
    p = next(x for x in b["payments"] if x["asaas_payment_id"] == payment_id)
    u = await db.users.find_one({"user_id": b["user_id"]}, {"_id": 0, "name": 1, "cpf": 1})
    cfg = await _get_config()
    due = "/".join(reversed(p["due_date"].split("-")))
    html = (
        "<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Boleto Aposentei!</title><style>body{font-family:Arial,sans-serif;color:#13233F;max-width:720px;margin:auto;padding:16px}"
        ".box{border:2px solid #13233F;border-radius:8px;padding:16px;margin:12px 0}.demo{background:#FFF4D6;padding:10px;border-radius:8px;font-weight:700}"
        ".line{font-family:monospace;font-size:18px;word-break:break-all}.bar{height:60px;background:repeating-linear-gradient(90deg,#000 0 2px,#fff 2px 4px,#000 4px 7px,#fff 7px 9px)}"
        "button{font-size:18px;padding:12px 20px;margin-top:12px}@media print{button,.demo{display:none}}</style></head><body>"
        "<div class='demo'>BOLETO DE DEMONSTRAÇÃO — não pague. O boleto real será emitido pelo Asaas.</div>"
        f"<h2>{_esc(cfg.get('office_name') or 'Aposentei!')}</h2>"
        f"<div class='box'><p><b>Pagador:</b> {_esc((u or {}).get('name') or '')} — CPF {_fmt_cpf((u or {}).get('cpf'))}</p>"
        f"<p><b>Descrição:</b> {_esc(p.get('description') or '')}</p>"
        f"<p><b>Vencimento:</b> {due} &nbsp; <b>Valor:</b> R$ {p['value']:.2f}</p>"
        f"<p class='line'>{_esc(p.get('digitable_line') or '')}</p><div class='bar'></div></div>"
        "<button onclick='window.print()'>Imprimir</button></body></html>"
    )
    return HTMLResponse(html)


@api.post("/webhooks/asaas")
async def asaas_webhook(req: Request):
    if req.headers.get("asaas-access-token") != os.environ.get("ASAAS_WEBHOOK_TOKEN"):
        raise HTTPException(status_code=401, detail="invalid_token")
    ev = await req.json()
    ev_id = ev.get("id")
    if not ev_id:
        raise HTTPException(status_code=400, detail="missing_id")
    try:
        await db.asaas_events.insert_one({"event_id": ev_id, "received_at": now_utc()})
    except Exception:
        return {"ok": True}
    inv = ev.get("invoice") or {}
    if inv.get("id"):
        await db.invoices.update_one({"invoice_id": inv["id"]}, {"$set": {"status": inv.get("status"), "pdf_url": inv.get("pdfUrl"), "number": inv.get("number"),
                                                                       "error": inv.get("statusDescription") if ev.get("event") == "INVOICE_ERROR" else None, "updated_at": now_utc()}})
    p = ev.get("payment") or {}
    if p.get("id"):
        b = await db.billings.find_one({"payments.asaas_payment_id": p["id"]}, {"_id": 0, "user_id": 1, "payments": 1})
        await db.billings.update_one({"payments": {"$elemMatch": {"asaas_payment_id": p["id"], "status": {"$ne": "ANTECIPADA"}}}}, {"$set": {"payments.$.status": p.get("status")}})
        if b and ev.get("event") in ("PAYMENT_CONFIRMED", "PAYMENT_RECEIVED"):
            row = next((x for x in b["payments"] if x["asaas_payment_id"] == p["id"]), {})
            if row.get("status") not in PAID_STATUSES:
                await db.billings.update_one({"payments.asaas_payment_id": p["id"]}, {"$set": {"payments.$.paid_at": now_utc()}})
                await _thank_payment(b["user_id"], row, len(b["payments"]), _public_base(req))
                await _payout_on_paid(b["user_id"], row)
        if ev.get("event") in ("PAYMENT_CONFIRMED", "PAYMENT_RECEIVED"):
            await _cnis_mark_paid(p["id"])
            await _guia_mark_paid(p["id"])
            await _ppp_mark_paid(p["id"])
            await _laudo_mark_paid(p["id"])
            if p.get("installment"):
                lo = await db.laudo_orders.find_one({"asaas_installment_id": p["installment"], "status": "aguardando_pagamento"}, {"_id": 0, "asaas_payment_id": 1})
                if lo:
                    await _laudo_mark_paid(lo["asaas_payment_id"])
            await _legal_meeting_mark_paid(p)
            await _pro_session_mark_paid(p)
            await _protocolo_on_paid(p)
            await _credits_mark_paid(p)
            await _billing_on_paid(p)
            asyncio.create_task(_nf_issue(p["id"], p.get("description") or "Serviço Aposentei!", float(p.get("value") or 0)))
    return {"ok": True}


async def _thank_payment(user_id: str, row: dict, total: int, base: str):
    n = row.get("installment_number")
    paid = f"a parcela {n} de {total}" if n else "seu pagamento"
    body = f"Recebemos {paid} ({_brl(float(row.get('value') or 0))}). Obrigado pela confiança! O recibo está em Meu financeiro."
    await _notify(user_id, "💛 Pagamento recebido, obrigado!", body, "billing")
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "email": 1, "name": 1})
    if u and u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="Pagamento recebido — obrigado!",
                             html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p>"
                                  f"<p><a href='{_esc(_receipt_url(row['asaas_payment_id'], base))}'>Baixar recibo em PDF</a></p><p>Equipe Aposentei!</p>")


# ---------------------------------------------------------------- AI yes/no triage (quiz)
_RX_DATA = re.compile(r"(\b(19|20)\d{2}\b|\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|\bR\$|\b(janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b|\bcompletar \d+ anos)", re.I)


def _sem_datas(t: Optional[str]) -> Optional[str]:
    """Diagnóstico gratuito: tira frases com data, ano ou valor (esses dados são da Simulação paga)."""
    if not t:
        return t
    frases = [f for f in re.split(r"(?<=[.!?])\s+", t) if not _RX_DATA.search(f)]
    return " ".join(frases) or "Pelas suas respostas, veja abaixo se está de acordo com as regras do benefício."


QUIZ_PROMPT = (
    "Você está identificando qual benefício do INSS o cliente deve pedir. O cliente é idoso e tem baixa escolaridade. "
    "Faça UMA pergunta por vez, curta, que possa ser respondida SOMENTE com SIM ou NÃO. Nunca faça perguntas com 'ou' entre opções, nem perguntas abertas (quanto, qual, quando). Use palavras muito simples. "
    "Benefícios possíveis: auxilio_doenca, auxilio_acidente, aposentadoria_invalidez, bpc, pensao_morte, aposentadoria_idade, "
    "aposentadoria_tempo, aposentadoria_especial, aposentadoria_pcd, aposentadoria_professor, aposentadoria_rural, salario_maternidade (gravidez, parto, adoção ou guarda de criança). "
    "Quando uma foto de documento ajudar muito a confirmar (ex.: laudo médico, certidão de óbito, carteira de trabalho, CNIS, comprovante de deficiência), "
    "peça a foto. REGRAS OBRIGATÓRIAS: (1) sempre que precisar verificar tempo de contribuição, se a pessoa pagou o INSS ou qual foi o último trabalho/vínculo, "
    "peça a foto do CNIS (documento \"cnis\") — não confie só na resposta da pessoa; (2) sempre que for analisar doença, acidente ou deficiência, "
    "peça a foto do laudo médico (documento \"laudo\"). Nunca peça carteira de trabalho e CNIS na mesma pergunta: são documentos diferentes (peça um de cada vez e explique como obter). Peça no máximo 3 fotos. Depois de no máximo 10 perguntas, dê o resultado. "
    "DEFICIÊNCIA (LC 142/2013): SEMPRE que a análise envolver aposentadoria (a pessoa trabalhou/contribuiu), antes do resultado pergunte OBRIGATORIAMENTE se ela tem alguma deficiência (física, visual, auditiva, intelectual ou mental) que dificulta o dia a dia; "
    "se SIM, peça a foto do PRIMEIRO laudo médico que mostra a deficiência (documento \"laudo\") para saber desde quando, e considere a aposentadoria da pessoa com deficiência (aposentadoria_pcd): "
    "por idade (60 anos homem / 55 mulher, com 15 anos de contribuição na condição de deficiente) ou por tempo (25/20 anos grave, 29/24 moderada, 33/28 leve, homem/mulher), contando só o tempo desde o início da deficiência. "
    "NO RESULTADO, mostre ao cliente: \"regras_cumpridas\" (lista curta de cada requisito: Cumprido ou Não cumprido, com o número, ex.: \"Idade: Cumprido (66 anos)\"), "
    "\"valor_estimado\" (faixa simples do valor mensal provável, ex.: \"cerca de 1 salário mínimo\" ou \"entre R$ 2.000 e R$ 2.500\"; estime SEMPRE com os salários/contribuições informados, usando 1 salário mínimo como piso; vazio só se não houver nenhum dado) e "
    "\"data_requisitos\" (mês/ano previsto em que cumprirá os requisitos que faltam, ex.: \"março de 2028\", calculado pela idade e pelo tempo informados; se já cumpre tudo, \"já cumpre os requisitos\"). É simulação matemática, sem parecer jurídico.\n"
    "Responda SOMENTE com JSON válido, sem markdown, em um destes formatos:\n"
    '{"tipo":"pergunta","texto":"...","ajuda":"explicação curta opcional"}\n'
    '{"tipo":"foto","texto":"Tire uma foto do seu ...","documento":"laudo|cat|rg|cpf|ctps|cnis|comprovante|outros"}\n'
    'ANÁLISE PRELIMINAR GRATUITA: a "explicacao" diz SÓ se as respostas estão ou não de acordo com as regras do benefício, em 2 frases, tratando a pessoa por "você". '
    'NUNCA escreva datas, anos, meses, idades futuras, valores, prazos ou estimativas na explicacao (isso é serviço pago de Simulação). '
    '{"tipo":"resultado","benefit_key":"...","benefit_name":"...","elegivel":true,"ja_trabalhou":true,"explicacao":"2 frases simples, sem datas nem valores","documentos":["..."],"proximos_passos":["..."],"plano_ideal":"juridico (opcional)","motivo_plano":"(opcional)","orientar_contribuicao":false,"regras_cumpridas":["..."],"valor_estimado":"...","data_requisitos":"...","deficiencia_desde":"(mês/ano do 1º laudo, se houver)"}\n'
    'Use "elegivel":false quando a pessoa ainda NÃO cumpre os requisitos do benefício citado. '
    'Use "ja_trabalhou":true se a pessoa disse que já trabalhou com carteira assinada ou já contribuiu/pagou o INSS alguma vez; false se disse que nunca; se ainda não souber, pergunte antes do resultado. '
    'No BPC/LOAS (renda baixa, idoso ou pessoa com deficiência), pergunte se mora com outras pessoas e, se sim, pergunte se é casado(a) ou vive junto (união estável) com alguém que mora na casa, '
    'e se alguma das pessoas que moram na casa é casada ou vive junto com outra pessoa da casa — isso muda o cálculo da renda da família. '
    "GRUPO FAMILIAR DO BPC (Lei 8.742, art. 20, §1º): só contam as pessoas que MORAM NA MESMA CASA e são: o próprio requerente, o marido/esposa ou companheiro(a), "
    "os pais (ou padrasto/madrasta), irmãos solteiros, filhos e enteados solteiros e menores sob tutela. NÃO entram no grupo (nem a renda deles): avós, netos, tios, sobrinhos, primos, "
    "genro/nora, cunhados, filhos ou irmãos casados ou que vivem junto com alguém, e amigos ou outras pessoas que só dividem a casa. Também pode ser excluído do cálculo o BPC ou "
    "a aposentadoria/benefício de até 1 salário mínimo de outro idoso (65+) ou pessoa com deficiência da casa. "
    "No BPC, pergunte (sim/não, uma por vez) se moram na casa pessoas que não são do grupo (ex.: netos, genro/nora, sobrinhos, avós, filho casado) e se alguém da casa já recebe BPC ou aposentadoria de 1 salário mínimo. "
    "Se a renda da casa só fica baixa o suficiente quando essas pessoas ou benefícios são retirados da conta (exclusão pelo critério de renda), ou se a renda passa de 1/4 do salário mínimo por pessoa mas há gastos altos com remédios, tratamento ou cuidador, "
    'coloque no resultado "plano_ideal":"juridico" e "motivo_plano":"1 ou 2 frases simples explicando que o INSS costuma negar e que o advogado precisa provar quem não entra no grupo familiar". '
    "Explique isso também na explicação do resultado.\n"
    "SALÁRIO-MATERNIDADE: pergunte (sim/não) se o bebê já nasceu e se a pessoa trabalhou com carteira ou pagou o INSS nos últimos 12 meses. "
    "Se o bebê AINDA NÃO nasceu e ela NÃO trabalhou/pagou nos últimos 12 meses, coloque no resultado \"orientar_contribuicao\":true e explique, em palavras simples, "
    "que ela precisa voltar a ser segurada do INSS ANTES do parto, pagando pelo menos uma contribuição como segurada facultativa (ou MEI), em dia; "
    "desde a decisão do STF (ADI 2110) não é mais exigido carência de 10 meses, basta estar segurada na data do nascimento. "
    "Nesse caso use \"elegivel\":true com benefit_key salario_maternidade e coloque nos próximos passos: 'Pagar a contribuição do INSS antes do bebê nascer'.\n"
    "AUXÍLIO-ACIDENTE: peça o laudo médico deixando claro que ele precisa mostrar a ORIGEM do acidente (como, onde e quando aconteceu) e as sequelas que ficaram. "
    "Pergunte (sim/não) se o acidente aconteceu no local de trabalho ou no caminho de ida/volta do trabalho. Se sim, pergunte se a empresa emitiu a CAT (Comunicação de Acidente de Trabalho) "
    'e, se sim, peça a foto da CAT ({"tipo":"foto","texto":"Tire uma foto da CAT (Comunicação de Acidente de Trabalho)","documento":"cat"}). '
    "OBRIGATÓRIO no auxílio-acidente: pergunte (sim/não) se, na época do acidente, a pessoa ficou recebendo benefício do INSS (auxílio-doença / benefício por incapacidade). "
    "Se a resposta for sim, a PRÓXIMA pergunta tem que ser, obrigatoriamente: \"Esse auxílio-doença já terminou?\" (sim/não) — nunca pule essa pergunta. "
    'Se terminou, envie UMA vez o passo {"tipo":"atrasados","texto":"Quando terminou o auxílio-doença e quanto você recebia?"} — o app pede o mês/ano e o valor e calcula os atrasados. '
    "Se ainda não terminou, explique que o auxílio-acidente só começa quando o auxílio-doença acabar. Quando já terminou, explique no resultado que o auxílio-acidente é devido desde o dia seguinte ao fim do auxílio-doença "
    "e que pode haver valores atrasados (retroativo, até os últimos 5 anos); coloque nos próximos passos 'Separar a carta de concessão ou o extrato do auxílio-doença que recebeu após o acidente'. "
    "Se não recebeu benefício na época, explique que o pedido conta a partir da data do requerimento.\n"
    "Se não houve CAT, coloque nos próximos passos que a CAT pode ser emitida pelo próprio trabalhador, sindicato, médico ou família, no site do INSS (CAT online), mesmo depois do acidente.\n"
    'No BPC/LOAS pergunte também se a família está no CadÚnico e se ele foi atualizado nos últimos 2 anos (o INSS exige CadÚnico atualizado).\n'
    "TIPO DE DEFICIÊNCIA: quando a pessoa disser que tem deficiência (ou o caso apontar para BPC por deficiência ou aposentadoria da pessoa com deficiência), "
    'envie UMA vez o passo {"tipo":"deficiencia","texto":"Qual é o tipo da sua deficiência?"} — o app mostra a lista para tocar. '
    "Depois pergunte (sim/não) se a deficiência dura ou vai durar mais de 2 anos e se atrapalha trabalhar ou fazer as tarefas do dia a dia, e então peça o laudo.\n"
    "CNIS: para qualquer benefício que dependa de contribuição (todos, menos BPC/LOAS), peça a foto do CNIS antes do resultado. Se a pessoa disser que não sabe emitir, continue com as perguntas e indique nos próximos passos que a equipe pode emitir.\n"
    "Se a leitura da foto do laudo trouxer CHECAGEM_LAUDO com algum item 'nao' (ou data com mais de 6 meses), coloque nos próximos passos o que falta corrigir no laudo. "
    "LAUDO: o laudo precisa ter nome do paciente, CID da doença, data recente (até 6 meses), assinatura e CRM do médico. Se a pessoa não tiver laudo, continue as perguntas e coloque nos próximos passos 'Consultar um médico cadastrado pelo app para obter o laudo'."
)


def _aa_estimate(answer: str, sm: float) -> Optional[dict]:
    """Estimativa dos atrasados do auxílio-acidente: 50% do salário de benefício desde o dia seguinte ao fim do auxílio-doença (até 5 anos)."""
    m = re.search(r"fim=(\d{1,2})/(\d{4})", answer or "")
    if not m:
        return None
    mo, y = int(m.group(1)), int(m.group(2))
    today = now_utc().date()
    if not (1 <= mo <= 12) or y < 1990 or (y, mo) > (today.year, today.month):
        return None
    v = re.search(r"valor=([\d.,]+)", answer or "")
    ad = 0.0
    if v:
        raw = v.group(1)
        raw = raw.replace(".", "").replace(",", ".") if "," in raw else raw
        try:
            ad = float(raw)
        except ValueError:
            ad = 0.0
    # auxílio-doença = 91% do salário de benefício (mínimo de 1 salário mínimo); auxílio-acidente = 50% do salário de benefício.
    monthly = round(ad / 0.91 * 0.5, 2) if ad > sm else round(sm * 0.5, 2)
    months = (today.year - y) * 12 + (today.month - mo)
    limited = months > 60
    months = min(max(months, 0), 60)
    total = round(monthly * months * 13 / 12, 2)  # inclui o 13º proporcional
    return {"end": f"{mo:02d}/{y}", "ad_value": ad or None, "monthly": monthly, "months": months, "total": total,
            "limited_5y": limited, "basis": "valor informado" if ad > sm else "salário mínimo (valor mínimo)"}


class QuizAnswerIn(BaseModel):
    answer: str  # sim | nao | nao_sei | foto | pular_foto
    doc_id: Optional[str] = None


def _parse_json(raw: str) -> dict:
    m = re.search(r"\{[\s\S]*\}", raw or "")
    try:
        return json.loads(m.group(0) if m else raw)
    except Exception:
        return {"tipo": "pergunta", "texto": "Desculpe, pode repetir? Você tem alguma doença que te impede de trabalhar?"}



async def _llm_send(system: str, text: str, doc: bool = False, fast: bool = False, prefer: Optional[tuple] = None) -> str:
    """Envia para a IA principal (config ai_provider) e usa a outra como reserva automática.
    fast=True: modelo rápido primeiro (perguntas do questionário), com o principal de reserva."""
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    cfg = await _get_config()
    order = [("openai", "gpt-5.2"), ("anthropic", "claude-sonnet-5-5")] if cfg.get("ai_provider") == "gpt" else [("anthropic", "claude-sonnet-5-5"), ("openai", "gpt-5.2")]
    if fast:
        order = [("anthropic", "claude-haiku-5-5")] + order
    if prefer:
        order = [prefer] + order
    own = await _gemini_own_key()
    if own:  # assinatura Gemini própria da equipe: vai primeiro; se falhar, a IA da plataforma assume
        order = [("gemini", GEMINI_OWN_MODEL)] + order
    last = None
    for prov, model in order:
        try:
            chat = LlmChat(api_key=own if prov == "gemini" else EMERGENT_LLM_KEY, session_id=f"llm_{uuid.uuid4().hex[:8]}", system_message=system if doc else system + NO_INSS_RULE).with_model(prov, model)
            resp = await chat.send_message(UserMessage(text=text))
            out = resp.text if hasattr(resp, "text") else str(resp)
            out = out if doc else _no_inss(out)  # documentos, contratos e petições podem citar o INSS
            if out and out.strip():
                return out
        except Exception as e:
            last = e
            if prov == "gemini":
                await _gemini_own_failed(e)
            else:
                logger.warning("llm %s failed: %s", prov, e)
    raise RuntimeError(f"all_llms_failed: {last}")


class GeminiKeyIn(BaseModel):
    api_key: str = Field(min_length=20, max_length=200)


@api.get("/admin/ai/gemini-key")
async def admin_gemini_get(admin=Depends(require_admin)):
    g = await db.app_settings.find_one({"key": "gemini_own"}, {"_id": 0, "ct": 0, "nonce": 0}) or {}
    return {"configured": bool(await _gemini_own_key()), "hint": g.get("hint"), "saved_at": g.get("saved_at"), "last_error": g.get("last_error"), "last_error_at": g.get("last_error_at"),
            "model": GEMINI_OWN_MODEL, "platform_model": "Claude Sonnet 5.5"}


@api.put("/admin/ai/gemini-key")
async def admin_gemini_put(body: GeminiKeyIn, admin=Depends(require_admin)):
    """A equipe conecta a própria assinatura do Gemini. A chave é testada antes de salvar e fica criptografada."""
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    key = body.api_key.strip()
    try:
        r = await LlmChat(api_key=key, session_id=f"gk_{uuid.uuid4().hex[:6]}", system_message="Responda só OK").with_model("gemini", GEMINI_OWN_MODEL).send_message(UserMessage(text="teste"))
        if not (r.text if hasattr(r, "text") else str(r)):
            raise RuntimeError("vazio")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"chave_invalida: {str(e)[:120]}")
    nonce = os.urandom(12)
    await db.app_settings.update_one({"key": "gemini_own"}, {"$set": {"key": "gemini_own", "nonce": nonce, "ct": _AESGCM(_PROT_KEY).encrypt(nonce, key.encode(), b"gemini_own"),
                                      "hint": f"…{key[-4:]}", "saved_at": now_utc(), "saved_by": admin.get("email"), "last_error": None}}, upsert=True)
    return {"ok": True}


@api.delete("/admin/ai/gemini-key")
async def admin_gemini_delete(admin=Depends(require_admin)):
    await db.app_settings.delete_one({"key": "gemini_own"})
    return {"ok": True}


@api.post("/admin/ai/test")
async def admin_ai_test(admin=Depends(require_admin)):
    out = {}
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    for prov, model in [("anthropic", "claude-sonnet-5-5"), ("openai", "gpt-5.2")]:
        try:
            r = await LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"t_{uuid.uuid4().hex[:6]}", system_message="Responda só OK").with_model(prov, model).send_message(UserMessage(text="teste"))
            out[prov] = "ok" if (r.text if hasattr(r, "text") else str(r)) else "vazio"
        except Exception as e:
            out[prov] = f"erro: {str(e)[:80]}"
    return out


async def _quiz_next(history: list) -> dict:
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    convo = "\n".join(f"{i+1}. {h['q']} => {h['a']}" for i, h in enumerate(history)) or "(nenhuma ainda — comece)"
    guide = (await _get_config()).get("quiz_guidance") or ""
    system = QUIZ_PROMPT + (f"\n\nORIENTAÇÕES EXTRAS DA EQUIPE (siga sempre):\n{guide}" if guide else "")
    ask = f"Perguntas e respostas até agora:\n{convo}\n\nQual o próximo passo? (JSON)"
    step = _parse_json(await _llm_send(system, ask, fast=True))  # modelo rápido (~2 s em vez de ~5 s); o principal fica de reserva
    if len(history) >= 14 and step.get("tipo") != "resultado":
        step = {"tipo": "resultado", "benefit_key": "indefinido", "benefit_name": "Precisamos conversar melhor", "explicacao": "Com as respostas não deu para ter certeza. Nossa equipe pode te ajudar.", "documentos": [], "proximos_passos": []}
    if step.get("tipo") == "resultado":  # análise preliminar gratuita: só conformidade, sem data nem valor
        step["explicacao"] = _sem_datas(step.get("explicacao"))
        for k in ("valor_estimado", "data_requisitos"):
            step.pop(k, None)
    return step


class QuizStartIn(BaseModel):
    nascimento: Optional[str] = Field(default=None, max_length=10)  # dd/mm/aaaa
    sexo: Optional[str] = Field(default=None, pattern=r"^(F|M)$")
    recebe_beneficio: Optional[bool] = None
    pedido_negado: Optional[bool] = None


def _idade(nasc: str) -> Optional[int]:
    try:
        d = datetime.strptime(nasc, "%d/%m/%Y").date()
    except Exception:
        return None
    h = datetime.now(TZ).date()
    return h.year - d.year - ((h.month, h.day) < (d.month, d.day))


@api.post("/ai/quiz/start")
async def quiz_start(body: Optional[QuizStartIn] = None, user=Depends(get_user)):
    """Antes das perguntas de sim/não, a análise recebe os dados que mudam a regra previdenciária: idade (pela data de nascimento),
    sexo, se já recebe benefício (revisão e pagamento não recebido) e se teve pedido negado (recurso)."""
    hist = []
    b = body or QuizStartIn()
    if b.nascimento and (idade := _idade(b.nascimento)) is not None and 0 < idade < 120:
        hist.append({"q": "Qual a sua data de nascimento?", "a": f"{b.nascimento} ({idade} anos)"})
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"birth_date": b.nascimento}})
    if b.sexo:
        hist.append({"q": "Sexo", "a": "feminino" if b.sexo == "F" else "masculino"})
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"sexo": b.sexo}})
    if b.recebe_beneficio is not None:
        hist.append({"q": "Você já recebe algum benefício do INSS?", "a": "sim" if b.recebe_beneficio else "nao"})
    if b.pedido_negado is not None:
        hist.append({"q": "Algum pedido seu foi negado pelo INSS?", "a": "sim" if b.pedido_negado else "nao"})
    try:
        step = await _quiz_next(hist)
    except Exception as e:
        logger.error("quiz start: %s", e)
        raise HTTPException(status_code=500, detail="ai_failed")
    quiz_id = f"qz_{uuid.uuid4().hex[:12]}"
    await db.quizzes.insert_one({"quiz_id": quiz_id, "user_id": user["user_id"], "history": hist, "current": step, "created_at": now_utc()})
    return {"quiz_id": quiz_id, "step": step, "count": 0}


@api.post("/ai/quiz/{quiz_id}/answer")
async def quiz_answer(quiz_id: str, body: QuizAnswerIn, user=Depends(get_user)):
    qz = await db.quizzes.find_one({"quiz_id": quiz_id, "user_id": user["user_id"]}, {"_id": 0})
    if not qz:
        raise HTTPException(status_code=404, detail="not_found")
    cur = qz.get("current") or {}
    if cur.get("tipo") == "resultado":
        return {"quiz_id": quiz_id, "step": cur, "count": len(qz["history"])}
    labels = {"sim": "Sim", "nao": "Não", "nao_sei": "Não sei", "pular_foto": "Não tenho esse documento agora",
              "sem_laudo": "Não tenho laudo médico (fui avisado de que o INSS exige laudo e que posso consultar um médico cadastrado pelo app)",
              "sem_cnis": "Não sei emitir o CNIS (foi oferecido o apoio da equipe para emitir)"}
    a = labels.get(body.answer, body.answer)
    if body.answer == "foto" and body.doc_id:
        d = await db.documents.find_one({"doc_id": body.doc_id, "user_id": user["user_id"]}, {"_id": 0})
        a = f"Enviou foto. Leitura da IA: {(d or {}).get('analysis') or 'não foi possível ler'}"
    if cur.get("tipo") == "deficiencia":
        a = f"Tipo de deficiência informado: {body.answer[:200]}"
    estimate = qz.get("atrasados")
    if cur.get("tipo") == "atrasados":
        estimate = _aa_estimate(body.answer, float((await _get_config()).get("salario_minimo") or (await _get_config()).get("price_maternity") or 1621))
        a = (f"Informou o fim do auxílio-doença e o app estimou os atrasados: {estimate['months']} meses, cerca de {_brl(estimate['monthly'])} por mês, "
             f"total estimado de {_brl(estimate['total'])} (use estes números na explicação)") if estimate else "Não lembra quando terminou o auxílio-doença"
    history = qz["history"] + [{"q": cur.get("texto", ""), "a": a}]
    try:
        step = await _quiz_next(history)
    except Exception as e:
        logger.error("quiz answer: %s", e)
        raise HTTPException(status_code=500, detail="ai_failed")
    if step.get("tipo") == "resultado" and step.get("orientar_contribuicao"):
        await db.users.update_one({"user_id": user["user_id"], "maternity_contrib.status": {"$ne": "enviado"}},
                                  {"$set": {"maternity_contrib": {"status": "pendente", "created_at": now_utc(), "reminders": 0}}})
        cfg = await _get_config()
        sm = float(cfg.get("salario_minimo") or cfg.get("price_maternity") or 1621)
        step["contribuicao"] = {"salario_minimo": sm, "v11": round(sm * 0.11, 2), "v20": round(sm * 0.20, 2), "v5": round(sm * 0.05, 2)}
    if step.get("tipo") == "resultado" and step.get("benefit_key") == "auxilio_acidente":
        if estimate:
            step["atrasados"] = estimate
        # Auxílio-acidente: o INSS costuma negar por "sem sequela"; indicamos sempre o Apoio Jurídico.
        step["plano_ideal"] = "juridico"
        step["motivo_plano"] = ("No auxílio-acidente, o INSS costuma negar dizendo que não ficou sequela. "
                                "O advogado junta as provas do acidente e das sequelas, pede a perícia certa e cobra os atrasados, no INSS ou na Justiça.")
    await db.quizzes.update_one({"quiz_id": quiz_id}, {"$set": {"history": history, "current": step, "atrasados": estimate}})
    if step.get("tipo") == "resultado":
        _emit_bg("quiz.result", {"user_id": user["user_id"], "benefit_key": step.get("benefit_key"), "benefit_name": step.get("benefit_name")})
        key = step.get("benefit_key") if step.get("benefit_key") in BENEFIT_INFO and step.get("elegivel") is not False else None
        await db.triages.insert_one({
            "triage_id": f"tri_{uuid.uuid4().hex[:12]}", "user_id": user["user_id"], "answers": {"quiz_id": quiz_id, "trabalhou_com_carteira": step.get("ja_trabalhou") is True,
                        "tipo_deficiencia": next((h["a"].split(": ", 1)[1] for h in history if h["a"].startswith("Tipo de deficiência informado: ")), None)},
            "qa": history, "recommended_benefit": key, "ai_explanation": _sem_datas(step.get("explicacao")), "ai_result": step, "created_at": now_utc(),
        })
        asyncio.create_task(_drive_save_analysis(user, step, history))
    return {"quiz_id": quiz_id, "step": step, "count": len(history)}




class PathIn(BaseModel):
    path: str


@api.post("/path-choice")
async def path_choice(body: PathIn, user=Depends(get_user)):
    if body.path not in ("sozinho", "app", "advogado", "maternidade"):
        raise HTTPException(status_code=400, detail="opcao_invalida")
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"path_choice": body.path, "path_choice_at": now_utc()}})
    _emit_bg("client.path_choice", {"user_id": user["user_id"], "path": body.path})
    return {"ok": True, "path": body.path}


# ---------------------------------------------------------------- Grupo familiar do BPC (Lei 8.742/93, art. 20)
BPC_RELATIONS = {
    # chave: (rótulo, entra no grupo?, motivo quando fica fora). Filhos, irmãos e enteados dependem do estado civil.
    "conjuge": ("Marido, esposa ou companheiro(a)", True, ""),
    "pai_mae": ("Pai ou mãe", True, ""),
    "padrasto_madrasta": ("Padrasto ou madrasta", True, ""),
    "filho": ("Filho(a)", True, ""),
    "enteado": ("Enteado(a)", True, ""),
    "irmao": ("Irmão ou irmã", True, ""),
    "tutelado": ("Menor sob tutela", True, ""),
    "genro_nora": ("Genro ou nora", False, "Genro e nora não fazem parte do grupo familiar (art. 20, §1º)"),
    "neto": ("Neto(a)", False, "Netos não fazem parte do grupo familiar (art. 20, §1º)"),
    "avo": ("Avô ou avó", False, "Avós não fazem parte do grupo familiar (art. 20, §1º)"),
    "tio": ("Tio(a)", False, "Tios não fazem parte do grupo familiar (art. 20, §1º)"),
    "sobrinho": ("Sobrinho(a)", False, "Sobrinhos não fazem parte do grupo familiar (art. 20, §1º)"),
    "primo": ("Primo(a)", False, "Primos não fazem parte do grupo familiar (art. 20, §1º)"),
    "cunhado": ("Cunhado(a)", False, "Cunhados não fazem parte do grupo familiar (art. 20, §1º)"),
    "outro": ("Outra pessoa (amigo, conhecido)", False, "Quem não é parente do grupo legal apenas divide a casa e não entra no cálculo (art. 20, §1º)"),
}
BPC_CIVIL = {"solteiro": "Solteiro(a)", "casado": "Casado(a)", "uniao_estavel": "União estável", "divorciado": "Divorciado(a)", "viuvo": "Viúvo(a)"}
_BPC_SINGLE_ONLY = {"filho", "enteado", "irmao"}  # só entram se não forem casados nem viverem em união estável
_BPC_OLD_KEYS = {"filho_solteiro": ("filho", "solteiro"), "filho_casado": ("filho", "casado"), "enteado_solteiro": ("enteado", "solteiro"),
                 "enteado_casado": ("enteado", "casado"), "irmao_solteiro": ("irmao", "solteiro"), "irmao_casado": ("irmao", "casado")}


class BpcMemberIn(BaseModel):
    name: str
    relation: str
    income: float = 0
    civil: str = ""  # solteiro | casado | uniao_estavel | divorciado | viuvo
    min_benefit: bool = False  # recebe BPC ou benefício de até 1 salário mínimo, sendo idoso (65+) ou PcD


class BpcFamilyIn(BaseModel):
    own_income: float = 0
    own_civil: str = ""
    members: List[BpcMemberIn] = []


async def _bpc_calc(fam: dict) -> dict:
    cfg = await _get_config()
    sm = float(cfg.get("salario_minimo") or cfg.get("price_maternity") or 1621)
    limit = round(sm / 4, 2)
    rows, counted_total, counted_n, all_total = [], float(fam.get("own_income") or 0), 1, float(fam.get("own_income") or 0)
    for m in fam.get("members") or []:
        rel, civil = m.get("relation"), m.get("civil") or ""
        if rel in _BPC_OLD_KEYS:
            rel, civil = _BPC_OLD_KEYS[rel][0], civil or _BPC_OLD_KEYS[rel][1]
        label, in_group, why = BPC_RELATIONS.get(rel, BPC_RELATIONS["outro"])
        if rel in _BPC_SINGLE_ONLY and civil in ("casado", "uniao_estavel"):
            in_group, why = False, f"{label} {'casado(a)' if civil == 'casado' else 'em união estável'} não entra no grupo familiar — só filhos, enteados e irmãos solteiros, viúvos ou divorciados (art. 20, §1º)"
        inc = max(float(m.get("income") or 0), 0)
        all_total += inc
        counted = in_group and not m.get("min_benefit")
        if in_group and m.get("min_benefit"):
            why = "Recebe BPC ou benefício de até 1 salário mínimo sendo idoso(a) ou pessoa com deficiência — fica fora da conta (art. 20, §14)"
        if counted:
            counted_total += inc
            counted_n += 1
        rows.append({"name": m.get("name"), "relation": rel, "relation_label": label, "civil": civil, "civil_label": BPC_CIVIL.get(civil, ""), "income": inc, "min_benefit": bool(m.get("min_benefit")), "counted": counted, "reason": "" if counted else why})
    all_n = 1 + len(rows)
    per_capita = round(counted_total / counted_n, 2)
    per_capita_all = round(all_total / all_n, 2)
    excluded = [r for r in rows if not r["counted"]]
    within = per_capita <= limit
    # Exclusão pelo critério de renda: só fica dentro do limite tirando pessoas/benefícios da conta → INSS costuma negar.
    needs_legal = bool(excluded) and within and per_capita_all > limit
    flex = (not within) and per_capita <= sm / 2  # até 1/2 SM: possível flexibilização (art. 20, §11-A) — depende de prova
    return {"members": rows, "own_income": float(fam.get("own_income") or 0), "own_civil": fam.get("own_civil") or "", "own_civil_label": BPC_CIVIL.get(fam.get("own_civil") or "", ""),
            "salario_minimo": sm, "limit": limit, "counted_n": counted_n, "counted_total": round(counted_total, 2), "per_capita": per_capita,
            "all_n": all_n, "per_capita_all": per_capita_all, "within_limit": within, "excluded_count": len(excluded),
            "needs_legal": needs_legal or flex, "legal_reason": ("exclusao" if needs_legal else "flexibilizacao" if flex else None),
            "updated_at": fam.get("updated_at")}


@api.get("/bpc-family")
async def bpc_family_get(user=Depends(get_user)):
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "bpc_family": 1})
    fam = (u or {}).get("bpc_family")
    return {"relations": [{"key": k, "label": v[0], "in_group": v[1]} for k, v in BPC_RELATIONS.items()],
            "civil": [{"key": k, "label": v} for k, v in BPC_CIVIL.items()],
            "family": await _bpc_calc(fam) if fam else None}


@api.put("/bpc-family")
async def bpc_family_put(body: BpcFamilyIn, user=Depends(get_user)):
    if len(body.members) > 30:
        raise HTTPException(status_code=400, detail="muitas_pessoas")
    for m in body.members:
        if m.relation not in BPC_RELATIONS or not m.name.strip() or m.civil not in BPC_CIVIL:
            raise HTTPException(status_code=400, detail="dados_invalidos")
    if body.own_civil and body.own_civil not in BPC_CIVIL:
        raise HTTPException(status_code=400, detail="dados_invalidos")
    fam = {"own_income": max(body.own_income, 0), "own_civil": body.own_civil,
           "members": [{"name": m.name.strip()[:80], "relation": m.relation, "civil": m.civil, "income": max(m.income, 0), "min_benefit": m.min_benefit} for m in body.members],
           "updated_at": now_utc()}
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"bpc_family": fam}})
    return await _bpc_calc(fam)


# ---------------------------------------------------------------- Estúdio IA (rascunhos gerados por IA, aprovados pelo admin)
STUDIO_PROMPTS = {
    "textos": ("Você é redator(a) comercial de um app que ajuda pessoas simples e idosas a pedir benefícios do INSS. Escreva em português do Brasil, "
               "tom acolhedor, dinâmico e comercial, frases curtas. Nunca prometa aprovação. Responda SOMENTE JSON: "
               '{"welcome_title": "até 40 caracteres", "welcome_text": "até 90 caracteres", "help_message": "até 160 caracteres", "resumo": "o que mudou"}'),
    "perguntas": ("Você é especialista em direito previdenciário (INSS: auxílio-doença, auxílio-acidente, BPC/LOAS, pensão por morte). "
                  "Gere ORIENTAÇÕES para a IA que faz a triagem por perguntas de Sim/Não: novas perguntas importantes, ordem, regras de decisão por benefício "
                  "e cuidados (carência, qualidade de segurado, renda per capita do BPC, dependentes na pensão). Responda SOMENTE JSON: "
                  '{"orientacoes": "texto em tópicos, até 1500 caracteres", "perguntas_sugeridas": ["..."], "resumo": "o que mudou"}'),
    "melhoria": ("Você é product manager de um app Expo/React Native + FastAPI chamado Aposentei! O admin descreve uma melhoria. "
                 "Gere a especificação e um PROMPT pronto para colar no agente de desenvolvimento (Emergent) aplicar a mudança. Responda SOMENTE JSON: "
                 '{"titulo": "...", "especificacao": "o que fazer, telas afetadas, regras, critérios de aceite", '
                 '"prompt": "prompt completo e objetivo em português para o agente de desenvolvimento", '
                 '"como_aplicar": ["passo 1: copie o prompt", "passo 2: cole no chat do Emergent", "..."], "riscos": "cuidados"}'),
}


class StudioIn(BaseModel):
    kind: str
    instruction: str = Field(min_length=3, max_length=2000)


@api.post("/admin/ai-studio/generate")
async def studio_generate(body: StudioIn, admin=Depends(require_admin)):
    if body.kind not in STUDIO_PROMPTS:
        raise HTTPException(status_code=400, detail="tipo_invalido")
    cfg = await _get_config()
    ctx = {"textos": f"Textos atuais: {json.dumps({k: cfg.get(k) for k in ('welcome_title', 'welcome_text', 'help_message')}, ensure_ascii=False)}",
           "perguntas": f"Orientações atuais: {cfg.get('quiz_guidance') or '(nenhuma)'}",
           "melhoria": "Funcionalidades atuais: triagem por IA, planos (guiado 12x / jurídico 12x), documentos, assinatura, reunião com advogado, financeiro Asaas, desconto PrevSempre, atendimento IA, leads Meta, painel admin."}[body.kind]
    try:
        out = _parse_json(await _llm_send(STUDIO_PROMPTS[body.kind], f"{ctx}\n\nPedido do administrador: {body.instruction}"))
    except Exception as e:
        logger.error("studio: %s", e)
        raise HTTPException(status_code=500, detail="ai_failed")
    if not isinstance(out, dict) or not out:
        raise HTTPException(status_code=500, detail="ai_failed")
    doc = {"draft_id": f"drf_{uuid.uuid4().hex[:10]}", "kind": body.kind, "instruction": body.instruction, "output": out,
           "status": "rascunho", "by": admin["email"], "created_at": now_utc()}
    await db.ai_drafts.insert_one(dict(doc))
    return doc


@api.get("/admin/ai-studio/drafts")
async def studio_drafts(admin=Depends(require_admin)):
    return await db.ai_drafts.find({}, {"_id": 0}).sort("created_at", DESCENDING).to_list(50)


@api.post("/admin/ai-studio/drafts/{draft_id}/{action}")
async def studio_action(draft_id: str, action: str, admin=Depends(require_admin)):
    if action not in ("publicar", "descartar"):
        raise HTTPException(status_code=400, detail="acao_invalida")
    d = await db.ai_drafts.find_one({"draft_id": draft_id}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="not_found")
    if d["status"] != "rascunho":
        raise HTTPException(status_code=409, detail="ja_finalizado")
    if action == "publicar":
        o = d["output"]
        if d["kind"] == "textos":
            upd = {k: str(o[k])[:300] for k in ("welcome_title", "welcome_text", "help_message") if o.get(k)}
        elif d["kind"] == "perguntas":
            sug = "\n".join(f"- {q}" for q in (o.get("perguntas_sugeridas") or [])[:15])
            upd = {"quiz_guidance": (str(o.get("orientacoes") or "") + (f"\nPerguntas sugeridas:\n{sug}" if sug else ""))[:3000]}
        else:
            upd = {}
        if upd:
            await db.app_settings.update_one({"key": "config"}, {"$set": {"key": "config", **upd}}, upsert=True)
    status = ("publicado" if d["kind"] != "melhoria" else "aprovado") if action == "publicar" else "descartado"
    await db.ai_drafts.update_one({"draft_id": draft_id}, {"$set": {"status": status, "decided_by": admin["email"], "decided_at": now_utc()}})
    return {"ok": True, "status": status}


# ---------------------------------------------------------------- Acessibilidade: explicar de outro jeito
class ExplainIn(BaseModel):
    text: str = Field(min_length=2, max_length=600)
    mode: str = "simples"  # simples | exemplo


@api.post("/ai/explain")
async def ai_explain(body: ExplainIn, user=Depends(get_user)):
    how = ("Reescreva com palavras ainda mais simples, como se falasse com uma pessoa idosa que lê pouco. Explique as palavras difíceis."
           if body.mode != "exemplo" else "Dê UM exemplo curto do dia a dia (com uma pessoa fictícia, ex.: 'Dona Maria...') que ajude a entender a pergunta.")
    try:
        out = await _llm_send("Você ajuda pessoas simples a entenderem perguntas sobre benefícios do INSS. Responda em português do Brasil, no máximo 3 frases curtas, sem markdown. Não responda a pergunta pela pessoa.",
                              f"Pergunta: \"{body.text}\"\n{how}")
    except Exception as e:
        logger.error("explain: %s", e)
        raise HTTPException(status_code=500, detail="ai_failed")
    return {"texto": out.strip().replace("**", "")}


# ---------------------------------------------------------------- Financeiro da equipe (por cliente + inadimplência)
PAID_STATUS = ("RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH")


@api.get("/admin/finance")
async def admin_finance(admin=Depends(require_admin)):
    today = datetime.now(TZ).date().isoformat()
    rows, alerts = [], []
    tot = {"total": 0.0, "paid": 0.0, "open": 0.0, "overdue": 0.0}
    async for b in db.billings.find({"payments.0": {"$exists": True}}, {"_id": 0}):
        u = await db.users.find_one({"user_id": b["user_id"]}, {"_id": 0, "name": 1, "email": 1, "whatsapp": 1, "phone": 1}) or {}
        r = {"user_id": b["user_id"], "name": u.get("name"), "email": u.get("email"), "whatsapp": u.get("whatsapp") or u.get("phone"),
             "mode": b.get("mode"), "plan": b.get("plan"), "total": 0.0, "paid": 0.0, "open": 0.0, "overdue": 0.0, "overdue_count": 0, "next_due": None, "count": len(b["payments"])}
        for p in b["payments"]:
            v = float(p.get("value") or 0)
            r["total"] += v
            if p.get("status") in PAID_STATUS:
                r["paid"] += v
            elif p.get("status") == "OVERDUE" or (p.get("due_date") or "9999") < today:
                r["overdue"] += v; r["overdue_count"] += 1
                alerts.append({"user_id": b["user_id"], "name": u.get("name"), "whatsapp": r["whatsapp"], "value": v, "due_date": p.get("due_date"),
                               "description": p.get("description"), "days_late": (datetime.fromisoformat(today) - datetime.fromisoformat(p["due_date"])).days if p.get("due_date") else None})
            else:
                r["open"] += v
                r["next_due"] = min(filter(None, [r["next_due"], p.get("due_date")]), default=None)
        for k in tot:
            tot[k] += r[k]
        r = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}
        r["status"] = "inadimplente" if r["overdue_count"] else ("quitado" if r["paid"] >= r["total"] else "em_dia")
        rows.append(r)
    rows.sort(key=lambda x: (-x["overdue"], -(x["open"])))
    alerts.sort(key=lambda x: -(x["days_late"] or 0))
    return {"totals": {k: round(v, 2) for k, v in tot.items()}, "clients": rows, "alerts": alerts, "delinquent_count": sum(1 for r in rows if r["overdue_count"])}

# ---------------------------------------------------------------- App config (editable by admin)
DEFAULT_CONFIG = {
    "price_self": 2500,
    "price_lawyer": 6000,
    "price_upgrade": 3000,
    "installments": 12,
    "debit_discount_pct": 10,
    "card_discount_pct": 10,
    "card_max_installments": 3,
    "card_interest_pct": 2.99,  # juros ao mês repassados no cartão parcelado (2x ou 3x)
    "price_cnis_support": 100,
    "plans_closed": True,  # dossiê v6: a plataforma não vende planos nem cobra % dos atrasados
    "oab_floor_by_uf": {},  # piso por UF da Tabela de Honorários da Seccional OAB (ex.: {"RJ": 500}); vazio = mínimo da plataforma
    "min_price_lawyer": 150,  # valor mínimo da reunião definido pelo advogado (pago direto a ele)
    "min_price_doctor": 250,  # valor mínimo da consulta definido pelo médico (pago direto a ele)
    "system_phone": "",  # telefone fixo do sistema (atendido pelo chatbot); vazio = só o chat do app
    "price_guia_support": 50,  # equipe gera a guia do INSS (GPS) e envia pelo app
    "price_ppp_analysis": 300,  # análise do PPP com parecer
    "retro_pct": 20,
    "retro_pct_self": 10,  # Equipe de Suporte Administrativo: % sobre o valor retroativo recebido (vale para todos os clientes do plano)
    "referral_bonus": 100,  # (legado)
    "referral_discount_pct": 20,  # Indicação Premiada: % de desconto do amigo na 1ª compra de créditos (CNIS/PPP); quem indica ganha 1 crédito
     # Apoio Jurídico: % sobre o valor retroativo (INSS ou Justiça)
    "play_store_url": "",
    "app_store_url": "",
    "company_cnpj": "29.242.165/0001-51",
    "company_rep_name": "Alex Albuquerque Jorge Melem",
    "company_rep_cpf": "003.670.292-78",
    "price_maternity": 1621,  # 1 salário mínimo (2026)
    "maternity_installments": 1,
    "price_ad_self": 1621,  # auxílio-doença: Equipe de Suporte Administrativo = 1 salário mínimo, parcela única
    "price_ad_lawyer": 3242,  # auxílio-doença: Apoio Jurídico = 2 salários mínimos
    "ad_lawyer_installments": 2,
    "welcome_title": "Falar com o atendente",
    "welcome_text": "Toque, fale o que está acontecendo e nós te ajudamos",
    "support_phone": "",
    "notify_email": "",
    "nf_enabled": False,  # Nota Fiscal (NFS-e pelo Asaas): ligar quando o cadastro fiscal estiver pronto no Asaas
    "nf_service_code": "",
    "nf_service_name": "",
    "nf_iss_pct": 0,
    "ai_provider": "claude",
    "office_name": "",
    "office_lawyer_name": "",
    "office_oab": "",
    "office_address": "",
    "crm_webhook_url": "",
    "attendant_webhook_url": "",
    "webhook_secret": "",
    "drive_folder_id": "",
    "process_video_url": "",
    "quiz_guidance": "",
    "help_message": "Use a análise, o guia do Meu INSS e a conferência do CNIS e do PPP. Dúvidas sobre o app? Fale com o suporte.",
    "govbr_steps": [
        {"title": "Faça a análise grátis no Aposentei!", "text": "Responda Sim ou Não. Em 2 minutos o app mostra qual benefício você pode pedir e quais documentos vai precisar."},
        {"title": "Baixe o app Meu INSS", "text": "Procure 'Meu INSS' na loja do seu celular (Play Store ou App Store) e instale. É grátis. Também dá para usar pelo site meu.inss.gov.br."},
        {"title": "Entre com a conta gov.br", "text": "Toque em 'Entrar com gov.br', digite o seu CPF e a senha. Não tem conta? Toque em 'Criar conta gov.br' e use a validação pelo rosto (selfie)."},
        {"title": "Deixe a conta Prata ou Ouro", "text": "Para pedir benefícios a conta precisa ser Prata ou Ouro. No app gov.br, faça a validação facial ou entre pelo seu banco."},
        {"title": "Emita o seu CNIS", "text": "No Meu INSS, toque em 'Extrato de Contribuição (CNIS)' e baixe o PDF. Se você trabalhou com carteira assinada ou contribuiu, o CNIS é obrigatório na análise."},
        {"title": "Tem tempo especial? Peça o PPP", "text": "Se trabalhou exposto a ruído, calor, produtos químicos ou risco, peça o PPP ao RH de cada empresa. A partir de 2023 ele também aparece no Meu INSS."},
        {"title": "Confira CNIS e PPP com a IA", "text": "Envie os arquivos (foto ou PDF) no Aposentei!. A Conferência por IA mostra cada requisito, o que pode dar problema e como corrigir antes de pedir."},
        {"title": "Faça o pedido no Meu INSS", "text": "Toque em 'Pedir benefício', procure o nome do benefício indicado e anexe os documentos que você já separou no app."},
        {"title": "Acompanhe e responda exigências", "text": "Em 'Consultar pedidos' você vê o andamento. Se o INSS pedir documentos (exigência), envie dentro do prazo."},
    ],
}


async def _get_config() -> dict:
    c = await db.app_settings.find_one({"key": "config"}, {"_id": 0, "key": 0}) or {}
    return {**DEFAULT_CONFIG, **c}


PRIVATE_CONFIG_KEYS = ("company_rep_cpf", "crm_webhook_url", "attendant_webhook_url", "webhook_secret", "notify_email", "drive_folder_id", "quiz_guidance")


_PAGE_CSS = ("a{overflow-wrap:anywhere}body{margin:0;font-family:Arial,Helvetica,sans-serif;color:#1f2937;background:#f8fafc;line-height:1.6;font-size:18px}"
             ".w{max-width:760px;margin:0 auto;padding:24px}h1{color:#0b5394;font-size:32px;margin:8px 0}h2{color:#0b5394;font-size:22px;margin-top:28px}"
             ".card{background:#fff;border-radius:16px;padding:20px;margin:16px 0;box-shadow:0 2px 8px rgba(0,0,0,.06)}"
             ".btn{display:block;text-align:center;padding:18px;border-radius:14px;font-weight:700;font-size:20px;text-decoration:none;margin:12px 0}"
             ".p{background:#0b5394;color:#fff}.s{background:#fff;color:#0b5394;border:2px solid #0b5394}.muted{color:#6b7280;font-size:15px}"
             "li{margin:8px 0}.hero{background:#0b5394;color:#fff;padding:32px 24px;border-radius:0 0 28px 28px}.hero h1{color:#fff}")


GTM_TAG = ("<script async src=\"https://www.googletagmanager.com/gtm.js?id=GTM-PC5PPXT9\"></script>"
           "<script>window.dataLayer = window.dataLayer || [];function gtag(){dataLayer.push(arguments);}gtag('js', new Date());</script>")


def _page(title: str, body: str):
    from fastapi.responses import HTMLResponse
    return HTMLResponse(f"<!doctype html><html lang='pt-BR'><head>{GTM_TAG}<meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
                        f"<title>{_esc(title)}</title><link rel='icon' type='image/png' href='/api/logo.png'><style>{_PAGE_CSS}</style>{FIREBASE_TAG}</head>"
                        f"<body><div style='background:#1F5FD6;padding:14px 24px'>{_logo_html(True)}</div>{body}</body></html>")


@api.get("/isencao")
async def disclaimer_page(req: Request):
    """Termo jurídico autônomo de isenção de vínculo governamental e limitação de responsabilidade (link próprio, app e site)."""
    cfg = await _get_config()
    emp, cnpj = _empresa(cfg), cfg.get("company_cnpj") or "29.242.165/0001-51"
    contato = cfg.get("notify_email") or "contato pelo app (Perfil > Preciso de ajuda)"
    base = _public_base(req)
    return _page("Termo de Isenção de Vínculo Governamental — Aposentei!", f"""<div class='w'><h1>Termo de Isenção de Vínculo Governamental e Limitação de Responsabilidade</h1>
<p class='muted'>Última atualização: {datetime.now(TZ).strftime('%m/%Y')}</p>
<div class='card'><p><b>{_esc(emp)}</b>, inscrita no CNPJ sob o nº {_esc(cnpj)}, mantenedora do aplicativo e do site <b>Aposentei!</b> (“EMPRESA”), apresenta este Termo, que integra os <a href='{base}/api/termos'>Termos de Uso</a> e a <a href='{base}/api/privacidade'>Política de Privacidade</a>. Ao usar o app ou o site, o usuário declara ter lido, compreendido e aceitado este Termo.</p></div>

<h2>Cláusula 1ª — Natureza privada e ausência de vínculo com o governo</h2>
<p>1.1. A EMPRESA é pessoa jurídica de direito <b>privado</b>, constituída como empresa de <b>tecnologia da informação e licenciamento de software (SaaS)</b>. Ela fornece um software de autoatendimento (simulação matemática, conferência formal de documentos por IA e guias), um diretório informativo passivo de profissionais cadastrados e um software de gestão privada para advogados e médicos.</p>
<p>1.2. A EMPRESA <b>não é órgão público</b>, não representa, não integra, não é credenciada, conveniada, autorizada nem patrocinada pelo Instituto Nacional do Seguro Social (INSS), pelo Ministério da Previdência Social, pela plataforma gov.br, pelo Governo Federal ou por qualquer outro ente ou entidade da Administração Pública, direta ou indireta.</p>
<p>1.3. Os nomes “INSS”, “Meu INSS” e “gov.br” são citados apenas para identificar os órgãos e canais oficiais em que os pedidos são feitos, sem qualquer indicação de parceria, aprovação ou relação institucional.</p>
<p>1.4. Todos os serviços oferecidos pelo INSS podem ser solicitados <b>gratuitamente</b> pelo próprio cidadão nos canais oficiais: <a href='https://www.gov.br/inss/pt-br' rel='noopener'>www.gov.br/inss</a>, <a href='https://meu.inss.gov.br' rel='noopener'>meu.inss.gov.br</a> ou telefone 135. O uso do software da EMPRESA é facultativo e se refere unicamente às funcionalidades tecnológicas contratadas.</p>

<h2>Cláusula 2ª — Do objeto: licença de uso de software, sem garantia de resultado</h2>
<p>2.1. O serviço é <b>obrigação de meio</b>, e não de resultado. A EMPRESA não concede, não analisa com caráter decisório e não garante a concessão de qualquer benefício, o seu valor, a data de início ou o prazo de análise, que dependem exclusivamente do INSS ou, se for o caso, do Poder Judiciário.</p>
<p>2.2. As análises prévias, simulações, triagens e respostas geradas por inteligência artificial têm caráter meramente informativo e orientativo, não constituindo parecer jurídico, decisão administrativa ou promessa de direito.</p>
<p>2.3. A EMPRESA não presta advocacia, consultoria jurídica, atendimento médico nem serviço de despachante, e não indica nem recomenda profissionais. Advogados (OAB) e médicos (CRM) são profissionais independentes cadastrados na plataforma; o usuário escolhe livremente e contrata diretamente com eles, que respondem pelos próprios atos nos termos da Lei 8.906/1994 e das normas do Conselho Federal de Medicina. A procuração, quando houver, é firmada diretamente entre o usuário e o advogado.</p>
<p>2.4. O pedido automatizado no Meu INSS é serviço tecnológico opcional, sem análise jurídica, executado pelo software ou, quando a automação não concluir, pela equipe de suporte técnico, nas condições do termo específico.</p>

<h2>Cláusula 3ª — Isenção quanto aos sistemas e sites do governo</h2>
<p>3.1. A EMPRESA <b>não se responsabiliza</b> por falhas, instabilidades, indisponibilidades, lentidão, erros de processamento, perda de dados, alterações de regras, de layout ou de procedimentos, exigências, indeferimentos, atrasos, greves ou quaisquer outros eventos ocorridos nos sistemas, sites, aplicativos, agências ou atendimentos do INSS, do Meu INSS, do gov.br, do CNIS, da Receita Federal, da Justiça ou de qualquer outro órgão público.</p>
<p>3.2. Prazos e resultados que dependam de atos de órgãos públicos não podem ser imputados à EMPRESA, por se tratarem de fato de terceiro e de caso fortuito ou força maior (art. 393 do Código Civil e art. 14, § 3º, II, do Código de Defesa do Consumidor).</p>
<p>3.3. O conteúdo exibido de fontes oficiais é reproduzido para fins informativos; em caso de divergência, prevalece sempre a informação publicada pelo órgão oficial.</p>

<h2>Cláusula 4ª — Profissionais independentes, fornecedores e informações do usuário</h2>
<p>4.1. Médicos e advogados cadastrados não são empregados, sócios nem conveniados da EMPRESA; atuam com autonomia técnica e respondem pessoalmente pelos atos privativos de suas profissões e pelos valores que cobram, nos termos das respectivas leis e códigos de ética.</p>
<p>4.2. A EMPRESA não responde por prejuízos decorrentes de informações incompletas, inexatas ou falsas, de documentos não enviados ou enviados fora do prazo, de dados de acesso incorretos, ou do descumprimento, pelo usuário, de exigências e orientações recebidas (culpa exclusiva do consumidor — art. 14, § 3º, II, do CDC).</p>
<p>4.3. Quanto aos atos de seus colaboradores, a responsabilidade da EMPRESA fica limitada, na <b>máxima extensão permitida pela legislação</b>, aos danos diretos comprovadamente causados por falha do software, excluídos lucros cessantes, valores de benefício não concedido e danos indiretos, e limitada ao valor efetivamente pago pelo usuário pela funcionalidade específica em que ocorreu a falha.</p>
<p>4.4. Nada neste Termo afasta direitos que a lei considera irrenunciáveis, em especial os previstos no Código de Defesa do Consumidor (arts. 25 e 51, I). Caso alguma cláusula seja considerada inválida, as demais permanecem válidas.</p>

<h2>Cláusula 5ª — Disposições finais</h2>
<p>5.1. Este Termo pode ser atualizado a qualquer momento; a versão vigente estará sempre disponível em <a href='{base}/api/isencao'>{base}/api/isencao</a>, no app (Perfil e “Ver fontes oficiais”) e no site.</p>
<p>5.2. Dúvidas: {_esc(contato)}. Fica eleito o foro do domicílio do consumidor, nos termos do CDC.</p>
<p class='muted'><a href='{base}/api/termos'>Termos de Uso</a> · <a href='{base}/api/privacidade'>Política de Privacidade</a> · <a href='{base}/api/conheca'>Conheça o Aposentei!</a></p></div>""")



@api.get("/termos")
async def terms_page(req: Request):
    """Termos de Uso públicos — link usado no app, no cadastro e nas lojas."""
    cfg = await _get_config()
    emp, cnpj = _empresa(cfg), cfg.get("company_cnpj") or "29.242.165/0001-51"
    contato = cfg.get("notify_email") or "contato pelo app (Perfil > Preciso de ajuda)"
    base = _public_base(req)
    return _page("Termos de Uso — Aposentei!", f"""<div class='w'><h1>Termos de Uso</h1>
<p class='muted'>Última atualização: {datetime.now(TZ).strftime('%m/%Y')}</p>
<div class='card'><p>Estes termos regem o uso do app <b>Aposentei!</b>, mantido por <b>{_esc(emp)}</b>, empresa de tecnologia da informação e licenciamento de software (SaaS), CNPJ {_esc(cnpj)} (“nós”). Ao criar a conta, você declara que leu e concorda com estes termos e com a <a href='{base}/api/privacidade'>Política de Privacidade</a>.</p>
<p><b>Aceite tácito:</b> o simples uso do aplicativo — inclusive navegar, fazer a triagem, enviar documentos ou conversar com o atendente virtual — é entendido como aceite tácito e integral destes Termos de Uso. Se você não concordar, não utilize o app.</p></div>
<div class='card'><p><b>Cláusulas essenciais (versão 2026-11-v7)</b></p>
<p><b>1. Natureza tecnológica:</b> o app é um software de simulação matemática e de conferência formal automatizada por IA. Não presta advocacia, consultoria jurídica, atendimento médico ou serviço de despachante.</p>
<p><b>2. Guia grátis e cofre volátil:</b> você recebe grátis o guia para baixar o seu CNIS. Se contratar o suporte técnico de extração, a sua senha gov.br fica só na memória do sistema, criptografada (AES-256-GCM), e é destruída quando o CNIS é anexado ou em no máximo 2 dias úteis. Ela não é gravada em banco de dados, backups ou registros. Você se compromete a trocar a senha gov.br logo depois.</p>
<p><b>3. Conferência formal por IA:</b> com créditos pré-pagos, a IA confere cada requisito objetivo da lei (Cumprido ou Não Cumprido) e mostra só o efeito matemático na simulação, sem caráter de parecer jurídico.</p>
<p><b>4. Profissionais:</b> a relação jurídica e financeira com advogados e médicos é direta entre você e o profissional, que responde pelo próprio trabalho perante a OAB ou o CRM.</p>
<p><b>5. Exclusão imediata (LGPD):</b> os dados são usados só para o que você pediu. Em Perfil &gt; “Excluir Meus Dados Agora” você apaga, na hora e de forma definitiva, a sua conta, documentos, análises e cálculos (art. 18, VI, da LGPD).</p>
<p><b>6. Pedido automatizado no Meu INSS (opcional):</b> se você contratar, o software faz o pedido com os dados do app, sem análise jurídica. O pedido pode ser concluído pela automação (IA) ou, quando ela não conseguir, pela equipe de suporte técnico. Valor: 1x de R$ 1.500,00 ou até 10 parcelas no boleto ou cartão (com os juros do parcelamento por conta do cliente), ou 10 parcelas de R$ 200,00 somente após a concessão. Nesse serviço, a sua senha do Meu INSS fica criptografada (AES-256-GCM) até a concessão e a quitação dos boletos, e então é apagada.</p>
<p><b>7. Dados gov.br para emitir o CNIS:</b> ao informar seus dados gov.br para a emissão do CNIS, você aceita o termo específico exibido na tela (senha só na memória, por até 2 dias úteis, destruída quando o CNIS é anexado).</p>
<p><b>8. Contratação eletrônica e título executivo:</b> você declara ciência e anuência com a contratação eletrônica; os aceites com data, hora, IP (e foto, quando pedida) valem como assinatura (MP 2.200-2/2001 e Lei 14.063/2020) e os instrumentos de contratação constituem título executivo extrajudicial (art. 784, III e § 4º, do CPC), podendo gerar execução em caso de inadimplemento.</p>
<p class='muted'>O seu aceite fica registrado com data, hora (UTC) e endereço IP.</p></div>
<h2>1. O que o app faz</h2><p>O Aposentei! é um software que ajuda você a organizar documentos, simular matematicamente os requisitos e se orientar sobre o pedido no INSS (auxílio-doença, auxílio-acidente, BPC/LOAS, pensão por morte, salário-maternidade e aposentadorias), com ferramentas de software: análise grátis, guia do pedido, Conferência do CNIS/PPP por IA (créditos). O pedido é feito por você, pelo profissional que você escolher ou, se você contratar, pelo pedido automatizado (cláusula essencial 6).</p>
<div class='card'><p><b>O Aposentei! não é um app do governo</b> e não tem ligação com o INSS, o Meu INSS ou o gov.br. A decisão sobre o benefício é sempre do INSS; não garantimos a concessão nem prazos. Veja o <a href='{base}/api/isencao'>Termo de Isenção de Vínculo Governamental e Limitação de Responsabilidade</a>.</p></div>
<h2>2. Quem pode usar</h2><p>Maiores de 18 anos, ou o responsável legal em nome de menor ou dependente. Você deve informar dados verdadeiros e enviar documentos autênticos; informações falsas podem causar o indeferimento do pedido e responsabilidade legal.</p>
<h2>3. Sua conta</h2><p>Você é responsável por guardar sua senha e pelo uso da sua conta. Se esquecer a senha, use “Esqueci minha senha” na tela de entrada: enviamos um código de 6 números para o seu e-mail, válido por 15 minutos. Se informar a senha do gov.br para o suporte de extração do CNIS, ela segue a regra do cofre volátil (cláusula essencial 2).</p>
<h2>4. Inteligência artificial</h2><p>A triagem, o atendente virtual e a análise de documentos usam inteligência artificial de outras empresas. As respostas da IA são simulações matemáticas e informações sobre o uso do app, podem conter erros e não são parecer jurídico nem médico; para orientação sobre o seu caso, contrate um profissional.</p>
<h2>5. Escritórios</h2><p>Escritórios, empresas e contadores usam o Aposentei! como software, com o próprio acesso. O app não indica profissional nem intermedeia contratação.</p>
<h2>6. Preços e pagamentos</h2><ul>
<li>O valor dos créditos da Conferência por IA e o valor de cada profissional aparecem no app <b>antes</b> de você pagar.</li>
<li>A plataforma não vende planos e não cobra percentual sobre os valores atrasados. Você paga só os créditos da Conferência por IA que usar, ou o profissional que contratar, direto a ele pelo app.</li>
<li>Os pagamentos (PIX, boleto ou cartão) são processados pelo Asaas, que também emite a nota fiscal do serviço. Atrasos podem gerar multa e juros conforme o contrato.</li>
<li>Você pode desistir em até 7 dias após a contratação (art. 49 do Código de Defesa do Consumidor), com devolução integral do que pagou.</li></ul>
<h2>6-A. Consulta médica</h2><ul>
<li>O laudo médico é emitido pelo médico que acompanha você; o app só guarda e organiza o documento que você enviar.</li>
<li>Ao se cadastrar na plataforma, cada médico declara e concorda em respeitar as previsões legais da telemedicina, conforme a <b>Resolução CFM nº 2.314/2022</b> do Conselho Federal de Medicina, a Lei nº 14.510/2022 e o Código de Ética Médica.</li>
<li>A consulta é paga antes do agendamento. Você pode trocar o horário ou cancelar até <b>2 dias úteis antes</b> da consulta, escolhendo marcar outro dia ou receber o valor de volta. Depois desse prazo, ou se a consulta já foi realizada, não há devolução.</li>
<li>Se o médico ou a nossa equipe cancelar, você escolhe outro horário ou recebe o valor de volta. Consultas não pagas em 3 dias são canceladas automaticamente.</li></ul>
<h2>6-B. Contratação eletrônica</h2><p>Você declara ciência e anuência com a contratação eletrônica: o aceite no app, com data, hora, endereço IP e foto de identificação, tem a mesma validade da assinatura (MP 2.200-2/2001, Lei 14.063/2020). O documento assinado eletronicamente é título executivo extrajudicial (art. 784, III e § 4º, do Código de Processo Civil) e, em caso de falta de pagamento, poderá ser cobrado por execução.</p>
<h2>7. Uso proibido</h2><p>É proibido usar o app para fraudes, enviar documentos de terceiros sem autorização, ofender a equipe ou advogados, ou tentar acessar dados de outras pessoas. Podemos suspender contas que descumprirem estes termos.</p>
<h2>8. Cancelamento e exclusão</h2><p>Você pode excluir sua conta a qualquer momento em Perfil &gt; Excluir minha conta ou <a href='{base}/api/excluir-conta'>pela internet</a>. Valores de serviços já prestados continuam devidos conforme o contrato.</p>
<h2>9. Responsabilidade</h2><p>Não respondemos por decisões do INSS, instabilidade dos sistemas do governo, nem por informações ou documentos incorretos enviados por você.</p>
<h2>10. Alterações e foro</h2><p>Podemos atualizar estes termos e avisaremos no app; continuar usando o app após a atualização é entendido como aceite tácito da nova versão. Vale a lei brasileira; fica eleito o foro do domicílio do consumidor.</p>
<h2>11. Contato</h2><p>{_esc(emp)} — CNPJ {_esc(cnpj)}<br>Contato: {_esc(contato)}</p>
<p class='muted'><a href='{base}/api/privacidade'>Política de Privacidade</a> · <a href='{base}/api/conheca'>Conheça o Aposentei!</a></p></div>""")



PRO_TERMS_VERSION = "2026-11-v7"
CONSENT_TEXT = (
    "TERMO DE CONSENTIMENTO — CONTRATAÇÃO DIRETA DE PROFISSIONAL. "
    "1) Declaro que sei que o Aposentei! é apenas uma plataforma de software (tecnologia). Ele não presta serviços de advocacia nem de medicina, "
    "não indica nem garante o trabalho de nenhum profissional e não participa dos honorários. "
    "2) O advogado ou médico que eu escolher é profissional independente, responde pelo próprio trabalho perante a OAB ou o CRM, e o contrato é feito diretamente entre mim e ele. "
    "3) Os valores são definidos pelo profissional e pagos por mim pelo app ao profissional (a chamada de vídeo é um adicional pré-pago por boleto ou PIX; o atendimento padrão é por chat e documentos). A procuração, quando houver, é firmada diretamente entre mim e o advogado. "
    "4) Autorizo o compartilhamento do meu nome, telefone e e-mail somente com o profissional que aceitar o meu pedido. "
    "5) Declaro ciência e anuência com a contratação eletrônica: este aceite, com data, hora e endereço IP, vale como assinatura (MP 2.200-2/2001 e Lei 14.063/2020). "
    "O documento assinado eletronicamente é título executivo extrajudicial (art. 784, III e § 4º, do CPC) e, em caso de falta de pagamento, poderá gerar execução.")
PRO_TERMS = {
    "lawyer": ("TERMO DE USO DA PLATAFORMA — ADVOGADO(A). 1) O Aposentei! fornece apenas software: diretório, mural de pedidos, chat, agenda, cobrança pelo Asaas e ferramentas de IA. "
               "Não há vínculo de emprego, sociedade ou convênio. 2) Atuo com independência técnica, conforme o Estatuto da Advocacia (Lei 8.906/1994), o Código de Ética e Disciplina da OAB "
               "e o Provimento 205/2021 do CFOAB (publicidade), sem captação indevida de clientela. 3) Defino livremente os meus honorários, com trava mínima no piso da Tabela de Honorários da Seccional OAB da minha inscrição, e recebo do cliente pelo app; "
               "a plataforma não recebe percentual dos honorários. 4) Pago à plataforma apenas o uso do software, em unidades de computação (UCs) apuradas dinamicamente por atendimento (complexidade, tempo, utilização e tratamento de dados): de 20% a 35% do valor nas consultas pontuais e de 40% a 70% nos ciclos completos, com desconto final regressivo. Autorizo o débito e a compensação do saldo líquido de UCs no ato da liquidação dos boletos/PIX emitidos pela plataforma (split fixo), recebendo o residual direto na minha conta Asaas; sem carteira Asaas, o pagamento entra na conta da plataforma, que me repassa o residual já abatido. Se o atendimento terminar sem cobrança ao cliente, a plataforma emite boleto/PIX contra o meu CPF/CNPJ pelo saldo de UCs utilizado. 4-A) Posso usar a agenda privada para atender clientes de fora da plataforma: informo os dados do cliente, o app emite a cobrança e o link único da sessão é liberado após o pagamento. "
               "5) Trato os dados dos clientes conforme a LGPD e o sigilo profissional. 6) Só apareço no diretório e no mural depois da aprovação do meu cadastro pela equipe (conferência da OAB). "
               "7) Declaro ciência e anuência com a contratação eletrônica; este aceite, com data, hora e IP, vale como assinatura e é título executivo extrajudicial (art. 784, III e § 4º, do CPC), podendo gerar execução em caso de inadimplemento. "
               "8) A procuração é firmada diretamente entre mim e o cliente; o app só gera o documento (com a minha logo) e confere a assinatura gov.br do cliente."),
    "doctor": ("TERMO DE USO DA PLATAFORMA — MÉDICO(A). 1) O Aposentei! fornece apenas software: diretório, mural de pedidos, chat, agenda, teleconsulta, cobrança pelo Asaas e ferramentas de IA. "
               "Não há vínculo de emprego, sociedade ou convênio. 2) Atuo com autonomia, conforme o Código de Ética Médica, a Resolução CFM 2.314/2022 (telemedicina) e a Lei 14.510/2022; "
               "o laudo é emitido só se eu avaliar que é o caso. 3) Defino o meu valor (respeitado o mínimo da plataforma) e recebo direto do paciente pelo app; a plataforma não recebe percentual. "
               "4) Pago à plataforma apenas o uso do software, em unidades de computação (UCs) apuradas dinamicamente por atendimento (complexidade, tempo, utilização e tratamento de dados): de 20% a 35% do valor nas consultas pontuais e de 40% a 70% nos ciclos completos, com desconto final regressivo. Autorizo o débito e a compensação do saldo líquido de UCs no ato da liquidação dos boletos/PIX emitidos pela plataforma (split fixo), recebendo o residual direto na minha conta Asaas; sem carteira Asaas, o pagamento entra na conta da plataforma, que me repassa o residual já abatido. Se o atendimento terminar sem cobrança ao cliente, a plataforma emite boleto/PIX contra o meu CPF/CNPJ pelo saldo de UCs utilizado. 4-A) Posso usar a agenda privada para atender clientes de fora da plataforma: informo os dados do cliente, o app emite a cobrança e o link único da sessão é liberado após o pagamento. 5) Trato os dados de saúde conforme a LGPD e o sigilo médico. "
               "6) Só apareço no diretório e no mural depois da aprovação do meu cadastro pela equipe (conferência do CRM). "
               "7) Declaro ciência e anuência com a contratação eletrônica; este aceite, com data, hora e IP, vale como assinatura e é título executivo extrajudicial (art. 784, III e § 4º, do CPC), podendo gerar execução em caso de inadimplemento."),
}


@api.get("/dossie/{token}/auditoria_etapas.docx")
async def dossie_auditoria(token: str):
    """Relatório do Prompt A (inventário classificado) para a equipe jurídica baixar com o código secreto."""
    from fastapi.responses import FileResponse
    f = ROOT_DIR / "docs" / "auditoria_etapas.docx"
    if not os.environ.get("DOSSIE_LINK_TOKEN") or not pysecrets.compare_digest(token, os.environ["DOSSIE_LINK_TOKEN"]) or not f.is_file():
        raise HTTPException(status_code=404, detail="not_found")
    return FileResponse(f, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", filename="Auditoria_Prompt_A_Aposentei.docx")


@api.get("/dossie/{token}/compliance_aposentei_v7.pdf")
async def dossie_link(token: str):
    """Link direto (com código secreto) para a equipe jurídica baixar o dossiê sem login."""
    from fastapi.responses import FileResponse
    f = ROOT_DIR / "docs" / "compliance_aposentei.pdf"
    if not os.environ.get("DOSSIE_LINK_TOKEN") or not pysecrets.compare_digest(token, os.environ["DOSSIE_LINK_TOKEN"]) or not f.is_file():
        raise HTTPException(status_code=404, detail="not_found")
    return FileResponse(f, media_type="application/pdf", filename="Dossie_Compliance_Aposentei_v7.pdf")


@api.get("/admin/compliance.pdf")
async def admin_compliance_pdf(user=Depends(require_admin)):
    """Dossiê de compliance (telas, prompts e textos) gerado por scripts/compliance_pdf.py."""
    from fastapi.responses import FileResponse
    f = ROOT_DIR / "docs" / "compliance_aposentei.pdf"
    if not f.is_file():
        raise HTTPException(status_code=404, detail="dossie_nao_gerado")
    return FileResponse(f, media_type="application/pdf", filename="compliance_aposentei.pdf")


@api.get("/termo-profissional")
async def consent_page(req: Request, kind: str = ""):
    """Textos públicos: termo do advogado, termo do médico e consentimento do usuário para contratar profissional."""
    blocks = [("Termo de Consentimento do usuário (contratação de profissional)", CONSENT_TEXT)] if kind not in PRO_TERMS else []
    blocks += [(f"Termo de Uso — {'Advogado' if k == 'lawyer' else 'Médico'}", PRO_TERMS[k]) for k in PRO_TERMS if kind in ("", k)]
    return _page("Termos dos profissionais — Aposentei!", "<div class='w'><h1>Termos de contratação</h1>" + "".join(f"<div class='card'><h2>{_esc(t)}</h2><p>{_esc(x)}</p></div>" for t, x in blocks) + "</div>")


@api.get("/privacidade")
async def privacy_page(req: Request):
    """Política de Privacidade pública (LGPD) — link usado no app, no cadastro e na Play Console."""
    cfg = await _get_config()
    emp, cnpj = _empresa(cfg), cfg.get("company_cnpj") or "29.242.165/0001-51"
    contato = cfg.get("notify_email") or "contato pelo app (Perfil > Preciso de ajuda)"
    base = _public_base(req)
    return _page("Política de Privacidade — Aposentei!", f"""<div class='w'><h1>Política de Privacidade</h1>
<p class='muted'>Última atualização: {datetime.now(TZ).strftime('%m/%Y')}</p>
<div class='card'><p>Esta política explica como o app <b>Aposentei!</b>, mantido por <b>{_esc(emp)}</b>, empresa de tecnologia da informação e licenciamento de software (SaaS), CNPJ {_esc(cnpj)} (“nós”), coleta, usa, guarda e protege os seus dados pessoais, conforme a Lei Geral de Proteção de Dados (Lei 13.709/2018 – LGPD).</p></div>
<h2>1. Quais dados coletamos</h2><ul>
<li><b>Cadastro:</b> nome, e-mail, telefone, CPF, RG, data de nascimento, estado civil, profissão e endereço.</li>
<li><b>Documentos que você envia:</b> fotos ou PDF de RG/CNH, CPF, comprovante de residência, carteira de trabalho, CNIS, certidões e laudos médicos (dados de saúde — dado sensível).</li>
<li><b>Respostas da triagem</b>, mensagens, áudios que você grava para o atendente virtual e a selfie da assinatura eletrônica.</li>
<li><b>Acesso ao Meu INSS (gov.br):</b> CPF e senha, somente se você escolher informar: para emitir o CNIS, a senha fica só na memória do sistema por até 2 dias úteis; no pedido automatizado, fica criptografada até a concessão e a quitação dos boletos.</li>
<li><b>Dados de clientes de profissionais:</b> quando um advogado ou médico usa a agenda do app para atender alguém, recebemos nome, CPF, e-mail e celular informados por ele, como operadores (LGPD, art. 39).</li>
<li><b>Dados de pagamento:</b> cobranças, boletos e PIX gerados pelo Asaas. Não guardamos o número do seu cartão.</li></ul>
<h2>2. Para que usamos</h2><ul>
<li>Fazer a simulação do seu direito, a conferência formal de documentos (CNIS/PPP) e, se você contratar, o pedido automatizado no Meu INSS.</li>
<li>Gerar os documentos que você ou o seu advogado pedirem (por exemplo, a procuração entre você e o advogado).</li>
<li>Organizar os seus documentos e as análises que você pedir.</li>
<li>Avisar sobre perícias, exigências, resultados, reuniões e pagamentos (no app, por e-mail e por WhatsApp).</li>
<li>Processar os pagamentos aos profissionais e o uso do software (créditos/UCs) e cumprir obrigações legais.</li></ul>
<p>Bases legais (LGPD, arts. 7º e 11): execução do contrato, seu consentimento (dados de saúde e acesso ao Meu INSS), cumprimento de obrigação legal e exercício regular de direitos.</p>
<h2>3. Inteligência artificial de outras empresas</h2>
<div class='card'><p>Para analisar documentos, laudos, o CNIS e as suas respostas, o app envia esse conteúdo a serviços de <b>inteligência artificial de outras empresas</b> (Anthropic – Claude e OpenAI; Google – Gemini somente se a equipe conectar uma assinatura própria). O envio é feito apenas para gerar a análise do seu caso; essas empresas atuam como operadoras e não usam os seus dados para outros fins sob os nossos contratos. A análise da IA é uma simulação matemática feita por software, sem caráter de parecer jurídico.</p></div>
<h2>4. Com quem compartilhamos</h2><ul>
<li><b>INSS / Meu INSS</b>, somente se você contratar o pedido automatizado;</li>
<li><b>Escritório que você autorizar</b>, somente com o seu consentimento registrado;</li>
<li><b>Asaas</b> (pagamentos e nota fiscal), <b>Autentique</b> (assinatura eletrônica de documentos), <b>Resend</b> (envio de e-mails), <b>Google</b> (agenda das reuniões e consultas e videochamada só das reuniões com advogado e equipe; a consulta médica é por chat, texto e áudio — consultas) e os provedores de IA acima;</li>
<li><b>Provedor de WhatsApp</b> conectado pela equipe ou pelo profissional, para enviar links e lembretes de reuniões;</li>
<li><b>Google Drive da plataforma</b>: seus documentos, petições e versões assinadas ficam numa pasta só sua, aberta apenas pela equipe e pelo advogado ou médico que atende você; o acesso do profissional é retirado quando ele deixa de atender você.</li></ul>
<p>Nunca vendemos seus dados. Seus dados de acesso ao Meu INSS <b>não são disponibilizados a terceiros</b>.</p>
<h2>5. Por quanto tempo guardamos</h2>
<p>Guardamos os dados enquanto a sua conta estiver ativa e pelo tempo necessário para concluir o pedido. Depois que o pedido termina ou a conta é excluída, seguimos os prazos da lei:</p><ul>
<li><b>Contratos, procurações, cobranças e comprovantes de pagamento:</b> 5 anos (Código Civil e Código de Defesa do Consumidor), para eventual defesa em processos.</li>
<li><b>Notas fiscais e dados fiscais:</b> até 10 anos, conforme a legislação tributária.</li>
<li><b>Registros de acesso ao app (data, hora e IP):</b> 6 meses (Marco Civil da Internet, art. 15).</li>
<li><b>Documentos, laudos, respostas da triagem, mensagens, áudios e selfie:</b> apagados logo após a exclusão da conta, salvo se fizerem parte de um processo em andamento.</li>
<li><b>Login do Meu INSS (gov.br):</b> apagado ao fim do prazo de cada serviço, ou na hora em que você usa “Excluir Meus Dados Agora”.</li></ul>
<p>Você pode apagar tudo na hora em Perfil &gt; “Excluir Meus Dados Agora” (exclusão definitiva, LGPD art. 18, VI) ou pedir a exclusão <a href='{base}/api/excluir-conta'>pela internet</a>. Ao fim dos prazos acima, os dados guardados também são apagados ou anonimizados.</p>
<h2>6. Dados enviados para fora do Brasil</h2>
<p>Alguns parceiros guardam ou processam dados em servidores no exterior (principalmente Estados Unidos e União Europeia):</p><ul>
<li><b>Inteligência artificial</b> (Anthropic, Google e OpenAI): documentos, laudos e respostas enviados para gerar a análise;</li>
<li><b>Google</b> (agenda, videochamada das reuniões com advogado e equipe, e Drive da equipe): nome, e-mail, data das reuniões e consultas e cópia dos documentos do pedido;</li>
<li><b>Resend</b> (e-mails): nome, e-mail e o conteúdo dos avisos;</li>
<li><b>Hospedagem do app em nuvem</b>: todos os dados do app.</li></ul>
<p>Essa transferência é feita conforme o art. 33 da LGPD, com empresas que adotam cláusulas contratuais e padrões de proteção compatíveis com a lei brasileira, e somente para os fins descritos nesta política. Asaas e Autentique tratam os dados no Brasil.</p>
<h2>7. Cookies e dados guardados no seu aparelho</h2>
<ul>
<li><b>No app:</b> guardamos no próprio celular, de forma protegida, a sua sessão (para você não precisar entrar toda vez) e preferências como o tema e o tamanho das letras.</li>
<li><b>No site (versão web):</b> usamos o armazenamento do navegador para manter você conectado, lembrar o código de indicação e o andamento do cadastro. São dados <b>estritamente necessários</b> para o funcionamento.</li>
<li><b>Ferramentas do Google (Google Tag Manager e Google Ads):</b> no site, usamos cookies e identificadores do Google para medir visitas e a eficácia dos nossos anúncios (por exemplo, saber se alguém chegou pelo anúncio e se cadastrou). Esses dados são de navegação (páginas vistas, aparelho, origem do acesso) e <b>não incluem</b> seus documentos, laudos, CPF ou dados do pedido. Base legal: legítimo interesse (art. 7º, IX, da LGPD). Você pode recusar ou apagar esses cookies nas configurações do navegador e desativar anúncios personalizados em <a href='https://adssettings.google.com'>adssettings.google.com</a>. Mais detalhes: <a href='https://policies.google.com/technologies/partner-sites?hl=pt-BR'>como o Google usa dados de sites parceiros</a>.</li>
<li><b>Não vendemos</b> dados de navegação nem dados pessoais.</li>
<li>Ao sair da conta, a sessão é apagada do aparelho. Você também pode limpar esses dados nas configurações do navegador ou desinstalando o app.</li>
<li>O vídeo e as imagens da página “Conheça o Aposentei!” são servidos pelo nosso próprio servidor.</li></ul>
<h2>8. Segurança</h2><ul>
<li>Conexão sempre criptografada (HTTPS) entre o app, o site e os nossos servidores.</li>
<li>Senhas guardadas de forma irreversível (hash) — nem a equipe consegue vê-las.</li>
<li>Senha do Meu INSS guardada com criptografia, usada apenas para o seu pedido.</li>
<li>Documentos guardados em armazenamento privado, abertos só por quem está logado e tem permissão.</li>
<li>Acesso da equipe e dos profissionais limitado ao necessário, com registro em auditoria; a senha do Meu INSS só é vista pela equipe se a automação não concluir o pedido.</li>
<li>Bloqueio de tentativas repetidas de login e sessões que expiram.</li></ul>
<h2>9. Em caso de vazamento ou incidente</h2>
<p>Se acontecer um incidente de segurança que possa trazer risco ou dano relevante a você (por exemplo, acesso indevido aos seus documentos), nós vamos:</p><ol>
<li>agir imediatamente para conter o problema e proteger os dados;</li>
<li>avisar você pelo app e por e-mail, em linguagem simples, dizendo quais dados foram afetados, os riscos e o que fazer;</li>
<li>comunicar a <b>Autoridade Nacional de Proteção de Dados (ANPD)</b> no prazo de 3 dias úteis, conforme o art. 48 da LGPD e a Resolução CD/ANPD nº 15/2024;</li>
<li>registrar o ocorrido e as medidas tomadas para evitar que se repita.</li></ol>
<h2>10. Seus direitos</h2><p>Você pode pedir confirmação, acesso, correção, anonimização, portabilidade, informação sobre compartilhamento, revogação do consentimento e <b>exclusão dos seus dados</b> (LGPD, art. 18). Você também pode pedir que uma pessoa da equipe <b>revise qualquer análise feita pela inteligência artificial</b> (art. 20). Peça pelo app (Perfil &gt; Preciso de ajuda) ou pelo contato abaixo. Responderemos em até 15 dias. Se não ficar satisfeito, você pode reclamar à ANPD em <a href='https://www.gov.br/anpd'>gov.br/anpd</a>.</p>
<h2>11. Crianças</h2><p>O app é destinado a maiores de 18 anos. Dados de menores (por exemplo, filhos no salário-maternidade ou dependentes na pensão) são tratados apenas pelo responsável legal e para o pedido.</p>
<h2>12. Mudanças nesta política</h2><p>Se mudarmos algo importante, avisaremos no app e por e-mail antes de valer. A data da última atualização fica no topo desta página.</p>
<h2>13. Contato do encarregado (DPO)</h2><p>{_esc(emp)} — CNPJ {_esc(cnpj)}<br>Responsável: {_esc(cfg.get('company_rep_name') or 'Alex Albuquerque Jorge Melem')}<br>Contato: {_esc(contato)}</p>
<p class='muted'><a href='{base}/api/termos'>Termos de Uso</a> · <a href='{base}/api/excluir-conta'>Excluir minha conta pela internet</a> · <a href='{base}/api/conheca'>Conheça o Aposentei!</a></p></div>""")


@api.get("/conheca")
async def landing_page(req: Request):
    """Página pública de divulgação com botão para baixar o app."""
    cfg = await _get_config()
    base = _public_base(req)
    ua = (req.headers.get("user-agent") or "").lower()
    play, ios = cfg.get("play_store_url") or "", cfg.get("app_store_url") or ""
    wa = re.sub(r"\D", "", cfg.get("whatsapp_number") or "5591988065060")
    # O app chega às lojas em janeiro de 2027; até lá (e depois também) dá para usar tudo pelo site, na versão web em /api/web.
    web = f"{base}/api/web/"
    store = ("<div class='soon' style='margin-top:12px;padding:12px 16px;border-radius:14px;background:#FFF4CC;color:#111318;font-weight:800;font-size:18px'>"
             "📱 O app estará disponível na Google Play e na App Store a partir de janeiro de 2027. Enquanto isso, use tudo pelo site — "
             "a mesma conta funciona no app depois.</div>")
    btns = [(f"<a class='btn p' href='{web}'><b>Clique aqui</b> e faça sua análise grátis pelo site</a>{store}", f"<a class='btn p' href='{web}'><b>Clique aqui</b> e comece agora pelo site</a>{store}")]
    ref = re.sub(r"[^A-Z0-9]", "", (req.query_params.get("ref") or "").upper())[:8]
    if ref:
        btns = [(h.replace(web, f"{web}?ref={ref}"), f.replace(web, f"{web}?ref={ref}")) for h, f in btns]
    ref_html = (f"<div class='ref'>🎁 Você foi indicado! Ao criar a conta, use o código <b>{ref}</b> e ganhe desconto.</div>" if ref else "")
    wa_label = f"({wa[2:4]}) {wa[4:9]}-{wa[9:]}" if len(wa) == 13 else wa
    from urllib.parse import quote as _q
    wa_url = f"https://wa.me/{wa}?text=" + _q("Olá! Vi a página do Aposentei! e quero saber se tenho direito a um benefício.")
    global _LANDING_TPL
    if _LANDING_TPL is None:
        _LANDING_TPL = (ROOT_DIR / "landing_template.html").read_text(encoding="utf-8")
    _gsv = os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip()
    _m = re.search(r'content\s*=\s*["\']([^"\']+)["\']', _gsv)
    _gsv = (_m.group(1) if _m else _gsv).strip()
    html = (_LANDING_TPL.replace("{{REF}}", ref_html)
            .replace("</head>", (f'<meta name="google-site-verification" content="{_esc(_gsv)}">{FIREBASE_TAG}</head>'
                                 if re.fullmatch(r"[A-Za-z0-9_\-]{20,80}", _gsv) else f"{FIREBASE_TAG}</head>"), 1)
            .replace("{{BTNS_HERO}}", "".join(h for h, _ in btns))
            .replace("{{BTNS_FINAL}}", "".join(f for _, f in btns))
            .replace("{{WA_URL}}", _esc(wa_url)).replace("{{WA_LABEL}}", wa_label)
            .replace("{{RETRO}}", f"{float(cfg.get('retro_pct', 20) or 0):g}")
            .replace("{{RETRO_SELF}}", f"{float(cfg.get('retro_pct_self', 10) or 0):g}")
            .replace("{{EMPRESA}}", _esc(_empresa(cfg)))
            .replace("{{CNPJ}}", _esc(cfg.get("company_cnpj") or "29.242.165/0001-51"))
            .replace("{{BASE}}", base)
            .replace("{{DEPOIMENTOS}}", await _testimonials_html())
            .replace("{{GALLERY}}", "".join(
                f"<figure class='shot'><div class='fr'><img src='{base}/api/landing-img/{n}.jpg' alt='Tela do app: {t}' loading='lazy' width='390' height='780'></div><figcaption>{t}<small>{d}</small></figcaption></figure>"
                for n, t, d in _GALLERY)))
    from fastapi.responses import HTMLResponse
    return HTMLResponse(html)


_LANDING_TPL: Optional[str] = None
_WEBAPP_DIR = ROOT_DIR / "webapp"


@api.get("/web")
@api.get("/web/{path:path}")
async def web_app(req: Request, path: str = ""):
    """Versão web completa do app (mesma conta e mesmos dados do app de celular).
    Arquivos JS/CSS são servidos já comprimidos (.gz gerado no build) e com cache longo — carrega bem mais rápido."""
    from fastapi.responses import FileResponse
    f = (_WEBAPP_DIR / path).resolve()
    if path and f.is_file() and f.is_relative_to(_WEBAPP_DIR.resolve()):
        cache = "public, max-age=31536000, immutable" if "/_expo/" in f"/{path}" or path.startswith("assets/") else "no-cache"
        gz = f.with_name(f.name + ".gz")
        if gz.is_file() and "gzip" in (req.headers.get("accept-encoding") or ""):
            import mimetypes
            return FileResponse(gz, media_type=mimetypes.guess_type(f.name)[0] or "application/javascript",
                                headers={"Cache-Control": cache, "Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
        return FileResponse(f, headers={"Cache-Control": cache})
    idx = _WEBAPP_DIR / "index.html"
    if not idx.is_file():
        raise HTTPException(status_code=404, detail="web_indisponivel")
    html = idx.read_text(encoding="utf-8").replace("</head>", f"{FIREBASE_TAG}</head>", 1)
    return Response(content=html, media_type="text/html", headers={"Cache-Control": "no-cache"})


SITE_UPDATED = "2026-11-28"  # data da última mudança do conteúdo público (dossiê v6)


@api.get("/sitemap.xml")
async def sitemap(req: Request):
    base = _public_base(req)
    lm = SITE_UPDATED
    urls = [("/api/conheca", "1.0", "weekly"), ("/api/web/", "0.9", "weekly"), ("/api/web/profissionais", "0.7", "weekly"), ("/api/web/conferencia", "0.7", "weekly"),
            ("/api/termos", "0.3", "monthly"), ("/api/privacidade", "0.3", "monthly"), ("/api/isencao", "0.3", "monthly")]
    body = "".join(f"<url><loc>{base}{u}</loc><lastmod>{lm}</lastmod><changefreq>{c}</changefreq><priority>{p}</priority></url>" for u, p, c in urls)
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>', media_type="application/xml")


@api.get("/robots.txt")
async def robots(req: Request):
    return Response(f"User-agent: *\nAllow: /api/conheca\nAllow: /api/web/\nAllow: /api/termos\nAllow: /api/privacidade\nAllow: /api/isencao\nAllow: /api/landing-img/\nDisallow: /api/admin\nDisallow: /api/files/\nSitemap: {_public_base(req)}/api/sitemap.xml\n", media_type="text/plain")
_GALLERY = [("analise", "Análise grátis", "Perguntas de Sim ou Não"), ("inicio", "Tudo em um lugar", "Seu pedido passo a passo"),
            ("documentos", "Envie pela câmera", "Um espaço para cada documento"), ("andamento", "Acompanhe o resultado", "Avisos no app e por e-mail"),
            ("financeiro", "Você no controle", "Pague só o que usar")]
_LANDING_IMG_DIR = ROOT_DIR / "static" / "landing"


@api.get("/media/aposentei_comercial_30s.mp4")
@api.get("/media/aposentei_reels_30s.mp4")
@api.get("/media/aposentei_planos_30s.mp4")
async def promo_video(request: Request):
    """Vídeo comercial vertical (Reels/Stories/Status), 30s com narração — gerado por scripts/make_ad.py.
    Suporta Range (necessário para o player do iPhone/Safari avançar e voltar)."""
    from fastapi.responses import Response as _R
    fname = "aposentei_planos_30s.mp4" if request.url.path.endswith("planos_30s.mp4") else "aposentei_comercial_30s.mp4"
    data = (ROOT_DIR / "media" / fname).read_bytes()
    size = len(data)
    head = {"Accept-Ranges": "bytes", "Content-Type": "video/mp4", "Cache-Control": "public, max-age=86400, no-transform",
            "Content-Disposition": ('attachment' if request.query_params.get("baixar") else 'inline') + f'; filename="{fname}"'}
    rng = request.headers.get("range", "")
    m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            start = int(m.group(1)); end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
        else:
            start = max(size - int(m.group(2)), 0); end = size - 1
        if start > end:
            return _R(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        return _R(content=data[start:end + 1], status_code=206,
                  headers={**head, "Content-Range": f"bytes {start}-{end}/{size}"})
    return _R(content=data, headers=head)


@api.get("/media/comercial_poster.jpg")
async def promo_video_poster():
    from fastapi.responses import FileResponse
    return FileResponse(ROOT_DIR / "media" / "comercial_poster.jpg", media_type="image/jpeg")


@api.get("/me/private-ack")
async def get_private_ack(user=Depends(get_user)):
    """Se o cliente já marcou que sabe que o app é privado (não governamental)."""
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "private_app_ack_at": 1, "terms_ack_at": 1, "terms_ack_version": 1, "terms_version": 1})
    v6 = TERMS_VERSION in ((u or {}).get("terms_ack_version"), (u or {}).get("terms_version"))  # Termos v6: todos aceitam de novo uma vez
    return {"acked": bool((u or {}).get("private_app_ack_at") and (u or {}).get("terms_ack_at") and v6), "at": (u or {}).get("terms_ack_at")}


@api.post("/me/private-ack")
async def set_private_ack(req: Request, user=Depends(get_user)):
    """Registra os aceites: app privado (não governamental) + Termos de Uso, Política de Privacidade e guarda/envio dos documentos (LGPD)."""
    at = now_utc()
    await db.users.update_one({"user_id": user["user_id"], "private_app_ack_at": {"$exists": False}}, {"$set": {"private_app_ack_at": at}})
    r = await db.users.update_one({"user_id": user["user_id"], "terms_ack_version": {"$ne": TERMS_VERSION}}, {"$set": {"terms_ack_at": at, "terms_ack_version": TERMS_VERSION, "terms_ip": (req.headers.get("x-forwarded-for") or "").split(",")[0].strip() or None}})
    if r.modified_count:
        await db.audit_log.insert_one({"action": "private_app_ack", "user_id": user["user_id"], "created_at": at, "terms_version": TERMS_VERSION})
    else:
        at = ((await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "terms_ack_at": 1})) or {}).get("terms_ack_at") or at
    return {"acked": True, "at": at}


@api.get("/google5fc9cf810ccc4964.html")
async def google_site_verification():
    """Arquivo de verificação do Google Search Console."""
    return Response("google-site-verification: google5fc9cf810ccc4964.html", media_type="text/html")



@api.get("/logo.png")
async def logo_png():
    return Response(content=LOGO_PNG, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


def _logo_html(dark_bg: bool = False, size: int = 40, base: str = "") -> str:
    """Logo completo: selo amarelo + nome. Em fundo escuro: 'Aposent' branco e 'ei!' amarelo; em fundo claro: preto e azul."""
    c1, c2 = ("#FFFFFF", "#FFC928") if dark_bg else ("#111318", "#1F5FD6")
    return (f"<span style='display:inline-flex;align-items:center;gap:10px;font-family:Arial,sans-serif;font-weight:800;font-size:{int(size * .65)}px;color:{c1};text-decoration:none'>"
            f"<img src='{base}/api/logo.png' alt='' width='{size}' height='{size}' style='display:block'>"
            f"<span>Aposent<span style='color:{c2}'>ei!</span></span></span>")


@api.get("/landing-img/{name}")
async def landing_img(name: str):
    from fastapi.responses import FileResponse
    if not re.fullmatch(r"[a-z]+\.jpg", name) or not (_LANDING_IMG_DIR / name).is_file():
        raise HTTPException(status_code=404, detail="not_found")
    return FileResponse(_LANDING_IMG_DIR / name, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
_GPLAY_SVG = ("<svg width='30' height='32' viewBox='0 0 30 32' aria-hidden='true'><path d='M1.5.6 17 16 1.5 31.4c-.6-.3-1-1-1-1.8V2.4c0-.8.4-1.5 1-1.8z' fill='#00D7FE'/>"
              "<path d='M22.3 10.7 17 16 1.5.6c.2-.1.5-.1.8-.1.4 0 .8.1 1.1.3z' fill='#00F076'/><path d='M22.3 21.3 3.4 31.3c-.3.2-.7.3-1.1.3-.3 0-.6 0-.8-.2L17 16z' fill='#FF3A44'/>"
              "<path d='m28.4 14.2-6.1-3.5L17 16l5.3 5.3 6.1-3.5c1.3-.8 1.3-2.8 0-3.6z' fill='#FFD500'/></svg>")
_APPLE_SVG = ("<svg width='28' height='32' viewBox='0 0 384 512' aria-hidden='true'><path fill='#fff' d='M318.7 268.7c-.2-36.7 16.4-64.4 50-84.8-18.8-26.9-47.2-41.7-84.7-44.6-35.5-2.8-74.3 20.7-88.5 20.7-15 0-49.4-19.7-76.4-19.7C63.3 141.2 4 184.8 4 273.5q0 39.3 14.4 81.2c12.8 36.7 59 126.7 107.2 125.2 25.2-.6 43-17.9 75.8-17.9 31.8 0 48.3 17.9 76.4 17.9 48.6-.7 90.4-82.5 102.6-119.3-65.2-30.7-61.7-90-61.7-91.9zm-56.6-164.2c27.3-32.4 24.8-61.9 24-72.5-24.1 1.4-52 16.4-67.9 34.9-17.5 19.8-27.8 44.3-25.6 71.9 26.1 2 49.9-11.4 69.5-34.3z'/></svg>")


@api.get("/config")
async def public_config():
    c = await _get_config()
    return {k: v for k, v in c.items() if k not in PRIVATE_CONFIG_KEYS}


@api.get("/admin/config")
async def admin_get_config(admin=Depends(require_admin)):
    return await _get_config()


@api.put("/admin/config")
async def admin_update_config(body: dict, admin=Depends(require_admin)):
    allowed = {k: v for k, v in body.items() if k in DEFAULT_CONFIG}
    for k in ("play_store_url", "app_store_url"):
        if k in allowed:
            allowed[k] = str(allowed[k] or "").strip()
            if allowed[k] and not allowed[k].startswith("https://"):
                raise HTTPException(status_code=400, detail="link_invalido")
    if "ai_provider" in allowed and allowed["ai_provider"] not in ("claude", "gpt"):
        raise HTTPException(status_code=400, detail="ai_provider_invalido")
    if "notify_email" in allowed:
        allowed["notify_email"] = str(allowed["notify_email"] or "").strip().lower()
        if allowed["notify_email"] and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", allowed["notify_email"]):
            raise HTTPException(status_code=400, detail="email_invalido")
    for k, lo, hi in (("price_self", 1, 1_000_000), ("price_lawyer", 1, 1_000_000), ("price_upgrade", 1, 1_000_000), ("installments", 1, 60), ("debit_discount_pct", 0, 50), ("card_discount_pct", 0, 50), ("price_maternity", 1, 1_000_000), ("maternity_installments", 1, 60), ("price_ad_self", 1, 1_000_000), ("price_ad_lawyer", 1, 1_000_000), ("ad_lawyer_installments", 1, 60), ("card_max_installments", 1, 3), ("card_interest_pct", 0, 20), ("price_cnis_support", 5, 100_000), ("price_guia_support", 5, 100_000), ("price_ppp_analysis", 5, 100_000), ("retro_pct", 0, 30), ("retro_pct_self", 0, 30), ("referral_bonus", 0, 10_000), ("referral_discount_pct", 0, 90), ("nf_iss_pct", 0, 10), ("min_price_lawyer", 1, 100_000), ("min_price_doctor", 1, 100_000)):
        if k in allowed:
            try:
                allowed[k] = round(float(str(allowed[k]).replace(",", ".")), 2) if k not in ("installments", "card_max_installments") else int(allowed[k])
            except Exception:
                raise HTTPException(status_code=400, detail=f"{k}_invalido")
            if not (lo <= allowed[k] <= hi):
                raise HTTPException(status_code=400, detail=f"{k}_invalido")
    if "nf_enabled" in allowed:
        v = allowed["nf_enabled"]
        allowed["nf_enabled"] = v is True or str(v).strip().lower() in ("true", "1", "sim")
    for k in ("nf_service_code", "nf_service_name"):
        if k in allowed:
            allowed[k] = str(allowed[k] or "").strip()[:120]
    if "process_video_url" in allowed:
        v = str(allowed["process_video_url"] or "").strip()
        if v and not v.startswith("https://"):
            raise HTTPException(status_code=400, detail="video_url_invalida")
        allowed["process_video_url"] = v[:300]
    if "drive_folder_id" in allowed:
        m = re.search(r"folders/([A-Za-z0-9_-]+)", str(allowed["drive_folder_id"] or ""))
        allowed["drive_folder_id"] = m.group(1) if m else re.sub(r"[^A-Za-z0-9_-]", "", str(allowed["drive_folder_id"] or ""))
    if "govbr_steps" in allowed and not isinstance(allowed["govbr_steps"], list):
        raise HTTPException(status_code=400, detail="govbr_steps_invalido")
    await db.app_settings.update_one({"key": "config"}, {"$set": {"key": "config", **allowed}}, upsert=True)
    return await _get_config()


class LawyerUpdateIn(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    specialty: Optional[str] = None
    oab: Optional[str] = None
    bio: Optional[str] = None
    photo_url: Optional[str] = None
    meeting_fee: Optional[float] = Field(default=None, ge=0, le=100_000)
    success_pct: Optional[float] = Field(default=None, ge=0, le=100)
    pix_key: Optional[str] = None
    pix_key_type: Optional[str] = None

    @field_validator("pix_key_type", mode="before")
    @classmethod
    def _pix_type(cls, v):
        return _pix_type_ok(v)


@api.put("/admin/lawyers/{lawyer_id}", response_model=LawyerOut)
async def admin_update_lawyer(lawyer_id: str, body: LawyerUpdateIn, admin=Depends(require_admin)):
    upd = {k: v for k, v in body.dict(exclude_none=True).items()}
    if upd:
        await db.lawyers.update_one({"lawyer_id": lawyer_id}, {"$set": upd})
    r = await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 0})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    return LawyerOut(**r)


@api.delete("/admin/lawyers/{lawyer_id}")
async def admin_delete_lawyer(lawyer_id: str, admin=Depends(require_admin)):
    res = await db.lawyers.delete_one({"lawyer_id": lawyer_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="not_found")
    await db.app_settings.update_one({"key": "deleted_lawyers"}, {"$addToSet": {"ids": lawyer_id}}, upsert=True)
    return {"ok": True}


class ClientUpdateIn(BaseModel):
    name: Optional[str] = None
    cpf: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[str] = None


@api.put("/admin/clients/{user_id}")
async def admin_update_client(user_id: str, body: ClientUpdateIn, admin=Depends(require_admin)):
    upd = {}
    if body.name:
        upd["name"] = body.name.strip()
    if body.cpf is not None:
        cpf = re.sub(r"\D", "", body.cpf)
        if cpf and len(cpf) != 11:
            raise HTTPException(status_code=400, detail="cpf_invalido")
        upd["cpf"] = cpf
    if body.phone is not None:
        upd["phone"] = re.sub(r"\D", "", body.phone)
    if body.role == "user":
        target = await db.users.find_one({"user_id": user_id}, {"_id": 0, "role": 1})
        if (target or {}).get("role") == "admin" and await db.users.count_documents({"role": "admin"}) <= 1:
            raise HTTPException(status_code=400, detail="ultimo_admin")
    if body.role in ("user", "admin"):
        upd["role"] = body.role
    res = await db.users.update_one({"user_id": user_id}, {"$set": upd}) if upd else None
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    return u


@api.get("/admin/clients/{user_id}")
async def admin_client_detail(user_id: str, admin=Depends(require_admin)):
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    docs = await db.documents.find({"user_id": user_id}, {"_id": 0}).sort("created_at", DESCENDING).to_list(100)
    appts = await db.appointments.find({"user_id": user_id}, {"_id": 0}).sort("scheduled_at", DESCENDING).to_list(50)
    adh = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    bill = await db.billings.find_one({"user_id": user_id}, {"_id": 0})
    debit = await db.debit_auth.find_one({"user_id": user_id}, {"_id": 0})
    return {"user": u, "summary": await _client_summary(u), "documents": docs, "appointments": [_appt_out(a) for a in appts], "adhesion": adh, "billing": bill,
            "debit": debit, "debit_statuses": DEBIT_STATUS,
            "rescission": await db.rescissions.find_one({"user_id": user_id}, {"_id": 0}),
            "cnis_support": await db.cnis_support.find_one({"user_id": user_id, "status": {"$ne": "cancelado"}}, {"_id": 0}, sort=[("created_at", DESCENDING)]),
            "guia_support": await db.guia_support.find_one({"user_id": user_id, "status": {"$ne": "cancelado"}}, {"_id": 0}, sort=[("created_at", DESCENDING)]),
            "ppp": [_ppp_out(o, True) for o in await db.ppp_analyses.find({"user_id": user_id, "status": {"$ne": "cancelado"}}, {"_id": 0}).sort("created_at", DESCENDING).to_list(10)],
            "doc_requests": [await _doc_request_state(r) for r in await db.doc_requests.find({"user_id": user_id}, {"_id": 0}).sort("created_at", DESCENDING).to_list(10)],
            "retirement": await db.retirement_alerts.find_one({"user_id": user_id}, {"_id": 0}),
            "bpc_family": await _bpc_calc(u["bpc_family"]) if u.get("bpc_family") else None,
            "drive_analyses": await db.drive_analyses.find({"user_id": user_id}, {"_id": 0}).sort("created_at", DESCENDING).to_list(30),
            "docs_missing": await _personal_docs_missing(user_id)}


@api.get("/admin/clients/{user_id}/pasta.zip")
async def admin_client_folder_zip(user_id: str, admin=Depends(require_admin)):
    """Pasta do cliente (Nome - CPF) com todos os documentos e procurações guardados no armazenamento do app."""
    import io, zipfile
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    folder = re.sub(r'[\\/:*?"<>|]', "", _client_folder_name(u))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{folder}/Ficha do cliente.txt", (await _client_summary(u)).encode("utf-8"))
        used = set()
        async for d in db.documents.find({"user_id": user_id}, {"_id": 0}).sort("created_at", ASCENDING):
            try:
                content, _ = await run_in_threadpool(_get_object_sync, d["storage_path"])
            except Exception as e:
                logger.error("zip get %s: %s", d.get("doc_id"), e)
                continue
            when = d["created_at"].strftime("%Y-%m-%d") if isinstance(d.get("created_at"), datetime) else ""
            name = re.sub(r'[\\/:*?"<>|]', "", f"{when} - {d.get('detected_type') or d.get('kind')} - {d.get('filename') or d['doc_id']}")
            while name in used:
                name = "_" + name
            used.add(name)
            z.writestr(f"{folder}/{name}", content)
    from urllib.parse import quote
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(folder)}.zip"})


@api.get("/admin/files/{doc_id}")
async def admin_download(doc_id: str, admin=Depends(require_admin)):
    doc = await db.documents.find_one({"doc_id": doc_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="not_found")
    content, ctype = await run_in_threadpool(_get_object_sync, doc["storage_path"])
    return Response(content=content, media_type=ctype)


class StatusIn(BaseModel):
    status: str


class MeetLinkIn(BaseModel):
    url: str


@api.post("/admin/appointments/{appt_id}/meet-link")
async def admin_appt_meet_link(appt_id: str, body: MeetLinkIn, admin=Depends(require_admin)):
    url = body.url.strip()
    if not re.match(r"^https://[^\s/]+\.[^\s]+$", url):
        raise HTTPException(status_code=400, detail="link_invalido")
    r = await db.appointments.find_one_and_update({"appointment_id": appt_id}, {"$set": {"meet_link": url, "meet_link_by": admin.get("name") or admin.get("email")}})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    when = r["scheduled_at"].astimezone(TZ).strftime("%d/%m às %H:%M") if r.get("scheduled_at") else ""
    await _notify(r["user_id"], "Novo link da sua reunião", f"O advogado enviou um novo link para a reunião {when}. Toque em Minhas reuniões para entrar.", "meeting")
    return {"ok": True, "meet_link": url}


@api.post("/admin/asaas/webhook-setup")
async def admin_asaas_webhook_setup(req: Request, admin=Depends(require_admin)):
    """Cadastra no Asaas o aviso automático de pagamentos apontando para este servidor."""
    url = f"{_public_base(req)}/api/webhooks/asaas"
    found = await _asaas("GET", "/webhooks", params={"limit": 100})
    if any(w.get("url") == url for w in found.get("data", [])):
        return {"ok": True, "url": url, "already": True}
    await _asaas("POST", "/webhooks", {
        "name": "Aposentei!", "url": url, "email": admin.get("email"), "enabled": True, "interrupted": False,
        "authToken": os.environ.get("ASAAS_WEBHOOK_TOKEN"), "sendType": "SEQUENTIALLY",
        "events": ["PAYMENT_CREATED", "PAYMENT_UPDATED", "PAYMENT_CONFIRMED", "PAYMENT_RECEIVED", "PAYMENT_OVERDUE", "PAYMENT_DELETED", "PAYMENT_REFUNDED",
                   "INVOICE_CREATED", "INVOICE_UPDATED", "INVOICE_SYNCHRONIZED", "INVOICE_AUTHORIZED", "INVOICE_CANCELED", "INVOICE_ERROR"],
    })
    return {"ok": True, "url": url, "already": False}


@api.post("/admin/appointments/{appt_id}/status")
async def admin_appt_status(appt_id: str, body: StatusIn, admin=Depends(require_admin)):
    if body.status not in ("aguardando_advogado", "confirmado", "concluido", "cancelado"):
        raise HTTPException(status_code=400, detail="status_invalido")
    res = await db.appointments.update_one({"appointment_id": appt_id}, {"$set": {"status": body.status}})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    if body.status == "cancelado":  # reunião cancelada: repasse da reunião ainda não pago deixa de valer
        await db.lawyer_payouts.update_one({"kind": "reuniao", "ref": appt_id, "status": "a_pagar"}, {"$set": {"status": "cancelado", "cancelled_at": now_utc()}})
    if body.status == "concluido":
        a = await db.appointments.find_one({"appointment_id": appt_id}, {"_id": 0})
        if a and a.get("lawyer_id"):
            lw = await db.lawyers.find_one({"lawyer_id": a["lawyer_id"]}, {"_id": 0, "meeting_fee": 1})
            fee = float((lw or {}).get("meeting_fee") or 0)
            if fee > 0:
                await _payout_add(a["lawyer_id"], "reuniao", appt_id, a.get("user_id"), fee, fee, "Reunião realizada")
    return {"ok": True, "status": body.status}


# ---------------------------------------------------------------- Repasses aos advogados (reunião + percentual dos boletos pagos)
async def _payout_add(lawyer_id: str, kind: str, ref: str, user_id: Optional[str], base: float, value: float, label: str):
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "name": 1}) if user_id else None
    lw = await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 0, "name": 1})
    with suppress(Exception):  # índice único (kind, ref): nunca gera o mesmo repasse duas vezes
        await db.lawyer_payouts.insert_one({"payout_id": f"lpo_{uuid.uuid4().hex[:10]}", "lawyer_id": lawyer_id, "lawyer_name": (lw or {}).get("name"),
                                            "kind": kind, "ref": ref, "user_id": user_id, "client_name": (u or {}).get("name"), "label": label,
                                            "base_value": round(base, 2), "value": round(value, 2), "status": "a_pagar", "created_at": now_utc()})


async def _payout_on_paid(user_id: str, row: dict):
    """Cada boleto pago pelo cliente gera o percentual do advogado responsável por ele."""
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "responsible_lawyer_id": 1})
    if not (u and u.get("responsible_lawyer_id")):
        return
    lw = await db.lawyers.find_one({"lawyer_id": u["responsible_lawyer_id"]}, {"_id": 0, "success_pct": 1})
    pct = float((lw or {}).get("success_pct") or 0)
    base = float(row.get("value") or 0)
    if pct <= 0 or base <= 0:
        return
    n = row.get("installment_number")
    label = "Boleto do êxito (atrasados)" if row.get("kind") == "retroativo" else (f"Parcela {n} do plano" if n else "Boleto pago")
    await _payout_add(u["responsible_lawyer_id"], "percentual", row["asaas_payment_id"], user_id, base, base * pct / 100, f"{label} — {pct:g}%")


@api.get("/admin/lawyer-payouts")
async def admin_lawyer_payouts(admin=Depends(require_admin)):
    return await db.lawyer_payouts.find({}, {"_id": 0}).sort("created_at", DESCENDING).to_list(500)


@api.get("/admin/finance/split-report")
async def admin_split_report(months: int = 12, admin=Depends(require_admin)):
    """Por mês (horário de Brasília): quanto entrou, quanto foi pago a médicos e a advogados e quanto ficou com o app."""
    months = max(1, min(int(months), 36))
    now_br = datetime.now(TZ)
    idx = now_br.year * 12 + now_br.month - 1 - (months - 1)
    start = datetime(idx // 12, idx % 12 + 1, 1, tzinfo=TZ)
    since = start.astimezone(timezone.utc)
    rows: dict = {}

    def add(t, field, v):
        if not t or not v:
            return
        t = _aware(t)
        if t < since:
            return
        k = t.astimezone(TZ).strftime("%Y-%m")
        r = rows.setdefault(k, {"month": k, "revenue": 0.0, "doctors": 0.0, "lawyers": 0.0})
        r[field] += float(v)

    async for b in db.billings.find({"payments.paid_at": {"$gte": since}}, {"_id": 0, "payments": 1}):
        for p in b.get("payments") or []:
            if p.get("status") in ("RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"):
                add(p.get("paid_at"), "revenue", p.get("value"))
    async for o in db.laudo_orders.find({"paid_at": {"$gte": since}, "status": {"$nin": ["reembolsado", "reembolsando"]}}, {"_id": 0, "paid_at": 1, "price": 1}):
        add(o.get("paid_at"), "revenue", o.get("price"))
    for coll in ("ppp_analyses", "cnis_support"):
        async for o in db[coll].find({"paid_at": {"$gte": since}}, {"_id": 0, "paid_at": 1, "value": 1}):
            add(o.get("paid_at"), "revenue", o.get("value"))
    async for o in db.laudo_orders.find({"status": "medico_pago", "doctor_paid_at": {"$gte": since}}, {"_id": 0, "doctor_paid_at": 1, "doctor_fee": 1}):
        add(o.get("doctor_paid_at"), "doctors", o.get("doctor_fee"))
    async for p in db.lawyer_payouts.find({"status": "pago", "paid_at": {"$gte": since}}, {"_id": 0, "paid_at": 1, "value": 1}):
        add(p.get("paid_at"), "lawyers", p.get("value"))

    out = []
    for k in sorted(rows, reverse=True):
        r = rows[k]
        r = {**r, **{f: round(r[f], 2) for f in ("revenue", "doctors", "lawyers")}}
        r["app"] = round(r["revenue"] - r["doctors"] - r["lawyers"], 2)
        out.append(r)
    pend_doc = sum(float(o.get("doctor_fee") or 0) for o in await db.laudo_orders.find({"status": "laudo_enviado"}, {"_id": 0, "doctor_fee": 1}).to_list(5000))
    pend_law = sum(float(p.get("value") or 0) for p in await db.lawyer_payouts.find({"status": {"$in": ["a_pagar", "verificar"]}}, {"_id": 0, "value": 1}).to_list(5000))
    tot = {f: round(sum(r[f] for r in out), 2) for f in ("revenue", "doctors", "lawyers", "app")}
    return {"months": out, "totals": tot, "pending": {"doctors": round(pend_doc, 2), "lawyers": round(pend_law, 2)}}


@api.post("/admin/lawyer-payouts/{payout_id}/pay")
async def admin_pay_lawyer(payout_id: str, admin=Depends(require_admin)):
    """Paga o advogado por PIX automático (transferência Asaas), com um toque da equipe."""
    p = await db.lawyer_payouts.find_one_and_update({"payout_id": payout_id, "status": "a_pagar"}, {"$set": {"status": "pagando"}})
    if not p:
        raise HTTPException(status_code=409, detail="ja_pago_ou_inexistente")
    lw = await db.lawyers.find_one({"lawyer_id": p["lawyer_id"]}, {"_id": 0})
    if not lw or not lw.get("pix_key"):
        await db.lawyer_payouts.update_one({"payout_id": payout_id}, {"$set": {"status": "a_pagar"}})
        raise HTTPException(status_code=400, detail="advogado_sem_pix")
    try:
        t = await _asaas("POST", "/transfers", {"value": float(p["value"]), "pixAddressKey": lw["pix_key"], "pixAddressKeyType": (lw.get("pix_key_type") or "CPF").upper(),
                                                "description": f"Repasse {p['label']} — Aposentei!"[:140]})
    except HTTPException as e:
        await db.lawyer_payouts.update_one({"payout_id": payout_id}, {"$set": {"status": "a_pagar"}})
        raise HTTPException(status_code=400, detail=f"asaas_recusou: {e.detail}")
    except Exception as e:
        # rede/timeout: o Asaas pode ter feito o PIX; a equipe confere no Asaas antes de tentar de novo
        logger.error("pay lawyer %s uncertain: %s", payout_id, e)
        await db.lawyer_payouts.update_one({"payout_id": payout_id}, {"$set": {"status": "verificar"}})
        raise HTTPException(status_code=502, detail="verificar_no_asaas")
    await db.lawyer_payouts.update_one({"payout_id": payout_id}, {"$set": {"status": "pago", "paid_at": now_utc(), "transfer_id": t.get("id"), "transfer_status": t.get("status")}})
    await db.audit_log.insert_one({"action": "pay_lawyer", "payout_id": payout_id, "admin": admin["user_id"], "transfer_id": t.get("id"), "created_at": now_utc()})
    return {"ok": True, "transfer_id": t.get("id")}


class PayoutResolveIn(BaseModel):
    paid: bool


@api.post("/admin/lawyer-payouts/{payout_id}/resolve")
async def admin_resolve_payout(payout_id: str, body: PayoutResolveIn, admin=Depends(require_admin)):
    """Depois de conferir no Asaas: marca como pago (o PIX saiu) ou volta para 'a pagar' (não saiu)."""
    upd = {"status": "pago", "paid_at": now_utc(), "resolved_by": admin["user_id"]} if body.paid else {"status": "a_pagar"}
    r = await db.lawyer_payouts.update_one({"payout_id": payout_id, "status": "verificar"}, {"$set": upd})
    if not r.modified_count:
        raise HTTPException(status_code=409, detail="nao_esta_em_verificacao")
    return {"ok": True, "status": upd["status"]}



# ---------------------------------------------------------------- Outbound webhooks (CRM / IA de atendimento)


async def _emit(event: str, payload: dict):
    try:
        cfg = await _get_config()
        urls = [u for u in [cfg.get("crm_webhook_url"), cfg.get("attendant_webhook_url")] if u and str(u).startswith("https://")]
        if not urls:
            return
        body = json.dumps({"event": event, "at": now_utc().isoformat(), "data": payload}, default=str, ensure_ascii=False).encode()
        sig = _hmac.new((cfg.get("webhook_secret") or "").encode(), body, _hashlib.sha256).hexdigest()
        async with httpx.AsyncClient(timeout=15) as hc:
            for u in urls:
                try:
                    await hc.post(u, content=body, headers={"Content-Type": "application/json", "X-INSS-Facil-Event": event, "X-INSS-Facil-Signature": sig})
                except Exception as e:
                    logger.warning("webhook %s failed: %s", u, e)
    except Exception as e:
        logger.warning("emit failed: %s", e)


def _emit_bg(event: str, payload: dict):
    asyncio.create_task(_emit(event, payload))
    if event == "client.created":
        _notify_admin_bg("Novo cadastro", [f"Nome: {payload.get('name') or '-'}", f"E-mail: {payload.get('email') or '-'}",
                                           f"Origem: {payload.get('source') or 'direto'}"])


@api.post("/admin/integrations/test-webhook")
async def admin_test_webhook(admin=Depends(require_admin)):
    cfg = await _get_config()
    urls = [u for u in [cfg.get("crm_webhook_url"), cfg.get("attendant_webhook_url")] if u]
    if not urls or not all(str(u).startswith("https://") for u in urls):
        raise HTTPException(status_code=400, detail="webhook_url_invalida")
    results = []
    async with httpx.AsyncClient(timeout=15) as hc:
        for u in urls:
            try:
                r = await hc.post(u, json={"event": "test.ping", "data": {"message": "Teste do Aposentei!"}})
                results.append({"url": u, "status": r.status_code})
            except Exception as e:
                results.append({"url": u, "status": 0, "error": str(e)[:100]})
    if not all(200 <= x["status"] < 300 for x in results):
        raise HTTPException(status_code=502, detail="webhook_falhou")
    return {"ok": True, "results": results}


# ---------------------------------------------------------------- gov.br credentials (encrypted)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM as _AESGCM

# Cofre volátil (dossiê de compliance): a senha gov.br NUNCA vai para o banco, backups ou logs.
# Fica só na memória do servidor, criptografada em AES-256-GCM, por até 2 dias úteis, e é destruída
# quando a equipe anexa o CNIS (ou quando vence). Se o servidor reiniciar, a senha some (o cliente informa de novo).
_GOV_VAULT: dict = {}
_GOV_KEY = _AESGCM.generate_key(bit_length=256)  # chave nova a cada início do servidor, também só na memória
_BR_HOLIDAYS = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)}


def _add_business_days(start: datetime, days: int = 2) -> datetime:
    t, left = start.astimezone(TZ), days
    while left > 0:
        t += timedelta(days=1)
        if t.weekday() < 5 and (t.month, t.day) not in _BR_HOLIDAYS:
            left -= 1
    return t.astimezone(timezone.utc)


def _gov_get(user_id: str) -> Optional[dict]:
    v = _GOV_VAULT.get(user_id)
    if v and v["expires_at"] <= now_utc():
        _GOV_VAULT.pop(user_id, None)
        asyncio.get_event_loop().create_task(db.cnis_extraction_logs.update_many({"user_id": user_id, "status": "AGUARDANDO_EQUIPE"}, {"$set": {"status": "EXPIRADO_TTL", "purged_at": now_utc()}}))
        return None
    return v


async def _gov_purge(user_id: str, reason: str):
    """Destrói a senha do cofre. Se foi porque o CNIS chegou, avisa o cliente para trocar a senha gov.br."""
    if not _GOV_VAULT.pop(user_id, None):
        return
    status = "CNIS_ANEXADO_EXPURGADO" if reason == "cnis" else ("EXPIRADO_TTL" if reason == "ttl" else "EXCLUIDO_PELO_USUARIO")
    await db.cnis_extraction_logs.update_many({"user_id": user_id, "status": "AGUARDANDO_EQUIPE"}, {"$set": {"status": status, "purged_at": now_utc()}})
    if reason == "cnis":
        t = "O seu CNIS já está no app e apagamos a sua senha gov.br do nosso sistema. Por segurança, troque agora a sua senha no gov.br."
        await _notify(user_id, "Troque a sua senha gov.br", t, "documentos")
        await _push_safe(user_id, "Troque a sua senha gov.br", t, "/documents")
        u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "email": 1})
        if (u or {}).get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="CNIS anexado — troque a sua senha gov.br", html=f"<p>{_esc(t)}</p>")


GOV_CONSENT_TEXT = ("Autorizo o suporte técnico de extração do meu CNIS. Sei que a minha senha gov.br fica só na memória do sistema, criptografada, "
                    "por no máximo 2 dias úteis, e é destruída assim que a equipe anexar o CNIS no app (ou quando o prazo vencer). "
                    "Ela não é gravada em banco de dados, backups ou registros, nem passada a terceiros. Comprometo-me a trocar a minha senha gov.br logo depois.")


class GovCredIn(BaseModel):
    login: str
    password: str = Field(min_length=1)
    has_2fa: bool = False
    consent: bool


@api.post("/gov-credentials")
async def save_gov_credentials(body: GovCredIn, req: Request, user=Depends(get_user)):
    raise HTTPException(status_code=410, detail="senha_gov_descontinuada")  # o app não recebe mais a senha do gov.br: só o guia passo a passo
    if not body.consent:
        raise HTTPException(status_code=400, detail="consentimento_obrigatorio")
    login = body.login.strip()
    nonce = pysecrets.token_bytes(12)
    exp = _add_business_days(now_utc(), 2)
    _GOV_VAULT[user["user_id"]] = {"login": login, "nonce": nonce, "ct": _AESGCM(_GOV_KEY).encrypt(nonce, body.password.encode(), None),
                                   "has_2fa": body.has_2fa, "expires_at": exp}
    await db.cnis_extraction_logs.update_many({"user_id": user["user_id"], "status": "AGUARDANDO_EQUIPE"}, {"$set": {"status": "SUBSTITUIDO", "purged_at": now_utc()}})
    await db.cnis_extraction_logs.insert_one({"log_id": f"cxl_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], "status": "AGUARDANDO_EQUIPE", "expires_at": exp,
                                              "optin_ip": (req.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (req.client.host if req.client else None),
                                              "consent_text": GOV_CONSENT_TEXT, "created_at": now_utc()})  # sem senha nem login
    _emit_bg("govbr.credentials_saved", {"user_id": user["user_id"], "has_2fa": body.has_2fa})
    return {"saved": True, "login": login, "has_2fa": body.has_2fa, "expires_at": exp.isoformat()}


@api.get("/gov-credentials")
async def get_gov_credentials(user=Depends(get_user)):
    c = _gov_get(user["user_id"])
    return {"saved": bool(c), "login": (c or {}).get("login"), "has_2fa": (c or {}).get("has_2fa", False), "expires_at": c["expires_at"].isoformat() if c else None}


class DeleteAccountIn(BaseModel):
    confirm: bool


@api.post("/account/delete")
async def request_account_deletion(body: DeleteAccountIn, req: Request, user=Depends(get_user)):
    """Cliente exclui a própria conta: o acesso é encerrado na hora; a exclusão definitiva dos dados é validada pela equipe (Tarefas)."""
    if not body.confirm:
        raise HTTPException(status_code=400, detail="confirmacao_obrigatoria")
    if user.get("role") == "admin":
        raise HTTPException(status_code=400, detail="admin_nao_pode")
    await _start_deletion(user, (req.headers.get("Authorization") or "").replace("Bearer ", "").strip(), "app")
    return {"ok": True}


async def _start_deletion(user: dict, token: str = "", via: str = "app"):
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"deletion_requested_at": now_utc()}})
    await _gov_purge(user["user_id"], "user")
    await db.user_sessions.delete_many({"user_id": user["user_id"]})
    if token:
        await db.revoked_tokens.insert_one({"token": token, "at": now_utc(), "expires_at": now_utc() + timedelta(days=31)})
    await db.audit_log.insert_one({"action": "account_deletion_requested", "user_id": user["user_id"], "via": via, "at": now_utc()})
    cfg = await _get_config()
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Exclusão de conta para validar — {user.get('name') or ''}",
                             html=f"<p>{_esc(user.get('name') or '')} ({_esc(user.get('email') or '')}) excluiu a conta {'pela página da internet' if via == 'web' else 'no app'}. Valide em Painel &gt; Tarefas pendentes.</p>")


class ContestIn(BaseModel):
    motivo: str


@api.post("/admin/clients/{user_id}/contest-deletion")
async def admin_contest_deletion(user_id: str, body: ContestIn, admin=Depends(require_admin)):
    """Equipe contesta a exclusão no prazo de 7 dias (ex.: pagamento ou processo pendente); os dados ficam guardados e o cliente é avisado do resultado."""
    motivo = body.motivo.strip()
    if not motivo:
        raise HTTPException(status_code=400, detail="motivo_obrigatorio")
    u = await db.users.find_one({"user_id": user_id, "deletion_requested_at": {"$ne": None}}, {"_id": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    await db.users.update_one({"user_id": user_id}, {"$set": {"deletion_contested_at": now_utc(), "deletion_contest_reason": motivo[:500]}})
    await db.audit_log.insert_one({"action": "account_deletion_contested", "user_id": user_id, "by": admin["email"], "motivo": motivo, "at": now_utc()})
    if u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="Resultado do seu pedido de exclusão de conta", force=True,
                             html=f"<p>Olá, {_esc(u.get('name') or '')}.</p><p>Analisamos o seu pedido de exclusão de conta. Por enquanto, alguns dados precisam ser mantidos pelo seguinte motivo: "
                                  f"<b>{_esc(motivo)}</b>.</p><p>Seu acesso continua encerrado. Assim que a pendência for resolvida, concluiremos a exclusão. Dúvidas: responda este e-mail.</p><p>Equipe Aposentei!</p>")
    return {"ok": True}


async def _deletion_once():
    """Após 7 dias sem contestação, avisa a equipe (uma vez) de que a exclusão pode ser concluída. Nada é apagado aqui: a exclusão é confirmada pela equipe no painel."""
    limit = now_utc() - timedelta(days=7)
    cfg = await _get_config()
    async for u in db.users.find({"deletion_requested_at": {"$ne": None, "$lte": limit}, "deletion_contested_at": None, "deletion_ready_notified": {"$ne": True}, "role": {"$nin": ["admin", "doctor", "lawyer"]}},
                                 {"_id": 0, "user_id": 1, "name": 1, "email": 1}):
        await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"deletion_ready_notified": True}})
        if cfg.get("notify_email"):
            with suppress(Exception):
                await send_email(to=cfg["notify_email"], subject=f"Exclusão de conta aguardando confirmação — {u.get('name') or ''}",
                                 html=f"<p>O prazo de 7 dias do pedido de exclusão de {_esc(u.get('name') or 'cliente')} ({_esc(u.get('email') or '')}) terminou sem contestação.</p>"
                                      "<p>Abra o painel, aba Tarefas, confira se não há pendências e toque em <b>Excluir cliente</b> na ficha para concluir.</p>")


class RetroIn(BaseModel):
    valor: float


@api.post("/admin/clients/{user_id}/retroativo")
async def admin_bill_retro(user_id: str, body: RetroIn, req: Request, admin=Depends(require_admin)):
    """Equipe informa o valor retroativo recebido e o app cobra o percentual (Apoio Jurídico 20%, Equipe de Suporte Administrativo 10%)."""
    if body.valor <= 0 or body.valor > 10_000_000:
        raise HTTPException(status_code=400, detail="valor_invalido")
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if u is None:
        raise HTTPException(status_code=404, detail="not_found")
    adh = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    if not adh or adh.get("closed_at") or (not adh.get("with_lawyer") and adh.get("plan") == "maternidade"):
        raise HTTPException(status_code=400, detail="sem_plano_retroativo")
    b = await db.billings.find_one({"user_id": user_id}, {"_id": 0}) or {}
    if any(p.get("kind") == "retroativo" for p in b.get("payments", [])):
        raise HTTPException(status_code=409, detail="retroativo_ja_cobrado")
    cfg = await _get_config()
    if adh.get("with_lawyer"):
        pct = float(adh["retro_pct"] if adh.get("retro_pct") is not None else (cfg.get("retro_pct", 20) or 0))
    else:
        pct = float(adh["retro_pct"] if adh.get("retro_pct") is not None else (cfg.get("retro_pct_self", 10) or 0))
    plano_nome = "Apoio Jurídico" if adh.get("with_lawyer") else "Contratação da Equipe de Suporte Administrativo"
    value = round(body.valor * pct / 100, 2)
    if value <= 0:
        raise HTTPException(status_code=400, detail="percentual_zero")
    if _asaas_on() and not u.get("cpf"):
        raise HTTPException(status_code=400, detail="cpf_obrigatorio")
    from pymongo.errors import DuplicateKeyError
    try:
        await db.retro_locks.insert_one({"_id": user_id, "at": now_utc()})
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="retroativo_ja_cobrado")
    try:
        cust = b.get("asaas_customer_id") or (await _asaas_customer(u) if _asaas_on() else None)
        row = await _make_charge(u, cust, "retroativo", 1, value, (datetime.now(TZ).date() + timedelta(days=5)).isoformat(),
                                 f"Aposentei! — {pct:g}% do retroativo ({_brl(body.valor)})", _public_base(req))
        row["retro_base"] = body.valor
        await _save_charges(user_id, [row], {"asaas_customer_id": cust} if cust else {})
    except Exception:
        await db.retro_locks.delete_one({"_id": user_id})
        raise
    await _notify(user_id, "Cobrança dos atrasados", f"Conforme o contrato do {plano_nome}, {pct:g}% do valor retroativo de {_brl(body.valor)} = {_brl(value)}. Pague em Meu financeiro.", "billing")
    if u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="Cobrança do percentual sobre os atrasados", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>Conforme o contrato do {_esc(plano_nome)}, "
                             f"{pct:g}% do valor retroativo recebido ({_esc(_brl(body.valor))}) = <b>{_esc(_brl(value))}</b>. Pague em até 5 dias em Meu financeiro (boleto, PIX ou cartão).</p><p>Equipe Aposentei!</p>")
    return {"value": value, "payment_id": row["asaas_payment_id"]}


# ---------------------------------------------------------------- Códigos de desconto (equipe)
def _norm_code(c: Optional[str]) -> str:
    return re.sub(r"[^A-Z0-9]", "", (c or "").strip().upper())


async def _promo_valid(code: Optional[str]) -> Optional[dict]:
    c = _norm_code(code)
    if not c:
        return None
    p = await db.promo_codes.find_one({"code": c, "active": True}, {"_id": 0})
    if not p or (p.get("valid_until") and p["valid_until"] < datetime.now(TZ).date().isoformat()):
        return None
    return p


async def _promo_pct_of(user_id: str) -> float:
    a = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0, "promo_pct": 1}, sort=[("accepted_at", DESCENDING)])
    return float((a or {}).get("promo_pct") or 0)


class PromoIn(BaseModel):
    code: Optional[str] = None
    pct: Optional[float] = None
    active: Optional[bool] = None
    valid_until: Optional[str] = None  # AAAA-MM-DD; vazio = sem validade
    note: Optional[str] = None


def _check_promo_fields(body: PromoIn):
    if body.pct is not None and not (1 <= body.pct <= 90):
        raise HTTPException(status_code=400, detail="percentual_invalido")
    if body.valid_until:
        try:
            datetime.strptime(body.valid_until, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="data_invalida")


@api.get("/admin/promo-codes")
async def admin_promo_list(admin=Depends(require_admin)):
    items = await db.promo_codes.find({}, {"_id": 0}).sort("created_at", DESCENDING).to_list(500)
    uses = {r["_id"]: r["n"] async for r in db.adhesions.aggregate([{"$match": {"promo_code": {"$ne": None}}}, {"$group": {"_id": "$promo_code", "n": {"$sum": 1}}}])}
    today = datetime.now(TZ).date().isoformat()
    for p in items:
        p["uses"] = uses.get(p["code"], 0)
        p["expired"] = bool(p.get("valid_until") and p["valid_until"] < today)
    return items


@api.post("/admin/promo-codes")
async def admin_promo_create(body: PromoIn, admin=Depends(require_admin)):
    code = _norm_code(body.code)
    if not (3 <= len(code) <= 20):
        raise HTTPException(status_code=400, detail="codigo_invalido")
    if body.pct is None:
        raise HTTPException(status_code=400, detail="percentual_invalido")
    _check_promo_fields(body)
    if await db.promo_codes.find_one({"code": code}) or await db.users.find_one({"referral_code": code}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="codigo_ja_existe")
    doc = {"code": code, "pct": round(float(body.pct), 2), "active": True if body.active is None else body.active,
           "valid_until": body.valid_until or None, "note": (body.note or "").strip()[:120] or None, "created_at": now_utc(), "created_by": admin.get("email")}
    await db.promo_codes.insert_one(dict(doc))
    doc.pop("created_at")
    return doc


@api.patch("/admin/promo-codes/{code}")
async def admin_promo_update(code: str, body: PromoIn, admin=Depends(require_admin)):
    _check_promo_fields(body)
    upd = {k: v for k, v in {"pct": body.pct, "active": body.active, "note": body.note}.items() if v is not None}
    if body.valid_until is not None:
        upd["valid_until"] = body.valid_until or None
    r = await db.promo_codes.update_one({"code": _norm_code(code)}, {"$set": upd})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


@api.get("/promo-codes/{code}")
async def promo_check(code: str, user=Depends(get_user)):
    p = await _promo_valid(code)
    if not p:
        raise HTTPException(status_code=404, detail="codigo_invalido")
    return {"code": p["code"], "pct": p["pct"]}


@api.get("/my-promo")
async def my_promo(user=Depends(get_user)):
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "promo_code": 1})
    p = await _promo_valid((u or {}).get("promo_code"))
    return {"code": p["code"], "pct": p["pct"]} if p else None


# ---------------------------------------------------------------- Indicação Premiada
async def _reward_referral(user_id: str, pct: float):
    """Amigo indicado pagou a 1ª compra de créditos (com desconto): quem indicou ganha 1 crédito de Conferência (uma vez por amigo)."""
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not u or not u.get("referred_by"):
        return
    r = await db.users.update_one({"user_id": user_id, "referral_rewarded": None}, {"$set": {"referral_rewarded": now_utc()}})
    if not r.modified_count:
        return
    await db.users.update_one({"user_id": u["referred_by"]}, {"$inc": {"ai_credits": 1}})
    await db.credit_ledger.insert_one({"entry_id": f"cl_{uuid.uuid4().hex[:10]}", "user_id": u["referred_by"], "kind": "BONUS_INDICACAO", "qty": 1, "value": 0,
                                       "status": "pago", "created_at": now_utc(), "paid_at": now_utc()})
    await db.referrals.insert_one({"referrer_id": u["referred_by"], "friend_id": user_id, "friend_name": u.get("name"), "bonus_credits": 1, "friend_pct": pct, "at": now_utc()})
    await _notify(u["referred_by"], "🎁 Você ganhou 1 crédito!", f"{(u.get('name') or 'Seu amigo').split(' ')[0]} comprou a Conferência do CNIS/PPP com o seu código. Você ganhou 1 crédito.", "pagamento")


async def _my_code(user_id: str) -> str:
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "referral_code": 1})
    if u and u.get("referral_code"):
        return u["referral_code"]
    from pymongo.errors import DuplicateKeyError
    while True:
        code = "".join(pysecrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
        try:
            await db.users.update_one({"user_id": user_id}, {"$set": {"referral_code": code}})
            return code
        except DuplicateKeyError:
            continue


@api.get("/referral")
async def referral_info(req: Request, user=Depends(get_user)):
    code = await _my_code(user["user_id"])
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "referral_credit": 1, "referred_by": 1})
    friends = await db.referrals.find({"referrer_id": user["user_id"], "bonus_credits": {"$gt": 0}}, {"_id": 0, "friend_name": 1, "at": 1}).sort("at", DESCENDING).to_list(100)
    bought = bool(await db.credit_ledger.find_one({"user_id": user["user_id"], "kind": "RECARGA_B2C", "status": "pago"}, {"_id": 1}))
    pct = float((await _get_config()).get("referral_discount_pct") or 0)
    return {"code": code, "link": f"{_public_base(req)}/api/conheca?ref={code}", "pct": pct, "earned": len(friends), "price": await _credit_price(),
            "friends": [{"name": (f.get("friend_name") or "Amigo").split(" ")[0], "at": f["at"]} for f in friends],
            "can_apply": not u.get("referred_by") and not bought, "referred": bool(u.get("referred_by")), "discount_pending": bool(u.get("referred_by") and not bought)}


class ReferralApplyIn(BaseModel):
    code: str


@api.post("/referral/apply")
async def referral_apply(body: ReferralApplyIn, user=Depends(get_user)):
    """Cliente que ainda não contratou informa o código de quem indicou."""
    code = body.code.strip().upper()
    ref = await db.users.find_one({"referral_code": code}, {"_id": 0, "user_id": 1})
    if not ref:
        raise HTTPException(status_code=400, detail="codigo_invalido")
    if ref["user_id"] == user["user_id"]:
        raise HTTPException(status_code=400, detail="codigo_proprio")
    if await db.users.find_one({"user_id": ref["user_id"], "referred_by": user["user_id"]}, {"_id": 1}):
        raise HTTPException(status_code=400, detail="indicacao_circular")
    if await db.credit_ledger.find_one({"user_id": user["user_id"], "kind": "RECARGA_B2C", "status": "pago"}, {"_id": 1}):
        raise HTTPException(status_code=400, detail="ja_contratou")  # o código vale só antes da 1ª compra de créditos
    r = await db.users.update_one({"user_id": user["user_id"], "referred_by": None}, {"$set": {"referred_by": ref["user_id"]}})
    if not r.modified_count:
        raise HTTPException(status_code=409, detail="ja_indicado")
    return {"ok": True}


async def _export_link(admin: dict, kind: str) -> dict:
    k = uuid.uuid4().hex
    await db.export_links.insert_one({"key": k, "by": admin["email"], "kind": kind, "expires_at": now_utc() + timedelta(minutes=5)})
    return {"url": f"/api/admin/{kind}.csv?k={k}"}


async def _consume_export(k: str, kind: str) -> dict:
    link = await db.export_links.find_one_and_delete({"key": k, "kind": {"$in": [kind, None]} if kind == "tasks" else kind})
    exp = (link or {}).get("expires_at")
    if exp and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if not link or exp < now_utc():
        raise HTTPException(status_code=403, detail="link_expirado")
    admin = await db.users.find_one({"email": link["by"], "role": "admin"}, {"_id": 0})
    if not admin:
        raise HTTPException(status_code=403, detail="forbidden")
    return admin


def _csv(lines: list, name: str):
    from fastapi.responses import Response
    def cell(v):
        v = str(v if v is not None else "").replace('"', '""')
        return f'"{v}"'
    body = "\r\n".join(";".join(cell(x) for x in row) for row in lines)
    fname = f"{name}_{datetime.now(TZ).strftime('%Y-%m-%d')}.csv"
    return Response("\ufeff" + body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{fname}"'})


@api.post("/admin/clients/export-link")
async def admin_clients_export_link(admin=Depends(require_admin)):
    return await _export_link(admin, "clients")


@api.get("/admin/clients.csv")
async def admin_clients_csv(k: str):
    admin = await _consume_export(k, "clients")
    rows = await admin_clients(admin)
    fmt = lambda v: f"{float(v or 0):.2f}".replace(".", ",")
    lines = [["Nome", "E-mail", "CPF", "Telefone", "Benefício", "Plano", "Situação", "Valor pago (R$)", "Em atraso (R$)", "Documentos", "Origem", "ID"]]
    for c in rows:
        plano = ("Apoio Jurídico" if c["adhesion"]["with_lawyer"] else "Equipe de Suporte Administrativo") if c.get("adhesion") else "Sem plano"
        lines.append([c.get("name"), c.get("email"), c.get("cpf"), c.get("phone") or c.get("whatsapp"), c.get("benefit_name"), plano,
                      "Rescindido" if c.get("rescinded") else c.get("case_label"), fmt(c.get("paid")), fmt(c.get("overdue")), c.get("documents"), c.get("source"), c.get("user_id")])
    return _csv(lines, "clientes_ativos")


@api.post("/admin/tasks/export-link")
async def admin_tasks_export_link(admin=Depends(require_admin)):
    """Link de uso único (5 min) para baixar a planilha de tarefas sem expor o token de login."""
    return await _export_link(admin, "tasks")


@api.get("/admin/tasks.csv")
async def admin_tasks_csv(k: str):
    admin = await _consume_export(k, "tasks")
    rows = await admin_tasks(admin)
    lines = [["Nº", "Tarefa", "Cliente", "Desde", "Detalhe", "ID do cliente"]]
    for i, t in enumerate(rows, 1):
        at = t["at"].astimezone(TZ).strftime("%d/%m/%Y %H:%M") if isinstance(t["at"], datetime) else ""
        lines.append([i, t["label"], t["name"], at, t["detail"], t["user_id"]])
    return _csv(lines, "tarefas_pendentes")


@api.post("/admin/clients/{user_id}/restore-account")
async def admin_restore_account(user_id: str, admin=Depends(require_admin)):
    """Equipe desfaz o pedido de exclusão (ex.: pedido por engano); o cliente volta a entrar normalmente."""
    r = await db.users.update_one({"user_id": user_id}, {"$unset": {"deletion_requested_at": "", "deletion_contested_at": "", "deletion_contest_reason": ""}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    await db.audit_log.insert_one({"action": "account_restored", "user_id": user_id, "by": admin["email"], "at": now_utc()})
    return {"ok": True}


@api.delete("/gov-credentials")
async def delete_gov_credentials(user=Depends(get_user)):
    """O cliente pode apagar o login/senha do Meu INSS a qualquer momento (LGPD)."""
    had = bool(_GOV_VAULT.get(user["user_id"]))
    await _gov_purge(user["user_id"], "user")
    await db.cnis_support.update_many({"user_id": user["user_id"], "status": "pago", "authorization": {"$ne": None}},
                                      {"$set": {"authorization": None, "authorization_revoked_at": now_utc()}})  # autorização cancelada antes da emissão
    r = type("R", (), {"deleted_count": int(had)})()
    await db.audit_log.insert_one({"action": "delete_gov_credentials", "user_id": user["user_id"], "at": now_utc()})
    _emit_bg("govbr.credentials_deleted", {"user_id": user["user_id"]})
    return {"deleted": bool(r.deleted_count)}


@api.get("/admin/clients/{user_id}/gov-credentials")
async def admin_gov_credentials(user_id: str, admin=Depends(require_admin)):
    c = _gov_get(user_id)
    if not c:
        # cofre vencido (2 dias úteis) ou servidor reiniciado: pede ao cliente que informe a senha de novo (1 aviso por dia)
        if await db.cnis_support.find_one({"user_id": user_id}, {"_id": 1}) and not await db.documents.find_one({"user_id": user_id, "kind": "cnis", "deleted_at": None}, {"_id": 1}):
            r = await db.users.update_one({"user_id": user_id, "$or": [{"gov_reask_at": None}, {"gov_reask_at": {"$lt": now_utc() - timedelta(days=1)}}]}, {"$set": {"gov_reask_at": now_utc()}})
            if r.modified_count:
                t = "Para a equipe baixar o seu CNIS, informe de novo a sua senha gov.br no app. Por segurança, ela só fica guardada por 2 dias úteis."
                await _notify(user_id, "Informe a senha gov.br de novo", t, "documentos")
                await _push_safe(user_id, "Informe a senha gov.br de novo", t, "/govbr-account")
        raise HTTPException(status_code=404, detail="cofre_vencido_cliente_avisado")
    await db.audit_log.insert_one({"action": "view_gov_credentials", "admin": admin["email"], "user_id": user_id, "at": now_utc()})
    return {"login": c["login"], "password": _AESGCM(_GOV_KEY).decrypt(c["nonce"], c["ct"], None).decode(), "has_2fa": c.get("has_2fa", False),
            "expires_at": c["expires_at"].isoformat()}


# ---------------------------------------------------------------- Legal documents (IN PRES/INSS 128/2022)
PREVIEW_NOTICE = "Esta é uma análise prévia, sujeita a modificações a depender da documentação apresentada. Quem decide é o INSS (ou a Justiça)."
DOCS_DECLARATION = ("Sei que a obrigação de apresentar a documentação é minha e declaro que todas as informações e documentos que apresento "
                    "são verdadeiros e fiéis à realidade, responsabilizando-me por eles.")


def _blank(v: Optional[str], n: int = 30) -> str:
    return v.strip() if v and str(v).strip() else "_" * n


def _fmt_cpf(c: Optional[str]) -> str:
    c = re.sub(r"\D", "", c or "")
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}" if len(c) == 11 else _blank(None, 14)


def _contratada(cfg: dict) -> str:
    """A contratada é a empresa de tecnologia (software), representada pelo seu único sócio (não é escritório de advocacia)."""
    return (f"{cfg.get('office_name') or 'Aposentei!'}, empresa de tecnologia da informação e licenciamento de software (SaaS), inscrita no CNPJ sob o nº {cfg.get('company_cnpj') or '29.242.165/0001-51'}"
            
            + f", neste ato representada por seu único sócio e representante legal, {cfg.get('company_rep_name') or 'Alex Albuquerque Jorge Melem'}, CPF {cfg.get('company_rep_cpf') or '003.670.292-78'}")


def _empresa(cfg: dict) -> str:
    return cfg.get("office_name") or "Aposentei!"


def _pay_text(cfg: dict, with_lawyer: bool) -> str:
    price = float(cfg.get("_price") or cfg.get("price_lawyer" if with_lawyer else "price_self") or 0)
    n = int(cfg.get("_n") or cfg.get("installments") or 1)
    return f"{_brl(price)} em pagamento único" if n == 1 else f"{_brl(price)} em {n} parcelas mensais de {_brl(price / n)}"


def _company_sig(cfg: dict) -> list:
    return ["", "_________________________________________", f"{_empresa(cfg)} – Contratada, por seu sócio {cfg.get('company_rep_name') or 'Alex Albuquerque Jorge Melem'}"]


def _procuracao_text(u: dict, cfg: dict, benefit: str, outorgante: str, city_date: str, with_lawyer: bool) -> tuple:
    return ("procuracao", "PROCURAÇÃO — REPRESENTAÇÃO NO INSS E PODERES PARA CONSTITUIR ADVOGADO", [
        f"OUTORGANTE: {outorgante}.",
        f"OUTORGADA: {_contratada(cfg)}.",
        f"PODERES: o(a) OUTORGANTE nomeia a OUTORGADA sua procuradora para, em seu nome, representá-lo(a) perante o Instituto Nacional do Seguro Social – INSS, "
        f"inclusive pelo Meu INSS e pela Central 135, no requerimento de {benefit}, podendo: acessar, consultar, movimentar e alterar seus dados e requerimentos no Meu INSS; "
        "protocolar o requerimento administrativo; juntar e retirar documentos; agendar, remarcar e acompanhar perícias e avaliações; cumprir exigências; consultar o andamento, "
        "o CNIS e extratos; receber comunicações e notificações; desistir ou pedir o cancelamento do requerimento em caso de rescisão do contrato"
        + "; interpor recurso ao Conselho de Recursos da Previdência Social (CRPS); e praticar os demais atos necessários na esfera administrativa (IN PRES/INSS nº 128/2022).",
        "PODERES PARA CONSTITUIR ADVOGADO: a OUTORGADA poderá constituir advogado(s), e substabelecer, com ou sem reserva de iguais poderes, a advogado(s) regularmente inscrito(s) "
        "na OAB e cadastrado(s) na plataforma, outorgando-lhes, em nome do(a) OUTORGANTE, os poderes da cláusula ad judicia et extra para o foro em geral e os PODERES ESPECIAIS para atuar "
        "perante o INSS, o CRPS e a Justiça Federal (inclusive Juizados Especiais Federais e Turmas Recursais), em qualquer instância, podendo propor ação, contestar, recorrer, "
        "confessar, reconhecer a procedência do pedido, transigir, desistir, renunciar ao direito sobre o qual se funda a ação, firmar acordo e compromisso, receber intimações, "
        "requerer e acompanhar perícias e assinar declaração de hipossuficiência econômica (art. 105 do CPC).",
        "LIMITES: a OUTORGADA, por ser empresa de tecnologia (software), não pratica atos privativos da advocacia, que serão sempre praticados pelo(a) advogado(a) constituído(a). "
        "Esta procuração não confere poderes para sacar ou receber valores do benefício em nome do(a) OUTORGANTE.",
        "Validade: até a conclusão do requerimento, de seus recursos e de eventual processo judicial, podendo ser revogada a qualquer tempo.",
        city_date, "", "_________________________________________", f"{_blank(u.get('name'))} – Outorgante",
    ])


def _termo_text(u: dict, cfg: dict, benefit: str, outorgante: str, city_date: str) -> tuple:
    return ("termo_representacao", "TERMO DE REPRESENTAÇÃO E AUTORIZAÇÃO DE ACESSO A INFORMAÇÕES PREVIDENCIÁRIAS", [
        f"Eu, {outorgante}, autorizo {_contratada(cfg)}, a me representar perante o INSS e a acessar e alterar minhas informações no Meu INSS "
        f"(CNIS, requerimentos, perícias e comunicações), exclusivamente para o requerimento de {benefit} e seus recursos administrativos.",
        "Os dados de acesso ao Meu INSS ficam guardados com criptografia, são usados estritamente para os serviços do App e não podem ser repassados a terceiros (Lei 13.709/2018 – LGPD). "
        "Posso excluí-los e revogar esta autorização a qualquer momento.",
        "Reconheço que a obrigação de apresentar a documentação é minha e declaro, sob as penas da lei, que todas as informações e documentos apresentados são verdadeiros e fiéis à realidade, responsabilizando-me por eles.",
        city_date, "", "_________________________________________", f"{_blank(u.get('name'))} – Requerente",
    ] + _company_sig(cfg))


def _prevsempre_text(u: dict, cfg: dict, outorgante: str, city_date: str, with_lawyer: bool) -> tuple:
    return ("autorizacao_desconto", "TERMO DE AUTORIZAÇÃO DE DÉBITO AUTOMÁTICO EM CONTA (PREVSEMPRE)", [
        f"Eu, {outorgante}, AUTORIZO o débito automático, na conta de minha titularidade aberta no Banco Mercantil por meio da PrevSempre (ou outra conta própria em que "
        f"meu benefício for creditado), dos valores devidos a {_empresa(cfg)} (CNPJ {cfg.get('company_cnpj') or '29.242.165/0001-51'}): {_pay_text(cfg, with_lawyer)}, "
        "que somente serão cobrados após a concessão do benefício.",
        "DECLARO: (i) ser o(a) titular da conta indicada; (ii) não possuir representante legal (curador ou tutor); (iii) residir em estado atendido pela PrevSempre; "
        "(iv) que o desconto não compromete a minha subsistência nem a de minha família.",
        "Estou ciente de que a conta e o débito automático seguem os termos de uso e a política de privacidade da PrevSempre e do Banco Mercantil, "
        "que posso consultar em prevsempre.com.br, e de que, não havendo débito, as parcelas poderão ser pagas por boleto, PIX ou cartão de crédito.",
        "Esta autorização vale até a quitação das parcelas contratadas.",
        city_date, "", "_________________________________________", f"{_blank(u.get('name'))} – Titular da conta",
    ])


def _legal_texts(u: dict, cfg: dict, benefit: str, with_lawyer: bool = True) -> list:
    return _legal_texts_base(u, cfg, benefit, with_lawyer) + [_contract_text(u, cfg, benefit, with_lawyer)]


def _contract_text(u: dict, cfg: dict, benefit: str, with_lawyer: bool) -> tuple:
    """Contrato genérico gerado pelo sistema (sem modelo próprio)."""
    plano = {"maternidade": "Apoio no Salário-Maternidade", "juridico": "Apoio Jurídico"}.get(cfg.get("_plan") or "", "Apoio Jurídico" if with_lawyer else "Equipe de Suporte Administrativo")
    city_date = f"{_blank(u.get('cidade'), 20)}, {datetime.now(TZ).strftime('%d/%m/%Y')}"
    card_n = int(cfg.get("card_max_installments") or 3)
    return ("contrato_adesao", "CONTRATO DE PRESTAÇÃO DE SERVIÇOS DE APOIO ADMINISTRATIVO PREVIDENCIÁRIO", [
        f"CONTRATANTE: {_blank(u.get('name'))}, CPF {_fmt_cpf(u.get('cpf'))}, residente em {_blank(u.get('endereco'), 40)}.",
        f"CONTRATADA: {_contratada(cfg)}.",
        f"1. OBJETO. Licença de uso de software para o requerimento de {benefit} junto ao INSS, no plano {plano}"
        + (": orientação, conferência de documentos, protocolo e acompanhamento do pedido e, por meio de advogados independentes cadastrados na plataforma, análise jurídica, recurso ao CRPS e, se necessário, ação judicial."
           if with_lawyer else ": orientação passo a passo, conferência de documentos, protocolo do pedido pela equipe e acompanhamento no Meu INSS.")
        + (f" PEDIDO AGENDADO: o(a) CONTRATANTE ainda não cumpre os requisitos; o requerimento será apresentado a partir de {'/'.join(reversed(cfg['_scheduled_for'].split('-')))}, data provável em que os completa, sujeita a confirmação pela documentação apresentada." if cfg.get("_scheduled_for") else ""),
        "2. NATUREZA DO SERVIÇO. A CONTRATADA é empresa de tecnologia (software) e não presta serviços advocatícios. Quando contratado, o apoio jurídico é prestado por advogados cadastrados "
        "cadastrados na plataforma, que atuam com independência técnica e, se houver ação judicial, recebem procuração própria do(a) CONTRATANTE.",
        "3. AUTORIZAÇÃO DE ACESSO AO MEU INSS. O(A) CONTRATANTE autoriza a CONTRATADA a acessar, consultar, movimentar e alterar sua conta no Meu INSS (gov.br) com os dados de acesso "
        "informados no aplicativo, para protocolar, acompanhar, cumprir exigências e, em caso de rescisão, desistir ou cancelar o pedido. Os dados são guardados com criptografia, "
        "usados estritamente para os serviços do App e é vedada a sua disponibilização a terceiros. O(A) CONTRATANTE pode excluí-los a qualquer momento.",
        "4. ANÁLISE PRÉVIA. A análise feita no aplicativo, inclusive a do CNIS, a do PPP e a data provável de aposentadoria, é uma análise prévia: está sujeita a modificações, a depender da documentação apresentada, e não garante a concessão. Quem decide é o INSS (ou a Justiça).",
        f"5. PREÇO. Valor de {_pay_text(cfg, with_lawyer)}, devido SOMENTE se o benefício for concedido. A cobrança começa após a concessão."
        + (f" Além disso, no plano Apoio Jurídico, é devido o percentual de {cfg.get('retro_pct', 20):g}% (por cento) sobre o valor retroativo (atrasados) recebido pelo(a) CONTRATANTE, "
           "seja pago pelo INSS na via administrativa, seja na Justiça (RPV ou precatório), cobrado uma única vez após o recebimento." if with_lawyer else
           (f" Além disso, na Contratação da Equipe de Suporte Administrativo, é devido o percentual de {cfg.get('retro_pct_self', 10):g}% (por cento) sobre o valor retroativo (atrasados) recebido pelo(a) CONTRATANTE "
            "em razão do benefício concedido, cobrado uma única vez após o recebimento." if cfg.get("_plan") != "maternidade" and float(cfg.get("retro_pct_self", 10) or 0) > 0 else "")),
        f"6. FORMAS DE PAGAMENTO. Boleto, PIX, desconto automático autorizado no benefício ({cfg.get('debit_discount_pct', 10)}% de desconto), cartão de crédito à vista "
        f"({cfg.get('card_discount_pct', 10)}% de desconto) ou cartão de crédito parcelado em até {card_n}x, sem desconto e com os juros do parcelamento a cargo do(a) CONTRATANTE, "
        "informados antes do pagamento.",
        "7. BENEFÍCIO NEGADO. Se o INSS negar o benefício, nada é devido por este plano. A contratação posterior do Apoio Jurídico para recurso é opcional e cobra apenas a diferença entre os planos.",
        "8. INADIMPLEMENTO E VENCIMENTO ANTECIPADO. O atraso de qualquer parcela por mais de 30 (trinta) dias autoriza a CONTRATADA a considerar vencidas antecipadamente todas as parcelas "
        "restantes, que poderão ser cobradas de uma só vez, com multa de 2% e juros de 1% ao mês sobre o valor em atraso.",
        "9. RESCISÃO E CANCELAMENTO DO PEDIDO. O contrato pode ser rescindido por qualquer das partes, mediante aviso pelo aplicativo ou por escrito. Com a rescisão, a CONTRATADA poderá "
        "desistir ou pedir o cancelamento do requerimento junto ao INSS e deixará de acompanhá-lo.",
        "10. MULTA RESCISÓRIA. Se a rescisão ocorrer por iniciativa ou culpa do(a) CONTRATANTE antes do deferimento do benefício, será devida, de forma única, multa de 30% (trinta por cento) "
        "do valor contratado. Se o processo já estiver na esfera judicial, a multa será de 50% (cinquenta por cento) do valor contratado.",
        "11. DIREITO DE ARREPENDIMENTO. O(A) CONTRATANTE pode desistir em até 7 dias da contratação, sem multa (art. 49 do CDC).",
        "12. OBRIGAÇÕES E DECLARAÇÕES DO(A) CONTRATANTE. É obrigação exclusiva do(a) CONTRATANTE apresentar toda a documentação necessária ao pedido (inclusive PPP, contratos de trabalho, certidões e laudos), de forma legível e nos prazos pedidos. O(A) CONTRATANTE reconhece e declara que todas as informações e documentos apresentados são verdadeiros e fiéis à realidade, responsabilizando-se integralmente por eles, civil e criminalmente, e isentando a CONTRATADA e os advogados cadastrados de responsabilidade por dados falsos, incompletos ou omitidos. Deve ainda comparecer a perícias e avaliações marcadas e manter seus dados de contato e de acesso atualizados.",
        "13. OBRIGAÇÕES DA CONTRATADA. Atuar com diligência e sigilo, respeitar a LGPD (Lei 13.709/2018), usar os dados apenas para este serviço e manter o(a) CONTRATANTE informado(a) sobre o andamento.",
        "14. ASSINATURA ELETRÔNICA. As partes reconhecem a validade da assinatura eletrônica com selfie feita no aplicativo (MP 2.200-2/2001 e Lei 14.063/2020).",
        "15. FORO. Fica eleito o foro do domicílio do(a) CONTRATANTE.",
        city_date, "", "_________________________________________", f"{_blank(u.get('name'))} – Contratante",
    ] + _company_sig(cfg))


def _legal_texts_base(u: dict, cfg: dict, benefit: str, with_lawyer: bool = True) -> list:
    city_date = f"{_blank(u.get('cidade'), 20)}, {datetime.now(TZ).strftime('%d/%m/%Y')}"
    outorgante = (f"{_blank(u.get('name'))}, {_blank(u.get('nacionalidade') or 'brasileiro(a)', 12)}, {_blank(u.get('estado_civil'), 12)}, "
                  f"{_blank(u.get('profissao'), 15)}, portador(a) do RG nº {_blank(u.get('rg'), 12)}, inscrito(a) no CPF sob o nº {_fmt_cpf(u.get('cpf'))}, "
                  f"residente e domiciliado(a) em {_blank(u.get('endereco'), 40)}")
    return [
        _procuracao_text(u, cfg, benefit, outorgante, city_date, with_lawyer),
        _termo_text(u, cfg, benefit, outorgante, city_date),
        _prevsempre_text(u, cfg, outorgante, city_date, with_lawyer),
    ]


def _decl_needed(benefit_key: str) -> list:
    """Quais perguntas o cliente precisa responder para gerarmos as declarações do pedido."""
    out = []
    if benefit_key.startswith("aposentadoria") or benefit_key == "pensao_morte":
        out.append("outro_regime")
    if benefit_key == "aposentadoria_rural":
        out.append("rural")
    if benefit_key == "pensao_morte":
        out.append("uniao")
    if benefit_key == "bpc":
        out.append("grupo_familiar")
    return out


def _declaration_texts(u: dict, benefit_key: str) -> list:
    """Declarações e termos que acompanham o requerimento (IN PRES/INSS nº 128/2022), além da procuração e do termo de representação."""
    d = u.get("declarations") or {}
    needed = _decl_needed(benefit_key)
    city_date = f"{_blank(u.get('cidade'), 20)}, {datetime.now(TZ).strftime('%d/%m/%Y')}"
    eu = (f"Eu, {_blank(u.get('name'))}, portador(a) do RG nº {_blank(u.get('rg'), 12)}, inscrito(a) no CPF sob o nº {_fmt_cpf(u.get('cpf'))}, "
          f"residente e domiciliado(a) em {_blank(u.get('endereco'), 40)}")
    penal = ("Declaro, sob as penas do art. 299 do Código Penal (falsidade ideológica), que as informações acima são verdadeiras e fiéis à realidade, "
             "e estou ciente de que a declaração falsa pode levar ao cancelamento do benefício e à devolução dos valores recebidos.")
    sign = [city_date, "", "_________________________________________", f"{_blank(u.get('name'))} – Declarante"]
    out = [("termo_responsabilidade", "TERMO DE RESPONSABILIDADE", [
        f"{eu}, requerente de {BENEFIT_INFO.get(benefit_key, 'benefício previdenciário ou assistencial')} junto ao INSS, assumo as seguintes responsabilidades:",
        "1. É minha a obrigação de apresentar os documentos necessários ao pedido, e respondo pela veracidade e autenticidade de todos os documentos e informações que apresentei, "
        "inclusive das cópias e fotos enviadas pelo aplicativo, comprometendo-me a exibir os originais sempre que o INSS solicitar.",
        "2. Comprometo-me a comunicar ao INSS e à minha procuradora, no prazo de até 30 (trinta) dias, qualquer fato que possa alterar o direito ao benefício ou o seu valor, tais como: "
        "volta ao trabalho, recebimento de outro benefício ou de renda, mudança de endereço, de estado civil ou na composição da família, e óbito de dependente.",
        "3. Estou ciente de que a procuração outorgada perde a validade com a minha morte, a revogação ou a conclusão do pedido, e de que a análise feita no aplicativo é prévia e pode mudar "
        "conforme a documentação apresentada.",
        penal] + sign)]
    o = d.get("outro_regime")
    if "outro_regime" in needed and o:
        recebe = (f"RECEBO aposentadoria e/ou pensão de outro regime de previdência: {_blank(o.get('detalhe'), 40)}." if o.get("recebe")
                  else "NÃO RECEBO aposentadoria nem pensão de outro regime de previdência.")
        out.append(("declaracao_outro_regime", "DECLARAÇÃO DE RECEBIMENTO DE PENSÃO OU APOSENTADORIA EM OUTRO REGIME DE PREVIDÊNCIA", [
            f"{eu}, DECLARO, para fins de requerimento de {BENEFIT_INFO.get(benefit_key, 'benefício')} junto ao INSS e em atenção às regras de acumulação de benefícios "
            "(art. 24 da Emenda Constitucional nº 103/2019), que:",
            recebe,
            "Entende-se por outro regime de previdência o regime próprio de servidores públicos da União, dos Estados, do Distrito Federal e dos Municípios, "
            "bem como o sistema de proteção social dos militares.",
            "Comprometo-me a informar ao INSS qualquer alteração nessa situação.", penal] + sign))
    r = d.get("rural")
    if "rural" in needed and r:
        out.append(("autodeclaracao_rural", "AUTODECLARAÇÃO DO SEGURADO ESPECIAL – RURAL", [
            f"{eu}, DECLARO, para fins de comprovação da atividade rural junto ao INSS, que exerci atividade rural em regime de economia familiar, "
            "sem empregados permanentes, conforme abaixo:",
            f"Período(s) de atividade rural: {_blank(r.get('periodos'), 40)}.",
            f"Local (nome do imóvel, município e UF): {_blank(r.get('local'), 40)}.",
            f"Condição em relação à terra: {_blank(r.get('condicao'), 25)}.",
            f"Pessoas do grupo familiar que trabalhavam comigo: {_blank(r.get('grupo'), 40)}.",
            "Declaro que a atividade rural era indispensável ao sustento da família e que apresentarei os documentos que tiver como início de prova material "
            "(notas de produtor, contratos, certidões, cadastros e afins).", penal] + sign))
    g = d.get("grupo_familiar")
    if "grupo_familiar" in needed and g:
        membros = g.get("membros") or []
        propria = float(g.get("renda_propria") or 0)
        total = propria + sum(float(m.get("renda") or 0) for m in membros)
        n = len(membros) + 1
        out.append(("declaracao_grupo_familiar", "DECLARAÇÃO DE COMPOSIÇÃO E RENDA DO GRUPO FAMILIAR", [
            f"{eu}, DECLARO, para fins de requerimento do Benefício de Prestação Continuada (BPC/LOAS) junto ao INSS, que o grupo familiar que vive comigo sob o mesmo teto "
            + ("é composto somente por mim." if not membros else f"é composto por {n} pessoas, conforme abaixo:"),
            f"1. {_blank(u.get('name'))} (requerente) – renda mensal: {_brl(propria)}."]
            + [f"{i}. {m.get('nome')} – {m.get('parentesco')}" + (f" – nascimento: {m['nascimento']}" if m.get("nascimento") else "") + f" – renda mensal: {_brl(float(m.get('renda') or 0))}."
               for i, m in enumerate(membros, 2)]
            + [f"Renda mensal total do grupo familiar: {_brl(total)}. Renda mensal por pessoa: {_brl(total / n)}.",
               "Declaro que informei todas as pessoas que moram comigo e todas as rendas (salários, aposentadorias, pensões, benefícios, trabalho informal e outras), "
               "que estes dados conferem com o meu Cadastro Único (CadÚnico) atualizado e que comunicarei ao INSS qualquer mudança na composição ou na renda da família.",
               penal] + sign))
    un = d.get("uniao")
    if "uniao" in needed and un:
        rel = ("era casado(a) com" if un.get("relacao") == "casamento" else "vivia em união estável, pública, contínua e duradoura, com o objetivo de constituir família, com")
        out.append(("declaracao_uniao_dependentes", "DECLARAÇÃO DE CASAMENTO OU UNIÃO ESTÁVEL E DE DEPENDENTES", [
            f"{eu}, DECLARO, para fins de requerimento de Pensão por Morte junto ao INSS, que {rel} {_blank(un.get('falecido'))}, "
            f"desde {_blank(un.get('desde'), 12)} até a data do óbito, e que não estávamos separados.",
            f"Dependentes do(a) falecido(a) (nome, parentesco e data de nascimento): {_blank(un.get('dependentes'), 40)}.",
            ("Apresentarei a certidão de casamento atualizada." if un.get("relacao") == "casamento" else
             "Apresentarei documentos que comprovem a união estável (por exemplo: certidão de nascimento de filhos em comum, comprovantes do mesmo endereço, "
             "conta conjunta, plano de saúde, declaração de imposto de renda), sendo ao menos um deles dos 24 meses anteriores ao óbito."),
            penal] + sign))
    return out


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _render_docx(title: str, paragraphs: list) -> bytes:
    """Documento Word (.docx) editável — usado nas petições, para o advogado completar e ajustar."""
    from io import BytesIO
    from docx import Document as _Docx
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    d = _Docx()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(12)
    h = d.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = h.add_run(title)
    r.bold = True
    r.font.size = Pt(14)
    for p in paragraphs:
        para = d.add_paragraph(p or "")
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.line_spacing = 1.5
        para.paragraph_format.space_after = Pt(6)
    buf = BytesIO()
    d.save(buf)
    return buf.getvalue()


def _render_pdf(title: str, paragraphs: list, sig: Optional[dict] = None) -> bytes:
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=56, rightMargin=56, topMargin=56, bottomMargin=56, title=title)
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=11.5, leading=17, alignment=4)
    from reportlab.platypus import Image as _RLI, Table as _RLT, TableStyle as _RLTS
    _head = _RLT([[_RLI(_io_bytes(LOGO_PNG), width=30, height=30),
                   Paragraph("<font size=16><b>Aposent<font color='#1F5FD6'>ei!</font></b></font>", ss["Normal"])]], colWidths=[38, 440])
    _head.setStyle(_RLTS([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story = [_head, Spacer(1, 14), Paragraph(f"<b>{_esc(title)}</b>", ParagraphStyle("t", parent=ss["Title"], fontSize=14)), Spacer(1, 14)]
    for p in paragraphs:
        story += [Paragraph(_esc(p) if p else "&nbsp;", body), Spacer(1, 8)]
    if sig:
        from reportlab.platypus import Image as RLImage, Table, TableStyle
        from reportlab.lib import colors as rlc
        small = ParagraphStyle("s", parent=ss["Normal"], fontSize=9, leading=13)
        info = Paragraph(
            f"<b>ASSINADO ELETRONICAMENTE</b> (Lei nº 14.063/2020 e MP 2.200-2/2001, art. 10, §2º)<br/>"
            f"Signatário: {_esc(sig['name'])} – CPF {_esc(sig['cpf'])} – {_esc(sig.get('email') or '')}<br/>"
            f"Data/hora: {_esc(sig['when'])} – IP: {_esc(sig['ip'])}<br/>"
            f"Código de verificação: {_esc(sig['code'])}<br/>Hash SHA-256 do documento original: {_esc(sig['hash'])}<br/>"
            f"Identificação por selfie capturada no aplicativo Aposentei!", small)
        img = RLImage(BytesIO(sig["selfie"]), width=80, height=100, kind="proportional")
        t = Table([[img, info]], colWidths=[90, 390])
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, rlc.HexColor("#1F3A68")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (0, 0), (-1, -1), rlc.HexColor("#F2F6F9"))]))
        story += [Spacer(1, 16), t]
    def _foot(cv, _d):
        cv.saveState(); cv.setFont("Helvetica", 7.5); cv.setFillGray(0.35)
        cv.drawCentredString(A4[0] / 2, 30, "Estimativas matemáticas geradas por software (Aposentei!). Não são parecer jurídico e não substituem advogado.")
        cv.restoreState()
    doc.build(story, onFirstPage=_foot, onLaterPages=_foot)
    return buf.getvalue()


async def _generate_legal_docs(user: dict) -> list:
    cfg = await _get_config()
    _adh = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0, "price": 1, "with_lawyer": 1, "installments": 1, "plan": 1, "scheduled_for": 1, "retro_pct": 1}, sort=[("accepted_at", DESCENDING)])
    if (_adh or {}).get("retro_pct") is not None:
        cfg["retro_pct" if _adh.get("with_lawyer") else "retro_pct_self"] = _adh["retro_pct"]
    cfg["_scheduled_for"] = (_adh or {}).get("scheduled_for") if ((_adh or {}).get("scheduled_for") or "") > datetime.now(TZ).date().isoformat() else None
    cfg["_price"] = (_adh or {}).get("price")
    cfg["_n"], cfg["_plan"] = (_adh or {}).get("installments"), (_adh or {}).get("plan")
    with_lawyer = bool((_adh or {}).get("with_lawyer"))
    t = await db.triages.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    benefit = BENEFIT_INFO.get((t or {}).get("recommended_benefit") or "", "benefício previdenciário ou assistencial")
    out = []
    for kind, title, paras in _legal_texts(user, cfg, benefit, with_lawyer):
        pdf = await run_in_threadpool(_render_pdf, title, paras)
        doc_id = f"doc_{uuid.uuid4().hex[:12]}"
        path = f"{APP_NAME}/uploads/{user['user_id']}/{doc_id}.pdf"
        res = await run_in_threadpool(_put_object_sync, path, pdf, "application/pdf")
        await db.documents.delete_many({"user_id": user["user_id"], "kind": kind, "generated": True})  # novo documento substitui (inclusive assinado)
        doc = {"doc_id": doc_id, "user_id": user["user_id"], "kind": kind, "filename": f"{title.title().replace('Inss', 'INSS').replace('Prevsempre', 'PrevSempre')}.pdf", "storage_path": res["path"], "size": len(pdf),
               "content_type": "application/pdf", "created_at": now_utc(), "analysis": None, "detected_type": kind, "generated": True}
        await db.documents.insert_one(doc)
        asyncio.create_task(_drive_save_document(user, dict(doc), pdf))
        out.append({"doc_id": doc_id, "kind": kind, "filename": doc["filename"]})
    return out + await _generate_declarations(user)


@api.post("/legal-docs/generate")
async def generate_legal_docs(user=Depends(get_user)):
    adh = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    if not adh:
        raise HTTPException(status_code=400, detail="plano_nao_contratado")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    return {"documents": await _generate_legal_docs(u)}


@api.post("/admin/clients/{user_id}/legal-docs")
async def admin_generate_legal_docs(user_id: str, admin=Depends(require_admin)):
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    return {"documents": await _generate_legal_docs(u)}


@api.get("/admin/lawyers")
async def admin_list_lawyers(admin=Depends(require_admin)):
    return await db.lawyers.find({}, {"_id": 0}).sort("name", ASCENDING).to_list(200)



# ---------------------------------------------------------------- Electronic signature (in-app) + Autentique
LEGAL_KINDS = ("procuracao", "termo_representacao", "declaracao", "autorizacao_desconto", "contrato_adesao")
DECL_KINDS = ("termo_responsabilidade", "declaracao_outro_regime", "autodeclaracao_rural", "declaracao_uniao_dependentes", "declaracao_grupo_familiar")
SIGN_KINDS = LEGAL_KINDS + DECL_KINDS


def _merge_pdfs(first: bytes, second: bytes) -> bytes:
    from io import BytesIO
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter()
    for b in (first, second):
        for p in PdfReader(BytesIO(b)).pages:
            w.add_page(p)
    buf = BytesIO()
    w.write(buf)
    return buf.getvalue()


async def _check_selfie(user_id: str, img: bytes, mime: str) -> dict:
    """Confere se o rosto está visível e se parece com a foto do RG/CNH enviado. Em caso de falha da leitura, não bloqueia."""
    extra = []
    rg = await db.documents.find_one({"user_id": user_id, "kind": {"$in": ["rg", "cnh"]}, "content_type": {"$regex": "^image/"}}, {"_id": 0, "storage_path": 1, "content_type": 1}, sort=[("created_at", DESCENDING)])
    if rg:
        with suppress(Exception):
            b, ct = await run_in_threadpool(_get_object_sync, rg["storage_path"])
            extra = [(b, ct or rg["content_type"])]
    prompt = ("A PRIMEIRA imagem é uma selfie para assinatura eletrônica." + (" A SEGUNDA é a foto do documento de identidade (RG ou CNH) da mesma pessoa." if extra else "") +
              " Responda SOMENTE JSON: {\"rosto\": true|false (há um rosto humano visível, nítido e identificável, de frente?), "
              "\"semelhante\": true|false|null (o rosto da selfie parece ser a mesma pessoa da foto do documento? null se não houver documento ou não der para comparar), "
              "\"motivo\": \"frase curta\", \"dica\": \"se o rosto não estiver visível, como tirar uma selfie melhor, em português simples\"}")
    try:
        return _parse_json(await _analyze_image_ai(img, mime, prompt, extra)) or {}
    except Exception as e:
        logger.warning("selfie check failed: %s", e)
        return {}


async def _personal_docs_missing(user_id: str) -> list:
    """RG ou CNH, CPF e comprovante de endereço precisam estar enviados antes de liberar contrato, declarações e formulários."""
    kinds = set()
    async for d in db.documents.find({"user_id": user_id, "generated": {"$ne": True}}, {"_id": 0, "kind": 1, "detected_type": 1}):
        kinds.update({(d.get("kind") or "").lower(), (d.get("detected_type") or "").lower()})
    has_id = bool(kinds & {"rg", "cnh"})
    missing = []
    if not has_id:
        missing.append("RG ou CNH")
    if not (kinds & {"cpf", "cnh"}):
        missing.append("CPF")
    if not (kinds & {"comprovante", "comprovante_residencia"}):
        missing.append("Comprovante de endereço")
    return missing


async def _require_personal_docs(user_id: str):
    missing = await _personal_docs_missing(user_id)
    if missing:
        raise HTTPException(status_code=400, detail="documentos_pessoais:" + ", ".join(missing))


@api.get("/personal-docs/status")
async def personal_docs_status(user=Depends(get_user)):
    missing = await _personal_docs_missing(user["user_id"])
    return {"ok": not missing, "missing": missing}


@api.get("/legal-docs/status")
async def legal_docs_status(user=Depends(get_user)):
    missing = await _personal_docs_missing(user["user_id"])
    docs = [] if missing else await db.documents.find({"user_id": user["user_id"], "kind": {"$in": list(SIGN_KINDS)}, "generated": True}, {"_id": 0}).to_list(20)
    return {
        "blocked_missing": missing,
        "documents": sorted([{k: d.get(k) for k in ("doc_id", "kind", "filename", "signed", "signed_at", "autentique_link", "autentique_status")} for d in docs], key=lambda d: SIGN_KINDS.index(d["kind"]) if d["kind"] in SIGN_KINDS else 9),
        "autentique_available": bool(os.environ.get("AUTENTIQUE_API_TOKEN")),
    }


@api.post("/legal-docs/sign")
async def sign_legal_docs(req: Request, selfie: UploadFile = File(...), full_name: str = Form(...), consent: str = Form("false"), user=Depends(get_user)):
    await _require_personal_docs(user["user_id"])
    if consent.lower() not in ("true", "1", "sim"):
        raise HTTPException(status_code=400, detail="consentimento_obrigatorio")
    if len(full_name.strip()) < 5:
        raise HTTPException(status_code=400, detail="nome_invalido")
    img = await selfie.read()
    if len(img) < 2000:
        raise HTTPException(status_code=400, detail="selfie_invalida")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    docs = await db.documents.find({"user_id": user["user_id"], "kind": {"$in": list(SIGN_KINDS)}, "generated": True}, {"_id": 0}).to_list(20)
    if not docs:
        raise HTTPException(status_code=404, detail="sem_documentos")
    selfie_check = await _check_selfie(user["user_id"], img, selfie.content_type or "image/jpeg")
    if selfie_check.get("rosto") is False:
        raise HTTPException(status_code=400, detail="selfie_ruim:" + (selfie_check.get("dica") or "Tire a selfie de frente, com boa luz, sem óculos escuros, boné ou máscara, mostrando o rosto inteiro."))
    docs = [d for d in docs if not d.get("signed")] or docs  # documentos novos (ex.: declarações) não obrigam a assinar de novo os já assinados
    sid = f"sig_{uuid.uuid4().hex[:10]}"
    spath = f"{APP_NAME}/uploads/{user['user_id']}/{sid}_selfie.jpg"
    await run_in_threadpool(_put_object_sync, spath, img, selfie.content_type or "image/jpeg")
    ip = (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()
    when = now_utc()
    cfg = await _get_config()
    t = await db.triages.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    benefit = BENEFIT_INFO.get((t or {}).get("recommended_benefit") or "", "benefício previdenciário ou assistencial")
    _adh = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0, "price": 1, "with_lawyer": 1, "retro_pct": 1}, sort=[("accepted_at", DESCENDING)]) or {}
    cfg["_price"] = _adh.get("price")
    if _adh.get("retro_pct") is not None:
        cfg["retro_pct" if _adh.get("with_lawyer") else "retro_pct_self"] = _adh["retro_pct"]
    texts = {k: (title, paras) for k, title, paras in _legal_texts(u, cfg, benefit, bool(_adh.get("with_lawyer"))) + _declaration_texts(u, (t or {}).get("recommended_benefit") or "")}
    out = []
    for d in docs:
        title, paras = texts.get(d["kind"]) or (None, None)
        original, _ = await run_in_threadpool(_get_object_sync, d["storage_path"])
        digest = _hashlib.sha256(original).hexdigest()
        sig = {"name": full_name.strip(), "cpf": _fmt_cpf(u.get("cpf")), "when": when.astimezone(TZ).strftime("%d/%m/%Y %H:%M:%S (Brasília)"),
               "ip": ip or "-", "hash": digest, "code": sid.upper(), "selfie": img, "email": u.get("email")}
        if title:
            pdf = await run_in_threadpool(_render_pdf, title, paras, sig)
        else:  # documento sem texto atual (ex.: declaração que não se aplica mais): anexa a folha de assinatura ao PDF original
            page = await run_in_threadpool(_render_pdf, f"Folha de assinatura — {d['filename'].replace('.pdf', '')}",
                                           ["Esta folha certifica a assinatura eletrônica do documento anterior, cujo código de verificação (hash) consta abaixo."], sig)
            pdf = await run_in_threadpool(_merge_pdfs, original, page)
        path = f"{APP_NAME}/uploads/{user['user_id']}/{d['doc_id']}_assinado.pdf"
        res = await run_in_threadpool(_put_object_sync, path, pdf, "application/pdf")
        await db.documents.update_one({"doc_id": d["doc_id"]}, {"$set": {"storage_path": res["path"], "size": len(pdf), "signed": True, "signed_at": when,
                                       "signature": {k: v for k, v in sig.items() if k != "selfie"} | {"selfie_path": spath}, "filename": d["filename"].replace(".pdf", " - assinado.pdf")}})
        d2 = {**d, "filename": d["filename"].replace(".pdf", " - assinado.pdf"), "created_at": when}
        asyncio.create_task(_drive_save_document(u, d2, pdf))
        out.append(d["doc_id"])
    asyncio.create_task(_drive_save(u, f"Selfie da assinatura {sid}.jpg", img, selfie.content_type or "image/jpeg"))
    await db.audit_log.insert_one({"action": "sign_legal_docs", "user_id": user["user_id"], "ip": ip, "at": when, "code": sid, "docs": out, "selfie_check": selfie_check})
    if selfie_check.get("semelhante") is False:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"selfie_alert": {"at": when, "code": sid, "motivo": selfie_check.get("motivo")}}})
    _emit_bg("legal_docs.signed", {"user_id": user["user_id"], "code": sid, "documents": out})
    return {"signed": out, "code": sid.upper()}


AUTENTIQUE_API = "https://api.autentique.com.br/v2/graphql"
AUTENTIQUE_CREATE = """
mutation Create($document: DocumentInput!, $signers: [SignerInput!]!, $file: Upload!, $sandbox: Boolean!) {
  createDocument(sandbox: $sandbox, document: $document, signers: $signers, file: $file) {
    id name signatures { public_id name email link { short_link } }
  }
}"""


@api.post("/legal-docs/autentique")
async def send_to_autentique(user=Depends(get_user)):
    await _require_personal_docs(user["user_id"])
    token = os.environ.get("AUTENTIQUE_API_TOKEN")
    if not token:
        raise HTTPException(status_code=503, detail="autentique_not_configured")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    docs = await db.documents.find({"user_id": user["user_id"], "kind": {"$in": list(LEGAL_KINDS)}, "generated": True}, {"_id": 0}).to_list(10)
    if not docs:
        raise HTTPException(status_code=404, detail="sem_documentos")
    sandbox = os.environ.get("AUTENTIQUE_SANDBOX", "false").lower() == "true"
    out = []
    async with httpx.AsyncClient(timeout=60) as hc:
        for d in docs:
            if d.get("autentique_id"):
                out.append({"doc_id": d["doc_id"], "link": d.get("autentique_link")})
                continue
            pdf, _ = await run_in_threadpool(_get_object_sync, d["storage_path"])
            ops = {"query": AUTENTIQUE_CREATE, "variables": {"document": {"name": d["filename"]}, "signers": [{"email": u["email"], "action": "SIGN"}], "file": None, "sandbox": sandbox}}
            r = await hc.post(AUTENTIQUE_API, headers={"Authorization": f"Bearer {token}"}, files={
                "operations": (None, json.dumps(ops), "application/json"),
                "map": (None, json.dumps({"file": ["variables.file"]}), "application/json"),
                "file": (d["filename"], pdf, "application/pdf")})
            data = r.json() if r.content else {}
            if r.status_code >= 400 or data.get("errors"):
                logger.error("autentique error %s %s", r.status_code, str(data)[:300])
                raise HTTPException(status_code=502, detail="autentique_error")
            doc = data["data"]["createDocument"]
            link = ((doc.get("signatures") or [{}])[0].get("link") or {}).get("short_link")
            await db.documents.update_one({"doc_id": d["doc_id"]}, {"$set": {"autentique_id": doc["id"], "autentique_link": link, "autentique_status": "enviado"}})
            out.append({"doc_id": d["doc_id"], "link": link})
    return {"documents": out}


@api.post("/webhooks/autentique")
async def autentique_webhook(req: Request):
    ev = await req.json()
    e = ev.get("event", ev)
    obj = (e.get("data") or {}).get("object") or {}
    if obj.get("id"):
        status = "assinado" if e.get("type") == "document.finished" else e.get("type")
        upd = {"autentique_status": status}
        if status == "assinado":  # assinatura digital concluída no Autentique: conta como documento assinado no app
            upd.update({"signed": True, "signed_at": now_utc(), "signature_method": "autentique"})
        await db.documents.update_one({"autentique_id": obj["id"]}, {"$set": upd})
        lo = await db.laudo_orders.find_one({"autentique_id": obj["id"], "status": "laudo_assinando"}, {"_id": 0})
        if lo and status == "assinado":
            with suppress(Exception):
                await _laudo_check_autentique(lo)
    return {"ok": True}



# ---------------------------------------------------------------- Case progress + weekly notifications
CASE_STATUS = {
    "em_preparacao": "Preparando o pedido",
    "protocolado": "Pedido feito no INSS",
    "em_analise": "INSS está analisando",
    "exigencia": "INSS pediu mais documentos",
    "pericia_agendada": "Perícia marcada",
    "avaliacao_social_agendada": "Avaliação social marcada",
    "deferido": "Benefício aprovado",
    "indeferido": "Benefício negado (vamos avaliar recurso)",
    "recurso": "Recurso em andamento",
    "judicial": "Processo na Justiça",
}


class CaseUpdateIn(BaseModel):
    status: str
    text: str = ""
    protocolo: Optional[str] = None
    when: Optional[str] = None  # data e hora (texto livre, ex.: 25/11 às 9h)
    place: Optional[str] = None  # local da perícia/avaliação


async def _notify_admin(subject: str, lines: list):
    """Avisa a equipe (e-mail de avisos em Ajustes) sobre novos cadastros e pedidos."""
    try:
        cfg = await _get_config()
        to = (cfg.get("notify_email") or "").strip()
        if not to:
            return
        rows = "".join(f"<p style='margin:4px 0'>{_esc(str(x))}</p>" for x in lines if x)
        await send_email(to=to, subject=f"{subject} — Aposentei!",
                         html=f"<div style='font-family:Arial,sans-serif;color:#13233F'><h2 style='color:#1F3A68'>{_esc(subject)}</h2>{rows}"
                              "<p style='margin-top:16px'>Veja os detalhes no painel da equipe.</p></div>")
    except Exception as e:
        logger.error("notify admin failed: %s", e)


def _notify_admin_bg(subject: str, lines: list):
    asyncio.create_task(_notify_admin(subject, lines))


async def _notify(user_id: str, title: str, body: str, kind: str = "info"):
    await db.notifications.insert_one({"notification_id": f"ntf_{uuid.uuid4().hex[:10]}", "user_id": user_id, "title": title, "body": body, "kind": kind, "read": False, "created_at": now_utc()})


async def _send_upgrade_offer(user_id: str, status: str):
    """INSS pediu documentos ou negou: oferece o Apoio Jurídico (uma vez por situação) a quem ainda não tem advogado."""
    if (await _get_config()).get("plans_closed"):  # dossiê v6: indica o diretório de advogados (sem plano da plataforma)
        if await db.users.find_one_and_update({"user_id": user_id, f"dir_offer_{status}": None, "responsible_lawyer_id": None}, {"$set": {f"dir_offer_{status}": now_utc()}}):
            why = "O INSS pediu mais documentos." if status == "exigencia" else "O INSS negou o seu pedido, mas ainda dá para recorrer."
            await _notify(user_id, "Um advogado pode te ajudar agora", f"{why} Veja os advogados cadastrados no app e contrate direto com o profissional, pagando pelo app.", "offer")
        return
    adh = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0, "with_lawyer": 1, "plan": 1, "price": 1}, sort=[("accepted_at", DESCENDING)])
    t = await db.triages.find_one({"user_id": user_id}, {"_id": 0, "recommended_benefit": 1}, sort=[("created_at", DESCENDING)])
    is_mat = (adh or {}).get("plan") == "maternidade" or (t or {}).get("recommended_benefit") == "salario_maternidade"
    if (adh and adh.get("with_lawyer")) or (is_mat and status != "indeferido"):
        return
    r = await db.cases.update_one({"user_id": user_id, "offers_sent": {"$ne": status}}, {"$addToSet": {"offers_sent": status}})
    if not r.modified_count:
        return
    cfg = await _get_config()
    full, n = _plan_terms(cfg, (t or {}).get("recommended_benefit") or "", True)
    if adh and status == "indeferido":
        price = max(0.0, full - float(adh.get("price") or 0))
    elif adh:
        price, n = float(cfg["price_upgrade"]), int(cfg["installments"])
    else:
        price = full
    offer = (f"+ {_brl(price)} (complemento)" if n == 1 else f"+ {n}x de {_brl(price / n)} (complemento)") if adh else (f"{_brl(price)}" if n == 1 else f"{n}x de {_brl(price / n)}")
    why = "O INSS pediu mais documentos." if status == "exigencia" else "O INSS negou o seu pedido, mas ainda dá para recorrer."
    body = f"{why} Com o Apoio Jurídico, um advogado cuida de tudo para você, do INSS até a Justiça, por {offer}. E você só paga se o benefício sair."
    await _notify(user_id, "Um advogado pode te ajudar agora", body, "offer")
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "email": 1, "name": 1})
    if u and u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="Aposentei! — um advogado pode te ajudar agora",
                             html=f"<table role='presentation' width='100%'><tr><td style='padding:24px;font-family:Arial,sans-serif;color:#111318;font-size:17px'>"
                                  f"<h2 style='color:#1F5FD6'>Não desanime, {_esc(u.get('name') or '')}!</h2><p>{_esc(why)}</p>"
                                  f"<p>Com o <b>Apoio Jurídico</b>, nossa equipe jurídica analisa seus documentos e acompanha você do INSS até a Justiça, se for preciso.</p>"
                                  f"<p style='font-size:20px'><b>{_esc(offer)}</b> — só paga se o benefício for concedido.</p>"
                                  "<p>Para contratar, abra o app Aposentei! e toque em <b>Quero ajuda</b>.</p><p>Equipe Aposentei!</p></td></tr></table>")


@api.post("/admin/clients/{user_id}/case-update")
async def admin_case_update(user_id: str, body: CaseUpdateIn, req: Request, admin=Depends(require_admin)):
    if body.status not in CASE_STATUS:
        raise HTTPException(status_code=400, detail="status_invalido")
    upd = {"user_id": user_id, "status": body.status, "updated_at": now_utc()}
    if body.protocolo is not None:
        upd["protocolo"] = body.protocolo.strip()
    entry = {"status": body.status, "label": CASE_STATUS[body.status], "text": body.text.strip(), "at": now_utc(), "by": admin["email"]}
    sched = body.status in ("pericia_agendada", "avaliacao_social_agendada")
    if sched and (body.when or body.place):
        entry["when"], entry["place"] = (body.when or "").strip(), (body.place or "").strip()
        upd["next_appointment"] = {"type": body.status, "when": entry["when"], "place": entry["place"]}
    elif not sched:
        upd["next_appointment"] = None
    await db.cases.update_one({"user_id": user_id}, {"$set": upd, "$push": {"updates": entry}}, upsert=True)
    granted = body.status == "deferido"
    if granted:
        try:
            await _protocolo_grant(user_id)  # pedido automatizado: boletos criados na hora da concessão
        except Exception as e:
            logger.error("protocolo grant on case: %s", e)
            _notify_admin_bg("Falha ao criar os boletos do pedido automatizado", [f"Cliente {user_id}: use Tarefas > Registrar benefício concedido para tentar de novo."])
    if body.status in ("exigencia", "indeferido"):
        await _send_upgrade_offer(user_id, body.status)
    what = "perícia médica" if body.status == "pericia_agendada" else "avaliação social"
    default = {
        "deferido": "Parabéns! O INSS aprovou o seu benefício. Assim que o pagamento aparecer no Meu INSS, avisaremos sobre os próximos passos.",
        "indeferido": "O INSS negou o seu pedido. Não desanime: ainda é possível recorrer. Se quiser, escolha um advogado cadastrado no app e contrate direto com ele.",
    }.get(body.status) or (f"Sua {what} foi marcada" + (f" para {body.when.strip()}" if body.when else "") + (f", em {body.place.strip()}" if body.place else "") + ". Leve documento com foto e todos os laudos e exames." if sched else "O andamento do seu pedido foi atualizado.")
    msg = body.text.strip() or default
    await _notify(user_id, "🎉 Benefício aprovado!" if granted else CASE_STATUS[body.status], msg, "granted" if granted else "case")
    if granted or sched or body.status == "indeferido":
        u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "email": 1, "name": 1})
        if u:
            head = "Seu benefício foi aprovado!" if granted else "Resultado do seu pedido" if body.status == "indeferido" else f"Sua {what} foi marcada"
            extra = "".join(f"<p><b>{k}:</b> {_esc(v.strip())}</p>" for k, v in (("Quando", body.when or ""), ("Onde", body.place or "")) if sched and v.strip())
            pub = PUBLIC_BASE["url"] or _public_base(req)
            if granted and pub.startswith("https://") and not await db.testimonials.find_one({"user_id": user_id}, {"_id": 1}):
                link = f"{pub}/api/depoimento?t={_testimonial_token(user_id)}"
                extra += ("<div style='background:#FFF4CC;border-radius:14px;padding:18px;margin:20px 0;text-align:center'>"
                          "<p style='font-size:19px;margin:0 0 12px'><b>⭐ Conte como foi a sua experiência</b><br>A sua história ajuda outras pessoas a buscarem o direito delas.</p>"
                          f"<a href='{_esc(link)}' style='display:inline-block;background:#1F5FD6;color:#ffffff;text-decoration:none;font-weight:bold;font-size:19px;padding:16px 28px;border-radius:12px'>Deixar meu depoimento</a></div>")
            html = (f"<table role='presentation' width='100%'><tr><td style='padding:24px;font-family:Arial,sans-serif;color:#111318;font-size:17px'>"
                    f"<h2 style='color:#1F5FD6'>{_esc(head)}</h2><p>Olá, {_esc(u.get('name') or '')}.</p><p>{_esc(msg)}</p>{extra}"
                    "<p>Abra o app Aposentei! para acompanhar. Nunca pedimos sua senha por e-mail.</p></td></tr></table>")
            with suppress(Exception):
                await send_email(to=u["email"], subject=f"Aposentei! — {head}", html=html)
    _emit_bg("case.updated", {"user_id": user_id, **{k: v for k, v in entry.items() if k != "by"}})
    return {"ok": True}


# ---------------------------------------------------------------- Débito automático (PrevSempre / Banco Mercantil)
PREVSEMPRE_BLOCKED_UF = {"AC", "RO", "TO"}
DEBIT_STATUS = {
    "pendente": "Aguardando abrir a conta no Banco Mercantil",
    "conta_aberta": "Conta aberta — falta confirmar a autorização",
    "ativo": "Desconto automático ativo",
    "recusado": "Não foi possível ativar — pagamento por boleto",
    "boleto": "Pagamento por boleto",
}


class DebitAuthIn(BaseModel):
    method: str  # prevsempre | boleto
    uf: str = Field(min_length=2, max_length=2)
    own_account: bool
    legal_rep: bool = False
    bank_name: str = ""
    agency: str = ""
    account: str = ""
    subsistence_ok: bool
    authorize: bool


@api.get("/debit-authorization")
async def my_debit_auth(user=Depends(get_user)):
    d = await db.debit_auth.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if d:
        d["status_label"] = DEBIT_STATUS.get(d.get("status"), d.get("status"))
    return d


@api.post("/debit-authorization")
async def save_debit_auth(body: DebitAuthIn, req: Request, user=Depends(get_user)):
    uf = body.uf.upper()
    if body.method not in ("prevsempre", "boleto"):
        raise HTTPException(status_code=400, detail="metodo_invalido")
    if not (body.authorize and body.subsistence_ok):
        raise HTTPException(status_code=400, detail="precisa_autorizar")
    if not body.own_account:
        raise HTTPException(status_code=400, detail="conta_deve_ser_do_titular")
    if body.method == "prevsempre":
        if uf in PREVSEMPRE_BLOCKED_UF:
            raise HTTPException(status_code=400, detail="estado_nao_atendido")
        if body.legal_rep:
            raise HTTPException(status_code=400, detail="representante_legal_nao_atendido")
    doc = {
        "user_id": user["user_id"], "method": body.method, "uf": uf, "own_account": True, "legal_rep": body.legal_rep,
        "bank_name": "Banco Mercantil" if body.method == "prevsempre" else body.bank_name.strip()[:60],
        "agency": re.sub(r"[^\d-]", "", body.agency)[:10], "account": re.sub(r"[^\dXx-]", "", body.account)[:20],
        "subsistence_ok": True, "authorized_at": now_utc(), "ip": (req.headers.get("x-forwarded-for") or "").split(",")[0].strip() or None,
        "status": "pendente" if body.method == "prevsempre" else "boleto",
    }
    await db.debit_auth.update_one({"user_id": user["user_id"]}, {"$set": doc}, upsert=True)
    _emit_bg("debit.authorized", {k: v for k, v in doc.items() if k not in ("ip",)})
    doc["status_label"] = DEBIT_STATUS[doc["status"]]
    return doc


class DebitStatusIn(BaseModel):
    status: str


@api.put("/admin/clients/{user_id}/debit-authorization")
async def admin_debit_status(user_id: str, body: DebitStatusIn, admin=Depends(require_admin)):
    if body.status not in DEBIT_STATUS:
        raise HTTPException(status_code=400, detail="status_invalido")
    r = await db.debit_auth.update_one({"user_id": user_id}, {"$set": {"status": body.status, "status_by": admin["email"], "status_at": now_utc()}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    await _notify(user_id, "Pagamento dos honorários", DEBIT_STATUS[body.status], "billing")
    return {"ok": True, "status": body.status, "status_label": DEBIT_STATUS[body.status]}


@api.get("/case")
async def my_case(user=Depends(get_user)):
    c = await db.cases.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not c:
        return None
    c["status_label"] = CASE_STATUS.get(c.get("status"), c.get("status"))
    c["updates"] = list(reversed(c.get("updates", [])))[:20]
    return c


@api.get("/admin/clients/{user_id}/case")
async def admin_case(user_id: str, admin=Depends(require_admin)):
    return {"case": await db.cases.find_one({"user_id": user_id}, {"_id": 0}), "statuses": CASE_STATUS}


@api.get("/notifications")
async def my_notifications(user=Depends(get_user)):
    return await db.notifications.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).to_list(50)


@api.post("/notifications/read-all")
async def read_all_notifications(user=Depends(get_user)):
    await db.notifications.update_many({"user_id": user["user_id"], "read": False}, {"$set": {"read": True}})
    return {"ok": True}


async def _weekly_digest_once():
    cutoff = now_utc() - timedelta(days=7)
    async for c in db.cases.find({"$or": [{"last_weekly_at": {"$lt": cutoff}}, {"last_weekly_at": {"$exists": False}}]}, {"_id": 0}):
        u = await db.users.find_one({"user_id": c["user_id"]}, {"_id": 0})
        if not u:
            continue
        label = CASE_STATUS.get(c.get("status"), "Em andamento")
        last = (c.get("updates") or [{}])[-1]
        body = f"Situação atual: {label}." + (f" Última novidade: {last.get('text')}" if last.get("text") else "") + " Qualquer dúvida, toque em 'Preciso de ajuda' no app."
        await _notify(c["user_id"], "Resumo semanal do seu pedido", body, "weekly")
        html = (f"<table role='presentation' width='100%'><tr><td style='padding:24px;font-family:Arial,sans-serif;color:#13233F;font-size:17px'>"
                f"<h2 style='color:#1F3A68'>Resumo semanal do seu pedido</h2><p>Olá, {_esc(u.get('name') or '')}.</p>"
                f"<p><strong>Situação atual:</strong> {_esc(label)}</p>"
                + (f"<p><strong>Última novidade:</strong> {_esc(last.get('text') or '')}</p>" if last.get("text") else "")
                + (f"<p><strong>Protocolo:</strong> {_esc(c.get('protocolo') or '')}</p>" if c.get("protocolo") else "")
                + "<p>Abra o app Aposentei! para ver os detalhes. Nunca pedimos sua senha por e-mail.</p>"
                  "<p style='font-size:12px;color:#888'>Enviado pelo Aposentei!</p></td></tr></table>")
        try:
            await send_email(to=u["email"], subject=f"Aposentei! — {label}", html=html)
        except Exception as e:
            logger.warning("weekly email failed: %s", e)
        await db.cases.update_one({"user_id": c["user_id"]}, {"$set": {"last_weekly_at": now_utc()}})


async def _weekly_loop():
    while True:
        try:
            await _weekly_digest_once()
            await _nudge_once()
            await _plan_reminder_once()
            await _laudo_expire_once()
        except Exception as e:
            logger.error("weekly digest error: %s", e)
        await asyncio.sleep(3600)


async def _meeting_reminders_once():
    """E-mail + aviso no app ~1 hora antes de cada reunião, com o link para entrar (uma vez por reunião)."""
    now = now_utc()
    q = {"status": {"$nin": ["cancelado", "concluido"]}, "reminder_sent_at": None, "scheduled_at": {"$gt": now, "$lte": now + timedelta(minutes=65)}}
    while True:
        r = await db.appointments.find_one_and_update(q, {"$set": {"reminder_sent_at": now}})
        if not r:
            return
        when = r["scheduled_at"].replace(tzinfo=timezone.utc).astimezone(TZ).strftime("%H:%M")
        link = r.get("meet_link") or ""
        await _notify(r["user_id"], "Sua reunião começa em 1 hora", f"Às {when} você conversa com {r.get('lawyer_name') or 'nossa equipe'}. Toque em Minhas reuniões para entrar.", "meeting")
        u = await db.users.find_one({"user_id": r["user_id"]}, {"_id": 0, "email": 1, "name": 1, "phone": 1, "whatsapp": 1})
        await _phone_send((u or {}).get("whatsapp") or (u or {}).get("phone"), f"Sua reunião começa em 1 hora (às {when})." + (f" Link: {link}" if link.startswith("https://") else " Entre pelo app, em Minhas reuniões."), f"appt:{r['appointment_id']}:1h")
        if not (u and u.get("email")):
            continue
        btn = f"<p><a href='{_esc(link)}'>Entrar na reunião</a></p>" if link.startswith("https://") else "<p>O link estará no app, em Minhas reuniões.</p>"
        base = PUBLIC_BASE["url"]
        rsvp = ""
        if base:
            aid = r["appointment_id"]
            ok_url = f"{base}/api/appointments/{aid}/rsvp?a=confirm&s={_rsig('rconfirm', aid)}"
            re_url = f"{base}/api/appointments/{aid}/rsvp?a=reschedule&s={_rsig('rreschedule', aid)}"
            rsvp = f"<p><a href='{_esc(ok_url)}'>Confirmar presença</a> &nbsp;·&nbsp; <a href='{_esc(re_url)}'>Preciso remarcar</a></p>"
        try:
            await send_email(to=u["email"], subject=f"Lembrete: sua reunião é hoje às {when}",
                             html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>Sua reunião com {_esc(r.get('lawyer_name') or 'a equipe Aposentei!')} começa às <b>{when}</b> (horário de Brasília).</p>{btn}{rsvp}<p>Tenha em mãos seus documentos. Até já!</p><p>Equipe Aposentei!</p>")
        except Exception as e:
            logger.error("reminder email failed: %s", e)


async def _due_reminders_once():
    """E-mail 3 dias antes do vencimento de cada boleto em aberto (uma vez por boleto)."""
    target = (datetime.now(TZ).date() + timedelta(days=3)).isoformat()
    async for b in db.billings.find({"payments": {"$elemMatch": {"due_date": target, "status": "PENDING", "due_reminded": {"$ne": True}}}}, {"_id": 0, "user_id": 1, "payments": 1}):
        u = await db.users.find_one({"user_id": b["user_id"]}, {"_id": 0, "email": 1, "name": 1})
        for p in b["payments"]:
            if p.get("due_date") != target or p.get("status") != "PENDING" or p.get("due_reminded"):
                continue
            res = await db.billings.update_one({"user_id": b["user_id"], "payments": {"$elemMatch": {"asaas_payment_id": p["asaas_payment_id"], "due_reminded": {"$ne": True}}}},
                                               {"$set": {"payments.$.due_reminded": True}})
            if not res.modified_count:
                continue
            due = "/".join(reversed(target.split("-")))
            await _notify(b["user_id"], "Seu boleto vence em 3 dias", f"A parcela {p.get('installment_number') or ''} de {_brl(float(p.get('value') or 0))} vence em {due}. Veja em Meu financeiro.", "billing")
            if not (u and u.get("email")):
                continue
            link = p.get("bank_slip_url") or p.get("invoice_url") or ""
            btn = f"<p><a href='{_esc(link)}'>Ver e imprimir boleto</a></p>" if link.startswith("https://") else ""
            line = f"<p>Código de barras:<br><b>{_esc(p['digitable_line'])}</b></p>" if p.get("digitable_line") else ""
            with suppress(Exception):
                await send_email(to=u["email"], subject=f"Seu boleto vence em {due}",
                                 html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>Lembrete: a parcela {p.get('installment_number') or ''} de <b>{_brl(float(p.get('value') or 0))}</b> vence em <b>{due}</b>.</p>{line}{btn}<p>Se já pagou, desconsidere. Equipe Aposentei!</p>")


class _RsvpPage:
    @staticmethod
    def html(title: str, text: str) -> str:
        return ("<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
                f"<title>{_esc(title)}</title><style>body{{font-family:Arial,sans-serif;color:#111318;max-width:520px;margin:auto;padding:24px;text-align:center}}"
                "h1{font-size:26px}p{font-size:19px;line-height:1.5}.b{display:inline-block;background:#FFC928;border:3px solid #111318;border-radius:16px;padding:8px 14px;font-weight:900}</style>" + FIREBASE_TAG + "</head>"
                f"<body><p>{_logo_html(False, 44)}</p><h1>{_esc(title)}</h1><p>{_esc(text)}</p></body></html>")


@api.get("/appointments/{appt_id}/rsvp")
async def appointment_rsvp(appt_id: str, a: str = "", s: str = ""):
    from fastapi.responses import HTMLResponse
    if a not in ("confirm", "reschedule") or not _hmac.compare_digest(s, _rsig("r" + a, appt_id)):
        raise HTTPException(status_code=404, detail="not_found")
    r = await db.appointments.find_one_and_update({"appointment_id": appt_id}, {"$set": {"client_response": "confirmado" if a == "confirm" else "remarcar", "client_response_at": now_utc()}})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    if a == "confirm":
        return HTMLResponse(_RsvpPage.html("Presença confirmada!", "Obrigado. Na hora marcada, entre pelo link do e-mail ou pelo app, em Minhas reuniões."))
    await _notify(r["user_id"], "Pedido de remarcação recebido", "Escolha um novo horário no app: Minhas reuniões > Remarcar.", "meeting")
    cfg = await _get_config()
    if cfg.get("notify_email"):
        u = await db.users.find_one({"user_id": r["user_id"]}, {"_id": 0, "name": 1, "phone": 1, "email": 1}) or {}
        when = r["scheduled_at"].replace(tzinfo=timezone.utc).astimezone(TZ).strftime("%d/%m às %H:%M")
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Cliente pediu para remarcar — {u.get('name') or ''}",
                             html=f"<p><b>{_esc(u.get('name') or '')}</b> pediu para remarcar a reunião de {when}.</p><p>{_esc(u.get('phone') or '')} · {_esc(u.get('email') or '')}</p>")
    return HTMLResponse(_RsvpPage.html("Vamos remarcar", "Abra o app Aposentei!, toque em Minhas reuniões e depois em Remarcar para escolher o novo dia e horário."))


ZAPI = "https://api.z-api.io/instances/{i}/token/{t}"


def _zapi_creds(rec: Optional[dict] = None) -> Optional[tuple]:
    """WhatsApp sincronizado por QR code (Z-API): o do profissional, se ele conectou o dele; senão, o da equipe."""
    if rec and rec.get("zapi_instance_id") and rec.get("zapi_instance_token"):
        return rec["zapi_instance_id"], rec["zapi_instance_token"]
    if os.environ.get("ZAPI_INSTANCE_ID") and os.environ.get("ZAPI_INSTANCE_TOKEN"):
        return os.environ["ZAPI_INSTANCE_ID"], os.environ["ZAPI_INSTANCE_TOKEN"]
    return None


async def _zapi(method: str, path: str, creds: tuple, body: Optional[dict] = None) -> dict:
    async with httpx.AsyncClient(timeout=20) as hc:
        r = await hc.request(method, ZAPI.format(i=creds[0], t=creds[1]) + path, json=body, headers={"Client-Token": os.environ.get("ZAPI_CLIENT_TOKEN", "")})
    return r.json() if r.content else {}


async def _phone_send(phone: Optional[str], text: str, ref: str, rec: Optional[dict] = None):
    """WhatsApp para o cliente pelo número sincronizado (profissional ou equipe). Sem WhatsApp conectado, fica na fila (phone_outbox)."""
    d = re.sub(r"\D", "", phone or "")
    if len(d) < 10:
        return
    d = d if d.startswith("55") and len(d) >= 12 else "55" + d
    status, creds = "aguardando_whatsapp", _zapi_creds(rec)
    if creds:
        try:
            r = await _zapi("POST", "/send-text", creds, {"phone": d, "message": text})
            status = "enviado" if (r.get("zaapId") or r.get("messageId")) else "falhou"
        except Exception as e:
            logger.warning("zapi send: %s", e)
            status = "falhou"
    with suppress(Exception):
        await db.phone_outbox.insert_one({"ref": ref, "phone": d, "text": text, "status": status, "created_at": now_utc()})


class ZapiIn(BaseModel):
    instance_id: str = Field(min_length=8, max_length=64)
    instance_token: str = Field(min_length=8, max_length=64)


async def _wa_owner(user: dict) -> tuple:
    if user.get("role") == "admin":
        return None, None
    kind, coll, rec = await _pro_of(user)
    return coll, rec


@api.put("/whatsapp/instance")
async def wa_set_instance(body: ZapiIn, user=Depends(get_user)):
    """Profissional conecta o próprio WhatsApp (instância Z-API dele)."""
    coll, rec = await _wa_owner(user)
    if coll is None:
        raise HTTPException(status_code=400, detail="equipe_usa_configuracao")
    k = "lawyer_id" if "lawyer_id" in rec else "doctor_id"
    await coll.update_one({k: rec[k]}, {"$set": {"zapi_instance_id": body.instance_id.strip(), "zapi_instance_token": body.instance_token.strip()}})
    return {"ok": True}


@api.get("/whatsapp/qr")
async def wa_qr(user=Depends(get_user)):
    """Status do WhatsApp sincronizado e, se desconectado, o QR code para escanear (WhatsApp > Aparelhos conectados)."""
    if user.get("role") not in ("admin", "lawyer", "doctor"):
        raise HTTPException(status_code=403, detail="forbidden")
    _, rec = await _wa_owner(user)
    creds = _zapi_creds(rec) if rec is None or rec.get("zapi_instance_id") else None
    if not creds:
        return {"configured": False, "connected": False, "qr": None}
    try:
        st = await _zapi("GET", "/status", creds)
        if st.get("connected"):
            return {"configured": True, "connected": True, "qr": None}
        q = await _zapi("GET", "/qr-code/image", creds)
        return {"configured": True, "connected": False, "qr": q.get("value")}
    except Exception as e:
        logger.warning("zapi qr: %s", e)
        raise HTTPException(status_code=502, detail="whatsapp_indisponivel")


REMINDER_STEPS = (("3d", timedelta(days=3), "em 3 dias", timedelta(hours=48)), ("24h", timedelta(hours=24), "amanhã", timedelta(hours=1)), ("1h", timedelta(hours=1), "em 1 hora", timedelta(0)))


async def _session_reminders_once():
    """Lembretes por e-mail e celular 3 dias, 24 horas e 1 hora antes (o último reenvia o link) — agenda do profissional e reuniões do app."""
    now = now_utc()
    base = PUBLIC_BASE["url"] or os.environ.get("PUBLIC_URL", "")
    for key, delta, label, floor in REMINDER_STEPS:  # cada lembrete só vale dentro da sua janela (não manda os 3 juntos)
        # agenda privada do profissional (clientes de dentro ou de fora): só sessões pagas
        q = {"status": "pago", f"reminder_{key}_at": None, "slot_start": {"$gt": now + floor, "$lte": now + delta + timedelta(minutes=5)}}
        while (s := await db.pro_sessions.find_one_and_update(q, {"$set": {f"reminder_{key}_at": now}})):
            when = s["slot_start"].replace(tzinfo=timezone.utc).astimezone(TZ).strftime("%d/%m às %H:%M")
            link = f"{base}/api/sessao/{s['token']}" if key == "1h" else ""
            txt = f"Lembrete: a sua chamada de vídeo com {s.get('pro_name')} é {label} ({when})." + (f" Entre pelo link: {link}" if link else "")
            with suppress(Exception):
                await send_email(to=s["client_email"], subject=f"Lembrete: chamada com {s.get('pro_name')} {label}",
                                 html=f"<p>{_esc(txt.split(' Entre pelo link')[0])}</p>" + (f"<p><a href='{_esc(link)}'>Entrar na chamada</a></p>" if link else ""))
            await _phone_send(s.get("client_phone"), txt, f"pss:{s['session_id']}:{key}", await (db.lawyers if s["pro_kind"] == "lawyer" else db.doctors).find_one({f"{s['pro_kind']}_id": s["pro_id"]}, {"_id": 0}))
        if key == "1h":
            continue  # o lembrete de 1 hora das reuniões do app já existe (_meeting_reminders_once), com o link
        q = {"status": {"$nin": ["cancelado", "concluido"]}, f"reminder_{key}_at": None, "scheduled_at": {"$gt": now + max(floor, timedelta(hours=2)), "$lte": now + delta + timedelta(minutes=5)}}
        while (r := await db.appointments.find_one_and_update(q, {"$set": {f"reminder_{key}_at": now}})):
            when = r["scheduled_at"].replace(tzinfo=timezone.utc).astimezone(TZ).strftime("%d/%m às %H:%M")
            txt = f"Lembrete: a sua reunião com {r.get('lawyer_name') or 'o profissional'} é {label} ({when}). O link chega de novo 1 hora antes."
            await _notify(r["user_id"], f"Reunião {label}", txt, "meeting")
            u = await db.users.find_one({"user_id": r["user_id"]}, {"_id": 0, "email": 1, "phone": 1, "whatsapp": 1}) or {}
            if u.get("email"):
                with suppress(Exception):
                    await send_email(to=u["email"], subject=f"Lembrete: reunião {label}", html=f"<p>{_esc(txt)}</p>")
            await _phone_send(u.get("whatsapp") or u.get("phone"), txt, f"appt:{r['appointment_id']}:{key}")


async def _reminder_loop():
    while True:
        try:
            await _meeting_reminders_once()
            await _session_reminders_once()
            await _proc_autentique_poll_once()
            await _drive_share_once()
            await _integrity_trigger()
            await _cob.renovar_anuais(db)
            await _laudo_reminders_once()
            await _exam_reminders_once()
            await _laudo_sign_poll_once()
            await _doctor_active_once()
            await _med_deadline_once()
            await _due_reminders_once()
            await _retirement_alerts_once()
            await _sign_reminder_once()
            await _late_warning_once()
            await _accelerate_once()
            await _deletion_once()
            await _contrib_reminders_once()
            await _daily_summary_once()
            await _docs_reminders_once()
            await _legal_sla_once()
            await _legal_doc_reminders_once()
        except Exception as e:
            logger.error("reminder loop error: %s", e)
        await asyncio.sleep(300)


async def _docs_reminders_once():
    """Cliente que fez a análise ou contratou plano e ainda não enviou RG/CNH, CPF e comprovante: lembrete no app e por e-mail a cada 3 dias, até 5 vezes."""
    now = now_utc()
    uids = set(await db.adhesions.distinct("user_id")) | set(await db.triages.distinct("user_id", {"created_at": {"$gte": now - timedelta(days=60)}}))
    q = {"user_id": {"$in": list(uids)}, "role": {"$nin": ["admin", "doctor", "lawyer"]}, "is_demo": {"$ne": True}, "deletion_requested_at": None,
         "created_at": {"$lte": now - timedelta(days=1)}, "docs_reminder.count": {"$not": {"$gte": 5}},
         "$or": [{"docs_reminder.last_at": {"$exists": False}}, {"docs_reminder.last_at": {"$lte": now - timedelta(days=3)}}]}
    async for u in db.users.find(q, {"_id": 0, "user_id": 1, "name": 1, "email": 1, "docs_reminder": 1}).limit(200):
        missing = await _personal_docs_missing(u["user_id"])
        if not missing:
            continue
        n = int((u.get("docs_reminder") or {}).get("count") or 0)
        r = await db.users.update_one({"user_id": u["user_id"], "docs_reminder.count": n} if n else {"user_id": u["user_id"], "docs_reminder.count": {"$exists": False}},
                                      {"$set": {"docs_reminder.last_at": now, "docs_reminder.count": n + 1}})
        if not r.modified_count:
            continue
        falta = ", ".join(missing)
        body = f"Para preparar o seu pedido no INSS, ainda faltam: {falta}. É só tirar uma foto em Meus documentos."
        await _notify(u["user_id"], "📄 Faltam seus documentos", body, "docs")
        if u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="Aposentei! — faltam seus documentos para o pedido",
                                 html=f"<div style='font-family:Arial,sans-serif;font-size:17px;color:#111318;padding:20px'><h2 style='color:#1F5FD6'>Faltam seus documentos</h2>"
                                      f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>Para preparar o seu pedido no INSS, ainda precisamos de: <b>{_esc(falta)}</b>.</p>"
                                      "<p>Abra o app Aposentei! &gt; Meus documentos e tire uma foto de cada um. Leva menos de 2 minutos.</p><p>Equipe Aposentei!</p></div>")


CONTRIB_TEXTS = [
    "Pague a guia do INSS antes do bebê nascer: uma contribuição como segurada facultativa (11% do salário mínimo) já basta. Depois, envie a foto do comprovante no app.",
    "Lembrete: o pagamento do INSS precisa ser feito ANTES do parto para garantir o salário-maternidade. Já pagou? Envie a foto do comprovante em Meus documentos.",
    "Ainda não recebemos o comprovante da guia do INSS. Se precisar de ajuda para gerar a guia, fale com a nossa equipe pelo app.",
]


async def _contrib_reminders_once():
    """Gestante sem INSS nos últimos 12 meses (planos pagos): lembrar de pagar a guia e enviar o comprovante (a cada 3 dias, até 10 vezes)."""
    now = now_utc()
    async for u in db.users.find({"maternity_contrib.status": "pendente", "maternity_contrib.reminders": {"$lt": 10}}, {"_id": 0, "user_id": 1, "name": 1, "email": 1, "maternity_contrib": 1}):
        mc = u["maternity_contrib"]
        last = mc.get("last_at")
        if last and last.replace(tzinfo=timezone.utc) > now - timedelta(days=3):
            continue
        adh = await db.adhesions.find_one({"user_id": u["user_id"], "accepted": True}, {"_id": 0, "adhesion_id": 1, "rescinded_at": 1}, sort=[("accepted_at", DESCENDING)])
        if not adh or adh.get("rescinded_at"):
            continue  # só para quem contratou um plano pago
        if await db.documents.find_one({"user_id": u["user_id"], "kind": "guia_inss"}, {"_id": 1}):
            await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"maternity_contrib.status": "enviado"}})
            continue
        n = int(mc.get("reminders") or 0)
        r = await db.users.update_one({"user_id": u["user_id"], "maternity_contrib.reminders": n}, {"$set": {"maternity_contrib.last_at": now}, "$inc": {"maternity_contrib.reminders": 1}})
        if not r.modified_count:
            continue
        body = CONTRIB_TEXTS[min(n, len(CONTRIB_TEXTS) - 1)]
        await _notify(u["user_id"], "Pague o INSS antes do parto", body, "contrib")
        if u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="Aposentei! — pague o INSS antes do bebê nascer",
                                 html=f"<div style='font-family:Arial,sans-serif;font-size:17px;color:#111318;padding:20px'><h2 style='color:#1F5FD6'>Pague o INSS antes do parto</h2><p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Abra o app Aposentei! &gt; Meus documentos &gt; Comprovante de pagamento do INSS para enviar a foto.</p></div>")


NUDGE_TEXTS = [
    ("Seu direito está esperando por você", "Sua análise mostrou que você pode ter direito a {b}. Próximo passo: envie o seu CNIS (e o PPP, se tiver tempo especial) e confira tudo com a IA."),
    ("Ainda pensando? A gente te ajuda", "Muita gente desiste por achar complicado. Com o app é passo a passo, e a análise e o guia do pedido são grátis."),
    ("Última chamada da sua análise", "Seu resultado para {b} continua salvo. Toque para conferir seus documentos ou falar com um advogado ou médico do diretório."),
]


async def _debit_nudge_once():
    """Quem escolheu boleto: lembrar que o desconto automático é 10% mais barato (a cada 30 dias, até 3 vezes)."""
    now = now_utc()
    cfg = await _get_config()
    pct = cfg.get("debit_discount_pct") or 0
    if not pct:
        return
    async for d in db.debit_auth.find({"method": "boleto", "nudges": {"$not": {"$gte": 3}}}, {"_id": 0}):
        last = d.get("nudge_at")
        if last and last.replace(tzinfo=timezone.utc) > now - timedelta(days=30):
            continue
        r = await db.debit_auth.update_one({"user_id": d["user_id"], "method": "boleto", "nudge_at": last}, {"$set": {"nudge_at": now}, "$inc": {"nudges": 1}})
        if not r.modified_count:
            continue
        body = f"Sabia que pode pagar {pct}% menos? Troque o boleto pelo desconto automático no benefício e esqueça os boletos. Toque em Meu financeiro > Desconto automático."
        await _notify(d["user_id"], f"Pague {pct}% menos nas parcelas", body, "billing")
        u = await db.users.find_one({"user_id": d["user_id"]}, {"_id": 0, "email": 1, "name": 1})
        if u and u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject=f"Aposentei! — pague {pct}% menos nas parcelas",
                                 html=f"<div style='font-family:Arial,sans-serif;font-size:17px;color:#111318;padding:20px'><h2 style='color:#1F5FD6'>Pague {pct}% menos</h2><p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p></div>")


PLAN_REMINDERS = [
    ("Confira o seu CNIS e o seu PPP", "A IA confere cada requisito, mostra o que pode causar problema e como corrigir. Toque para começar."),
    ("Seus documentos estão em dia?", "Confira o que falta no seu pedido e envie pelo app."),
    ("Seu pedido pode começar hoje", "Use o guia grátis para pedir no Meu INSS e envie seus documentos pelo celular. Sem mensalidade e sem percentual dos atrasados."),
]


async def _plan_reminder_once():
    """Aviso no app (sininho) a cada 3 dias, no máximo 3 vezes, para quem ainda não contratou um plano."""
    now = now_utc()
    async for u in db.users.find({"role": {"$nin": ["admin", "doctor", "lawyer"]}, "plan_reminder_count": {"$not": {"$gte": len(PLAN_REMINDERS)}}, "created_at": {"$lte": now - timedelta(days=1)}},
                                 {"_id": 0, "user_id": 1, "plan_reminder_count": 1, "plan_reminder_at": 1}):
        last = u.get("plan_reminder_at")
        if last and last.replace(tzinfo=timezone.utc) > now - timedelta(days=3):
            continue
        if await db.adhesions.find_one({"user_id": u["user_id"]}, {"_id": 1}):
            continue
        i = int(u.get("plan_reminder_count") or 0)
        await _notify(u["user_id"], PLAN_REMINDERS[i][0], PLAN_REMINDERS[i][1], "plans")
        await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"plan_reminder_count": i + 1, "plan_reminder_at": now}})


async def _nudge_once():
    """Chamadas para quem teve análise positiva e ainda não contratou (até 3, a cada 4 dias)."""
    now = now_utc()
    async for u in db.users.find({"role": {"$nin": ["admin", "doctor", "lawyer"]}, "nudge_count": {"$not": {"$gte": len(NUDGE_TEXTS)}}}, {"_id": 0, "user_id": 1, "email": 1, "name": 1, "nudge_count": 1, "nudge_at": 1, "nudge_off": 1}):
        if u.get("nudge_off"):
            continue
        last = u.get("nudge_at")
        if last and last.replace(tzinfo=timezone.utc) > now - timedelta(days=4):
            continue
        t = await db.triages.find_one({"user_id": u["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)])
        if not t or not t.get("recommended_benefit") or t["created_at"].replace(tzinfo=timezone.utc) > now - timedelta(days=2):
            continue
        if await db.adhesions.find_one({"user_id": u["user_id"]}, {"_id": 1}):
            continue
        i = int(u.get("nudge_count") or 0)
        b = BENEFIT_INFO.get(t["recommended_benefit"], "um benefício do INSS")
        title, body = NUDGE_TEXTS[i][0], NUDGE_TEXTS[i][1].format(b=b)
        await _notify(u["user_id"], title, body, "nudge")
        with suppress(Exception):
            await send_email(to=u["email"], subject=f"Aposentei! — {title}",
                             html=f"<div style='font-family:Arial,sans-serif;font-size:17px;color:#13233F;padding:20px'><h2>{_esc(title)}</h2><p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Abra o app Aposentei! e veja sua análise.</p></div>")
        await db.users.update_one({"user_id": u["user_id"]}, {"$set": {"nudge_count": i + 1, "nudge_at": now}})
        _emit_bg("client.nudge", {"user_id": u["user_id"], "count": i + 1, "benefit": b})


@api.post("/admin/notifications/run-nudges")
async def admin_run_nudges(admin=Depends(require_admin)):
    await _nudge_once()
    await _plan_reminder_once()
    return {"ok": True, "sign_reminders": await _sign_reminder_once()}


@api.get("/triage/history")
async def triage_history(user=Depends(get_user)):
    rows = await db.triages.find({"user_id": user["user_id"]}, {"_id": 0, "triage_id": 1, "recommended_benefit": 1, "ai_explanation": 1, "ai_result": 1, "qa": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(20)
    for r in rows:
        ai = r.get("ai_result") or {}
        r["benefit_name"] = ai.get("benefit_name") or BENEFIT_INFO.get(r.get("recommended_benefit") or "")
        r["positive"] = bool(r.get("recommended_benefit")) and ai.get("elegivel") is not False
        r["ai_explanation"] = _sem_datas(r.get("ai_explanation"))  # análises antigas: sem data nem valor no gratuito
        r.pop("ai_result", None)
    return rows


@api.post("/admin/notifications/run-weekly")
async def admin_run_weekly(admin=Depends(require_admin)):
    await _weekly_digest_once()
    return {"ok": True}


# ---------------------------------------------------------------- Adhesion
ADH_FIELDS = ["rescinded_at", "adhesion_id", "with_lawyer", "plan", "price", "installments", "installment_value", "upgraded", "upgrade_installment_value", "accepted", "accepted_at", "promo_code", "promo_pct", "retro_pct"]


def _adh_out(doc: dict) -> AdhesionOut:
    d = dict(doc)
    d.setdefault("adhesion_id", f"adh_{d.get('user_id', '')[-8:]}")
    d["with_lawyer"] = bool(d.get("with_lawyer"))
    d.setdefault("plan", "juridico" if d.get("with_lawyer") else "guiado")
    d.setdefault("price", 0)
    d["installments"] = n = d.get("installments") or 12
    d.setdefault("installment_value", round(d["price"] / n, 2))
    return AdhesionOut(**{k: d[k] for k in ADH_FIELDS if k in d})


def _plan_terms(cfg: dict, benefit: str, lawyer: bool, maternity: bool = False) -> tuple:
    """(valor total, nº de parcelas) conforme o plano e o benefício."""
    if maternity:
        return float(cfg.get("price_maternity") or 1621), int(cfg.get("maternity_installments") or 1)
    if benefit == "auxilio_doenca":
        return (float(cfg.get("price_ad_lawyer") or 3242), int(cfg.get("ad_lawyer_installments") or 2)) if lawyer else (float(cfg.get("price_ad_self") or 1621), 1)
    return float(cfg["price_lawyer"] if lawyer else cfg["price_self"]), int(cfg["installments"])


async def _user_benefit(user_id: str) -> str:
    t = await db.triages.find_one({"user_id": user_id}, {"_id": 0, "recommended_benefit": 1}, sort=[("created_at", DESCENDING)])
    return (t or {}).get("recommended_benefit") or ""


async def _is_denied(user_id: str) -> bool:
    return bool(await db.cases.find_one({"user_id": user_id, "status": "indeferido"}, {"_id": 1}))


BENEFIT_DOCS = {
    "bpc": ["Login do Meu INSS (gov.br)", "CadÚnico atualizado (Folha Resumo do CRAS)", "RG ou CNH e CPF de todos da família", "Comprovante de residência", "Laudos médicos (se for por deficiência)"],
    "salario_maternidade": ["Certidão de nascimento (ou termo de guarda/adoção)", "RG ou CNH e CPF", "Carteira de trabalho (todas as páginas anotadas)", "CNIS (extrato do Meu INSS)", "Comprovante de residência", "Atestado médico (se afastou antes do parto)"],
    "pensao_morte": ["Certidão de óbito", "Certidão de casamento/união estável ou nascimento dos filhos", "RG ou CNH e CPF", "Documentos do falecido (CPF, carteira de trabalho)", "Comprovante de residência"],
    "auxilio_doenca": ["Laudo e atestado médico recentes (com CID)", "Exames e receitas", "RG ou CNH e CPF", "Carteira de trabalho (todas as páginas anotadas)", "CNIS (extrato do Meu INSS)", "Comprovante de residência"],
    "auxilio_acidente": ["Laudos e exames do acidente", "CAT (se foi no trabalho)", "RG ou CNH e CPF", "Carteira de trabalho (todas as páginas anotadas)", "CNIS (extrato do Meu INSS)"],
}
DEFAULT_DOCS = ["RG ou CNH e CPF", "Carteira de trabalho (todas as páginas anotadas)", "CNIS (extrato do Meu INSS)", "Comprovante de residência", "Laudos médicos (se tiver)"]


@api.get("/benefit-docs")
async def benefit_docs(user=Depends(get_user)):
    b = await _user_benefit(user["user_id"])
    return {"benefit": b, "benefit_name": BENEFIT_INFO.get(b, ""), "documents": BENEFIT_DOCS.get(b, DEFAULT_DOCS)}


async def _worked(user_id: str) -> bool:
    """Cliente disse na análise que já trabalhou com carteira ou contribuiu para o INSS."""
    t = await db.triages.find_one({"user_id": user_id}, {"_id": 0, "answers": 1}, sort=[("created_at", DESCENDING)])
    a = (t or {}).get("answers") or {}
    return bool(a.get("trabalhou_com_carteira")) or (a.get("anos_contribuicao") or 0) > 0


async def _needs_cnis(user_id: str) -> bool:
    return await _worked(user_id) and not await db.documents.find_one({"user_id": user_id, "kind": "cnis"}, {"_id": 1})


async def _is_diy(user_id: str) -> bool:
    """'Faça você mesmo': escolheu seguir sozinho — só recebe o guia dos sites oficiais."""
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "path_choice": 1})
    return (u or {}).get("path_choice") == "sozinho" and not await db.adhesions.find_one({"user_id": user_id, "rescinded_at": None}, {"_id": 1})


async def _doc_requirements(user_id: str) -> dict:
    """Documentos do pedido, separados em obrigatórios e opcionais, com o que já foi enviado."""
    b = await _user_benefit(user_id)
    worked = await _worked(user_id)
    req = ["rg", "comprovante"] + (["ctps", "cnis"] if worked else [])
    opt = ["cpf"]
    if b in ("auxilio_doenca", "aposentadoria_invalidez", "auxilio_acidente", "aposentadoria_pcd"):
        req.append("laudo"); opt += ["exame", "receita"]
    if b == "auxilio_acidente":
        opt.append("cat")
    if b == "bpc":
        req.append("cadunico"); opt += ["laudo", "exame"]
    if b == "pensao_morte":
        req.append("certidao_obito"); opt.append("certidao_casamento")
    if b == "salario_maternidade":
        req.append("certidao_nascimento"); opt.append("atestado")
    if b == "aposentadoria_especial":
        req.append("ppp")
    elif worked:
        opt.append("ppp")
    have = set(await db.documents.distinct("kind", {"user_id": user_id, "generated": {"$ne": True}}))

    def row(k, required):
        return {"kind": k, "title": KIND_LABEL.get(k, k), "required": required, "category": DOC_CATEGORY.get(k, "outros"),
                "done": any(x in have for x in SAME_KIND.get(k, (k,)))}
    required = [row(k, True) for k in dict.fromkeys(req)]
    optional = [row(k, False) for k in dict.fromkeys(opt) if k not in req]
    return {"benefit": b, "required": required, "optional": optional, "missing": [r["title"] for r in required if not r["done"]]}


@api.get("/doc-requirements")
async def doc_requirements(user=Depends(get_user)):
    return await _doc_requirements(user["user_id"])


@api.get("/pending")
async def pending_items(user=Depends(get_user)):
    """Pendências do cliente para mostrar na tela inicial."""
    if await _is_diy(user["user_id"]):
        return []  # "Faça você mesmo": sem pedido de documentos nem de senha, só o guia
    b = await _user_benefit(user["user_id"])
    adh = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 1})
    gov = _gov_get(user["user_id"])
    out = []
    if adh and not gov and not await db.documents.find_one({"user_id": user["user_id"], "kind": "cnis", "deleted_at": None}, {"_id": 1}):
        out.append({"key": "gov", "title": "Login do Meu INSS (opcional)", "text": "Se quiser que a nossa equipe faça o pedido por você, informe o seu login do Meu INSS (gov.br).", "route": "/govbr-account"})
    if adh:
        dr = await _doc_requirements(user["user_id"])
        if dr["missing"]:
            out.append({"key": "documentos", "title": "Documentos obrigatórios", "text": "Faltam: " + ", ".join(dr["missing"]) + ".", "route": "/documents"})
    if b in MEDICAL_BENEFITS and not await db.documents.find_one({"user_id": user["user_id"], "kind": {"$in": ["laudo", "atestado"]}}, {"_id": 1}):
        out.append({"key": "laudo", "title": "Enviar o laudo médico", "text": "Para analisar a doença, o acidente ou a deficiência, envie o laudo médico. Não tem laudo? Veja como conseguir.", "route": "/laudo"})
    if await _needs_cnis(user["user_id"]):
        out.append({"key": "cnis", "title": "Anexar o CNIS", "text": "Você informou que já trabalhou ou contribuiu. Envie o seu CNIS (extrato do INSS) para conferirmos o seu tempo.", "route": "/cnis"})
    if b == "bpc" and not await db.documents.find_one({"user_id": user["user_id"], "kind": "cadunico"}, {"_id": 1}):
        out.append({"key": "cadunico", "title": "CadÚnico atualizado", "text": "Para o BPC, envie a Folha Resumo do CadÚnico atualizada (pegue no CRAS).", "route": "/documents?kind=cadunico"})
    if adh:
        u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "declarations": 1})
        decl = (u or {}).get("declarations") or {}
        if any(k not in decl for k in _decl_needed(b)):
            out.append({"key": "declaracoes", "title": "Declarações para o INSS", "text": "Responda poucas perguntas para gerarmos as declarações que o INSS exige no seu pedido.", "route": "/declarations"})
        if b == "pensao_morte" and (decl.get("uniao") or {}).get("relacao") != "uniao_estavel" and not await db.documents.find_one({"user_id": user["user_id"], "kind": "certidao_casamento"}, {"_id": 1}):
            out.append({"key": "certidao_casamento", "title": "Certidão de casamento ou união estável", "text": "Envie a certidão de casamento. Se vivia em união estável, preencha a declaração em “Declarações para o INSS”.", "route": "/documents?kind=certidao_casamento"})
        if await db.documents.find_one({"user_id": user["user_id"], "kind": {"$in": list(SIGN_KINDS)}, "generated": True, "signed": {"$ne": True}}, {"_id": 1}):
            out.append({"key": "assinar", "title": "Assinar documentos", "text": "Há documentos do seu pedido esperando a sua assinatura. Toque para ler e assinar.", "route": "/sign"})
    seen = set()
    async for r in db.doc_requests.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).limit(10):
        for i in (await _doc_request_state(r))["items"]:
            if not i["received"] and i["kind"] not in seen:
                seen.add(i["kind"])
                out.append({"key": f"req_{i['kind']}", "title": i["label"], "text": "O advogado do seu caso pediu este documento. Toque para enviar.", "route": f"/documents?kind={i['kind']}"})
    return out


def _card_options(value: float, cfg: dict, promo_pct: float = 0) -> list:
    """1x com desconto; 2x/3x sem desconto e com juros do parcelamento (tabela Price) repassados ao cliente.
    Com código de desconto, vale só o maior: o cartão à vista só completa a diferença."""
    pct = float(cfg.get("card_discount_pct") or 0)
    if promo_pct:
        pct = round(max(0.0, (1 - (1 - max(pct, promo_pct) / 100) / (1 - promo_pct / 100)) * 100), 2)
    rate = float(cfg.get("card_interest_pct") or 0) / 100
    out = [{"n": 1, "total": round(value * (1 - pct / 100), 2), "installment": round(value * (1 - pct / 100), 2), "interest": 0.0, "discount_pct": pct}]
    for n in range(2, int(cfg.get("card_max_installments") or 3) + 1):
        pmt = value / n if rate <= 0 else value * rate / (1 - (1 + rate) ** -n)
        pmt = round(pmt, 2)
        out.append({"n": n, "total": round(pmt * n, 2), "installment": pmt, "interest": round(pmt * n - value, 2), "discount_pct": 0})
    return out


async def _open_payment(user_id: str, payment_id: str) -> tuple:
    b = await db.billings.find_one({"user_id": user_id, "payments.asaas_payment_id": payment_id}, {"_id": 0})
    row = next((p for p in (b or {}).get("payments", []) if p["asaas_payment_id"] == payment_id), None)
    if not row or row.get("status") not in ("PENDING", "OVERDUE"):
        raise HTTPException(status_code=404, detail="not_found")
    return b, row


@api.get("/billing/card/{payment_id}/options")
async def card_options(payment_id: str, user=Depends(get_user)):
    """Mostra antes de pagar: total no cartão à vista (com desconto) e parcelado (com juros)."""
    _, row = await _open_payment(user["user_id"], payment_id)
    base = float(row.get("original_value") or row["value"])
    return {"value": base, "options": _card_options(base, await _get_config(), await _promo_pct_of(user["user_id"]))}


class CardPayIn(BaseModel):
    installments: int = 1


@api.post("/billing/card/{payment_id}")
async def pay_with_card(payment_id: str, req: Request, body: Optional[CardPayIn] = None, user=Depends(get_user)):
    """Troca o boleto em aberto por um link de cartão de crédito: 1x com desconto ou 2x/3x com juros (cancela o boleto)."""
    b, row = await _open_payment(user["user_id"], payment_id)
    if row.get("billing_type") == "CREDIT_CARD":
        return {"url": row.get("invoice_url"), "value": row["value"]}
    if not (_asaas_on() and b.get("asaas_customer_id")):
        raise HTTPException(status_code=400, detail="cartao_indisponivel")
    cfg = await _get_config()
    opts = _card_options(float(row["value"]), cfg, await _promo_pct_of(user["user_id"]))
    opt = next((o for o in opts if o["n"] == (body.installments if body else 1)), None)
    if not opt:
        raise HTTPException(status_code=400, detail="parcelas_invalidas")
    due = max(row.get("due_date") or "", datetime.now(TZ).date().isoformat())
    desc = row.get("description") or "Aposentei!"
    payload = {"customer": b["asaas_customer_id"], "billingType": "CREDIT_CARD", "dueDate": due, "externalReference": user["user_id"]}
    if opt["n"] == 1:
        payload.update({"value": opt["total"], "description": f"{desc} (cartão à vista, {opt['discount_pct']:g}% de desconto)"})
    else:
        payload.update({"installmentCount": opt["n"], "totalValue": opt["total"], "description": f"{desc} (cartão em {opt['n']}x de {_brl(opt['installment'])}, com juros)"})
    p = await _asaas("POST", "/payments", payload)
    with suppress(Exception):
        await _asaas("DELETE", f"/payments/{payment_id}")
    new = {**row, **{k: v for k, v in _payment_row(p).items() if k != "installment_number"}, "value": opt["total"], "original_value": float(row["value"]),
           "card_installments": opt["n"], "billing_type": "CREDIT_CARD", "replaced": payment_id, "digitable_line": None, "bank_slip_url": None}
    await db.billings.update_one({"user_id": user["user_id"], "payments.asaas_payment_id": payment_id}, {"$set": {"payments.$": new}})
    return {"url": new.get("invoice_url"), "value": opt["total"], "installments": opt["n"]}


CNIS_RULES = (
    "Você é especialista em aposentadoria do INSS. Analise o CNIS do cliente e as funções que ele informou. "
    "1) Some o tempo de contribuição comum (anos, meses e dias), sem contar períodos repetidos (concomitantes), e calcule o tempo até 13/11/2019 e até hoje. "
    "2) TEMPO ESPECIAL: considere SOMENTE o enquadramento por CATEGORIA PROFISSIONAL dos Decretos 53.831/1964 (Quadro Anexo, item 2.0.0) e 83.080/1979 (Anexo II), "
    "e SOMENTE para períodos trabalhados até 28/04/1995 (Lei 9.032/95). Use apenas os vínculos que o cliente CONFIRMOU, comparando a função informada com a lista dos decretos "
    "(diga o código do decreto quando enquadrar). NÃO considere agentes nocivos, PPP ou LTCAT. Converta em tempo comum: homem x1,4; mulher x1,2. Se a função não estiver nos decretos, diga que não enquadra. "
    "3) Considerando o sexo, verifique TODAS as regras e diga se cumpre cada uma ou quanto falta: "
    "a) Direito adquirido até 13/11/2019 (35 anos homem / 30 anos mulher, sem idade mínima); "
    "b) Regra geral atual da EC 103/2019 (65 anos homem com 20 anos de contribuição — 15 se filiado antes da reforma; 62 anos mulher com 15 anos); "
    "c) Transição por pontos (idade + tempo; em 2026: 103 homem / 93 mulher, +1 por ano; mínimo 35/30 anos de contribuição); "
    "d) Transição idade mínima progressiva (em 2026: 64,5 homem / 59,5 mulher, +0,5 por ano; mínimo 35/30 anos); "
    "e) Pedágio 50% (só para quem em 13/11/2019 faltavam até 2 anos para 35/30; cumpre o tempo que faltava + 50% dele; sem idade mínima; com fator previdenciário); "
    "f) Pedágio 100% (60 anos homem / 57 mulher + 35/30 anos + 100% do tempo que faltava em 13/11/2019); "
    "g) Aposentadoria por idade de transição (mulher 62 anos / homem 65, 15 anos de contribuição). "
    "4) No fim, diga em linguagem MUITO simples qual regra é a melhor ou a mais perto e quanto tempo falta. Se o cliente ainda NÃO cumpre nenhuma regra, escreva claramente a DATA PROVÁVEL (dd/mm/aaaa) em que vai conseguir se aposentar e por qual regra, supondo que continue contribuindo sem parar. Nunca prometa aprovação. Máximo 350 palavras, sem tabelas. "
    "5) Na ÚLTIMA linha escreva exatamente: DATA_REGRA: dd/mm/aaaa | nome da regra — com a data em que o cliente completa a regra mais próxima (se já cumpre, use a data de hoje)."
)


async def _cnis_text(doc_id: str, user_id: str) -> str:
    import io
    from pypdf import PdfReader
    d = await db.documents.find_one({"doc_id": doc_id, "user_id": user_id}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="not_found")
    content, _ = await run_in_threadpool(_get_object_sync, d["storage_path"])
    try:
        text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(content)).pages)[:60000]
    except Exception:
        text = ""
    if len(text.strip()) < 200:
        raise HTTPException(status_code=400, detail="cnis_ilegivel")
    return text


async def _user_sexo(user_id: str) -> Optional[str]:
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "sexo": 1})
    t = await db.triages.find_one({"user_id": user_id}, {"_id": 0, "answers": 1}, sort=[("created_at", DESCENDING)])
    s = ((u or {}).get("sexo") or ((t or {}).get("answers") or {}).get("sexo") or "").upper()[:1]
    return s if s in ("M", "F") else None


CNIS_PERIODS_PROMPT = (
    "Você lê o CNIS (extrato do INSS). Liste cada vínculo/período de contribuição. Para cada um, informe empresa (ou 'Contribuinte individual'), "
    "início e fim (dd/mm/aaaa; fim vazio se em aberto), a ocupação/CBO se aparecer, e marque possivel_especial=true quando o período tiver dias até 28/04/1995 "
    "E a empresa ou ocupação sugerir uma categoria profissional dos Decretos 53.831/64 ou 83.080/79 (ex.: motorista de ônibus/caminhão, vigilante armado, eletricista, "
    "soldador, metalúrgico, mineiro, enfermagem, médico, dentista, tratorista, telefonista, bombeiro, ferroviário, químico, engenheiro). Diga o motivo em poucas palavras. "
    'Responda SOMENTE JSON: {"vinculos":[{"empresa":"","inicio":"","fim":"","ocupacao":"","possivel_especial":false,"motivo":""}]}'
)


@api.post("/cnis/periods/{doc_id}")
async def cnis_periods(doc_id: str, user=Depends(get_user)):
    """1ª etapa: IA lê os vínculos do CNIS e aponta os que podem ser tempo especial (para o cliente confirmar a função)."""
    text = await _cnis_text(doc_id, user["user_id"])
    try:
        raw = await _llm_send(CNIS_PERIODS_PROMPT, text)
        m = re.search(r"\{[\s\S]*\}", raw or "")
        vinculos = (json.loads(m.group(0)) if m else {}).get("vinculos") or []
    except Exception as e:
        logger.warning("cnis periods failed: %s", e)
        vinculos = []
    vinculos = [{k: (v.get(k) if k == "possivel_especial" else str(v.get(k) or "")) for k in ("empresa", "inicio", "fim", "ocupacao", "possivel_especial", "motivo")} for v in vinculos if isinstance(v, dict)][:80]
    for v in vinculos:
        v["possivel_especial"] = bool(v["possivel_especial"])
    await db.documents.update_one({"doc_id": doc_id}, {"$set": {"detected_type": "cnis", "cnis_periods": vinculos}})
    return {"doc_id": doc_id, "vinculos": vinculos, "sexo": await _user_sexo(user["user_id"])}


class CnisVinculoIn(BaseModel):
    empresa: str = ""
    inicio: str = ""
    fim: str = ""
    funcao: str = ""
    confirmado: bool = False


class CnisAnalyzeIn(BaseModel):
    sexo: Optional[str] = None
    vinculos: List[CnisVinculoIn] = []


@api.post("/cnis/analyze/{doc_id}")
async def cnis_analyze(doc_id: str, body: Optional[CnisAnalyzeIn] = None, user=Depends(get_user)):
    """2ª etapa: calcula tempo de contribuição e todas as regras de aposentadoria (tempo especial só por enquadramento)."""
    body = body or CnisAnalyzeIn()
    text = await _cnis_text(doc_id, user["user_id"])
    sexo = (body.sexo or "").upper()[:1]
    if sexo in ("M", "F"):
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"sexo": sexo}})
    else:
        sexo = await _user_sexo(user["user_id"])
    sexo_txt = {"M": "masculino", "F": "feminino"}.get(sexo or "", "não informado (mostre as regras para homem e para mulher)")
    funcs = "\n".join(f"- {v.empresa} ({v.inicio} a {v.fim or 'hoje'}): função '{v.funcao or 'não informada'}' — {'CONFIRMADO pelo cliente' if v.confirmado else 'não confirmado (não considerar especial)'}"
                      for v in body.vinculos[:80]) or "O cliente não informou funções (não considere tempo especial)."
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "birth_date": 1, "nascimento": 1})
    prompt = (f"{CNIS_RULES}\n\nSexo do cliente: {sexo_txt}. Data de nascimento (se houver no CNIS ou aqui): {(u or {}).get('nascimento') or (u or {}).get('birth_date') or 'veja no CNIS'}. "
              f"Data de hoje: {datetime.now(TZ).strftime('%d/%m/%Y')}.\n\nFunções informadas pelo cliente:\n{funcs}\n\nCNIS:\n{text}")
    await db.documents.update_one({"doc_id": doc_id}, {"$set": {"detected_type": "cnis", "cnis_functions": [v.model_dump() for v in body.vinculos[:80]]}})
    gen = _cnis_stream(user["user_id"], f"cnis_{doc_id}_{uuid.uuid4().hex[:6]}", prompt)
    return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


async def _cnis_stream(user_id: str, session_id: str, prompt: str):
    """Repassa o texto da IA e guarda a data em que o cliente completa a regra mais próxima (aviso no dia)."""
    buf = ""
    async for chunk in _stream_claude(session_id, prompt):
        if chunk.startswith("data: ") and "[DONE]" not in chunk:
            buf += chunk[6:].rstrip("\n").replace("\\n", "\n")
        yield chunk
    m = re.search(r"DATA_REGRA:\s*(\d{2})/(\d{2})/(\d{4})\s*\|?\s*([^\n]*)", buf)
    if not m:
        return
    with suppress(Exception):
        d = date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        today = datetime.now(TZ).date().isoformat()
        await db.retirement_alerts.update_one({"user_id": user_id}, {"$set": {"user_id": user_id, "date": d, "rule": m.group(4).strip()[:120],
                                              "notified": d <= today, "updated_at": now_utc()}}, upsert=True)
        await db.adhesions.update_many({"user_id": user_id, "rescinded_at": None, "scheduled_for": {"$ne": None}}, {"$set": {"scheduled_for": d}})


async def _retirement_alerts_once():
    today = datetime.now(TZ).date().isoformat()
    async for a in db.retirement_alerts.find({"notified": False, "date": {"$lte": today}}, {"_id": 0}):
        r = await db.retirement_alerts.update_one({"user_id": a["user_id"], "notified": False}, {"$set": {"notified": True, "notified_at": now_utc()}})
        if not r.modified_count:
            continue
        body = f"Pelas contas do seu CNIS, hoje você completa a regra “{a.get('rule') or 'de aposentadoria'}”. " + (
            "Como você deixou contratado, nossa equipe vai conferir a documentação e apresentar o seu pedido. Acompanhe pelo app." if a.get("prebooked")
            else "Já dá para pedir a sua aposentadoria! Abra o app para dar o próximo passo.")
        await _notify(a["user_id"], "🎉 Chegou o dia da sua aposentadoria", body, "info")
        u = await db.users.find_one({"user_id": a["user_id"]}, {"_id": 0, "email": 1, "name": 1})
        if u and u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="Hoje você pode pedir a sua aposentadoria", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Equipe Aposentei!</p>")


MEUINSS_AUTH_VERSION = "2026-12-v1"


def _trusted_ip(req: Request) -> Optional[str]:
    """IP do cliente: o último salto do X-Forwarded-For é o gravado pelo proxy da plataforma (os anteriores podem ser forjados)."""
    hops = [h.strip() for h in (req.headers.get("x-forwarded-for") or "").split(",") if h.strip()]
    return hops[-1] if hops else (req.client.host if req.client else None)


def _meuinss_auth_text(u: dict) -> str:
    """Autorização de uso do Meu INSS em nome do cliente, para a emissão do CNIS contratada."""
    cpf = re.sub(r"\D", "", u.get("cpf") or "")
    cpf_fmt = f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}" if len(cpf) == 11 else "informado no cadastro"
    return (f"AUTORIZAÇÃO DE USO DO MEU INSS EM MEU NOME\n\n"
            f"Eu, {u.get('name') or 'titular da conta'}, CPF {cpf_fmt}, autorizo a plataforma Aposentei! a acessar o sistema Meu INSS (gov.br) em meu nome, "
            "com o login e a senha que eu mesmo informei, com a finalidade única de emitir e baixar o meu Extrato Previdenciário (CNIS) e anexá-lo ao meu cadastro no app.\n\n"
            "Declaro que: (1) o acesso é feito só para essa finalidade, sem fazer pedidos, alterar dados, cadastrar contas bancárias ou praticar qualquer outro ato em meu nome; "
            "(2) a senha fica guardada com criptografia, só pelo tempo necessário para a emissão, e é apagada depois; "
            "(3) posso cancelar esta autorização a qualquer momento, excluindo o login no app antes da emissão; "
            "(4) recomendo trocar a minha senha do gov.br depois que o CNIS for anexado; "
            "(5) esta autorização foi aceita eletronicamente, com registro de data, hora e endereço IP, e tem a mesma validade de uma assinatura, nos termos da MP 2.200-2/2001 e da Lei 14.063/2020.")


class MeuInssAuthIn(BaseModel):
    accepted: bool


@api.post("/cnis/support/authorize")
async def cnis_support_authorize(body: MeuInssAuthIn, req: Request, user=Depends(get_user)):
    """Depois de pagar a emissão do CNIS, o cliente assina (aceite eletrônico) a autorização de uso do Meu INSS em seu nome. Sem ela, a emissão não é feita."""
    if not body.accepted:
        raise HTTPException(status_code=400, detail="aceite_obrigatorio")
    s = await db.cnis_support.find_one({"user_id": user["user_id"], "status": "pago"}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    if not s:
        raise HTTPException(status_code=409, detail="sem_pedido_pago")
    if s.get("authorization"):
        return s["authorization"]
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "name": 1, "cpf": 1})
    text = _meuinss_auth_text(u or {})
    auth = {"version": MEUINSS_AUTH_VERSION, "at": now_utc(), "ip": _trusted_ip(req),
            "user_agent": (req.headers.get("user-agent") or "")[:200], "text": text, "sha256": _hashlib.sha256(text.encode()).hexdigest()}
    r = await db.cnis_support.update_one({"asaas_payment_id": s["asaas_payment_id"], "authorization": None}, {"$set": {"authorization": auth}})
    if not r.modified_count:  # duas assinaturas ao mesmo tempo: vale a primeira
        return (await db.cnis_support.find_one({"asaas_payment_id": s["asaas_payment_id"]}, {"_id": 0, "authorization": 1}))["authorization"]
    _notify_admin_bg("Autorização do Meu INSS assinada", [f"Cliente {(u or {}).get('name') or user['user_id']} assinou a autorização. A emissão do CNIS está liberada."])
    return auth


CNIS_SUPPORT_STATUS = {"aguardando_pagamento": "Aguardando pagamento", "pago": "Pago — aguardando a autorização ou a emissão", "cnis_anexado": "CNIS anexado pela equipe", "cancelado": "Cancelado"}


@api.get("/cnis/support")
async def cnis_support_status(user=Depends(get_user)):
    s = await db.cnis_support.find_one({"user_id": user["user_id"], "status": {"$ne": "cancelado"}}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    if s and s["status"] == "aguardando_pagamento" and _asaas_on():
        with suppress(Exception):  # baixa automática mesmo sem o aviso (webhook) do Asaas
            p = await _asaas("GET", f"/payments/{s['asaas_payment_id']}")
            if p.get("status") in PAID_STATUSES:
                await _cnis_mark_paid(s["asaas_payment_id"])
                s["status"] = "pago"
    alert = await db.retirement_alerts.find_one({"user_id": user["user_id"]}, {"_id": 0, "date": 1, "rule": 1, "notified": 1, "prebooked": 1})
    if alert:
        alert["future"] = alert["date"] > datetime.now(TZ).date().isoformat()
        alert["has_adhesion"] = bool(await db.adhesions.find_one({"user_id": user["user_id"], "rescinded_at": None}, {"_id": 1}))
    gov = _gov_get(user["user_id"])
    _sw = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "special_work": 1})
    auth_text = None
    if s and s["status"] == "pago" and not s.get("authorization"):
        auth_text = _meuinss_auth_text(await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "name": 1, "cpf": 1}) or {})
    if s and (s.get("authorization") or {}).get("at"):
        s["authorization"]["at"] = _aware(s["authorization"]["at"]).isoformat()
    return {"support": s, "gov_saved": bool(gov), "gov_login": (gov or {}).get("login"), "sexo": await _user_sexo(user["user_id"]), "alert": alert, "special_work": (_sw or {}).get("special_work"),
            "auth_text": auth_text}


async def _cnis_mark_paid(payment_id: str):
    c = await db.cnis_support.find_one_and_update({"asaas_payment_id": payment_id, "status": "aguardando_pagamento"}, {"$set": {"status": "pago", "paid_at": now_utc()}})
    if c:
        await _notify(c["user_id"], "💛 Pagamento da emissão do CNIS recebido", "Falta só um passo: abra “CNIS” no app e assine a autorização de uso do Meu INSS em seu nome. Sem ela, a emissão não é feita.", "billing")


@api.post("/cnis/support")
async def cnis_support(req: Request, user=Depends(get_user)):
    """Cliente não conseguiu emitir o CNIS: cobrança de R$ 100 (boleto, cartão ou PIX) para a equipe emitir com o login do Meu INSS."""
    cfg = await _get_config()
    value = float(cfg.get("price_cnis_support") or 100)
    gov = _gov_get(user["user_id"])
    if not gov:
        raise HTTPException(status_code=400, detail="gov_obrigatorio")
    prev = await db.cnis_support.find_one({"user_id": user["user_id"], "status": {"$in": ["aguardando_pagamento", "pago"]}}, {"_id": 0})
    if prev:
        return prev
    if not _asaas_on():
        raise HTTPException(status_code=400, detail="pagamento_indisponivel")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not u.get("cpf"):
        digits = re.sub(r"\D", "", gov.get("login") or "")
        if len(digits) != 11:
            raise HTTPException(status_code=400, detail="cpf_obrigatorio")
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"cpf": digits}})
        u["cpf"] = digits
    cust = await _asaas_customer(u)
    p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "UNDEFINED", "value": value, "dueDate": (datetime.now(TZ).date() + timedelta(days=3)).isoformat(),
                                           "description": "Aposentei! — Apoio para emitir o CNIS", "externalReference": user["user_id"]})
    doc = {"user_id": user["user_id"], "asaas_payment_id": p["id"], "value": value, "invoice_url": p.get("invoiceUrl"), "status": "aguardando_pagamento", "created_at": now_utc()}
    await db.cnis_support.insert_one(dict(doc))
    await _notify(user["user_id"], "Pedido de apoio para o CNIS", "Assim que o pagamento for confirmado, nossa equipe entra no Meu INSS, emite o seu CNIS e coloca aqui no app.", "billing")
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Apoio CNIS solicitado — {u.get('name') or ''}", html=f"<p>{_esc(u.get('name') or '')} pediu apoio para emitir o CNIS (R$ {value:.2f}). Login do Meu INSS já cadastrado no painel.</p>")
    doc.pop("_id", None)
    return doc


# ---------------------------------------------------------------- Guia do INSS gerada pela equipe (R$ 50)
class GuiaSupportIn(BaseModel):
    cpf: Optional[str] = None


async def _guia_mark_paid(payment_id: str):
    g = await db.guia_support.find_one_and_update({"asaas_payment_id": payment_id, "status": "aguardando_pagamento"}, {"$set": {"status": "pago", "paid_at": now_utc()}})
    if g:
        await _notify(g["user_id"], "💛 Pagamento da guia recebido", "Obrigado! Nossa equipe vai gerar a sua guia do INSS e colocar aqui no app.", "billing")
        _notify_admin_bg("Gerar guia do INSS (paga)", [f"Cliente: {g.get('name') or '-'}", "Gerar a guia como segurada facultativa e anexar na ficha da cliente."])


@api.get("/contato/whatsapp")
async def sales_whatsapp(user=Depends(get_user)):
    """Link do WhatsApp do time comercial: só para quem já fez a análise; o número não fica no app."""
    if not await db.triages.find_one({"user_id": user["user_id"]}, {"_id": 1}):
        raise HTTPException(status_code=403, detail="faca_a_analise")
    num = os.environ.get("SALES_WHATSAPP", "5591988065060")
    return {"url": f"https://wa.me/{num}?text={quote('Olá! Fiz a análise no Aposentei! e tenho dúvidas sobre os planos.')}"}


@api.get("/guia/support")
async def guia_support_status(user=Depends(get_user)):
    g = await db.guia_support.find_one({"user_id": user["user_id"], "status": {"$ne": "cancelado"}}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    if g and g["status"] == "aguardando_pagamento" and _asaas_on():
        with suppress(Exception):
            p = await _asaas("GET", f"/payments/{g['asaas_payment_id']}")
            if p.get("status") in PAID_STATUSES:
                await _guia_mark_paid(g["asaas_payment_id"])
                g["status"] = "pago"
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "cpf": 1})
    return {"support": g, "has_cpf": bool((u or {}).get("cpf"))}


@api.post("/guia/support")
async def guia_support(body: GuiaSupportIn, user=Depends(get_user)):
    """Cliente prefere que a equipe gere a guia do INSS: cobrança de R$ 50 (boleto, cartão ou PIX)."""
    prev = await db.guia_support.find_one({"user_id": user["user_id"], "status": {"$in": ["aguardando_pagamento", "pago"]}}, {"_id": 0})
    if prev:
        return prev
    if not _asaas_on():
        raise HTTPException(status_code=400, detail="pagamento_indisponivel")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not u.get("cpf"):
        digits = re.sub(r"\D", "", body.cpf or "")
        if len(digits) != 11:
            raise HTTPException(status_code=400, detail="cpf_obrigatorio")
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"cpf": digits}})
        u["cpf"] = digits
    value = float((await _get_config()).get("price_guia_support") or 50)
    cust = await _asaas_customer(u)
    p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "UNDEFINED", "value": value, "dueDate": (datetime.now(TZ).date() + timedelta(days=2)).isoformat(),
                                           "description": "Aposentei! — Guia do INSS gerada pela equipe", "externalReference": user["user_id"]})
    doc = {"user_id": user["user_id"], "name": u.get("name"), "asaas_payment_id": p["id"], "value": value, "invoice_url": p.get("invoiceUrl"), "status": "aguardando_pagamento", "created_at": now_utc()}
    await db.guia_support.insert_one(dict(doc))
    await _notify(user["user_id"], "Pedido da guia do INSS", "Assim que o pagamento for confirmado, nossa equipe gera a sua guia do INSS e coloca aqui no app.", "billing")
    doc.pop("_id", None)
    return doc


@api.post("/admin/clients/{user_id}/guia")
async def admin_attach_guia(user_id: str, file: UploadFile = File(...), admin=Depends(require_admin)):
    """Equipe anexa a guia do INSS gerada (PDF ou imagem); a cliente é avisada para pagar antes do parto."""
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty_file")
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="arquivo_grande")
    if data.startswith(b"%PDF"):
        ext, ctype = "pdf", "application/pdf"
    elif data[:3] == b"\xff\xd8\xff":
        ext, ctype = "jpg", "image/jpeg"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        ext, ctype = "png", "image/png"
    else:
        raise HTTPException(status_code=400, detail="formato_invalido")
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    result = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{user_id}/{doc_id}.{ext}", data, ctype)
    doc = {"doc_id": doc_id, "user_id": user_id, "kind": "outros", "filename": file.filename or f"guia_inss.{ext}", "storage_path": result["path"], "size": len(data),
           "content_type": ctype, "created_at": now_utc(), "analysis": "Guia do INSS para pagar (gerada pela equipe Aposentei!). Pague antes do bebê nascer e depois envie o comprovante.",
           "detected_type": "guia_para_pagar", "uploaded_by": admin["email"]}
    await db.documents.insert_one(dict(doc))
    asyncio.create_task(_drive_save_document(u, dict(doc), data))
    await db.guia_support.update_one({"user_id": user_id, "status": "pago"}, {"$set": {"status": "guia_anexada", "doc_id": doc_id, "attached_at": now_utc()}})
    body = "Sua guia do INSS está pronta em Meus documentos. Pague antes do bebê nascer (até o vencimento) e depois envie a foto do comprovante no app."
    await _notify(user_id, "🧾 Sua guia do INSS chegou", body, "contrib")
    if u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="Sua guia do INSS está pronta no Aposentei!", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Equipe Aposentei!</p>")
    return {"doc_id": doc_id}


# Texto do WhatsApp por benefício: o que mais pesa em cada caso.
BENEFIT_PITCH = {
    "bpc": "No BPC/LOAS o INSS confere a renda da família e o CadÚnico com lupa, e muitos pedidos são negados por isso. Nós montamos o grupo familiar certo, conferimos o CadÚnico e os laudos",
    "auxilio_doenca": "No auxílio por incapacidade tudo depende da perícia. Nós organizamos os laudos e exames, preparamos você para a perícia e acompanhamos o resultado",
    "auxilio_acidente": "No auxílio-acidente o INSS costuma negar dizendo que não ficou sequela. O advogado junta as provas do acidente, a CAT e os laudos, e ainda cobra os atrasados",
    "aposentadoria_invalidez": "Na aposentadoria por incapacidade a perícia é decisiva. Nós organizamos laudos e exames e acompanhamos de perto, com recurso se for preciso",
    "aposentadoria_pcd": "Na aposentadoria da pessoa com deficiência o INSS avalia o grau da deficiência. Nós preparamos os laudos e a documentação para a avaliação médica e social",
    "salario_maternidade": "No salário-maternidade um detalhe de data ou de contribuição faz o pedido ser negado. Nós conferimos tudo, ajudamos com a guia do INSS e pedimos no tempo certo",
    "pensao_morte": "Na pensão por morte é preciso provar a dependência e a qualidade de segurado. Nós reunimos as provas e cuidamos do pedido",
}
DEFAULT_PITCH = "Na aposentadoria, cada período de trabalho conta. Nós conferimos o CNIS, corrigimos vínculos que faltam e calculamos a melhor regra para você"


async def _followup_candidates() -> list:
    """Fez a análise há mais de 1 dia (até 30), ainda não fez o pedido e tem telefone -> equipe chama no WhatsApp com um toque."""
    adh_users = set(await db.adhesions.distinct("user_id"))
    latest = {}
    async for tr in db.triages.find({"created_at": {"$gte": now_utc() - timedelta(days=30)}}, {"_id": 0, "user_id": 1, "created_at": 1, "recommended_benefit": 1}).sort("created_at", DESCENDING).limit(3000):
        latest.setdefault(tr["user_id"], tr)  # só a análise mais recente de cada cliente
    cutoff = now_utc() - timedelta(days=1)
    cand = {u: t for u, t in latest.items() if u not in adh_users and t["created_at"].replace(tzinfo=timezone.utc) <= cutoff}
    fus = {u["user_id"]: u for u in await db.users.find({"user_id": {"$in": list(cand)}, "role": {"$nin": ["admin", "doctor", "lawyer"]}, "is_demo": {"$ne": True}, "deletion_requested_at": None},
                                                         {"_id": 0, "user_id": 1, "name": 1, "phone": 1, "whatsapp": 1}).to_list(3000)}
    out = []
    for uid, tr in cand.items():
        fu = fus.get(uid)
        ph = _clean_phone((fu or {}).get("whatsapp") or (fu or {}).get("phone"))
        if not ph:
            continue
        key = tr.get("recommended_benefit") or ""
        bname = BENEFIT_INFO.get(key, "") or "o seu benefício"
        first = ((fu.get("name") or "").split() or [""])[0]
        pitch = BENEFIT_PITCH.get(key) or DEFAULT_PITCH
        legal = " No Apoio Jurídico, um advogado cuida do recurso e da Justiça, se preciso." if key not in ("auxilio_acidente",) else ""
        msg = (f"Olá, {first}! Aqui é da equipe Aposentei! Vimos que você fez a análise para {bname}. Ficou alguma dúvida? "
               f"{pitch}.{legal} E você só paga se o benefício for concedido. Quer que eu explique como funciona o acompanhamento personalizado?")
        out.append({"task_id": f"followup:{uid}", "type": "followup", "user_id": uid, "at": tr["created_at"], "detail": f"Fez a análise ({bname}) e ainda não fez o pedido.",
                    "wa": f"https://wa.me/55{ph}?text={quote(msg)}", "name": fu.get("name"), "phone": ph, "benefit_name": bname})
    return out


async def _daily_summary_once():
    """Às 20h (Brasília), uma vez por dia: e-mail à equipe com cadastros, análises e quem chamar no WhatsApp."""
    now_local = datetime.now(TZ)
    if now_local.hour < 20:
        return
    day = now_local.date().isoformat()
    r = await db.app_state.update_one({"_id": "daily_summary", "day": {"$ne": day}}, {"$set": {"day": day, "at": now_utc()}}, upsert=False)
    if not r.modified_count:
        if await db.app_state.find_one({"_id": "daily_summary"}):
            return
        try:
            await db.app_state.insert_one({"_id": "daily_summary", "day": day, "at": now_utc()})
        except Exception:
            return
    cfg = await _get_config()
    if not cfg.get("notify_email"):
        return
    start = datetime.combine(now_local.date(), datetime.min.time(), tzinfo=TZ).astimezone(timezone.utc)
    q = {"created_at": {"$gte": start}}
    users = await db.users.find({**q, "role": {"$nin": ["admin", "doctor", "lawyer"]}}, {"_id": 0, "name": 1, "email": 1, "phone": 1, "source": 1}).to_list(500)
    tris = await db.triages.find(q, {"_id": 0, "user_id": 1, "recommended_benefit": 1}).to_list(500)
    names = {u["user_id"]: u.get("name") for u in await db.users.find({"user_id": {"$in": [t["user_id"] for t in tris]}}, {"_id": 0, "user_id": 1, "name": 1}).to_list(500)}
    adhs = await db.adhesions.count_documents({"accepted_at": {"$gte": start}})
    done = {t["task_id"] for t in await db.task_done.find({"task_id": {"$regex": "^followup:"}}, {"_id": 0, "task_id": 1}).to_list(5000)}
    fups = [f for f in await _followup_candidates() if f["task_id"] not in done]
    def li(rows):
        return "".join(f"<li>{x}</li>" for x in rows) or "<li>Nenhum</li>"
    rows_u = [_esc(f"{u.get('name') or '-'} — {u.get('phone') or 'sem telefone'} — origem: {u.get('source') or 'direto'}") for u in users]
    rows_t = [_esc(f"{names.get(t['user_id']) or 'Cliente'} — {BENEFIT_INFO.get(t.get('recommended_benefit') or '', '') or 'sem resultado'}") for t in tris]
    rows_f = [f"{_esc(f.get('name') or 'Cliente')} — {_esc(f['benefit_name'])} — <a href='{f['wa']}'>abrir conversa com a mensagem pronta</a>" for f in fups[:50]]
    html = (f"<div style='font-family:Arial,sans-serif;font-size:16px;color:#111318'><h2 style='color:#1F5FD6'>Resumo do dia — {now_local.strftime('%d/%m/%Y')}</h2>"
            f"<p><b>{len(users)}</b> cadastro(s) · <b>{len(tris)}</b> análise(s) · <b>{adhs}</b> plano(s) contratado(s) · <b>{len(fups)}</b> para chamar no WhatsApp</p>"
            f"<h3>Novos cadastros</h3><ul>{li(rows_u)}</ul><h3>Análises feitas hoje</h3><ul>{li(rows_t)}</ul>"
            f"<h3>Chamar no WhatsApp (fizeram a análise e não contrataram)</h3><ul>{li(rows_f)}</ul>"
            "<p style='color:#555'>Depois de enviar, marque a tarefa como feita no painel da equipe.</p></div>")
    with suppress(Exception):
        await send_email(to=cfg["notify_email"], subject=f"Aposentei! — resumo do dia {now_local.strftime('%d/%m')}", html=html)


TASK_LABELS = {"protocolo_srv": "Pedido automatizado no Meu INSS (apoio à automação)", "denuncia": "Analisar denúncia no chat", "exclusao": "Concluir exclusão de conta pedida pelo cliente (prazo de 7 dias)", "protocolo": "Protocolar o pedido no INSS", "cnis": "Emitir o CNIS no Meu INSS e anexar", "guia": "Gerar a guia do INSS e enviar à cliente", "followup": "Chamar no WhatsApp: dúvidas e acompanhamento personalizado", "rescisao": "Cancelar/desistir do pedido no INSS (rescisão)",
               "reuniao": "Confirmar advogado da reunião", "debito": "Cadastrar desconto automático na PrevSempre",
               "ppp": "Conferir e liberar a análise do PPP", "docs_pedidos": "Analisar documentos pedidos pelo advogado (PPP/contratos)",
               "denuncia_ia": "Analisar resposta denunciada pelo cliente"}


@api.get("/admin/tasks")
async def admin_tasks(admin=Depends(require_admin)):
    """Tarefas compradas e pendentes, da mais antiga para a mais nova."""
    done = {t["task_id"] for t in await db.task_done.find({}, {"_id": 0, "task_id": 1}).to_list(5000)}
    out = []
    cases = {c["user_id"]: c.get("status") for c in await db.cases.find({}, {"_id": 0, "user_id": 1, "status": 1}).to_list(5000)}
    async for a in db.adhesions.find({"rescinded_at": None}, {"_id": 0}).sort("accepted_at", ASCENDING):
        if cases.get(a["user_id"]) in (None, "em_preparacao"):
            sched = a.get("scheduled_for") if (a.get("scheduled_for") or "") > datetime.now(TZ).date().isoformat() else None
            out.append({"task_id": f"protocolo:{a['adhesion_id']}", "type": "protocolo", "user_id": a["user_id"],
                        "at": datetime.fromisoformat(sched).replace(tzinfo=TZ) if sched else a.get("accepted_at"),
                        "detail": ("Apoio Jurídico" if a.get("with_lawyer") else "Salário-Maternidade" if a.get("plan") == "maternidade" else "Equipe de Suporte Administrativo")
                        + (f" — AGENDADO: protocolar a partir de {'/'.join(reversed(sched.split('-')))} (data provável da aposentadoria)" if sched else "")})
    async for o in db.ppp_analyses.find({"status": "pago"}, {"_id": 0}):
        out.append({"task_id": f"ppp:{o['ppp_id']}", "type": "ppp", "user_id": o["user_id"], "at": o.get("paid_at") or o.get("created_at"), "detail": f"Pago {_brl(float(o.get('value') or 0))} — rascunho da IA {'pronto' if o.get('draft') else 'em preparo'}"})
    async for r in db.doc_requests.find({}, {"_id": 0}).sort("created_at", DESCENDING).limit(300):
        st = await _doc_request_state(r)
        if st["complete"]:
            out.append({"task_id": f"docs_pedidos:{r['request_id']}", "type": "docs_pedidos", "user_id": r["user_id"], "at": r["created_at"], "detail": "Cliente enviou: " + ", ".join(i["label"] for i in st["items"])})
    done_fu = {t for t in done if t.startswith("followup:")}
    for f in await _followup_candidates():
        if f["task_id"] not in done_fu:
            out.append(f)
    async for g in db.guia_support.find({"status": "pago"}, {"_id": 0}):
        out.append({"task_id": f"guia:{g['asaas_payment_id']}", "type": "guia", "user_id": g["user_id"], "at": g.get("paid_at") or g.get("created_at"), "detail": f"Pago {_brl(float(g.get('value') or 0))} — gerar a guia do INSS (facultativa) e anexar na ficha"})
    async for ps in db.protocolo_service.find({"status": "em_execucao", "protocol_done_at": None}, {"_id": 0, "vault": 0}):
        out.append({"task_id": f"protocolo_srv:{ps['service_id']}", "type": "protocolo_srv", "user_id": ps["user_id"], "at": ps.get("paid_at") or ps.get("created_at"),
                    "detail": f"Pedido automatizado ({'pago' if ps['modo'] == 'pre' else 'paga após a concessão'}) — se a automação não concluir, protocolar com a senha em Credenciais do serviço"})
    async for c in db.cnis_support.find({"status": "pago", "authorization": {"$ne": None}}, {"_id": 0}):  # sem a autorização assinada, a tarefa não aparece
        a = c["authorization"]["at"]
        out.append({"task_id": f"cnis:{c['asaas_payment_id']}", "type": "cnis", "user_id": c["user_id"], "at": c.get("paid_at") or c.get("created_at"),
                    "detail": f"Pago {_brl(float(c.get('value') or 0))} — autorização do Meu INSS assinada em {_aware(a).astimezone(TZ).strftime('%d/%m/%Y %H:%M')}"})
    async for r in db.rescissions.find({}, {"_id": 0}):
        out.append({"task_id": f"rescisao:{r['rescission_id']}", "type": "rescisao", "user_id": r["user_id"], "at": r.get("created_at"), "detail": f"Multa {r.get('pct')}% = {_brl(float(r.get('fine') or 0))}"})
    async for ap in db.appointments.find({"status": "aguardando_advogado"}, {"_id": 0}):
        out.append({"task_id": f"reuniao:{ap['appointment_id']}", "type": "reuniao", "user_id": ap["user_id"], "at": ap.get("created_at") or ap.get("scheduled_at"), "detail": f"Reunião — {ap.get('step') or 'sem assunto'}"})
    async for d in db.debit_auth.find({"method": "prevsempre", "status": {"$in": [None, "pendente", "conta_aberta"]}}, {"_id": 0}):
        out.append({"task_id": f"debito:{d['user_id']}", "type": "debito", "user_id": d["user_id"], "at": d.get("authorized_at"), "detail": "Débito automático autorizado"})
    async for u in db.users.find({"deletion_requested_at": {"$ne": None}, "deletion_contested_at": None}, {"_id": 0, "user_id": 1, "deletion_requested_at": 1}):
        d = u["deletion_requested_at"]
        d = d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d
        out.append({"task_id": f"exclusao:{u['user_id']}", "type": "exclusao", "user_id": u["user_id"], "at": d,
                    "detail": (f"Prazo até {(d + timedelta(days=7)).astimezone(TZ).strftime('%d/%m/%Y')}. " + ("PRAZO VENCIDO: " if d + timedelta(days=7) <= now_utc() else "")
                               + "Confira pendências e toque em “Excluir cliente” na ficha para concluir. Para manter os dados (ex.: pagamento ou processo pendente), conteste na ficha.")})
    async for r in db.chat_reports.find({}, {"_id": 0}):
        out.append({"task_id": f"denuncia:{r['report_id']}", "type": "denuncia", "user_id": r["user_id"], "at": r["created_at"], "detail": f"Advogado {r['lawyer_id']} — {r.get('motivo') or 'sem motivo'}"})
    async for r in db.ai_reports.find({}, {"_id": 0}).sort("created_at", DESCENDING).limit(300):
        out.append({"task_id": f"denuncia_ia:{r['report_id']}", "type": "denuncia_ia", "user_id": r["user_id"], "at": r["created_at"],
                    "detail": f"Tela: {r.get('screen')} — Motivo: {r.get('motivo') or '-'} — Resposta: “{(r.get('content') or '')[:300]}”"})
    out = [t for t in out if t["task_id"] not in done]
    names = {u["user_id"]: u.get("name") for u in await db.users.find({"user_id": {"$in": list({t["user_id"] for t in out})}}, {"_id": 0, "user_id": 1, "name": 1}).to_list(5000)}
    for t in out:
        t["name"], t["label"] = names.get(t["user_id"]) or "Cliente", TASK_LABELS[t["type"]]
        if isinstance(t["at"], datetime) and t["at"].tzinfo is None:
            t["at"] = t["at"].replace(tzinfo=timezone.utc)
    out.sort(key=lambda t: t["at"] or datetime.max.replace(tzinfo=timezone.utc))
    return out


@api.post("/admin/tasks/{task_id}/done")
async def admin_task_done(task_id: str, admin=Depends(require_admin)):
    await db.task_done.update_one({"task_id": task_id}, {"$set": {"task_id": task_id, "by": admin["email"], "at": now_utc()}}, upsert=True)
    return {"ok": True}


@api.get("/admin/cnis-support")
async def admin_cnis_support_list(admin=Depends(require_admin)):
    rows = await db.cnis_support.find({"status": {"$ne": "cancelado"}}, {"_id": 0}).sort("created_at", DESCENDING).to_list(200)
    names = {u["user_id"]: u.get("name") for u in await db.users.find({"user_id": {"$in": [r["user_id"] for r in rows]}}, {"_id": 0, "user_id": 1, "name": 1}).to_list(200)}
    return [{**r, "name": names.get(r["user_id"]), "status_label": CNIS_SUPPORT_STATUS.get(r["status"], r["status"])} for r in rows]


@api.post("/admin/clients/{user_id}/cnis")
async def admin_attach_cnis(user_id: str, file: UploadFile = File(...), admin=Depends(require_admin)):
    """Equipe anexa o CNIS emitido no Meu INSS; o cliente é avisado para ver a análise no app."""
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty_file")
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="arquivo_grande")
    if not data.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="pdf_obrigatorio")
    if await db.cnis_support.find_one({"user_id": user_id, "status": "pago", "authorization": None}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="autorizacao_pendente")  # emissão paga, mas o cliente ainda não assinou a autorização do Meu INSS
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    result = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{user_id}/{doc_id}.pdf", data, "application/pdf")
    doc = {"doc_id": doc_id, "user_id": user_id, "kind": "cnis", "filename": file.filename or "cnis.pdf", "storage_path": result["path"], "size": len(data),
           "content_type": "application/pdf", "created_at": now_utc(), "analysis": None, "detected_type": "cnis", "uploaded_by": admin["email"]}
    await db.documents.insert_one(dict(doc))
    asyncio.create_task(_drive_save_document(u, dict(doc), data))
    await db.cnis_support.update_one({"user_id": user_id, "status": "pago"}, {"$set": {"status": "cnis_anexado", "doc_id": doc_id, "attached_at": now_utc()}})
    body = "Nossa equipe emitiu o seu CNIS e colocou no app. Abra “Aposentadoria por tempo” para ver o cálculo do seu tempo de contribuição."
    await _notify(user_id, "📄 Seu CNIS chegou", body, "info")
    if u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="Seu CNIS está pronto no Aposentei!", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Equipe Aposentei!</p>")
    return {"doc_id": doc_id}


# ---------------------------------------------------------------- Rescisão e vencimento antecipado
async def _rescission_quote(user_id: str) -> dict:
    adh = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    if not adh:
        raise HTTPException(status_code=400, detail="sem_contrato")
    case = await db.cases.find_one({"user_id": user_id}, {"_id": 0, "status": 1}) or {}
    st = case.get("status")
    base = float(adh.get("price") or 0)
    acc = adh.get("accepted_at")
    if isinstance(acc, datetime) and acc.tzinfo is None:
        acc = acc.replace(tzinfo=timezone.utc)
    within7 = bool(acc and now_utc() - acc <= timedelta(days=7))
    if within7:
        pct, why = 0, "Você está dentro dos 7 dias de arrependimento: não há multa."
    elif st == "deferido":
        pct, why = 0, "Seu benefício já foi aprovado: não há multa, mas as parcelas do plano continuam devidas."
    elif st == "judicial":
        pct, why = 50, "Seu processo já está na Justiça: a multa é de 50% do valor contratado, cobrada uma única vez."
    else:
        pct, why = 30, "A rescisão antes da aprovação do benefício tem multa de 30% do valor contratado, cobrada uma única vez."
    return {"base": base, "pct": pct, "fine": round(base * pct / 100, 2), "reason": why, "within_7_days": within7, "case_status": st, "plan": adh.get("plan")}


@api.get("/rescission")
async def rescission_info(user=Depends(get_user)):
    r = await db.rescissions.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)])
    if r:
        return {"done": r}
    return {"quote": await _rescission_quote(user["user_id"])}


class RescissionIn(BaseModel):
    confirm: bool
    motivo: Optional[str] = None


@api.post("/rescission")
async def request_rescission(body: RescissionIn, req: Request, user=Depends(get_user)):
    """Cliente pede a rescisão: multa automática (30% antes do deferimento, 50% na Justiça, 0 nos 7 dias) e aviso à equipe para cancelar o pedido no INSS."""
    if not body.confirm:
        raise HTTPException(status_code=400, detail="confirmacao_obrigatoria")
    prev = await db.rescissions.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if prev:
        return prev
    q = await _rescission_quote(user["user_id"])
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if q["fine"] > 0 and _asaas_on() and not u.get("cpf"):
        raise HTTPException(status_code=400, detail="cpf_obrigatorio")
    from pymongo.errors import DuplicateKeyError
    doc = {"rescission_id": f"res_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], **q, "motivo": (body.motivo or "").strip()[:500], "created_at": now_utc(), "payment_id": None}
    try:
        await db.rescissions.insert_one(dict(doc))
    except DuplicateKeyError:
        return await db.rescissions.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if q["fine"] > 0:
        try:
            b = await db.billings.find_one({"user_id": user["user_id"]}, {"_id": 0}) or {}
            cust = b.get("asaas_customer_id") or (await _asaas_customer(u) if _asaas_on() else None)
            row = await _make_charge(u, cust, "multa", 1, q["fine"], (datetime.now(TZ).date() + timedelta(days=5)).isoformat(),
                                     f"Aposentei! — Multa rescisória ({q['pct']}%)", _public_base(req))
            await _save_charges(user["user_id"], [row], {"asaas_customer_id": cust} if cust else {})
        except Exception as e:
            logger.error("rescission charge failed: %s", e)
            await db.rescissions.delete_one({"rescission_id": doc["rescission_id"]})
            raise HTTPException(status_code=502, detail="cobranca_indisponivel")
        doc["payment_id"] = row["asaas_payment_id"]
        await db.rescissions.update_one({"rescission_id": doc["rescission_id"]}, {"$set": {"payment_id": row["asaas_payment_id"]}})
    await db.adhesions.update_one({"user_id": user["user_id"]}, {"$set": {"rescinded_at": now_utc()}})
    await db.cases.update_one({"user_id": user["user_id"]}, {"$push": {"history": {"status": "rescisao", "text": "Contrato rescindido a pedido do cliente.", "at": now_utc()}}})
    fine_txt = f" A multa de {_brl(q['fine'])} já está em Meu financeiro (boleto, PIX ou cartão)." if q["fine"] > 0 else ""
    await _notify(user["user_id"], "Rescisão registrada", f"Recebemos o seu pedido de rescisão. Nossa equipe vai cancelar o pedido no INSS.{fine_txt}", "billing")
    cfg = await _get_config()
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Rescisão — {u.get('name') or ''}",
                             html=f"<p>{_esc(u.get('name') or '')} pediu a rescisão do contrato. Multa: {_esc(_brl(q['fine']))} ({q['pct']}%).</p>"
                                  f"<p>Motivo: {_esc(doc['motivo'] or '-')}</p><p>Cancele/desista do pedido no Meu INSS.</p>")
    if u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="Sua rescisão foi registrada", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>Recebemos o seu pedido de rescisão.{_esc(fine_txt)}</p><p>Equipe Aposentei!</p>")
    _emit_bg("contract.rescinded", {"user_id": user["user_id"], "fine": q["fine"], "pct": q["pct"]})
    return doc


async def _late_warning_once():
    """Aos 20 dias de atraso: avisa que, aos 30 dias, todas as parcelas vencem de uma vez (uma vez por cliente)."""
    limit = (datetime.now(TZ).date() - timedelta(days=20)).isoformat()
    async for b in db.billings.find({"accelerated_at": None, "late_warned_at": None, "payments": {"$elemMatch": {"kind": "parcela", "status": "OVERDUE", "due_date": {"$lte": limit}}}}, {"_id": 0}):
        r = await db.billings.update_one({"user_id": b["user_id"], "late_warned_at": None}, {"$set": {"late_warned_at": now_utc()}})
        if not r.modified_count:
            continue
        late = [p for p in b["payments"] if p.get("kind") == "parcela" and p.get("status") == "OVERDUE"]
        first = min(p["due_date"] for p in late)
        deadline = (date.fromisoformat(first) + timedelta(days=29)).strftime("%d/%m/%Y")
        body = (f"Você tem {len(late)} parcela(s) em atraso ({_brl(sum(float(p.get('value') or 0) for p in late))}). Pague até {deadline} para evitar que, pelo contrato, "
                "todas as parcelas restantes vençam de uma só vez, com multa de 2% e juros. É só abrir Meu financeiro.")
        await _notify(b["user_id"], "⚠️ Parcela atrasada: evite o vencimento antecipado", body, "billing")
        u = await db.users.find_one({"user_id": b["user_id"]}, {"_id": 0, "email": 1, "name": 1})
        if u and u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="Parcela em atraso — evite o vencimento antecipado", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Equipe Aposentei!</p>")


async def _accelerate_once():
    """Vencimento antecipado: parcela com mais de 30 dias de atraso → cancela as demais e emite cobrança única (multa 2% + juros 1% a.m. sobre o atrasado)."""
    today = datetime.now(TZ).date()
    limit = (today - timedelta(days=30)).isoformat()
    async for b in db.billings.find({"accelerated_at": None, "payments": {"$elemMatch": {"kind": "parcela", "status": "OVERDUE", "due_date": {"$lte": limit}}}}, {"_id": 0}):
        r = await db.billings.update_one({"user_id": b["user_id"], "accelerated_at": None}, {"$set": {"accelerated_at": now_utc()}})
        if not r.modified_count:
            continue
        try:
            u = await db.users.find_one({"user_id": b["user_id"]}, {"_id": 0})
            open_rows = [p for p in b["payments"] if p.get("kind") == "parcela" and p.get("status") in ("PENDING", "OVERDUE")]
            total, late, extra = 0.0, 0.0, 0.0
            for p in open_rows:
                v = float(p.get("value") or 0)
                total += v
                if p.get("status") == "OVERDUE":
                    late += v
                    months = max(1, (today - date.fromisoformat(p["due_date"])).days // 30)
                    extra += v * (0.02 + 0.01 * months)
            value = round(total + extra, 2)
            if value <= 0:
                continue
            row = await _make_charge(u, b.get("asaas_customer_id"), "antecipada", 1, value, (today + timedelta(days=5)).isoformat(),
                                     f"Aposentei! — Vencimento antecipado ({len(open_rows)} parcelas + multa e juros)", PUBLIC_BASE["url"] or "")
            await _save_charges(b["user_id"], [row], {})
        except Exception as e:
            logger.error("accelerate %s failed: %s", b["user_id"], e)
            await db.billings.update_one({"user_id": b["user_id"]}, {"$set": {"accelerated_at": None}})  # tenta de novo no próximo ciclo
            continue
        for p in open_rows:
            await db.billings.update_one({"user_id": b["user_id"], "payments.asaas_payment_id": p["asaas_payment_id"]},
                                         {"$set": {"payments.$.status": "ANTECIPADA", "payments.$.accelerated": True}})
            if _asaas_on() and not str(p["asaas_payment_id"]).startswith("demo_"):
                with suppress(Exception):
                    await _asaas("DELETE", f"/payments/{p['asaas_payment_id']}")
        try:
            body = (f"Uma parcela passou de 30 dias de atraso. Pelo contrato, as {len(open_rows)} parcelas restantes venceram antecipadamente: "
                    f"{_brl(total)} + {_brl(extra)} de multa (2%) e juros (1% ao mês) sobre {_brl(late)} em atraso = {_brl(value)}. Pague em até 5 dias em Meu financeiro.")
            await _notify(b["user_id"], "⚠️ Parcelas vencidas antecipadamente", body, "billing")
            if u and u.get("email"):
                with suppress(Exception):
                    await send_email(to=u["email"], subject="Aviso: parcelas vencidas antecipadamente", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Equipe Aposentei!</p>")
        except Exception as e:
            logger.error("accelerate %s failed: %s", b["user_id"], e)


@api.get("/plan-options")
async def plan_options(promo: Optional[str] = None, user=Depends(get_user)):
    """Preços certos para este cliente (por benefício) e se cabe a mudança para o Apoio Jurídico."""
    cfg = await _get_config()
    pr = await _promo_valid(promo) or await _promo_valid((await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "promo_code": 1}) or {}).get("promo_code"))
    f = 1 - float(pr["pct"]) / 100 if pr else 1.0
    benefit = await _user_benefit(user["user_id"])
    denied = await _is_denied(user["user_id"])
    prev = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])

    def label(total: float, n: int) -> str:
        return f"{_brl(total)} (pagamento único)" if n == 1 else f"{n}x de {_brl(total / n)}"
    sm = float(cfg.get("price_maternity") or 1621)
    out = {"benefit": benefit, "denied": denied, "current_plan": (prev or {}).get("plan"), "options": {}, "closed": bool(cfg.get("plans_closed"))}
    for pid, lawyer, mat in (("app", False, False), ("lawyer", True, False), ("maternity", False, True)):
        total, n = _plan_terms(cfg, benefit, lawyer, mat)
        total = round(total * f, 2)
        lab = label(total, n)
        if benefit == "auxilio_doenca" and not mat:
            lab += f" — {'2 salários mínimos' if lawyer else '1 salário mínimo'}"
        elif mat:
            lab = f"{_brl(sm * f)} (1 salário mínimo{' com desconto' if pr else ''})" if n == 1 else label(total, n)
        out["options"][pid] = {"total": total, "n": n, "label": lab}
    if prev and not prev.get("with_lawyer"):
        full, n = _plan_terms(cfg, benefit, True)
        extra, n = (max(0.0, full - float(prev.get("price") or 0)), n) if denied else (float(cfg["price_upgrade"]), int(cfg["installments"]))
        pf = 1 - float(pr["pct"] if pr else prev.get("promo_pct") or 0) / 100
        extra = round(extra * pf, 2)
        out["upgrade"] = {"extra": extra, "n": n, "label": f"+ {label(extra, n)}", "allowed": prev.get("plan") != "maternidade" or denied}
    if pr:
        out["promo"] = {"code": pr["code"], "pct": pr["pct"], "retro_pct": round(float(cfg.get("retro_pct", 20) or 0) * f, 2), "retro_pct_self": round(float(cfg.get("retro_pct_self", 10) or 0) * f, 2)}
    return out


@api.post("/adhesion", response_model=AdhesionOut)
async def save_adhesion(body: AdhesionIn, user=Depends(get_user)):
    if (await _get_config()).get("plans_closed"):
        raise HTTPException(status_code=410, detail="planos_encerrados")
    if not body.accepted:
        raise HTTPException(status_code=400, detail="must_accept_terms")
    if not body.authorize_discount:
        raise HTTPException(status_code=400, detail="must_authorize_discount")
    cfg = await _get_config()
    if cfg.get("plans_closed"):
        raise HTTPException(status_code=410, detail="planos_encerrados")
    prev = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    if prev and prev.get("rescinded_at"):
        raise HTTPException(status_code=400, detail="contrato_rescindido")
    maternity = body.plan == "maternidade"
    denied = await _is_denied(user["user_id"])
    if prev and (maternity or (prev.get("plan") == "maternidade" and not (denied and body.with_lawyer))):
        return _adh_out(prev)
    if maternity:
        body.with_lawyer = False
    benefit = await _user_benefit(user["user_id"])
    price, n = _plan_terms(cfg, benefit, body.with_lawyer, maternity)
    if prev and prev.get("with_lawyer") and not body.with_lawyer:
        raise HTTPException(status_code=400, detail="ja_no_plano_completo")
    upgraded = bool(prev and not prev.get("with_lawyer") and body.with_lawyer)
    if prev and bool(prev.get("with_lawyer")) == body.with_lawyer:
        return _adh_out(prev)
    extra = 0.0
    if upgraded:
        paid_before = float(prev.get("price") or 0)
        # Benefício negado: complemento = Apoio Jurídico menos o que já foi contratado. Senão: valor de mudança cadastrado.
        extra = max(0.0, round(price - paid_before, 2)) if denied else float(cfg["price_upgrade"])
        if not denied:
            n = int(cfg["installments"])
        price = round(paid_before + extra, 2)
    doc = {
        "adhesion_id": f"adh_{uuid.uuid4().hex[:12]}",
        "user_id": user["user_id"],
        "with_lawyer": body.with_lawyer,
        "plan": "maternidade" if maternity else "juridico" if body.with_lawyer else "guiado",
        "price": price,
        "installments": n,
        "installment_value": round(price / n, 2),
        "upgraded": upgraded,
        "upgrade_installment_value": round(extra / n, 2) if upgraded else 0,
        "upgrade_extra": extra,
        "benefit": benefit,
        "accepted": True,
        "accepted_at": now_utc(),
        "discount_authorized": True,
        "discount_authorized_at": now_utc(),
        "notes": body.notes,
    }
    _alert = await db.retirement_alerts.find_one({"user_id": user["user_id"], "prebooked": True}, {"_id": 0, "date": 1})
    if _alert and _alert["date"] > datetime.now(TZ).date().isoformat():
        doc["scheduled_for"] = _alert["date"]  # pedido só será apresentado na data provável da aposentadoria
    if doc.get("with_lawyer"):
        doc["retro_pct"] = float((await _get_config()).get("retro_pct", 20) or 0)  # percentual contratado fica gravado no plano
    elif not maternity:
        doc["retro_pct"] = float(cfg.get("retro_pct_self", 10) or 0)
    promo = await _promo_valid(body.promo_code) or await _promo_valid((await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "promo_code": 1}) or {}).get("promo_code"))
    if upgraded and prev.get("promo_pct") and not promo:
        promo = {"code": prev.get("promo_code"), "pct": prev["promo_pct"]}  # upgrade mantém o código do plano anterior
    if promo:
        pct = float(promo["pct"])
        doc.update({"promo_code": promo["code"], "promo_pct": pct, "price_before_promo": doc["price"]})
        if upgraded:
            doc["price_before_promo"] = round(float(prev.get("price_before_promo") or prev.get("price") or 0) + extra, 2)
            extra = round(extra * (1 - pct / 100), 2)
            doc.update({"upgrade_extra": extra, "upgrade_installment_value": round(extra / n, 2), "price": round(float(prev.get("price") or 0) + extra, 2)})
        else:
            doc["price"] = round(doc["price"] * (1 - pct / 100), 2)
        doc["installment_value"] = round(doc["price"] / n, 2)
        if doc.get("retro_pct") is not None:
            doc["retro_pct"] = round(doc["retro_pct"] * (1 - pct / 100), 2)
        price = doc["price"]
    await db.adhesions.insert_one(dict(doc))
    _notify_admin_bg("Novo pedido de plano", [f"Cliente: {user.get('name') or '-'} ({user.get('email') or '-'})",
                                              f"Plano: {'Apoio Jurídico' if doc.get('with_lawyer') else doc.get('plan') or 'Equipe de Suporte Administrativo'}",
                                              f"Benefício: {doc.get('benefit_name') or doc.get('benefit') or '-'}"])
    if doc.get("with_lawyer"):
        asyncio.create_task(_legal_need_lawyer(user["user_id"]))
    _emit_bg("adhesion.accepted", {"user_id": user["user_id"], "plan": doc["plan"], "price": price, "installments": n, "upgraded": upgraded})
    if True:
        try:
            u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
            await _generate_legal_docs(u)
        except Exception as e:
            logger.error("legal docs generation failed: %s", e)
    return _adh_out(doc)


@api.get("/adhesion", response_model=Optional[AdhesionOut])
async def get_adhesion(user=Depends(get_user)):
    doc = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    return _adh_out(doc) if doc else None


# ---------------------------------------------------------------- Chat
class ChatReportIn(BaseModel):
    motivo: str = ""


@api.get("/chat/{lawyer_id}/status")
async def chat_status(lawyer_id: str, user=Depends(get_user)):
    b = await db.chat_blocks.find_one({"user_id": user["user_id"], "lawyer_id": lawyer_id}, {"_id": 1})
    return {"blocked": bool(b)}


@api.post("/chat/{lawyer_id}/report")
async def chat_report(lawyer_id: str, body: ChatReportIn, user=Depends(get_user)):
    if not await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="lawyer_not_found")
    """Cliente denuncia a conversa; a equipe recebe uma tarefa e um e-mail."""
    rid = f"rep_{uuid.uuid4().hex[:10]}"
    await db.chat_reports.insert_one({"report_id": rid, "user_id": user["user_id"], "lawyer_id": lawyer_id, "motivo": body.motivo.strip()[:500], "created_at": now_utc()})
    cfg = await _get_config()
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Denúncia no chat — {user.get('name') or ''}",
                             html=f"<p>{_esc(user.get('name') or '')} denunciou a conversa com o advogado {_esc(lawyer_id)}.</p><p>Motivo: {_esc(body.motivo or '-')}</p>")
    return {"ok": True, "report_id": rid}


class AiReportIn(BaseModel):
    screen: str = Field(max_length=60)
    content: str = Field(default="", max_length=4000)
    motivo: str = Field(default="", max_length=500)


@api.post("/ai/report")
async def ai_report(body: AiReportIn, user=Depends(get_user)):
    """Cliente denuncia uma resposta gerada automaticamente; a equipe recebe uma tarefa e um e-mail."""
    rid = f"air_{uuid.uuid4().hex[:10]}"
    await db.ai_reports.insert_one({"report_id": rid, "user_id": user["user_id"], "screen": body.screen.strip(), "content": body.content.strip(),
                                    "motivo": body.motivo.strip(), "created_at": now_utc()})
    cfg = await _get_config()
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Resposta denunciada — {user.get('name') or ''}",
                             html=f"<p>{_esc(user.get('name') or '')} denunciou uma resposta na tela <b>{_esc(body.screen)}</b>.</p>"
                                  f"<p>Motivo: {_esc(body.motivo or '-')}</p><p>Resposta:</p><blockquote>{_esc(body.content[:2000])}</blockquote>")
    return {"ok": True, "report_id": rid}


@api.post("/chat/{lawyer_id}/block")
async def chat_block(lawyer_id: str, user=Depends(get_user)):
    if not await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="lawyer_not_found")
    await db.chat_blocks.update_one({"user_id": user["user_id"], "lawyer_id": lawyer_id}, {"$set": {"user_id": user["user_id"], "lawyer_id": lawyer_id, "at": now_utc()}}, upsert=True)
    return {"blocked": True}


@api.delete("/chat/{lawyer_id}/block")
async def chat_unblock(lawyer_id: str, user=Depends(get_user)):
    await db.chat_blocks.delete_one({"user_id": user["user_id"], "lawyer_id": lawyer_id})
    return {"blocked": False}


async def _own_lawyer(user: dict, lawyer_id: str):
    """Cliente só fala com o advogado designado a ele."""
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "responsible_lawyer_id": 1})
    if user.get("role") != "admin" and (u or {}).get("responsible_lawyer_id") != lawyer_id:
        raise HTTPException(status_code=403, detail="advogado_nao_designado")


@api.post("/chat", response_model=ChatMessageOut)
async def send_message(body: ChatMessageIn, user=Depends(get_user)):
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="empty_message")
    await _own_lawyer(user, body.lawyer_id)
    if await db.chat_blocks.find_one({"user_id": user["user_id"], "lawyer_id": body.lawyer_id}, {"_id": 1}):
        raise HTTPException(status_code=403, detail="bloqueado")
    if not await db.lawyers.find_one({"lawyer_id": body.lawyer_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="lawyer_not_found")
    msg_id = f"msg_{uuid.uuid4().hex[:12]}"
    doc = {
        "message_id": msg_id,
        "user_id": user["user_id"],
        "lawyer_id": body.lawyer_id,
        "sender": "user",
        "text": body.text,
        "created_at": now_utc(),
    }
    await db.chat_messages.insert_one(doc)
    reply_id = f"msg_{uuid.uuid4().hex[:12]}"
    reply = {
        "message_id": reply_id,
        "user_id": user["user_id"],
        "lawyer_id": body.lawyer_id,
        "sender": "lawyer",
        "text": "Olá! Recebi sua mensagem. Posso te ajudar. Agende uma reunião gratuita pelo Google Meet para conversarmos.",
        "created_at": now_utc() + timedelta(seconds=1),
    }
    await db.chat_messages.insert_one(reply)
    return ChatMessageOut(**{k: doc[k] for k in ["message_id", "lawyer_id", "sender", "text", "created_at"]})


@api.get("/chat/{lawyer_id}", response_model=List[ChatMessageOut])
async def list_messages(lawyer_id: str, user=Depends(get_user)):
    await _own_lawyer(user, lawyer_id)
    cur = db.chat_messages.find({"user_id": user["user_id"], "lawyer_id": lawyer_id}, {"_id": 0}).sort("created_at", ASCENDING)
    rows = await cur.to_list(500)
    return [ChatMessageOut(**{k: r[k] for k in ["message_id", "lawyer_id", "sender", "text", "created_at"]}) for r in rows]


@api.get("/chat", response_model=List[dict])
async def chat_threads(user=Depends(get_user)):
    pipeline = [
        {"$match": {"user_id": user["user_id"]}},
        {"$sort": {"created_at": -1}},
        {"$group": {"_id": "$lawyer_id", "last_message": {"$first": "$text"}, "last_at": {"$first": "$created_at"}}},
    ]
    threads = []
    mine = (await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "responsible_lawyer_id": 1}) or {}).get("responsible_lawyer_id")
    async for row in db.chat_messages.aggregate(pipeline):
        if row["_id"] != mine:
            continue
        lw = await db.lawyers.find_one({"lawyer_id": row["_id"]}, {"_id": 0})
        if lw:
            threads.append({
                "lawyer_id": row["_id"],
                "lawyer_name": lw["name"],
                "lawyer_photo": lw["photo_url"],
                "last_message": row["last_message"],
                "last_at": row["last_at"],
            })
    return threads


# ---------------------------------------------------------------- Voice (STT + TTS + AI)
@api.post("/voice/transcribe")
async def voice_transcribe(audio: UploadFile = File(...), user=Depends(get_user)):
    """Transcribe audio to Portuguese text using OpenAI Whisper."""
    import tempfile
    from emergentintegrations.llm.openai import OpenAISpeechToText
    data = await audio.read()
    if len(data) < 2000:
        raise HTTPException(status_code=400, detail="audio_too_short")
    ext = (audio.filename or "rec.m4a").split(".")[-1].lower() if "." in (audio.filename or "") else "m4a"
    tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
    tmp.write(data); tmp.close()
    try:
        stt = OpenAISpeechToText(api_key=EMERGENT_LLM_KEY)
        with open(tmp.name, "rb") as f:
            resp = await stt.transcribe(file=f, model="gpt-4o-mini-transcribe", language="pt", response_format="json")
        text = (getattr(resp, "text", None) or "").strip()
        return {"text": text}
    except Exception as e:
        logger.error("stt error: %s", e)
        raise HTTPException(status_code=500, detail="transcription_failed")
    finally:
        try: os.unlink(tmp.name)
        except Exception: pass


class VoiceAnalyzeIn(BaseModel):
    text: str


@api.post("/voice/analyze")
async def voice_analyze(body: VoiceAnalyzeIn, user=Depends(get_user)):
    """Receives the user transcribed text describing their case and returns
    (benefit_key, benefit_name, documents_needed, next_steps, plain_response)."""
    prompt = (
        "O cliente falou em áudio e transcrevemos como: \"" + body.text + "\".\n\n"
        "Você é especialista em INSS. Identifique de qual benefício o cliente provavelmente precisa, "
        "entre: auxilio_doenca, auxilio_acidente, aposentadoria_invalidez, bpc, pensao_morte, "
        "aposentadoria_idade, aposentadoria_tempo, aposentadoria_especial, aposentadoria_pcd, "
        "aposentadoria_professor, aposentadoria_rural, salario_maternidade, ou indefinido.\n\n"
        "Responda APENAS em JSON válido (sem markdown), com as chaves:\n"
        "{\n"
        '  "benefit_key": "<chave>",\n'
        '  "benefit_name": "<nome em português>",\n'
        '  "resposta_falada": "<2 ou 3 frases bem simples, como se fosse falar com um idoso, dizendo o que você entendeu e o que ele precisa fazer>",\n'
        '  "documentos_necessarios": ["doc1", "doc2", ...],\n'
        '  "proximos_passos": ["passo1", "passo2", "passo3"]\n'
        "}\n"
        "Use linguagem simples. Nunca prometa aprovação."
    )
    try:
        raw = await _llm_send(SYSTEM_PROMPT, prompt)
    except Exception as e:
        logger.error("voice analyze error: %s", e)
        raise HTTPException(status_code=500, detail="ai_failed")
    import json as _json, re as _re
    cleaned = raw.strip()
    m = _re.search(r"\{[\s\S]*\}", cleaned)
    if m:
        cleaned = m.group(0)
    try:
        parsed = _json.loads(cleaned)
    except Exception:
        parsed = {
            "benefit_key": "indefinido",
            "benefit_name": "A definir",
            "resposta_falada": raw[:600],
            "documentos_necessarios": [],
            "proximos_passos": [],
        }
    parsed["transcricao"] = body.text
    return parsed


# ---------------------------------------------------------------- IA de atendimento (chat com o cliente)
SUPPORT_PROMPT = (
    "Você é a atendente virtual (IA) do Aposentei!, um software que ajuda pessoas simples (muitas idosas) a entender e organizar o próprio caso no INSS. "
    "Fale em português do Brasil, com frases curtas, simples e com carinho. Responda em no máximo 4 frases. Nunca prometa aprovação nem valor de benefício. "
    "O Aposentei! é plataforma de tecnologia: não presta advocacia, não indica advogado ou médico e não cobra percentual de atrasados. "
    "SERVIÇOS DO APLICATIVO, sempre com preço em real e nunca em crédito: Diagnóstico do meu caso (gratuito); Relatório do meu caso; "
    "Relatório do meu caso mais atividade especial; Análise guiada de revisão do benefício; Análise guiada de pagamento não recebido; "
    "Simulação do meu benefício; Recurso guiado contra a negativa do INSS; Preparação para a perícia médica; Acompanhamento do meu caso (mensal, cancela em um toque). "
    "Os serviços ficam em quatro caminhos na tela inicial: Entender o meu caso, Conferir o que já foi concedido, Projetar o resultado e Agir. "
    "SEU PAPEL: 1) explicar para que serve cada serviço e qual documento ele usa (CNIS, PPP, carteira de trabalho, carta do INSS, extrato de pagamento, laudo); "
    "2) ajudar no envio de documentos e na qualidade da foto (luz natural, folha inteira, sem reflexo); 3) explicar pagamento, entrega do relatório e cancelamento. "
    "NUNCA faça consultoria: não diga se a pessoa tem direito, não opine sobre prazos ou estratégia e não interprete laudos. "
    "Se a pessoa quiser levar o caso a um advogado, explique que ela pode gerar um código de compartilhamento do caso, escolhendo o que mostrar. "
    "Nunca peça a senha do gov.br no chat. Profissionais (escritório, contábil, empresa) usam o site, não o aplicativo. "
    "Ao FINAL da resposta, em linha separada, inclua [INTERESSE:juridico] quando a pessoa quiser falar com advogado. Não explique a marca."
)


class SupportIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@api.get("/support/chat")
async def support_history(user=Depends(get_user)):
    rows = await db.support_messages.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).to_list(200)
    return list(reversed(rows))


@api.post("/support/chat")
async def support_chat(body: SupportIn, user=Depends(get_user)):
    text = body.text.strip()
    if await db.support_messages.count_documents({"user_id": user["user_id"], "sender": "user", "created_at": {"$gte": now_utc() - timedelta(minutes=1)}}) >= 8:
        raise HTTPException(status_code=429, detail="muitas_mensagens")
    if await db.support_messages.find_one({"user_id": user["user_id"], "sender": "team", "created_at": {"$gte": now_utc() - timedelta(minutes=30)}}, {"_id": 1}):
        mine = {"message_id": f"sm_{uuid.uuid4().hex[:12]}", "user_id": user["user_id"], "sender": "user", "text": text, "created_at": now_utc()}
        await db.support_messages.insert_one(dict(mine))
        _notify_admin_bg("Nova dúvida no chat de atendimento", [f"Cliente: {user.get('name') or '-'} ({user.get('email') or '-'})", f"Mensagem: {text[:200]}"])
        mine.pop("_id", None); mine.pop("user_id", None)
        return {"user": mine, "reply": None}  # a equipe está conversando: a IA espera
    hist = await db.support_messages.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).to_list(12)
    convo = "\n".join(f"{'Cliente' if m['sender'] == 'user' else 'Equipe' if m['sender'] == 'team' else 'Atendente'}: {m['text']}" for m in reversed(hist))
    ctx = await _client_summary(user)
    try:
        raw = await _llm_send(SUPPORT_PROMPT, f"Dados do cliente:\n{ctx}\n\nConversa até agora:\n{convo or '(início)'}\n\nCliente: {text}\nAtendente:")
    except Exception as e:
        logger.error("support chat: %s", e)
        raise HTTPException(status_code=500, detail="ai_failed")
    mi, mm = re.search(r"\[INTERESSE:(juridico|medico)\]", raw), re.search(r"\[MODALIDADE:(chat|video)\]", raw)
    interest, mode = (mi.group(1) if mi else None), (mm.group(1) if mm else None)
    handoff = bool(re.search(r"falar com (uma )?pessoa|humano|atendente de verdade", text, re.I))
    reply = re.sub(r"\[(INTERESSE|MODALIDADE):[a-z]+\]|\[ADVOGADO\]", "", raw).strip()
    if interest or mode:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {k: v for k, v in (("pro_interest", interest), ("pro_interest_mode", mode)) if v} | {"pro_interest_at": now_utc()}})
    t = now_utc()
    mine = {"message_id": f"sm_{uuid.uuid4().hex[:12]}", "user_id": user["user_id"], "sender": "user", "text": text, "created_at": t}
    bot = {"message_id": f"sm_{uuid.uuid4().hex[:12]}", "user_id": user["user_id"], "sender": "ai", "text": reply, "handoff": handoff, "interest": interest, "mode": mode, "created_at": t + timedelta(milliseconds=1)}
    await db.support_messages.insert_many([dict(mine), dict(bot)])
    _emit_bg("support.message", {"user_id": user["user_id"], "client": {"name": user.get("name"), "email": user.get("email"), "phone": user.get("phone")},
                                 "question": text, "answer": reply, "needs_lawyer": bool(interest == "juridico"), "interest": interest, "mode": mode})
    return {"user": {k: v for k, v in mine.items() if k != "user_id"}, "reply": {k: v for k, v in bot.items() if k != "user_id"}}


USER_COLLECTIONS = ("drive_analyses", "chat_reports", "ai_reports", "ppp_analyses", "doc_requests", "chat_blocks", "rescissions", "cnis_support", "guia_support", "retirement_alerts", "documents", "user_sessions", "chat_messages", "debit_auth", "adhesions", "cases", "triages", "billing_locks", "quizzes",
                    "billings", "notifications", "support_messages", "gov_credentials", "appointments", "testimonials", "legal_messages", "legal_meetings",
                    "legal_doc_requests", "cnis_extraction_logs", "conferences", "credit_ledger", "laudo_orders", "procuracoes", "consents", "protocolo_service")


async def _purge_user(user_id: str):
    for c in USER_COLLECTIONS:
        await db[c].delete_many({"user_id": user_id})
    await db.billing_locks.delete_many({"_id": {"$regex": f"^{re.escape(user_id)}:"}})
    await db.users.delete_one({"user_id": user_id})


@api.post("/account/hard-delete")
async def account_hard_delete(body: DeleteAccountIn, req: Request, user=Depends(get_user)):
    """'Excluir Meus Dados Agora' (LGPD art. 18, VI): apaga na hora os arquivos, cálculos e registros pessoais e encerra a conta."""
    if not body.confirm:
        raise HTTPException(status_code=400, detail="confirmacao_obrigatoria")
    if user.get("real_role") or user.get("role") in ("admin", "doctor", "lawyer"):
        raise HTTPException(status_code=400, detail="conta_profissional")
    uid = user["user_id"]
    _GOV_VAULT.pop(uid, None)
    async for d in db.documents.find({"user_id": uid, "storage_path": {"$exists": True}}, {"_id": 0, "storage_path": 1}):
        with suppress(Exception):
            await run_in_threadpool(_put_object_sync, d["storage_path"], b"", "application/octet-stream")  # sobrescreve o arquivo (o armazenamento não tem apagar)
    tok = (req.headers.get("Authorization") or "").replace("Bearer ", "").strip()
    if tok:
        await db.revoked_tokens.insert_one({"token": tok, "at": now_utc(), "expires_at": now_utc() + timedelta(days=31)})
    await db.med_messages.delete_many({"user_id": uid})
    await _purge_user(uid)
    await db.audit_log.insert_one({"action": "account.hard_delete", "user_id": uid, "at": now_utc()})  # sem dados pessoais
    return {"ok": True}


# ---------------------------------------------------------------- Conferência formal por IA (créditos pré-pagos)
CONFERENCE_PROMPT = (
    "Você é um software de conferência FORMAL de documentos previdenciários. Recebe o texto lido do CNIS e/ou do PPP e as respostas do cliente. "
    "Base normativa obrigatória: Lei 8.213/91, EC 103/2019, Decreto 3.048/99 e a Instrução Normativa PRES/INSS nº 128/2022 (cite o artigo da IN 128 sempre que houver); "
    "pode usar normas complementares (Portarias DIRBEN/INSS 990 e 991/2022, Lei 10.666/2003, LC 123/2006, Lei 8.212/91, NR-15/NR-09, Lei 13.846/2019). "
    "Decomponha cada requisito OBJETIVO aplicável ao benefício (idade, tempo de contribuição, carência, pontos, regras de transição, "
    "indicadores do CNIS como PEXT, PREC-MENOR-MIN, AEXT-VI, IREM-INDPEND, vínculos sem data de saída, remunerações ausentes, e campos formais e limites do PPP: "
    "responsável técnico, NIT, GFIP/código, agente nocivo, intensidade x limite, EPI eficaz, técnica de medição, períodos) e classifique cada item ISOLADAMENTE como 'Cumprido' ou 'Não Cumprido'. "
    "Para CADA item 'Não Cumprido' informe: 'consequencia' (o que a pendência pode resultar no cálculo ou no requerimento, ex.: período não computado, carência menor, "
    "exigência do INSS, indeferimento do enquadramento especial, valor menor) e 'como_corrigir' (providência documental objetiva prevista na norma, ex.: pedido de acerto "
    "de vínculo/remuneração no Meu INSS com CTPS, holerites, termo de rescisão ou declaração do empregador; complementação de contribuição abaixo do mínimo; "
    "solicitação ao empregador de PPP retificado com base no LTCAT; justificação administrativa), com a 'base_legal' do item. "
    "Ao final: 'sintese' com o efeito temporal ou de exclusão de cada item 'Não Cumprido' na simulação (ex.: '-14 meses de carência'); e 'conclusao' em texto corrido, "
    "objetivo, resumindo a situação geral, o que as pendências podem resultar e a ordem de correção sugerida pela norma. "
    "Use linguagem técnica e neutra, sem garantir resultado e sem substituir advogado. Responda SÓ JSON: "
    '{"beneficio":"...","itens":[{"requisito":"...","situacao":"Cumprido|Não Cumprido","base_legal":"...","detalhe":"fato objetivo","consequencia":"...","como_corrigir":"...","documentos":[{"tipo":"ctps|contrato_trabalho|ppp|cnis|guia_inss|comprovante|rg|certidao_nascimento|certidao_casamento|laudo|cat|outros","descricao":"documento exato que o cliente deve enviar"}]}],'
    '"sintese":[{"item":"...","efeito":"..."}],"conclusao":"...","normas":["Lei 8.213/91","IN PRES/INSS 128/2022","..."],'
    '"reanalise":{"beneficio":"benefício mais provável com os documentos","elegivel":true,"explicacao":"nova análise do cliente em 3 a 5 frases simples, usando as respostas já dadas e SÓ os períodos/itens aproveitáveis dos documentos",'
    '"aproveitados":["período ou item que pode ser usado"],"nao_aproveitados":["período ou item que não pode ser usado ainda e por quê"]}}')
CONFERENCE_PROMPT += (" Sempre refaça a análise do cliente no campo 'reanalise': parta das respostas já dadas e substitua o que o cliente declarou pelos dados dos documentos, "
                      "contando só o que pode ser aproveitado (vínculos e remunerações válidos do CNIS; períodos especiais só com PPP válido). "
                      "Quando receber trechos atualizados da IN 128 do portal oficial, eles prevalecem sobre o que você lembra.")

IN128_URL = "https://portalin.inss.gov.br/in"
IN128_KNOWN = {"atualizada_em": "12/08/2026", "ultima_norma": "Instrução Normativa nº 212, de 6 de Agosto de 2026", "verificada_em": "2026-11-27T11:00:00+00:00"}
_IN128_LOCK = asyncio.Lock()


async def _in128_check(force: bool = False) -> dict:
    """Confere a atualização da IN 128 no portal oficial (no máximo a cada 6 horas) e guarda o texto consolidado.
    Se o portal não responder, usa a última versão conferida e avisa no resultado."""
    async with _IN128_LOCK:
        cache = await db.legal_sources.find_one({"key": "in128"}, {"_id": 0}) or {}
        last = cache.get("checked_at")
        if not force and last and (now_utc() - (last if last.tzinfo else last.replace(tzinfo=timezone.utc))) < timedelta(hours=6):
            return cache
        import html as _html
        try:
            async with httpx.AsyncClient(timeout=45, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (Aposentei! conferencia IN 128)", "Accept-Language": "pt-BR"}) as hc:
                r = await hc.get(IN128_URL)
            r.raise_for_status()
            t = _html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", r.text)))
            t = re.sub(r"[ \t\r\f\v]+", " ", t)
            m = re.search(r"Atualizada em\s*(\d{2}/\d{2}/\d{4})\s*-\s*([^\n]{5,140}?\d{4})", t)
            if not m or "Art. 1" not in t:
                raise ValueError("conteudo_inesperado")
            upd = {"key": "in128", "status": "ok", "atualizada_em": m.group(1), "ultima_norma": m.group(2).strip(), "text": t[:3_000_000],
                   "hash": _hashlib.sha256(t.encode()).hexdigest(), "checked_at": now_utc(), "verified_at": now_utc(), "error": None}
            if cache.get("hash") and cache["hash"] != upd["hash"]:
                upd["changed_at"] = now_utc()
                _notify_admin_bg("IN 128 atualizada no portal do INSS", [f"Atualizada em {upd['atualizada_em']} — {upd['ultima_norma']}", "As novas conferências já usam o texto novo."])
        except Exception as e:
            logger.warning("in128 check failed: %s", e)
            upd = {"key": "in128", "status": "indisponivel", "checked_at": now_utc(), "error": str(e)[:200]}
            for k in ("atualizada_em", "ultima_norma"):
                upd[k] = cache.get(k) or IN128_KNOWN[k]
            upd["verified_at"] = cache.get("verified_at") or datetime.fromisoformat(IN128_KNOWN["verificada_em"])
        await db.legal_sources.update_one({"key": "in128"}, {"$set": upd}, upsert=True)
        return {**cache, **upd}


_IN128_TERMS = {"cnis": ("CNIS", "indicador", "pendência", "extemporâne", "acerto", "vínculo", "remuneração", "carência", "salário de contribuição"),
                "ppp": ("PPP", "Perfil Profissiográfico", "agente nocivo", "LTCAT", "EPI", "atividade especial", "tempo especial", "exposição")}


def _in128_excerpts(text: str, kinds: list, limit: int = 24000) -> str:
    """Escolhe os artigos da IN 128 mais ligados ao CNIS/PPP enviados (o texto inteiro é grande demais para a IA)."""
    if not text:
        return ""
    arts = re.split(r"(?=\bArt\. ?\d+[º°]?[-A-Z]*\.? )", text)
    terms = [w.lower() for k in kinds for w in _IN128_TERMS.get(k, ())]
    scored = sorted(((sum(a.lower().count(w) for w in terms), i, a.strip()) for i, a in enumerate(arts) if len(a) > 40), reverse=True)
    out, n = [], 0
    for sc, i, a in scored:
        if sc <= 0 or n + len(a) > limit:
            continue
        out.append((i, a[:3000]))
        n += len(a[:3000])
    return "\n".join(a for _, a in sorted(out))


CONTRIB_BENEFITS = {"aposentadoria_idade", "aposentadoria_tempo", "aposentadoria_especial", "aposentadoria_pcd", "aposentadoria_professor", "aposentadoria_invalidez",
                    "auxilio_doenca", "auxilio_acidente", "salario_maternidade", "pensao_morte", "aposentadoria_rural"}


async def _cnis_ppp_requirements(user_id: str) -> dict:
    """Regra: análise com contribuição ou vínculo de trabalho exige CNIS; com tempo especial, exige também o PPP."""
    t = await db.triages.find_one({"user_id": user_id}, {"_id": 0}, sort=[("created_at", DESCENDING)]) or {}
    a, ben = t.get("answers") if isinstance(t.get("answers"), dict) else {}, t.get("recommended_benefit") or ""
    qa = " ".join(f"{x.get('q')} {x.get('a')}" for x in (t.get("qa") or []) if isinstance(x, dict)).lower()
    special = bool(a.get("trabalho_perigoso")) or ben == "aposentadoria_especial" or any(w in qa for w in ("insalubr", "periculos", "especial", "ruído", "agente nocivo"))
    contrib = special or ben in CONTRIB_BENEFITS or bool(a.get("trabalhou_com_carteira")) or int(a.get("anos_contribuicao") or 0) > 0 or any(w in qa for w in ("carteira assinada", "contribu", "carnê", "mei"))
    have = {d["kind"] async for d in db.documents.find({"user_id": user_id, "kind": {"$in": ["cnis", "ppp"]}, "deleted_at": None}, {"_id": 0, "kind": 1})}
    return {"need_cnis": contrib, "need_ppp": special, "has_cnis": "cnis" in have, "has_ppp": "ppp" in have,
            "missing": [k for k, need in (("cnis", contrib), ("ppp", special)) if need and k not in have]}


@api.get("/conference/requirements")
async def conference_requirements(user=Depends(get_user)):
    r = await _cnis_ppp_requirements(user["user_id"])
    c = await db.legal_sources.find_one({"key": "in128"}, {"_id": 0, "text": 0, "hash": 0}) or {}
    r["in128"] = {"atualizada_em": c.get("atualizada_em") or IN128_KNOWN["atualizada_em"], "ultima_norma": c.get("ultima_norma") or IN128_KNOWN["ultima_norma"], "status": c.get("status") or "nao_verificada"}
    return r


@api.post("/admin/in128/check")
async def admin_in128_check(admin=Depends(require_admin)):
    c = await _in128_check(force=True)
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in c.items() if k not in ("text", "hash")}


async def _credit_price() -> float:
    return float((await _get_config()).get("price_conference") or 100.0)  # crédito: análise do CNIS/PPP e emissão do CNIS


@api.get("/credits")
async def credits_get(user=Depends(get_user)):
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "ai_credits": 1})
    hist = await db.credit_ledger.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).to_list(50)
    confs = await db.conferences.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).to_list(20)
    iso = lambda r: {**r, **{k: r[k].isoformat() for k in ("created_at", "paid_at") if r.get(k)}}
    return {"balance": int((u or {}).get("ai_credits") or 0), "price": await _credit_price(), "history": [iso(h) for h in hist], "conferences": [iso(c) for c in confs]}


class CreditBuyIn(BaseModel):
    qty: int = Field(1, ge=1, le=10)
    installments: int = Field(1, ge=1, le=2)  # até 2x no cartão, com a taxa do parcelamento pelo cliente


@api.post("/credits/buy")
async def credits_buy(body: CreditBuyIn, user=Depends(get_user)):
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not u.get("cpf"):
        raise HTTPException(status_code=400, detail="cpf_obrigatorio")
    value = round(await _credit_price() * body.qty, 2)
    ref_pct = 0.0
    if u.get("referred_by") and not u.get("referral_rewarded") and not await db.credit_ledger.find_one(
            {"user_id": user["user_id"], "kind": "RECARGA_B2C", "$or": [{"status": "pago"}, {"referral_pct": {"$gt": 0}}]}, {"_id": 1}):
        ref_pct = float((await _get_config()).get("referral_discount_pct") or 0)  # Indicação Premiada: desconto em 1 crédito, só na 1ª compra
        value = round(value - await _credit_price() * ref_pct / 100, 2)
    cust = await _asaas_customer(u)
    due = (datetime.now(TZ).date() + timedelta(days=2)).isoformat()
    desc = f"Aposentei! — {body.qty} crédito(s): análise de CNIS/PPP e emissão do CNIS (software)"
    if body.installments > 1:
        opt = next(o for o in _card_options(value, {**(await _get_config()), "card_discount_pct": 0, "card_max_installments": 2}) if o["n"] == 2)
        p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "CREDIT_CARD", "installmentCount": 2, "totalValue": opt["total"], "dueDate": due,
                                               "description": f"{desc} — 2x de {_brl(opt['installment'])} (taxa incluída)", "externalReference": user["user_id"]})
        value = opt["total"]
    else:
        p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "UNDEFINED", "value": value, "dueDate": due, "description": desc, "externalReference": user["user_id"]})
    row = {"entry_id": f"cl_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], "kind": "RECARGA_B2C", "qty": body.qty, "value": value,
           "status": "aguardando_pagamento", "asaas_payment_id": p["id"], "asaas_installment_id": p.get("installment"), "installments": body.installments,
           "invoice_url": p.get("invoiceUrl"), "created_at": now_utc(), "referral_pct": ref_pct or None}
    await db.credit_ledger.insert_one(dict(row))
    return {**row, "created_at": row["created_at"].isoformat()}


async def _credits_mark_paid(p: dict):
    r = await db.credit_ledger.find_one_and_update({"$or": [{"asaas_payment_id": p.get("id")}, {"asaas_installment_id": p.get("installment") or "-"}], "status": "aguardando_pagamento"},
                                                   {"$set": {"status": "pago", "paid_at": now_utc()}})
    if r:
        await db.users.update_one({"user_id": r["user_id"]}, {"$inc": {"ai_credits": r["qty"]}})
        await _notify(r["user_id"], "Créditos liberados", f"{r['qty']} crédito(s) de Conferência por IA já estão na sua conta.", "pagamento")
        if r.get("referral_pct"):
            await _reward_referral(r["user_id"], r["referral_pct"])


@api.get("/admin/credits")
async def admin_credits(admin=Depends(require_admin)):
    """Painel de acompanhamento de créditos: vendas, consumo e saldo de cada cliente."""
    rows = await db.credit_ledger.find({}, {"_id": 0}).sort("created_at", DESCENDING).to_list(300)
    names = {u["user_id"]: u async for u in db.users.find({"user_id": {"$in": list({r["user_id"] for r in rows})}}, {"_id": 0, "user_id": 1, "name": 1, "email": 1, "ai_credits": 1})}
    paid = [r for r in rows if r["kind"] == "RECARGA_B2C" and r["status"] == "pago"]
    return {"totals": {"vendidos": sum(r["qty"] for r in paid), "receita": round(sum(r.get("value") or 0 for r in paid), 2),
                       "consumidos": -sum(r["qty"] for r in rows if r["kind"] == "CONSUMO_CONFERENCIA"),
                       "pendentes": sum(1 for r in rows if r["status"] == "aguardando_pagamento"),
                       "saldo_clientes": sum(int(u.get("ai_credits") or 0) for u in names.values())},
            "rows": [{**r, "name": names.get(r["user_id"], {}).get("name"), "email": names.get(r["user_id"], {}).get("email"), "balance": int(names.get(r["user_id"], {}).get("ai_credits") or 0),
                      **{k: r[k].isoformat() for k in ("created_at", "paid_at") if r.get(k)}} for r in rows]}


@api.post("/conference")
async def conference_run(user=Depends(get_user)):
    """Consome 1 crédito e confere o CNIS/PPP item por item (Cumprido / Não Cumprido) com a síntese matemática. Sem parecer jurídico."""
    docs = await db.documents.find({"user_id": user["user_id"], "kind": {"$in": ["cnis", "ppp"]}, "deleted_at": None}, {"_id": 0, "kind": 1, "analysis": 1, "filename": 1}).to_list(10)
    docs = [d for d in docs if d.get("analysis")]
    if not docs:
        raise HTTPException(status_code=400, detail="sem_cnis_ppp")
    req = await _cnis_ppp_requirements(user["user_id"])
    have = {d["kind"] for d in docs}
    if req["need_cnis"] and "cnis" not in have:
        raise HTTPException(status_code=400, detail="falta_cnis")
    if req["need_ppp"] and "ppp" not in have:
        raise HTTPException(status_code=400, detail="falta_ppp")
    in128 = await _in128_check()  # verificação de atualização da IN 128 antes de emitir a conferência
    if not await db.users.find_one_and_update({"user_id": user["user_id"], "ai_credits": {"$gte": 1}}, {"$inc": {"ai_credits": -1}}):
        raise HTTPException(status_code=402, detail="sem_creditos")
    conf_id = f"cf_{uuid.uuid4().hex[:10]}"
    await db.conferences.insert_one({"conf_id": conf_id, "user_id": user["user_id"], "status": "processando", "result": {"itens": []}, "docs": sorted(have), "created_at": now_utc()})
    asyncio.create_task(_conference_job(user, conf_id, docs, have, in128))
    return Response(status_code=202, content=json.dumps({"conf_id": conf_id, "status": "processando"}), media_type="application/json")


async def _conference_job(user: dict, conf_id: str, docs: list, have: set, in128: dict):
    """Roda em segundo plano (a IA leva ~1 min, mais que o limite do gateway). O app consulta /credits até ficar pronto."""
    t = await db.triages.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)]) or {}
    facts = "\n".join([f"Respostas do cliente: {json.dumps(t.get('answers') or [], ensure_ascii=False, default=str)[:3000]}"] +
                      [f"{d['kind'].upper()} ({d.get('filename')}):\n{d['analysis'][:6000]}" for d in docs])
    exc = _in128_excerpts(in128.get("text") or "", sorted(have))
    facts += (f"\n\nIN PRES/INSS 128/2022 — versão consolidada atualizada em {in128.get('atualizada_em')} ({in128.get('ultima_norma')})."
              + (f" Trechos do portal oficial:\n{exc}" if exc else " (texto do portal indisponível agora: use a versão consolidada mais recente que você conhece e cite os artigos)."))
    try:
        out = _parse_json(await _llm_send(CONFERENCE_PROMPT, facts))
        if not out.get("itens"):
            raise ValueError("vazio")
    except Exception as e:
        logger.error("conference %s failed: %s", conf_id, e)
        await db.users.update_one({"user_id": user["user_id"]}, {"$inc": {"ai_credits": 1}})  # devolve o crédito
        await db.conferences.update_one({"conf_id": conf_id}, {"$set": {"status": "erro", "error": "ia_indisponivel"}})
        return
    for it in out.get("itens") or []:  # checklist de correção: só os itens "Não Cumprido" pedem documentos
        ok = str(it.get("situacao") or "").lower().startswith("cumprido")
        it["documentos"] = [] if ok else [{"tipo": d.get("tipo") if d.get("tipo") in KIND_LABEL else "outros", "descricao": str(d.get("descricao") or "")[:300], "done": False}
                                           for d in (it.get("documentos") or []) if isinstance(d, dict)][:5]
    va = in128.get("verified_at")
    out["in128"] = {"fonte": IN128_URL, "atualizada_em": in128.get("atualizada_em"), "ultima_norma": in128.get("ultima_norma"),
                    "status": in128.get("status"), "verificada_em": va.isoformat() if isinstance(va, datetime) else va}
    conf = {"conf_id": conf_id}
    ra = out.get("reanalise") if isinstance(out.get("reanalise"), dict) else None
    if ra and t.get("triage_id"):  # refaz a análise do cliente com o que os documentos permitem usar
        ai = {**(t.get("ai_result") or {}), "benefit_name": ra.get("beneficio") or (t.get("ai_result") or {}).get("benefit_name"),
              "elegivel": ra.get("elegivel") is not False, "explicacao": ra.get("explicacao") or "", "revised_by_docs": True, "revised_conf_id": conf["conf_id"], "revised_at": now_utc()}
        await db.triages.update_one({"triage_id": t["triage_id"]}, {"$set": {"ai_result": ai}})
        await _notify(user["user_id"], "Sua análise foi refeita", "Refizemos a sua análise com o CNIS/PPP enviado, usando só o que pode ser aproveitado. Veja em Conferência por IA.", "info")
    await db.conferences.update_one({"conf_id": conf_id}, {"$set": {"status": "pronto", "result": out, "done_at": now_utc()}})
    await db.credit_ledger.insert_one({"entry_id": f"cl_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], "kind": "CONSUMO_CONFERENCIA", "qty": -1, "status": "debitado",
                                       "ref": conf_id, "created_at": now_utc()})
    await _notify(user["user_id"], "Conferência pronta", "A conferência do seu CNIS/PPP está pronta. Veja em Conferência por IA.", "info")


class ConfDocIn(BaseModel):
    item: int = Field(ge=0, le=60)
    doc: int = Field(ge=0, le=10)
    doc_id: str


@api.post("/conference/{conf_id}/docs")
async def conference_doc_sent(conf_id: str, body: ConfDocIn, user=Depends(get_user)):
    """Checklist de correção: liga o documento enviado à tarefa, marca como feita e avisa a equipe."""
    c = await db.conferences.find_one({"conf_id": conf_id, "user_id": user["user_id"]}, {"_id": 0})
    d = await db.documents.find_one({"doc_id": body.doc_id, "user_id": user["user_id"]}, {"_id": 0, "filename": 1})
    try:
        it = c["result"]["itens"][body.item]
        task = it["documentos"][body.doc]
    except (TypeError, KeyError, IndexError):
        raise HTTPException(status_code=404, detail="not_found")
    if not d:
        raise HTTPException(status_code=404, detail="documento_nao_encontrado")
    key = f"result.itens.{body.item}.documentos.{body.doc}"
    await db.conferences.update_one({"conf_id": conf_id}, {"$set": {f"{key}.done": True, f"{key}.doc_id": body.doc_id, f"{key}.sent_at": now_utc()}})
    who = f"{user.get('name') or 'Cliente'} ({user.get('email') or '-'})"
    label = task.get("descricao") or KIND_LABEL.get(task.get("tipo"), "documento")
    _notify_admin_bg("Documento enviado no checklist de correção", [f"Cliente: {who}", f"Pendência: {it.get('requisito') or '-'}", f"Documento: {label} ({d.get('filename')})"])
    async for a in db.users.find({"role": "admin"}, {"_id": 0, "user_id": 1}):
        await _notify(a["user_id"], "Checklist de correção", f"{who} enviou: {label}.", "tarefa")
    c = await db.conferences.find_one({"conf_id": conf_id}, {"_id": 0})
    return {**c, "created_at": c["created_at"].isoformat()}


def _conference_pdf(user: dict, c: dict) -> bytes:
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors as rlc
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=48, rightMargin=48, topMargin=44, bottomMargin=54, title="Conferência do CNIS/PPP — Aposentei!")
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=10.5, leading=15)
    small = ParagraphStyle("s", parent=body, fontSize=9, leading=12.5, textColor=rlc.HexColor("#4A5260"))
    h2 = ParagraphStyle("h2", parent=body, fontSize=13, leading=18, spaceBefore=8, spaceAfter=4, fontName="Helvetica-Bold")
    r = c.get("result") or {}
    head = Table([[RLImage(_io_bytes(LOGO_PNG), width=44, height=44), Paragraph("<font size=18><b>Aposent<font color='#1F5FD6'>ei!</font></b></font>", body)]], colWidths=[56, 440])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    when = c["created_at"].astimezone(TZ).strftime("%d/%m/%Y %H:%M") if isinstance(c.get("created_at"), datetime) else ""
    story = [head, Spacer(1, 10), Paragraph("<b>CONFERÊNCIA DO CNIS / PPP</b>", ParagraphStyle("t", parent=ss["Title"], fontSize=15)),
             Paragraph(f"Cliente: {_esc(user.get('name') or '-')} — CPF {_fmt_cpf(user.get('cpf'))}<br/>Benefício: {_esc(r.get('beneficio') or '-')}<br/>"
                       f"Documentos conferidos: {_esc(', '.join(x.upper() for x in c.get('docs') or []))} · Gerado em {when}", body), Spacer(1, 8),
             Paragraph("Itens conferidos", h2)]
    for i, it in enumerate(r.get("itens") or [], 1):
        ok = str(it.get("situacao") or "").lower().startswith("cumprido")
        cell = [Paragraph(f"<b>{i}. {_esc(it.get('requisito') or '')}</b> — <font color='{'#1E7A3C' if ok else '#B3261E'}'><b>{'Cumprido' if ok else 'Não Cumprido'}</b></font>", body)]
        for lab, k in (("", "detalhe"), ("Base legal: ", "base_legal")):
            if it.get(k):
                cell.append(Paragraph(f"{lab}{_esc(it[k])}", small))
        if not ok:
            for lab, k in (("Pode resultar em: ", "consequencia"), ("Como corrigir: ", "como_corrigir")):
                if it.get(k):
                    cell.append(Paragraph(f"<b>{lab}</b>{_esc(it[k])}", body))
            for dd in it.get("documentos") or []:
                cell.append(Paragraph(f"{'[x]' if dd.get('done') else '[ ]'} Enviar: {_esc(dd.get('descricao') or KIND_LABEL.get(dd.get('tipo'), ''))}{' (enviado)' if dd.get('done') else ''}", small))
        t = Table([[cell]], colWidths=[496])
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, rlc.HexColor("#C9D1DC")), ("BACKGROUND", (0, 0), (-1, -1), rlc.HexColor("#FFFFFF" if ok else "#FFF6F5")),
                               ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        story += [t, Spacer(1, 5)]
    if r.get("sintese"):
        story.append(Paragraph("Síntese matemática", h2))
        story += [Paragraph(f"• {_esc(s.get('item') or '')}: <b>{_esc(s.get('efeito') or '')}</b>", body) for s in r["sintese"] if isinstance(s, dict)]
    if r.get("conclusao"):
        story += [Paragraph("Conclusão", h2), Paragraph(_esc(r["conclusao"]), body)]
    ra = r.get("reanalise") if isinstance(r.get("reanalise"), dict) else None
    if ra:
        story += [Paragraph("Nova análise com os seus documentos", h2), Paragraph(f"<b>{_esc(ra.get('beneficio') or '')}</b> — {_esc(ra.get('explicacao') or '')}", body)]
        for lab, k in (("Pode ser usado", "aproveitados"), ("Ainda não pode ser usado", "nao_aproveitados")):
            if ra.get(k):
                story.append(Paragraph(f"<b>{lab}:</b> " + _esc("; ".join(map(str, ra[k]))), small))
    if r.get("normas"):
        story += [Spacer(1, 6), Paragraph("Base normativa: " + _esc(" · ".join(map(str, r["normas"]))), small)]
    if r.get("in128"):
        i1 = r["in128"]
        story.append(Paragraph(f"IN PRES/INSS 128/2022 conferida em {IN128_URL}: atualizada em {_esc(i1.get('atualizada_em') or '-')} ({_esc(i1.get('ultima_norma') or '-')})"
                               + ("" if i1.get("status") == "ok" else " — portal indisponível no momento; usada a última versão conferida."), small))

    def _foot(cv, _d):
        cv.saveState(); cv.setFont("Helvetica", 7.5); cv.setFillGray(0.35)
        cv.drawCentredString(A4[0] / 2, 32, "Estimativas matemáticas geradas por software (Aposentei!) com base na Lei 8.213/91 e na IN PRES/INSS 128/2022.")
        cv.drawCentredString(A4[0] / 2, 22, "Não são parecer jurídico e não substituem advogado.")
        cv.restoreState()
    doc.build(story, onFirstPage=_foot, onLaterPages=_foot)
    return buf.getvalue()


@api.get("/conference/{conf_id}/pdf")
async def conference_pdf(conf_id: str, user=Depends(get_user)):
    c = await db.conferences.find_one({"conf_id": conf_id, "user_id": user["user_id"]}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="not_found")
    if c["created_at"].tzinfo is None:
        c["created_at"] = c["created_at"].replace(tzinfo=timezone.utc)
    pdf = await run_in_threadpool(_conference_pdf, user, c)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="conferencia_{conf_id}.pdf"'})


@api.delete("/admin/clients/{user_id}")
async def admin_delete_client(user_id: str, admin=Depends(require_admin)):
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "user_id": 1, "role": 1, "email": 1, "name": 1, "deletion_requested_at": 1})
    if u is None:
        raise HTTPException(status_code=404, detail="not_found")
    if u.get("role") == "admin":
        raise HTTPException(status_code=400, detail="nao_pode_excluir_admin")
    if u.get("deletion_requested_at") and u.get("email"):  # exclusão pedida pelo próprio cliente: avisa o resultado
        with suppress(Exception):
            await send_email(to=u["email"], subject="Sua conta no Aposentei! foi excluída", force=True,
                             html=f"<p>Olá, {_esc(u.get('name') or '')}.</p><p>Concluímos o seu pedido: a sua conta e os seus dados foram excluídos do Aposentei!</p><p>Obrigado por ter usado o app. Equipe Aposentei!</p>")
    await _purge_user(user_id)
    await db.audit_log.insert_one({"action": "client.deleted", "user_id": user_id, "email": u.get("email"), "by": admin["email"], "at": now_utc()})
    return {"ok": True}


@api.get("/admin/clients/{user_id}/support")
async def admin_support_history(user_id: str, admin=Depends(require_admin)):
    return await db.support_messages.find({"user_id": user_id}, {"_id": 0}).sort("created_at", ASCENDING).to_list(500)


@api.get("/voice/tts")
async def voice_tts(text: str, user=Depends(get_user)):
    """Generate MP3 audio for AI reply (GET so audio players can stream it via ?token=)."""
    from emergentintegrations.llm.openai import OpenAITextToSpeech
    try:
        tts = OpenAITextToSpeech(api_key=EMERGENT_LLM_KEY)
        audio_bytes = await tts.generate_speech(text=text[:2000], model="tts-1", voice="nova", speed=0.9, response_format="mp3")
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as e:
        logger.error("tts error: %s", e)
        raise HTTPException(status_code=500, detail="tts_failed")


# ---------------------------------------------------------------- Benefits
@api.get("/benefits")
async def list_benefits(user=Depends(get_user)):
    return [{"key": k, "name": v} for k, v in BENEFIT_INFO.items()]


# ---------------------------------------------------------------- Mount
# ---------------------------------------------------------------- Depoimentos (cliente escreve após a concessão; equipe aprova)
TESTIMONIAL_STATUS = {"pendente": "Aguardando aprovação", "aprovado": "Publicado", "recusado": "Não publicado"}


async def _granted(user_id: str) -> bool:
    return bool(await db.cases.find_one({"user_id": user_id, "status": "deferido"}, {"_id": 1}))


async def _benefit_label(user_id: str) -> str:
    t = await db.triages.find_one({"user_id": user_id}, {"_id": 0, "ai_result": 1, "recommended_benefit": 1}, sort=[("created_at", DESCENDING)]) or {}
    return (t.get("ai_result") or {}).get("benefit_name") or BENEFIT_INFO.get(t.get("recommended_benefit") or "", "") or ""


@api.get("/testimonial")
async def my_testimonial(user=Depends(get_user)):
    t = await db.testimonials.find_one({"user_id": user["user_id"]}, {"_id": 0, "user_id": 0})
    return {"eligible": await _granted(user["user_id"]), "testimonial": t}


class TestimonialIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str
    consent: bool


@api.post("/testimonial")
async def save_testimonial(body: TestimonialIn, user=Depends(get_user)):
    if not body.consent:
        raise HTTPException(status_code=400, detail="sem_autorizacao")
    await _save_testimonial(user, body.rating, body.text)
    return {"ok": True, "status": "pendente"}


async def _save_testimonial(user: dict, rating: int, raw_text: str):
    if not await _granted(user["user_id"]):
        raise HTTPException(status_code=400, detail="beneficio_nao_concedido")
    text = re.sub(r"\s+", " ", raw_text).strip()
    if not 20 <= len(text) <= 600:
        raise HTTPException(status_code=400, detail="texto_tamanho")
    city = "/".join(x for x in (user.get("cidade") or "", user.get("uf") or "") if x)
    doc = {"user_id": user["user_id"], "name": user.get("name") or "Cliente", "city": city, "benefit": await _benefit_label(user["user_id"]),
           "rating": rating, "text": text, "status": "pendente", "consent_at": now_utc(), "updated_at": now_utc()}
    await db.testimonials.update_one({"user_id": user["user_id"]}, {"$set": doc, "$setOnInsert": {"testimonial_id": f"dep_{uuid.uuid4().hex[:10]}", "created_at": now_utc()}}, upsert=True)


def _testimonial_token(user_id: str) -> str:
    return jwt.encode({"sub": user_id, "purpose": "testimonial", "exp": int((now_utc() + timedelta(days=60)).timestamp())}, JWT_SECRET, algorithm=JWT_ALG)


async def _user_from_testimonial_token(t: str) -> Optional[dict]:
    try:
        p = jwt.decode(t, JWT_SECRET, algorithms=[JWT_ALG])
    except Exception:
        return None
    if p.get("purpose") != "testimonial":
        return None
    return await db.users.find_one({"user_id": p.get("sub"), "deletion_requested_at": None}, {"_id": 0, "password_hash": 0})


_WEB_FORM_CSS = ("label{display:block;font-weight:700;margin:16px 0 6px}input[type=email],input[type=password],textarea{width:100%;box-sizing:border-box;font-size:19px;padding:14px;border:2px solid #DDE3EC;border-radius:12px;font-family:inherit}"
                 "textarea{min-height:150px}button{width:100%;border:0;cursor:pointer;font-family:inherit}.stars{display:flex;gap:8px;flex-direction:row-reverse;justify-content:flex-end}"
                 ".stars input{display:none}.stars label{font-size:44px;color:#C9CED8;margin:0;cursor:pointer}.stars input:checked~label,.stars label:hover,.stars label:hover~label{color:#E0A800}"
                 ".chk{display:flex;gap:12px;align-items:flex-start;font-weight:400}.chk input{width:28px;height:28px;flex-shrink:0}.err{color:#B42318;font-weight:700}.ok{color:#1E6B47;font-weight:700}")
_EXPIRED = "<div class='w'><h1>Link expirado</h1><p>Abra o app Aposentei! e toque em <b>Conte sua história</b> na tela inicial.</p></div>"


def _testimonial_page(t: str, user: dict, err: str = "", text: str = "", rating: int = 5):
    stars = "".join(f"<input type='radio' id='s{n}' name='rating' value='{n}'{' checked' if n == rating else ''}><label for='s{n}' aria-label='{n} estrelas'>★</label>" for n in range(5, 0, -1))
    err_html = f"<p class='err'>{_esc(err)}</p>" if err else ""
    return _page("Deixe seu depoimento — Aposentei!", f"""<style>{_WEB_FORM_CSS}</style><div class='hero'><div class='w' style='padding:0'><h1>Seu benefício saiu! 🎉</h1>
<p>Olá, {_esc((user.get('name') or '').split(' ')[0])}. Conte como foi: a sua história ajuda outras pessoas a buscarem o direito delas.</p></div></div>
<div class='w'><form method='post' action='/api/depoimento' class='card'><input type='hidden' name='t' value='{_esc(t)}'>
{err_html}<label>Sua nota</label><div class='stars'>{stars}</div>
<label for='txt'>Seu depoimento</label><textarea id='txt' name='text' maxlength='600' required minlength='20' placeholder='Ex.: Consegui meu benefício sem sair de casa. A equipe me ajudou em tudo.'>{_esc(text)}</textarea>
<label class='chk'><input type='checkbox' name='consent' value='1' required> Autorizo publicar este depoimento com o meu nome completo, cidade e benefício na página de divulgação do Aposentei! Posso pedir para retirar quando quiser.</label>
<button class='btn p' type='submit'>Enviar depoimento</button></form></div>""")


@api.get("/depoimento")
async def testimonial_web(t: str = ""):
    user = await _user_from_testimonial_token(t)
    if not user:
        return _page("Link expirado — Aposentei!", _EXPIRED)
    if not await _granted(user["user_id"]):
        return _page("Aposentei!", "<div class='w'><h1>Ainda não disponível</h1><p>O depoimento fica disponível depois que o benefício for concedido.</p></div>")
    return _testimonial_page(t, user)


@api.post("/depoimento")
async def testimonial_web_send(t: str = Form(""), rating: str = Form("5"), text: str = Form(""), consent: str = Form("")):
    user = await _user_from_testimonial_token(t)
    if not user:
        return _page("Link expirado — Aposentei!", _EXPIRED)
    rating = min(5, max(1, int(rating) if rating.isdigit() else 5))
    if not consent:
        return _testimonial_page(t, user, "Marque a autorização para publicarmos.", text, rating)
    try:
        await _save_testimonial(user, rating, text)
    except HTTPException as e:
        msg = {"texto_tamanho": "Escreva pelo menos 20 letras (até 600).", "beneficio_nao_concedido": "O depoimento fica disponível depois que o benefício for concedido."}.get(e.detail, "Não foi possível enviar.")
        return _testimonial_page(t, user, msg, text, rating)
    return _page("Obrigado! — Aposentei!", "<div class='w'><h1>Obrigado! 💙</h1><div class='card'><p class='ok'>Recebemos o seu depoimento.</p><p>A equipe vai conferir e publicar na nossa página. Você acompanha e pode retirar quando quiser pelo app, em <b>Meu depoimento</b>.</p></div></div>")


# ---------------------------------------------------------------- Exclusão de conta pela internet (exigência da Google Play)
def _delete_page(msg: str = "", ok: bool = False):
    err_html = f"<p class='err'>{_esc(msg)}</p>" if msg else ""
    body = (f"<div class='card'><p class='ok'>{_esc(msg)}</p></div>" if ok else
            f"""<form method='post' action='/api/excluir-conta' class='card'>{err_html}
<p>Informe o e-mail e a senha da sua conta. Se você entra com Google ou Facebook, deixe a senha em branco: vamos confirmar o pedido pelo seu e-mail.</p>
<label for='em'>E-mail da conta</label><input id='em' type='email' name='email' required autocomplete='email'>
<label for='pw'>Senha</label><input id='pw' type='password' name='password' autocomplete='current-password'>
<label class='chk'><input type='checkbox' name='confirm' value='1' required> Quero excluir a minha conta e os meus dados.</label>
<button class='btn p' type='submit' style='background:#B42318'>Excluir minha conta</button></form>""")
    return _page("Excluir conta — Aposentei!", f"""<style>{_WEB_FORM_CSS}</style><div class='w'><h1>Excluir minha conta</h1>
<div class='card'><p><b>Como funciona:</b> o acesso é encerrado na hora e o login do Meu INSS é apagado. A equipe valida o pedido em até 7 dias; sem pendências (pagamentos ou processos em andamento), a conta e os dados são apagados e você recebe um e-mail com o resultado. Guardamos apenas o que a lei obriga (por exemplo, dados fiscais).</p>
<p>Também é possível excluir pelo app: <b>Perfil &gt; Excluir minha conta</b>.</p></div>{body}
<p class='muted'><a href='/api/termos'>Termos de Uso</a> · <a href='/api/privacidade'>Política de Privacidade</a> · <a href='/api/conheca'>Conheça o Aposentei!</a></p></div>""")


@api.get("/excluir-conta")
async def delete_account_web():
    return _delete_page()


@api.post("/excluir-conta")
async def delete_account_web_send(email: str = Form(""), password: str = Form(""), confirm: str = Form("")):
    if not confirm:
        return _delete_page("Marque a confirmação para continuar.")
    email = email.strip().lower()
    u = await db.users.find_one({"email": email, "deletion_requested_at": None}, {"_id": 0}) if email else None
    if u and u.get("role") == "admin":
        u = None
    if password:
        since = now_utc() - timedelta(minutes=15)
        if await db.web_delete_attempts.count_documents({"email": email, "at": {"$gte": since}}) >= 5:
            return _delete_page("Muitas tentativas. Aguarde 15 minutos e tente de novo, ou exclua pelo app em Perfil > Excluir minha conta.")
        if not u or not u.get("password_hash") or not verify_password(password, u["password_hash"]):
            await db.web_delete_attempts.insert_one({"email": email, "at": now_utc()})
            return _delete_page("E-mail ou senha incorretos.")
        await _start_deletion(u, via="web")
        return _delete_page("Pedido recebido. O acesso à conta foi encerrado e a equipe vai concluir a exclusão em até 7 dias. Você receberá um e-mail com o resultado.", ok=True)
    if u:
        await db.deletion_requests.insert_one({"user_id": u["user_id"], "email": email, "at": now_utc(), "status": "confirmar_por_email"})
        cfg = await _get_config()
        if cfg.get("notify_email"):
            with suppress(Exception):
                await send_email(to=cfg["notify_email"], subject=f"Pedido de exclusão pela internet — {u.get('name') or ''}",
                                 html=f"<p>{_esc(u.get('name') or '')} ({_esc(email)}) pediu a exclusão da conta pela página da internet, sem senha (login Google/Facebook). Confirme com o cliente por e-mail antes de excluir.</p>")
    return _delete_page("Pedido recebido. Se existir uma conta com esse e-mail, vamos confirmar a exclusão pelo próprio e-mail em até 7 dias.", ok=True)


@api.delete("/testimonial")
async def delete_testimonial(user=Depends(get_user)):
    await db.testimonials.delete_one({"user_id": user["user_id"]})
    return {"ok": True}


@api.get("/admin/testimonials")
async def admin_testimonials(admin=Depends(require_admin)):
    rows = await db.testimonials.find({}, {"_id": 0}).sort("updated_at", DESCENDING).to_list(300)
    for r in rows:
        r["status_label"] = TESTIMONIAL_STATUS.get(r.get("status"), r.get("status"))
    return rows


class TestimonialStatusIn(BaseModel):
    status: str


@api.post("/admin/testimonials/{testimonial_id}/status")
async def admin_testimonial_status(testimonial_id: str, body: TestimonialStatusIn, admin=Depends(require_admin)):
    if body.status not in ("aprovado", "recusado"):
        raise HTTPException(status_code=400, detail="status_invalido")
    r = await db.testimonials.update_one({"testimonial_id": testimonial_id}, {"$set": {"status": body.status, "reviewed_by": admin["email"], "reviewed_at": now_utc()}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


async def _testimonials_html() -> str:
    rows = await db.testimonials.find({"status": "aprovado"}, {"_id": 0}).sort("reviewed_at", DESCENDING).to_list(6)
    if not rows:
        return ""
    cards = "".join(
        f"<div class='dep'><div class='stars' aria-label='{r['rating']} de 5 estrelas'>{'★' * r['rating']}{'☆' * (5 - r['rating'])}</div>"
        f"<p>“{_esc(r['text'])}”</p><b>{_esc(r['name'])}</b><span>{_esc(r.get('city') or '')}{' · ' if r.get('city') and r.get('benefit') else ''}{_esc(r.get('benefit') or '')}</span></div>"
        for r in rows)
    return ("<section><div class='w'><h2>Quem usou, aprovou</h2><p class='sub'>Histórias reais de clientes que tiveram o benefício concedido.</p>"
            f"<div class='deps'>{cards}</div></div></section>")


# ---------------------------------------------------------------- Análise do PPP (parecer pago) e documentos pedidos pelo advogado
PPP_STATUS = {"aguardando_pagamento": "Aguardando pagamento", "pago": "Pago — análise em andamento", "liberado": "Análise liberada", "cancelado": "Cancelado"}
PPP_PROMPT = (
    "Você é um assistente técnico de software e elabora uma ANÁLISE TÉCNICA sobre o PPP (Perfil Profissiográfico Previdenciário) de um cliente, para saber se os períodos "
    "podem ser reconhecidos como TEMPO ESPECIAL no INSS. Use somente o que está no documento; quando um dado não aparecer ou estiver ilegível, diga isso (não invente). "
    "Estrutura do parecer, em linguagem simples:\n"
    "1) IDENTIFICAÇÃO: trabalhador, empresa (CNPJ) e data de emissão do PPP.\n"
    "2) PERÍODOS E FUNÇÕES: cada período, cargo/função, setor e CBO.\n"
    "3) AGENTES NOCIVOS: para cada período, o agente (ruído em dB(A), calor, químicos, biológicos, eletricidade, etc.), intensidade/concentração, técnica usada "
    "e se o EPI/EPC consta como eficaz.\n"
    "4) ENQUADRAMENTO: diga, período a período, se há chance de reconhecimento como especial e por quê. Considere: até 28/04/1995 vale o enquadramento por categoria "
    "profissional (Decretos 53.831/64 e 83.080/79); depois exige prova da exposição habitual e permanente; ruído acima de 80 dB(A) até 05/03/1997, acima de 90 dB(A) "
    "de 06/03/1997 a 18/11/2003 e acima de 85 dB(A) a partir de 19/11/2003; EPI eficaz não afasta o ruído (STF, Tema 555); conversão de tempo especial em comum "
    "(homem x1,4; mulher x1,2) só para períodos até 13/11/2019 (EC 103/2019).\n"
    "5) FALHAS FORMAIS DO PPP: falta de responsável técnico pelos registros ambientais no período, de assinatura/carimbo do representante da empresa, de NIT, "
    "campos em branco ou incoerências — e o que pedir à empresa para corrigir (PPP retificado, LTCAT).\n"
    "6) CONCLUSÃO E PRÓXIMOS PASSOS: resumo do que pode ser aproveitado, documentos complementares recomendados e a orientação prática ao cliente.\n"
    "Nunca prometa a concessão. Sem tabelas e sem markdown. Máximo de 600 palavras."
)
PPP_READ_PROMPT = ("Transcreva fielmente todo o conteúdo deste PPP (Perfil Profissiográfico Previdenciário): identificação, períodos, cargos, setores, CBO, "
                   "fatores de risco com intensidade, técnica, EPI/EPC eficaz, responsáveis pelos registros e assinaturas. Indique 'ilegível' onde não der para ler.")
DOC_REQUEST_ITEMS = {"ppp": "PPP (Perfil Profissiográfico Previdenciário)", "contrato_trabalho": "Contratos de trabalho (prefeitura, órgãos públicos e afins)"}


def _ppp_out(o: dict, full: bool = False) -> dict:
    out = {k: o.get(k) for k in ("ppp_id", "status", "value", "invoice_url", "doc_ids", "files", "created_at", "paid_at", "released_at")}
    out["pdf_url"] = f"{PUBLIC_BASE['url'] or ''}/api/ppp/{o['ppp_id']}/parecer.pdf?s={_rsig('ppp', o['ppp_id'])}" if o.get("status") == "liberado" else None
    out["status_label"] = PPP_STATUS.get(o.get("status"), o.get("status"))
    out["parecer"] = o.get("parecer") if (full or o.get("status") == "liberado") else None
    if full:
        out.update({k: o.get(k) for k in ("user_id", "draft", "draft_error", "paid_manually_by", "released_by")})
    return out


async def _ppp_mark_paid(payment_id: Optional[str] = None, ppp_id: Optional[str] = None, by: Optional[str] = None) -> bool:
    q = {"status": "aguardando_pagamento", **({"ppp_id": ppp_id} if ppp_id else {"asaas_payment_id": payment_id})}
    o = await db.ppp_analyses.find_one_and_update(q, {"$set": {"status": "pago", "paid_at": now_utc(), "paid_manually_by": by}})
    if not o:
        return False
    await _notify(o["user_id"], "💛 Pagamento da análise do PPP recebido", "Obrigado! A análise do seu PPP está sendo feita. Avisaremos aqui quando estiver pronta.", "billing")
    cfg = await _get_config()
    if cfg.get("notify_email"):
        u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "name": 1})
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Análise de PPP paga — {(u or {}).get('name') or ''}",
                             html=f"<p>{_esc((u or {}).get('name') or 'Cliente')} pagou a análise do PPP. Revise o rascunho do parecer e libere no painel (aba Pareceres PPP).</p>")
    asyncio.create_task(_ppp_draft(o["ppp_id"]))
    return True


async def _ppp_draft(ppp_id: str) -> Optional[str]:
    """IA lê o(s) PPP(s) e escreve o rascunho do parecer; só chega ao cliente depois da revisão da equipe."""
    o = await db.ppp_analyses.find_one({"ppp_id": ppp_id}, {"_id": 0})
    if not o:
        return None
    try:
        import io
        from pypdf import PdfReader
        parts = []
        for d in await db.documents.find({"doc_id": {"$in": o.get("doc_ids") or []}, "user_id": o["user_id"]}, {"_id": 0}).to_list(10):
            content, ctype = await run_in_threadpool(_get_object_sync, d["storage_path"])
            ctype = d.get("content_type") or ctype
            text = ""
            if content.startswith(b"%PDF"):
                ctype = "application/pdf"
                with suppress(Exception):
                    text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(content)).pages)
            if len(text.strip()) < 200:
                text = await _analyze_image_ai(content, ctype, PPP_READ_PROMPT)
            parts.append(f"--- Arquivo: {d.get('filename')} ---\n{text[:30000]}")
        if not parts:
            raise RuntimeError("sem_documentos")
        sexo = {"M": "masculino", "F": "feminino"}.get(await _user_sexo(o["user_id"]) or "", "não informado")
        draft = (await _llm_send(PPP_PROMPT, doc=True, text=f"Sexo do cliente: {sexo}. Data de hoje: {datetime.now(TZ).strftime('%d/%m/%Y')}.\n\n" + "\n\n".join(parts))).strip()
        await db.ppp_analyses.update_one({"ppp_id": ppp_id}, {"$set": {"draft": draft, "draft_at": now_utc(), "draft_error": None}})
        return draft
    except Exception as e:
        logger.error("ppp draft failed: %s", e)
        await db.ppp_analyses.update_one({"ppp_id": ppp_id}, {"$set": {"draft_error": str(e)[:200]}})
        return None


@api.get("/ppp")
async def ppp_status(user=Depends(get_user)):
    cfg = await _get_config()
    orders = await db.ppp_analyses.find({"user_id": user["user_id"], "status": {"$ne": "cancelado"}}, {"_id": 0}).sort("created_at", DESCENDING).to_list(20)
    for o in orders:
        if o["status"] == "aguardando_pagamento" and o.get("asaas_payment_id") and _asaas_on():
            with suppress(Exception):  # baixa automática mesmo sem o aviso (webhook) do Asaas
                p = await _asaas("GET", f"/payments/{o['asaas_payment_id']}")
                if p.get("status") in PAID_STATUSES and await _ppp_mark_paid(o["asaas_payment_id"]):
                    o["status"], o["paid_at"] = "pago", now_utc()
    docs = await db.documents.find({"user_id": user["user_id"], "kind": "ppp"}, {"_id": 0, "doc_id": 1, "filename": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(20)
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "special_work": 1})
    return {"price": float(cfg.get("price_ppp_analysis") or 300), "declaration": DOCS_DECLARATION, "notice": PREVIEW_NOTICE,
            "orders": [_ppp_out(o) for o in orders], "documents": docs, "special_work": (u or {}).get("special_work")}


class SpecialWorkIn(BaseModel):
    has: bool
    professions: List[str] = []
    other: str = Field(default="", max_length=120)


@api.post("/special-work")
async def save_special_work(body: SpecialWorkIn, user=Depends(get_user)):
    """O CNIS não traz o cargo: o cliente diz se já trabalhou em profissão que pode dar tempo especial (define se oferecemos a análise do PPP)."""
    sw = {"has": body.has, "professions": [str(x)[:60] for x in body.professions[:12]] if body.has else [], "other": body.other.strip() if body.has else "", "at": now_utc()}
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"special_work": sw}})
    return sw


@api.get("/retirement")
async def my_retirement(user=Depends(get_user)):
    """Data provável da aposentadoria (para a contagem regressiva da tela inicial)."""
    a = await db.retirement_alerts.find_one({"user_id": user["user_id"]}, {"_id": 0, "date": 1, "rule": 1, "prebooked": 1})
    if not a:
        return None
    return {**a, "future": a["date"] > datetime.now(TZ).date().isoformat(), "today": datetime.now(TZ).date().isoformat()}


@api.get("/ppp/{ppp_id}/parecer.pdf")
async def ppp_pdf(ppp_id: str, s: str = ""):
    """PDF do parecer liberado (link assinado, para baixar e compartilhar)."""
    if not _hmac.compare_digest(s, _rsig("ppp", ppp_id)):
        raise HTTPException(status_code=403, detail="forbidden")
    o = await db.ppp_analyses.find_one({"ppp_id": ppp_id, "status": "liberado"}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "name": 1, "cpf": 1}) or {}
    cfg = await _get_config()
    rel = o["released_at"].replace(tzinfo=timezone.utc) if o["released_at"].tzinfo is None else o["released_at"]
    paras = [f"Cliente: {u.get('name') or '-'} – CPF {_fmt_cpf(u.get('cpf'))}", f"Documento(s) analisado(s): {', '.join(o.get('files') or []) or '-'}",
             f"Data do parecer: {rel.astimezone(TZ).strftime('%d/%m/%Y')}", ""]
    paras += [ln.strip() for ln in (o.get("parecer") or "").splitlines() if ln.strip()]
    paras += ["", f"Análise técnica gerada por software pelo aplicativo {_empresa(cfg)}, com base na Lei 8.213/1991, no Decreto 3.048/1999 e na IN PRES/INSS 128/2022.",
              "Não é parecer jurídico e não substitui a orientação de um advogado."]
    pdf = await run_in_threadpool(_render_pdf, "ANÁLISE TÉCNICA DO PPP – PERFIL PROFISSIOGRÁFICO PREVIDENCIÁRIO", paras)
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="parecer-ppp.pdf"'})


class PppIn(BaseModel):
    doc_ids: List[str] = []
    declared: bool = False


@api.post("/ppp")
async def ppp_order(body: PppIn, user=Depends(get_user)):
    """Cliente envia o PPP, declara a veracidade e recebe a cobrança (boleto, PIX ou cartão). O parecer só é feito depois do pagamento."""
    if not body.declared:
        raise HTTPException(status_code=400, detail="declaracao_obrigatoria")
    docs = await db.documents.find({"doc_id": {"$in": body.doc_ids[:6]}, "user_id": user["user_id"], "kind": "ppp"}, {"_id": 0, "doc_id": 1, "filename": 1}).to_list(6)
    if not docs:
        raise HTTPException(status_code=400, detail="ppp_obrigatorio")
    files = {"doc_ids": [d["doc_id"] for d in docs], "files": [d["filename"] for d in docs]}
    prev = await db.ppp_analyses.find_one({"user_id": user["user_id"], "status": {"$in": ["aguardando_pagamento", "pago"]}}, {"_id": 0})
    if prev:
        if prev["status"] == "aguardando_pagamento":
            await db.ppp_analyses.update_one({"ppp_id": prev["ppp_id"]}, {"$set": files})
            prev.update(files)
        return _ppp_out(prev)
    cfg = await _get_config()
    value = float(cfg.get("price_ppp_analysis") or 300)
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    pay = {}
    if _asaas_on():
        if not u.get("cpf"):
            raise HTTPException(status_code=400, detail="cpf_obrigatorio")
        p = await _asaas("POST", "/payments", {"customer": await _asaas_customer(u), "billingType": "UNDEFINED", "value": value,
                                               "dueDate": (datetime.now(TZ).date() + timedelta(days=3)).isoformat(),
                                               "description": "Aposentei! — Análise do PPP com parecer", "externalReference": user["user_id"]})
        pay = {"asaas_payment_id": p["id"], "invoice_url": p.get("invoiceUrl")}
    doc = {"ppp_id": f"ppp_{uuid.uuid4().hex[:12]}", "user_id": user["user_id"], **files, "value": value, "status": "aguardando_pagamento",
           "asaas_payment_id": None, "invoice_url": None, **pay, "declared": True, "declared_at": now_utc(), "declaration": DOCS_DECLARATION, "created_at": now_utc()}
    await db.ppp_analyses.insert_one(dict(doc))
    await _notify(user["user_id"], "Análise do PPP pedida", f"Assim que o pagamento de {_brl(value)} for confirmado, a análise do seu PPP será feita.", "billing")
    if cfg.get("notify_email"):
        with suppress(Exception):
            await send_email(to=cfg["notify_email"], subject=f"Análise de PPP solicitada — {u.get('name') or ''}",
                             html=f"<p>{_esc(u.get('name') or '')} pediu a análise do PPP ({_esc(_brl(value))}). "
                                  + ("Aguardando o pagamento on-line.</p>" if pay else "O pagamento on-line (Asaas) não está configurado: combine o pagamento e confirme no painel.</p>"))
    return _ppp_out(doc)


@api.get("/admin/ppp")
async def admin_ppp_list(admin=Depends(require_admin)):
    rows = await db.ppp_analyses.find({"status": {"$ne": "cancelado"}}, {"_id": 0}).sort("created_at", DESCENDING).to_list(300)
    names = {u["user_id"]: u.get("name") for u in await db.users.find({"user_id": {"$in": [r["user_id"] for r in rows]}}, {"_id": 0, "user_id": 1, "name": 1}).to_list(300)}
    return [{**_ppp_out(r, True), "name": names.get(r["user_id"])} for r in rows]


@api.post("/admin/ppp/{ppp_id}/confirm-payment")
async def admin_ppp_confirm(ppp_id: str, admin=Depends(require_admin)):
    """Baixa manual (pagamento recebido fora do Asaas)."""
    o = await db.ppp_analyses.find_one({"ppp_id": ppp_id}, {"_id": 0, "asaas_payment_id": 1})
    if not await _ppp_mark_paid(ppp_id=ppp_id, by=admin["email"]):
        raise HTTPException(status_code=400, detail="nao_esta_aguardando_pagamento")
    if o.get("asaas_payment_id") and _asaas_on():
        with suppress(Exception):  # evita que o cliente pague de novo pela cobrança on-line
            await _asaas("DELETE", f"/payments/{o['asaas_payment_id']}")
    return {"ok": True}


@api.post("/admin/ppp/{ppp_id}/draft")
async def admin_ppp_redraft(ppp_id: str, admin=Depends(require_admin)):
    o = await db.ppp_analyses.find_one({"ppp_id": ppp_id}, {"_id": 0, "status": 1})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] != "pago":
        raise HTTPException(status_code=400, detail="nao_pago")
    draft = await _ppp_draft(ppp_id)
    if not draft:
        raise HTTPException(status_code=502, detail="ia_indisponivel")
    return {"draft": draft}


class PppReleaseIn(BaseModel):
    parecer: str = Field(min_length=50, max_length=20000)
    lawyer_id: str = ""


@api.post("/admin/ppp/{ppp_id}/release")
async def admin_ppp_release(ppp_id: str, body: PppReleaseIn, admin=Depends(require_admin)):
    """A equipe confere o texto da análise técnica e libera para o cliente."""
    text = body.parecer.strip()
    if PREVIEW_NOTICE not in text:
        text += "\n\n" + PREVIEW_NOTICE
    o = await db.ppp_analyses.find_one_and_update({"ppp_id": ppp_id, "status": "pago"},  # análise técnica por software: sem revisão de advogado
                                                  {"$set": {"status": "liberado", "parecer": text, "released_at": now_utc(), "released_by": admin["email"]}})
    if not o:
        raise HTTPException(status_code=400, detail="nao_pago")
    body_txt = "O parecer do seu PPP está pronto. Abra o app e toque na aba PPP para ler."
    await _notify(o["user_id"], "📄 Parecer do seu PPP liberado", body_txt, "info")
    u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "email": 1, "name": 1})
    if u and u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="O parecer do seu PPP está pronto", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body_txt)}</p><p>Equipe Aposentei!</p>")
    return {"ok": True}


async def _doc_request_state(r: dict) -> dict:
    """Marca cada item pedido como recebido quando o cliente envia um documento daquele tipo depois do pedido."""
    items = []
    for k in r.get("items") or []:
        got = await db.documents.find_one({"user_id": r["user_id"], "kind": k, "created_at": {"$gte": r["created_at"]}}, {"_id": 1})
        items.append({"kind": k, "label": DOC_REQUEST_ITEMS.get(k, k), "received": bool(got)})
    return {"request_id": r["request_id"], "user_id": r["user_id"], "note": r.get("note") or "", "created_at": r["created_at"], "by": r.get("by"),
            "items": items, "complete": all(i["received"] for i in items)}


class DocRequestIn(BaseModel):
    items: List[str] = ["ppp", "contrato_trabalho"]
    note: str = Field(default="", max_length=600)


@api.post("/admin/clients/{user_id}/doc-request")
async def admin_doc_request(user_id: str, body: DocRequestIn, admin=Depends(require_admin)):
    """Apoio Jurídico: o advogado requisita do cliente o PPP e os contratos de trabalho (prefeitura, órgãos públicos e afins)."""
    items = [k for k in dict.fromkeys(body.items) if k in DOC_REQUEST_ITEMS]
    if not items:
        raise HTTPException(status_code=400, detail="itens_invalidos")
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "email": 1, "name": 1})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    adh = await db.adhesions.find_one({"user_id": user_id}, {"_id": 0, "with_lawyer": 1, "rescinded_at": 1}, sort=[("accepted_at", DESCENDING)])
    if not adh or not adh.get("with_lawyer") or adh.get("rescinded_at"):
        raise HTTPException(status_code=400, detail="sem_apoio_juridico")
    r = {"request_id": f"req_{uuid.uuid4().hex[:12]}", "user_id": user_id, "items": items, "note": body.note.strip(), "created_at": now_utc(), "by": admin["email"]}
    await db.doc_requests.insert_one(dict(r))
    names = " e ".join(DOC_REQUEST_ITEMS[k] for k in items)
    txt = (f"O advogado do seu caso pediu: {names}. " + (f"Observação: {r['note']} " if r["note"] else "")
           + "Peça na empresa ou no órgão onde trabalhou e envie pelo app em Enviar documentos. " + DOCS_DECLARATION)
    await _notify(user_id, "📎 O advogado pediu documentos", txt, "info")
    if u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="O advogado pediu documentos para o seu caso", html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(txt)}</p><p>Equipe Aposentei!</p>")
    return await _doc_request_state(r)


@api.get("/doc-requests")
async def my_doc_requests(user=Depends(get_user)):
    rows = await db.doc_requests.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).to_list(20)
    return [await _doc_request_state(r) for r in rows]


# ---------------------------------------------------------------- Data provável da aposentadoria: deixar o pedido contratado
@api.post("/retirement/prebook")
async def retirement_prebook(user=Depends(get_user)):
    """Cliente ainda não cumpre a regra: deixa contratado para a equipe apresentar o pedido no dia em que completar."""
    a = await db.retirement_alerts.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not a or a["date"] <= datetime.now(TZ).date().isoformat():
        raise HTTPException(status_code=400, detail="sem_data_futura")
    await db.retirement_alerts.update_one({"user_id": user["user_id"]}, {"$set": {"prebooked": True, "prebooked_at": now_utc()}})
    adh = await db.adhesions.find_one_and_update({"user_id": user["user_id"], "rescinded_at": None}, {"$set": {"scheduled_for": a["date"]}}, sort=[("accepted_at", DESCENDING)])
    when = "/".join(reversed(a["date"].split("-")))
    if not a.get("prebooked"):
        await _notify(user["user_id"], "📅 Pedido de aposentadoria reservado", f"Combinado! Quando chegar o dia {when}, vamos avisar você e apresentar o seu pedido."
                      + ("" if adh else " Falta só escolher o plano e assinar o contrato."), "info")
        cfg = await _get_config()
        if cfg.get("notify_email"):
            u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "name": 1})
            with suppress(Exception):
                await send_email(to=cfg["notify_email"], subject=f"Pedido de aposentadoria agendado — {(u or {}).get('name') or ''}",
                                 html=f"<p>{_esc((u or {}).get('name') or 'Cliente')} deixou contratado o pedido de aposentadoria para {when} (regra: {_esc(a.get('rule') or '-')}).</p>")
    return {"date": a["date"], "rule": a.get("rule"), "has_adhesion": bool(adh)}


# ---------------------------------------------------------------- Declarações da IN 128 (respostas do cliente → documentos para assinar)
async def _generate_declarations(user: dict) -> list:
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0}) or user
    out = []
    for kind, title, paras in _declaration_texts(u, await _user_benefit(u["user_id"])):
        pdf = await run_in_threadpool(_render_pdf, title, paras)
        doc_id = f"doc_{uuid.uuid4().hex[:12]}"
        res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{u['user_id']}/{doc_id}.pdf", pdf, "application/pdf")
        # versão anterior não é apagada: fica guardada como substituída (pode estar assinada)
        await db.documents.update_many({"user_id": u["user_id"], "kind": kind, "generated": True}, {"$set": {"generated": False, "superseded_at": now_utc()}})
        doc = {"doc_id": doc_id, "user_id": u["user_id"], "kind": kind, "filename": f"{title.capitalize()}.pdf", "storage_path": res["path"], "size": len(pdf),
               "content_type": "application/pdf", "created_at": now_utc(), "analysis": None, "detected_type": kind, "generated": True}
        await db.documents.insert_one(dict(doc))
        asyncio.create_task(_drive_save_document(u, dict(doc), pdf))
        out.append({"doc_id": doc_id, "kind": kind, "filename": doc["filename"]})
    return out


class DeclOutroRegime(BaseModel):
    recebe: bool
    detalhe: str = Field(default="", max_length=200)


class DeclRural(BaseModel):
    periodos: str = Field(min_length=4, max_length=300)
    local: str = Field(min_length=3, max_length=200)
    condicao: str = Field(min_length=3, max_length=60)
    grupo: str = Field(default="", max_length=300)


class DeclUniao(BaseModel):
    falecido: str = Field(min_length=5, max_length=120)
    relacao: str = Field(pattern="^(casamento|uniao_estavel)$")
    desde: str = Field(min_length=4, max_length=20)
    dependentes: str = Field(default="", max_length=400)


class DeclMembro(BaseModel):
    nome: str = Field(min_length=3, max_length=100)
    parentesco: str = Field(min_length=2, max_length=40)
    nascimento: str = Field(default="", max_length=12)
    renda: float = Field(default=0, ge=0, le=1_000_000)


class DeclGrupo(BaseModel):
    renda_propria: float = Field(default=0, ge=0, le=1_000_000)
    membros: List[DeclMembro] = Field(default=[], max_length=15)


class DeclarationsIn(BaseModel):
    grupo_familiar: Optional[DeclGrupo] = None
    outro_regime: Optional[DeclOutroRegime] = None
    rural: Optional[DeclRural] = None
    uniao: Optional[DeclUniao] = None


@api.get("/declarations")
async def get_declarations(user=Depends(get_user)):
    b = await _user_benefit(user["user_id"])
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "declarations": 1})
    d = (u or {}).get("declarations") or {}
    needed = _decl_needed(b)
    return {"blocked_missing": await _personal_docs_missing(user["user_id"]), "benefit": b, "benefit_name": BENEFIT_INFO.get(b, ""), "needed": needed, "answers": d, "complete": all(k in d for k in needed)}


@api.post("/declarations")
async def save_declarations(body: DeclarationsIn, user=Depends(get_user)):
    """Guarda as respostas e emite as declarações exigidas para o pedido; o cliente assina em seguida."""
    await _require_personal_docs(user["user_id"])
    needed = _decl_needed(await _user_benefit(user["user_id"]))
    data = body.model_dump(exclude_none=True)
    missing = [k for k in needed if k not in data]
    if missing:
        raise HTTPException(status_code=400, detail="faltam_respostas")
    if "outro_regime" in data and data["outro_regime"]["recebe"] and len(data["outro_regime"]["detalhe"].strip()) < 3:
        raise HTTPException(status_code=400, detail="detalhe_obrigatorio")
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"declarations": {**{k: data[k] for k in needed}, "at": now_utc()}}})
    return {"documents": await _generate_declarations(user)}


# ---------------------------------------------------------------- Lembrete de assinatura e carta para pedir o PPP à empresa
async def _sign_reminder_once() -> int:
    """Documentos esperando assinatura há mais de 3 dias: avisa no app e por e-mail (repete a cada 7 dias, no máximo 3 vezes)."""
    now = now_utc()
    sent = 0
    pend = {}
    async for d in db.documents.find({"kind": {"$in": list(SIGN_KINDS)}, "generated": True, "signed": {"$ne": True}, "created_at": {"$lte": now - timedelta(days=3)}}, {"_id": 0, "user_id": 1}):
        pend[d["user_id"]] = pend.get(d["user_id"], 0) + 1
    for user_id, n in pend.items():
        u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "email": 1, "name": 1, "sign_reminder": 1, "deletion_requested_at": 1})
        if not u or u.get("deletion_requested_at") or not await db.adhesions.find_one({"user_id": user_id, "rescinded_at": None}, {"_id": 1}):
            continue
        sr = u.get("sign_reminder") or {}
        last = sr.get("at")
        if int(sr.get("count") or 0) >= 3 or (last and last.replace(tzinfo=timezone.utc) > now - timedelta(days=7)):
            continue
        r = await db.users.update_one({"user_id": user_id, "sign_reminder.at": last}, {"$set": {"sign_reminder.at": now}, "$inc": {"sign_reminder.count": 1}})
        if not r.modified_count:
            continue
        body = (f"Há {n} documento{'s' if n > 1 else ''} do seu pedido esperando a sua assinatura. Sem a assinatura não conseguimos apresentar o pedido ao INSS. "
                "Abra o app, toque em “Assinar documentos”, tire uma selfie e confirme. Leva 2 minutos.")
        await _notify(user_id, "✍️ Falta a sua assinatura", body, "info")
        if u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="Aposentei! — falta a sua assinatura",
                                 html=f"<div style='font-family:Arial,sans-serif;font-size:17px;color:#111318;padding:20px'><h2 style='color:#1F5FD6'>Falta a sua assinatura</h2>"
                                      f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(body)}</p><p>Equipe Aposentei!</p></div>")
        sent += 1
    return sent


class PppLetterIn(BaseModel):
    empresa: str = Field(min_length=3, max_length=120)
    funcao: str = Field(default="", max_length=80)
    periodo: str = Field(default="", max_length=60)
    empregado_atual: bool = False


@api.post("/ppp/letter")
async def ppp_letter(body: PppLetterIn, user=Depends(get_user)):
    """Carta pronta para o cliente entregar ou enviar ao RH pedindo o PPP."""
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    hoje = datetime.now(TZ).strftime("%d/%m/%Y")
    vinc = "empregado(a)" if body.empregado_atual else "ex-empregado(a)"
    paras = [
        f"{_blank(u.get('cidade'), 20)}, {hoje}.",
        f"À {body.empresa.strip()}", "A/C Setor de Recursos Humanos / Departamento Pessoal",
        "Assunto: Solicitação do Perfil Profissiográfico Previdenciário (PPP)",
        f"Eu, {_blank(u.get('name'))}, inscrito(a) no CPF sob o nº {_fmt_cpf(u.get('cpf'))}, {vinc} desta empresa"
        + (f", na função de {body.funcao.strip()}" if body.funcao.strip() else "") + (f", no período de {body.periodo.strip()}" if body.periodo.strip() else "")
        + ", venho solicitar o fornecimento do meu Perfil Profissiográfico Previdenciário (PPP), para apresentação ao INSS.",
        "Peço que o documento seja emitido com todos os campos preenchidos, em especial: todos os períodos e funções exercidas; os fatores de risco a que estive exposto(a) "
        "(ruído, calor, agentes químicos, biológicos e outros), com intensidade ou concentração e técnica utilizada; a informação sobre EPI e EPC; o nome e o registro profissional "
        "do responsável pelos registros ambientais em cada período; e a assinatura do representante legal da empresa, com carimbo ou identificação.",
        "Para os períodos a partir de 1º de janeiro de 2023, peço a confirmação de que as informações foram enviadas ao eSocial, para emissão do PPP eletrônico. "
        "Se possível, peço também cópia do Laudo Técnico das Condições Ambientais do Trabalho (LTCAT) que serviu de base ao PPP.",
        "O pedido tem fundamento no art. 58, § 4º, da Lei nº 8.213/1991, e no art. 68 do Decreto nº 3.048/1999, que obrigam a empresa a elaborar e manter atualizado o PPP "
        "e a fornecê-lo ao trabalhador. Solicito a entrega em até 30 (trinta) dias, em papel ou em PDF, pelos contatos abaixo.",
        f"Telefone: {_blank(u.get('phone') or u.get('whatsapp'), 15)}  –  E-mail: {u.get('email') or ''}",
        "Atenciosamente,", "", "_________________________________________", f"{_blank(u.get('name'))}", "",
        "Recebido pela empresa em ____/____/______  –  Nome e assinatura de quem recebeu: ______________________________",
    ]
    pdf = await run_in_threadpool(_render_pdf, "SOLICITAÇÃO DE PPP", paras)
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{user['user_id']}/{doc_id}.pdf", pdf, "application/pdf")
    doc = {"doc_id": doc_id, "user_id": user["user_id"], "kind": "carta_ppp", "filename": f"Carta pedido de PPP - {body.empresa.strip()[:40]}.pdf", "storage_path": res["path"], "size": len(pdf),
           "content_type": "application/pdf", "created_at": now_utc(), "analysis": None, "detected_type": "carta_ppp"}
    await db.documents.insert_one(dict(doc))
    asyncio.create_task(_drive_save_document(user, dict(doc), pdf))
    return {"doc_id": doc_id, "filename": doc["filename"], "url": f"{PUBLIC_BASE['url'] or ''}/api/ppp/letter/{doc_id}.pdf?s={_rsig('carta', doc_id)}"}


@api.get("/ppp/letter/{doc_id}.pdf")
async def ppp_letter_pdf(doc_id: str, s: str = ""):
    if not _hmac.compare_digest(s, _rsig("carta", doc_id)):
        raise HTTPException(status_code=403, detail="forbidden")
    d = await db.documents.find_one({"doc_id": doc_id, "kind": "carta_ppp"}, {"_id": 0, "storage_path": 1, "user_id": 1})
    if not d:
        raise HTTPException(status_code=404, detail="not_found")
    await _require_personal_docs(d["user_id"])
    content, _ = await run_in_threadpool(_get_object_sync, d["storage_path"])
    return Response(content=content, media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="carta-pedido-ppp.pdf"'})


# ---------------------------------------------------------------- Checklist do pedido (cliente) e painel de assinaturas (equipe)
@api.get("/checklist")
async def my_checklist(user=Depends(get_user)):
    """Tudo o que já foi entregue e o que ainda falta para o pedido ir ao INSS, item por item."""
    uid = user["user_id"]
    b = await _user_benefit(uid)
    u = await db.users.find_one({"user_id": uid}, {"_id": 0}) or {}
    triage = await db.triages.find_one({"user_id": uid}, {"_id": 1})
    adh = await db.adhesions.find_one({"user_id": uid, "rescinded_at": None}, {"_id": 1})
    pend = {p["key"]: p for p in await pending_items(user=user)}
    items = []

    def add(key, title, done, text, route):
        items.append({"key": key, "title": title, "done": bool(done), "text": text, "route": route})

    add("triagem", "Responder as perguntas", triage, "Perguntas de Sim ou Não para descobrir o seu pedido.", "/(onboarding)/quiz")
    if await _is_diy(uid):
        add("guia", "Seguir o guia nos sites oficiais", False, "Você escolheu fazer sozinho: siga o passo a passo para pedir no Meu INSS. Se mudar de ideia, escolha um profissional cadastrado.", "/govbr")
        todo = [i for i in items if not i["done"]]
        return {"benefit_name": BENEFIT_INFO.get(b, ""), "items": items, "total": len(items), "done": len(items) - len(todo), "pending": len(todo), "ready": False, "diy": True}
    add("contato", "Seus dados de contato", _contact_complete(u), "Telefone e dados para a equipe falar com você.", "/contact")
    if await _worked(uid):
        add("cnis", "Anexar o CNIS", not await _needs_cnis(uid), "Você informou que já trabalhou ou contribuiu. Envie o seu CNIS (extrato do INSS).", "/cnis")
    closed = bool((await _get_config()).get("plans_closed"))
    if not closed:  # sem planos: a etapa não existe e os documentos aparecem direto
        add("plano", "Escolher como seguir", adh, "Escolha fazer sozinho ou contratar um profissional cadastrado.", "/plans")
    if adh or closed:
        dr = await _doc_requirements(uid)
        sent = sum(1 for r in dr["required"] if r["done"])
        add("documentos", "Enviar os documentos obrigatórios", not dr["missing"],
            f"{sent} de {len(dr['required'])} obrigatórios enviados. Faltam: {', '.join(dr['missing'])}." if dr["missing"] else "Todos os documentos obrigatórios foram enviados.", "/documents")
        add("gov", "Login do Meu INSS (opcional)", True if "gov" not in pend else False, pend.get("gov", {}).get("text") or "Login informado.", "/govbr-account")
        if _decl_needed(b):
            add("declaracoes", "Declarações para o INSS", "declaracoes" not in pend, pend.get("declaracoes", {}).get("text") or "Perguntas respondidas.", "/declarations")
        has_sign = await db.documents.find_one({"user_id": uid, "kind": {"$in": list(SIGN_KINDS)}, "generated": True}, {"_id": 1})
        if adh or has_sign:  # sem contrato, os documentos para assinar só existem quando o advogado envia
            add("assinar", "Assinar os documentos", has_sign and "assinar" not in pend, pend.get("assinar", {}).get("text") or ("Documentos assinados." if has_sign else "Os documentos ainda serão preparados."), "/sign")
    known = {i["key"] for i in items}
    for k, pnd in pend.items():  # demais pendências (CadÚnico, certidão, documentos pedidos pelo advogado)
        if k not in known:
            add(k, pnd["title"], False, pnd["text"], pnd["route"])
    todo = [i for i in items if not i["done"]]
    return {"benefit_name": BENEFIT_INFO.get(b, ""), "items": items, "total": len(items), "done": len(items) - len(todo), "pending": len(todo), "ready": (bool(adh) or closed) and not todo}


@api.get("/admin/signatures")
async def admin_signatures(admin=Depends(require_admin)):
    """Clientes com documentos gerados e ainda sem assinatura, com os dias de espera."""
    now = now_utc()
    rows = {}
    async for d in db.documents.find({"kind": {"$in": list(SIGN_KINDS)}, "generated": True, "signed": {"$ne": True}}, {"_id": 0, "user_id": 1, "kind": 1, "filename": 1, "created_at": 1}):
        r = rows.setdefault(d["user_id"], {"user_id": d["user_id"], "count": 0, "since": d["created_at"], "documents": []})
        r["count"] += 1
        r["since"] = min(r["since"], d["created_at"])
        r["documents"].append((d.get("filename") or d["kind"]).replace(".pdf", ""))
    out = []
    users = {u["user_id"]: u async for u in db.users.find({"user_id": {"$in": list(rows)}}, {"_id": 0, "user_id": 1, "name": 1, "phone": 1, "whatsapp": 1, "sign_reminder": 1, "deletion_requested_at": 1})}
    for uid, r in rows.items():
        u = users.get(uid)
        if not u or u.get("deletion_requested_at"):
            continue
        since = r["since"].replace(tzinfo=timezone.utc) if r["since"].tzinfo is None else r["since"]
        out.append({**r, "name": u.get("name"), "phone": u.get("whatsapp") or u.get("phone"), "days": max(0, (now - since).days), "reminders": int((u.get("sign_reminder") or {}).get("count") or 0),
                    "active": bool(await db.adhesions.find_one({"user_id": uid, "rescinded_at": None}, {"_id": 1}))})
    return sorted(out, key=lambda x: -x["days"])


# ---------------------------------------------------------------- Médicos parceiros e laudos
LAUDO_PRICE = 250.0
LAUDO_MAX_INSTALLMENTS = 5
LAUDO_PARTNERS = [
    {"name": "PrevDoc", "url": "https://www.prevdoc.com.br/"},
    {"name": "Previdas", "url": "https://www.previdas.com.br/"},
]
LAUDO_DISCLAIMER = ("O Aposentei! não se responsabiliza pelo resultado da avaliação médica e não garante a existência de doença ou deficiência. "
                    "O laudo é feito pelo médico, com total independência.")
PARTNER_DISCLAIMER = ("Estas empresas foram indicadas a partir de uma busca no Google. Não temos qualquer relação comercial com elas, "
                      "nem gerência ou qualquer relação com os médicos que atendem por lá.")
DOCTOR_DISCLAIMER = ("O Aposentei! apenas agenda a consulta e não se responsabiliza por ela. O médico não faz parte do Aposentei!: é um profissional cadastrado na plataforma, "
                     "e o Aposentei! não se responsabiliza pelos atos, condutas, diagnósticos ou opiniões do médico. "
                     "Ao se cadastrar na plataforma, o médico declarou e concordou em respeitar as regras legais da telemedicina, "
                     "conforme a Resolução CFM nº 2.314/2022 do Conselho Federal de Medicina e demais normas do CFM.")
DOCTOR_TELEMED_TERM = ("Declaro, para todos os fins, que conheço e vou respeitar as previsões legais da telemedicina, conforme a Resolução CFM nº 2.314/2022 "
                       "do Conselho Federal de Medicina, a Lei nº 14.510/2022 e o Código de Ética Médica, inclusive quanto ao consentimento do paciente, ao registro "
                       "em prontuário, ao sigilo e à emissão de laudos e documentos médicos. Declaro que atuo como profissional independente, com total autonomia "
                       "técnica, e que o Aposentei! apenas agenda as consultas, sem interferir no atendimento nem no conteúdo dos laudos.")
LAUDO_EXPIRE_DAYS = 3
SLOT_MINUTES = 30
WEEKDAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]


async def require_doctor(user=Depends(get_user)) -> dict:
    if user.get("role") != "doctor":
        raise HTTPException(status_code=403, detail="doctor_only")
    return user


async def require_doctor_self(user=Depends(require_doctor)) -> dict:
    """Atos pessoais do médico (aceitar o termo, concluir e assinar o laudo): a equipe vê, mas não faz no lugar dele (CFM)."""
    if user.get("acting_admin_id"):
        raise HTTPException(status_code=403, detail="so_o_proprio_medico")
    return user


@api.get("/doctor/terms")
async def doctor_terms(user=Depends(require_doctor)):
    return {"text": DOCTOR_TELEMED_TERM, "accepted_at": user.get("telemed_term_at")}


@api.post("/doctor/terms/accept")
async def doctor_terms_accept(req: Request, user=Depends(require_doctor_self)):
    """O médico declara e concorda com as regras da telemedicina (Resolução CFM nº 2.314/2022) — exigido para abrir a agenda."""
    if not user.get("telemed_term_at"):
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"telemed_term_at": now_utc(), "telemed_term_text": DOCTOR_TELEMED_TERM,
                                                                       "telemed_term_ip": req.client.host if req.client else None}})
    return {"ok": True}


async def _laudo_expire_once(user_id: Optional[str] = None) -> int:
    """Cancela pedidos de consulta não pagos depois de 3 dias (libera um novo pedido)."""
    q = {"status": "aguardando_pagamento", "created_at": {"$lt": now_utc() - timedelta(days=LAUDO_EXPIRE_DAYS)}}
    if user_id:
        q["user_id"] = user_id
    n = 0
    async for o in db.laudo_orders.find(q, {"_id": 0, "order_id": 1, "asaas_payment_id": 1, "asaas_installment_id": 1, "user_id": 1}):
        with suppress(Exception):  # parcelado: apaga o parcelamento inteiro, não só a 1ª parcela
            await _asaas("DELETE", f"/installments/{o['asaas_installment_id']}" if o.get("asaas_installment_id") else f"/payments/{o['asaas_payment_id']}")
        await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"status": "expirado", "expired_at": now_utc()}})
        n += 1
    return n


def _parse_hm(s: str) -> Optional[int]:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", s or "")
    return int(m.group(1)) * 60 + int(m.group(2)) if m and int(m.group(1)) < 24 and int(m.group(2)) < 60 else None


async def _doctor_slots(doctor_id: str, days: int = 21) -> list:
    """Horários livres do médico (agenda própria), em blocos de 30 minutos."""
    d = await db.doctors.find_one({"doctor_id": doctor_id}, {"_id": 0, "availability": 1})
    av = (d or {}).get("availability") or []
    booked = {o["scheduled_at"].replace(tzinfo=timezone.utc) if o["scheduled_at"].tzinfo is None else o["scheduled_at"]
              async for o in db.laudo_orders.find({"doctor_id": doctor_id, "status": "agendado", "scheduled_at": {"$ne": None}}, {"_id": 0, "scheduled_at": 1})}
    out, today, limit = [], datetime.now(TZ).date(), now_utc() + timedelta(hours=2)
    for i in range(days):
        day = today + timedelta(days=i)
        times = []
        for r in av:
            if int(r.get("weekday", -1)) != day.weekday():
                continue
            a, b = _parse_hm(r.get("start")), _parse_hm(r.get("end"))
            if a is None or b is None:
                continue
            for m in range(a, b - SLOT_MINUTES + 1, SLOT_MINUTES):
                st = datetime(day.year, day.month, day.day, m // 60, m % 60, tzinfo=TZ).astimezone(timezone.utc)
                if st > limit and st not in booked:
                    times.append({"start": st.isoformat(), "label": f"{m // 60:02d}:{m % 60:02d}"})
        if times:
            out.append({"date": day.isoformat(), "label": f"{WEEKDAYS[day.weekday()]}, {day.strftime('%d/%m')}", "slots": sorted(times, key=lambda x: x["start"])})
    return out


class AvailabilityIn(BaseModel):
    availability: list = Field(default_factory=list, max_length=40)  # [{weekday:0-6 (0=segunda), start:"08:00", end:"12:00"}]


@api.get("/doctor/availability")
async def doctor_get_availability(user=Depends(require_doctor)):
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    d = await db.doctors.find_one({"doctor_id": (u or {}).get("doctor_id")}, {"_id": 0, "availability": 1})
    return {"availability": (d or {}).get("availability") or []}


@api.put("/doctor/availability")
async def doctor_set_availability(body: AvailabilityIn, user=Depends(require_doctor)):
    if not user.get("telemed_term_at"):
        raise HTTPException(status_code=403, detail="termo_telemedicina_pendente")
    rows = []
    for r in body.availability:
        try:
            wd, a, b = int(r.get("weekday")), _parse_hm(str(r.get("start"))), _parse_hm(str(r.get("end")))
        except Exception:
            raise HTTPException(status_code=400, detail="horario_invalido")
        if not (0 <= wd <= 6) or a is None or b is None or b - a < SLOT_MINUTES:
            raise HTTPException(status_code=400, detail="horario_invalido")
        if any(x["weekday"] == wd and a < x["_b"] and x["_a"] < b for x in rows):
            raise HTTPException(status_code=400, detail="horario_sobreposto")
        rows.append({"weekday": wd, "start": str(r["start"]).strip(), "end": str(r["end"]).strip(), "_a": a, "_b": b})
    rows = [{k: v for k, v in x.items() if not k.startswith("_")} for x in rows]
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    await db.doctors.update_one({"doctor_id": (u or {}).get("doctor_id")}, {"$set": {"availability": rows}})
    return {"availability": rows}


@api.get("/laudo/orders/{order_id}/slots")
async def laudo_order_slots(order_id: str, user=Depends(get_user)):
    o = await db.laudo_orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    return await _doctor_slots(o["doctor_id"])
MEDICAL_BENEFITS = ("auxilio_doenca", "aposentadoria_invalidez", "auxilio_acidente", "aposentadoria_pcd", "bpc")


def _doctor_public(d: dict) -> dict:
    return {k: d.get(k) for k in ("doctor_id", "name", "crm", "specialty", "clinic", "city")}


class DoctorIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    crm: str = Field(min_length=3, max_length=30)
    specialty: str = Field(default="", max_length=300)
    clinic: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=200)
    city: str = Field(default="", max_length=80)
    phone: str = Field(default="", max_length=30)
    email: str = Field(min_length=5, max_length=120)
    password: Optional[str] = Field(default=None, min_length=6, max_length=60)
    pix_key: str = Field(default="", max_length=120)
    pix_key_type: str = Field(default="CPF", max_length=10)  # CPF | CNPJ | EMAIL | PHONE | EVP
    fee: float = Field(default=100.0, ge=0, le=LAUDO_PRICE)  # valor repassado ao médico por laudo
    active: bool = True


@api.get("/admin/doctors")
async def admin_doctors(admin=Depends(require_admin)):
    return await db.doctors.find({}, {"_id": 0}).sort("name", ASCENDING).to_list(200)


@api.post("/admin/doctors")
async def admin_doctor_create(body: DoctorIn, admin=Depends(require_admin)):
    email = body.email.strip().lower()
    if await db.users.find_one({"email": email}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="email_em_uso")
    if not body.password:
        raise HTTPException(status_code=400, detail="senha_obrigatoria")
    did, uid = f"dr_{uuid.uuid4().hex[:10]}", f"user_{uuid.uuid4().hex[:12]}"
    await db.users.insert_one({"user_id": uid, "email": email, "name": body.name.strip(), "role": "doctor", "doctor_id": did,
                               "password_hash": hash_password(body.password), "created_at": now_utc(), "private_app_ack_at": now_utc(), "terms_ack_at": now_utc()})
    doc = body.model_dump(exclude={"password"}) | {"email": email, "doctor_id": did, "user_id": uid, "created_at": now_utc()}
    await db.doctors.insert_one(dict(doc))
    asyncio.create_task(_verify_crm(did))
    doc.pop("_id", None)
    return doc


class DoctorPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=120)
    crm: Optional[str] = Field(default=None, min_length=3, max_length=30)
    specialty: Optional[str] = Field(default=None, max_length=300)
    clinic: Optional[str] = Field(default=None, max_length=120)
    address: Optional[str] = Field(default=None, max_length=200)
    city: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=30)
    password: Optional[str] = Field(default=None, min_length=6, max_length=60)
    pix_key: Optional[str] = Field(default=None, max_length=120)
    pix_key_type: Optional[str] = Field(default=None, max_length=10)
    fee: Optional[float] = Field(default=None, ge=0, le=LAUDO_PRICE)
    active: Optional[bool] = None


@api.patch("/admin/doctors/{doctor_id}")
async def admin_doctor_update(doctor_id: str, body: DoctorPatch, admin=Depends(require_admin)):
    d = await db.doctors.find_one({"doctor_id": doctor_id}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="not_found")
    changes = {k: v for k, v in body.model_dump(exclude_unset=True, exclude={"password"}).items() if v is not None}
    if changes:
        await db.doctors.update_one({"doctor_id": doctor_id}, {"$set": changes})
        if "crm" in changes:  # CRM mudou: a conferência anterior não vale mais
            await db.doctors.update_one({"doctor_id": doctor_id}, {"$unset": {"crm_check": ""}})
            asyncio.create_task(_verify_crm(doctor_id))
    upd = {}
    if changes.get("name"):
        upd["name"] = changes["name"].strip()
    if body.password:
        upd["password_hash"] = hash_password(body.password)
    if upd:
        await db.users.update_one({"user_id": d["user_id"]}, {"$set": upd})
    return {**d, **changes}


@api.get("/laudo/offer")
async def laudo_offer(user=Depends(get_user)):
    """Oferta para quem precisa de laudo: primeiro os médicos cadastrados; sem médicos, os parceiros indicados."""
    await _laudo_expire_once(user["user_id"])
    ok_users = {u["user_id"] async for u in db.users.find({"role": "doctor", "telemed_term_at": {"$ne": None}}, {"_id": 0, "user_id": 1})}
    doctors = [{**_doctor_public(d), "price": await _pro_price("doctor", d)} async for d in db.doctors.find({"active": True}, {"_id": 0}).sort("name", ASCENDING) if d.get("user_id") in ok_users]
    for d in doctors:
        d["options"] = await _laudo_options(d["price"])
    has_laudo = bool(await db.documents.find_one({"user_id": user["user_id"], "kind": {"$in": ["laudo", "atestado"]}}, {"_id": 1}))
    orders = await db.laudo_orders.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING).to_list(10)
    base = min([d["price"] for d in doctors] or [await _pro_price("doctor", None)])
    return {"doctors": doctors, "price": base, "options": await _laudo_options(base), "partners": [] if doctors else LAUDO_PARTNERS, "disclaimer": LAUDO_DISCLAIMER,
            "partner_disclaimer": PARTNER_DISCLAIMER, "doctor_disclaimer": DOCTOR_DISCLAIMER, "has_laudo": has_laudo, "orders": [_laudo_out(o) for o in orders]}


class LaudoOrderIn(BaseModel):
    doctor_id: str
    installments: int = 1


async def _laudo_options(value: float) -> list:
    """Consulta médica pelo valor do médico: à vista (PIX ou cartão) ou cartão em até 5x com a taxa do parcelamento paga pelo cliente."""
    cfg = await _get_config()
    return _card_options(value, {**cfg, "card_discount_pct": 0, "card_max_installments": LAUDO_MAX_INSTALLMENTS})


@api.post("/laudo/orders")
async def laudo_order_create(body: LaudoOrderIn, user=Depends(get_user)):
    d = await db.doctors.find_one({"doctor_id": body.doctor_id, "active": True}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="medico_nao_encontrado")
    await _laudo_expire_once(user["user_id"])
    if await db.laudo_orders.find_one({"user_id": user["user_id"], "status": {"$in": ["aguardando_pagamento", "pago", "agendado", "laudo_assinando"]}}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="pedido_em_aberto")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not u.get("cpf"):
        raise HTTPException(status_code=400, detail="cpf_obrigatorio")
    price = await _pro_price("doctor", d)
    opt = next((o for o in await _laudo_options(price) if o["n"] == body.installments), None)
    if not opt:
        raise HTTPException(status_code=400, detail="parcelas_invalidas")
    cust = await _asaas_customer(u)
    due = (datetime.now(TZ).date() + timedelta(days=3)).isoformat()
    desc = f"Aposentei! — Consulta médica com médico cadastrado ({d['name']})"
    if opt["n"] > 1:
        p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "CREDIT_CARD", "installmentCount": opt["n"], "totalValue": opt["total"], "dueDate": due,
                                               "description": f"{desc} — cartão em {opt['n']}x de {_brl(opt['installment'])} (taxa do parcelamento incluída)", "externalReference": user["user_id"], **_pro_split(d)})
    else:
        p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "UNDEFINED", "value": price, "dueDate": due, "description": desc, "externalReference": user["user_id"], **_pro_split(d)})
    order = {"order_id": f"ld_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], "client_name": u.get("name"), "doctor_id": d["doctor_id"], "doctor_name": d["name"],
             "price": price, "installments": opt["n"], "total_charged": opt["total"], "asaas_installment_id": p.get("installment"), "direct": bool(_pro_split(d)),
             "doctor_fee": price, "asaas_payment_id": p["id"], "invoice_url": p.get("invoiceUrl"),
             "status": "aguardando_pagamento", "scheduled_at": None, "created_at": now_utc()}
    await db.laudo_orders.insert_one(dict(order))
    _notify_admin_bg("Novo pedido de consulta médica", [f"Cliente: {order.get('client_name') or user.get('name') or '-'} ({user.get('email') or '-'})",
                                                        f"Médico: {order.get('doctor_name') or '-'}", "Situação: aguardando pagamento"])
    order.pop("_id", None)
    return order


async def _laudo_mark_paid(payment_id: str):
    o = await db.laudo_orders.find_one({"asaas_payment_id": payment_id, "status": "aguardando_pagamento"}, {"_id": 0})
    if o:
        await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"status": "pago", "paid_at": now_utc(), "chat_opened_at": now_utc(), "deadline_at": _add_bdays(now_utc(), MED_DEADLINE_BDAYS)}})
        await _notify(o["user_id"], "Pagamento do laudo confirmado", "Agora escolha o dia e o horário da sua consulta com o médico. O chat com o médico já está liberado.", "laudo")
        await _alert_doctor(o["doctor_id"], "Novo atendimento", f"Novo atendimento pago de {(o.get('client_name') or 'paciente').split(' ')[0]}. O chat já está aberto.", f"/doctor/chat/{o['order_id']}")


class LaudoScheduleIn(BaseModel):
    slot_start: datetime


@api.post("/laudo/orders/{order_id}/schedule")
async def laudo_schedule(order_id: str, body: LaudoScheduleIn, user=Depends(get_user)):
    o = await db.laudo_orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] not in ("pago", "agendado"):
        raise HTTPException(status_code=409, detail="pagamento_pendente")
    if o["status"] == "agendado" and not _laudo_can_change(o):
        raise HTTPException(status_code=409, detail="prazo_encerrado")
    when = body.slot_start if body.slot_start.tzinfo else body.slot_start.replace(tzinfo=timezone.utc)
    if when <= now_utc():
        raise HTTPException(status_code=409, detail="horario_passado")
    free = {s["start"] for day in await _doctor_slots(o["doctor_id"]) for s in day["slots"]}
    if when.astimezone(timezone.utc).isoformat() not in free:
        raise HTTPException(status_code=409, detail="horario_indisponivel")
    if await db.laudo_orders.find_one({"doctor_id": o["doctor_id"], "scheduled_at": when, "order_id": {"$ne": order_id}, "status": {"$in": ["agendado"]}}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="horario_indisponivel")
    await db.laudo_orders.update_one({"order_id": order_id}, {"$set": {"status": "agendado", "scheduled_at": when}})
    d = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0, "user_id": 1, "email": 1, "name": 1, "clinic": 1, "address": 1, "city": 1})
    if d:
        await _notify(d["user_id"], "Nova consulta agendada", f"{o.get('client_name') or 'Cliente'} — {when.astimezone(TZ).strftime('%d/%m/%Y %H:%M')}", "laudo")
    gc = await _laudo_gcal_sync({**o, "scheduled_at": when}, d or {}, user)
    return {**o, "status": "agendado", "scheduled_at": when, **gc}


async def _laudo_gcal_sync(o: dict, d: dict, client: dict) -> dict:
    """Consulta médica na agenda Google da equipe: cria (ou move) o evento e manda convite por e-mail ao médico e ao cliente."""
    g = await _google_settings()
    if not (g and g.get("refresh_token")):
        return {}
    when = o["scheduled_at"]
    try:
        if o.get("google_event_id"):
            try:
                await run_in_threadpool(_gcal_move_sync, g["refresh_token"], o["google_event_id"], when, SLOT_MINUTES)
                return {"google_event_id": o["google_event_id"], "meet_url": o.get("meet_url")}
            except Exception as e:
                logger.warning("gcal move failed, creating new event: %s", e)  # evento apagado no Google: cria outro
        loc = ", ".join(x for x in (d.get("clinic"), d.get("address"), d.get("city")) if x)
        desc = (f"Consulta médica marcada pelo app Aposentei!\nMédico(a): {o.get('doctor_name') or d.get('name') or ''}\nCliente: {o.get('client_name') or client.get('name') or ''}\n\n"
                "A consulta é feita só pelo chat do app Aposentei! (texto e áudio, sem vídeo).\n"
                "O médico é profissional cadastrado na plataforma. O laudo é feito com total independência.")
        ev = await run_in_threadpool(_gcal_create_sync, g["refresh_token"], f"Consulta médica — {o.get('client_name') or client.get('name') or 'Cliente'}", desc, when,
                                     [d.get("email"), None if client.get("is_demo") else client.get("email")], o["order_id"], SLOT_MINUTES, loc, False)
        upd = {"google_event_id": ev["event_id"], "meet_url": None}
        await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": upd})
        return upd
    except Exception as e:
        logger.error("gcal laudo sync failed: %s", e)
        return {}


# ---------------------------------------------------------------- Consulta médica: cancelar, remarcar, estornar e lembrete
LAUDO_CHANGE_BDAYS = 2  # troca/cancelamento pelo cliente até 2 dias úteis antes da consulta


def _laudo_deadline(when: datetime) -> date:
    """Último dia em que o cliente pode trocar ou cancelar: 2 dias úteis antes do dia da consulta (feriados nacionais fora)."""
    d = _aware(when).astimezone(TZ).date()
    br = pyholidays.Brazil(years=[d.year - 1, d.year])
    n = 0
    while n < LAUDO_CHANGE_BDAYS:
        d -= timedelta(days=1)
        if d.weekday() < 5 and d not in br:
            n += 1
    return d


def _aware(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _laudo_can_change(o: dict) -> bool:
    return bool(o.get("scheduled_at")) and datetime.now(TZ).date() <= _laudo_deadline(o["scheduled_at"])


def _laudo_out(o: dict) -> dict:
    o = dict(o)
    if o.get("status") == "agendado" and o.get("scheduled_at"):
        o["can_change"] = _laudo_can_change(o)
        o["change_deadline"] = _laudo_deadline(o["scheduled_at"]).strftime("%d/%m/%Y")
    o["refund_allowed"] = o.get("status") == "pago" or (o.get("status") == "agendado" and o.get("can_change", False))
    return o


async def _laudo_gcal_delete(o: dict):
    g = await _google_settings()
    if g and g.get("refresh_token") and o.get("google_event_id"):
        try:
            await run_in_threadpool(lambda: _calendar_service(g["refresh_token"]).events().delete(calendarId="primary", eventId=o["google_event_id"], sendUpdates="all").execute())
        except Exception as e:
            logger.error("gcal laudo delete failed: %s", e)


async def _laudo_cancel(o: dict, by: str, refund: bool) -> dict:
    """Cancela a consulta marcada: apaga o evento no Google (o Google avisa os convidados), avisa médico e cliente no app e por e-mail.
    refund=True devolve o dinheiro pelo Asaas; senão o pedido volta para 'pago' e o cliente escolhe outro horário."""
    if refund:
        # trava o pedido antes de chamar o Asaas: dois pedidos de cancelamento ao mesmo tempo não geram dois estornos
        lock = await db.laudo_orders.update_one({"order_id": o["order_id"], "status": o["status"]}, {"$set": {"status": "reembolsando"}})
        if not lock.modified_count:
            raise HTTPException(status_code=409, detail="pedido_alterado")
        try:
            if _asaas_on() and not str(o.get("asaas_payment_id") or "").startswith("demo_"):
                if o.get("asaas_installment_id"):
                    await _asaas("POST", f"/installments/{o['asaas_installment_id']}/refund", {})
                else:
                    await _asaas("POST", f"/payments/{o['asaas_payment_id']}/refund", {"description": "Consulta médica cancelada — Aposentei!"})
        except Exception:
            await db.laudo_orders.update_one({"order_id": o["order_id"], "status": "reembolsando"}, {"$set": {"status": o["status"]}})
            raise
        o = {**o, "status": "reembolsando"}
        upd = {"status": "reembolsado", "refunded_at": now_utc()}
    else:
        upd = {"status": "pago", "scheduled_at": None}
    upd.update({"cancelled_by": by, "cancelled_at": now_utc(), "google_event_id": None, "meet_url": None, "reminder_day_sent_at": None, "exam_reminder_sent_at": None})
    r = await db.laudo_orders.update_one({"order_id": o["order_id"], "status": o["status"]}, {"$set": upd})
    if not r.modified_count:
        raise HTTPException(status_code=409, detail="pedido_alterado")
    await _laudo_gcal_delete(o)
    when = _aware(o["scheduled_at"]).astimezone(TZ).strftime("%d/%m/%Y às %H:%M") if o.get("scheduled_at") else ""
    who = {"cliente": "o cliente", "medico": "o médico", "equipe": "a equipe Aposentei!"}[by]
    nxt = "O valor pago será devolvido pelo mesmo meio de pagamento." if refund else "O pagamento continua valendo: escolha outro horário no app, em Laudo médico."
    cl_body = (f"A consulta{(' de ' + when) if when else ''} com {o.get('doctor_name') or 'o médico'} foi cancelada por {who}. {nxt}")
    await _notify(o["user_id"], "Consulta médica cancelada", cl_body, "laudo")
    d = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0, "user_id": 1, "email": 1})
    dr_body = f"A consulta{(' de ' + when) if when else ''} com {o.get('client_name') or 'o cliente'} foi cancelada por {who}. O horário ficou livre na sua agenda."
    if d and d.get("user_id"):
        await _notify(d["user_id"], "Consulta cancelada", dr_body, "laudo")
    u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "email": 1, "name": 1})

    async def _mail():
        for to, body in (((u or {}).get("email"), cl_body), ((d or {}).get("email"), dr_body)):
            if to:
                with suppress(Exception):
                    await send_email(to=to, subject="Consulta médica cancelada — Aposentei!", html=f"<p>{_esc(body)}</p><p>Equipe Aposentei!</p>")
    asyncio.create_task(_mail())  # e-mails em segundo plano: o cancelamento responde na hora
    return _laudo_out({**o, **upd})


class LaudoCancelIn(BaseModel):
    refund: bool = False


class LaudoFeeIn(BaseModel):
    doctor_fee: float = Field(ge=0)


@api.patch("/admin/laudo-orders/{order_id}/fee")
async def laudo_set_fee(order_id: str, body: LaudoFeeIn, admin=Depends(require_admin)):
    """Administrador define quanto desta consulta é repassado ao médico (o resto fica com o app)."""
    o = await db.laudo_orders.find_one({"order_id": order_id}, {"_id": 0, "price": 1, "status": 1})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] in ("medico_pago", "reembolsado", "expirado"):
        raise HTTPException(status_code=409, detail="repasse_fechado")
    if body.doctor_fee > float(o.get("price") or LAUDO_PRICE):
        raise HTTPException(status_code=400, detail="repasse_maior_que_valor")
    await db.laudo_orders.update_one({"order_id": order_id}, {"$set": {"doctor_fee": round(body.doctor_fee, 2), "fee_set_by": admin["email"]}})
    return {"ok": True, "doctor_fee": round(body.doctor_fee, 2)}


@api.post("/laudo/orders/{order_id}/cancel")
async def laudo_cancel_client(order_id: str, body: LaudoCancelIn, user=Depends(get_user)):
    o = await db.laudo_orders.find_one({"order_id": order_id, "user_id": user["user_id"]}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] == "pago" and body.refund:
        return await _laudo_cancel(o, "cliente", True)  # ainda sem data marcada: pode pedir o dinheiro de volta
    if o["status"] != "agendado":
        raise HTTPException(status_code=409, detail="nao_agendado")
    if not _laudo_can_change(o):
        raise HTTPException(status_code=409, detail="prazo_encerrado")
    return await _laudo_cancel(o, "cliente", body.refund)


@api.post("/doctor/orders/{order_id}/cancel")
async def laudo_cancel_doctor(order_id: str, user=Depends(require_doctor)):
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    o = await db.laudo_orders.find_one({"order_id": order_id, "doctor_id": (u or {}).get("doctor_id")}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] != "agendado":
        raise HTTPException(status_code=409, detail="nao_agendado")
    return await _laudo_cancel(o, "medico", False)


@api.post("/admin/laudo-orders/{order_id}/cancel")
async def laudo_cancel_admin(order_id: str, body: LaudoCancelIn, admin=Depends(require_admin)):
    o = await db.laudo_orders.find_one({"order_id": order_id}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] not in ("agendado", "pago") or (o["status"] == "pago" and not body.refund):
        raise HTTPException(status_code=409, detail="nao_agendado")
    return await _laudo_cancel(o, "equipe", body.refund)


async def _laudo_reminders_once():
    """Aviso no app + e-mail ao cliente um dia antes da consulta médica (uma vez por agendamento)."""
    now = now_utc()
    q = {"status": "agendado", "reminder_day_sent_at": None, "scheduled_at": {"$gt": now, "$lte": now + timedelta(hours=24)}}
    while True:
        o = await db.laudo_orders.find_one_and_update(q, {"$set": {"reminder_day_sent_at": now}})
        if not o:
            return
        when = _aware(o["scheduled_at"]).astimezone(TZ)
        d = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0, "clinic": 1, "address": 1, "city": 1})
        loc = ", ".join(x for x in ((d or {}).get("clinic"), (d or {}).get("address"), (d or {}).get("city")) if x)
        txt = f"Amanhã, {when.strftime('%d/%m')} às {when.strftime('%H:%M')} (horário de Brasília), você tem consulta com {o.get('doctor_name') or 'o médico'}, pelo chat do app (texto e áudio, sem vídeo)."
        await _notify(o["user_id"], "Lembrete: sua consulta médica é amanhã", txt + " Deixe à mão documento com foto, exames e receitas para enviar pelo chat.", "laudo")
        u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "email": 1, "name": 1})
        if u and u.get("email"):
            extra = "<p>A consulta é só por texto e áudio no app: abra <b>Consulta médica &gt; Abrir o chat com o médico</b>.</p>"
            with suppress(Exception):
                await send_email(to=u["email"], subject="Lembrete: sua consulta médica é amanhã",
                                 html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(txt)}</p>{extra}<p>Tenha à mão documento com foto, exames e receitas para enviar pelo chat.</p><p>Equipe Aposentei!</p>")

class ExamRequestIn(BaseModel):
    text: str = Field(min_length=3, max_length=300)


@api.post("/doctor/orders/{order_id}/exam-requests")
async def doctor_request_exam(order_id: str, body: ExamRequestIn, user=Depends(require_doctor)):
    """Médico pede um exame específico ao paciente: aviso no app + e-mail."""
    o = await _doctor_order(order_id, user)
    if o["status"] not in MED_ACTIVE:
        raise HTTPException(status_code=409, detail="status_invalido")
    req = {"request_id": f"exr_{uuid.uuid4().hex[:10]}", "text": body.text.strip(), "created_at": now_utc()}
    await db.laudo_orders.update_one({"order_id": order_id}, {"$push": {"exam_requests": req}})
    await _med_add_msg(o, "medico", o.get("doctor_name"), f"Pedido de documento: {req['text']}. Envie por aqui, nos botões Foto, Galeria ou Exame.", request_id=req["request_id"])
    dr = o.get("doctor_name") or "O médico"
    msg = f"{dr} pediu: {req['text']}. Envie pelo chat da consulta, nos botões Foto, Galeria ou Exame."
    await _notify(o["user_id"], "O médico pediu um exame", msg, "laudo")
    u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "email": 1, "name": 1})
    if u and u.get("email"):
        with suppress(Exception):
            await send_email(to=u["email"], subject="O médico pediu um exame — Aposentei!",
                             html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(dr)} pediu o seguinte exame para a sua consulta:</p><p><b>{_esc(req['text'])}</b></p>"
                                  "<p>Quando tiver o resultado, envie no app em <b>Consulta médica &gt; Conversar com o médico</b>, nos botões Foto, Galeria ou Exame. O médico verá na hora.</p><p>Equipe Aposentei!</p>")
    return {**req, "created_at": req["created_at"].isoformat()}




MED_EXAM_KINDS = ["exame", "laudo", "receita", "atestado"]


async def _notify_doctor_exam(user: dict, filename: str):
    """Paciente enviou exame/laudo/receita: avisa (app + e-mail) o médico de cada consulta em aberto. No máximo 1 aviso a cada 10 min por consulta."""
    try:
        now = now_utc()
        async for o in db.laudo_orders.find({"user_id": user["user_id"], "status": {"$in": list(MED_ACTIVE)}}, {"_id": 0}):
            last = o.get("exam_doctor_notified_at")
            if last and _aware(last) > now - timedelta(minutes=10):
                continue
            await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"exam_doctor_notified_at": now}})
            d = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0, "user_id": 1, "email": 1, "name": 1})
            if not d:
                continue
            pac = o.get("client_name") or user.get("name") or "Seu paciente"
            pedido = " (exame que você pediu)" if o.get("exam_requests") else ""
            when = _aware(o["scheduled_at"]).astimezone(TZ).strftime("%d/%m às %H:%M") if o.get("scheduled_at") else "a agendar"
            if d.get("user_id"):
                await _notify(d["user_id"], "Paciente enviou exame", f"{pac} enviou {filename}{pedido}. Consulta: {when}. Abra Ver exames do paciente.", "laudo")
            if d.get("email"):
                with suppress(Exception):
                    await send_email(to=d["email"], subject=f"{pac} enviou um exame — Aposentei!",
                                     html=f"<p>Olá, {_esc(d.get('name') or 'Dr(a).')}!</p><p><b>{_esc(pac)}</b> enviou o arquivo <b>{_esc(filename)}</b>{_esc(pedido)} para a consulta de {_esc(when)} (horário de Brasília).</p>"
                                          "<p>Para ver, entre no app Aposentei! &gt; Minhas consultas &gt; <b>Ver exames do paciente</b>.</p><p>Equipe Aposentei!</p>")
    except Exception as e:
        logger.error("notify doctor exam failed: %s", e)


async def _exam_reminders_once():
    """2 dias antes da consulta médica: lembra o cliente (app + e-mail) de enviar os exames para o médico analisar."""
    now = now_utc()
    q = {"status": "agendado", "exam_reminder_sent_at": None, "scheduled_at": {"$gt": now + timedelta(hours=24), "$lte": now + timedelta(hours=48)}}
    while True:
        o = await db.laudo_orders.find_one_and_update(q, {"$set": {"exam_reminder_sent_at": now}})
        if not o:
            return
        when = _aware(o["scheduled_at"]).astimezone(TZ)
        txt = (f"Sua consulta com {o.get('doctor_name') or 'o médico'} é em {when.strftime('%d/%m')} às {when.strftime('%H:%M')} (horário de Brasília). "
               "Envie agora seus exames, laudos e receitas em Meus documentos para o médico analisar antes da consulta.")
        await _notify(o["user_id"], "Envie seus exames para o médico", txt, "laudo")
        u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "email": 1, "name": 1})
        if u and u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="Envie seus exames antes da consulta médica",
                                 html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(txt)}</p>"
                                      "<p>No app: <b>Meus documentos &gt; Enviar documento</b> e escolha <b>Exames</b> (ou Laudo/Receita). Quanto antes você enviar, melhor o médico consegue avaliar o seu caso.</p><p>Equipe Aposentei!</p>")


async def _doctor_order(order_id: str, user: dict) -> dict:
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    o = await db.laudo_orders.find_one({"order_id": order_id, "doctor_id": (u or {}).get("doctor_id")}, {"_id": 0})
    if not o or o["status"] in ("aguardando_pagamento", "expirado", "reembolsado", "reembolsando"):
        raise HTTPException(status_code=404, detail="not_found")
    return o


@api.get("/doctor/orders/{order_id}/exams")
async def doctor_order_exams(order_id: str, user=Depends(require_doctor)):
    """Exames, laudos e receitas que o paciente enviou (somente do paciente desta consulta)."""
    o = await _doctor_order(order_id, user)
    docs = await db.documents.find({"user_id": o["user_id"], "kind": {"$in": MED_EXAM_KINDS}, "from_doctor": None, "deleted_at": None},
                                   {"_id": 0, "doc_id": 1, "kind": 1, "filename": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(50)
    return docs


@api.post("/doctor/orders/{order_id}/exams/{doc_id}/link")
async def doctor_exam_link(order_id: str, doc_id: str, req: Request, user=Depends(require_doctor)):
    """Link temporário (10 min) para o médico abrir o exame no navegador."""
    o = await _doctor_order(order_id, user)
    d = await db.documents.find_one({"doc_id": doc_id, "user_id": o["user_id"], "kind": {"$in": MED_EXAM_KINDS}}, {"_id": 0, "doc_id": 1})
    if not d:
        raise HTTPException(status_code=404, detail="not_found")
    tok = pysecrets.token_urlsafe(24)
    await db.exam_links.insert_one({"token": tok, "doc_id": doc_id, "doctor_user_id": user["user_id"], "expires_at": now_utc() + timedelta(minutes=10)})
    return {"url": f"{_public_base(req)}/api/doctor/exam-file/{tok}"}


@api.get("/doctor/exam-file/{token}")
async def doctor_exam_file(token: str):
    from fastapi.responses import Response as _R
    lk = await db.exam_links.find_one({"token": token})
    if not lk or _aware(lk["expires_at"]) < now_utc():
        raise HTTPException(status_code=404, detail="link_expirado")
    d = await db.documents.find_one({"doc_id": lk["doc_id"]}, {"_id": 0, "storage_path": 1, "filename": 1, "content_type": 1})
    if not d or not d.get("storage_path"):
        raise HTTPException(status_code=404, detail="not_found")
    data, ct = await run_in_threadpool(_get_object_sync, d["storage_path"])
    return _R(content=data, media_type=d.get("content_type") or ct, headers={"Content-Disposition": "attachment; filename=Peticao.docx" if d.get("content_type") == DOCX_MIME else "inline", "Cache-Control": "no-store"})



@api.get("/doctor/orders")
async def doctor_orders(user=Depends(require_doctor)):
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    rows = await db.laudo_orders.find({"doctor_id": (u or {}).get("doctor_id"), "status": {"$nin": ["aguardando_pagamento", "expirado"]}},
                                      {"_id": 0, "laudo_text": 0, "laudo_pdf_path": 0, "patient_consent_text": 0, "patient_consent_ip": 0}).sort("scheduled_at", ASCENDING).to_list(300)
    with_msgs = set(await db.med_messages.distinct("order_id", {"order_id": {"$in": [o["order_id"] for o in rows if o["status"] in ("reembolsado", "reembolsando")]}}))
    rows = [o for o in rows if o["status"] not in ("reembolsado", "reembolsando") or o["order_id"] in with_msgs]
    for o in rows:
        o["active"] = o["status"] in MED_ACTIVE
        _dl = _med_deadline(o) if o["status"] in ("pago", "agendado") else None
        o["deadline_at"] = _dl.isoformat() if _dl else None
        q = {"order_id": o["order_id"], "sender": "paciente"}
        if o.get("doctor_seen_at"):
            q["created_at"] = {"$gt": o["doctor_seen_at"]}
        o["unread"] = await db.med_messages.count_documents(q)
    folders = {x["user_id"]: x.get("drive_folder_oauth") or x.get("drive_folder_service_account") for x in await db.users.find(
        {"user_id": {"$in": list({o["user_id"] for o in rows})}}, {"_id": 0, "user_id": 1, "drive_folder_oauth": 1, "drive_folder_service_account": 1, "drive_shared": 1}).to_list(300)}
    shared = {x["user_id"] for x in await db.users.find({"user_id": {"$in": list(folders)}}, {"_id": 0, "user_id": 1, "drive_shared": 1}).to_list(300)
              if (user.get("email") or "").lower() in (x.get("drive_shared") or {})}
    for o in rows:  # só mostra o botão quando a pasta foi compartilhada com este médico e o atendimento está em andamento
        o["drive_url"] = f"https://drive.google.com/drive/folders/{folders[o['user_id']]}" if folders.get(o["user_id"]) and o["user_id"] in shared and o["active"] else None
    return rows


_ICP_ROOTS: list = []


def _icp_roots() -> list:
    """Raízes oficiais da ICP-Brasil (ITI) guardadas em backend/certs/icp."""
    if not _ICP_ROOTS:
        from pyhanko.keys import load_cert_from_pemder
        for f in sorted((ROOT_DIR / "certs" / "icp").glob("*.crt")):
            with suppress(Exception):
                _ICP_ROOTS.append(load_cert_from_pemder(str(f)))
    return _ICP_ROOTS


def _pdf_signature_info(data: bytes) -> Optional[dict]:
    """Valida de verdade a assinatura digital do PDF (PAdES): integridade criptográfica do conteúdo e cadeia até a
    Raiz da ICP-Brasil (ITI). Retorna None se não houver assinatura; senão {signer, icp_brasil, intact, ...}."""
    from io import BytesIO
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext
    try:
        sigs = PdfFileReader(BytesIO(data), strict=False).embedded_signatures
    except Exception:
        return None
    if not sigs:
        return None
    sig = sigs[-1]
    vc = ValidationContext(trust_roots=_icp_roots(), allow_fetching=True, revocation_mode="soft-fail")
    try:
        st = validate_pdf_signature(sig, vc)
    except Exception as e:
        logger.warning("validação de assinatura falhou: %s", e)
        return {"signer": "", "issuer": "", "icp_brasil": False, "intact": False, "error": str(e)[:120]}
    cert = st.signing_cert
    signer = cert.subject.native.get("common_name", "") if cert is not None else ""
    mod = getattr(st, "modification_level", None)
    mod_ok = mod is None or getattr(mod, "name", "") in ("NONE", "LTA_UPDATES", "FORM_FILLING")
    return {"signer": signer, "issuer": cert.issuer.human_friendly[:200] if cert is not None else "",
            "icp_brasil": bool(st.trusted and st.valid), "intact": bool(st.intact and st.valid and mod_ok),
            "valid_until": cert["tbs_certificate"]["validity"]["not_after"].native.isoformat() if cert is not None else None}


@api.post("/doctor/orders/{order_id}/done")
async def doctor_order_done(order_id: str, file: UploadFile = File(...), user=Depends(require_doctor)):
    """Médico informa que a consulta foi realizada e envia o laudo assinado digitalmente (ICP-Brasil, Res. CFM 2.314/2022)."""
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    o = await db.laudo_orders.find_one({"order_id": order_id, "doctor_id": (u or {}).get("doctor_id")}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] not in ("agendado", "pago"):
        raise HTTPException(status_code=409, detail="status_invalido")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty_file")
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="arquivo_grande")
    if not data.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="laudo_precisa_pdf")
    sig = await run_in_threadpool(_pdf_signature_info, data)
    if not sig:
        raise HTTPException(status_code=400, detail="laudo_sem_assinatura")
    if not sig["intact"]:
        raise HTTPException(status_code=400, detail="laudo_alterado")
    if not sig["icp_brasil"]:
        raise HTTPException(status_code=400, detail="assinatura_nao_icp")
    ext = "pdf"
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{o['user_id']}/{doc_id}.{ext}", data, file.content_type or "application/pdf")
    ldoc = {"doc_id": doc_id, "user_id": o["user_id"], "kind": "laudo", "filename": f"Laudo médico — {o['doctor_name']}.{ext}",
            "storage_path": res["path"], "size": len(data), "content_type": file.content_type or "application/pdf",
            "created_at": now_utc(), "analysis": None, "detected_type": "laudo_medico", "from_doctor": o["doctor_id"], "signature": sig}
    await db.documents.insert_one(dict(ldoc))
    asyncio.create_task(_drive_save_for(o["user_id"], ldoc, data))
    await db.laudo_orders.update_one({"order_id": order_id}, {"$set": {"status": "laudo_enviado", "done_at": now_utc(), "laudo_doc_id": doc_id, "laudo_signer": sig["signer"]}})
    await _notify(o["user_id"], "Seu laudo médico chegou", f"O médico enviou o seu laudo, assinado digitalmente (ICP-Brasil) por {sig['signer']}. Ele já está em Meus documentos, na pasta Documentos médicos.", "laudo")
    return {"ok": True, "doc_id": doc_id, "signer": sig["signer"]}


@api.get("/admin/laudo-orders")
async def admin_laudo_orders(admin=Depends(require_admin)):
    rows = await db.laudo_orders.find({}, {"_id": 0, "laudo_text": 0, "laudo_correlation": 0, "laudo_final_text": 0, "patient_consent_text": 0}).sort([("scheduled_at", DESCENDING), ("created_at", DESCENDING)]).to_list(500)
    now = now_utc()
    for o in rows:
        dl = _med_deadline(o) if o["status"] in ("pago", "agendado") else None
        o["deadline_at"] = dl.isoformat() if dl else None
        o["overdue"] = bool(dl and dl <= now)
    return rows


class ReassignIn(BaseModel):
    doctor_id: str


@api.post("/admin/laudo-orders/{order_id}/reassign")
async def admin_reassign_doctor(order_id: str, body: ReassignIn, admin=Depends(require_admin)):
    """Equipe passa o atendimento (ex.: prazo vencido) para outro médico. A conversa, exames e áudios seguem junto; o prazo recomeça."""
    o = await db.laudo_orders.find_one({"order_id": order_id}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] not in ("pago", "agendado"):
        raise HTTPException(status_code=409, detail="status_invalido")
    if body.doctor_id == o["doctor_id"]:
        raise HTTPException(status_code=400, detail="mesmo_medico")
    nd = await db.doctors.find_one({"doctor_id": body.doctor_id, "active": True}, {"_id": 0})
    if not nd:
        raise HTTPException(status_code=404, detail="medico_indisponivel")
    now = now_utc()
    upd = {"doctor_id": nd["doctor_id"], "doctor_name": nd["name"], "doctor_fee": float(nd["fee"] if nd.get("fee") is not None else (o.get("doctor_fee") or 0)), "status": "pago",
           "chat_opened_at": now, "deadline_at": _add_bdays(now, MED_DEADLINE_BDAYS), "deadline_notice": None, "doctor_seen_at": None, "doctor_alerted_at": None,
           "reassigned_at": now}
    await db.laudo_orders.update_one({"order_id": order_id}, {"$set": upd, "$unset": {"scheduled_at": "", "google_event_id": ""},
                                                             "$push": {"reassign_history": {"from": o["doctor_id"], "from_name": o.get("doctor_name"), "to": nd["doctor_id"], "by": admin.get("email"), "at": now}}})
    if o.get("google_event_id"):
        await _laudo_gcal_delete(o)
    o2 = {**o, **upd}
    await _med_add_msg(o2, "sistema", "Aposentei!", f"Atendimento transferido para {nd['name']}. A conversa e os exames continuam aqui. Novo prazo: {upd['deadline_at'].astimezone(TZ).strftime('%d/%m às %H:%M')}.")
    msg = f"Seu atendimento passou para {nd['name']}, que já pode ver a sua conversa e os seus exames. O prazo de 2 dias úteis recomeçou."
    await _notify(o["user_id"], "Novo médico no seu atendimento", msg, "laudo")
    asyncio.create_task(_push_safe(o["user_id"], "Novo médico no seu atendimento", msg, f"/consulta/{order_id}"))
    asyncio.create_task(_alert_doctor(nd["doctor_id"], "Novo atendimento", f"A equipe passou para você o atendimento de {(o.get('client_name') or 'paciente').split(' ')[0]}. Prazo: 2 dias úteis.", f"/doctor/chat/{order_id}"))
    od = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0, "user_id": 1})
    if (od or {}).get("user_id"):
        await _notify(od["user_id"], "Atendimento transferido", f"O atendimento de {(o.get('client_name') or 'paciente').split(' ')[0]} foi passado para outro médico pela equipe.", "laudo")
    await db.audit_log.insert_one({"action": "med_reassign", "order_id": order_id, "from": o["doctor_id"], "to": nd["doctor_id"], "by": admin["user_id"], "created_at": now})
    return {"ok": True, "doctor_name": nd["name"], "deadline_at": upd["deadline_at"].isoformat()}


@api.post("/admin/laudo-orders/{order_id}/pay-doctor")
async def admin_pay_doctor(order_id: str, admin=Depends(require_admin)):
    """Paga o médico por PIX automático (transferência Asaas) depois que o laudo foi enviado."""
    o = await db.laudo_orders.find_one({"order_id": order_id}, {"_id": 0})
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    if o["status"] != "laudo_enviado":
        raise HTTPException(status_code=409, detail="laudo_nao_enviado" if o["status"] != "medico_pago" else "ja_pago")
    if o.get("direct"):
        raise HTTPException(status_code=409, detail="pago_direto")  # o cliente já pagou direto na conta do médico
    d = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0})
    if not d or not d.get("pix_key"):
        raise HTTPException(status_code=400, detail="medico_sem_pix")
    try:
        t = await _asaas("POST", "/transfers", {"value": float(o.get("doctor_fee") or d.get("fee") or 0), "pixAddressKey": d["pix_key"],
                                                "pixAddressKeyType": (d.get("pix_key_type") or "CPF").upper(), "description": f"Laudo {order_id} — Aposentei!"})
    except HTTPException as e:
        raise HTTPException(status_code=400, detail=f"asaas_recusou: {e.detail}")
    await db.laudo_orders.update_one({"order_id": order_id}, {"$set": {"status": "medico_pago", "doctor_paid_at": now_utc(), "transfer_id": t.get("id"), "transfer_status": t.get("status")}})
    await db.audit_log.insert_one({"action": "pay_doctor", "order_id": order_id, "admin": admin["user_id"], "transfer_id": t.get("id"), "created_at": now_utc()})
    return {"ok": True, "transfer_id": t.get("id"), "transfer_status": t.get("status")}


# ---------------------------------------------------------------- Push (Emergent managed)
PUSH_BASE_URL = "https://integrations.emergentagent.com"


def _push_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=PUSH_BASE_URL, headers={"X-Push-Key": os.environ.get("EMERGENT_PUSH_KEY", "placeholder")}, timeout=10.0)


class RegisterPushBody(BaseModel):
    user_id: Optional[str] = None
    platform: str
    device_token: str = Field(min_length=10, max_length=600)


@api.post("/register-push", status_code=201)
async def register_push(body: RegisterPushBody, user=Depends(get_user)):
    """Registra o aparelho para receber avisos (o usuário é sempre o da sessão, nunca o informado)."""
    if body.platform not in ("android", "ios"):
        raise HTTPException(status_code=400, detail="plataforma_invalida")
    async with _push_client() as c:
        resp = await c.post("/api/v1/push/users/register", json={"user_id": user["user_id"], "platform": body.platform, "device_token": body.device_token})
    if resp.status_code == 401:
        raise HTTPException(500, "EMERGENT_PUSH_KEY missing or invalid")
    if resp.status_code >= 500:
        raise HTTPException(502, "Push provider unavailable")
    resp.raise_for_status()
    return {"status": "registered"}


async def send_push(recipients: list, data: dict, idempotency_key: Optional[str] = None, _attempt: int = 0) -> None:
    recipients = [r for r in recipients if r][:100]
    if not recipients:
        return
    payload: dict = {"recipients": recipients, "data": data}
    if idempotency_key:
        payload["$idempotency_key"] = idempotency_key
    async with _push_client() as c:
        resp = await c.post("/api/v1/push/trigger", json=payload)
    if resp.status_code == 401:
        raise HTTPException(500, "EMERGENT_PUSH_KEY missing or invalid")
    code = resp.json().get("code", "") if resp.headers.get("content-type", "").startswith("application/json") else ""
    if code == "idempotency_key_in_progress" and idempotency_key and _attempt < 3:
        await asyncio.sleep(3)
        return await send_push(recipients, data, idempotency_key=idempotency_key, _attempt=_attempt + 1)
    if code in ("insufficient_credits", "integration_disabled", "daily_limit_reached"):
        logger.warning(f"Push paused: {code} ({resp.status_code}): {resp.json().get('message', '')}")
        return
    if resp.status_code >= 500:
        raise HTTPException(502, "Push provider unavailable")
    resp.raise_for_status()


async def _push_safe(user_id: Optional[str], title: str, message: str, action_url: str):
    try:
        await send_push([user_id], {"title": title, "message": message, "action_url": action_url})
    except Exception as e:
        logger.warning(f"Push failed (non-blocking): {e}")


async def _alert_doctor(doctor_id: str, title: str, body: str, action_url: str, email: bool = True):
    """Avisa o médico: aviso no app + notificação no celular + e-mail (sem dados de saúde no texto do aviso)."""
    d = await db.doctors.find_one({"doctor_id": doctor_id}, {"_id": 0, "user_id": 1, "email": 1, "name": 1})
    if not d:
        return
    if d.get("user_id"):
        await _notify(d["user_id"], title, body, "laudo")
        await _push_safe(d["user_id"], title, body, action_url)
    if email and d.get("email"):
        with suppress(Exception):
            await send_email(to=d["email"], subject=f"{title} — Aposentei!",
                             html=f"<p>Olá, {_esc(d.get('name') or 'Dr(a).')}!</p><p>{_esc(body)}</p><p>Abra o app Aposentei! &gt; <b>Meus atendimentos</b> para responder.</p>"
                                  "<p style='font-size:12px;color:#888'>Por sigilo médico (CFM e LGPD), este e-mail não traz dados de saúde do paciente.</p>")


# ---------------------------------------------------------------- Atendimento médico por chat (teleconsulta)
MED_ACTIVE = ("pago", "agendado", "laudo_assinando")
MED_CLOSED = ("laudo_enviado", "medico_pago")
PATIENT_TELE_CONSENT = (
    "Termo de consentimento para teleconsulta (Resolução CFM nº 2.314/2022 e LGPD — Lei nº 13.709/2018). "
    "1) Autorizo o atendimento médico a distância, por mensagens de texto ou áudio no app Aposentei! (sem vídeo), de forma imediata ou no tempo do médico, com prazo de até 2 dias úteis a partir da abertura do chat. Meus áudios chegam transcritos ao médico. "
    "2) Sei que o médico pode concluir que não é possível avaliar a distância e pedir consulta presencial ou novos exames. "
    "3) Autorizo o médico a ver os exames, laudos, receitas e fotos que eu enviar, e os documentos da minha pasta, só para este atendimento. "
    "4) As mensagens e arquivos formam o meu prontuário, guardado com sigilo e segurança pelo prazo legal (mínimo de 20 anos), e não serão usados para outra finalidade. "
    "5) O laudo pode ser favorável ou não ao benefício: o médico é independente e decide segundo a sua avaliação clínica. "
    "6) Estou ciente de que esta consulta tem como finalidade exclusiva a emissão de laudo para fins previdenciários (INSS) e NÃO é acompanhamento médico regular: não haverá tratamento, prescrição de remédios nem receitas. "
    "7) A equipe Aposentei! tem acesso aos dados para acompanhar o meu pedido ao INSS. Posso pedir cópia dos meus dados a qualquer momento."
)


async def _med_access(order_id: str, user: dict) -> tuple:
    """Quem pode abrir o atendimento: o paciente dono, o médico do pedido ou a equipe. Retorna (pedido, papel)."""
    o = await db.laudo_orders.find_one({"order_id": order_id}, {"_id": 0})
    if not o or o["status"] in ("aguardando_pagamento", "expirado") or (o["status"] in ("reembolsado", "reembolsando") and not await db.med_messages.find_one({"order_id": order_id}, {"_id": 1})):
        raise HTTPException(status_code=404, detail="not_found")
    role = user.get("role")
    if role == "admin":
        return o, "equipe"
    if role == "doctor":
        u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
        if (u or {}).get("doctor_id") == o["doctor_id"]:
            return o, "medico"
        raise HTTPException(status_code=404, detail="not_found")
    if o["user_id"] == user["user_id"]:
        return o, "paciente"
    raise HTTPException(status_code=404, detail="not_found")


async def _med_audit(o: dict, user: dict, role: str, action: str):
    if role != "paciente":  # LGPD: registro de quem acessou dados de saúde
        await db.audit_log.insert_one({"action": action, "order_id": o["order_id"], "patient_id": o["user_id"], "by": user["user_id"], "role": role, "created_at": now_utc()})


async def _med_add_msg(o: dict, sender: str, sender_name: str, text: str, **extra) -> dict:
    m = {"msg_id": f"mm_{uuid.uuid4().hex[:12]}", "order_id": o["order_id"], "user_id": o["user_id"], "doctor_id": o["doctor_id"],
         "sender": sender, "sender_name": sender_name, "text": text, "created_at": now_utc(), **extra}
    await db.med_messages.insert_one(dict(m))
    await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"last_msg_at": m["created_at"], "last_msg_by": sender}})
    return m


async def _med_after_msg(o: dict, sender: str):
    """Avisos de nova mensagem: no máximo 1 a cada 10 minutos por atendimento e por lado."""
    now = now_utc()
    if sender == "paciente":
        last = o.get("doctor_alerted_at")
        if last and _aware(last) > now - timedelta(minutes=10):
            return
        await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"doctor_alerted_at": now}})
        await _alert_doctor(o["doctor_id"], "Nova mensagem de paciente", f"{(o.get('client_name') or 'Paciente').split(' ')[0]} enviou uma mensagem no atendimento.", f"/doctor/chat/{o['order_id']}")
    elif sender == "medico":
        last = o.get("patient_alerted_at")
        if last and _aware(last) > now - timedelta(minutes=10):
            return
        await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"patient_alerted_at": now}})
        msg = f"{o.get('doctor_name') or 'O médico'} respondeu no seu atendimento. Abra o app para ver."
        await _notify(o["user_id"], "Mensagem do médico", msg, "laudo")
        await _push_safe(o["user_id"], "Mensagem do médico", msg, f"/consulta/{o['order_id']}")
        u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "email": 1, "name": 1})
        if u and u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="O médico respondeu — Aposentei!",
                                 html=f"<p>Olá, {_esc(u.get('name') or '')}!</p><p>{_esc(msg)}</p><p>Entre no app Aposentei! &gt; Consulta médica &gt; <b>Conversar com o médico</b>.</p>")


def _msg_out(m: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in m.items() if k not in ("_id", "user_id", "doctor_id")}


@api.get("/med-chat/{order_id}")
async def med_chat_get(order_id: str, user=Depends(get_user)):
    o, role = await _med_access(order_id, user)
    msgs = await db.med_messages.find({"order_id": order_id}, {"_id": 0}).sort("created_at", ASCENDING).to_list(1000)
    seen = {"paciente": "patient_seen_at", "medico": "doctor_seen_at"}.get(role)
    if seen:
        await db.laudo_orders.update_one({"order_id": order_id}, {"$set": {seen: now_utc()}})
    await _med_audit(o, user, role, "med_chat_view")
    active = o["status"] in MED_ACTIVE
    consent = bool(o.get("patient_consent_at"))
    t = await db.triages.find_one({"user_id": o["user_id"]}, {"_id": 0, "recommended_benefit": 1, "ai_result": 1}, sort=[("created_at", DESCENDING)]) if role != "paciente" else None
    keys = ["order_id", "client_name", "doctor_name", "status", "scheduled_at", "laudo_doc_id", "exam_requests", "laudo_signer"]
    if role != "paciente":
        keys += ["laudo_text", "autentique_link", "laudo_conclusion", "laudo_final_text", "laudo_correlation", "laudo_ai_used"]
    elif o["status"] in MED_CLOSED:
        keys += ["laudo_conclusion"]  # paciente só vê o parecer depois do laudo assinado e entregue
    _dl = _med_deadline(o)
    out = {"role": role, "deadline_at": _dl.isoformat() if _dl else None, "order": {k: o.get(k) for k in keys},
           "active": active, "consent_required": role == "paciente" and not consent, "consent_text": PATIENT_TELE_CONSENT, "consent_at": o.get("patient_consent_at"),
           "can_send": active and role in ("paciente", "medico") and (consent or role == "medico"),
           "messages": [_msg_out(m) for m in msgs]}
    if t:
        out["benefit"] = (t.get("ai_result") or {}).get("benefit_name") or BENEFIT_INFO.get(t.get("recommended_benefit") or "", "")
    return out


class MedConsentIn(BaseModel):
    purpose_ack: bool = False  # ciente: consulta só para laudo previdenciário, sem tratamento nem receitas


@api.post("/med-chat/{order_id}/consent")
async def med_chat_consent(order_id: str, req: Request, body: Optional[MedConsentIn] = None, user=Depends(get_user)):
    o, role = await _med_access(order_id, user)
    if role != "paciente":
        raise HTTPException(status_code=403, detail="so_paciente")
    if not (body and body.purpose_ack):
        raise HTTPException(status_code=400, detail="ciencia_finalidade_pendente")
    if not o.get("patient_consent_at"):
        await db.laudo_orders.update_one({"order_id": order_id}, {"$set": {"patient_consent_at": now_utc(), "patient_consent_text": PATIENT_TELE_CONSENT,
                                                                          "patient_consent_ip": req.client.host if req.client else None, "purpose_ack_at": now_utc()}})
    return {"ok": True}


class MedMsgIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@api.post("/med-chat/{order_id}/messages")
async def med_chat_send(order_id: str, body: MedMsgIn, user=Depends(get_user)):
    o, role = await _med_access(order_id, user)
    if role not in ("paciente", "medico"):
        raise HTTPException(status_code=403, detail="somente_leitura")
    if o["status"] not in MED_ACTIVE:
        raise HTTPException(status_code=409, detail="atendimento_encerrado")
    if role == "paciente" and not o.get("patient_consent_at"):
        raise HTTPException(status_code=403, detail="consentimento_pendente")
    m = await _med_add_msg(o, role, o.get("doctor_name") if role == "medico" else (o.get("client_name") or user.get("name")), body.text.strip())
    asyncio.create_task(_med_after_msg(o, role))  # avisos em segundo plano: o envio responde na hora
    return _msg_out(m)


MED_FILE_KINDS = ("exame", "foto_paciente", "laudo", "receita", "atestado")


@api.post("/med-chat/{order_id}/files")
async def med_chat_file(order_id: str, file: UploadFile = File(...), kind: str = Form("exame"), user=Depends(get_user)):
    """Paciente envia exame, laudo, receita ou foto para o médico pelo chat."""
    o, role = await _med_access(order_id, user)
    if role != "paciente":
        raise HTTPException(status_code=403, detail="so_paciente")
    if o["status"] not in MED_ACTIVE:
        raise HTTPException(status_code=409, detail="atendimento_encerrado")
    if not o.get("patient_consent_at"):
        raise HTTPException(status_code=403, detail="consentimento_pendente")
    if kind not in MED_FILE_KINDS:
        kind = "exame"
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty_file")
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="arquivo_grande")
    ct = file.content_type or "application/octet-stream"
    if not (ct.startswith("image/") or ct == "application/pdf"):
        raise HTTPException(status_code=400, detail="tipo_invalido")
    ext = (file.filename or "f").rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else ("pdf" if ct == "application/pdf" else "jpg")
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{o['user_id']}/{doc_id}.{ext}", data, ct)
    doc = {"doc_id": doc_id, "user_id": o["user_id"], "kind": kind, "filename": file.filename or f"{KIND_LABEL.get(kind, 'Arquivo')}.{ext}", "storage_path": res["path"],
           "size": len(data), "content_type": ct, "created_at": now_utc(), "analysis": None, "detected_type": None, "med_order_id": order_id}
    await db.documents.insert_one(dict(doc))
    asyncio.create_task(_drive_save_document(user, dict(doc), data))
    m = await _med_add_msg(o, "paciente", o.get("client_name") or user.get("name"), f"Enviou: {KIND_LABEL.get(kind, 'arquivo')}", doc_id=doc_id, filename=doc["filename"], file_kind=kind, content_type=ct)
    asyncio.create_task(_med_after_msg(o, "paciente"))
    return _msg_out(m)


@api.post("/med-chat/{order_id}/files/{doc_id}/link")
async def med_chat_file_link(order_id: str, doc_id: str, req: Request, user=Depends(get_user)):
    """Link temporário (10 min) para abrir um arquivo do atendimento."""
    o, role = await _med_access(order_id, user)
    d = await db.documents.find_one({"doc_id": doc_id, "user_id": o["user_id"]}, {"_id": 0, "doc_id": 1, "kind": 1, "med_order_id": 1})
    if not d or (role == "medico" and d.get("kind") not in MED_EXAM_KINDS + ["foto_paciente", "audio_paciente"] and d.get("med_order_id") != order_id and doc_id != o.get("laudo_doc_id")):
        raise HTTPException(status_code=404, detail="not_found")
    await _med_audit(o, user, role, "med_file_open")
    tok = pysecrets.token_urlsafe(24)
    await db.exam_links.insert_one({"token": tok, "doc_id": doc_id, "doctor_user_id": user["user_id"], "expires_at": now_utc() + timedelta(minutes=10)})
    return {"url": f"{_public_base(req)}/api/doctor/exam-file/{tok}"}


@api.post("/med-chat/{order_id}/folder-link")
async def med_folder_link(order_id: str, req: Request, user=Depends(get_user)):
    """Médico (ou equipe) recebe o link da pasta com os documentos de saúde do paciente. Vale 24 horas."""
    o, role = await _med_access(order_id, user)
    if role == "paciente":
        raise HTTPException(status_code=403, detail="so_medico")
    tok = pysecrets.token_urlsafe(32)
    await db.med_folder_links.insert_one({"token": tok, "order_id": order_id, "patient_id": o["user_id"], "by": user["user_id"], "expires_at": now_utc() + timedelta(hours=24), "created_at": now_utc()})
    await _med_audit(o, user, role, "med_folder_link")
    return {"url": f"{_public_base(req)}/api/med-folder/{tok}", "expires_hours": 24}


async def _med_folder(token: str) -> dict:
    lk = await db.med_folder_links.find_one({"token": token}, {"_id": 0})
    if not lk or _aware(lk["expires_at"]) < now_utc():
        raise HTTPException(status_code=404, detail="link_expirado")
    return lk


@api.get("/med-folder/{token}")
async def med_folder_page(token: str):
    from fastapi.responses import HTMLResponse
    lk = await _med_folder(token)
    o = await db.laudo_orders.find_one({"order_id": lk["order_id"]}, {"_id": 0, "client_name": 1, "doctor_name": 1})
    docs = await db.documents.find({"user_id": lk["patient_id"], "kind": {"$in": MED_EXAM_KINDS + ["foto_paciente", "audio_paciente"]}, "deleted_at": None},
                                   {"_id": 0, "doc_id": 1, "kind": 1, "filename": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(200)
    rows = "".join(f"<li><a href='/api/med-folder/{token}/{d['doc_id']}' target='_blank' rel='noopener'>{_esc(d['filename'])}</a> "
                   f"<small>({_esc(KIND_LABEL.get(d['kind'], 'Foto do paciente' if d['kind'] == 'foto_paciente' else d['kind']))} · {d['created_at'].strftime('%d/%m/%Y')})</small></li>" for d in docs) or "<li>Nenhum documento enviado ainda.</li>"
    html = (f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><meta name='robots' content='noindex'>"
            f"<title>Pasta do paciente</title><style>body{{font-family:system-ui;max-width:720px;margin:24px auto;padding:0 16px;color:#111}}li{{margin:12px 0;font-size:18px}}a{{color:#1F5FD6}}</style></head><body>"
            f"<h1>Pasta de saúde — {_esc((o or {}).get('client_name') or 'Paciente')}</h1><p>Atendimento com {_esc((o or {}).get('doctor_name') or '')}. Link pessoal e temporário (24 horas).</p>"
            f"<ul>{rows}</ul><p style='font-size:13px;color:#666'>Documento sob sigilo médico (Código de Ética Médica e LGPD). Não compartilhe este link. Os acessos são registrados.</p></body></html>")
    return HTMLResponse(html, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


@api.get("/med-folder/{token}/{doc_id}")
async def med_folder_file(token: str, doc_id: str):
    from fastapi.responses import Response as _R
    lk = await _med_folder(token)
    d = await db.documents.find_one({"doc_id": doc_id, "user_id": lk["patient_id"], "kind": {"$in": MED_EXAM_KINDS + ["foto_paciente", "audio_paciente"]}, "deleted_at": None}, {"_id": 0, "storage_path": 1, "content_type": 1})
    if not d:
        raise HTTPException(status_code=404, detail="not_found")
    await db.audit_log.insert_one({"action": "med_folder_file", "order_id": lk["order_id"], "patient_id": lk["patient_id"], "doc_id": doc_id, "by": lk["by"], "created_at": now_utc()})
    data, ct = await run_in_threadpool(_get_object_sync, d["storage_path"])
    return _R(content=data, media_type=d.get("content_type") or ct, headers={"Content-Disposition": "attachment; filename=Peticao.docx" if d.get("content_type") == DOCX_MIME else "inline", "Cache-Control": "no-store"})


LAUDO_AI_SYSTEM = (
    "Você é um assistente de redação médica que ajuda um médico brasileiro a escrever um laudo para fins previdenciários (INSS). "
    "Siga o Código de Ética Médica e a Resolução CFM nº 2.314/2022: o laudo é do médico, que decide e assina; você só sugere um rascunho. "
    "Nunca invente exames, CID, datas ou achados que não estejam nas informações. Onde faltar dado, escreva [COMPLETAR]. "
    "Escreva em português formal e claro, sem markdown."
)


class LaudoAiIn(BaseModel):
    considerations: str = Field(default="", max_length=8000)


@api.post("/doctor/med/{order_id}/laudo-draft")
async def doctor_laudo_draft(order_id: str, body: Optional[LaudoAiIn] = None, user=Depends(require_doctor)):
    """Opcional: a IA só correlaciona as considerações médicas do próprio médico aos requisitos previdenciários do pedido."""
    o, _ = await _med_access(order_id, user)
    if o["status"] not in MED_ACTIVE:
        raise HTTPException(status_code=409, detail="status_invalido")
    if len((body.considerations if body else "").strip()) < 40:
        raise HTTPException(status_code=400, detail="consideracoes_curtas")  # a IA parte das considerações do médico
    u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "name": 1, "cpf": 1, "nascimento": 1, "profissao": 1})
    t = await db.triages.find_one({"user_id": o["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)]) or {}
    ai = t.get("ai_result") or {}
    qa = "\n".join(f"- {x.get('q')}: {x.get('a')}" for x in (t.get("qa") or []) if isinstance(x, dict))[:3500]
    msgs = await db.med_messages.find({"order_id": order_id}, {"_id": 0, "sender": 1, "text": 1}).sort("created_at", ASCENDING).to_list(80)
    chat = "\n".join(f"{m['sender']}: {m['text']}" for m in msgs)[-5000:]
    docs = await db.documents.find({"user_id": o["user_id"], "kind": {"$in": MED_EXAM_KINDS + ["foto_paciente", "audio_paciente"]}}, {"_id": 0, "filename": 1, "kind": 1, "analysis": 1}).to_list(30)
    exams = "\n".join(f"- {d['filename']} ({d['kind']}): {(d.get('analysis') or 'sem leitura automática')[:500]}" for d in docs)
    d = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0, "name": 1, "crm": 1, "specialty": 1})
    prompt = (f"Paciente: {u.get('name')} | Nascimento: {u.get('nascimento') or '-'} | Profissão: {u.get('profissao') or '-'}\n"
              f"Benefício do INSS indicado pela análise previdenciária: {ai.get('benefit_name') or BENEFIT_INFO.get(t.get('recommended_benefit') or '', 'a definir')}\n"
              f"Explicação da análise: {ai.get('explicacao') or '-'}\nRespostas da análise:\n{qa or '-'}\n\n"
              f"Exames e documentos enviados:\n{exams or '-'}\n\nConversa do atendimento:\n{chat or '-'}\n\n"
              f"Médico: {(d or {}).get('name')} — CRM {(d or {}).get('crm')} — {(d or {}).get('specialty') or ''}\n\n"
              f"CONSIDERAÇÕES MÉDICAS ESCRITAS PELO MÉDICO:\n{(body.considerations if body else '').strip() or '[o médico ainda não escreveu]'}\n\n"
              "Escreva SOMENTE a seção 'CORRELAÇÃO COM OS REQUISITOS PREVIDENCIÁRIOS': liste os requisitos legais do benefício indicado "
              "(ex.: incapacidade, carência, qualidade de segurado, deficiência de longo prazo, sequela que reduz a capacidade) e diga, para cada um, "
              "o que as considerações do médico e os exames mostram, ou o que ainda falta comprovar. NÃO faça diagnóstico, NÃO escreva conclusão nem parecer "
              "(isso é do médico). Não invente dados. Máximo de 300 palavras.")
    try:
        text = await _llm_send(LAUDO_AI_SYSTEM, prompt, doc=True)
    except Exception as e:
        logger.error("laudo draft failed: %s", e)
        raise HTTPException(status_code=502, detail="ia_indisponivel")
    await _med_audit(o, user, "medico", "laudo_ai_draft")
    return {"text": (text or "").replace("**", "").strip()}


class LaudoSignIn(BaseModel):
    text: str = Field(min_length=80, max_length=12000)  # considerações médicas (sempre do médico)
    conclusion: str  # favoravel | desfavoravel
    final_text: str = Field(min_length=20, max_length=3000)  # resultado final escrito pelo médico
    correlation: str = Field(default="", max_length=6000)  # correlação previdenciária (IA opcional, revisada pelo médico)
    ai_used: bool = False
    agreed: bool = False  # médico confirma que concorda com o laudo final


AUTENTIQUE_DOC_Q = "query Doc($id: UUID!) { document(id: $id) { id files { signed } signatures { public_id email signed { created_at } } } }"


@api.post("/doctor/med/{order_id}/laudo")
async def doctor_laudo_sign(order_id: str, req: Request, body: LaudoSignIn, user=Depends(require_doctor_self)):
    """Gera o PDF do laudo e envia para o médico assinar com certificado digital no Autentique."""
    o, _ = await _med_access(order_id, user)
    if o["status"] not in ("pago", "agendado", "laudo_assinando"):
        raise HTTPException(status_code=409, detail="status_invalido")
    if body.conclusion not in ("favoravel", "desfavoravel"):
        raise HTTPException(status_code=400, detail="conclusao_invalida")
    if re.search(r"\[\s*COMPLETAR", body.text + body.correlation + body.final_text, re.I):
        raise HTTPException(status_code=400, detail="laudo_incompleto")
    if not body.agreed:
        raise HTTPException(status_code=400, detail="confirmacao_pendente")
    token = os.environ.get("AUTENTIQUE_API_TOKEN")
    if not token:
        raise HTTPException(status_code=503, detail="autentique_not_configured")
    d = await db.doctors.find_one({"doctor_id": o["doctor_id"]}, {"_id": 0})
    if not (d or {}).get("email"):
        raise HTTPException(status_code=400, detail="medico_sem_email")
    p = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "name": 1, "cpf": 1})
    concl = "FAVORÁVEL ao benefício previdenciário pretendido" if body.conclusion == "favoravel" else "DESFAVORÁVEL ao benefício previdenciário pretendido"
    paras = [f"Paciente: {p.get('name')} — CPF {_fmt_cpf(p.get('cpf'))}", f"Médico(a): {d['name']} — CRM {d.get('crm') or '-'}{' — ' + d['specialty'] if d.get('specialty') else ''}",
             f"Data: {datetime.now(TZ).strftime('%d/%m/%Y')} — Atendimento por telemedicina (Resolução CFM nº 2.314/2022)", ""]
    paras += ["CONSIDERAÇÕES MÉDICAS:"] + [ln.strip() for ln in body.text.strip().splitlines()]
    if body.correlation.strip():
        paras += ["", "CORRELAÇÃO COM OS REQUISITOS PREVIDENCIÁRIOS" + (" (elaborada com apoio de IA e revisada pelo médico):" if body.ai_used else ":")]
        paras += [ln.strip() for ln in re.sub(r"^\s*CORRELA[ÇC][ÃA]O COM OS REQUISITOS PREVIDENCI[ÁA]RIOS\s*:?\s*", "", body.correlation.strip(), flags=re.I).splitlines()]
    paras += ["", "RESULTADO FINAL:"] + [ln.strip() for ln in body.final_text.strip().splitlines()]
    paras += ["", f"PARECER FINAL: {concl}.", "Declaro que revisei e concordo integralmente com o conteúdo deste laudo, de minha exclusiva responsabilidade.", "",
              "Documento com assinatura eletrônica qualificada do(a) médico(a) (certificado digital ICP-Brasil, Lei nº 14.063/2020), feita no Autentique. A validade pode ser conferida no Autentique e no validador do ITI (validar.iti.gov.br).",
              "Documento sob sigilo médico. Uso restrito ao paciente e ao pedido previdenciário."]
    pdf = await run_in_threadpool(_render_pdf, "Laudo médico", paras)
    path = (await run_in_threadpool(_put_object_sync, f"{APP_NAME}/laudos/{order_id}/{uuid.uuid4().hex[:8]}.pdf", pdf, "application/pdf"))["path"]
    sandbox = os.environ.get("AUTENTIQUE_SANDBOX", "false").lower() == "true"
    ops = {"query": AUTENTIQUE_CREATE, "variables": {"document": {"name": f"Laudo médico — {p.get('name')}", "qualified": True}, "signers": [{"email": d["email"], "action": "SIGN"}], "file": None, "sandbox": sandbox}}
    async with httpx.AsyncClient(timeout=60) as hc:
        r = await hc.post(AUTENTIQUE_API, headers={"Authorization": f"Bearer {token}"}, files={
            "operations": (None, json.dumps(ops), "application/json"), "map": (None, json.dumps({"file": ["variables.file"]}), "application/json"),
            "file": ("laudo.pdf", pdf, "application/pdf")})
    data = r.json() if r.content else {}
    if r.status_code >= 400 or data.get("errors"):
        logger.error("autentique laudo error %s %s", r.status_code, str(data)[:300])
        if "qualif" in str(data).lower() or "plan" in str(data).lower():
            raise HTTPException(status_code=502, detail="autentique_qualificada_indisponivel")
        raise HTTPException(status_code=502, detail="autentique_error")
    doc = data["data"]["createDocument"]
    link = ((doc.get("signatures") or [{}])[0].get("link") or {}).get("short_link")
    await db.laudo_orders.update_one({"order_id": order_id}, {"$set": {"status": "laudo_assinando", "laudo_text": body.text.strip(), "laudo_conclusion": body.conclusion, "laudo_final_text": body.final_text.strip(),
                                                                      "laudo_correlation": body.correlation.strip(), "laudo_ai_used": body.ai_used, "laudo_agreed_at": now_utc(),
                                                                      "laudo_pdf_path": path, "autentique_id": doc["id"], "autentique_link": link, "laudo_sent_at": now_utc()}})
    await _med_audit(o, user, "medico", "laudo_sent_to_sign")
    return {"ok": True, "link": link, "status": "laudo_assinando"}


async def _laudo_finish_signed(o: dict, signed_url: Optional[str]):
    """Laudo assinado no Autentique: entrega ao paciente, liga o parecer à análise e encerra o atendimento (fica inativo)."""
    lock = await db.laudo_orders.update_one({"order_id": o["order_id"], "status": "laudo_assinando"}, {"$set": {"status": "laudo_enviado", "done_at": now_utc()}})
    if not lock.modified_count:
        return
    data = None
    if signed_url:
        with suppress(Exception):
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as hc:
                r = await hc.get(signed_url, headers={"Authorization": f"Bearer {os.environ.get('AUTENTIQUE_API_TOKEN', '')}"})
                if r.status_code == 200 and r.content.startswith(b"%PDF"):
                    data = r.content
    if data is None:
        data, _ = await run_in_threadpool(_get_object_sync, o["laudo_pdf_path"])
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{o['user_id']}/{doc_id}.pdf", data, "application/pdf")
    ldoc = {"doc_id": doc_id, "user_id": o["user_id"], "kind": "laudo", "filename": f"Laudo médico — {o['doctor_name']}.pdf", "storage_path": res["path"],
            "size": len(data), "content_type": "application/pdf", "created_at": now_utc(), "analysis": None, "detected_type": "laudo_medico",
            "from_doctor": o["doctor_id"], "signature_method": "autentique", "autentique_id": o.get("autentique_id"), "signed": True, "signed_at": now_utc()}
    await db.documents.insert_one(dict(ldoc))
    asyncio.create_task(_drive_save_for(o["user_id"], ldoc, data))
    await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"laudo_doc_id": doc_id, "laudo_signer": o.get("doctor_name")}})
    op = {"order_id": o["order_id"], "doctor": o.get("doctor_name"), "conclusion": o.get("laudo_conclusion"), "doc_id": doc_id, "at": now_utc()}
    t = await db.triages.find_one({"user_id": o["user_id"]}, {"_id": 0, "triage_id": 1}, sort=[("created_at", DESCENDING)])
    if t:
        await db.triages.update_one({"triage_id": t["triage_id"]}, {"$set": {"medical_opinion": op}})
    await db.users.update_one({"user_id": o["user_id"]}, {"$set": {"medical_opinion": op}})
    fav = o.get("laudo_conclusion") == "favoravel"
    await _med_add_msg(o, "sistema", "Aposentei!", f"Laudo assinado e entregue. Parecer: {'favorável' if fav else 'desfavorável'}. Atendimento encerrado.")
    msg = "O médico enviou o seu laudo, assinado com certificado digital. Ele está em Meus documentos, na pasta Documentos médicos."
    await _notify(o["user_id"], "Seu laudo médico chegou", msg, "laudo")
    await _push_safe(o["user_id"], "Seu laudo médico chegou", msg, "/documents")
    u = await db.users.find_one({"user_id": o["user_id"]}, {"_id": 0, "name": 1, "email": 1})
    _notify_admin_bg("Laudo médico assinado", [f"Cliente: {(u or {}).get('name') or '-'} ({(u or {}).get('email') or '-'})", f"Médico: {o.get('doctor_name')}",
                                               f"Parecer: {'favorável' if fav else 'desfavorável'} ao benefício"])
    with suppress(Exception):
        await _drive_save_document(u or {"user_id": o["user_id"]}, {"doc_id": doc_id, "user_id": o["user_id"], "kind": "laudo", "filename": f"Laudo médico — {o['doctor_name']}.pdf", "content_type": "application/pdf"}, data)


async def _laudo_check_autentique(o: dict) -> str:
    token = os.environ.get("AUTENTIQUE_API_TOKEN")
    if not token or not o.get("autentique_id"):
        return o["status"]
    async with httpx.AsyncClient(timeout=30) as hc:
        r = await hc.post(AUTENTIQUE_API, headers={"Authorization": f"Bearer {token}"}, json={"query": AUTENTIQUE_DOC_Q, "variables": {"id": o["autentique_id"]}})
    doc = ((r.json() if r.content else {}).get("data") or {}).get("document") or {}
    sigs = doc.get("signatures") or []
    if sigs and all(s.get("signed") for s in sigs if s.get("email")):
        await _laudo_finish_signed(o, (doc.get("files") or {}).get("signed"))
        return "laudo_enviado"
    return o["status"]


@api.post("/doctor/med/{order_id}/laudo/refresh")
async def doctor_laudo_refresh(order_id: str, user=Depends(require_doctor_self)):
    o, _ = await _med_access(order_id, user)
    if o["status"] != "laudo_assinando":
        return {"status": o["status"]}
    try:
        return {"status": await _laudo_check_autentique(o)}
    except Exception as e:
        logger.error("autentique check failed: %s", e)
        raise HTTPException(status_code=502, detail="autentique_error")


async def _laudo_sign_poll_once():
    """Confere no Autentique os laudos aguardando assinatura (reserva caso o aviso automático não chegue)."""
    async for o in db.laudo_orders.find({"status": "laudo_assinando", "laudo_sent_at": {"$lt": now_utc() - timedelta(minutes=2)}}, {"_id": 0}).limit(20):
        with suppress(Exception):
            await _laudo_check_autentique(o)


async def _doctor_active_once():
    """No horário de atendimento cadastrado: avisa o médico (1 vez por dia) quando há atendimentos ativos esperando resposta."""
    now = datetime.now(TZ)
    today = now.date().isoformat()
    mins = now.hour * 60 + now.minute
    async for d in db.doctors.find({"active": True, "availability.0": {"$exists": True}, "active_notice_date": {"$ne": today}}, {"_id": 0}):
        if not any(int(a.get("weekday", -1)) == now.weekday() and (_parse_hm(str(a.get("start"))) or 0) <= mins < (_parse_hm(str(a.get("end"))) or 0) for a in d.get("availability") or []):
            continue
        n = await db.laudo_orders.count_documents({"doctor_id": d["doctor_id"], "status": {"$in": list(MED_ACTIVE)}})
        if not n:
            continue
        r = await db.doctors.update_one({"doctor_id": d["doctor_id"], "active_notice_date": {"$ne": today}}, {"$set": {"active_notice_date": today}})
        if r.modified_count:
            await _alert_doctor(d["doctor_id"], "Atendimentos ativos", f"Você tem {n} atendimento(s) ativo(s) aguardando no seu horário de atendimento de hoje.", "/doctor")


@api.get("/admin/med-chats")
async def admin_med_chats(admin=Depends(require_admin)):
    rows = await db.laudo_orders.find({"status": {"$nin": ["aguardando_pagamento", "expirado"]}}, {"_id": 0, "order_id": 1, "client_name": 1, "doctor_name": 1, "status": 1,
                                                                                                    "last_msg_at": 1, "laudo_conclusion": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(500)
    for r in rows:
        r["active"] = r["status"] in MED_ACTIVE
    return rows


# ---------------------------------------------------------------- Médico: prazo, áudio, CRM, financeiro
MED_DEADLINE_BDAYS = 2


def _add_bdays(start: datetime, n: int) -> datetime:
    """Soma dias úteis (sem fins de semana e feriados nacionais), mantendo o horário."""
    t = _aware(start).astimezone(TZ)
    br = pyholidays.Brazil(years=[t.year, t.year + 1])
    d, k = t, 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() < 5 and d.date() not in br:
            k += 1
    return d.astimezone(timezone.utc)


def _med_deadline(o: dict) -> Optional[datetime]:
    """2 dias úteis desde a abertura do chat; se o paciente marcou horário depois disso, vale 1 dia útil após o horário."""
    base = o.get("chat_opened_at") or o.get("paid_at")
    dl = _aware(o["deadline_at"]) if o.get("deadline_at") else (_add_bdays(base, MED_DEADLINE_BDAYS) if base else None)
    if o.get("scheduled_at"):
        after = _add_bdays(o["scheduled_at"], 1)
        dl = max(dl, after) if dl else after
    return dl


async def _med_deadline_once():
    """Prazo de 2 dias úteis desde a abertura do chat: avisa o médico 1 dia antes; vencido, avisa a equipe e o paciente."""
    now = now_utc()
    async for o in db.laudo_orders.find({"status": {"$in": ["pago", "agendado"]}, "deadline_notice": {"$ne": "vencido"}}, {"_id": 0}).limit(200):
        dl = _med_deadline(o)
        if not dl:
            continue
        if not o.get("deadline_at"):
            await db.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"deadline_at": dl}})
        when = dl.astimezone(TZ).strftime("%d/%m às %H:%M")
        if dl <= now:
            r = await db.laudo_orders.update_one({"order_id": o["order_id"], "deadline_notice": {"$ne": "vencido"}}, {"$set": {"deadline_notice": "vencido"}})
            if r.modified_count:
                _notify_admin_bg("Prazo do atendimento médico vencido", [f"Paciente: {o.get('client_name') or '-'}", f"Médico: {o.get('doctor_name') or '-'}",
                                                                          f"Prazo era {when}. Passe o caso para outro médico ou devolva o valor no painel Médicos."])
                await _notify(o["user_id"], "Seu atendimento está atrasado", "O prazo de 2 dias úteis do médico venceu. Nossa equipe já foi avisada e vai resolver com você.", "laudo")
                await _alert_doctor(o["doctor_id"], "Prazo vencido", f"O prazo do atendimento de {(o.get('client_name') or 'paciente').split(' ')[0]} venceu em {when}. A equipe foi avisada.", f"/doctor/chat/{o['order_id']}")
        elif dl - now <= timedelta(hours=24) and o.get("deadline_notice") != "24h":
            r = await db.laudo_orders.update_one({"order_id": o["order_id"], "deadline_notice": None}, {"$set": {"deadline_notice": "24h"}})
            if r.modified_count:
                await _alert_doctor(o["doctor_id"], "Prazo termina em 24 horas", f"Conclua o atendimento de {(o.get('client_name') or 'paciente').split(' ')[0]} até {when} (2 dias úteis).", f"/doctor/chat/{o['order_id']}")


@api.post("/med-chat/{order_id}/audio")
async def med_chat_audio(order_id: str, audio: UploadFile = File(...), user=Depends(get_user)):
    """Paciente manda áudio: fica guardado e chega transcrito ao médico."""
    import tempfile
    from emergentintegrations.llm.openai import OpenAISpeechToText
    o, role = await _med_access(order_id, user)
    if role != "paciente":
        raise HTTPException(status_code=403, detail="so_paciente")
    if o["status"] not in MED_ACTIVE:
        raise HTTPException(status_code=409, detail="atendimento_encerrado")
    if not o.get("patient_consent_at"):
        raise HTTPException(status_code=403, detail="consentimento_pendente")
    data = await audio.read()
    if len(data) < 2000:
        raise HTTPException(status_code=400, detail="audio_too_short")
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="arquivo_grande")
    ext = (audio.filename or "rec.m4a").rsplit(".", 1)[-1].lower() if "." in (audio.filename or "") else "m4a"
    ct = audio.content_type or "audio/mp4"
    tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
    tmp.write(data)
    tmp.close()
    try:
        stt = OpenAISpeechToText(api_key=EMERGENT_LLM_KEY)
        with open(tmp.name, "rb") as f:
            resp = await stt.transcribe(file=f, model="gpt-4o-mini-transcribe", language="pt", response_format="json")
        text = (getattr(resp, "text", None) or "").strip()
    except Exception as e:
        logger.error("med audio stt error: %s", e)
        text = ""
    finally:
        with suppress(Exception):
            os.unlink(tmp.name)
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{o['user_id']}/{doc_id}.{ext}", data, ct)
    adoc = {"doc_id": doc_id, "user_id": o["user_id"], "kind": "audio_paciente", "filename": f"Áudio para o médico.{ext}", "storage_path": res["path"],
            "size": len(data), "content_type": ct, "created_at": now_utc(), "analysis": text or None, "detected_type": None, "med_order_id": order_id}
    await db.documents.insert_one(dict(adoc))
    asyncio.create_task(_drive_save_for(o["user_id"], adoc, data))
    m = await _med_add_msg(o, "paciente", o.get("client_name") or user.get("name"),
                           f"🎤 Áudio (transcrição automática): {text}" if text else "🎤 Áudio enviado (não foi possível transcrever; ouça o arquivo).",
                           doc_id=doc_id, filename="Ouvir o áudio", file_kind="audio_paciente", content_type=ct)
    asyncio.create_task(_med_after_msg(o, "paciente"))
    return _msg_out(m)


CFM_BUSCA = "https://portal.cfm.org.br/api_rest_php/api/v1/medicos/buscar_medicos"


def _crm_parts(crm: str) -> tuple:
    num = re.sub(r"\D", "", crm or "")
    uf = (re.findall(r"[A-Za-z]{2}", crm or "") or [""])[-1].upper()
    return num, uf


async def _verify_crm(doctor_id: str) -> dict:
    """Consulta o CRM no site público do CFM e a IA confere nome, situação e especialidade. O CFM bloqueia robôs:
    se não der para consultar, fica 'conferir manualmente' com o link oficial."""
    d = await db.doctors.find_one({"doctor_id": doctor_id}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="not_found")
    num, uf = _crm_parts(d.get("crm"))
    link = "https://portal.cfm.org.br/busca-medicos/"
    out = {"status": "manual", "summary": "", "link": link, "at": now_utc(), "crm": num, "uf": uf}
    if not num or len(uf) != 2:
        out["summary"] = "CRM sem número ou sem UF (use o formato 12345/SP)."
    else:
        raw = None
        try:
            payload = [{"useCaptchav2": True, "captcha": "", "medico": {"nome": "", "ufMedico": uf, "crmMedico": num, "municipioMedico": "", "tipoInscricaoMedico": "",
                                                                         "situacaoMedico": "", "detalheSituacaoMedico": "", "especialidadeMedico": "", "areaAtuacaoMedico": ""},
                        "page": 1, "pageNumber": 1, "pageSize": 10}]
            async with httpx.AsyncClient(timeout=20, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json", "Origin": "https://portal.cfm.org.br",
                                                              "Referer": link}) as hc:
                r = await hc.post(CFM_BUSCA, json=payload)
            j = r.json() if r.status_code == 200 and r.content else None
            rows = ((j or [{}])[0].get("dados") if isinstance(j, list) else (j or {}).get("dados")) if j else None
            raw = rows if rows else None
        except Exception as e:
            logger.info("cfm lookup blocked/failed: %s", e)
        if raw:
            prompt = (f"Cadastro informado: nome '{d.get('name')}', CRM {num}/{uf}, especialidade '{d.get('specialty') or '-'}'.\n"
                      f"Resultado do site do CFM (JSON): {json.dumps(raw, ensure_ascii=False)[:3000]}\n"
                      "Compare. Responda SOMENTE JSON: {\"confere\": true|false, \"situacao\": \"\", \"especialidades_cfm\": \"\", \"resumo\": \"1 frase em português\"}. "
                      "confere = true só se o nome for a mesma pessoa e a inscrição estiver ativa/regular.")
            try:
                m = re.search(r"\{[\s\S]*\}", await _llm_send("Você confere cadastros de médicos no CFM. Seja rigoroso.", prompt) or "")
                v = json.loads(m.group(0)) if m else {}
                out.update({"status": "confirmado" if v.get("confere") else "divergente", "summary": v.get("resumo") or "",
                            "situacao": v.get("situacao"), "especialidades_cfm": v.get("especialidades_cfm")})
            except Exception as e:
                logger.warning("crm ai compare failed: %s", e)
                out["summary"] = "O CFM respondeu, mas a IA não conseguiu comparar. Confira pelo link."
        elif not out["summary"]:
            out["summary"] = ("O CFM não liberou a consulta automática (só pelo serviço oficial, com chave contratada no CFM). "
                              "Confira nome, situação e especialidade pelo link oficial e toque em confirmar.")
    await db.doctors.update_one({"doctor_id": doctor_id}, {"$set": {"crm_check": out}})
    return out


@api.post("/admin/doctors/{doctor_id}/verify-crm")
async def admin_verify_crm(doctor_id: str, admin=Depends(require_admin)):
    return await _verify_crm(doctor_id)


@api.post("/admin/doctors/{doctor_id}/crm-confirm")
async def admin_crm_confirm(doctor_id: str, admin=Depends(require_admin)):
    """Equipe conferiu no site do CFM e confirma o médico."""
    r = await db.doctors.update_one({"doctor_id": doctor_id}, {"$set": {"crm_check.status": "confirmado_equipe", "crm_check.confirmed_by": admin.get("email"), "crm_check.confirmed_at": now_utc()}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    await db.audit_log.insert_one({"action": "crm_confirm", "doctor_id": doctor_id, "admin": admin["user_id"], "created_at": now_utc()})
    return {"ok": True}


@api.get("/doctor/finance")
async def doctor_finance(user=Depends(require_doctor)):
    """Painel financeiro do médico: quanto recebeu, quanto tem a receber e o que está em andamento."""
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "doctor_id": 1})
    did = (u or {}).get("doctor_id")
    rows = await db.laudo_orders.find({"doctor_id": did, "status": {"$in": list(MED_ACTIVE) + list(MED_CLOSED)}},
                                      {"_id": 0, "order_id": 1, "client_name": 1, "status": 1, "doctor_fee": 1, "done_at": 1, "doctor_paid_at": 1, "created_at": 1, "direct": 1, "paid_at": 1}).sort("created_at", DESCENDING).to_list(1000)
    tot = {"recebido": 0.0, "a_receber": 0.0, "em_andamento": 0.0}
    items = []
    for o in rows:
        fee = float(o.get("doctor_fee") or 0)
        k = "recebido" if o["status"] == "medico_pago" or o.get("direct") else "a_receber" if o["status"] == "laudo_enviado" else "em_andamento"
        tot[k] = round(tot[k] + fee, 2)
        first = (o.get("client_name") or "Paciente").split(" ")[0]
        items.append({"order_id": o["order_id"], "patient": first, "fee": fee, "group": k,
                      "date": (o.get("doctor_paid_at") or o.get("done_at") or o.get("created_at")).isoformat() if (o.get("doctor_paid_at") or o.get("done_at") or o.get("created_at")) else None})
    d = await db.doctors.find_one({"doctor_id": did}, {"_id": 0, "pix_key": 1, "pix_key_type": 1, "fee": 1, "price": 1, "asaas_wallet_id": 1})
    return {"totals": tot, "items": items, "pix_key": (d or {}).get("pix_key"), "pix_key_type": (d or {}).get("pix_key_type"), "fee": (d or {}).get("fee"),
            "price": await _pro_price("doctor", d), "min_price": float((await _get_config()).get("min_price_doctor") or 250), "asaas_wallet_id": (d or {}).get("asaas_wallet_id") or "",
            "note": "O paciente paga a consulta pelo app direto na sua conta Asaas (pagamento direto). Sem a carteira Asaas cadastrada, a equipe repassa o valor todo por PIX depois do laudo assinado."}


# ---------------------------------------------------------------- Firebase/Google Analytics do app de celular (Measurement Protocol)
GA_MEASUREMENT_ID = "G-PSF9Z0FCVM"
_GA_EVENT_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_GA_RATE: dict = {}  # limite simples: 60 eventos por minuto por aparelho


class AnalyticsIn(BaseModel):
    client_id: str = Field(min_length=8, max_length=64)
    name: str
    params: dict = {}
    platform: str = "app"


@api.post("/analytics/event", status_code=202)
async def analytics_event(body: AnalyticsIn, request: Request):
    """Recebe visitas de telas e ações do app de celular e repassa ao Google Analytics do Firebase. Sem dados pessoais ou de saúde."""
    secret = os.environ.get("GA_API_SECRET", "").strip()
    now_m = int(time.time() // 60)
    key = (body.client_id, now_m)
    _GA_RATE[key] = _GA_RATE.get(key, 0) + 1
    if len(_GA_RATE) > 5000:
        for k in [k for k in _GA_RATE if k[1] < now_m]:
            _GA_RATE.pop(k, None)
    if _GA_RATE[key] > 60 or not secret or not _GA_EVENT_RE.match(body.name):
        return {"ok": False}
    params = {k[:40]: (v[:100] if isinstance(v, str) else v) for k, v in list(body.params.items())[:10]
              if _GA_EVENT_RE.match(k) and isinstance(v, (str, int, float)) and not isinstance(v, bool)}
    params.update({"platform": body.platform[:10], "engagement_time_msec": 100})
    payload = {"client_id": body.client_id, "events": [{"name": body.name, "params": params}]}
    uid = None
    with suppress(Exception):
        tok = (request.headers.get("authorization") or "").replace("Bearer ", "")
        if tok:
            sess = await db.user_sessions.find_one({"session_token": tok}, {"_id": 0, "user_id": 1})
            uid = (sess or {}).get("user_id")
    if uid:
        payload["user_id"] = uid  # id interno, sem nome/e-mail
    with suppress(Exception):
        async with httpx.AsyncClient(timeout=5) as hc:
            await hc.post(f"https://www.google-analytics.com/mp/collect?measurement_id={GA_MEASUREMENT_ID}&api_secret={secret}", json=payload)
    return {"ok": True}


# ---------------------------------------------------------------- Firebase Analytics (todas as páginas web)
FIREBASE_TAG = '<script type="module" src="/api/firebase.js"></script>'
FIREBASE_WEB = {"authDomain": "aposentei-32aea.firebaseapp.com", "projectId": "aposentei-32aea", "storageBucket": "aposentei-32aea.firebasestorage.app",
                "messagingSenderId": "9590106159", "appId": "1:9590106159:web:f8e915cd4158be8197feda", "measurementId": "G-PSF9Z0FCVM"}


@api.get("/firebase.js")
async def firebase_js():
    key = os.environ.get("FIREBASE_WEB_API_KEY", "").strip()
    if not key:
        return Response(content="/* Firebase Analytics: chave ainda não configurada */", media_type="application/javascript")
    cfg = json.dumps({"apiKey": key, **FIREBASE_WEB})
    js = ('import { initializeApp } from "https://www.gstatic.com/firebasejs/13.4.0/firebase-app.js";\n'
          'import { getAnalytics } from "https://www.gstatic.com/firebasejs/13.4.0/firebase-analytics.js";\n'
          f"const app = initializeApp({cfg});\ntry {{ getAnalytics(app); }} catch (e) {{}}\n")
    return Response(content=js, media_type="application/javascript", headers={"Cache-Control": "public, max-age=3600"})


# ---------------------------------------------------------------- Plano jurídico: chat com advogado, reuniões pagas, acesso do advogado
LEGAL_TERMS = (
    "Termo de ciência do atendimento jurídico (Estatuto da Advocacia — Lei nº 8.906/1994, Código de Ética e Disciplina da OAB, "
    "Provimento nº 205/2021 do Conselho Federal da OAB e normas da Seccional do Pará — OAB/PA). "
    "1) O atendimento é feito por advogado(a) inscrito(a) na OAB, que atua com independência técnica e responde pelos atos profissionais. "
    "2) O contato com o advogado é por mensagens de texto e áudio no app, de forma permanente enquanto o Plano Jurídico estiver ativo. Meus áudios chegam transcritos. "
    "O atendimento por chat está de acordo com o Provimento nº 205/2021 do Conselho Federal da OAB. "
    "3) Reuniões por vídeo pedidas por mim são cobradas pelo valor definido pelo(a) advogado(a), pagas pelo app direto na conta dele(a) (PIX ou cartão à vista, ou no cartão em até 3 vezes com a taxa do parcelamento por minha conta, cobrada pelo Asaas) e só podem ser agendadas depois do pagamento. "
    "Se o advogado julgar necessário, ele pode pedir uma reunião virtual gratuita, agendada comigo. "
    "4) A advocacia é atividade de meio: não há garantia de resultado, de concessão do benefício nem de prazos do órgão previdenciário ou da Justiça. "
    "5) Os honorários são combinados diretamente entre mim e o(a) advogado(a). A plataforma Aposentei! é só a tecnologia: não vende planos, não recebe percentual sobre atrasados e não participa dos honorários. "
    "6) Tudo o que eu disser e enviar fica sob sigilo profissional e é tratado conforme a LGPD, só para o meu caso. A plataforma Aposentei! fornece só o software do atendimento. "
    "7) Posso encerrar o plano conforme o contrato, e o advogado pode renunciar ao caso, com aviso prévio, como prevê o Código de Ética da OAB."
)


async def require_lawyer(user=Depends(get_user)) -> dict:
    if user.get("role") != "lawyer":
        raise HTTPException(status_code=403, detail="lawyer_only")
    return user


async def _legal_active(user_id: str) -> bool:
    """Atendimento jurídico ativo = o cliente tem advogado que aceitou o contato (diretório/mural), ou um plano jurídico antigo ainda aberto."""
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "responsible_lawyer_id": 1})
    if (u or {}).get("responsible_lawyer_id"):
        return True
    return bool(await db.adhesions.find_one({"user_id": user_id, "with_lawyer": True, "rescinded_at": None, "closed_at": None}, {"_id": 1}))


def _pro_uf(rec: Optional[dict]) -> str:
    """UF de inscrição (campo uf ou extraída de 'OAB/RJ 123')."""
    uf = ((rec or {}).get("uf") or "").upper()
    if not uf:
        m = re.search(r"\b([A-Z]{2})\b", ((rec or {}).get("oab") or (rec or {}).get("crm") or "").upper().replace("OAB", ""))
        uf = m.group(1) if m else ""
    return uf


async def _pro_min(kind: str, rec: Optional[dict]) -> float:
    """Advogado: piso da Tabela de Honorários da Seccional OAB da UF de inscrição (tabela editável pela equipe). Médico: mínimo da plataforma."""
    cfg = await _get_config()
    mn = float(cfg.get(f"min_price_{kind}") or (150 if kind == "lawyer" else 250))
    if kind == "lawyer":
        floor = (cfg.get("oab_floor_by_uf") or {}).get(_pro_uf(rec))
        if floor:
            mn = float(floor)
    return mn


async def _pro_price(kind: str, rec: Optional[dict]) -> float:
    """Valor definido pelo próprio profissional, nunca abaixo do piso (OAB/UF) ou do mínimo da plataforma."""
    return round(max(await _pro_min(kind, rec), float((rec or {}).get("price") or 0)), 2)


def _pro_split(rec: Optional[dict], value: Optional[float] = None, uc: float = 0) -> dict:
    """Pagamento direto: com carteira Asaas, o profissional recebe o valor menos o saldo de UCs do atendimento (split fixo).
    Sem carteira, o pagamento entra na conta do app e a equipe repassa o residual (já abatido)."""
    w = ((rec or {}).get("asaas_wallet_id") or "").strip()
    if not w:
        return {}
    if value and uc:
        return {"split": [{"walletId": w, "fixedValue": round(max(0.0, value - uc), 2)}]}
    return {"split": [{"walletId": w, "percentualValue": 100}]}


async def _legal_lawyer_for(user_id: str) -> Optional[dict]:
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "responsible_lawyer_id": 1})
    lw = await db.lawyers.find_one({"lawyer_id": (u or {}).get("responsible_lawyer_id")}, {"_id": 0}) if (u or {}).get("responsible_lawyer_id") else None
    if not lw and await _legal_active(user_id):
        await _legal_need_lawyer(user_id)
    return lw


async def _legal_need_lawyer(user_id: str):
    """Plano Jurídico sem advogado: avisa a equipe (uma vez) para designar o responsável."""
    r = await db.users.find_one_and_update({"user_id": user_id, "responsible_lawyer_id": None, "legal_assign_alerted_at": None}, {"$set": {"legal_assign_alerted_at": now_utc()}})
    if not r:
        return
    who = f"{r.get('name') or 'Cliente'} ({r.get('email') or '-'})"
    _notify_admin_bg("Designar advogado", [f"Cliente do Plano Jurídico sem advogado: {who}", "Abra a ficha do cliente no painel e toque em Designar advogado."])
    async for a in db.users.find({"role": "admin"}, {"_id": 0, "user_id": 1}):
        await _notify(a["user_id"], "Designar advogado", f"{who} contratou o Plano Jurídico e precisa de um advogado.", "tarefa")
        await _push_safe(a["user_id"], "Designar advogado", f"{who} precisa de um advogado no Plano Jurídico.", f"/admin/client/{user_id}")


def _oab_txt(oab: str) -> str:
    oab = (oab or "").strip()
    return oab if oab.upper().startswith("OAB") else f"OAB {oab}"


async def _legal_assigned(user_id: str, lw: dict):
    """Advogado designado: avisa o cliente que o chat jurídico está ativo."""
    if not await _legal_active(user_id):
        return
    c = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    oab = f" ({_oab_txt(lw['oab'])})" if lw.get("oab") else ""
    t = f"O seu chat com o advogado está ativo. Advogado responsável: {lw['name']}{oab}. Fale por texto, áudio ou documento em Falar com o meu advogado."
    await _legal_add(c, lw, "sistema", "Aposentei!", f"Advogado responsável designado: {lw['name']}{oab}. O chat está ativo: mande a sua mensagem por texto, áudio ou documento (foto ou PDF).")
    await _notify(user_id, "Chat com o advogado ativo", t, "chat")
    await _push_safe(user_id, "Chat com o advogado ativo", t, "/juridico")
    if c.get("email"):
        with suppress(Exception):
            await send_email(to=c["email"], subject="Seu chat com o advogado está ativo — Aposentei!", html=f"<p>{_esc(t)}</p>")


class LegalAssignIn(BaseModel):
    lawyer_id: str


@api.post("/admin/clients/{user_id}/legal-lawyer")
async def admin_legal_assign(user_id: str, body: LegalAssignIn, admin=Depends(require_admin)):
    """Dossiê v6: a equipe não designa mais advogado. O cliente escolhe no diretório ou no mural."""
    raise HTTPException(status_code=410, detail="designacao_encerrada")
    lw = await db.lawyers.find_one({"lawyer_id": body.lawyer_id}, {"_id": 0})
    if not lw:
        raise HTTPException(status_code=404, detail="lawyer_not_found")
    u = await db.users.find_one({"user_id": user_id}, {"_id": 0, "user_id": 1, "responsible_lawyer_id": 1})
    if not u:
        raise HTTPException(status_code=404, detail="not_found")
    if not await _legal_active(user_id):
        raise HTTPException(status_code=409, detail="sem_plano_juridico")
    if u.get("responsible_lawyer_id") == lw["lawyer_id"]:
        return {"ok": True, "unchanged": True}
    await db.users.update_one({"user_id": user_id}, {"$set": {"responsible_lawyer_id": lw["lawyer_id"], "responsible_lawyer_name": lw["name"], "responsible_since": now_utc()}})
    await _legal_assigned(user_id, lw)
    return {"ok": True}


async def _legal_ctx(key: str, user: dict) -> tuple:
    """key = 'me' (cliente) ou user_id do cliente (advogado/equipe). Retorna (cliente, advogado, papel)."""
    role = user.get("role")
    if role == "lawyer":
        lu = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "lawyer_id": 1})
        c = await db.users.find_one({"user_id": key, "responsible_lawyer_id": (lu or {}).get("lawyer_id")}, {"_id": 0})
        if not c or not (lu or {}).get("lawyer_id"):
            raise HTTPException(status_code=404, detail="not_found")
        return c, await db.lawyers.find_one({"lawyer_id": lu["lawyer_id"]}, {"_id": 0}), "medico"
    if role == "admin" and key != "me":
        c = await db.users.find_one({"user_id": key}, {"_id": 0})
        if not c:
            raise HTTPException(status_code=404, detail="not_found")
        return c, await db.lawyers.find_one({"lawyer_id": c.get("responsible_lawyer_id")}, {"_id": 0}), "equipe"
    if not await _legal_active(user["user_id"]) and not await db.legal_messages.find_one({"user_id": user["user_id"]}, {"_id": 1}):
        raise HTTPException(status_code=403, detail="sem_plano_juridico")
    c = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    return c, await _legal_lawyer_for(user["user_id"]), "paciente"


async def _legal_add(c: dict, lw: dict, sender: str, name: str, text: str, **extra) -> dict:
    m = {"msg_id": f"lm_{uuid.uuid4().hex[:12]}", "user_id": c["user_id"], "lawyer_id": (lw or {}).get("lawyer_id"), "sender": sender, "sender_name": name,
         "text": text, "created_at": now_utc(), **extra}
    await db.legal_messages.insert_one(dict(m))
    return m


async def _legal_after(c: dict, lw: dict, sender: str):
    if sender == "paciente" and lw and lw.get("user_id"):
        # Advogado: notificação a cada mensagem do cliente (se não estiver com a conversa aberta) e e-mail no máximo a cada 10 minutos
        seen = c.get("legal_lawyer_seen_at")
        if seen and _aware(seen) > now_utc() - timedelta(seconds=45):
            return
        t = f"{(c.get('name') or 'Cliente').split(' ')[0]} mandou mensagem no chat jurídico."
        await _notify(lw["user_id"], "Nova mensagem de cliente", t, "chat")
        await _push_safe(lw["user_id"], "Nova mensagem de cliente", t, f"/lawyer/chat/{c['user_id']}")
        r = await db.users.update_one({"user_id": c["user_id"], "$or": [{"lawyer_alerted_at": None}, {"lawyer_alerted_at": {"$lt": now_utc() - timedelta(minutes=10)}}]},
                                      {"$set": {"lawyer_alerted_at": now_utc()}})
        if r.modified_count and lw.get("email"):
            with suppress(Exception):
                await send_email(to=lw["email"], subject="Nova mensagem de cliente — Aposentei!", html=f"<p>{_esc(t)}</p><p>Abra o app Aposentei! &gt; <b>Meus clientes</b>.</p>")
        return
    key = "client_alerted_at"
    if c.get(key) and _aware(c[key]) > now_utc() - timedelta(minutes=10):
        return
    await db.users.update_one({"user_id": c["user_id"]}, {"$set": {key: now_utc()}})
    if sender == "medico":
        t = f"{(lw or {}).get('name') or 'Seu advogado'} respondeu no chat jurídico."
        await _notify(c["user_id"], "Mensagem do advogado", t, "chat")
        await _push_safe(c["user_id"], "Mensagem do advogado", t, "/juridico")


@api.get("/legal-chat/{key}")
async def legal_chat_get(key: str, user=Depends(get_user)):
    c, lw, role = await _legal_ctx(key, user)
    msgs = await db.legal_messages.find({"user_id": c["user_id"]}, {"_id": 0}).sort("created_at", ASCENDING).to_list(1500)
    if role != "equipe":
        await db.users.update_one({"user_id": c["user_id"]}, {"$set": {"legal_client_seen_at" if role == "paciente" else "legal_lawyer_seen_at": now_utc()}})
    active = await _legal_active(c["user_id"])
    consent = bool(c.get("legal_terms_at"))
    meets = await db.legal_meetings.find({"user_id": c["user_id"], "status": {"$in": ["aguardando_pagamento", "pago", "agendado", "proposta"]}}, {"_id": 0}).sort("created_at", DESCENDING).to_list(10)
    for m in meets:  # horários em UTC com fuso explícito (o app mostra no horário de Brasília)
        if m.get("proposed_slots"):
            m["proposed_slots"] = [_aware(x).isoformat() for x in m["proposed_slots"] if _aware(x) > now_utc()]
    return {"role": role, "active": active, "deadline_at": None, "consent_required": role == "paciente" and not consent, "consent_text": LEGAL_TERMS,
            "doc_requests": [{"req_id": r["req_id"], "doc": r["doc"]} for r in await db.legal_doc_requests.find({"user_id": c["user_id"], "status": "pendente"}, {"_id": 0, "req_id": 1, "doc": 1}).to_list(20)] if role == "paciente" else [],
            "can_send": bool(lw) and active and role in ("paciente", "medico") and (consent or role == "medico"), "awaiting_lawyer": active and not lw,
            "order": {"order_id": c["user_id"], "client_name": c.get("name"), "doctor_name": (lw or {}).get("name"), "status": "ativo" if active else "inativo"},
            "lawyer": {k: (lw or {}).get(k) for k in ("name", "oab", "photo_url")}, "meetings": meets, "meeting_price": await _pro_price("lawyer", lw),
            "messages": [_msg_out(m) for m in msgs]}


@api.post("/legal-chat/{key}/consent")
async def legal_chat_consent(key: str, req: Request, user=Depends(get_user)):
    c, lw, role = await _legal_ctx(key, user)
    if role != "paciente":
        raise HTTPException(status_code=403, detail="so_cliente")
    await db.users.update_one({"user_id": c["user_id"], "legal_terms_at": None}, {"$set": {"legal_terms_at": now_utc(), "legal_terms_text": LEGAL_TERMS, "legal_terms_ip": req.client.host if req.client else None}})
    return {"ok": True}


class LegalDocReqIn(BaseModel):
    doc: str = Field(..., min_length=2, max_length=200)
    text: str = Field(..., min_length=5, max_length=2000)


@api.post("/lawyer/clients/{client_id}/doc-request")
async def lawyer_doc_request(client_id: str, body: LegalDocReqIn, user=Depends(require_lawyer)):
    """Advogado pede um documento: vai a mensagem no chat e o cliente recebe lembrete todo dia até enviar."""
    c, lw, _ = await _legal_ctx(client_id, user)
    if not await _legal_active(c["user_id"]):
        raise HTTPException(status_code=409, detail="plano_inativo")
    m = await _legal_add(c, lw, "medico", lw["name"], body.text)
    await db.legal_doc_requests.update_one({"user_id": c["user_id"], "doc": body.doc, "status": "pendente"},
                                           {"$setOnInsert": {"req_id": f"ldr_{uuid.uuid4().hex[:10]}", "lawyer_id": lw["lawyer_id"], "requested_at": now_utc(), "last_reminded_at": now_utc()}}, upsert=True)
    asyncio.create_task(_legal_after(c, lw, "medico"))
    return _msg_out(m)


def _doc_resumo(a: str) -> str:
    """Da leitura da IA, mostra só o RESUMO (sem TIPO e DICA_FOTO)."""
    a = a.replace("**", "")
    m = re.search(r"RESUMO:\s*(.+?)(?:\n[A-Z_]{3,}:|$)", a, re.S)
    return (m.group(1) if m else a).strip()[:400]


@api.get("/lawyer/clients/{client_id}/summary")
async def lawyer_client_summary(client_id: str, user=Depends(require_lawyer)):
    """Resumo do caso para o advogado ler antes de responder: análise, documentos e pedidos em aberto."""
    c, lw, _ = await _legal_ctx(client_id, user)
    t = await db.triages.find_one({"user_id": c["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)]) or {}
    ai = t.get("ai_result") or {}
    docs = await db.documents.find({"user_id": c["user_id"], "deleted_at": None, "kind": {"$nin": ["audio_juridico", "audio_paciente"]}},
                                   {"_id": 0, "doc_id": 1, "kind": 1, "filename": 1, "analysis": 1, "created_at": 1, "legal_internal": 1}).sort("created_at", DESCENDING).to_list(40)
    reqs = await db.legal_doc_requests.find({"user_id": c["user_id"], "status": "pendente"}, {"_id": 0, "doc": 1}).to_list(20)
    born = c.get("birth_date") or c.get("data_nascimento")
    return {
        "name": c.get("name"), "cpf": c.get("cpf"), "phone": c.get("phone"), "birth_date": born, "city": c.get("city"),
        "benefit": ai.get("benefit_name") or t.get("benefit_name") or t.get("recommended_benefit"), "eligible": t.get("eligible"),
        "explanation": (ai.get("explicacao") or "")[:1200], "next_steps": (ai.get("proximos_passos") or [])[:6],
        "analysis_at": t["created_at"].isoformat() if t.get("created_at") else None,
        "documents": [{"doc_id": d["doc_id"], "filename": d.get("filename"), "kind": KIND_LABEL.get(d.get("kind"), "Documento"), "date": _aware(d["created_at"]).astimezone(TZ).strftime("%d/%m/%Y"),
                       "summary": _doc_resumo(d.get("analysis") or ""), "internal": bool(d.get("legal_internal"))} for d in docs],
        "pending": [r["doc"] for r in reqs],
    }


@api.get("/lawyer/clients/{client_id}/doc-requests")
async def lawyer_doc_requests(client_id: str, user=Depends(require_lawyer)):
    c, lw, _ = await _legal_ctx(client_id, user)
    rows = await db.legal_doc_requests.find({"user_id": c["user_id"]}, {"_id": 0}).sort("requested_at", DESCENDING).to_list(30)
    return [{**r, **{k: r[k].isoformat() for k in ("requested_at", "last_reminded_at", "received_at") if r.get(k)}} for r in rows]


async def _legal_docs_received(user_id: str, filename: str, req_id: str = ""):
    """Cliente mandou documento: encerra o pedido escolhido por ele (ou o único pedido em aberto) e avisa o advogado."""
    q = {"user_id": user_id, "status": "pendente"}
    if req_id:
        q["req_id"] = req_id
    elif await db.legal_doc_requests.count_documents(q) != 1:
        return  # vários pedidos e o cliente não disse qual: nenhum é dado como recebido
    r = await db.legal_doc_requests.update_many(q, {"$set": {"status": "recebido", "received_at": now_utc(), "received_file": filename}})
    if r.modified_count:
        c = await db.users.find_one({"user_id": user_id}, {"_id": 0})
        lw = await db.lawyers.find_one({"lawyer_id": (c or {}).get("responsible_lawyer_id")}, {"_id": 0}) if c else None
        if lw and lw.get("user_id"):
            t = f"{(c.get('name') or 'Cliente').split(' ')[0]} enviou um documento: {filename}."
            await _notify(lw["user_id"], "Documento recebido", t, "chat")
            await _push_safe(lw["user_id"], "Documento recebido", t, f"/lawyer/chat/{user_id}")


async def _legal_doc_reminders_once():
    """Uma vez por dia: lembra o cliente dos documentos que o advogado pediu e ainda não chegaram (até 14 dias)."""
    now = now_utc()
    if not 9 <= now.astimezone(TZ).hour < 20:  # lembretes só entre 9h e 20h (horário de Brasília)
        return
    await db.legal_doc_requests.update_many({"status": "pendente", "requested_at": {"$lt": now - timedelta(days=14)}}, {"$set": {"status": "expirado"}})
    users = await db.legal_doc_requests.distinct("user_id", {"status": "pendente", "last_reminded_at": {"$lt": now - timedelta(days=1)}})
    for uid in users:
        reqs = await db.legal_doc_requests.find({"user_id": uid, "status": "pendente"}, {"_id": 0, "doc": 1}).to_list(20)
        await db.legal_doc_requests.update_many({"user_id": uid, "status": "pendente"}, {"$set": {"last_reminded_at": now}})
        if not reqs or not await _legal_active(uid):
            continue
        docs = ", ".join(r["doc"] for r in reqs)
        t = f"O seu advogado ainda espera: {docs}. Envie pelo chat (foto ou PDF) ou na tela Documentos."
        await _notify(uid, "Documento pendente", t, "documentos")
        await _push_safe(uid, "Documento pendente", t, "/juridico")
        c = await db.users.find_one({"user_id": uid}, {"_id": 0, "email": 1, "name": 1})
        if (c or {}).get("email"):
            with suppress(Exception):
                await send_email(to=c["email"], subject="Documento pendente para o seu advogado — Aposentei!", html=f"<p>Olá, {_esc(c.get('name') or '')}!</p><p>{_esc(t)}</p>")


@api.post("/legal-chat/{key}/messages")
async def legal_chat_send(key: str, body: MedMsgIn, user=Depends(get_user)):
    c, lw, role = await _legal_ctx(key, user)
    if role not in ("paciente", "medico"):
        raise HTTPException(status_code=403, detail="somente_leitura")
    if not await _legal_active(c["user_id"]):
        raise HTTPException(status_code=409, detail="atendimento_encerrado")
    if role == "paciente" and not c.get("legal_terms_at"):
        raise HTTPException(status_code=403, detail="consentimento_pendente")
    if not lw:
        raise HTTPException(status_code=409, detail="sem_advogado")
    m = await _legal_add(c, lw, role, lw.get("name") if role == "medico" else c.get("name"), body.text.strip())
    asyncio.create_task(_legal_after(c, lw, role))
    return _msg_out(m)


@api.post("/legal-chat/{key}/audio")
async def legal_chat_audio(key: str, audio: UploadFile = File(...), user=Depends(get_user)):
    import tempfile
    from emergentintegrations.llm.openai import OpenAISpeechToText
    c, lw, role = await _legal_ctx(key, user)
    if not lw or role not in ("paciente", "medico") or not await _legal_active(c["user_id"]) or (role == "paciente" and not c.get("legal_terms_at")):
        raise HTTPException(status_code=403, detail="nao_permitido")
    data = await audio.read()
    if len(data) < 2000:
        raise HTTPException(status_code=400, detail="audio_too_short")
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="arquivo_grande")
    ext = (audio.filename or "rec.m4a").rsplit(".", 1)[-1].lower() if "." in (audio.filename or "") else "m4a"
    ct = audio.content_type or "audio/mp4"
    tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
    tmp.write(data)
    tmp.close()
    text = ""
    try:
        with open(tmp.name, "rb") as f:
            resp = await OpenAISpeechToText(api_key=EMERGENT_LLM_KEY).transcribe(file=f, model="gpt-4o-mini-transcribe", language="pt", response_format="json")
        text = (getattr(resp, "text", None) or "").strip()
    except Exception as e:
        logger.error("legal audio stt: %s", e)
    finally:
        with suppress(Exception):
            os.unlink(tmp.name)
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{c['user_id']}/{doc_id}.{ext}", data, ct)
    adoc = {"doc_id": doc_id, "user_id": c["user_id"], "kind": "audio_juridico", "filename": f"Áudio do chat jurídico.{ext}", "storage_path": res["path"],
            "size": len(data), "content_type": ct, "created_at": now_utc(), "analysis": text or None, "legal_chat": True}
    await db.documents.insert_one(dict(adoc))
    asyncio.create_task(_drive_save_for(c["user_id"], adoc, data))
    m = await _legal_add(c, lw, role, lw.get("name") if role == "medico" else c.get("name"),
                         f"🎤 Áudio (transcrição automática): {text}" if text else "🎤 Áudio enviado (não foi possível transcrever; ouça o arquivo).",
                         doc_id=doc_id, filename="Ouvir o áudio", content_type=ct)
    asyncio.create_task(_legal_after(c, lw, role))
    return _msg_out(m)


@api.post("/legal-chat/{key}/files/{doc_id}/link")
async def legal_chat_file_link(key: str, doc_id: str, req: Request, user=Depends(get_user)):
    c, lw, role = await _legal_ctx(key, user)
    if not await db.legal_messages.find_one({"user_id": c["user_id"], "doc_id": doc_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="not_found")
    tok = pysecrets.token_urlsafe(24)
    await db.exam_links.insert_one({"token": tok, "doc_id": doc_id, "doctor_user_id": user["user_id"], "expires_at": now_utc() + timedelta(minutes=10)})
    return {"url": f"{_public_base(req)}/api/doctor/exam-file/{tok}"}


@api.post("/legal-chat/{key}/files")
async def legal_chat_file(key: str, file: UploadFile = File(...), kind: str = Form("outros"), req_id: str = Form(""), user=Depends(get_user)):
    """Cliente manda foto ou PDF ao advogado pelo chat. O arquivo também entra em Documentos e na pasta do Drive."""
    c, lw, role = await _legal_ctx(key, user)
    if role != "paciente":
        raise HTTPException(status_code=403, detail="so_cliente")
    if not lw or not await _legal_active(c["user_id"]) or not c.get("legal_terms_at"):
        raise HTTPException(status_code=403, detail="nao_permitido")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="empty_file")
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="arquivo_grande")
    ct = file.content_type or "application/octet-stream"
    if not (ct.startswith("image/") or ct == "application/pdf"):
        raise HTTPException(status_code=400, detail="tipo_invalido")
    kind = kind if kind in KIND_LABEL and kind not in ("foto_paciente", "audio_paciente") else "outros"
    ext = (file.filename or "f").rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else ("pdf" if ct == "application/pdf" else "jpg")
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{c['user_id']}/{doc_id}.{ext}", data, ct)
    doc = {"doc_id": doc_id, "user_id": c["user_id"], "kind": kind, "filename": file.filename or f"Documento.{ext}", "storage_path": res["path"],
           "size": len(data), "content_type": ct, "created_at": now_utc(), "analysis": None, "detected_type": None, "legal_chat": True}
    await db.documents.insert_one(dict(doc))
    asyncio.create_task(_drive_save_document(user, dict(doc), data))
    await _legal_docs_received(c["user_id"], doc["filename"], req_id)  # antes de responder: o próximo envio já não lista este pedido

    async def _bg_analyze():
        with suppress(Exception):
            await analyze_document(doc_id, user)  # leitura do documento pela IA: base para a petição
    asyncio.create_task(_bg_analyze())
    m = await _legal_add(c, lw, "paciente", c.get("name"), "📎 Documento enviado", doc_id=doc_id, filename=doc["filename"], content_type=ct)
    asyncio.create_task(_legal_after(c, lw, "paciente"))
    return _msg_out(m)


@api.post("/legal-chat/{key}/folder-link")
async def legal_folder_link(key: str, req: Request, user=Depends(get_user)):
    """Advogado (ou equipe) abre a pasta com todos os documentos do cliente. Link pessoal de 24 horas."""
    c, lw, role = await _legal_ctx(key, user)
    if role == "paciente":
        raise HTTPException(status_code=403, detail="so_advogado")
    tok = pysecrets.token_urlsafe(32)
    await db.legal_folder_links.insert_one({"token": tok, "client_id": c["user_id"], "by": user["user_id"], "expires_at": now_utc() + timedelta(hours=24), "created_at": now_utc()})
    await db.audit_log.insert_one({"action": "legal_folder_link", "patient_id": c["user_id"], "by": user["user_id"], "created_at": now_utc()})
    return {"url": f"{_public_base(req)}/api/legal-folder/{tok}", "expires_hours": 24}


async def _legal_folder(token: str) -> dict:
    lk = await db.legal_folder_links.find_one({"token": token}, {"_id": 0})
    if not lk or _aware(lk["expires_at"]) < now_utc():
        raise HTTPException(status_code=404, detail="link_expirado")
    return lk


@api.get("/legal-folder/{token}")
async def legal_folder_page(token: str):
    from fastapi.responses import HTMLResponse
    lk = await _legal_folder(token)
    c = await db.users.find_one({"user_id": lk["client_id"]}, {"_id": 0, "name": 1, "drive_folder_link": 1})
    docs = await db.documents.find({"user_id": lk["client_id"], "deleted_at": None, "storage_path": {"$exists": True}},
                                   {"_id": 0, "doc_id": 1, "kind": 1, "filename": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(300)
    rows = "".join(f"<li><a href='/api/legal-folder/{token}/{d['doc_id']}' target='_blank' rel='noopener'>{_esc(d.get('filename') or 'Arquivo')}</a> "
                   f"<small>({_esc(KIND_LABEL.get(d['kind'], 'Documento'))} · {d['created_at'].strftime('%d/%m/%Y')})</small></li>" for d in docs) or "<li>Nenhum documento enviado ainda.</li>"
    html = (f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><meta name='robots' content='noindex'>"
            f"<title>Pasta do cliente</title><style>body{{font-family:system-ui;max-width:720px;margin:24px auto;padding:0 16px;color:#111;line-height:1.5}}li{{margin:14px 0;font-size:18px}}a{{color:#1F5FD6}}</style></head><body>"
            f"<h1>Pasta do cliente — {_esc((c or {}).get('name') or 'Cliente')}</h1><p>Link pessoal e temporário (24 horas).</p>"
            f"<ul>{rows}</ul><p style='font-size:13px;color:#666'>Documentos sob sigilo profissional (Estatuto da Advocacia) e LGPD. Não compartilhe este link. Os acessos são registrados.</p></body></html>")
    return HTMLResponse(html, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


@api.get("/legal-folder/{token}/{doc_id}")
async def legal_folder_file(token: str, doc_id: str):
    from fastapi.responses import Response as _R
    lk = await _legal_folder(token)
    d = await db.documents.find_one({"doc_id": doc_id, "user_id": lk["client_id"], "deleted_at": None}, {"_id": 0, "storage_path": 1, "content_type": 1})
    if not d or not d.get("storage_path"):
        raise HTTPException(status_code=404, detail="not_found")
    await db.audit_log.insert_one({"action": "legal_folder_file", "patient_id": lk["client_id"], "doc_id": doc_id, "by": lk["by"], "created_at": now_utc()})
    data, ct = await run_in_threadpool(_get_object_sync, d["storage_path"])
    return _R(content=data, media_type=d.get("content_type") or ct, headers={"Content-Disposition": "attachment; filename=Peticao.docx" if d.get("content_type") == DOCX_MIME else "inline", "Cache-Control": "no-store"})


LEGAL_PETITION_SYSTEM = PETITION_SYSTEM + (
    " Responda SOMENTE com o texto da petição, pronto para o Word: sem notas, comentários ou explicações para o advogado antes ou depois."
    " Baseie os FATOS e as PROVAS na conversa entre o cliente e o advogado e na leitura dos documentos enviados (recebidos abaixo). "
    "Cite cada documento que comprova um fato (ex.: 'conforme CNIS anexo'). Nunca invente datas, valores, CID ou vínculos que não estejam nas informações; "
    "onde faltar, escreva [preencher]. Ao final, liste em 'Documentos anexos' os documentos usados.")


async def _legal_petition_facts(c: dict) -> str:
    t = await db.triages.find_one({"user_id": c["user_id"]}, {"_id": 0}, sort=[("created_at", DESCENDING)]) or {}
    ai = t.get("ai_result") or {}
    msgs = await db.legal_messages.find({"user_id": c["user_id"], "sender": {"$in": ["paciente", "medico"]}}, {"_id": 0, "sender": 1, "text": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(120)
    docs = await db.documents.find({"user_id": c["user_id"], "deleted_at": None, "legal_internal": {"$ne": True}, "kind": {"$nin": ["audio_juridico", "audio_paciente"]}},
                                   {"_id": 0, "kind": 1, "filename": 1, "analysis": 1, "created_at": 1}).sort("created_at", DESCENDING).to_list(40)
    lines = [f"Nome: {c.get('name') or '[preencher]'}", f"CPF: {c.get('cpf') or '[preencher]'}", f"Endereço: {c.get('address') or '[preencher]'}",
             f"Benefício indicado na análise: {ai.get('benefit_name') or t.get('recommended_benefit') or '[preencher]'}", f"Explicação da análise: {ai.get('explicacao') or '-'}", "",
             "CONVERSA COM O ADVOGADO (mais antiga primeiro):"]
    lines += [f"- {'Cliente' if m['sender'] == 'paciente' else 'Advogado'}: {(m.get('text') or '')[:600]}" for m in reversed(msgs)] or ["- (sem mensagens)"]
    lines += ["", "DOCUMENTOS ENVIADOS E O QUE CADA UM MOSTRA:"]
    for d in docs:
        a = (d.get("analysis") or "").replace("\n", " ")[:700]
        lines.append(f"- {d.get('filename') or 'Arquivo'} ({KIND_LABEL.get(d.get('kind'), 'Documento')}, {d['created_at'].strftime('%d/%m/%Y')}): {a or 'sem leitura automática'}")
    return "\n".join(lines)[:24000]


@api.post("/lawyer/clients/{client_id}/petition-draft")
async def lawyer_petition_draft(client_id: str, user=Depends(require_lawyer)):
    """Rascunho de petição inicial pela IA, com base na conversa e nos documentos do cliente. O advogado revisa e assina."""
    c, lw, _ = await _legal_ctx(client_id, user)
    text = await _llm_send(LEGAL_PETITION_SYSTEM, await _legal_petition_facts(c), doc=True)
    if not text:
        raise HTTPException(status_code=502, detail="ia_indisponivel")
    return {"text": text.replace("**", "").strip()}


class PetitionSaveIn(BaseModel):
    text: str = Field(..., min_length=200, max_length=60000)


@api.post("/lawyer/clients/{client_id}/petition")
async def lawyer_petition_save(client_id: str, body: PetitionSaveIn, req: Request, user=Depends(require_lawyer)):
    """Salva a petição revisada em Word (.docx) na pasta do cliente (só advogado e equipe veem) e no Drive."""
    c, lw, _ = await _legal_ctx(client_id, user)
    stamp = datetime.now(TZ).strftime("%Y-%m-%d %H%M")
    pdf = await run_in_threadpool(_render_docx, "Petição inicial", [ln.strip() for ln in body.text.splitlines()] + ["", f"Revisada por {lw['name']}{' — ' + _oab_txt(lw['oab']) if lw.get('oab') else ''}."])
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    res = await run_in_threadpool(_put_object_sync, f"{APP_NAME}/uploads/{c['user_id']}/{doc_id}.docx", pdf, DOCX_MIME)
    await db.documents.insert_one({"doc_id": doc_id, "user_id": c["user_id"], "kind": "outros", "filename": f"Peticao inicial - {stamp}.docx", "storage_path": res["path"], "size": len(pdf),
                                   "content_type": DOCX_MIME, "created_at": now_utc(), "analysis": None, "generated": True, "legal_internal": True, "by_lawyer": lw["lawyer_id"]})
    drv = await _drive_save(c, f"Peticao inicial - {stamp}.docx", pdf, DOCX_MIME)
    if drv:
        await db.drive_analyses.insert_one({"user_id": c["user_id"], "kind": "peticao", "name": f"Petição inicial (revisada por {lw['name']})", "link": drv.get("link"), "file_id": drv.get("file_id"), "created_at": now_utc()})
    tok = pysecrets.token_urlsafe(24)
    await db.exam_links.insert_one({"token": tok, "doc_id": doc_id, "doctor_user_id": user["user_id"], "expires_at": now_utc() + timedelta(minutes=10)})
    return {"ok": True, "doc_id": doc_id, "url": f"{_public_base(req)}/api/doctor/exam-file/{tok}", "drive": bool(drv)}


class LegalMeetIn(BaseModel):
    method: str = "pix_cartao"  # pix_cartao (à vista) | cartao (parcelado)
    installments: int = 1


async def _legal_meet_options(value: float) -> list:
    """À vista (PIX ou cartão) pelo valor do advogado; cartão em 2x ou 3x com a taxa do parcelamento paga pelo cliente."""
    cfg = await _get_config()
    return _card_options(value, {**cfg, "card_discount_pct": 0, "card_max_installments": 3})


@api.get("/legal-meetings/options")
async def legal_meeting_options(user=Depends(get_user)):
    value = await _pro_price("lawyer", await _legal_lawyer_for(user["user_id"]))
    return {"value": value, "options": await _legal_meet_options(value)}


@api.post("/legal-meetings")
async def legal_meeting_buy(body: LegalMeetIn, user=Depends(get_user)):
    """Cliente do Plano Jurídico paga R$ 150 para poder agendar uma reunião por vídeo com o advogado."""
    if not await _legal_active(user["user_id"]):
        raise HTTPException(status_code=403, detail="sem_plano_juridico")
    if await db.legal_meetings.find_one({"user_id": user["user_id"], "status": {"$in": ["aguardando_pagamento", "pago"]}}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="reuniao_em_aberto")
    lw = await _legal_lawyer_for(user["user_id"])
    if not lw:
        raise HTTPException(status_code=409, detail="sem_advogado")
    n = body.installments if body.method != "pix_cartao" else 1
    price = await _pro_price("lawyer", lw)
    opt = next((o for o in await _legal_meet_options(price) if o["n"] == n), None)
    if not opt:
        raise HTTPException(status_code=400, detail="parcelas_invalidas")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if not u.get("cpf"):
        raise HTTPException(status_code=400, detail="cpf_obrigatorio")
    cust = await _asaas_customer(u)
    due = (datetime.now(TZ).date() + timedelta(days=3)).isoformat()
    desc = f"Aposentei! — Reunião por vídeo com advogado ({(lw or {}).get('name') or 'Plano Jurídico'})"
    if n > 1:
        p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "CREDIT_CARD", "installmentCount": n, "totalValue": opt["total"], "dueDate": due,
                                               "description": f"{desc} — cartão em {n}x de {_brl(opt['installment'])} (taxa do parcelamento incluída)", "externalReference": user["user_id"], **_pro_split(lw)})
    else:
        p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "UNDEFINED", "value": price, "dueDate": due,
                                               "description": desc, "externalReference": user["user_id"], **_pro_split(lw)})
    m = {"meeting_id": f"lmt_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], "lawyer_id": (lw or {}).get("lawyer_id"), "price": price, "direct": bool(_pro_split(lw)),
         "method": body.method, "installments": n, "total_charged": opt["total"], "asaas_payment_id": p["id"], "asaas_installment_id": p.get("installment"), "invoice_url": p.get("invoiceUrl"),
         "status": "aguardando_pagamento", "free": False, "created_at": now_utc()}
    await db.legal_meetings.insert_one(dict(m))
    m.pop("_id", None)
    return m


@api.post("/legal-meetings/{meeting_id}/cancel")
async def legal_meeting_cancel(meeting_id: str, user=Depends(get_user)):
    """Cliente desiste da cobrança em aberto (ex.: trocar 3x por PIX). Só antes do pagamento."""
    m = await db.legal_meetings.find_one_and_update({"meeting_id": meeting_id, "user_id": user["user_id"], "status": "aguardando_pagamento"},
                                                    {"$set": {"status": "cancelado", "cancelled_at": now_utc()}})
    if not m:
        raise HTTPException(status_code=404, detail="not_found")
    with suppress(Exception):
        await _asaas("DELETE", f"/installments/{m['asaas_installment_id']}" if m.get("asaas_installment_id") else f"/payments/{m['asaas_payment_id']}")
    return {"ok": True}


async def _legal_meeting_mark_paid(p: dict):
    q = {"status": "aguardando_pagamento", "$or": [{"asaas_payment_id": p.get("id")}] + ([{"asaas_installment_id": p["installment"]}] if p.get("installment") else [])}
    m = await db.legal_meetings.find_one_and_update(q, {"$set": {"status": "pago", "paid_at": now_utc()}})
    if not m:
        return
    await _notify(m["user_id"], "Reunião paga", "Pagamento confirmado. Agora escolha o dia e o horário da sua reunião por vídeo com o advogado.", "agenda")
    if m.get("lawyer_id"):  # pagamento direto: o valor todo é do advogado (sem percentual da plataforma)
        price = float(m.get("price") or 0)
        await _payout_add(m["lawyer_id"], "reuniao_direta", m["asaas_payment_id"], m["user_id"], price, price,
                          "Reunião por vídeo — paga direto na sua conta Asaas" if m.get("direct") else "Reunião por vídeo — a equipe repassa por PIX")
        if m.get("direct"):
            await db.lawyer_payouts.update_one({"kind": "reuniao_direta", "ref": m["asaas_payment_id"]}, {"$set": {"status": "pago", "paid_at": now_utc()}})


@api.get("/lawyer/clients")
async def lawyer_clients(user=Depends(require_lawyer)):
    lu = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "lawyer_id": 1})
    lid = (lu or {}).get("lawyer_id")
    rows = await db.users.find({"responsible_lawyer_id": lid}, {"_id": 0, "user_id": 1, "name": 1, "legal_lawyer_seen_at": 1, "lawyer_source": 1, "drive_folder_oauth": 1, "drive_folder_service_account": 1, "drive_shared": 1}).to_list(1000)
    lw_email = ((await db.lawyers.find_one({"lawyer_id": lid}, {"_id": 0, "email": 1}) or {}).get("email") or "").lower()
    active_ids = set(await db.adhesions.distinct("user_id", {"user_id": {"$in": [r["user_id"] for r in rows]}, "with_lawyer": True, "rescinded_at": None}))
    active_ids |= {r["user_id"] for r in rows if r.get("lawyer_source") in ("mural", "direto")}  # contratação direta pelo diretório/mural
    out = []
    for r in rows:
        q = {"user_id": r["user_id"], "sender": "paciente"}
        if r.get("legal_lawyer_seen_at"):
            q["created_at"] = {"$gt": r["legal_lawyer_seen_at"]}
        last = await db.legal_messages.find_one({"user_id": r["user_id"]}, {"_id": 0, "created_at": 1}, sort=[("created_at", DESCENDING)])
        out.append({"user_id": r["user_id"], "name": r.get("name"), "active": r["user_id"] in active_ids, "unread": await db.legal_messages.count_documents(q),
                    "last_msg_at": last["created_at"].isoformat() if last else None,
                    "drive_url": (f"https://drive.google.com/drive/folders/{r.get('drive_folder_oauth') or r.get('drive_folder_service_account')}"
                                  if (r.get("drive_folder_oauth") or r.get("drive_folder_service_account")) and lw_email in (r.get("drive_shared") or {}) else None)})
    out.sort(key=lambda x: x["last_msg_at"] or "", reverse=True)
    out.sort(key=lambda x: not x["unread"])  # primeiro quem tem mensagem nova; depois a conversa mais recente
    return out


class LawyerMeetIn(BaseModel):
    slot_start: datetime


@api.post("/lawyer/clients/{client_id}/meeting")
async def lawyer_free_meeting(client_id: str, body: LawyerMeetIn, user=Depends(require_lawyer)):
    """O advogado marca reunião sem custo para o cliente quando achar necessário."""
    c, lw, _ = await _legal_ctx(client_id, user)
    if not await _legal_active(c["user_id"]):
        raise HTTPException(status_code=409, detail="plano_inativo")
    appt = await _create_meeting({**c, "role": "admin"}, body.slot_start, "Reunião com o advogado (sem custo)", None, lw["lawyer_id"], "lawyer")
    await db.legal_meetings.insert_one({"meeting_id": f"lmt_{uuid.uuid4().hex[:10]}", "user_id": c["user_id"], "lawyer_id": lw["lawyer_id"], "price": 0, "free": True,
                                        "status": "agendado", "appointment_id": appt.get("appointment_id"), "created_at": now_utc()})
    await _legal_add(c, lw, "sistema", "Aposentei!", f"{lw['name']} marcou uma reunião por vídeo sem custo para {body.slot_start.astimezone(TZ).strftime('%d/%m às %H:%M')}.")
    await _notify(c["user_id"], "Reunião marcada pelo advogado", f"{lw['name']} marcou uma reunião sem custo. Veja em Minhas reuniões.", "agenda")
    return appt


class LawyerProposeIn(BaseModel):
    slots: List[datetime]


@api.post("/lawyer/clients/{client_id}/meeting-proposal")
async def lawyer_propose_meeting(client_id: str, body: LawyerProposeIn, user=Depends(require_lawyer)):
    """O advogado sugere até 5 horários de reunião gratuita; o cliente escolhe o melhor."""
    c, lw, _ = await _legal_ctx(client_id, user)
    if not await _legal_active(c["user_id"]):
        raise HTTPException(status_code=409, detail="plano_inativo")
    slots = sorted({(x if x.tzinfo else x.replace(tzinfo=timezone.utc)).astimezone(timezone.utc) for x in body.slots})
    if not 1 <= len(slots) <= 5 or slots[0] < now_utc():
        raise HTTPException(status_code=400, detail="horarios_invalidos")
    free = {_aware(datetime.fromisoformat(x["start"].replace("Z", "+00:00"))) for d in await _available_slots(14) for x in d.get("slots", [])}
    if any(x not in free for x in slots):
        raise HTTPException(status_code=409, detail="horario_ocupado")
    await db.legal_meetings.update_many({"user_id": c["user_id"], "status": "proposta"}, {"$set": {"status": "substituida"}})
    mid = f"lmt_{uuid.uuid4().hex[:10]}"
    await db.legal_meetings.insert_one({"meeting_id": mid, "user_id": c["user_id"], "lawyer_id": lw["lawyer_id"], "price": 0, "free": True, "status": "proposta",
                                        "proposed_slots": slots, "created_at": now_utc()})
    when = ", ".join(x.astimezone(TZ).strftime("%d/%m às %H:%M") for x in slots)
    await _legal_add(c, lw, "sistema", "Aposentei!", f"{lw['name']} pediu uma reunião virtual gratuita e sugeriu estes horários: {when}. Escolha o melhor no topo desta tela.")
    t = f"{lw['name']} sugeriu horários para uma reunião gratuita. Abra o app e escolha o melhor."
    await _notify(c["user_id"], "Escolha o horário da reunião", t, "agenda")
    await _push_safe(c["user_id"], "Escolha o horário da reunião", t, "/juridico")
    return {"ok": True, "meeting_id": mid}


class LegalChooseIn(BaseModel):
    slot_start: datetime


@api.post("/legal-meetings/{meeting_id}/choose")
async def legal_meeting_choose(meeting_id: str, body: LegalChooseIn, user=Depends(get_user)):
    """Cliente escolhe um dos horários sugeridos pelo advogado (reunião gratuita)."""
    m = await db.legal_meetings.find_one({"meeting_id": meeting_id, "user_id": user["user_id"], "status": "proposta"}, {"_id": 0})
    if not m:
        raise HTTPException(status_code=404, detail="not_found")
    pick = body.slot_start if body.slot_start.tzinfo else body.slot_start.replace(tzinfo=timezone.utc)
    if not any(abs((_aware(x) - pick).total_seconds()) < 60 for x in m["proposed_slots"]):
        raise HTTPException(status_code=400, detail="horario_nao_sugerido")
    if pick < now_utc() or not await _legal_active(user["user_id"]):
        raise HTTPException(status_code=409, detail="horario_expirado")
    c = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    lw = await db.lawyers.find_one({"lawyer_id": m["lawyer_id"]}, {"_id": 0})
    if not await db.legal_meetings.find_one_and_update({"meeting_id": meeting_id, "status": "proposta"}, {"$set": {"status": "agendando"}}):
        raise HTTPException(status_code=409, detail="ja_escolhido")
    try:
        appt = await _create_meeting({**c, "role": "admin"}, pick, "Reunião com o advogado (sem custo)", None, lw["lawyer_id"], "lawyer")
    except HTTPException:
        await db.legal_meetings.update_one({"meeting_id": meeting_id}, {"$set": {"status": "proposta"}})
        raise
    await db.legal_meetings.update_one({"meeting_id": meeting_id}, {"$set": {"status": "agendado", "appointment_id": appt.get("appointment_id"), "scheduled_at": now_utc()}})
    when = pick.astimezone(TZ).strftime("%d/%m às %H:%M")
    await _legal_add(c, lw, "sistema", "Aposentei!", f"Reunião gratuita marcada para {when}. O link aparece em Minhas reuniões.")
    if lw.get("user_id"):
        t = f"{(c.get('name') or 'Cliente').split(' ')[0]} escolheu {when} para a reunião gratuita."
        await _notify(lw["user_id"], "Reunião marcada pelo cliente", t, "agenda")
        await _push_safe(lw["user_id"], "Reunião marcada pelo cliente", t, f"/lawyer/chat/{c['user_id']}")
    return appt


async def _legal_sla_once():
    """Avisa a equipe quando o cliente do Plano Jurídico espera mais de 1 dia pela resposta do advogado (um aviso por mensagem)."""
    limit = now_utc() - timedelta(days=1)
    rows = [r async for r in db.legal_messages.aggregate([{"$match": {"sender": {"$in": ["paciente", "medico"]}}}, {"$sort": {"created_at": -1}},
                                                         {"$group": {"_id": "$user_id", "sender": {"$first": "$sender"}, "at": {"$first": "$created_at"}, "msg_id": {"$first": "$msg_id"}}}])]
    for r in rows:
        if r["sender"] != "paciente" or _aware(r["at"]) > limit or not await _legal_active(r["_id"]):
            continue
        c = await db.users.find_one_and_update({"user_id": r["_id"], "legal_sla_alerted_for": {"$ne": r["msg_id"]}}, {"$set": {"legal_sla_alerted_for": r["msg_id"]}})
        if not c:
            continue
        who = f"{c.get('name') or 'Cliente'} ({c.get('email') or '-'})"
        lname = c.get("responsible_lawyer_name") or "o advogado"
        _notify_admin_bg("Advogado sem responder há mais de 1 dia", [f"Cliente: {who}", f"Advogado: {lname}", f"Mensagem do cliente em {_aware(r['at']).astimezone(TZ).strftime('%d/%m às %H:%M')}"])
        async for a in db.users.find({"role": "admin"}, {"_id": 0, "user_id": 1}):
            await _notify(a["user_id"], "Advogado sem responder", f"{lname} está há mais de 1 dia sem responder {who}.", "tarefa")
            await _push_safe(a["user_id"], "Advogado sem responder", f"{lname} está há mais de 1 dia sem responder {who}.", f"/admin/legal-chat/{r['_id']}")


@api.get("/lawyer/slots")
async def lawyer_slots(user=Depends(require_lawyer)):
    return await _available_slots()


@api.get("/lawyer/finance")
async def lawyer_finance(user=Depends(require_lawyer)):
    lu = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "lawyer_id": 1})
    lid = (lu or {}).get("lawyer_id")
    rows = await db.lawyer_payouts.find({"lawyer_id": lid}, {"_id": 0}).sort("created_at", DESCENDING).to_list(1000)
    rows += [{**r, "label": "Chamada pela agenda (já abatido o custo do sistema)"} for r in await db.pro_payouts.find({"pro_id": lid}, {"_id": 0}).to_list(1000)]
    names = {u["user_id"]: (u.get("name") or "Cliente").split(" ")[0] async for u in db.users.find({"user_id": {"$in": list({r.get("user_id") for r in rows})}}, {"_id": 0, "user_id": 1, "name": 1})}
    tot = {"recebido": 0.0, "a_receber": 0.0}
    items = []
    for r in rows:
        k = "recebido" if r.get("status") == "pago" else "a_receber"
        tot[k] = round(tot[k] + float(r.get("value") or 0), 2)
        items.append({"id": r.get("payout_id"), "client": names.get(r.get("user_id"), r.get("client_name") or "Cliente"), "label": r.get("label") or r.get("description") or "", "value": float(r.get("value") or 0),
                      "group": k, "date": (r.get("paid_at") or r.get("created_at")).isoformat() if (r.get("paid_at") or r.get("created_at")) else None})
    lw = await db.lawyers.find_one({"lawyer_id": lid}, {"_id": 0, "success_pct": 1, "pix_key": 1, "pix_key_type": 1, "price": 1, "asaas_wallet_id": 1})
    return {"totals": tot, "items": items, "pix_key": (lw or {}).get("pix_key"), "pix_key_type": (lw or {}).get("pix_key_type"),
            "price": await _pro_price("lawyer", lw), "min_price": await _pro_min("lawyer", lw), "asaas_wallet_id": (lw or {}).get("asaas_wallet_id") or ""}


class LawyerAccountIn(BaseModel):
    password: str = Field(min_length=8, max_length=100)


@api.post("/admin/lawyers/{lawyer_id}/account")
async def admin_lawyer_account(lawyer_id: str, body: LawyerAccountIn, admin=Depends(require_admin)):
    """Cria (ou troca a senha do) acesso do advogado: ele entra com o e-mail cadastrado e esta senha."""
    lw = await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 0})
    if not lw:
        raise HTTPException(status_code=404, detail="not_found")
    if not (lw.get("email") or "").strip():
        raise HTTPException(status_code=400, detail="advogado_sem_email")
    lw["email"] = lw["email"].strip().lower()
    if lw.get("user_id"):
        await db.users.update_one({"user_id": lw["user_id"]}, {"$set": {"password_hash": hash_password(body.password)}})
        return {"ok": True, "email": lw["email"], "updated": True}
    if await db.users.find_one({"email": lw["email"]}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="email_em_uso")
    uid = f"user_{uuid.uuid4().hex[:12]}"
    await db.users.insert_one({"user_id": uid, "email": lw["email"], "name": lw["name"], "role": "lawyer", "lawyer_id": lawyer_id, "password_hash": hash_password(body.password),
                               "created_at": now_utc(), "private_app_ack_at": now_utc(), "terms_ack_at": now_utc(), "phone": "00000000000"})
    await db.lawyers.update_one({"lawyer_id": lawyer_id}, {"$set": {"user_id": uid}})
    return {"ok": True, "email": lw["email"], "updated": False}


@api.get("/admin/support-chats")
async def admin_support_chats(admin=Depends(require_admin)):
    rows = [r async for r in db.support_messages.aggregate([{"$sort": {"created_at": -1}}, {"$group": {"_id": "$user_id", "last": {"$first": "$text"}, "at": {"$first": "$created_at"},
                                                                                                     "by": {"$first": "$sender"}, "handoff": {"$max": "$handoff"}}}, {"$sort": {"at": -1}}, {"$limit": 200}])]
    names = {u["user_id"]: u async for u in db.users.find({"user_id": {"$in": [r["_id"] for r in rows]}}, {"_id": 0, "user_id": 1, "name": 1, "email": 1, "phone": 1})}
    return [{"user_id": r["_id"], "name": names.get(r["_id"], {}).get("name"), "email": names.get(r["_id"], {}).get("email"), "last": r["last"], "at": r["at"].isoformat(),
             "waiting": r["by"] == "user" or (bool(r.get("handoff")) and r["by"] == "ai")} for r in rows]


@api.get("/admin/legal-chats")
async def admin_legal_chats(admin=Depends(require_admin)):
    """Equipe vê todas as conversas do chat jurídico (cliente ↔ advogado)."""
    ids = set(await db.adhesions.distinct("user_id", {"with_lawyer": True, "rescinded_at": None})) | set(await db.legal_messages.distinct("user_id"))
    users = {u["user_id"]: u async for u in db.users.find({"user_id": {"$in": list(ids)}}, {"_id": 0, "user_id": 1, "name": 1, "email": 1, "responsible_lawyer_name": 1, "responsible_lawyer_id": 1})}
    last = {r["_id"]: r async for r in db.legal_messages.aggregate([{"$sort": {"created_at": -1}}, {"$group": {"_id": "$user_id", "text": {"$first": "$text"}, "at": {"$first": "$created_at"}, "n": {"$sum": 1}}}])}
    lastp = {r["_id"]: r async for r in db.legal_messages.aggregate([{"$match": {"sender": {"$in": ["paciente", "medico"]}}}, {"$sort": {"created_at": -1}},
                                                                       {"$group": {"_id": "$user_id", "sender": {"$first": "$sender"}, "at": {"$first": "$created_at"}}}])}
    active = set(await db.adhesions.distinct("user_id", {"with_lawyer": True, "rescinded_at": None}))
    out = [{"user_id": i, "name": users.get(i, {}).get("name"), "email": users.get(i, {}).get("email"), "lawyer_name": users.get(i, {}).get("responsible_lawyer_name"),
            "needs_lawyer": i in active and not users.get(i, {}).get("responsible_lawyer_id"), "active": i in active,
            "last": (last.get(i) or {}).get("text"), "at": (last.get(i) or {}).get("at").isoformat() if last.get(i) else None, "count": (last.get(i) or {}).get("n", 0),
            "late": i in active and (lastp.get(i) or {}).get("sender") == "paciente" and _aware(lastp[i]["at"]) < now_utc() - timedelta(days=1)} for i in ids if i in users]
    out.sort(key=lambda r: r["at"] or "", reverse=True)
    out.sort(key=lambda r: not r["needs_lawyer"])
    return out


@api.get("/admin/support-chats/{user_id}")
async def admin_support_chat(user_id: str, admin=Depends(require_admin)):
    return await db.support_messages.find({"user_id": user_id}, {"_id": 0}).sort("created_at", ASCENDING).to_list(500)


@api.post("/admin/support-chats/{user_id}")
async def admin_support_reply(user_id: str, body: SupportIn, admin=Depends(require_admin)):
    m = {"message_id": f"sm_{uuid.uuid4().hex[:12]}", "user_id": user_id, "sender": "team", "sender_name": "Equipe Aposentei!", "text": body.text.strip(), "created_at": now_utc()}
    await db.support_messages.insert_one(dict(m))
    await _notify(user_id, "A equipe respondeu", "A equipe respondeu a sua dúvida sobre os planos. Abra Tirar dúvidas.", "chat")
    asyncio.create_task(_push_safe(user_id, "A equipe respondeu", "A equipe respondeu a sua dúvida sobre os planos.", "/support"))
    m.pop("_id", None)
    return m


# ---------------------------------------------------------------- Nota Fiscal (módulo pronto, desligado)
def _nf_retryable(i: Optional[dict]) -> bool:
    """Pode reenviar: deu erro, ou ficou 'enviando' por mais de 10 min (servidor caiu no meio do envio)."""
    if not i:
        return False
    if i.get("status") == "ERRO_ENVIO":
        return True
    t = i.get("updated_at") or i.get("created_at")
    if t and t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return i.get("status") == "ENVIANDO" and bool(t) and t < now_utc() - timedelta(minutes=10)


async def _nf_issue(payment_id: str, description: str, value: float) -> Optional[dict]:
    """Emite NFS-e pelo Asaas para um pagamento recebido, se ativado nos Ajustes (nf_enabled + código do serviço municipal)."""
    cfg = await _get_config()
    if not cfg.get("nf_enabled") or not cfg.get("nf_service_code") or not _asaas_on() or str(payment_id).startswith("demo_"):
        return None
    # uma nota por pagamento (o Asaas manda CONFIRMED e depois RECEIVED para o mesmo pagamento)
    try:
        await db.invoices.insert_one({"payment_id": payment_id, "invoice_id": None, "status": "ENVIANDO", "value": value, "description": description, "created_at": now_utc()})
    except Exception:
        old = await db.invoices.find_one({"payment_id": payment_id}, {"_id": 0, "status": 1, "created_at": 1, "updated_at": 1})
        if not _nf_retryable(old):
            return None
        await db.invoices.update_one({"payment_id": payment_id}, {"$set": {"status": "ENVIANDO", "error": None, "updated_at": now_utc()}})
    try:
        inv = await _asaas("POST", "/invoices", {"payment": payment_id, "serviceDescription": description, "observations": "Aposentei! — licença de uso de software",
                                                 "value": value, "deductions": 0, "effectiveDate": datetime.now(TZ).date().isoformat(),
                                                 "municipalServiceCode": cfg["nf_service_code"], "municipalServiceName": cfg.get("nf_service_name") or description,
                                                 "taxes": {"retainIss": False, "iss": float(cfg.get("nf_iss_pct") or 0), "cofins": 0, "csll": 0, "inss": 0, "ir": 0, "pis": 0}})
        await db.invoices.update_one({"payment_id": payment_id}, {"$set": {"invoice_id": inv.get("id"), "status": inv.get("status") or "SCHEDULED", "updated_at": now_utc()}})
        return inv
    except Exception as e:
        msg = getattr(e, "detail", None) or str(e)
        logger.error("nf issue %s failed: %s", payment_id, msg)
        await db.invoices.update_one({"payment_id": payment_id}, {"$set": {"status": "ERRO_ENVIO", "error": str(msg)[:200], "updated_at": now_utc()}})
        return None


@api.get("/admin/invoices")
async def admin_invoices(admin=Depends(require_admin)):
    return await db.invoices.find({}, {"_id": 0}).sort("created_at", DESCENDING).to_list(100)


@api.post("/admin/invoices/{payment_id}/retry")
async def admin_invoice_retry(payment_id: str, admin=Depends(require_admin)):
    i = await db.invoices.find_one({"payment_id": payment_id}, {"_id": 0})
    if not i:
        raise HTTPException(status_code=404, detail="not_found")
    if not _nf_retryable(i):
        raise HTTPException(status_code=409, detail="nota_ja_enviada")
    await _nf_issue(payment_id, i.get("description") or "Serviço Aposentei!", float(i.get("value") or 0))
    return await db.invoices.find_one({"payment_id": payment_id}, {"_id": 0})


# ---------------------------------------------------------------- Conta de demonstração (revisores da App Store / Google Play)
async def _seed_demo():
    email = (os.environ.get("DEMO_EMAIL") or "").strip().lower()
    password = os.environ.get("DEMO_PASSWORD") or ""
    if not email or not password:
        return
    now = now_utc()
    await db.users.update_one({"email": email}, {
        "$set": {"password_hash": hash_password(password), "role": "user", "is_demo": True, "phone": "11999990000"},
        "$unset": {"deletion_requested_at": ""},
        "$setOnInsert": {"user_id": "user_demo_revisao", "email": email, "name": "Cliente Demonstração", "picture": None, "provider": "email", "source": "demo",
                         "cpf": "52998224725", "whatsapp": "11999990000", "cep": "01310100", "logradouro": "Avenida Paulista", "numero": "1000",
                         "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "SP", "nascimento": "10/03/1965", "estado_civil": "casado(a)",
                         "profissao": "Motorista", "nacionalidade": "brasileira", "sexo": "M",
                         "endereco": "Avenida Paulista, 1000, Bela Vista, São Paulo/SP, CEP 01310-100",
                         "private_app_ack_at": now, "terms_ack_at": now, "terms_ack_version": "2026-06", "created_at": now}}, upsert=True)
    uid = (await db.users.find_one({"email": email}, {"_id": 0, "user_id": 1}))["user_id"]
    if not await db.triages.find_one({"user_id": uid}, {"_id": 1}):
        await db.triages.insert_one({"triage_id": "tri_demo_revisao", "user_id": uid, "answers": {}, "recommended_benefit": "auxilio_doenca", "created_at": now,
                                     "qa": [{"q": "Você está doente ou se machucou e por isso não consegue trabalhar agora?", "a": "Sim"},
                                            {"q": "Você tem laudo médico?", "a": "Sim"}, {"q": "Você trabalhou com carteira assinada no último ano?", "a": "Sim"}],
                                     "ai_explanation": "Pelas respostas, você pode ter direito ao auxílio por incapacidade temporária.",
                                     "ai_result": {"elegivel": True, "benefit_name": BENEFIT_INFO["auxilio_doenca"],
                                                   "explicacao": "Pelas respostas, você pode ter direito ao auxílio por incapacidade temporária (antigo auxílio-doença)."}})
    if not await db.cases.find_one({"user_id": uid}, {"_id": 1}):
        await db.cases.insert_one({"user_id": uid, "protocolo": "000000000 (demonstração)", "status": "em_analise", "updated_at": now, "updates": [
            {"status": "protocolado", "label": CASE_STATUS["protocolado"], "text": "Pedido de demonstração feito no Meu INSS.", "at": now - timedelta(days=5), "by": "demo"},
            {"status": "em_analise", "label": CASE_STATUS["em_analise"], "text": "", "at": now - timedelta(days=2), "by": "demo"}]})
    if not await db.notifications.find_one({"user_id": uid}, {"_id": 1}):
        await db.notifications.insert_one({"notification_id": "ntf_demo_revisao", "user_id": uid, "title": "Bem-vindo à conta de demonstração",
                                           "body": "Esta conta tem dados de exemplo para conhecer o app. Nenhum pedido real é feito no INSS.", "kind": "info", "read": False, "created_at": now})


# ---------------------------------------------------------------- Dossiê v6: diretório de profissionais, mural de contato, valores e pagamento direto
class ProSettingsIn(BaseModel):
    price: float = Field(ge=0, le=100_000)
    asaas_wallet_id: str = Field(default="", max_length=60)
    fee_mode: Optional[str] = Field(default=None, pattern=r"^(adiantado|resultado)$")  # advogado: cobra adiantado ou só no resultado
    fee_value: Optional[float] = Field(default=None, ge=0, le=1_000_000)  # R$ (adiantado) ou % dos atrasados (resultado)


async def _pro_of(user: dict) -> tuple:
    """(tipo, coleção, registro) do advogado ou médico logado."""
    kind = user.get("role")
    if kind not in ("lawyer", "doctor"):
        raise HTTPException(status_code=403, detail="profissional_apenas")
    coll = db.lawyers if kind == "lawyer" else db.doctors
    rid = user.get(f"{kind}_id") or ((await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, f"{kind}_id": 1})) or {}).get(f"{kind}_id")
    rec = await coll.find_one({f"{kind}_id": rid}, {"_id": 0}) if rid else None
    if not rec:
        raise HTTPException(status_code=404, detail="profissional_nao_encontrado")
    return kind, coll, rec


@api.put("/pro/settings")
async def pro_settings(body: ProSettingsIn, user=Depends(get_user)):
    """O próprio profissional define o valor (não pode ficar abaixo do mínimo) e a carteira Asaas que recebe direto do cliente."""
    kind, coll, rec = await _pro_of(user)
    mn = await _pro_min(kind, rec)
    if body.price < mn:
        raise HTTPException(status_code=400, detail=f"valor_minimo_{int(mn)}")
    w = body.asaas_wallet_id.strip()
    if w and not re.fullmatch(r"[0-9a-fA-F-]{20,60}", w):
        raise HTTPException(status_code=400, detail="carteira_invalida")
    upd = {"price": round(body.price, 2), "asaas_wallet_id": w}
    if kind == "lawyer" and body.fee_mode:
        if not body.fee_value or (body.fee_mode == "resultado" and body.fee_value > 100):
            raise HTTPException(status_code=400, detail="honorarios_invalidos")
        upd |= {"fee_mode": body.fee_mode, "fee_value": round(body.fee_value, 2)}
    await coll.update_one({f"{kind}_id": rec[f"{kind}_id"]}, {"$set": upd})
    return {"ok": True, **upd}


@api.get("/pro/fee-suggestion")
async def pro_fee_suggestion(user=Depends(get_user)):
    """Honorários sugeridos: só o próprio advogado vê (nunca vão ao diretório nem ao mural do cliente)."""
    kind, _, rec = await _pro_of(user)
    if kind != "lawyer":
        raise HTTPException(status_code=403, detail="advogado_apenas")
    cfg = await _get_config()
    return {"adiantado": float(cfg.get("fee_suggest_adiantado") or 3000), "resultado_pct": float(cfg.get("fee_suggest_resultado_pct") or 30),
            "nota": "Referência interna (tabelas de honorários da OAB costumam indicar 20% a 30% do proveito econômico em causas previdenciárias). Você define o seu valor; o cliente vê só o que você preencher.",
            "fee_mode": rec.get("fee_mode"), "fee_value": rec.get("fee_value")}


def _wa_url(phone: Optional[str], text: str = "") -> Optional[str]:
    """Link de WhatsApp (o número não é exibido na tela, só o botão)."""
    d = re.sub(r"\D", "", phone or "")
    if len(d) < 10:
        return None
    d = d if d.startswith("55") and len(d) >= 12 else "55" + d
    return f"https://wa.me/{d}" + (f"?text={quote(text)}" if text else "")


def _dir_lawyer(l: dict, price: float) -> dict:
    return {"kind": "lawyer", "id": l["lawyer_id"], "name": l.get("name"), "title": l.get("oab"), "specialty": l.get("specialty"), "bio": l.get("bio") or "",
            "photo_url": l.get("photo_url"), "price": price, "fee_mode": l.get("fee_mode"), "fee_value": l.get("fee_value")}


@api.get("/directory")
async def directory(user=Depends(get_user)):
    """Diretório: todos os advogados e médicos aprovados pela equipe (com acesso ativo). O cliente escolhe e contrata direto."""
    cfg = await _get_config()
    lawyers = [_dir_lawyer(l, await _pro_price("lawyer", l)) async for l in db.lawyers.find({"user_id": {"$exists": True, "$ne": None}, "active": {"$ne": False}, "approved": {"$ne": False}}, {"_id": 0}).sort("name", ASCENDING)]
    ok_users = {u["user_id"] async for u in db.users.find({"role": "doctor", "telemed_term_at": {"$ne": None}}, {"_id": 0, "user_id": 1})}
    doctors = [{"kind": "doctor", "id": d["doctor_id"], "name": d.get("name"), "title": f"CRM {d.get('crm') or ''}".strip(), "specialty": d.get("specialty"),
                "bio": " · ".join(x for x in (d.get("clinic"), d.get("city")) if x), "photo_url": d.get("photo_url"), "price": await _pro_price("doctor", d)}
               async for d in db.doctors.find({"active": True, "approved": {"$ne": False}}, {"_id": 0}).sort("name", ASCENDING) if d.get("user_id") in ok_users]
    posts = await db.mural_posts.find({"user_id": user["user_id"], "status": {"$in": ["aberto", "aceito"]}}, {"_id": 0}).sort("created_at", DESCENDING).to_list(20)
    return {"lawyers": lawyers, "doctors": doctors, "system_whatsapp_url": _wa_url(cfg.get("system_phone") or cfg.get("support_phone"), "Olá! Vim pelo app Aposentei!."),
            "min_price": {"lawyer": float(cfg.get("min_price_lawyer") or 150), "doctor": float(cfg.get("min_price_doctor") or 250)},
            "posts": [{**p, **{k: p[k].isoformat() for k in ("created_at", "accepted_at") if p.get(k)}} for p in posts]}


class MuralIn(BaseModel):
    area: str = Field(pattern=r"^(juridico|medico)$")
    text: str = Field(min_length=10, max_length=1000)
    pro_id: Optional[str] = None  # contato direto com um profissional do diretório
    uf: str = Field(min_length=2, max_length=2)
    optin_contato: bool = False  # checkbox de opt-in para o profissional (e o chatbot interno da equipe) entrar em contato


@api.post("/mural")
async def mural_post(body: MuralIn, user=Depends(get_user)):
    """Cliente publica no mural o que precisa (ou pede contato a um profissional do diretório). O profissional aceita e o contato é liberado."""
    if not await db.consents.find_one({"user_id": user["user_id"], "kind": "usuario_profissional", "version": PRO_TERMS_VERSION}, {"_id": 1}):
        raise HTTPException(status_code=428, detail="consentimento_obrigatorio")
    if not body.optin_contato:
        raise HTTPException(status_code=400, detail="optin_obrigatorio")
    if await db.mural_posts.find_one({"user_id": user["user_id"], "area": body.area, "status": "aberto"}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="pedido_em_aberto")
    target = None
    if body.pro_id:
        coll = db.lawyers if body.area == "juridico" else db.doctors
        q = {"lawyer_id": body.pro_id, "user_id": {"$exists": True, "$ne": None}, "active": {"$ne": False}, "approved": {"$ne": False}} if body.area == "juridico" else {"doctor_id": body.pro_id, "active": True, "approved": {"$ne": False}, "user_id": {"$exists": True, "$ne": None}}
        target = await coll.find_one(q, {"_id": 0})
        if not target:
            raise HTTPException(status_code=404, detail="profissional_nao_encontrado")
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "name": 1, "cidade": 1, "uf": 1})
    p = {"post_id": f"mp_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], "area": body.area, "text": " ".join(body.text.split()),
         "client_first": ((u or {}).get("name") or "Cliente").split(" ")[0], "city": " / ".join(x for x in ((u or {}).get("cidade"), (u or {}).get("uf")) if x),
         "target_id": body.pro_id, "target_name": (target or {}).get("name"), "status": "aberto", "uf": body.uf.upper(), "optin_contato_admin": True,
         "status_chatbot": "PENDENTE_CONTATO", "created_at": now_utc()}
    await db.mural_posts.insert_one(dict(p))
    if target and target.get("user_id"):
        msg = f"{p['client_first']} pediu contato com você no Aposentei!. Abra o mural para aceitar."
        await _notify(target["user_id"], "Novo pedido de contato", msg, "chat")
        await _push_safe(target["user_id"], "Novo pedido de contato", msg, "/lawyer" if body.area == "juridico" else "/doctor")
    return {**p, "created_at": p["created_at"].isoformat()}


@api.post("/mural/{post_id}/cancel")
async def mural_cancel(post_id: str, user=Depends(get_user)):
    r = await db.mural_posts.update_one({"post_id": post_id, "user_id": user["user_id"], "status": "aberto"}, {"$set": {"status": "cancelado", "cancelled_at": now_utc()}})
    if not r.modified_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


@api.get("/pro/status")
async def pro_status(user=Depends(get_user)):
    kind, _, rec = await _pro_of(user)
    return {"kind": kind, "em_analise": rec.get("approved") is False and not rec.get("rejected_at"), "recusado": bool(rec.get("rejected_at"))}


@api.get("/pro/mural")
async def pro_mural(user=Depends(get_user)):
    """Mural do profissional: pedidos abertos da sua área (sem dados de contato até aceitar) e os que ele aceitou."""
    kind, _, rec = await _pro_of(user)
    if rec.get("approved") is False:
        return []  # cadastro em análise pela equipe
    area, pid = ("juridico" if kind == "lawyer" else "medico"), rec[f"{kind}_id"]
    q = {"area": area, "$or": [{"status": "aberto", "target_id": {"$in": [None, pid]}}, {"status": "aceito", "pro_id": pid}]}
    rows = await db.mural_posts.find(q, {"_id": 0}).sort("created_at", DESCENDING).to_list(100)
    out = []
    for r in rows:
        uid = r.pop("user_id", None)
        if r["status"] == "aceito":  # contato liberado só para quem aceitou
            u = await db.users.find_one({"user_id": uid}, {"_id": 0, "name": 1, "phone": 1, "whatsapp": 1, "email": 1}) or {}
            r["contact"] = {"name": u.get("name"), "whatsapp_url": _wa_url(u.get("whatsapp") or u.get("phone"), f"Olá, {(u.get('name') or '').split(' ')[0]}! Aqui é {rec.get('name')}, vi o seu pedido no Aposentei!."), "email": u.get("email")}
        out.append({**r, **{k: r[k].isoformat() for k in ("created_at", "accepted_at") if r.get(k)}})
    return out


@api.post("/pro/mural/{post_id}/accept")
async def pro_mural_accept(post_id: str, user=Depends(get_user)):
    kind, _, rec = await _pro_of(user)
    if rec.get("approved") is False:
        raise HTTPException(status_code=403, detail="cadastro_em_analise")
    area, pid = ("juridico" if kind == "lawyer" else "medico"), rec[f"{kind}_id"]
    if kind == "lawyer":
        pre = await db.mural_posts.find_one({"post_id": post_id}, {"_id": 0, "user_id": 1})
        cu = await db.users.find_one({"user_id": (pre or {}).get("user_id")}, {"_id": 0, "responsible_lawyer_id": 1}) if pre else None
        if cu and cu.get("responsible_lawyer_id") not in (None, pid):
            raise HTTPException(status_code=409, detail="cliente_ja_tem_advogado")
    p = await db.mural_posts.find_one_and_update({"post_id": post_id, "area": area, "status": "aberto", "target_id": {"$in": [None, pid]}},
                                                 {"$set": {"status": "aceito", "pro_id": pid, "pro_name": rec.get("name"), "pro_fee_mode": rec.get("fee_mode"), "pro_fee_value": rec.get("fee_value"), "accepted_at": now_utc()}})
    if not p:
        raise HTTPException(status_code=409, detail="pedido_indisponivel")
    if kind == "lawyer":
        r = await db.users.update_one({"user_id": p["user_id"], "responsible_lawyer_id": None},
                                      {"$set": {"responsible_lawyer_id": pid, "responsible_lawyer_name": rec.get("name"), "responsible_since": now_utc(), "lawyer_source": "mural"}})
        if r.modified_count:
            await _legal_assigned(p["user_id"], rec)
        else:
            await _notify(p["user_id"], "Advogado aceitou o contato", f"{rec.get('name')} aceitou o seu pedido. Fale com ele(a) em Falar com o meu advogado.", "chat")
    else:
        t = f"{rec.get('name')} aceitou o seu pedido. Abra Consulta médica para pagar a consulta direto ao médico e escolher o horário."
        await _notify(p["user_id"], "Médico aceitou o contato", t, "laudo")
        await _push_safe(p["user_id"], "Médico aceitou o contato", t, "/laudo")
    return {"ok": True}


@api.post("/admin/plans/close-all")
async def admin_close_plans(admin=Depends(require_admin)):
    """Encerra todos os planos pagos à plataforma: cancela as parcelas futuras (e no Asaas) e avisa o cliente. Sem % sobre atrasados."""
    closed = cancelled = 0
    async for a in db.adhesions.find({"rescinded_at": None, "closed_at": None}, {"_id": 0, "adhesion_id": 1, "user_id": 1}):
        await db.adhesions.update_one({"adhesion_id": a["adhesion_id"]}, {"$set": {"closed_at": now_utc(), "closed_by": admin["email"]}})
        closed += 1
        b = await db.billings.find_one({"user_id": a["user_id"]}, {"_id": 0, "payments": 1}) or {}
        for p in b.get("payments", []):
            if p.get("status") not in ("PENDING", "OVERDUE"):
                continue
            if _asaas_on() and not str(p["asaas_payment_id"]).startswith("demo_"):
                with suppress(Exception):
                    await _asaas("DELETE", f"/payments/{p['asaas_payment_id']}")
            await db.billings.update_one({"user_id": a["user_id"], "payments.asaas_payment_id": p["asaas_payment_id"]}, {"$set": {"payments.$.status": "CANCELADA", "payments.$.cancelled_reason": "plano_encerrado"}})
            cancelled += 1
        await _notify(a["user_id"], "Seu plano foi encerrado", "A Aposentei! não vende mais planos nem cobra percentual dos atrasados. As parcelas futuras foram canceladas. "
                      "Você continua usando o app, e pode contratar advogado ou médico direto pelo diretório de profissionais.", "billing")
    await db.audit_log.insert_one({"action": "plans.close_all", "by": admin["user_id"], "closed": closed, "cancelled": cancelled, "at": now_utc()})
    return {"closed": closed, "cancelled_payments": cancelled}


class ProSignupIn(BaseModel):
    kind: str = Field(pattern=r"^(lawyer|doctor)$")
    name: str = Field(min_length=5, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=100)
    phone: str
    registro: str = Field(min_length=3, max_length=30)  # OAB ou CRM
    uf: str = Field(min_length=2, max_length=2)
    specialty: str = Field(default="", max_length=200)
    city: str = Field(default="", max_length=80)
    bio: str = Field(default="", max_length=600)
    accept_terms: bool = False


@api.post("/auth/signup-pro", response_model=AuthOut)
async def signup_pro(body: ProSignupIn, req: Request):
    """Cadastro do advogado ou médico: entra no sistema na hora, mas só aparece no diretório e no mural depois da aprovação da equipe."""
    if not body.accept_terms:
        raise HTTPException(status_code=400, detail="aceite_termos_obrigatorio")
    phone = _clean_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="telefone_invalido")
    email = body.email.lower()
    if await db.users.find_one({"email": email}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="email_already_exists")
    ip = (req.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (req.client.host if req.client else None)
    uf, reg = body.uf.upper(), body.registro.strip()
    uid, at = f"user_{uuid.uuid4().hex[:12]}", now_utc()
    rid = f"{'lw' if body.kind == 'lawyer' else 'dr'}_{uuid.uuid4().hex[:10]}"
    common = {"name": " ".join(body.name.split()), "email": email, "user_id": uid, "phone": phone, "city": body.city.strip(), "specialty": body.specialty.strip(),
              "bio": body.bio.strip(), "approved": False, "signup_self": True, "created_at": at, "pro_terms_version": PRO_TERMS_VERSION, "pro_terms_at": at, "pro_terms_ip": ip}
    if body.kind == "lawyer":
        await db.lawyers.insert_one({**common, "lawyer_id": rid, "oab": f"OAB/{uf} {reg}", "rating": 5.0, "reviews_count": 0, "price_consultation": 0.0, "active": True,
                                     "photo_url": "https://images.unsplash.com/photo-1589829545856-d10d557cf95f?w=400"})
    else:
        await db.doctors.insert_one({**common, "doctor_id": rid, "crm": f"CRM/{uf} {reg}", "active": True, "clinic": "", "address": ""})
    await db.users.insert_one({"user_id": uid, "email": email, "name": common["name"], "phone": phone, "whatsapp": phone, "role": body.kind, f"{body.kind}_id": rid,
                               "provider": "email", "password_hash": hash_password(body.password), "created_at": at, "private_app_ack_at": at, "terms_ack_at": at,
                               "terms_accepted_at": at, "terms_version": TERMS_VERSION, "terms_ip": ip})
    await db.consents.insert_one({"user_id": uid, "kind": f"{body.kind}_app", "version": PRO_TERMS_VERSION, "text_hash": _hashlib.sha256(PRO_TERMS[body.kind].encode()).hexdigest(), "ip": ip, "at": at})
    if body.kind == "doctor":
        asyncio.create_task(_verify_crm(rid))
    _notify_admin_bg("Novo cadastro de profissional para aprovar", [f"{'Advogado' if body.kind == 'lawyer' else 'Médico'}: {common['name']} ({email})", f"Registro: {reg} / {uf}", "Aprove no painel: aba Créditos > Profissionais para aprovar."])
    async for a in db.users.find({"role": "admin"}, {"_id": 0, "user_id": 1}):
        await _notify(a["user_id"], "Profissional para aprovar", f"{common['name']} se cadastrou como {'advogado' if body.kind == 'lawyer' else 'médico'}.", "tarefa")
    u = await db.users.find_one({"user_id": uid}, {"_id": 0, "password_hash": 0})
    return {"session_token": make_jwt(uid), "user": UserOut(**u)}


@api.get("/admin/pros/pending")
async def admin_pros_pending(admin=Depends(require_admin)):
    out = []
    for kind, coll in (("lawyer", db.lawyers), ("doctor", db.doctors)):
        async for r in coll.find({"approved": False, "rejected_at": None}, {"_id": 0}).sort("created_at", DESCENDING):
            out.append({"kind": kind, "id": r[f"{kind}_id"], "name": r.get("name"), "email": r.get("email"), "phone": r.get("phone"), "registro": r.get("oab") or r.get("crm"),
                        "specialty": r.get("specialty"), "city": r.get("city"), "crm_check": r.get("crm_check"), "created_at": r["created_at"].isoformat() if r.get("created_at") else None})
    return out


@api.post("/admin/pros/{kind}/{rid}/{action}")
async def admin_pro_decide(kind: str, rid: str, action: str, admin=Depends(require_admin)):
    coll = {"lawyer": db.lawyers, "doctor": db.doctors}.get(kind)
    if coll is None or action not in ("aprovar", "recusar"):
        raise HTTPException(status_code=400, detail="invalido")
    r = await coll.find_one_and_update({f"{kind}_id": rid, "approved": False, "rejected_at": None},
                                       {"$set": {"approved": action == "aprovar", "active": action == "aprovar", "reviewed_by": admin["email"], "reviewed_at": now_utc(),
                                                 **({"rejected_at": now_utc()} if action == "recusar" else {})}})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    t = ("Seu cadastro foi aprovado. Aceite o termo de telemedicina no seu portal para aparecer no diretório e no mural." if kind == "doctor" else
         "Seu cadastro foi conferido pela equipe. Você já aparece no diretório e no mural como profissional cadastrado.") if action == "aprovar" else "Seu cadastro não foi aprovado. Fale com a equipe pelo suporte do app."
    await _notify(r["user_id"], "Cadastro analisado", t, "info")
    return {"ok": True}


CONSENT_PHOTO_PROMPT = ('Esta é uma foto de identificação (selfie) para assinatura eletrônica. Responda SÓ JSON: {"ok":true|false,"motivo":"..."}. '
                        'ok=true só se houver UM rosto humano real, de frente, nítido, bem iluminado, sem óculos escuros e sem cobrir o rosto. Em motivo, diga em 1 frase simples o que melhorar.')


@api.get("/consent/pro")
async def consent_status(user=Depends(get_user)):
    c = await db.consents.find_one({"user_id": user["user_id"], "kind": "usuario_profissional", "version": PRO_TERMS_VERSION}, {"_id": 0, "at": 1})
    return {"accepted": bool(c), "text": CONSENT_TEXT, "version": PRO_TERMS_VERSION}


@api.get("/me/pros-status")
async def me_pros_status(user=Depends(get_user)):
    """Para os balões de chamada: o cliente já contratou advogado? E médico?"""
    has_doctor = bool(await db.laudo_orders.find_one({"user_id": user["user_id"], "status": {"$nin": ["aguardando_pagamento", "cancelado", "expirado"]}}, {"_id": 1}))
    return {"has_lawyer": await _legal_active(user["user_id"]), "has_doctor": has_doctor}


class ConsentProIn(BaseModel):
    accepted: bool


@api.post("/consent/pro")
async def consent_accept(body: ConsentProIn, req: Request, user=Depends(get_user)):
    """Consentimento usuário–profissional: aceite eletrônico com data, hora e IP (sem foto; a foto fica só para procuração e contrato)."""
    if not body.accepted:
        raise HTTPException(status_code=400, detail="aceite_obrigatorio")
    await db.consents.update_one({"user_id": user["user_id"], "kind": "usuario_profissional", "version": PRO_TERMS_VERSION},
                                 {"$set": {"text_hash": _hashlib.sha256(CONSENT_TEXT.encode()).hexdigest(), "ip": _trusted_ip(req), "at": now_utc(),
                                           "user_agent": (req.headers.get("user-agent") or "")[:200]}}, upsert=True)
    return {"accepted": True}


SELFIE_TIPOS = (None, "procuracao", "contrato_honorarios")  # só procuração e contrato pedem a foto do rosto


@api.post("/procuracoes/{proc_id}/selfie")
async def procuracao_selfie(proc_id: str, req: Request, photo: UploadFile = File(...), user=Depends(get_user)):
    """Antes de assinar a procuração ou o contrato, o cliente tira uma foto do rosto; a IA confere a qualidade. Data, hora e IP ficam registrados."""
    p = await _proc_owned(proc_id, user)
    if p["user_id"] != user["user_id"] or p["status"] != "aguardando_assinatura":
        raise HTTPException(status_code=409, detail="indisponivel")
    data = await photo.read()
    if not data or len(data) > 12_000_000:
        raise HTTPException(status_code=400, detail="foto_invalida")
    ct = photo.content_type or "image/jpeg"
    try:
        chk = _parse_json(await _analyze_image_ai(data, ct, CONSENT_PHOTO_PROMPT))
    except Exception:
        raise HTTPException(status_code=502, detail="ia_indisponivel")
    if not chk.get("ok"):
        raise HTTPException(status_code=422, detail=str(chk.get("motivo") or "Tire outra foto, de frente e com boa luz.")[:200])
    path = f"{APP_NAME}/procuracoes/{user['user_id']}/{proc_id}_selfie.jpg"
    try:
        await run_in_threadpool(_put_object_sync, path, data, ct)
    except Exception:
        raise HTTPException(status_code=503, detail="armazenamento_indisponivel")
    await db.procuracoes.update_one({"proc_id": proc_id}, {"$set": {"selfie_path": path, "selfie_at": now_utc(), "selfie_ip": _trusted_ip(req), "selfie_check": chk}})
    return {"ok": True}


# ---------------- Motor de UCs (dossiê v6 §Matemático) + agenda privada B2B do profissional ----------------
UC_W = {"c": 0.30, "t": 0.25, "u": 0.25, "d": 0.20}  # pesos: complexidade, tempo, utilização, tratamento de dados
UC_BANDS = {"CONSULTA": (0.20, 0.35, 0.03, 0.08), "COMPLETO": (0.40, 0.70, 0.08, 0.15)}  # faixa efetiva e desconto final δ (mín–máx)


def _uc_calc(modalidade: str, b_ref: float, c: float, t: float, u: float, d: float, volume: float = 0) -> dict:
    """UC_bruto = B_ref × Σ wᵢ·fᵢ (cada fator projetado na faixa da modalidade); UC_final = clamp(UC_bruto × (1 − δ), L_min, L_max).
    δ cresce com o volume de UCs já acumuladas pelo profissional. Fórmula interna: não é exibida ao usuário."""
    lo, hi, dlo, dhi = UC_BANDS[modalidade]
    top = hi / (1 - dlo)  # topo antes do desconto, para que a faixa efetiva alcance o teto
    f = lambda x: lo + (top - lo) * max(0.0, min(1.0, x))
    idx = UC_W["c"] * f(c) + UC_W["t"] * f(t) + UC_W["u"] * f(u) + UC_W["d"] * f(d)
    bruto = b_ref * idx
    delta = dlo + (dhi - dlo) * max(0.0, min(1.0, volume / 5000))
    final = max(b_ref * lo, min(b_ref * hi, bruto * (1 - delta)))
    return {"modalidade": modalidade, "b_ref": round(b_ref, 2), "uc_bruto": round(bruto, 2), "desconto_final_aplicado": round(bruto - bruto * (1 - delta), 2),
            "delta_pct": round(delta * 100, 1), "uc_liquido": round(final, 2), "faixa_efetiva_pct": round(final / b_ref * 100, 1) if b_ref else 0}


async def _uc_volume(kind: str, pid: str) -> float:
    rows = await db.ledger_uc.aggregate([{"$match": {"titular_id": pid, "tipo_conta": "B2B"}}, {"$group": {"_id": None, "v": {"$sum": "$uc_liquido"}}}]).to_list(1)
    return float(rows[0]["v"]) if rows else 0.0


class ProSessionIn(BaseModel):
    client_name: str = Field(min_length=3, max_length=120)
    cpf: str = Field(min_length=11, max_length=18)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=20)
    slot_start: datetime
    duration_min: int = Field(default=60, ge=15, le=240)
    value: Optional[float] = Field(default=None, ge=5, le=100_000)
    billing: str = Field(default="PIX", pattern=r"^(PIX|BOLETO)$")
    complexo: bool = False  # caso com CNIS/PPP ou muitos documentos


def _session_out(r: dict, base: str) -> dict:
    r = {k: v for k, v in r.items() if k not in ("_id", "client_cpf")}
    paid = r.get("status") == "pago"
    r["link_sessao_privada"] = f"{base}/api/sessao/{r['token']}" if paid else None
    r.pop("token", None) if not paid else None
    for k in ("slot_start", "created_at", "paid_at"):
        if isinstance(r.get(k), datetime):
            r[k] = r[k].isoformat()
    return r


@api.post("/pro/sessions")
async def pro_session_create(body: ProSessionIn, req: Request, user=Depends(get_user)):
    """O profissional agenda a chamada de vídeo (inclusive de clientes de fora da plataforma) já com os dados do cliente.
    O app emite boleto ou PIX; o link único da sessão só é liberado quando o pagamento é identificado.
    O saldo de UCs é abatido no próprio pagamento (split fixo) e o residual vai ao profissional."""
    kind, _, rec = await _pro_of(user)
    if rec.get("approved") is False:
        raise HTTPException(status_code=403, detail="cadastro_em_analise")
    cpf = re.sub(r"\D", "", body.cpf)
    if len(cpf) not in (11, 14):
        raise HTTPException(status_code=400, detail="cpf_invalido")
    if body.slot_start <= now_utc():
        raise HTTPException(status_code=400, detail="horario_passado")
    pid = rec[f"{kind}_id"]
    value = round(body.value or await _pro_price(kind, rec), 2)
    if value < await _pro_min(kind, rec):
        raise HTTPException(status_code=400, detail="abaixo_do_piso")
    uc = _uc_calc("CONSULTA", value, 0.8 if body.complexo else 0.2, body.duration_min / 120, 0.5 if body.complexo else 0.2, 0.7 if body.complexo else 0.1,
                  await _uc_volume(kind, pid))
    token = pysecrets.token_urlsafe(18)
    sid = f"pss_{uuid.uuid4().hex[:10]}"
    cust = await _asaas_customer({"name": body.client_name.strip(), "cpf": cpf, "email": str(body.email).lower(), "phone": re.sub(r"\D", "", body.phone), "user_id": sid})
    due = (datetime.now(TZ).date() + timedelta(days=2)).isoformat()
    desc = f"Chamada de vídeo com {rec.get('name')} em {body.slot_start.astimezone(TZ).strftime('%d/%m/%Y %H:%M')} (pagamento direto ao profissional)"
    pay = {"customer": cust, "billingType": body.billing, "value": value, "dueDate": due, "description": desc, "externalReference": sid, **_pro_split(rec, value, uc["uc_liquido"])}
    try:
        p = await _asaas("POST", "/payments", pay)
    except HTTPException:
        if body.billing != "PIX":
            raise
        p = await _asaas("POST", "/payments", {**pay, "billingType": "UNDEFINED"})  # conta sem chave PIX: a página de pagamento oferece as opções disponíveis
    pix = None
    if body.billing == "PIX":
        with suppress(Exception):
            pix = (await _asaas("GET", f"/payments/{p['id']}/pixQrCode")).get("payload")
    doc = {"session_id": sid, "pro_kind": kind, "pro_id": pid, "pro_user_id": user["user_id"], "pro_name": rec.get("name"), "client_name": body.client_name.strip(),
           "client_cpf": cpf, "client_email": str(body.email).lower(), "client_phone": re.sub(r"\D", "", body.phone), "slot_start": body.slot_start,
           "duration_min": body.duration_min, "value": value, "billing": body.billing, "asaas_payment_id": p["id"], "invoice_url": p.get("invoiceUrl"),
           "bank_slip_url": p.get("bankSlipUrl"), "pix_payload": pix, "direct": bool(_pro_split(rec)), "uc": uc, "token": token,
           "status": "aguardando_pagamento", "created_at": now_utc()}
    await db.pro_sessions.insert_one(dict(doc))
    base = PUBLIC_BASE["url"] or _public_base(req)
    with suppress(Exception):
        await send_email(to=doc["client_email"], subject=f"Pagamento da chamada de vídeo com {rec.get('name')}",
                         html=f"<p>Olá, {_esc(doc['client_name'].split(' ')[0])}!</p><p>{_esc(rec.get('name') or '')} agendou uma chamada de vídeo com você para "
                              f"<b>{body.slot_start.astimezone(TZ).strftime('%d/%m/%Y às %H:%M')}</b>, no valor de <b>{_brl(value)}</b>.</p>"
                              f"<p><a href='{_esc(p.get('invoiceUrl') or '')}'>Pagar por {'PIX' if body.billing == 'PIX' else 'boleto'}</a></p>"
                              "<p>Assim que o pagamento for identificado, você recebe por e-mail e no celular o link único da chamada, e lembretes 3 dias, 24 horas e 1 hora antes.</p>"
                              "<p style='color:#666;font-size:12px'>O Aposentei! é apenas o software usado pelo profissional. A contratação é direta entre você e o profissional.</p>")
    return _session_out(doc, base)


@api.get("/pro/sessions")
async def pro_sessions_list(req: Request, user=Depends(get_user)):
    kind, _, rec = await _pro_of(user)
    base = PUBLIC_BASE["url"] or _public_base(req)
    rows = await db.pro_sessions.find({"pro_id": rec[f"{kind}_id"]}, {"_id": 0}).sort("slot_start", DESCENDING).to_list(200)
    return [_session_out(r, base) for r in rows]


@api.post("/pro/sessions/{sid}/cancel")
async def pro_session_cancel(sid: str, user=Depends(get_user)):
    kind, _, rec = await _pro_of(user)
    r = await db.pro_sessions.find_one_and_update({"session_id": sid, "pro_id": rec[f"{kind}_id"], "status": "aguardando_pagamento"}, {"$set": {"status": "cancelado", "cancelled_at": now_utc()}})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    with suppress(Exception):
        await _asaas("DELETE", f"/payments/{r['asaas_payment_id']}")
    return {"ok": True}


async def _pro_session_mark_paid(p: dict):
    s = await db.pro_sessions.find_one_and_update({"asaas_payment_id": p.get("id"), "status": "aguardando_pagamento"}, {"$set": {"status": "pago", "paid_at": now_utc()}})
    if not s:
        return
    uc, base = s["uc"], PUBLIC_BASE["url"] or os.environ.get("PUBLIC_URL", "")
    residual = round(s["value"] - uc["uc_liquido"], 2)
    await db.ledger_uc.insert_one({"id": str(uuid.uuid4()), "titular_id": s["pro_id"], "tipo_conta": "B2B", "sessao_id": s["session_id"], "modalidade": "CONSULTA",
                                   "uc_bruto": uc["uc_bruto"], "desconto_final_aplicado": uc["desconto_final_aplicado"], "uc_liquido": uc["uc_liquido"],
                                   "status_liquidacao": "COMPENSADO_SPLIT" if s.get("direct") else "QUITADO", "asaas_payment_id": s["asaas_payment_id"],
                                   "valor_atendimento": s["value"], "residual_profissional": residual, "criado_em": now_utc()})
    if not s.get("direct"):  # sem carteira Asaas: o valor entrou na conta do app; a equipe repassa o residual já abatido
        await db.pro_payouts.insert_one({"payout_id": f"ppo_{uuid.uuid4().hex[:10]}", "pro_kind": s["pro_kind"], "pro_id": s["pro_id"], "pro_name": s.get("pro_name"),
                                         "session_id": s["session_id"], "client_name": s["client_name"], "base_value": s["value"], "uc_abatido": uc["uc_liquido"],
                                         "value": residual, "status": "a_pagar", "created_at": now_utc()})
        _notify_admin_bg("Repasse a profissional (sem carteira Asaas)", [f"{s.get('pro_name')}: {_brl(residual)} (atendimento {_brl(s['value'])} − UCs {_brl(uc['uc_liquido'])})"])
    link = f"{base}/api/sessao/{s['token']}"
    when = s["slot_start"].astimezone(TZ).strftime("%d/%m/%Y às %H:%M")
    with suppress(Exception):
        await send_email(to=s["client_email"], subject=f"Pagamento confirmado — link da chamada com {s.get('pro_name')}",
                         html=f"<p>Pagamento confirmado. A sua chamada de vídeo com {_esc(s.get('pro_name') or '')} é em <b>{when}</b>.</p><p><a href='{_esc(link)}'>Entrar na chamada</a></p>")
    await _phone_send(s.get("client_phone"), f"Pagamento confirmado. A sua chamada com {s.get('pro_name')} é em {when}. Link: {link}", f"pss:{s['session_id']}:pago",
                      await (db.lawyers if s["pro_kind"] == "lawyer" else db.doctors).find_one({f"{s['pro_kind']}_id": s["pro_id"]}, {"_id": 0}))
    await _notify(s["pro_user_id"], "Chamada paga", f"{s['client_name']} pagou a chamada de {when}. O link já está liberado na sua agenda.", "agenda")


@api.get("/sessao/{token}")
async def private_session_page(token: str):
    """Link único da sessão privada (mesmo link no painel do profissional e no e-mail do cliente). Só abre a sala após o pagamento."""
    s = await db.pro_sessions.find_one({"token": token}, {"_id": 0})
    if not s:
        raise HTTPException(status_code=404, detail="not_found")
    when = s["slot_start"].astimezone(TZ).strftime("%d/%m/%Y às %H:%M")
    if s.get("status") != "pago":
        body = f"<h1>Aguardando pagamento</h1><p>A chamada com {_esc(s.get('pro_name') or '')} em {when} é liberada assim que o pagamento for identificado.</p>"
    else:
        room = f"https://meet.jit.si/Aposentei-{_hashlib.sha256(token.encode()).hexdigest()[:20]}"
        body = (f"<h1>Chamada de vídeo</h1><p>Com {_esc(s.get('pro_name') or '')} — {when} ({s.get('duration_min')} min).</p>"
                f"<p><a class='btn' href='{room}'>Entrar na chamada</a></p>")
    return _page("Sessão privada — Aposentei!", f"<div class='w'>{body}<p style='color:#666;font-size:13px'>Ambiente privado do profissional. O Aposentei! é apenas o software.</p></div>")


@api.get("/pro/ledger")
async def pro_ledger(user=Depends(get_user)):
    """Mural Financeiro Ledger do parceiro: UCs por atendimento, residual e repasses."""
    kind, _, rec = await _pro_of(user)
    pid = rec[f"{kind}_id"]
    rows = await db.ledger_uc.find({"titular_id": pid}, {"_id": 0}).sort("criado_em", DESCENDING).to_list(300)
    pays = await db.pro_payouts.find({"pro_id": pid}, {"_id": 0}).sort("created_at", DESCENDING).to_list(300)
    for r in rows + pays:
        for k in ("criado_em", "created_at", "paid_at"):
            if isinstance(r.get(k), datetime):
                r[k] = r[k].isoformat()
    return {"entries": rows, "payouts": pays, "totais": {"atendimentos": round(sum(r.get("valor_atendimento") or 0 for r in rows), 2),
            "uc": round(sum(r["uc_liquido"] for r in rows), 2), "residual": round(sum(r.get("residual_profissional") or 0 for r in rows), 2),
            "a_repassar": round(sum(p["value"] for p in pays if p["status"] == "a_pagar"), 2)}}


# ---------------- Procuração advogado ↔ cliente (gerada pelo app, assinada pelo cliente no gov.br) ----------------
PROC_POWERS = ("poderes da cláusula ad judicia et extra, para o foro em geral, em qualquer juízo, instância ou tribunal, e perante o Instituto Nacional do Seguro Social "
               "e demais órgãos públicos, para requerer, acompanhar, recorrer, juntar e retirar documentos, prestar declarações, receber intimações, transigir, desistir, "
               "firmar compromissos, substabelecer com ou sem reservas e praticar todos os atos necessários ao fiel cumprimento deste mandato, "
               "exceto receber e dar quitação de valores, salvo poder expresso.")


def _procuracao_pdf(c: dict, lw: dict, logo: Optional[bytes]) -> bytes:
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
    buf = BytesIO()
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=11.5, leading=17, alignment=4)
    st = []
    if logo:
        with suppress(Exception):
            st += [RLImage(BytesIO(logo), width=110, height=55, kind="proportional"), Spacer(1, 8)]
    st += [Paragraph("<b>PROCURAÇÃO</b>", ParagraphStyle("h", parent=ss["Title"], fontSize=16)), Spacer(1, 10),
           Paragraph(f"<b>OUTORGANTE:</b> {_esc(c.get('name') or '')}, CPF {_esc(c.get('cpf') or '')}"
                     + (f", residente em {_esc(c.get('endereco') or '')}" if c.get("endereco") else "") + ".", body), Spacer(1, 6),
           Paragraph(f"<b>OUTORGADO(A):</b> {_esc(lw.get('name') or '')}, advogado(a) inscrito(a) na {_esc(lw.get('oab') or 'OAB')}"
                     + (f", e-mail {_esc(lw.get('email'))}" if lw.get("email") else "") + ".", body), Spacer(1, 6),
           Paragraph(f"<b>PODERES:</b> Pelo presente instrumento, o(a) OUTORGANTE nomeia e constitui o(a) OUTORGADO(A) seu(sua) procurador(a), a quem confere {PROC_POWERS}", body),
           Spacer(1, 6),
           Paragraph("<b>FINALIDADE:</b> defesa dos interesses do(a) OUTORGANTE em matéria previdenciária e assistencial, na via administrativa e judicial.", body), Spacer(1, 10),
           Paragraph(f"{datetime.now(TZ).strftime('%d/%m/%Y')}.", body), Spacer(1, 30),
           Paragraph("Assinatura eletrônica do(a) OUTORGANTE pelo gov.br (assinatura avançada — Lei 14.063/2020, art. 4º, II).", body), Spacer(1, 14),
           Paragraph("<font size=8 color='#666'>Documento gerado pelo software Aposentei! a pedido do(a) advogado(a). A relação é direta entre o(a) outorgante e o(a) advogado(a); "
                     "a plataforma não é parte deste mandato.</font>", body)]
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=50, rightMargin=50, topMargin=40, bottomMargin=40).build(st)
    return buf.getvalue()


def _check_govbr_signature(data: bytes, cpf: str = "") -> dict:
    """Confere se o PDF tem assinatura digital íntegra emitida pela AC do gov.br (ou ICP-Brasil)."""
    from io import BytesIO
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext
    r = PdfFileReader(BytesIO(data), strict=False)
    if not r.embedded_signatures:
        return {"ok": False, "motivo": "sem_assinatura"}
    sig = r.embedded_signatures[-1]
    st = validate_pdf_signature(sig, ValidationContext(allow_fetching=False))
    cert = sig.signer_cert
    issuer = cert.issuer.human_friendly if cert else ""
    subj = cert.subject.human_friendly if cert else ""
    if cpf and cpf not in re.sub(r"\D", "", subj):  # certificado gov.br/ICP-Brasil traz o CPF do titular no nome
        return {"ok": False, "motivo": "assinante_diferente", "intacta": bool(st.intact and st.valid), "assinante": subj[:200]}
    gov = bool(re.search(r"gov-?br|ICP-Brasil|AC Final do Governo Federal", issuer, re.I))
    return {"ok": bool(st.intact and st.valid and gov), "intacta": bool(st.intact and st.valid), "govbr": gov, "emissor": issuer[:200], "assinante": subj[:200],
            "assinada_em": (st.signer_reported_dt.isoformat() if st.signer_reported_dt else None)}


@api.post("/lawyer/logo")
async def lawyer_logo(file: UploadFile = File(...), user=Depends(require_lawyer)):
    data = await file.read()
    if not data or len(data) > 3_000_000 or not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="logo_invalida")
    kind, coll, rec = await _pro_of(user)
    path = f"{APP_NAME}/lawyer_logos/{rec['lawyer_id']}/{uuid.uuid4().hex[:8]}"
    await run_in_threadpool(_put_object_sync, path, data, file.content_type)
    await coll.update_one({"lawyer_id": rec["lawyer_id"]}, {"$set": {"logo_path": path}})
    return {"ok": True}


@api.post("/lawyer/clients/{client_id}/procuracao")
async def procuracao_create(client_id: str, user=Depends(require_lawyer)):
    c, lw, _ = await _legal_ctx(client_id, user)
    if not c.get("cpf"):
        raise HTTPException(status_code=400, detail="cliente_sem_cpf")
    logo = None
    if lw.get("logo_path"):
        with suppress(Exception):
            logo = (await run_in_threadpool(_get_object_sync, lw["logo_path"]))[0]
    pdf = _procuracao_pdf(c, lw, logo)
    pid = f"prc_{uuid.uuid4().hex[:10]}"
    path = f"{APP_NAME}/procuracoes/{c['user_id']}/{pid}.pdf"
    await run_in_threadpool(_put_object_sync, path, pdf, "application/pdf")
    await db.procuracoes.update_many({"user_id": c["user_id"], "lawyer_id": lw["lawyer_id"], "status": "aguardando_assinatura", "tipo": {"$in": [None, "procuracao"]}}, {"$set": {"status": "substituida"}})
    await db.procuracoes.insert_one({"proc_id": pid, "user_id": c["user_id"], "lawyer_id": lw["lawyer_id"], "lawyer_name": lw.get("name"), "path": path,
                                     "sha256": _hashlib.sha256(pdf).hexdigest(), "status": "aguardando_assinatura", "created_at": now_utc()})
    asyncio.create_task(_drive_save_proc({"proc_id": pid, "user_id": c["user_id"], "lawyer_name": lw.get("name")}, pdf, False))
    await _notify(c["user_id"], "Procuração para assinar", f"{lw.get('name')} enviou a procuração. Abra Meu advogado para baixar e assinar pelo gov.br.", "chat")
    return {"proc_id": pid, "status": "aguardando_assinatura"}


async def _proc_owned(proc_id: str, user: dict) -> dict:
    p = await db.procuracoes.find_one({"proc_id": proc_id}, {"_id": 0})
    if not p:
        raise HTTPException(status_code=404, detail="not_found")
    if user.get("role") == "lawyer":
        lu = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "lawyer_id": 1})
        if (lu or {}).get("lawyer_id") != p["lawyer_id"]:
            raise HTTPException(status_code=404, detail="not_found")
    elif user.get("role") != "admin" and p["user_id"] != user["user_id"]:
        raise HTTPException(status_code=404, detail="not_found")
    return p


@api.get("/procuracoes")
async def procuracoes_list(client_id: Optional[str] = None, user=Depends(get_user)):
    if user.get("role") == "lawyer":
        lu = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "lawyer_id": 1})
        q = {"lawyer_id": (lu or {}).get("lawyer_id"), "user_id": client_id}
    else:
        q = {"user_id": user["user_id"]}
    rows = await db.procuracoes.find({**q, "status": {"$ne": "substituida"}}, {"_id": 0, "path": 0, "signed_path": 0, "selfie_path": 0, "selfie_check": 0, "selfie_ip": 0}).sort("created_at", DESCENDING).to_list(20)
    for r in rows:
        r["selfie_needed"] = r.get("tipo") in SELFIE_TIPOS
        for k in ("created_at", "signed_at", "selfie_at"):
            if isinstance(r.get(k), datetime):
                r[k] = r[k].isoformat()
    return rows


@api.get("/procuracoes/{proc_id}/pdf")
async def procuracao_pdf(proc_id: str, signed: int = 0, user=Depends(get_user)):
    p = await _proc_owned(proc_id, user)
    data, _ = await run_in_threadpool(_get_object_sync, p["signed_path"] if signed and p.get("signed_path") else p["path"])
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="procuracao{"-assinada" if signed else ""}.pdf"'})


@api.post("/procuracoes/{proc_id}/assinada")
async def procuracao_signed(proc_id: str, file: UploadFile = File(...), user=Depends(get_user)):
    """O cliente envia o PDF assinado no assinador gov.br; o app confere a assinatura digital antes de aceitar."""
    p = await _proc_owned(proc_id, user)
    if p["user_id"] != user["user_id"]:
        raise HTTPException(status_code=403, detail="so_o_cliente")
    if p.get("tipo") in SELFIE_TIPOS and not p.get("selfie_path"):
        raise HTTPException(status_code=409, detail="selfie_obrigatoria")
    data = await file.read()
    if not data.startswith(b"%PDF") or len(data) > 15_000_000:
        raise HTTPException(status_code=400, detail="pdf_invalido")
    try:
        chk = await run_in_threadpool(_check_govbr_signature, data, re.sub(r"\D", "", user.get("cpf") or ""))
    except Exception as e:
        logger.warning("procuracao signature check: %s", e)
        chk = {"ok": False, "motivo": "nao_foi_possivel_ler"}
    if not chk.get("ok"):
        raise HTTPException(status_code=422, detail=chk.get("motivo") or ("assinatura_nao_govbr" if chk.get("intacta") else "assinatura_invalida"))
    path = f"{APP_NAME}/procuracoes/{p['user_id']}/{proc_id}-assinada.pdf"
    await run_in_threadpool(_put_object_sync, path, data, "application/pdf")
    await db.procuracoes.update_one({"proc_id": proc_id}, {"$set": {"status": "assinada", "signed_path": path, "signed_at": now_utc(), "signature": chk}})
    asyncio.create_task(_drive_save_proc(p, data, True))
    lu = await db.users.find_one({"lawyer_id": p["lawyer_id"]}, {"_id": 0, "user_id": 1})
    if lu:
        await _notify(lu["user_id"], "Procuração assinada", f"{user.get('name') or 'O cliente'} assinou a procuração pelo gov.br.", "chat")
    return {"ok": True, "signature": chk}


# ---------------- Pedido automatizado no Meu INSS (serviço opcional, dossiê v7) ----------------
PROTOCOLO_TERMS_VERSION = "2026-11-v7"
PROTOCOLO_CONSENT_TEXT = (
    "Contrato o serviço opcional de PEDIDO AUTOMATIZADO no Meu INSS, executado pelo software do Aposentei!, sem análise jurídica e sem parecer sobre o meu direito. "
    "Sei que o pedido pode ser feito pela automação (IA) ou, quando ela não conseguir concluir, pela equipe de suporte técnico, com os mesmos dados que eu informei. "
    "Autorizo o uso da minha senha do Meu INSS para isso. Ela fica criptografada (AES-256-GCM) e guardada só até a concessão do benefício e o pagamento de todos os boletos "
    "deste serviço; depois é apagada definitivamente, e eu me comprometo a trocá-la. Posso pedir a exclusão a qualquer momento em Excluir Meus Dados. "
    "Declaro ciência e anuência com a contratação eletrônica: este aceite, com data, hora e IP, vale como assinatura, e este instrumento constitui título executivo extrajudicial "
    "(CPC, art. 784, III e § 4º), podendo gerar execução em caso de inadimplemento.")
if not os.environ.get("PROTOCOL_VAULT_KEY"):
    raise RuntimeError("PROTOCOL_VAULT_KEY ausente: o cofre do pedido automatizado não pode usar chave padrão")
_PROT_KEY = base64.b64decode(os.environ["PROTOCOL_VAULT_KEY"])


class ProtocoloIn(BaseModel):
    modo: str = Field(pattern=r"^(pre|pos)$")  # pre: R$ 1.500 agora (até 10x); pos: R$ 2.000 após a concessão (10x)
    method: str = Field(default="BOLETO", pattern=r"^(BOLETO|CREDIT_CARD)$")
    installments: int = Field(default=1, ge=1, le=10)
    gov_login: str = Field(min_length=11, max_length=14)
    gov_password: str = Field(min_length=1, max_length=200)
    consent: bool


async def _prot_options(cfg: dict) -> dict:
    pre = float(cfg.get("price_protocolo_pre") or 1500)
    pos = float(cfg.get("price_protocolo_pos") or 2000)
    return {"pre": {"value": pre, "options": _card_options(pre, {**cfg, "card_discount_pct": 0, "card_max_installments": 10})},
            "pos": {"value": pos, "installments": 10, "installment": round(pos / 10, 2)}, "consent_text": PROTOCOLO_CONSENT_TEXT}


@api.get("/protocolo")
async def protocolo_get(user=Depends(get_user)):
    s = await db.protocolo_service.find_one({"user_id": user["user_id"], "status": {"$nin": ["cancelado", "encerrado"]}}, {"_id": 0, "vault": 0})
    for k in ("created_at", "paid_at", "granted_at"):
        if s and isinstance(s.get(k), datetime):
            s[k] = s[k].isoformat()
    return {"service": s, **(await _prot_options(await _get_config()))}


@api.post("/protocolo")
async def protocolo_hire(body: ProtocoloIn, req: Request, user=Depends(get_user)):
    if not body.consent:
        raise HTTPException(status_code=400, detail="consentimento_obrigatorio")
    if await db.protocolo_service.find_one({"user_id": user["user_id"], "status": {"$nin": ["cancelado", "encerrado"]}}, {"_id": 1}):
        raise HTTPException(status_code=409, detail="servico_em_andamento")
    if not _asaas_on():
        raise HTTPException(status_code=400, detail="pagamento_indisponivel")
    cfg = await _get_config()
    opts = await _prot_options(cfg)
    u = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    cpf = re.sub(r"\D", "", body.gov_login)
    if not u.get("cpf"):
        if len(cpf) != 11:
            raise HTTPException(status_code=400, detail="cpf_obrigatorio")
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"cpf": cpf}})
        u["cpf"] = cpf
    nonce = pysecrets.token_bytes(12)
    vault = {"login": body.gov_login.strip(), "nonce": nonce, "ct": _AESGCM(_PROT_KEY).encrypt(nonce, body.gov_password.encode(), user["user_id"].encode())}
    ip = (req.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (req.client.host if req.client else None)
    sid = f"prt_{uuid.uuid4().hex[:10]}"
    doc = {"service_id": sid, "user_id": user["user_id"], "modo": body.modo, "method": body.method, "created_at": now_utc(), "vault": vault,
           "consent": {"version": PROTOCOLO_TERMS_VERSION, "text_hash": _hashlib.sha256(PROTOCOLO_CONSENT_TEXT.encode()).hexdigest(), "ip": ip, "at": now_utc()},
           "executor": "ia"}  # se a automação não concluir, vira "equipe" internamente (o cliente é avisado de forma geral no termo)
    if body.modo == "pre":
        opt = next((o for o in opts["pre"]["options"] if o["n"] == body.installments), None)
        if not opt:
            raise HTTPException(status_code=400, detail="parcelas_invalidas")
        cust = await _asaas_customer(u)
        due = (datetime.now(TZ).date() + timedelta(days=3)).isoformat()
        pay = {"customer": cust, "billingType": body.method, "dueDate": due, "externalReference": user["user_id"],
               "description": f"Aposentei! — Pedido automatizado no Meu INSS ({body.installments}x, juros do parcelamento por conta do cliente)"}
        pay |= {"installmentCount": body.installments, "totalValue": opt["total"]} if body.installments > 1 else {"value": opt["total"]}
        p = await _asaas("POST", "/payments", pay)
        doc |= {"value": opts["pre"]["value"], "total": opt["total"], "installments": body.installments, "asaas_payment_id": p["id"],
                "asaas_installment_id": p.get("installment"), "invoice_url": p.get("invoiceUrl"), "status": "aguardando_pagamento"}
    else:
        doc |= {"value": opts["pos"]["value"], "total": opts["pos"]["value"], "installments": 10, "status": "em_execucao"}
    await db.protocolo_service.insert_one(dict(doc))
    if body.modo == "pos":
        _notify_admin_bg("Pedido automatizado no Meu INSS (pagamento após a concessão)", [f"Cliente: {u.get('name')} ({u.get('email')})", "Execução: automação; se não concluir, equipe."])
    doc.pop("vault", None); doc.pop("_id", None)
    for k in ("created_at",):
        doc[k] = doc[k].isoformat()
    doc["consent"]["at"] = doc["consent"]["at"].isoformat()
    return doc


async def _protocolo_on_paid(p: dict):
    q = {"status": "aguardando_pagamento", "$or": [{"asaas_payment_id": p.get("id")}] + ([{"asaas_installment_id": p["installment"]}] if p.get("installment") else [])}
    s = await db.protocolo_service.find_one_and_update(q, {"$set": {"status": "em_execucao", "paid_at": now_utc()}})
    if s:
        await _notify(s["user_id"], "Pedido automatizado iniciado", "Pagamento confirmado. O seu pedido no Meu INSS está sendo feito de forma automatizada. Avisamos aqui no app.", "billing")
        _notify_admin_bg("Pedido automatizado no Meu INSS — pago", [f"Serviço {s['service_id']}: execução pela automação; se não concluir, equipe."])
    await _protocolo_maybe_purge(p)


async def _protocolo_maybe_purge(p: Optional[dict] = None, user_id: Optional[str] = None):
    """Apaga a senha quando o benefício foi concedido E todos os boletos do serviço estão pagos."""
    q = {"vault": {"$ne": None}, "granted_at": {"$ne": None}}
    if user_id:
        q["user_id"] = user_id
    async for s in db.protocolo_service.find(q, {"_id": 0}):
        pays = (await _asaas("GET", "/payments", params={"installment": s["asaas_installment_id"]})).get("data", []) if s.get("asaas_installment_id") else \
               ([await _asaas("GET", f"/payments/{s['asaas_payment_id']}")] if s.get("asaas_payment_id") else [])
        if pays and all(x.get("status") in PAID_STATUSES for x in pays):
            await db.protocolo_service.update_one({"service_id": s["service_id"]}, {"$set": {"vault": None, "vault_purged_at": now_utc(), "status": "encerrado"}})
            t = "O seu benefício foi concedido e o serviço está quitado. Apagamos a sua senha do Meu INSS do nosso sistema. Por segurança, troque a sua senha agora."
            await _notify(s["user_id"], "Troque a sua senha do Meu INSS", t, "documentos")


@api.post("/admin/protocolo/{user_id}/concedido")
async def admin_protocolo_granted(user_id: str, admin=Depends(require_admin)):
    """Equipe registra a concessão: no modo 'após a concessão' gera na hora os 10 boletos; depois a senha é apagada quando tudo estiver pago."""
    if not await _protocolo_grant(user_id):
        raise HTTPException(status_code=404, detail="not_found")
    await db.cases.update_one({"user_id": user_id}, {"$set": {"status": "deferido", "updated_at": now_utc()}}, upsert=True)
    return {"ok": True}


async def _protocolo_grant(user_id: str) -> bool:
    s = await db.protocolo_service.find_one({"user_id": user_id, "status": {"$nin": ["cancelado", "encerrado"]}}, {"_id": 0})
    if not s:
        return False
    upd = {"granted_at": now_utc()}
    if s["modo"] == "pos" and not s.get("asaas_payment_id"):
        u = await db.users.find_one({"user_id": user_id}, {"_id": 0})
        cust = await _asaas_customer(u)
        p = await _asaas("POST", "/payments", {"customer": cust, "billingType": "BOLETO", "installmentCount": 10, "totalValue": s["total"],
                                               "dueDate": (datetime.now(TZ).date() + timedelta(days=10)).isoformat(), "externalReference": user_id,
                                               "description": "Aposentei! — Pedido automatizado no Meu INSS (após a concessão) — 10 parcelas"})
        upd |= {"asaas_payment_id": p["id"], "asaas_installment_id": p.get("installment"), "invoice_url": p.get("invoiceUrl")}
        await _notify(user_id, "Benefício concedido — boletos disponíveis", f"As 10 parcelas de {_brl(s['total'] / 10)} do pedido automatizado estão disponíveis. A primeira vence em 10 dias.", "billing")
        if u.get("email"):
            with suppress(Exception):
                await send_email(to=u["email"], subject="Benefício concedido — seus boletos", html=f"<p>Parabéns! As 10 parcelas de <b>{_brl(s['total'] / 10)}</b> do pedido automatizado já estão disponíveis.</p><p><a href='{_esc(p.get('invoiceUrl') or '')}'>Ver a 1ª parcela</a></p>")
    await db.protocolo_service.update_one({"service_id": s["service_id"]}, {"$set": upd})
    with suppress(Exception):
        await _protocolo_maybe_purge(user_id=user_id)
    return True


@api.get("/admin/protocolo/{user_id}/credenciais")
async def admin_protocolo_creds(user_id: str, admin=Depends(require_admin)):
    """Senha do Meu INSS do serviço de pedido automatizado (uso pela automação ou, se ela não concluir, pela equipe). Fica registrado em auditoria."""
    s = await db.protocolo_service.find_one({"user_id": user_id, "vault": {"$ne": None}, "status": "em_execucao"}, {"_id": 0})
    if not s:
        raise HTTPException(status_code=404, detail="not_found")
    await db.protocolo_service.update_one({"service_id": s["service_id"]}, {"$set": {"executor": "equipe"}})
    await db.audit_log.insert_one({"action": "view_protocolo_credentials", "admin": admin["email"], "user_id": user_id, "at": now_utc()})
    v = s["vault"]
    return {"login": v["login"], "password": _AESGCM(_PROT_KEY).decrypt(v["nonce"], v["ct"], user_id.encode()).decode()}


@api.post("/procuracoes/{proc_id}/autentique")
async def procuracao_autentique(proc_id: str, user=Depends(get_user)):
    """Alternativa à assinatura gov.br: o cliente assina a procuração pelo Autentique (assinatura eletrônica avançada, sem certificado)."""
    p = await _proc_owned(proc_id, user)
    if p["user_id"] != user["user_id"] or p["status"] != "aguardando_assinatura":
        raise HTTPException(status_code=409, detail="indisponivel")
    if p.get("tipo") in SELFIE_TIPOS and not p.get("selfie_path"):
        raise HTTPException(status_code=409, detail="selfie_obrigatoria")
    if p.get("autentique_id"):
        return {"link": p.get("autentique_link")}
    token = os.environ.get("AUTENTIQUE_API_TOKEN")
    if not token or not user.get("email"):
        raise HTTPException(status_code=503, detail="autentique_not_configured")
    pdf, _ = await run_in_threadpool(_get_object_sync, p["path"])
    ops = {"query": AUTENTIQUE_CREATE, "variables": {"document": {"name": f"{p.get('tipo_label') or 'Procuração'} — {user.get('name')} / {p.get('lawyer_name')}"},
           "signers": [{"name": user.get("name") or "Cliente", "action": "SIGN", "delivery_method": "DELIVERY_METHOD_LINK"}], "file": None, "sandbox": os.environ.get("AUTENTIQUE_SANDBOX", "false").lower() == "true"}}
    async with httpx.AsyncClient(timeout=60) as hc:
        r = await hc.post(AUTENTIQUE_API, headers={"Authorization": f"Bearer {token}"}, files={
            "operations": (None, json.dumps(ops), "application/json"), "map": (None, json.dumps({"file": ["variables.file"]}), "application/json"),
            "file": (f"{p.get('tipo') or 'procuracao'}.pdf", pdf, "application/pdf")})
    data = r.json() if r.content else {}
    if r.status_code >= 400 or data.get("errors"):
        logger.error("autentique procuracao %s %s", r.status_code, str(data)[:300])
        raise HTTPException(status_code=502, detail="autentique_error")
    doc = data["data"]["createDocument"]
    link = next(((x.get("link") or {}).get("short_link") for x in doc.get("signatures") or [] if (x.get("link") or {}).get("short_link")), None)  # a 1ª assinatura pode ser a do dono da conta
    await db.procuracoes.update_one({"proc_id": proc_id}, {"$set": {"autentique_id": doc["id"], "autentique_link": link, "autentique_at": now_utc()}})
    return {"link": link}


async def _proc_autentique_poll_once():
    token = os.environ.get("AUTENTIQUE_API_TOKEN")
    if not token:
        return
    async for p in db.procuracoes.find({"status": "aguardando_assinatura", "autentique_id": {"$ne": None}}, {"_id": 0}).limit(20):
        with suppress(Exception):
            async with httpx.AsyncClient(timeout=30, follow_redirects=True) as hc:
                r = await hc.post(AUTENTIQUE_API, headers={"Authorization": f"Bearer {token}"}, json={"query": AUTENTIQUE_DOC_Q, "variables": {"id": p["autentique_id"]}})
                doc = ((r.json() if r.content else {}).get("data") or {}).get("document") or {}
                sigs = doc.get("signatures") or []
                real = [x for x in sigs if x.get("action") or x.get("email") or x.get("name")]
                if not real or not all(x.get("signed") for x in real):
                    continue
                url = (doc.get("files") or {}).get("signed")
                f = await hc.get(url, headers={"Authorization": f"Bearer {token}"}) if url else None
            data = f.content if f is not None and f.status_code == 200 and f.content.startswith(b"%PDF") else (await run_in_threadpool(_get_object_sync, p["path"]))[0]
            path = f"{APP_NAME}/procuracoes/{p['user_id']}/{p['proc_id']}-assinada.pdf"
            await run_in_threadpool(_put_object_sync, path, data, "application/pdf")
            await db.procuracoes.update_one({"proc_id": p["proc_id"], "status": "aguardando_assinatura"},
                                            {"$set": {"status": "assinada", "signed_path": path, "signed_at": now_utc(), "signature": {"ok": True, "metodo": "autentique"}}})
            asyncio.create_task(_drive_save_proc(p, data, True))
            lu = await db.users.find_one({"lawyer_id": p["lawyer_id"]}, {"_id": 0, "user_id": 1})
            if lu:
                await _notify(lu["user_id"], f"{p.get('tipo_label') or 'Procuração'} assinada", f"O cliente assinou pelo Autentique: {p.get('tipo_label') or 'Procuração'}.", "chat")


LAWYER_DOC_TYPES = {  # documentos usuais do requerimento (IN PRES/INSS 128/2022), autocompletados pela IA e assinados pelo cliente
    "termo_representacao": "Termo de Representação e Autorização de Acesso a Informações Previdenciárias",
    "declaracao_acumulacao": "Declaração de recebimento (ou não) de benefício em outro regime de previdência",
    "autodeclaracao_rural": "Autodeclaração do segurado especial (rural)",
    "declaracao_residencia": "Declaração de residência",
    "declaracao_pcd": "Declaração sobre a deficiência e a data de início (LC 142/2013)",
    "contrato_honorarios": "Contrato de Prestação de Serviços Advocatícios e Honorários",
}
LAWYER_DOC_PROMPT = ("Você redige, para um advogado previdenciário, o texto de um documento que o cliente vai assinar, no padrão usado em requerimentos ao INSS "
                     "(IN PRES/INSS 128/2022). Use SOMENTE os dados fornecidos; onde faltar um dado, escreva [COMPLETAR]. Linguagem formal e clara, em português do Brasil. "
                     "Devolva só o corpo do documento, em parágrafos curtos, sem título e sem markdown, terminando com local, data e a linha de assinatura do declarante.")


class LawyerDocIn(BaseModel):
    tipo: str


@api.post("/lawyer/clients/{client_id}/documentos")
async def lawyer_doc_create(client_id: str, body: LawyerDocIn, user=Depends(require_lawyer)):
    """O advogado pede a assinatura de um documento do pedido: a IA autocompleta com os dados do cliente e o app envia para assinatura (gov.br ou Autentique)."""
    if body.tipo != "procuracao" and body.tipo not in LAWYER_DOC_TYPES:
        raise HTTPException(status_code=400, detail="tipo_invalido")
    c, lw, _ = await _legal_ctx(client_id, user)
    if body.tipo == "procuracao":  # a procuração exige CPF; a anterior pendente só é substituída depois que a nova é criada
        r = await procuracao_create(client_id, user)
        await db.procuracoes.update_one({"proc_id": r["proc_id"]}, {"$set": {"tipo": "procuracao", "tipo_label": "Procuração", "incompleto": not (c.get("endereco") and c.get("cidade"))}})
        return {**r, "incompleto": not (c.get("endereco") and c.get("cidade"))}
    title = LAWYER_DOC_TYPES[body.tipo]
    dados = "\n".join(f"{k}: {v}" for k, v in (("Nome", c.get("name")), ("CPF", c.get("cpf")), ("Endereço", c.get("endereco")), ("Cidade/UF", f"{c.get('cidade') or ''}/{c.get('uf') or ''}"),
                      ("Data de nascimento", c.get("birth_date") or c.get("nascimento")), ("Advogado", f"{lw.get('name')} — {lw.get('oab')}"), ("Data", datetime.now(TZ).strftime("%d/%m/%Y")),
                      ("Honorários informados pelo advogado", f"{lw.get('fee_mode') or ''} {lw.get('fee_value') or ''}".strip() if body.tipo == "contrato_honorarios" else None)) if v)
    try:
        text = await _llm_send(LAWYER_DOC_PROMPT, f"Documento: {title}\n\nDados:\n{dados}", doc=True)
    except Exception:
        raise HTTPException(status_code=502, detail="ia_indisponivel")
    pdf = await run_in_threadpool(_render_pdf, title, [ln.strip() for ln in text.strip().splitlines()] + ["", "Documento gerado pelo software Aposentei! a pedido do(a) advogado(a); a relação é direta entre o(a) cliente e o(a) advogado(a)."])
    pid = f"prc_{uuid.uuid4().hex[:10]}"
    path = f"{APP_NAME}/procuracoes/{c['user_id']}/{pid}.pdf"
    await run_in_threadpool(_put_object_sync, path, pdf, "application/pdf")
    await db.procuracoes.insert_one({"proc_id": pid, "tipo": body.tipo, "tipo_label": title, "user_id": c["user_id"], "lawyer_id": lw["lawyer_id"], "lawyer_name": lw.get("name"),
                                     "path": path, "sha256": _hashlib.sha256(pdf).hexdigest(), "status": "aguardando_assinatura", "incompleto": "[COMPLETAR]" in text, "created_at": now_utc()})
    # gerar de novo o mesmo tipo substitui o pendente anterior (não acumula duplicados) — só depois de criar o novo
    await db.procuracoes.delete_many({"user_id": c["user_id"], "lawyer_id": lw["lawyer_id"], "status": "aguardando_assinatura", "autentique_id": {"$exists": False},
                                      "tipo": body.tipo, "proc_id": {"$ne": pid}})
    asyncio.create_task(_drive_save_proc({"proc_id": pid, "user_id": c["user_id"], "tipo_label": title, "lawyer_name": lw.get("name")}, pdf, False))
    await _notify(c["user_id"], "Documento para assinar", f"{lw.get('name')} enviou: {title}. Abra Meu advogado para assinar.", "chat")
    return {"proc_id": pid, "status": "aguardando_assinatura", "incompleto": "[COMPLETAR]" in text}


# ---------------------------------------------------------------- Etapa 1 (roteiro 16 etapas): fundação de acesso por escritório
PERFIS = ("consumidor", "escritorio", "contabil", "empresa", "administracao")  # cinco perfis do roteiro
OFFICE_KINDS = ("escritorio", "contabil", "empresa")
OFFICE_ROLES = ("proprietario", "advogado", "apoio", "compliance", "contabil")  # lista fechada de papéis
SENSITIVE_ROLES = ("proprietario", "advogado", "compliance", "contabil")  # apoio vê nome, contato e situação; não vê conteúdo de análise


class OfficeIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    kind: str = "escritorio"

    @field_validator("kind")
    @classmethod
    def _k(cls, v):
        if v not in OFFICE_KINDS:
            raise ValueError("tipo_invalido")
        return v


class OfficeInviteIn(BaseModel):
    email: EmailStr
    role: str

    @field_validator("role")
    @classmethod
    def _r(cls, v):
        if v not in OFFICE_ROLES or v == "proprietario":
            raise ValueError("papel_invalido")
        return v


class OfficeClientIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    contact: str = Field(default="", max_length=120)
    situation: str = Field(default="novo", max_length=60)
    analysis: str = Field(default="", max_length=20000)


class OfficeScopeError(Exception):
    pass


class _OfficeRepo:
    """Camada de repositório: aplica o escritório resolvido na autoridade em TODA consulta e documento.
    Sem escritório resolvido, a operação é recusada com erro próprio (nunca devolve vazio)."""

    def __init__(self, office_id: Optional[str]):
        if not office_id:
            raise OfficeScopeError("escritorio_nao_resolvido")
        self.office_id = office_id

    def f(self, filtro: Optional[dict] = None) -> dict:
        return {**(filtro or {}), "office_id": self.office_id}

    doc = f


def _repo(ctx: dict) -> _OfficeRepo:
    return _OfficeRepo((ctx or {}).get("office_id"))


RECUSA_ESPACO = "acesso_recusado"  # corpo, status e texto idênticos para espaço inexistente, superfície errada e papel insuficiente


def _sid_do_pedido(req: Request) -> Optional[str]:
    tok = (req.headers.get("Authorization") or "").replace("Bearer ", "").strip()
    try:
        return jwt.decode(tok, JWT_SECRET, algorithms=[JWT_ALG], options={"verify_exp": False}).get("sid")
    except Exception:
        return None


async def _espaco_ativo(req: Request, user: dict) -> Optional[str]:
    sid = _sid_do_pedido(req)
    if sid:
        ses = await db.acesso_sessoes.find_one({"sid": sid}, {"_id": 0, "espaco_ativo": 1})
        return (ses or {}).get("espaco_ativo")
    return user.get("espaco_ativo")


async def _gravar_espaco_ativo(req: Request, user: dict, office_id: Optional[str]):
    sid = _sid_do_pedido(req)
    if sid:
        await db.acesso_sessoes.update_one({"sid": sid}, {"$set": {"espaco_ativo": office_id}})
    else:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"espaco_ativo": office_id}})


async def _vinculos_ativos(user_id: str) -> list:
    mems = await db.office_members.find({"user_id": user_id, "status": "ativo"}, {"_id": 0}).sort("created_at", ASCENDING).to_list(50)
    offs = {o["office_id"]: o for o in await db.offices.find({"office_id": {"$in": [m["office_id"] for m in mems]}, "active": True}, {"_id": 0}).to_list(50)}
    return [(m, offs[m["office_id"]]) for m in mems if m["office_id"] in offs]


async def office_ctx(req: Request, user=Depends(get_user)) -> dict:
    """Regra 07, função única de resolução na autoridade. O espaço vem da sessão; identificador de espaço ou papel
    vindo do corpo, da consulta ou do cabeçalho é ignorado e a tentativa fica no evento de acesso."""
    tentou = [k for k in ("x-office-id", "x-espaco", "x-papel", "x-role") if req.headers.get(k)] + \
             [k for k in ("office_id", "espaco", "espaco_id", "papel", "role") if req.query_params.get(k)]
    vins = await _vinculos_ativos(user["user_id"])  # passo 3
    ativo = await _espaco_ativo(req, user)
    resultado, ctx = "recusado", None
    try:
        if not vins:
            if await db.office_members.find_one({"user_id": user["user_id"], "status": {"$in": ["inativo", "removido"]}, "saida_em": {"$gt": now_utc() - timedelta(days=7)}}, {"_id": 1}):
                await _gravar_espaco_ativo(req, user, None)
                raise HTTPException(status_code=403, detail="vinculo_encerrado")  # TS-09 na primeira requisição seguinte
            raise HTTPException(status_code=403, detail=RECUSA_ESPACO)
        par = next((v for v in vins if v[0]["office_id"] == ativo), None)  # passos 4 e 5
        if ativo and not par:
            await _gravar_espaco_ativo(req, user, vins[0][0]["office_id"])
            if await db.office_members.find_one({"user_id": user["user_id"], "office_id": ativo, "status": {"$in": ["inativo", "removido"]}}, {"_id": 1}):
                raise HTTPException(status_code=403, detail="vinculo_encerrado")
        if not par:
            par = vins[0]
            if len(vins) > 1:
                await _gravar_espaco_ativo(req, user, par[0]["office_id"])
        m, off = par
        plataforma_admin = "admin" in (user.get("role"), user.get("real_role"))
        if (req.headers.get("x-superficie") or "").lower() == "app" and off["kind"] in OFFICE_KINDS and not plataforma_admin:  # passo 6
            raise HTTPException(status_code=403, detail=RECUSA_ESPACO)
        ctx = {"office_id": off["office_id"], "role": m["role"], "user_id": user["user_id"], "office": off, "isento": plataforma_admin}
        resultado = "ok"
        return ctx
    finally:  # passo 10
        await db.acesso_espaco_log.insert_one({"at": now_utc(), "user_id": user["user_id"], "office_id": (ctx or {}).get("office_id"), "rota": req.url.path,
                                               "metodo": req.method, "papel": (ctx or {}).get("role"), "resultado": resultado, "ignorado": tentou or None})


def _office_owner(ctx: dict):
    if ctx["role"] != "proprietario":
        raise HTTPException(status_code=403, detail=RECUSA_ESPACO)  # papel insuficiente: mesma recusa de espaço inexistente


async def _read_log(ctx: dict, req: Request, resource: str, resource_id: str):
    """Registro de leitura de conteúdo sensível: autor, data e dispositivo."""
    await db.read_log.insert_one(_repo(ctx).doc({"user_id": ctx["user_id"], "role": ctx["role"], "resource": resource, "resource_id": resource_id,
                                  "at": now_utc(), "device": (req.headers.get("user-agent") or "")[:200], "ip": _trusted_ip(req)}))


@api.post("/offices")
async def office_create(body: OfficeIn, user=Depends(get_user)):
    """Cadastro de escritório (ou contábil/empresa); quem cria vira proprietário."""
    oid = f"of_{uuid.uuid4().hex[:12]}"
    await db.offices.insert_one({"office_id": oid, "name": body.name.strip(), "kind": body.kind, "owner_user_id": user["user_id"], "active": True, "created_at": now_utc()})
    await db.office_members.insert_one({"office_id": oid, "user_id": user["user_id"], "email": user.get("email"), "role": "proprietario", "status": "ativo", "created_at": now_utc()})
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"perfil": body.kind}})
    await _cob.garantir_boas_vindas(db, oid)
    return {"office_id": oid}


@api.get("/offices/mine")
async def office_mine(user=Depends(get_user)):
    mems = await db.office_members.find({"user_id": user["user_id"], "status": "ativo"}, {"_id": 0, "office_id": 1, "role": 1}).to_list(20)
    offs = {o["office_id"]: o for o in await db.offices.find({"office_id": {"$in": [m["office_id"] for m in mems]}, "active": True}, {"_id": 0}).to_list(20)}
    return [{"office_id": m["office_id"], "role": m["role"], "name": offs[m["office_id"]]["name"], "kind": offs[m["office_id"]]["kind"]} for m in mems if m["office_id"] in offs]


@api.get("/office/members")
async def office_members(ctx=Depends(office_ctx)):
    rows = await db.office_members.find(_repo(ctx).f(), {"_id": 0, "invite_token": 0}).sort("created_at", ASCENDING).to_list(200)
    for r in rows:
        r["created_at"] = _aware(r["created_at"]).isoformat() if r.get("created_at") else None
    return {"role": ctx["role"], "office": {"name": ctx["office"]["name"], "kind": ctx["office"]["kind"]}, "members": rows}


@api.post("/office/invites")
async def office_invite(body: OfficeInviteIn, ctx=Depends(office_ctx)):
    """Convite por e-mail com papel da lista fechada. O convidado aceita com a própria conta."""
    _office_owner(ctx)
    email = body.email.lower()
    if await db.office_members.find_one(_repo(ctx).f({"email": email, "status": {"$in": ["ativo", "convidado"]}}), {"_id": 1}):
        raise HTTPException(status_code=409, detail="ja_convidado")
    tok = pysecrets.token_urlsafe(24)
    await db.office_members.insert_one(_repo(ctx).doc({"user_id": None, "email": email, "role": body.role, "status": "convidado",
                                        "invite_token": tok, "invited_by": ctx["user_id"], "created_at": now_utc()}))
    label = {"advogado": "Advogado", "apoio": "Apoio", "compliance": "Compliance", "contabil": "Contábil"}[body.role]
    asyncio.create_task(send_email(to=email, subject=f"Convite para {ctx['office']['name']} no Aposentei!",
                                   html=f"<p>{_esc(ctx['office']['name'])} convidou você como <b>{label}</b>.</p>"
                                        + (f"<p><a href='{PUBLIC_BASE['url']}/convite/{tok}'>Abrir o convite</a></p>" if PUBLIC_BASE["url"] else "")
                                        + f"<p>Se preferir, use o código: <b>{tok}</b>. O convite vale por 7 dias.</p>"))
    return {"invite_token": tok}


@api.post("/offices/invites/{token}/accept")
async def office_invite_accept(token: str, user=Depends(get_user)):
    inv = await db.office_members.find_one({"invite_token": token, "status": "convidado"}, {"_id": 0})
    if not inv or inv["email"] != (user.get("email") or "").lower() or (now_utc() - _aware(inv["created_at"])).days >= 7:  # convite vale 7 dias
        raise HTTPException(status_code=404, detail="convite_invalido")
    await db.office_members.update_one({"invite_token": token, "status": "convidado"},
                                       {"$set": {"user_id": user["user_id"], "status": "ativo", "accepted_at": now_utc()}, "$unset": {"invite_token": ""}})
    return {"office_id": inv["office_id"], "role": inv["role"]}


# ---------------------------------------------------------------- Primeiro ato, espaços e registro declarado
import espacos as _esp  # noqa: E402


class RegistroIn(BaseModel):
    tipo: str
    numero: str = Field(max_length=10)
    uf: str = Field(max_length=2)
    aceite: bool = False


class EspacoIn(BaseModel):
    catalogo: str
    nome: str = Field(default="", max_length=120)
    cnpj: str = Field(default="", max_length=20)
    registro: Optional[RegistroIn] = None


async def _registro_salvar(user: dict, body: RegistroIn, req: Request) -> dict:
    if not body.aceite:
        raise HTTPException(status_code=422, detail="aceite_obrigatorio")
    if not _esp.registro_formato_ok(body.tipo, body.numero, body.uf):
        raise HTTPException(status_code=422, detail="registro_formato")
    atual = await db.registros_declarados.find_one({"user_id": user["user_id"], "tipo": body.tipo, "ativo": True}, {"_id": 0})
    if atual and atual.get("estado") == "recusado":
        raise HTTPException(status_code=403, detail="registro_recusado")  # recusado: só com o suporte
    t = now_utc()
    await db.registros_declarados.update_many({"user_id": user["user_id"], "tipo": body.tipo, "ativo": True}, {"$set": {"ativo": False, "substituido_em": t}})
    doc = {"reg_id": f"reg_{uuid.uuid4().hex[:10]}", "user_id": user["user_id"], "tipo": body.tipo, "numero": body.numero.strip(), "uf": body.uf.upper(),
           "estado": "declarado", "ativo": True, "texto_aceito": _esp.TEXTO_DECLARACAO, "versao_texto": _esp.VERSAO_DECLARACAO,
           "aceito_em": t, "ip": _ac_ip(req), "reconfirmar_em": t + _esp.REEXAME, "historico": [{"estado": "declarado", "em": t}]}
    await db.registros_declarados.insert_one(dict(doc))
    doc.pop("ip", None)
    return doc


async def _registro_estado(user_id: str, tipo: str) -> Optional[str]:
    r = await db.registros_declarados.find_one({"user_id": user_id, "tipo": tipo, "ativo": True}, {"_id": 0})
    return _esp.estado_atual(r, now_utc()) if r else None


@api.get("/registro")
async def registro_listar(user=Depends(get_user)):
    rows = await db.registros_declarados.find({"user_id": user["user_id"], "ativo": True}, {"_id": 0, "ip": 0}).to_list(5)
    return {"texto": _esp.TEXTO_DECLARACAO, "versao": _esp.VERSAO_DECLARACAO, "ufs": _esp.UFS,
            "registros": [{**_iso_all(r), "estado": _esp.estado_atual(r, now_utc())} for r in rows]}


@api.post("/registro")
async def registro_declarar(body: RegistroIn, req: Request, user=Depends(get_user)):
    return _iso_all(await _registro_salvar(user, body, req))


@api.post("/registro/{tipo}/reconfirmar")
async def registro_reconfirmar(tipo: str, user=Depends(get_user)):
    t = now_utc()
    r = await db.registros_declarados.update_one({"user_id": user["user_id"], "tipo": tipo, "ativo": True, "estado": "declarado"},
                                                 {"$set": {"reconfirmar_em": t + _esp.REEXAME, "reconfirmado_em": t}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


@api.post("/registro/{tipo}/remover")
async def registro_remover(tipo: str, user=Depends(get_user)):
    await db.registros_declarados.update_many({"user_id": user["user_id"], "tipo": tipo, "ativo": True, "estado": {"$ne": "recusado"}},
                                              {"$set": {"ativo": False, "removido_em": now_utc()}})  # histórico preservado
    return {"ok": True}


class RegistroEstadoIn(BaseModel):
    estado: str
    motivo: str = Field(default="", max_length=500)


@api.post("/admin/registros/{reg_id}/estado")
async def registro_estado_admin(reg_id: str, body: RegistroEstadoIn, admin=Depends(require_admin)):
    """Contestação ou recusa pela equipe; o histórico fica preservado e o titular tem direito de manifestação."""
    if body.estado not in _esp.ESTADOS_REGISTRO:
        raise HTTPException(status_code=422, detail="estado_invalido")
    r = await db.registros_declarados.update_one({"reg_id": reg_id}, {"$set": {"estado": body.estado},
                                                 "$push": {"historico": {"estado": body.estado, "em": now_utc(), "por": admin["user_id"], "motivo": body.motivo}}})
    if not r.matched_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


@api.post("/espacos")
async def espaco_criar(body: EspacoIn, req: Request, user=Depends(get_user)):
    """O espaço nasce do catálogo do serviço escolhido (nunca de profissão declarada)."""
    if body.catalogo not in ("escritorio", "contabil", "empresa"):
        raise HTTPException(status_code=422, detail="catalogo_invalido")
    nome, cnpj = body.nome.strip(), _esp.so_digitos(body.cnpj)
    if cnpj and not _esp.cnpj_valido(cnpj):
        raise HTTPException(status_code=422, detail="cnpj_invalido")
    if body.catalogo == "empresa":
        if not cnpj:
            raise HTTPException(status_code=422, detail={"codigo": "TR-03", "texto": _esp.RECUSAS["TR-03"]})
    elif len(nome) < 2:
        raise HTTPException(status_code=422, detail="nome_obrigatorio")
    if body.catalogo == "contabil":
        if not body.registro or body.registro.tipo != "CRC":
            raise HTTPException(status_code=422, detail="registro_obrigatorio")  # sem declaração aceita o espaço não é criado
        await _registro_salvar(user, body.registro, req)
    if cnpj:  # criação idempotente por conta, tipo e CNPJ (TISO-20)
        meus = [m["office_id"] for m in await db.office_members.find({"user_id": user["user_id"], "status": "ativo", "role": "proprietario"}, {"_id": 0, "office_id": 1}).to_list(50)]
        ex = await db.offices.find_one({"office_id": {"$in": meus}, "kind": body.catalogo, "cnpj": cnpj, "active": True}, {"_id": 0, "office_id": 1})
        if ex:
            return {"office_id": ex["office_id"], "kind": body.catalogo, "existente": True}
    oid = f"of_{uuid.uuid4().hex[:12]}"
    await db.offices.insert_one({"office_id": oid, "name": nome or f"Empresa {cnpj[:8]}", "kind": body.catalogo, "cnpj": cnpj or None,
                                 "owner_user_id": user["user_id"], "active": True, "created_at": now_utc(), "origem": "primeiro_ato"})
    await db.office_members.insert_one({"office_id": oid, "user_id": user["user_id"], "email": user.get("email"), "role": "proprietario", "status": "ativo", "created_at": now_utc()})
    await _cob.garantir_boas_vindas(db, oid)
    await _gravar_espaco_ativo(req, user, oid)  # o espaço recém-criado vira o ativo da sessão
    return {"office_id": oid, "kind": body.catalogo}


TIPO_LABEL = {"escritorio": "Escritório", "contabil": "Contábil", "empresa": "Empresa", "consumidor": "Consumidor"}
PAPEL_LABEL = {"proprietario": "Administrador", "advogado": "Responsável técnico", "contabil": "Responsável técnico", "apoio": "Assistente", "compliance": "Leitor"}


@api.get("/espacos")
async def espacos_listar(req: Request, user=Depends(get_user)):
    """Seletor do cabeçalho: só vínculos ativos da conta, com tipo, papel e marcador do ativo."""
    vins = await _vinculos_ativos(user["user_id"])
    ativo = await _espaco_ativo(req, user)
    if vins and not any(m["office_id"] == ativo for m, _ in vins):
        ativo = vins[0][0]["office_id"]
    out = []
    for m, o in vins:
        susp = None
        if o["kind"] == "contabil" and (await _registro_estado(o["owner_user_id"], "CRC")) not in (None, "declarado"):
            susp = "Suspenso até regularizar a declaração de registro"
        out.append({"office_id": o["office_id"], "nome": o["name"], "tipo": o["kind"], "tipo_label": TIPO_LABEL.get(o["kind"], o["kind"]),
                    "papel": m["role"], "papel_label": PAPEL_LABEL.get(m["role"], m["role"]), "atual": m["office_id"] == ativo, "suspenso": susp})
    return {"espacos": out, "convites": await convites_pendentes(user)}


class EspacoAtivoIn(BaseModel):
    office_id: str = Field(max_length=40)


@api.post("/espacos/ativo")
async def espaco_ativo(body: EspacoAtivoIn, req: Request, user=Depends(get_user)):
    """Única rota que recebe a escolha da interface; a autoridade confere o vínculo ativo antes de gravar na sessão."""
    if not any(m["office_id"] == body.office_id for m, _ in await _vinculos_ativos(user["user_id"])):
        raise HTTPException(status_code=403, detail=RECUSA_ESPACO)
    await _gravar_espaco_ativo(req, user, body.office_id)
    return {"ok": True, "office_id": body.office_id}


@api.get("/espaco/servicos")
async def espaco_servicos(ctx=Depends(office_ctx)):
    """Catálogo do espaço resolvido na sessão, cada serviço com a trava já aplicada (pode ou recusa com texto TR)."""
    oab = await _registro_estado(ctx["user_id"], "OAB")
    kind = ctx["office"]["kind"]
    return {"kind": kind, "servicos": [{"slug": x["slug"], "nome": x["nome"], "ordem": int(x["ordem"] or 0),
                                        **_esp.servico_permitido(kind, x["slug"], ctx["office"].get("cnpj"), oab)}
                                       for x in _esp.SERVICOS if x["perfil_catalogo"] == kind]}


@api.get("/espaco/servico/{slug}")
async def espaco_servico(slug: str, ctx=Depends(office_ctx)):
    return _esp.servico_permitido(ctx["office"]["kind"], slug, ctx["office"].get("cnpj"), await _registro_estado(ctx["user_id"], "OAB"))


async def _exigir_servico(ctx: dict, slug: str):
    r = _esp.servico_permitido(ctx["office"]["kind"], slug, ctx["office"].get("cnpj"), await _registro_estado(ctx["user_id"], "OAB"))
    if not r["pode"]:
        raise HTTPException(status_code=403, detail=r)


def _mask_email(e: str) -> str:
    n, _, d = (e or "").partition("@")
    return f"{n[:1]}{'•' * max(1, min(5, len(n) - 1))}@{d}" if d else ""


@api.get("/convites/{token}")
async def convite_ver(token: str):
    """O token é validado antes de qualquer dado: só um convite válido mostra o nome do escritório."""
    inv = await db.office_members.find_one({"invite_token": token, "status": "convidado"}, {"_id": 0}) if len(token) >= 20 else None
    if not inv:
        return {"estado": "invalido", "codigo": "TR-06", "texto": _esp.RECUSAS["TR-06"]}
    venc = _aware(inv["created_at"]) + timedelta(days=7)
    if venc <= now_utc():
        return {"estado": "expirado", "codigo": "TR-06", "texto": _esp.RECUSAS["TR-06"]}
    off = await db.offices.find_one({"office_id": inv["office_id"], "active": True}, {"_id": 0, "name": 1, "kind": 1})
    if not off:
        return {"estado": "invalido", "codigo": "TR-06", "texto": _esp.RECUSAS["TR-06"]}
    quem = await db.users.find_one({"user_id": inv.get("invited_by")}, {"_id": 0, "name": 1})
    papel, acessos = _esp.ACESSO_PAPEL.get(inv["role"], (inv["role"], []))
    return {"estado": "valido", "escritorio": off["name"], "tipo": off["kind"], "convidado_por": (quem or {}).get("name") or "O administrador",
            "papel": papel, "acessos": acessos, "limite": "Fatura e cobrança ficam com o administrador.",
            "valido_ate": venc.isoformat(), "email": _mask_email(inv["email"])}


@api.post("/convites/{token}/aceitar")
async def convite_aceitar(token: str, user=Depends(get_user)):
    inv = await db.office_members.find_one({"invite_token": token, "status": "convidado"}, {"_id": 0})
    if not inv or (now_utc() - _aware(inv["created_at"])).days >= 7:
        raise HTTPException(status_code=410, detail={"codigo": "TR-06", "texto": _esp.RECUSAS["TR-06"]})
    if inv["email"] != (user.get("email") or "").lower():
        raise HTTPException(status_code=403, detail={"codigo": "TR-07", "texto": _esp.RECUSAS["TR-07"]})
    await db.office_members.update_one({"invite_token": token, "status": "convidado"},
                                       {"$set": {"user_id": user["user_id"], "status": "ativo", "accepted_at": now_utc()}, "$unset": {"invite_token": ""}})
    return {"office_id": inv["office_id"], "role": inv["role"]}


@api.post("/convites/{token}/recusar")
async def convite_recusar(token: str):
    await db.office_members.update_one({"invite_token": token, "status": "convidado"}, {"$set": {"status": "recusado", "recusado_em": now_utc()}, "$unset": {"invite_token": ""}})
    return {"ok": True}


@api.get("/convites-pendentes")
async def convites_pendentes(user=Depends(get_user)):
    email = (user.get("email") or "").lower()
    if not email:
        return []
    rows = await db.office_members.find({"email": email, "status": "convidado"}, {"_id": 0, "invite_token": 1, "office_id": 1, "created_at": 1}).to_list(10)
    return [{"token": r["invite_token"]} for r in rows if (now_utc() - _aware(r["created_at"])).days < 7]


@api.post("/office/members/{email}/deactivate")
async def office_member_deactivate(email: str, ctx=Depends(office_ctx)):
    _office_owner(ctx)
    r = await db.office_members.update_one(_repo(ctx).f({"email": email.lower(), "role": {"$ne": "proprietario"}, "status": {"$in": ["ativo", "convidado"]}}),
                                           {"$set": {"status": "inativo", "deactivated_at": now_utc(), "saida_em": now_utc(), "deactivated_by": ctx["user_id"]}, "$unset": {"invite_token": ""}})
    if not r.modified_count:
        raise HTTPException(status_code=404, detail="membro_nao_encontrado")
    saiu = await db.office_members.find_one(_repo(ctx).f({"email": email.lower(), "status": "inativo"}), {"_id": 0, "user_id": 1})
    if saiu and saiu.get("user_id"):  # casos abertos com quem saiu voltam ao administrador
        await db.office_cases.update_many(_repo(ctx).f({"responsavel": saiu["user_id"]}), {"$set": {"responsavel": ctx["office"]["owner_user_id"]}})
    return {"ok": True}


@api.post("/office/clients")
async def office_client_create(body: OfficeClientIn, ctx=Depends(office_ctx)):
    if ctx["role"] == "apoio" and body.analysis:
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")
    cid = f"oc_{uuid.uuid4().hex[:12]}"
    await db.office_clients.insert_one(_repo(ctx).doc({"client_id": cid, "name": body.name.strip(), "contact": body.contact.strip(),
                                        "situation": body.situation.strip(), "analysis": body.analysis, "created_by": ctx["user_id"], "created_at": now_utc()}))
    return {"client_id": cid}


_CLIENT_PUBLIC = {"_id": 0, "client_id": 1, "name": 1, "contact": 1, "situation": 1, "created_at": 1}


@api.get("/office/clients")
async def office_client_list(ctx=Depends(office_ctx)):
    """Lista só do escritório do usuário (filtro injetado no servidor). Nunca traz o conteúdo de análise."""
    rows = await db.office_clients.find(_repo(ctx).f(), _CLIENT_PUBLIC).sort("created_at", DESCENDING).to_list(500)
    for r in rows:
        r["created_at"] = _aware(r["created_at"]).isoformat()
    return rows


@api.get("/office/clients/{client_id}")
async def office_client_get(client_id: str, req: Request, ctx=Depends(office_ctx)):
    sens = ctx["role"] in SENSITIVE_ROLES
    c = await db.office_clients.find_one(_repo(ctx).f({"client_id": client_id}), None if sens else _CLIENT_PUBLIC)
    if not c:
        raise HTTPException(status_code=404, detail="not_found")  # cliente de outro escritório = inexistente
    c.pop("_id", None)
    c["created_at"] = _aware(c["created_at"]).isoformat()
    if sens:
        await _read_log(ctx, req, "office_client.analysis", client_id)
    return c


@api.get("/office/read-log")
async def office_read_log(ctx=Depends(office_ctx)):
    if ctx["role"] not in ("proprietario", "compliance"):
        raise HTTPException(status_code=403, detail="sem_permissao")
    rows = await db.read_log.find(_repo(ctx).f(), {"_id": 0}).sort("at", DESCENDING).to_list(200)
    for r in rows:
        r["at"] = _aware(r["at"]).isoformat()
    return rows


# ---------------------------------------------------------------- Etapa 2 (roteiro): acervo com caso como unidade e versão imutável
ARTIFACT_TYPES = ("calculo", "analise", "relatorio", "roteiro", "peca", "mapa_revisao", "conferencia_pagamento", "mapa_tese", "consulta", "documento_cliente")  # lista fechada
MEMORY_REQUIRED = ("calculo", "analise")  # cálculo e análise sem memória são recusados


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


REQUIRED_INDEXES = {"integrity_alerts": ["open_key"], "users": ["email"], "office_members": ["user_status", "office_email"], "office_clients": ["office_date", "client_id"],
                    "read_log": ["office_at"], "artifacts": ["artifact_id", "office_case_type"], "artifact_versions": ["artifact_version"], "case_events": ["case_seq"]}
_OFFICE_REQ = {"bsonType": "string", "minLength": 1}
VALIDATORS = {  # 1ª barreira no banco; a validação de entrada da aplicação é a 2ª
    "offices": {"required": ["office_id", "name", "kind", "created_at"], "properties": {"office_id": _OFFICE_REQ, "kind": {"enum": list(("escritorio", "contabil", "empresa"))}}},
    "office_members": {"required": ["office_id", "email", "role", "status"], "properties": {"office_id": _OFFICE_REQ, "role": {"enum": ["proprietario", "advogado", "apoio", "compliance", "contabil"]}}},
    "office_clients": {"required": ["office_id", "client_id", "name"], "properties": {"office_id": _OFFICE_REQ}},
    "read_log": {"required": ["office_id", "user_id", "resource_id", "at"], "properties": {"office_id": _OFFICE_REQ}},
    "office_cases": {"required": ["office_id", "case_id", "title"], "properties": {"office_id": _OFFICE_REQ}},
    "artifact_versions": {"required": ["office_id", "version_id", "artifact_id", "case_id", "artifact_type", "version", "content", "norm_version", "author_id", "hash", "created_at"],
                          "additionalProperties": False,
                          "properties": {k: {} for k in ("_id", "version_id", "artifact_id", "case_id", "artifact_type", "version", "content", "memory", "author_id", "created_at")} | {
                              "office_id": _OFFICE_REQ, "hash": {"bsonType": "string", "minLength": 64}, "norm_version": {"bsonType": "string", "minLength": 1}}},
    "conflict_log": {"required": ["office_id", "record_id", "seq", "case_id", "autor", "at", "tipo", "decisao", "motivo", "hash"],
                     "properties": {"office_id": _OFFICE_REQ, "hash": {"bsonType": "string", "minLength": 64}, "motivo": {"bsonType": "string", "minLength": 40},
                                    "decisao": {"enum": ["seguir", "recusar", "encaminhar"]}, "tipo": {"enum": ["confirmado", "potencial"]}}},
}


async def _apply_validators():
    names = set(await db.list_collection_names())
    for c, schema in VALIDATORS.items():
        spec = {"$jsonSchema": {"bsonType": "object", **schema}}
        if c in names:
            await db.command({"collMod": c, "validator": spec, "validationLevel": "strict", "validationAction": "error"})
        else:
            await db.create_collection(c, validator=spec, validationLevel="strict", validationAction="error")


_ACERVO_KEY = _hashlib.sha256(("acervo:" + os.environ["JWT_SECRET"]).encode()).digest()  # HMAC: quem só tem acesso ao banco não recalcula o código


def _hmac(data: str) -> str:
    import hmac as _hm
    return _hm.new(_ACERVO_KEY, data.encode(), _hashlib.sha256).hexdigest()


def _version_hash(v: dict) -> str:
    """Código de integridade (HMAC-SHA256) sobre conteúdo + memória + versão normativa + autor + número + caso + tipo."""
    return _hmac(_canon({k: v.get(k) for k in ("case_id", "artifact_type", "version", "content", "memory", "norm_version", "author_id")}))


def _event_hash(e: dict) -> str:
    return _hmac(_canon({k: e.get(k) for k in ("case_id", "seq", "kind", "ref", "author_id", "prev_hash", "at")}))


async def _next_seq(key: str) -> int:
    """Numeração por incremento atômico (atualização + retorno numa só operação); nunca por contagem de linhas."""
    r = await db.counters.find_one_and_update({"_id": key}, {"$inc": {"n": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    return r["n"]


async def _case_event(case_id: str, office_id: str, kind: str, ref: str, author_id: str):
    """Evento encadeado. A cabeça da cadeia (case_heads) só avança por troca atômica condicionada ao último seq lido;
    com dois escritores ao mesmo tempo, quem perde a corrida relê a cabeça e tenta de novo."""
    for _ in range(50):
        head = await db.case_heads.find_one({"_id": case_id}) or {"seq": 0, "hash": None}
        e = {"case_id": case_id, "office_id": office_id, "seq": head["seq"] + 1, "kind": kind, "ref": ref, "author_id": author_id,
             "prev_hash": head["hash"], "at": now_utc().isoformat()}
        e["hash"] = _event_hash(e)
        if head["seq"] == 0:
            try:
                await db.case_heads.insert_one({"_id": case_id, "seq": 1, "hash": e["hash"]})
            except Exception:
                continue
        else:
            r = await db.case_heads.update_one({"_id": case_id, "seq": head["seq"]}, {"$set": {"seq": e["seq"], "hash": e["hash"]}})
            if not r.modified_count:
                await asyncio.sleep(0.005)
                continue
        await db.case_events.insert_one(e)
        return
    raise HTTPException(status_code=503, detail="concorrencia_tente_de_novo")


class CaseIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    client_id: Optional[str] = None


class VersionIn(BaseModel):
    artifact_type: str
    content: dict
    memory: Optional[dict] = None
    norm_version: str = Field(min_length=1, max_length=40)  # versão normativa obrigatória

    @field_validator("artifact_type")
    @classmethod
    def _t(cls, v):
        if v not in ARTIFACT_TYPES:
            raise ValueError("tipo_invalido")
        return v


async def _case_of(case_id: str, ctx: dict) -> dict:
    c = await db.office_cases.find_one(_repo(ctx).f({"case_id": case_id}), {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="not_found")
    return c


@api.post("/office/cases")
async def case_create(body: CaseIn, ctx=Depends(office_ctx)):
    if body.client_id and not await db.office_clients.find_one(_repo(ctx).f({"client_id": body.client_id}), {"_id": 1}):
        raise HTTPException(status_code=404, detail="cliente_nao_encontrado")
    cid = f"cs_{uuid.uuid4().hex[:12]}"
    await db.office_cases.insert_one(_repo(ctx).doc({"case_id": cid, "client_id": body.client_id, "title": body.title.strip(), "created_at": now_utc(), "created_by": ctx["user_id"]}))
    await _case_event(cid, ctx["office_id"], "caso.criado", cid, ctx["user_id"])
    return {"case_id": cid}


@api.get("/office/cases")
async def case_list(ctx=Depends(office_ctx)):
    rows = await db.office_cases.find(_repo(ctx).f(), {"_id": 0}).sort("created_at", DESCENDING).to_list(300)
    for r in rows:
        r["created_at"] = _aware(r["created_at"]).isoformat()
    counts = {x["_id"]: x["n"] async for x in db.artifact_versions.aggregate([{"$match": _repo(ctx).f()}, {"$group": {"_id": "$case_id", "n": {"$sum": 1}}}])}
    for r in rows:
        r["versions"] = counts.get(r["case_id"], 0)
    return rows


@api.post("/office/cases/{case_id}/versions")
async def case_version_add(case_id: str, body: VersionIn, ctx=Depends(office_ctx)):
    """Grava uma NOVA versão. Não existe rota de edição: versão gravada não muda."""
    if ctx["role"] == "apoio":
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")
    await _case_of(case_id, ctx)
    await _conflict_gate(case_id, ctx)
    if body.artifact_type in MEMORY_REQUIRED and not body.memory:
        raise HTTPException(status_code=422, detail="memoria_obrigatoria")
    art_id, n = await _artifact_next(ctx, case_id, body.artifact_type)
    v = _repo(ctx).f({"version_id": f"vr_{uuid.uuid4().hex[:12]}", "artifact_id": art_id, "case_id": case_id, "artifact_type": body.artifact_type, "version": n,
         "content": body.content, "memory": body.memory, "norm_version": body.norm_version, "author_id": ctx["user_id"], "created_at": now_utc()})
    v["hash"] = _version_hash(v)
    await db.artifact_versions.insert_one(dict(v))
    await _case_event(case_id, ctx["office_id"], "versao.gravada", v["version_id"], ctx["user_id"])
    return {"version_id": v["version_id"], "artifact_id": art_id, "version": n, "hash": v["hash"]}


async def _artifact_next(ctx: dict, case_id: str, tipo: str) -> tuple:
    """P1 — numeração atômica: o contador fica no documento do artefato e o número sai de UMA operação ($inc com retorno).
    Sem contagem de documentos, sem leitura do maior número, sem cálculo na aplicação."""
    for _ in range(3):
        try:
            a = await db.artifacts.find_one_and_update(
                _repo(ctx).f({"case_id": case_id, "artifact_type": tipo}),
                {"$inc": {"proximo_numero": 1}, "$setOnInsert": {"artifact_id": f"af_{uuid.uuid4().hex[:12]}", "created_at": now_utc()}},
                projection={"artifact_id": True, "proximo_numero": True}, upsert=True, return_document=ReturnDocument.AFTER)
            return a["artifact_id"], a["proximo_numero"]
        except DuplicateKeyError:  # dois criando o mesmo artefato ao mesmo tempo: o índice único decide e repetimos o $inc
            continue
    raise HTTPException(status_code=503, detail="concorrencia_tente_de_novo")


async def verificar_artefato(artifact_id: str) -> dict:
    """Verificação de cadeia (emenda, duas camadas): percorre as versões do artefato em ordem, recalcula o código
    e confere a sequência. Detecta; nunca altera documento. Estados: integro, adulterado, incompleto."""
    achados, esperado, n = [], 1, 0
    async for v in db.artifact_versions.find({"artifact_id": artifact_id}, {"_id": 0}).sort("version", ASCENDING).limit(10000):
        n += 1
        if v["version"] != esperado:
            achados.append({"tipo": "numero_fora_de_sequencia", "numero": v["version"], "detalhe": f"esperado {esperado} encontrado {v['version']}"})
        esperado = v["version"] + 1
        if _version_hash(v) != v.get("hash"):
            achados.append({"tipo": "hash_divergente", "numero": v["version"], "detalhe": "conteúdo, memória ou norma alterados"})
    estado = "incompleto" if n == 0 else "adulterado" if achados else "integro"
    return {"artifact_id": artifact_id, "conferidas": n, "estado": estado, "achados": achados}


async def _registrar_verificacao(rel: dict, office_id: str, origem: str):
    await db.integrity_checks.insert_one({"office_id": office_id, "artifact_id": rel["artifact_id"], "origem": origem, "conferidas": rel["conferidas"],
                                          "estado": rel["estado"], "achados": rel["achados"], "at": now_utc()})


@api.get("/office/artifacts/{artifact_id}/verify")
async def artifact_verify(artifact_id: str, ctx=Depends(office_ctx)):
    if not await db.artifacts.find_one(_repo(ctx).f({"artifact_id": artifact_id}), {"_id": 1}):
        raise HTTPException(status_code=404, detail="not_found")
    rel = await verificar_artefato(artifact_id)
    await _registrar_verificacao(rel, ctx["office_id"], "sob_demanda")
    return rel


@api.get("/office/versions/{version_id}/entrega")
async def version_delivery_meta(version_id: str, ctx=Depends(office_ctx)):
    """Ancoragem externa: metadados que acompanham o artefato entregue ao cliente, com o código da versão."""
    v = await db.artifact_versions.find_one(_repo(ctx).f({"version_id": version_id}), {"_id": 0, "version": 1, "hash": 1, "norm_version": 1, "artifact_id": 1})
    if not v:
        raise HTTPException(status_code=404, detail="not_found")
    await db.deliveries.insert_one({"office_id": ctx["office_id"], "artifact_id": v["artifact_id"], "version": v["version"], "version_id": version_id, "at": now_utc(), "by": ctx["user_id"]})
    return {"assunto": "Insumo técnico conferível", "artifact_id": v["artifact_id"], "versao": v["version"], "hash_hmac_sha256": v["hash"],
            "base_normativa": v["norm_version"], "conferencia": "Peça à plataforma a conferência deste código; ele precisa bater com o registro."}


@api.get("/office/cases/{case_id}")
async def case_get(case_id: str, req: Request, ctx=Depends(office_ctx)):
    c = await _case_of(case_id, ctx)
    await _conflict_gate(case_id, ctx)  # recusa na rota direta, não só na tela
    proj = {"_id": 0} if ctx["role"] in SENSITIVE_ROLES else {"_id": 0, "content": 0, "memory": 0}
    vs = await db.artifact_versions.find(_repo(ctx).f({"case_id": case_id}), proj).sort([("artifact_type", ASCENDING), ("version", ASCENDING)]).to_list(500)
    evs = await db.case_events.find({"case_id": case_id}, {"_id": 0}).sort("seq", ASCENDING).to_list(1000)
    if ctx["role"] in SENSITIVE_ROLES:
        await _read_log(ctx, req, "office_case.versions", case_id)
    c["created_at"] = _aware(c["created_at"]).isoformat()
    for v in vs:
        v["created_at"] = _aware(v["created_at"]).isoformat()
    return {"case": c, "versions": vs, "events": evs}


async def _case_integrity(case_id: str) -> dict:
    bad, have, nums = [], set(), {}
    async for v in db.artifact_versions.find({"case_id": case_id}, {"_id": 0}):
        have.add(v["version_id"])
        nums.setdefault(v["artifact_type"], []).append(v["version"])
        if _version_hash(v) != v.get("hash"):
            bad.append(f"versao:{v['artifact_type']}:{v['version']}")
    for t, ns in nums.items():  # numeração sem buracos (versão apagada)
        if sorted(ns) != list(range(1, len(ns) + 1)):
            bad.append(f"numeracao:{t}")
    prev, seq, ref_versions = None, 0, set()
    async for e in db.case_events.find({"case_id": case_id}, {"_id": 0}).sort("seq", ASCENDING):
        seq += 1
        if e["seq"] != seq or e.get("prev_hash") != prev or _event_hash(e) != e.get("hash"):
            bad.append(f"evento:{e['seq']}")
        if e["kind"] == "versao.gravada":
            ref_versions.add(e["ref"])
        prev = e.get("hash")
    head = await db.case_heads.find_one({"_id": case_id}) or {}
    if head.get("hash") != prev:
        bad.append("evento:ultimo_removido")
    for vid in ref_versions - have:
        bad.append(f"versao_apagada:{vid}")
    for vid in have - ref_versions:
        bad.append(f"versao_sem_evento:{vid}")
    return {"ok": not bad, "falhas": bad}


@api.get("/office/cases/{case_id}/verify")
async def case_verify(case_id: str, ctx=Depends(office_ctx)):
    """Integridade: reprova a versão adulterada (conteúdo ou memória) e a cadeia de eventos quebrada."""
    await _case_of(case_id, ctx)
    return await _case_integrity(case_id)


@api.get("/office/cases/{case_id}/export")
async def case_export(case_id: str, ctx=Depends(office_ctx)):
    """Exportação com manifesto: hash de cada versão e hash do conjunto. Recusa exportar caso com integridade quebrada."""
    if ctx["role"] not in SENSITIVE_ROLES:
        raise HTTPException(status_code=403, detail="sem_permissao")
    await _case_of(case_id, ctx)
    await _conflict_gate(case_id, ctx)
    chk = await _case_integrity(case_id)
    if not chk["ok"]:
        raise HTTPException(status_code=409, detail={"integridade": chk["falhas"]})
    vs = await db.artifact_versions.find({"case_id": case_id}, {"_id": 0}).sort([("artifact_type", ASCENDING), ("version", ASCENDING)]).to_list(500)
    files = [{"nome": f"{v['artifact_type']}_v{v['version']}.json", "sha256": v["hash"]} for v in vs]
    manifest = {"case_id": case_id, "arquivos": files, "sha256_conjunto": _hashlib.sha256(_canon(files).encode()).hexdigest()}
    for v in vs:
        v["created_at"] = _aware(v["created_at"]).isoformat()
    return {"manifesto": manifest, "versoes": vs}


class ManifestIn(BaseModel):
    manifesto: dict
    versoes: list


@api.post("/office/manifest/check")
async def manifest_check(body: ManifestIn, ctx=Depends(office_ctx)):
    """Conferência de manifesto: hash de cada versão e do conjunto precisam bater."""
    files = [{"nome": f"{v['artifact_type']}_v{v['version']}.json", "sha256": _version_hash(v)} for v in body.versoes]
    ok = files == body.manifesto.get("arquivos") and _hashlib.sha256(_canon(files).encode()).hexdigest() == body.manifesto.get("sha256_conjunto")
    cid = body.manifesto.get("case_id")
    if ok and cid and await db.office_cases.find_one(_repo(ctx).f({"case_id": cid}), {"_id": 1}):  # caso deste escritório: confere com o que está gravado
        stored = {v["version_id"]: v["hash"] async for v in db.artifact_versions.find({"case_id": cid}, {"_id": 0, "version_id": 1, "hash": 1})}
        ok = all(stored.get(v.get("version_id")) == _version_hash(v) for v in body.versoes)
    return {"ok": ok}


# ---------------------------------------------------------------- Etapa 3 (roteiro): quatro protocolos separados
import protocolos as _proto  # noqa: E402


@api.get("/protocolos")
async def proto_list(user=Depends(get_user)):
    """Cada protocolo com o próprio total (calculado). Não há total geral."""
    c = _proto._carga()
    return {"versao": c["versao"], "provisorio": c["provisorio"], "aviso": c["aviso"],
            "protocolos": [{"id": p, "nome": c["protocolos"][p]["nome"], "total": _proto.total(p), "por_documento": _proto.total_por_documento(p)} for p in _proto.protocolos()]}


@api.get("/protocolos/{protocolo}")
async def proto_get(protocolo: str, user=Depends(get_user)):
    try:
        return {"id": protocolo, "total": _proto.total(protocolo), "blocos": _proto.por_bloco(protocolo), "pontos": _proto._pontos(protocolo)}
    except KeyError:
        raise HTTPException(status_code=404, detail="protocolo_inexistente")


class ProtoEvalIn(BaseModel):
    estados: dict


@api.post("/protocolos/{protocolo}/avaliar")
async def proto_eval(protocolo: str, body: ProtoEvalIn, user=Depends(get_user)):
    try:
        return _proto.avaliar(protocolo, body.estados)
    except KeyError:
        raise HTTPException(status_code=404, detail="protocolo_inexistente")


# ---------------------------------------------------------------- Rotina de verificação agendada com alerta (trabalho separado do gatilho)
INTEGRITY_CFG = {"interval_h": 24, "batch": 20, "time_limit_s": 120, "lock_min": 30, "max_artifacts": 2000, "send_min": "alta"}
_SEV_ORDER = ["baixa", "media", "alta", "critica"]


async def _alert(job: str, office_id: Optional[str], artifact_id: Optional[str], numero, tipo: str, severidade: str, detalhe: str) -> bool:
    """Alerta com chave estável (escritório+artefato+versão+tipo) e índice único entre os abertos: o mesmo achado não gera 2º alerta."""
    key = _hashlib.sha256(f"{job}|{office_id}|{artifact_id}|{numero}|{tipo}".encode()).hexdigest()
    doc = {"key": key, "job": job, "office_id": office_id, "artifact_id": artifact_id, "numero": numero, "tipo": tipo, "severidade": severidade,
           "detalhe": detalhe, "conferir": f"/api/office/artifacts/{artifact_id}/verify" if artifact_id else None, "open": True, "at": now_utc()}
    try:
        await db.integrity_alerts.insert_one(doc)
    except DuplicateKeyError:
        return False
    if _SEV_ORDER.index(severidade) >= _SEV_ORDER.index(INTEGRITY_CFG["send_min"]):
        try:  # o envio nunca bloqueia a rodada; falha fica registrada
            _notify_admin_bg(f"[{severidade.upper()}] Integridade do acervo", [detalhe, f"Artefato {artifact_id or '-'} · escritório {office_id or '-'}"])
        except Exception as e:
            await db.integrity_alerts.update_one({"key": key, "open": True}, {"$set": {"envio_falhou": str(e)[:160]}})
    return True


async def integrity_round(job: str = "integridade", batch: Optional[int] = None, time_limit_s: Optional[float] = None, stop_after_batches: Optional[int] = None) -> dict:
    """TRABALHO (não conhece o agendador): trava atômica, fatia por escritório com cursor, limites, alerta deduplicado. Só lê conteúdo."""
    batch, time_limit_s = batch or INTEGRITY_CFG["batch"], time_limit_s or INTEGRITY_CFG["time_limit_s"]
    run_id, start = f"run_{uuid.uuid4().hex[:10]}", now_utc()
    await db.job_locks.update_one({"_id": job}, {"$setOnInsert": {"locked_until": datetime(1970, 1, 1, tzinfo=timezone.utc), "run_id": None}}, upsert=True)
    got = await db.job_locks.find_one_and_update({"_id": job, "locked_until": {"$lt": start}},
                                                 {"$set": {"run_id": run_id, "locked_until": start + timedelta(minutes=INTEGRITY_CFG["lock_min"])}})
    if not got:
        await db.integrity_runs.insert_one({"job": job, "run_id": run_id, "status": "ignorada", "at": start})
        return {"status": "ignorada", "run_id": run_id}
    stats = {"offices": 0, "artifacts": 0, "achados": 0, "alertas": 0}
    status = "parcial"
    try:
        cur = await db.job_cursors.find_one({"_id": job}) or {}
        last, batches = cur.get("last_office_id") or "", 0
        while True:
            offs = [o["office_id"] async for o in db.offices.find({"office_id": {"$gt": last}}, {"_id": 0, "office_id": 1}).sort("office_id", ASCENDING).limit(batch)]
            if not offs:
                status, last = "concluida", ""
                break
            for oid in offs:
                async for a in db.artifacts.find({"office_id": oid}, {"_id": 0, "artifact_id": 1}).sort("artifact_id", ASCENDING).limit(INTEGRITY_CFG["max_artifacts"]):
                    rel = await verificar_artefato(a["artifact_id"])
                    await _registrar_verificacao(rel, oid, "programada")
                    stats["artifacts"] += 1
                    for f in rel["achados"]:
                        stats["achados"] += 1
                        entregue = f["tipo"] == "hash_divergente" and await db.deliveries.find_one({"artifact_id": a["artifact_id"], "version": f["numero"]}, {"_id": 1})
                        sev = "critica" if entregue else "alta" if f["tipo"] == "hash_divergente" else "media"
                        stats["alertas"] += await _alert(job, oid, a["artifact_id"], f["numero"], f["tipo"], sev, f["detalhe"])
                last = oid
                stats["offices"] += 1
            batches += 1
            await db.job_cursors.update_one({"_id": job}, {"$set": {"last_office_id": last}}, upsert=True)
            if (stop_after_batches and batches >= stop_after_batches) or (now_utc() - start).total_seconds() > time_limit_s:
                break  # limite atingido: guarda o cursor e a próxima rodada continua daqui (não é falha)
        upd = {"last_office_id": last}
        if status == "concluida":
            upd["last_completed_at"] = now_utc()
        await db.job_cursors.update_one({"_id": job}, {"$set": upd}, upsert=True)
    finally:
        await db.job_locks.update_one({"_id": job, "run_id": run_id}, {"$set": {"locked_until": datetime(1970, 1, 1, tzinfo=timezone.utc)}})
        await db.integrity_runs.insert_one({"job": job, "run_id": run_id, "status": status, "at": start, "fim": now_utc(), **stats})
    return {"status": status, "run_id": run_id, **stats}


async def integrity_stale_check(job: str = "integridade") -> bool:
    """Rotina parada: sem rodada concluída no dobro do intervalo => alerta próprio, severidade alta."""
    cur = await db.job_cursors.find_one({"_id": job}) or {}
    last = cur.get("last_completed_at")
    if last and (now_utc() - _aware(last)) <= timedelta(hours=2 * INTEGRITY_CFG["interval_h"]):
        return False
    return await _alert(job, None, None, now_utc().strftime("%Y-%m-%d"), "rotina_parada", "alta",
                        "A verificação de integridade não concluiu nenhuma rodada no dobro do intervalo configurado.")


async def _integrity_trigger():
    """GATILHO fino: chama o trabalho quando vence o intervalo (ou há rodada parcial) e checa rotina parada."""
    cur = await db.job_cursors.find_one({"_id": "integridade"}) or {}
    last = cur.get("last_completed_at")
    if cur.get("last_office_id") or not last or now_utc() - _aware(last) >= timedelta(hours=INTEGRITY_CFG["interval_h"]):
        await integrity_round()
    await integrity_stale_check()


@api.get("/admin/integrity/alerts")
async def admin_integrity_alerts(admin=Depends(require_admin)):
    rows = await db.integrity_alerts.find({}, {"_id": 0}).sort("at", DESCENDING).limit(200).to_list(200)
    runs = await db.integrity_runs.find({}, {"_id": 0}).sort("at", DESCENDING).limit(10).to_list(10)
    for r in rows + runs:
        for k in ("at", "fim"):
            if r.get(k):
                r[k] = _aware(r[k]).isoformat()
    return {"alerts": rows, "runs": runs}


@api.post("/admin/integrity/alerts/{key}/resolve")
async def admin_integrity_resolve(key: str, admin=Depends(require_admin)):
    r = await db.integrity_alerts.update_one({"key": key, "open": True}, {"$set": {"open": False, "resolved_at": now_utc(), "resolved_by": admin.get("email")}})
    if not r.modified_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


# ---------------------------------------------------------------- Etapas 4 e 5: base normativa e motor de cálculo (regras em normas.py e motor.py)
import normas as _norm  # noqa: E402
import calculo_motor as _motor  # noqa: E402

INSUMOS_FALTANTES = [  # Prompt 4 com carga provisória: a base recusa em vez de estimar até estes insumos chegarem
    {"insumo": "Série de limites por competência (salário mínimo, teto de contribuição, maior teto de benefício)", "fonte": "Publicação oficial de reajuste e de teto"},
    {"insumo": "Calendário de feriados por ano (nacional, estadual e municipal)", "fonte": "Calendário oficial e norma local"},
    {"insumo": "Dias de prazo por espécie, com norma e vigência", "fonte": "Regra de processo administrativo aplicável"},
    {"insumo": "Versão normativa inicial (identificador, data e responsável)", "fonte": "Controle de versão da base"},
    {"insumo": "Índices de correção por competência, com norma e vigência", "fonte": "Publicação oficial de índice"},
    {"insumo": "Série de juros de mora por competência", "fonte": "Norma de atualização aplicável"},
]


async def _norm_seed():
    """Retira (sem apagar) os valores que entraram por conhecimento próprio na carga anterior: só entra o que vier da fonte."""
    await db.norm_items.update_many({"versao": "base-1", "status": "vigente", "criado_por": {"$exists": False}},
                                    {"$set": {"status": "retirado", "retirado_motivo": "carga sem fonte oficial (Prompt 4 regravado)", "retirado_em": now_utc()}})


@api.get("/normas/insumos-faltantes")
async def norm_missing(user=Depends(get_user)):
    have = set(await db.norm_items.distinct("serie", {"status": "vigente"}))
    series = {"salario_minimo", "teto_contribuicao", "maior_teto_beneficio", "indice_correcao", "juros_mora"}
    return {"faltam": INSUMOS_FALTANTES, "series_sem_carga": sorted(series - have),
            "calendario_anos": sorted(await db.calendario_anos.distinct("ano")), "prazo_especies": sorted(await db.prazo_params.distinct("especie"))}


async def _load_base() -> "_norm.Base":
    meta = await db.app_settings.find_one({"key": "norm_meta"}, {"_id": 0}) or {}
    itens = []
    async for r in db.norm_items.find({}, {"_id": 0}).limit(5000):
        try:  # linha inválida nunca derruba a base inteira
            itens.append(_norm.Item(r["serie"], r["inicio"], r.get("fim"), r["valor"], r["norma"], r["versao"], r["status"], r["item_id"], bool(r.get("provisorio"))))
        except (KeyError, ValueError, ArithmeticError):
            logger.warning("norm item invalido ignorado: %s", r.get("item_id"))
    return _norm.Base(itens,
                      f"base-{int(meta.get('n') or 0) + 1}")


class NormItemIn(BaseModel):
    serie: str = Field(min_length=2, max_length=60)
    inicio: str = Field(pattern=r"^\d{4}-\d{2}$")
    fim: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}$")
    valor: str = Field(pattern=r"^-?\d+(\.\d+)?$")
    norma: str = Field(min_length=3, max_length=300)  # referência normativa obrigatória

    @field_validator("norma")
    @classmethod
    def _n(cls, v):
        if len(v.strip()) < 3:
            raise ValueError("norma_obrigatoria")
        return v.strip()

    @field_validator("inicio", "fim")
    @classmethod
    def _mes(cls, v):
        if v is not None and not 1 <= int(v[5:7]) <= 12:
            raise ValueError("mes_invalido")
        return v

    @field_validator("valor")
    @classmethod
    def _v(cls, v):
        if v.startswith("-"):
            raise ValueError("valor_negativo")
        return v

    def model_post_init(self, _ctx):
        if self.fim and self.fim < self.inicio:
            raise ValueError("fim_antes_do_inicio")


@api.get("/normas/{serie}")
async def norm_get(serie: str, competencia: str, user=Depends(get_user)):
    try:
        r = (await _load_base()).valor(serie, competencia)
    except _norm.Lacuna as e:
        raise HTTPException(status_code=422, detail={"lacuna": e.serie, "faltam": e.faltam})
    return {**r, "valor": str(r["valor"])}


@api.post("/admin/normas")
async def norm_add(body: NormItemIn, admin=Depends(require_admin)):
    """Atualização da base: o item entra em QUARENTENA e não é aplicado até a aprovação."""
    doc = {**body.model_dump(), "versao": "pendente", "status": "quarentena", "item_id": f"ni_{uuid.uuid4().hex[:10]}", "criado_por": admin["user_id"], "at": now_utc()}
    await db.norm_items.insert_one(dict(doc))
    return {"item_id": doc["item_id"], "status": "quarentena"}


@api.get("/admin/normas/quarentena")
async def norm_quarantine(admin=Depends(require_admin)):
    return await db.norm_items.find({"status": "quarentena"}, {"_id": 0}).sort("at", ASCENDING).to_list(500)


@api.post("/admin/normas/{item_id}/aprovar")
async def norm_approve(item_id: str, admin=Depends(require_admin)):
    if not await db.norm_items.find_one({"item_id": item_id, "status": "quarentena"}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="not_found")
    meta = await db.app_settings.find_one_and_update({"key": "norm_meta"}, {"$inc": {"n": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    n = int(meta["n"]) + 1  # a carga inicial é a base-1; cada aprovação abre uma versão nova
    r = await db.norm_items.update_one({"item_id": item_id, "status": "quarentena"}, {"$set": {"status": "vigente", "versao": f"base-{n}", "aprovado_por": admin["user_id"], "aprovado_em": now_utc()}})
    if not r.modified_count:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True, "versao": f"base-{n}"}


class NormBatchIn(BaseModel):
    item_ids: List[str] = Field(min_length=1, max_length=500)


@api.post("/admin/normas/aprovar-lote")
async def norm_approve_batch(body: NormBatchIn, admin=Depends(require_admin)):
    """Aprova vários itens da quarentena numa única versão nova da base."""
    if not await db.norm_items.count_documents({"item_id": {"$in": body.item_ids}, "status": "quarentena"}):
        raise HTTPException(status_code=404, detail="not_found")
    meta = await db.app_settings.find_one_and_update({"key": "norm_meta"}, {"$inc": {"n": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    v = f"base-{int(meta['n']) + 1}"
    r = await db.norm_items.update_many({"item_id": {"$in": body.item_ids}, "status": "quarentena"},
                                        {"$set": {"status": "vigente", "versao": v, "aprovado_por": admin["user_id"], "aprovado_em": now_utc()}})
    return {"ok": True, "versao": v, "aprovados": r.modified_count}


@api.get("/admin/normas/vigentes")
async def norm_active(admin=Depends(require_admin)):
    rows = await db.norm_items.find({"status": "vigente"}, {"_id": 0}).sort([("serie", 1), ("inicio", 1)]).to_list(2000)
    return {"itens": [_iso_all(r) for r in rows], "prazos": await db.prazo_params.find({}, {"_id": 0}).to_list(100),
            "calendario_anos": sorted(await db.calendario_anos.distinct("ano"))}


class FeriadosIn(BaseModel):
    ano: int = Field(ge=1990, le=2100)
    feriados: List[dict] = Field(default_factory=list, max_length=400)  # {"data", "escopo", "uf", "municipio", "nome", "tipo", "norma"}
    moveis: List[dict] = Field(default_factory=list, max_length=20)  # {"pascoa_mais", "nome", "tipo", "norma"}
    fonte: str = Field(min_length=3, max_length=300)


@api.post("/admin/normas/calendario")
async def norm_calendar(body: FeriadosIn, admin=Depends(require_admin)):
    """Carga do calendário de um ano (com fonte). Datas móveis entram como deslocamento da Páscoa."""
    for f in body.feriados:
        if not f.get("data") or not f.get("nome") or (f.get("tipo") or "feriado") not in ("feriado", "ponto_facultativo"):
            raise HTTPException(status_code=422, detail="feriado_invalido")
        await db.feriados.update_one({"data": f["data"], "escopo": f.get("escopo"), "uf": f.get("uf"), "municipio": f.get("municipio")},
                                     {"$set": {**f, "fonte": body.fonte, "carregado_por": admin["user_id"]}}, upsert=True)
    for m in body.moveis:
        await db.feriados_moveis.update_one({"pascoa_mais": int(m["pascoa_mais"]), "nome": m["nome"]}, {"$set": {**m, "fonte": body.fonte}}, upsert=True)
    await db.calendario_anos.update_one({"ano": body.ano}, {"$set": {"ano": body.ano, "fonte": body.fonte, "at": now_utc(), "por": admin["user_id"]}}, upsert=True)
    return {"ok": True, "ano": body.ano}


@api.get("/admin/normas/feriados")
async def norm_holidays(uf: Optional[str] = None, admin=Depends(require_admin)):
    """Feriados estaduais e municipais carregados, com fonte e situação de conferência."""
    q = {"escopo": {"$in": ["estadual", "municipal"]}}
    if uf:
        q["uf"] = uf.upper()[:2]
    rows = await db.feriados.find(q, {"_id": 0}).sort([("uf", 1), ("municipio", 1), ("data", 1)]).to_list(2000)
    pend = await db.feriados.count_documents({"escopo": {"$in": ["estadual", "municipal"]}, "conferencia": "pendente"})
    return {"itens": rows, "pendentes": pend, "ufs": sorted(u for u in await db.feriados.distinct("uf", {"escopo": {"$in": ["estadual", "municipal"]}}) if u),
            "capitais": sorted(await db.feriados.distinct("municipio", {"escopo": "municipal"})),
            "sem_carga": await db.feriados_sem_carga.find({}, {"_id": 0}).to_list(50)}


class FeriadoConfIn(BaseModel):
    uf: str = Field(min_length=2, max_length=2)
    municipio: Optional[str] = None
    ano: Optional[int] = Field(None, ge=1990, le=2100)


@api.post("/admin/normas/feriados/conferir")
async def norm_holidays_check(body: FeriadoConfIn, admin=Depends(require_admin)):
    """Marca como conferidos (no diário oficial) os feriados de uma UF ou de uma capital."""
    q = {"uf": body.uf.upper(), "conferencia": "pendente", "escopo": "municipal" if body.municipio else "estadual"}
    if body.municipio:
        q["municipio"] = body.municipio
    if body.ano:
        q["data"] = {"$regex": f"^{body.ano}-"}
    r = await db.feriados.update_many(q, {"$set": {"conferencia": "conferido", "conferido_por": admin["user_id"], "conferido_em": now_utc()}})
    return {"ok": True, "conferidos": r.modified_count}


class PrazoParamIn(BaseModel):
    especie: str = Field(min_length=3, max_length=60)
    dias: int = Field(ge=1, le=3650)
    contagem: str
    norma: str = Field(min_length=3, max_length=300)

    @field_validator("contagem")
    @classmethod
    def _c(cls, v):
        if v not in ("corridos", "uteis"):
            raise ValueError("contagem_invalida")
        return v


@api.post("/admin/normas/prazos")
async def norm_prazo(body: PrazoParamIn, admin=Depends(require_admin)):
    await db.prazo_params.update_one({"especie": body.especie}, {"$set": {**body.model_dump(), "por": admin["user_id"], "at": now_utc()}}, upsert=True)
    return {"ok": True}


class CalcIn(BaseModel):
    regra: str
    entradas: dict
    case_id: Optional[str] = None  # com caso: grava como versão nova do artefato "calculo", com memória e versão da base

    @field_validator("regra")
    @classmethod
    def _r(cls, v):
        if v not in ("media_com_teto_por_competencia", "reajuste_no_aniversario", "juros_simples_por_faixa"):
            raise ValueError("regra_invalida")
        return v


@api.post("/office/calculos")
async def office_calc(body: CalcIn, ctx=Depends(office_ctx)):
    if ctx["role"] == "apoio":
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")
    base = await _load_base()
    try:
        mem = _motor.recalcular({"regra": body.regra, "entradas": body.entradas}, base)
    except _norm.Lacuna as e:
        raise HTTPException(status_code=422, detail={"lacuna": e.serie, "faltam": e.faltam})
    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError):
        raise HTTPException(status_code=422, detail="entradas_invalidas")
    out = {"memoria": mem, "resultado": mem["resultado"], "versao_base": base.versao}
    if body.case_id:
        await _case_of(body.case_id, ctx)
        await _conflict_gate(body.case_id, ctx)
        art_id, n = await _artifact_next(ctx, body.case_id, "calculo")
        v = _repo(ctx).f({"version_id": f"vr_{uuid.uuid4().hex[:12]}", "artifact_id": art_id, "case_id": body.case_id, "artifact_type": "calculo", "version": n,
                          "content": {"regra": body.regra, "resultado": mem["resultado"]}, "memory": mem, "norm_version": base.versao, "author_id": ctx["user_id"], "created_at": now_utc()})
        v["hash"] = _version_hash(v)
        await db.artifact_versions.insert_one(dict(v))
        await _case_event(body.case_id, ctx["office_id"], "versao.gravada", v["version_id"], ctx["user_id"])
        out["versao"] = {"version_id": v["version_id"], "version": n, "hash": v["hash"]}
    return out


# ---------------------------------------------------------------- Etapas 11 e 12: indicadores do CNIS e pagamento não recebido
import indicadores as _ind  # noqa: E402
import pagamento as _pg  # noqa: E402


async def _cnis_dict() -> list:
    rows = await db.cnis_dictionary.find({}, {"_id": 0}).to_list(2000)
    return rows or [dict(d) for d in _ind.SEED]


async def _prazo_params() -> dict:
    rows = await db.prazo_params.find({}, {"_id": 0}).to_list(200)
    return {r["especie"]: r for r in rows}  # sem parâmetro carregado: lacuna, nunca dias no código


async def _calendario() -> "_norm.Calendario":
    return _norm.Calendario(await db.feriados.find({}, {"_id": 0}).to_list(5000), await db.feriados_moveis.find({}, {"_id": 0}).to_list(50),
                            await db.calendario_anos.distinct("ano"))


class IndicadoresIn(BaseModel):
    linhas: List[dict] = Field(max_length=1200)


@api.post("/office/cnis/indicadores")
async def office_cnis_indicadores(body: IndicadoresIn, ctx=Depends(office_ctx)):
    """Siglas com causa, consequência (declarada/inferida/não declarada), guia e responsável; desconhecidas em lista própria;
    pendência bloqueia a soma do ano (o tempo continua)."""
    if ctx["role"] == "apoio":
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")
    dic = await _cnis_dict()
    try:
        det = [_ind.classificar(ln.get("indicadores") or "", str(ln["competencia"])[:7], dic) for ln in body.linhas]
        return {**_ind.agrupar_por_ano(body.linhas, dic), "competencias": det, "dicionario_provisorio": not await db.cnis_dictionary.count_documents({})}
    except (KeyError, TypeError, ArithmeticError):
        raise HTTPException(status_code=422, detail="linhas_invalidas")


class PrazoIn(BaseModel):
    termo_inicial: str
    data_termo: date
    uf: Optional[str] = None
    municipio: Optional[str] = None


class PagamentoIn(BaseModel):
    devido: dict = {}
    creditado: dict = {}
    descontos: dict = {}
    fonte_completa: bool = False
    cessacao: Optional[str] = None
    retroativo: Optional[dict] = None
    prazo: Optional[PrazoIn] = None


@api.post("/office/pagamento/apurar")
async def office_pagamento_apurar(body: PagamentoIn, ctx=Depends(office_ctx)):
    if ctx["role"] == "apoio":
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")
    try:
        r = _pg.apurar(body.devido, body.creditado, body.descontos, body.fonte_completa, body.cessacao, body.retroativo)
    except (ArithmeticError, TypeError, ValueError):
        raise HTTPException(status_code=422, detail="valores_invalidos")
    if body.prazo:
        try:
            r["prazo"] = _pg.prazo_recurso(await _prazo_params(), body.prazo.termo_inicial, body.prazo.data_termo, datetime.now(TZ).date(), await _calendario(),
                                           body.prazo.uf, body.prazo.municipio)
        except _norm.Lacuna as e:
            raise HTTPException(status_code=422, detail={"lacuna": e.serie, "faltam": e.faltam})
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
    return r


# ---------------------------------------------------------------- Etapa 13: revisão do benefício (regras em revisao.py)
import revisao as _rv  # noqa: E402


class RevisaoDecisaoIn(BaseModel):
    escolha: str = Field(min_length=2, max_length=40)
    motivo: str = Field(min_length=40, max_length=2000)


class RevisaoMapaIn(BaseModel):
    dados: dict = {}
    case_id: Optional[str] = None
    decisao: Optional[RevisaoDecisaoIn] = None


@api.get("/revisao/hipoteses")
async def revisao_hipoteses(user=Depends(get_user)):
    return {"hipoteses": _rv.CATALOGO, "estados": _rv.ESTADOS, "provisorio": True}


@api.post("/office/revisao/mapa")
async def office_revisao_mapa(body: RevisaoMapaIn, ctx=Depends(office_ctx)):
    """Mapa por diferença decrescente, nunca somado; com decisão e caso, vira versão imutável (artefato mapa_revisao)."""
    if ctx["role"] == "apoio":
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")
    try:
        m = _rv.mapa(_rv.CATALOGO, body.dados, body.decisao.model_dump() if body.decisao else None)
    except (ArithmeticError, TypeError, AttributeError):
        raise HTTPException(status_code=422, detail="dados_invalidos")
    if m["concluido"] and body.case_id:
        await _case_of(body.case_id, ctx)
        await _conflict_gate(body.case_id, ctx)
        base = await _load_base()
        art_id, n = await _artifact_next(ctx, body.case_id, "mapa_revisao")
        v = _repo(ctx).f({"version_id": f"vr_{uuid.uuid4().hex[:12]}", "artifact_id": art_id, "case_id": body.case_id, "artifact_type": "mapa_revisao", "version": n,
                          "content": {"decisao": m["decisao"], "hipoteses": m["hipoteses"]}, "memory": {"entradas": body.dados, "regra": "mapa_revisao"},
                          "norm_version": base.versao, "author_id": ctx["user_id"], "created_at": now_utc()})
        v["hash"] = _version_hash(v)
        await db.artifact_versions.insert_one(dict(v))
        await _case_event(body.case_id, ctx["office_id"], "versao.gravada", v["version_id"], ctx["user_id"])
        m["versao"] = {"version_id": v["version_id"], "version": n, "hash": v["hash"]}
    return m


@api.post("/revisao/consumidor")
async def revisao_consumidor(body: RevisaoMapaIn, user=Depends(get_user)):
    """Canal do consumidor: doze hipóteses, sem campo de decisão e sem crédito na tela."""
    try:
        return _rv.canal_consumidor(body.dados)
    except (ArithmeticError, TypeError, AttributeError):
        raise HTTPException(status_code=422, detail="dados_invalidos")


# ---------------------------------------------------------------- Etapas 8, 9, 10 e 15 (regras em captura.py, leitura.py e empresa.py)
import captura as _cap  # noqa: E402
import leitura as _lt  # noqa: E402
import empresa as _emp  # noqa: E402


def _no_apoio(ctx: dict):
    if ctx["role"] == "apoio":
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")


class CapturaIn(BaseModel):
    paginas: List[dict] = Field(max_length=2000)


@api.post("/office/captura/avaliar")
async def office_captura(body: CapturaIn, ctx=Depends(office_ctx)):
    s = await _cob.saldo(db, ctx["office_id"])
    return _cap.avaliar(body.paginas, s["total"])


class PapelIn(BaseModel):
    case_id: str
    documentos: List[str] = Field(min_length=1, max_length=200)
    folhas: int = Field(ge=1, le=100000)
    entregue_por: str = Field(min_length=3, max_length=160)


@api.post("/office/papel/recebimento")
async def office_papel_receber(body: PapelIn, ctx=Depends(office_ctx)):
    """Termo de recebimento de papel (só inserção)."""
    await _case_of(body.case_id, ctx)
    doc = _repo(ctx).doc({"receipt_id": f"rp_{uuid.uuid4().hex[:12]}", **body.model_dump(), "recebido_por": ctx["user_id"], "at": now_utc().isoformat(), "devolvido": False})
    await db.paper_receipts.insert_one(dict(doc))
    doc.pop("_id", None)
    return doc


class DevolucaoIn(BaseModel):
    portoes: dict
    termo_excecao: str = ""


@api.post("/office/papel/{receipt_id}/devolucao")
async def office_papel_devolver(receipt_id: str, body: DevolucaoIn, ctx=Depends(office_ctx)):
    r = _cap.devolucao(body.portoes, body.termo_excecao)
    if not r["liberada"]:
        raise HTTPException(status_code=409, detail={"devolucao_bloqueada": r["faltam"]})
    u = await db.paper_receipts.update_one(_repo(ctx).f({"receipt_id": receipt_id, "devolvido": False}),
                                           {"$set": {"devolvido": True, "devolucao": {**body.model_dump(), **r, "por": ctx["user_id"], "at": now_utc().isoformat()}}})
    if not u.modified_count:
        raise HTTPException(status_code=404, detail="not_found")
    return r


class SensConsentIn(BaseModel):
    case_id: str
    finalidade: str = Field(min_length=10, max_length=300)
    aceite: bool
    valido_ate: Optional[str] = None


@api.post("/office/consentimento-sensivel")
async def office_sens_consent(body: SensConsentIn, ctx=Depends(office_ctx)):
    if not body.aceite:
        raise HTTPException(status_code=400, detail="consentimento_obrigatorio")
    await _case_of(body.case_id, ctx)
    doc = _repo(ctx).doc({"consent_id": f"cs_{uuid.uuid4().hex[:12]}", **body.model_dump(), "por": ctx["user_id"], "at": now_utc().isoformat()})
    await db.sensitive_consents.insert_one(dict(doc))
    return {"consent_id": doc["consent_id"]}


class LeituraIn(BaseModel):
    documento: str = "CNIS"
    leituras: dict = {}
    dado_sensivel: bool = False
    consent_id: Optional[str] = None


@api.post("/office/leitura")
async def office_leitura(body: LeituraIn, ctx=Depends(office_ctx)):
    """Leitura por âncora (48 pontos do CNIS ou 58 do PPP); dado sensível só com consentimento válido."""
    _no_apoio(ctx)
    if body.documento not in ("CNIS", "PPP_FORMAL+PPP_CONTEUDO"):
        raise HTTPException(status_code=422, detail="documento_invalido")
    if body.dado_sensivel:
        c = await db.sensitive_consents.find_one(_repo(ctx).f({"consent_id": body.consent_id or "-"}), {"_id": 0})
        if not _lt.gate_sensivel(c, datetime.now(TZ).date()):
            raise HTTPException(status_code=403, detail="consentimento_sensivel_ausente")
    return _lt.leitura(body.documento, body.leituras)


class ProvaIn(BaseModel):
    periodos: List[dict] = Field(max_length=200)


@api.post("/office/prova-substituta")
async def office_prova(body: ProvaIn, ctx=Depends(office_ctx)):
    _no_apoio(ctx)
    return _lt.mapa_prova(body.periodos)


class PppIn(BaseModel):
    periodos: List[dict] = Field(max_length=200)
    natureza: str = "imagem"
    pontos: dict = {}


@api.post("/office/ppp/analise")
async def office_ppp(body: PppIn, ctx=Depends(office_ctx)):
    _no_apoio(ctx)
    try:
        return _lt.analisar_ppp(body.periodos, body.natureza, body.pontos)
    except _lt.AgenteForaDaMatriz as e:
        raise HTTPException(status_code=422, detail={"agente_fora_da_matriz": str(e)})
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=422, detail="periodos_invalidos")


def _empresa_only(ctx: dict):
    if ctx["office"]["kind"] != "empresa":
        raise HTTPException(status_code=403, detail="so_perfil_empresa")


@api.get("/office/empresa/guia")
async def empresa_guia_get(ctx=Depends(office_ctx)):
    _empresa_only(ctx)
    return {"telas": _emp.guia_telas(), "aviso": _emp.AVISO, "desfechos": _emp.DESFECHOS}


class GuiaIn(BaseModel):
    respostas: dict = {}


@api.post("/office/empresa/guia")
async def empresa_guia_post(body: GuiaIn, ctx=Depends(office_ctx)):
    """Documento do guia de orientação: o aviso de apoio jurídico vem antes do botão de download."""
    _empresa_only(ctx)
    try:
        return _emp.documento_guia(body.respostas)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


class AuditoriaIn(BaseModel):
    estados: dict = {}


@api.post("/office/empresa/auditoria")
async def empresa_auditoria(body: AuditoriaIn, ctx=Depends(office_ctx)):
    _empresa_only(ctx)
    try:
        _emp.sanitizar(body.estados)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return _emp.auditoria(body.estados)


# ---------------------------------------------------------------- leitura automática, resultado no caso e PDF da entrega
import entrega_pdf as _pdf  # noqa: E402
from decimal import Decimal  # noqa: E402

LEITURA_IA_MAX = 15_000_000
LEITURA_SYSTEM = ("Você é um conferente técnico de documentos previdenciários para profissionais. Responda só com JSON válido, sem texto fora dele, "
                  "sem opinião jurídica e sem inventar dado que não esteja no documento.")
_LEITURA_IA_PROMPT = (
    "Você confere um documento previdenciário brasileiro ({doc}) ponto a ponto. Para CADA código abaixo, diga o estado do ponto no documento: "
    "ok (presente e correto), falha (presente com erro ou incoerência), impedido (o documento não permite conferir) ou nao_verificavel (não encontrado). "
    "Em 'ancora' copie o trecho literal curto do documento que sustenta o estado (até 120 caracteres); sem trecho, use nao_verificavel e ancora vazia. "
    "Em 'confianca' dê um número de 0 a 1. Não invente dado. Responda SOMENTE com JSON no formato "
    '{{"pontos": {{"CN-01": {{"estado": "ok", "ancora": "...", "confianca": 0.9}}}}}}.\n\nPontos:\n{pontos}')


FOTO_DICAS = {"escura": "Foto escura: procure luz clara, de frente para o documento.", "clara": "Foto estourada: evite flash e reflexo direto.",
              "contraste": "Pouco contraste: use fundo escuro e liso sob a folha branca.", "borrada": "Foto tremida: apoie o celular e toque na tela para focar.",
              "pequena": "Resolução baixa: aproxime o celular até a folha ocupar todo o quadro."}


def _qualidade_foto(data: bytes) -> dict:
    """Verificador de qualidade antes da leitura: brilho, contraste, nitidez e resolução. Sinaliza, nunca recusa."""
    from PIL import Image, ImageFilter, ImageStat
    try:
        im = Image.open(io.BytesIO(data)).convert("L")
    except Exception:
        return {"medida": False, "baixa": False, "dicas": []}
    w, h = im.size
    sm = im.copy()
    sm.thumbnail((1200, 1200))
    st = ImageStat.Stat(sm)
    brilho, contraste = st.mean[0], st.stddev[0]
    nitidez = ImageStat.Stat(sm.filter(ImageFilter.FIND_EDGES)).var[0]
    prob = [k for k, ruim in (("escura", brilho < 70), ("clara", brilho > 235), ("contraste", contraste < 35), ("borrada", nitidez < 150), ("pequena", min(w, h) < 900)) if ruim]
    return {"medida": True, "baixa": bool(prob), "dicas": [FOTO_DICAS[k] for k in prob], "brilho": round(brilho), "contraste": round(contraste),
            "nitidez": round(nitidez), "resolucao": f"{w}x{h}"}


async def _calibrados(aba: str) -> dict:
    """Pontos com descritivo: os da planilha (FECHADO/PROVISORIO) e os aprovados pela equipe na calibração automática (provisórios)."""
    out = {x["codigo"]: x for x in _bases.ativos(aba) if x.get("descricao")}
    async for c in db.bases_calibracao.find({"aba": aba, "status": "aprovado"}, {"_id": 0}):
        out.setdefault(c["codigo"], {**c, "provisorio": True})
    return out


_CALIB_PROMPT = (
    "Você calibra um protocolo de conferência de {doc} a partir de UM documento real. Para cada código abaixo (bloco e tipo de achado), "
    "proponha: 'descricao' (o que conferir, até 120 caracteres), 'rotulo_ancora' (o rótulo literal como aparece no documento), "
    "'expressao_alternativa' (outra grafia do rótulo, se houver), 'campo_destino' (nome curto do campo), 'tipo_valor' (texto, data, numero, moeda, codigo) "
    "e 'encontrado' (true só se o rótulo aparece literalmente no documento). Não invente rótulo que não esteja no documento: sem rótulo, encontrado=false e campos vazios. "
    "Responda SOMENTE JSON: {{\"pontos\": {{\"CN-01\": {{...}}}}}}.\n\nPontos:\n{pontos}")


@api.post("/admin/calibracao/propor")
async def calib_propor(file: UploadFile = File(...), documento: str = Form("CNIS"), admin=Depends(require_admin)):
    """Calibração automática: a IA propõe descritivo e âncora de cada ponto a partir de um documento real anonimizado.
    A proposta fica em quarentena; só a aprovação da equipe libera o ponto para a leitura (Manual de Carga: nada é inferido sem documento)."""
    if documento not in ("CNIS", "PPP_FORMAL+PPP_CONTEUDO"):
        raise HTTPException(status_code=422, detail="documento_invalido")
    data = await file.read()
    mime = "application/pdf" if data[:4] == b"%PDF" else (file.content_type or "").lower()
    if not data or len(data) > LEITURA_IA_MAX or not (mime == "application/pdf" or mime.startswith("image/")):
        raise HTTPException(status_code=400, detail="arquivo_invalido")
    aba = "03_protocolo_cnis" if documento == "CNIS" else "04_protocolo_ppp"
    linhas = _bases.carga()["abas"][aba]["linhas"]
    prompt = _CALIB_PROMPT.format(doc="CNIS" if documento == "CNIS" else "PPP", pontos="\n".join(f"{x['codigo']} · {x['bloco']} · {x['classe_risco']}" for x in linhas))
    texto = await run_in_threadpool(_texto_pdf, data) if mime == "application/pdf" else ""
    try:
        if len(texto.strip()) > 300:
            from emergentintegrations.llm.chat import LlmChat, UserMessage
            chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"calib_{uuid.uuid4().hex[:8]}", system_message=LEITURA_SYSTEM).with_model(*PLATFORM_MODEL)
            r = await chat.send_message(UserMessage(text=f"{prompt}\n\nDocumento:\n{texto[:80000]}"))
            raw = r.text if hasattr(r, "text") else str(r)
        else:
            raw = await _analyze_image_ai(data, mime, f"{LEITURA_SYSTEM}\n\n{prompt}")
    except Exception as e:
        logger.warning("calibracao ia falhou: %s", e)
        raise HTTPException(status_code=502, detail="calibracao_indisponivel")
    prop = _json_do_texto(raw).get("pontos") or {}
    with suppress(Exception):
        await db.bases_calibracao.create_index([("aba", ASCENDING), ("codigo", ASCENDING)], unique=True)
    amostra, n_ok = f"am_{uuid.uuid4().hex[:10]}", 0
    for x in linhas:
        p = prop.get(x["codigo"]) if isinstance(prop.get(x["codigo"]), dict) else {}
        anc = str(p.get("rotulo_ancora") or "").strip()[:120]
        if str(x.get("amostravel") or "").upper() == "NAO":  # ponto não amostrável (ex.: impedimento) não é calibrado por documento
            continue
        conferido = bool(texto)  # foto: sem texto extraído, a âncora não pode ser conferida e fica marcada para a equipe olhar
        ok = bool(p.get("encontrado")) and bool(anc) and (anc.lower()[:40] in texto.lower() if conferido else True)
        n_ok += ok
        await db.calibracao_amostras.insert_one({"amostra": amostra, "aba": aba, "codigo": x["codigo"], "casou": ok, "rotulo": anc or None, "at": now_utc(), "por": admin["user_id"]})
        if ok and not await db.bases_calibracao.find_one({"aba": aba, "codigo": x["codigo"], "status": "aprovado"}, {"_id": 1}):  # aprovado não é sobrescrito
            await db.bases_calibracao.update_one({"aba": aba, "codigo": x["codigo"]},
                                                 {"$setOnInsert": {"descricao": str(p.get("descricao") or "")[:160] or None},  # descrição estável: vale a primeira proposta
                                                  "$set": {"aba": aba, "codigo": x["codigo"], "status": "quarentena", "ancora_conferida": conferido,
                                                           "rotulo_ancora": anc, "expressao_alternativa": str(p.get("expressao_alternativa") or "")[:120] or None,
                                                           "campo_destino": str(p.get("campo_destino") or "")[:60] or None, "tipo_valor": str(p.get("tipo_valor") or "")[:20] or None,
                                                           "amostra": amostra, "at": now_utc()}}, upsert=True)
    amostraveis = sum(1 for x in linhas if str(x.get("amostravel") or "").upper() != "NAO")
    return {"amostra": amostra, "pontos": amostraveis, "propostos": n_ok, "sem_ancora": amostraveis - n_ok, "nao_amostraveis": len(linhas) - amostraveis}


@api.get("/admin/calibracao")
async def calib_list(admin=Depends(require_admin)):
    out = {}
    for aba in ("03_protocolo_cnis", "04_protocolo_ppp"):
        props = await db.bases_calibracao.find({"aba": aba}, {"_id": 0}).sort("codigo", ASCENDING).to_list(200)
        met = {m["_id"]: m async for m in db.calibracao_amostras.aggregate([{"$match": {"aba": aba}},
               {"$group": {"_id": "$codigo", "docs": {"$sum": 1}, "casou": {"$sum": {"$cond": ["$casou", 1, 0]}}}}])}
        out[aba] = {"propostas": [{**_iso_all(p), "docs": met.get(p["codigo"], {}).get("docs", 0), "casou": met.get(p["codigo"], {}).get("casou", 0)} for p in props],
                    "sem_casar_3_docs": sorted(c for c, m in met.items() if m["docs"] >= 3 and not m["casou"]),
                    "amostras": len(await db.calibracao_amostras.distinct("amostra", {"aba": aba}))}
    return out


class CalibAprovarIn(BaseModel):
    aba: str
    codigos: List[str] = Field(min_length=1, max_length=60)


@api.post("/admin/calibracao/aprovar")
async def calib_aprovar(body: CalibAprovarIn, admin=Depends(require_admin)):
    if body.aba not in ("03_protocolo_cnis", "04_protocolo_ppp"):
        raise HTTPException(status_code=422, detail="aba_invalida")
    r = await db.bases_calibracao.update_many({"aba": body.aba, "codigo": {"$in": body.codigos}, "status": "quarentena", "descricao": {"$ne": None}},
                                              {"$set": {"status": "aprovado", "aprovado_por": admin["user_id"], "aprovado_em": now_utc()}})
    return {"ok": True, "aprovados": r.modified_count}


@api.post("/admin/calibracao/rejeitar")
async def calib_rejeitar(body: CalibAprovarIn, admin=Depends(require_admin)):
    """Rejeita propostas em quarentena (o ponto volta a aguardar nova amostra). Ponto aprovado não é apagado por aqui."""
    if body.aba not in ("03_protocolo_cnis", "04_protocolo_ppp"):
        raise HTTPException(status_code=422, detail="aba_invalida")
    r = await db.bases_calibracao.delete_many({"aba": body.aba, "codigo": {"$in": body.codigos}, "status": "quarentena"})
    return {"ok": True, "rejeitados": r.deleted_count}


def _leitura_pontos(documento: str) -> list:
    return [p for p in _lt.protocolos._pontos("documental") if p["documento"] in documento.split("+")]


def _json_do_texto(raw: str) -> dict:
    a, b = (raw or "").find("{"), (raw or "").rfind("}")
    try:
        return json.loads(raw[a:b + 1]) if a >= 0 < b else {}
    except ValueError:
        return {}


def _texto_pdf(data: bytes) -> str:
    from pypdf import PdfReader
    try:
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages[:40])
    except Exception:
        return ""


@api.post("/office/leitura/ia")
async def office_leitura_ia(file: UploadFile = File(...), documento: str = Form("CNIS"), dado_sensivel: bool = Form(False),
                            consent_id: str = Form(""), ctx=Depends(office_ctx)):
    """Leitura automática: a IA sugere o estado de cada ponto com o trecho do documento. Nada é gravado: o profissional confirma na tela."""
    _no_apoio(ctx)
    if documento not in ("CNIS", "PPP_FORMAL+PPP_CONTEUDO"):
        raise HTTPException(status_code=422, detail="documento_invalido")
    if dado_sensivel:
        c = await db.sensitive_consents.find_one(_repo(ctx).f({"consent_id": consent_id or "-"}), {"_id": 0})
        if not _lt.gate_sensivel(c, datetime.now(TZ).date()):
            raise HTTPException(status_code=403, detail="consentimento_sensivel_ausente")
    data = await file.read()
    mime = (file.content_type or "").lower()
    if data[:4] == b"%PDF":
        mime = "application/pdf"
    if not data or len(data) > LEITURA_IA_MAX or not (mime == "application/pdf" or mime.startswith("image/")):
        raise HTTPException(status_code=400, detail="arquivo_invalido")
    qualidade = await run_in_threadpool(_qualidade_foto, data) if mime.startswith("image/") else None
    pts = _leitura_pontos(documento)
    aba = "03_protocolo_cnis" if documento == "CNIS" else "04_protocolo_ppp"
    calib = await _calibrados(aba)  # só ponto calibrado (descritivo + âncora aprovados) vai para a leitura
    pend = [p["codigo"] for p in pts if p["codigo"] not in calib]
    if len(pend) == len(pts):  # Manual de Carga: sem descritivo e âncora a leitura recusa com a lista do que falta (nada é inferido)
        return {"documento": documento, "aguardando_calibracao": True, "calibracao_pendente": len(pend), "faltam": pend, "sugestoes": {}, "sugeridos": 0,
                "sem_sugestao": True, "resposta_invalida": False, "qualidade_foto": qualidade,
                "aviso": "A leitura automática aguarda a calibração dos pontos (descrição e âncora) na base. Marque os pontos à mão por enquanto."}
    pts = [p for p in pts if p["codigo"] in calib]
    prompt = _LEITURA_IA_PROMPT.format(doc="CNIS" if documento == "CNIS" else "PPP", pontos="\n".join(
        f"{p['codigo']} · {calib[p['codigo']]['descricao']} · procure: {calib[p['codigo']].get('rotulo_ancora') or ''} {calib[p['codigo']].get('expressao_alternativa') or ''}" for p in pts))
    texto = await run_in_threadpool(_texto_pdf, data) if mime == "application/pdf" else ""
    natureza = "nativo" if len(texto.strip()) > 300 else "imagem"
    try:
        if natureza == "nativo":  # PDF com texto: lê o texto inteiro (até 40 páginas), mais fiel que a imagem
            from emergentintegrations.llm.chat import LlmChat, UserMessage
            chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"leit_{uuid.uuid4().hex[:8]}", system_message=LEITURA_SYSTEM).with_model(*PLATFORM_MODEL)
            r = await chat.send_message(UserMessage(text=f"{prompt}\n\nDocumento:\n{texto[:80000]}"))
            raw = r.text if hasattr(r, "text") else str(r)
        else:
            raw = await _analyze_image_ai(data, mime, f"{LEITURA_SYSTEM}\n\n{prompt}")
    except Exception as e:
        logger.warning("leitura ia falhou: %s", e)
        raise HTTPException(status_code=502, detail="leitura_indisponivel")
    lidos = (_json_do_texto(raw).get("pontos") or {})
    teto, sug = _cap.TETO[natureza], {}
    for p in pts:
        x = lidos.get(p["codigo"]) if isinstance(lidos.get(p["codigo"]), dict) else {}
        anc = str(x.get("ancora") or "").strip()[:160]
        est = x.get("estado") if (anc and x.get("estado") in _lt.ESTADOS_LEITURA) else "nao_verificavel"
        try:
            conf = min(Decimal(str(x.get("confianca", "0"))), teto) if est != "nao_verificavel" else Decimal("0")
        except ArithmeticError:
            conf = Decimal("0")
        sug[p["codigo"]] = {"estado": est, "ancora": anc if est != "nao_verificavel" else "", "confianca": str(max(conf, Decimal("0")))}
    n_sug = sum(1 for s in sug.values() if s["estado"] != "nao_verificavel")
    aba = "03_protocolo_cnis" if documento == "CNIS" else "04_protocolo_ppp"
    return {"documento": documento, "natureza": natureza, "teto_confianca": str(teto), "sugestoes": sug, "sugeridos": n_sug,
            "sem_sugestao": n_sug == 0, "resposta_invalida": not lidos, "qualidade_foto": qualidade,
            "calibracao_pendente": len(pend), "aguardando_calibracao": False,  # descritivo e âncora dos pontos ainda a preencher na base (aba 03/04)
            "aviso": "Sugestão da leitura automática. Confira cada ponto no documento antes de salvar no caso."}


TOOL_SERVICO = {"leitura_cnis": "leitura-cnis", "leitura_ppp": "leitura-cnis-ppp", "ppp_analise": "leitura-cnis-ppp", "prova_substituta": "leitura-cnis-ppp",
                "guia_empresa": "guia-orientacao-defesa", "auditoria_empresa": "auditoria-exposicao"}


def _rodar_ferramenta(ferr: str, e: dict, ctx: dict) -> dict:
    """O resultado é sempre recalculado no servidor; o que a tela mostrou não é gravado como veio."""
    if ferr in ("guia_empresa", "auditoria_empresa"):
        _empresa_only(ctx)
    if ferr == "leitura_cnis":
        return _lt.leitura("CNIS", e.get("leituras") or {})
    if ferr == "leitura_ppp":
        return _lt.leitura("PPP_FORMAL+PPP_CONTEUDO", e.get("leituras") or {})
    if ferr == "ppp_analise":
        return _lt.analisar_ppp(e["periodos"], e.get("natureza", "imagem"), e.get("pontos") or {})
    if ferr == "prova_substituta":
        return _lt.mapa_prova(e["periodos"])
    if ferr == "guia_empresa":
        return _emp.documento_guia(e.get("respostas") or {})
    _emp.sanitizar(e.get("estados") or {})
    return _emp.auditoria(e.get("estados") or {})


async def _gravar_versao(ctx: dict, case_id: str, tipo: str, content: dict, memory: Optional[dict], norm_version: str) -> dict:
    art_id, n = await _artifact_next(ctx, case_id, tipo)
    v = _repo(ctx).f({"version_id": f"vr_{uuid.uuid4().hex[:12]}", "artifact_id": art_id, "case_id": case_id, "artifact_type": tipo, "version": n,
         "content": content, "memory": memory, "norm_version": norm_version, "author_id": ctx["user_id"], "created_at": now_utc()})
    v["hash"] = _version_hash(v)
    await db.artifact_versions.insert_one(dict(v))
    await _case_event(case_id, ctx["office_id"], "versao.gravada", v["version_id"], ctx["user_id"])
    return {"version_id": v["version_id"], "artifact_id": art_id, "version": n, "hash": v["hash"]}


class FerramentaIn(BaseModel):
    ferramenta: str
    entrada: dict


@api.post("/office/cases/{case_id}/ferramentas")
async def case_tool_save(case_id: str, body: FerramentaIn, ctx=Depends(office_ctx)):
    """Grava o resultado da ferramenta como NOVA versão do caso e cobra o serviço uma vez por caso (chave caso+serviço)."""
    _no_apoio(ctx)
    servico = TOOL_SERVICO.get(body.ferramenta)
    if not servico:
        raise HTTPException(status_code=422, detail="ferramenta_invalida")
    await _case_of(case_id, ctx)
    await _conflict_gate(case_id, ctx)
    e = body.entrada or {}
    if e.get("dado_sensivel"):
        c = await db.sensitive_consents.find_one(_repo(ctx).f({"consent_id": e.get("consent_id") or "-"}), {"_id": 0})
        if not _lt.gate_sensivel(c, datetime.now(TZ).date()):
            raise HTTPException(status_code=403, detail="consentimento_sensivel_ausente")
    try:
        res = _rodar_ferramenta(body.ferramenta, e, ctx)
    except _lt.AgenteForaDaMatriz as x:
        raise HTTPException(status_code=422, detail={"agente_fora_da_matriz": str(x)})
    except ValueError as x:
        raise HTTPException(status_code=422, detail=str(x) or "entrada_invalida")
    except (KeyError, TypeError):
        raise HTTPException(status_code=422, detail="entrada_invalida")
    perfil = {"empresa": "empresa", "contabil": "contabil"}.get(ctx["office"]["kind"], "escritorio")
    if perfil == "empresa" and _emp.servico_de_beneficio(servico):
        raise HTTPException(status_code=403, detail="servico_de_beneficio_do_trabalhador")
    funcoes = len(e.get("funcoes") or []) if body.ferramenta == "auditoria_empresa" else 0
    key = f"caso:{case_id}:{servico}"
    await _cob.garantir_boas_vindas(db, ctx["office_id"])
    try:
        cons = ({"key": key, "status": "isento", "servico": servico, "creditos": 0, "repetido": False} if ctx.get("isento")  # conta interna: sem custo
                else await _cob.consumir(db, ctx["office_id"], key, servico, False, False, ctx["user_id"], perfil, funcoes))
    except KeyError:
        raise HTTPException(status_code=422, detail="servico_fora_do_catalogo_do_perfil")
    except PermissionError:
        raise HTTPException(status_code=403, detail="servico_bloqueado")
    except LookupError:
        raise HTTPException(status_code=409, detail="servico_provisorio")
    except _cob.SaldoInsuficiente:
        raise HTTPException(status_code=402, detail="saldo_insuficiente")
    base = await _load_base()
    content = {"ferramenta": body.ferramenta, "titulo": _pdf.TITULOS[body.ferramenta], "resultado": res}
    memory = {"entrada": e, "regra": f"{body.ferramenta} (servidor)", "servico": servico, "consumo_key": key}
    try:
        ver = await _gravar_versao(ctx, case_id, "documento_cliente" if body.ferramenta == "guia_empresa" else "analise", content, memory, base.versao)
    except Exception:
        if cons.get("status") == "debitado" and not cons.get("repetido"):  # falha ao gravar: devolve o crédito cobrado agora
            with suppress(Exception):
                await _cob.estornar(db, ctx["office_id"], "falha_tecnica", consumo_key=key)
        raise
    return {"versao": ver, "resultado": res, "cobranca": {"servico": servico, "creditos": 0 if cons.get("repetido") else cons.get("creditos", 0),
                                                          "ja_cobrado_no_caso": bool(cons.get("repetido"))}}


async def _marca(office: dict) -> tuple:
    """Logo e cor só com a taxa de marca própria ativa."""
    sub = await db.subscriptions.find_one({"office_id": office["office_id"]}, {"_id": 0, "marca_propria": 1}) or {}
    if not sub.get("marca_propria"):
        return None, None, False
    logo = None
    if office.get("brand_logo_path"):
        with suppress(Exception):
            logo = (await run_in_threadpool(_get_object_sync, office["brand_logo_path"]))[0]
    return logo, office.get("brand_color"), True


def _imagem_valida(data: bytes) -> bool:
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
            return im.format in ("PNG", "JPEG")
    except Exception:
        return False


@api.get("/office/marca")
async def office_brand_get(ctx=Depends(office_ctx)):
    _, _, ativa = await _marca(ctx["office"])
    return {"ativa": ativa, "cor": ctx["office"].get("brand_color"), "tem_logo": bool(ctx["office"].get("brand_logo_path")), "nome": ctx["office"]["name"]}


class MarcaIn(BaseModel):
    cor: Optional[str] = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")


@api.post("/office/marca")
async def office_brand_set(body: MarcaIn, ctx=Depends(office_ctx)):
    _office_owner(ctx)
    await db.offices.update_one({"office_id": ctx["office_id"]}, {"$set": {"brand_color": body.cor}})
    return {"ok": True}


@api.post("/office/marca/logo")
async def office_brand_logo(file: UploadFile = File(...), ctx=Depends(office_ctx)):
    _office_owner(ctx)
    data = await file.read()
    if not data or len(data) > 3_000_000 or not _imagem_valida(data):
        raise HTTPException(status_code=400, detail="logo_invalida")
    path = f"{APP_NAME}/office_logos/{ctx['office_id']}/{uuid.uuid4().hex[:8]}"
    await run_in_threadpool(_put_object_sync, path, data, file.content_type or "image/png")
    await db.offices.update_one({"office_id": ctx["office_id"]}, {"$set": {"brand_logo_path": path}})
    return {"ok": True}


@api.post("/office/versions/{version_id}/pdf-link")
async def version_pdf_link(version_id: str, ctx=Depends(office_ctx)):
    """Link de download de uso curto (5 minutos), para abrir o PDF no navegador ou no celular sem levar a sessão na URL."""
    _no_apoio(ctx)
    v = await db.artifact_versions.find_one(_repo(ctx).f({"version_id": version_id}), {"_id": 0, "case_id": 1, "content.ferramenta": 1})
    if not v or not (v.get("content") or {}).get("ferramenta"):
        raise HTTPException(status_code=404, detail="not_found")
    await _conflict_gate(v["case_id"], ctx)
    t = jwt.encode({"v": version_id, "o": ctx["office_id"], "u": ctx["user_id"], "aud": "pdf_entrega", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                   JWT_SECRET, algorithm="HS256")
    return {"url": f"/api/office/pdf/{t}"}


@api.get("/office/pdf/{ticket}")
async def version_pdf(ticket: str):
    try:
        t = jwt.decode(ticket, JWT_SECRET, algorithms=["HS256"], audience="pdf_entrega")
    except jwt.PyJWTError:
        raise HTTPException(status_code=403, detail="link_expirado")
    v = await db.artifact_versions.find_one({"version_id": t["v"], "office_id": t["o"]}, {"_id": 0})
    off = await db.offices.find_one({"office_id": t["o"], "active": True}, {"_id": 0})
    if not v or not off:
        raise HTTPException(status_code=404, detail="not_found")
    c = v.get("content") or {}
    logo, cor, _ = await _marca(off)
    aviso = _emp.AVISO if c.get("ferramenta") in ("guia_empresa", "auditoria_empresa") else \
        "Insumo técnico conferível para o profissional responsável. Não é parecer jurídico e não garante resultado."
    pdf = await run_in_threadpool(_pdf.gerar, off["name"], c.get("titulo") or "Relatório", aviso, _pdf.blocos_de(c.get("ferramenta"), c.get("resultado") or {}),
                                  {"versao": v["version"], "base": v["norm_version"], "hash": v["hash"], "data": datetime.now(TZ).strftime("%d/%m/%Y %H:%M")}, logo, cor)
    await db.deliveries.insert_one({"office_id": t["o"], "artifact_id": v["artifact_id"], "version": v["version"], "version_id": v["version_id"],
                                    "at": now_utc(), "by": t["u"], "formato": "pdf"})
    import unicodedata
    nome = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", (c.get("titulo") or "relatorio").lower()).encode("ascii", "ignore").decode()).strip("-")
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nome}-v{v["version"]}.pdf"'})


# ---------------------------------------------------------------- Etapa 14: conflito de interesses e encaminhamento (regra em conflito.py)
import conflito as _conf  # noqa: E402
import zipfile as _zip  # noqa: E402

CONFLICT_DECISIONS = ("seguir", "recusar", "encaminhar")


class CasePartyIn(BaseModel):
    documento: Optional[str] = Field(None, max_length=30)  # CNPJ ou CPF da empresa/parte
    nome: Optional[str] = Field(None, max_length=160)
    grupo: Optional[str] = Field(None, max_length=120)  # grupo econômico
    inicio: Optional[str] = None  # período do vínculo (AAAA-MM-DD); vazio = desconhecido
    fim: Optional[str] = None
    papel: str = "parte_contraria"

    @field_validator("documento")
    @classmethod
    def _doc(cls, v):
        d = re.sub(r"\D", "", v or "")
        if v and len(d) not in (11, 14):
            raise ValueError("documento_invalido")  # CNPJ (14) ou CPF (11); vazio continua aceito como dado ausente
        return v

    @field_validator("inicio", "fim")
    @classmethod
    def _data(cls, v):
        if v:
            try:
                date.fromisoformat(v)
            except ValueError:
                raise ValueError("data_invalida")
        return v or None

    @field_validator("papel")
    @classmethod
    def _p(cls, v):
        if v not in ("cliente", "parte_contraria"):
            raise ValueError("papel_invalido")
        return v


class ConflictDecisionIn(BaseModel):
    decisao: str
    motivo: str = Field(min_length=40, max_length=2000)  # motivo obrigatório, mínimo de 40 caracteres

    @field_validator("decisao")
    @classmethod
    def _d(cls, v):
        if v not in CONFLICT_DECISIONS:
            raise ValueError("decisao_invalida")
        return v


def _conflict_hash(r: dict) -> str:
    return _hmac(_canon({k: r.get(k) for k in ("office_id", "seq", "case_id", "autor", "at", "tipo", "chave", "decisao", "motivo", "prev_hash")}))


async def _case_conflict(case_id: str, office_id: str) -> dict:
    """Classifica o caso contra as partes dos outros casos do escritório (índices por raiz e por grupo; nunca varre a coleção)."""
    mine = await db.case_parties.find({"office_id": office_id, "case_id": case_id}, {"_id": 0}).to_list(50)
    gatilhos, tipo = [], "nenhum"
    for p in mine:
        oposto = "cliente" if p["papel"] == "parte_contraria" else "parte_contraria"
        ors = ([{"raiz": p["raiz"]}] if p.get("raiz") else []) + ([{"grupo_n": p["grupo_n"]}] if p.get("grupo_n") else [])
        others = await db.case_parties.find({"office_id": office_id, "case_id": {"$ne": case_id}, "papel": oposto, "$or": ors}, {"_id": 0}).limit(200).to_list(200) if ors else []
        c = _conf.classificar(p, others)
        gatilhos += c["gatilhos"]
        tipo = max(tipo, c["tipo"], key=lambda t: _conf.ORDEM[t])
    chave = _hashlib.sha256(_canon(sorted(f"{g['tipo']}|{g['chave']}|{g['case_id']}" for g in gatilhos)).encode()).hexdigest()[:24] if gatilhos else None
    dec = await db.conflict_log.find_one({"office_id": office_id, "case_id": case_id, "chave": chave}, {"_id": 0}, sort=[("seq", DESCENDING)]) if chave else None
    return {"tipo": tipo, "gatilhos": gatilhos, "chave": chave, "decisao": (dec or {}).get("decisao"), "decidido_em": (dec or {}).get("at")}


async def _conflict_gate(case_id: str, ctx: dict, encaminhar: bool = False):
    """Bloqueio no servidor antes do conteúdo: confirmado nunca segue; potencial exige decisão registrada."""
    c = await _case_conflict(case_id, ctx["office_id"])
    if c["tipo"] == "nenhum":
        return c
    ok = c["decisao"] == "encaminhar" if (encaminhar or c["tipo"] == "confirmado") else c["decisao"] in ("seguir", "encaminhar")
    if c["tipo"] == "confirmado" and not encaminhar:
        ok = False
    if not ok:
        raise HTTPException(status_code=423, detail={"conflito": c["tipo"], "decisao": c["decisao"], "chave": c["chave"]})
    return c


@api.post("/office/cases/{case_id}/parties")
async def case_party_add(case_id: str, body: CasePartyIn, ctx=Depends(office_ctx)):
    """Parte do caso (empresa, raiz do documento, grupo e período). Dado mínimo: o documento fica só mascarado."""
    await _case_of(case_id, ctx)
    doc = _repo(ctx).doc({"party_id": f"pt_{uuid.uuid4().hex[:12]}", "case_id": case_id, "raiz": _conf.raiz(body.documento), "documento_mascarado": _conf.mascarar(body.documento),
                          "nome": (body.nome or "").strip() or None, "grupo": (body.grupo or "").strip() or None, "grupo_n": (body.grupo or "").strip().lower() or None,
                          "inicio": body.inicio or None, "fim": body.fim or None, "papel": body.papel, "created_by": ctx["user_id"], "created_at": now_utc()})
    await db.case_parties.insert_one(dict(doc))
    return {"party_id": doc["party_id"], "conflito": await _case_conflict(case_id, ctx["office_id"])}


@api.get("/office/cases/{case_id}/conflito")
async def case_conflict_get(case_id: str, ctx=Depends(office_ctx)):
    """Consulta que o app faz ANTES de abrir o conteúdo do caso."""
    await _case_of(case_id, ctx)
    c = await _case_conflict(case_id, ctx["office_id"])
    allowed = [] if c["tipo"] == "nenhum" else ["recusar", "encaminhar"] if c["tipo"] == "confirmado" else list(CONFLICT_DECISIONS)
    return {**c, "decisoes_permitidas": allowed, "pode_abrir": c["tipo"] == "nenhum" or (c["tipo"] == "potencial" and c["decisao"] in ("seguir", "encaminhar"))}


@api.post("/office/cases/{case_id}/conflito/decisao")
async def case_conflict_decide(case_id: str, body: ConflictDecisionIn, ctx=Depends(office_ctx)):
    """Registro imutável e encadeado (só inserção; não existe rota de edição ou exclusão)."""
    if ctx["role"] not in ("proprietario", "advogado", "compliance"):
        raise HTTPException(status_code=403, detail="sem_permissao")
    await _case_of(case_id, ctx)
    c = await _case_conflict(case_id, ctx["office_id"])
    if c["tipo"] == "nenhum":
        raise HTTPException(status_code=409, detail="sem_conflito")
    if c["tipo"] == "confirmado" and body.decisao == "seguir":
        raise HTTPException(status_code=409, detail="conflito_confirmado_nao_segue")
    hid = f"conf:{ctx['office_id']}"
    for _ in range(50):
        head = await db.case_heads.find_one({"_id": hid}) or {"seq": 0, "hash": None}
        r = _repo(ctx).doc({"record_id": f"cf_{uuid.uuid4().hex[:12]}", "seq": head["seq"] + 1, "case_id": case_id, "autor": ctx["user_id"], "at": now_utc().isoformat(),
                            "tipo": c["tipo"], "chave": c["chave"], "gatilhos": c["gatilhos"], "decisao": body.decisao, "motivo": body.motivo.strip(), "prev_hash": head["hash"]})
        r["hash"] = _conflict_hash(r)
        try:
            if head["seq"] == 0:
                await db.case_heads.insert_one({"_id": hid, "seq": 1, "hash": r["hash"]})
            elif not (await db.case_heads.update_one({"_id": hid, "seq": head["seq"]}, {"$set": {"seq": r["seq"], "hash": r["hash"]}})).modified_count:
                await asyncio.sleep(0.005)
                continue
        except DuplicateKeyError:
            continue
        await db.conflict_log.insert_one(dict(r))
        return {"record_id": r["record_id"], "seq": r["seq"], "hash": r["hash"], "decisao": r["decisao"]}
    raise HTTPException(status_code=503, detail="concorrencia_tente_de_novo")


async def verificar_conflitos(office_id: str) -> dict:
    """Mesma verificação de cadeia da coleção de versão: sequência, encadeamento e código de cada registro."""
    achados, prev, esperado, n = [], None, 1, 0
    async for r in db.conflict_log.find({"office_id": office_id}, {"_id": 0}).sort("seq", ASCENDING).limit(10000):
        n += 1
        if r["seq"] != esperado:
            achados.append({"tipo": "numero_fora_de_sequencia", "numero": r["seq"]})
        if r.get("prev_hash") != prev:
            achados.append({"tipo": "cadeia_quebrada", "numero": r["seq"]})
        if _conflict_hash(r) != r.get("hash"):
            achados.append({"tipo": "hash_divergente", "numero": r["seq"]})
        prev, esperado = r.get("hash"), r["seq"] + 1
    head = await db.case_heads.find_one({"_id": f"conf:{office_id}"}) or {}
    if n and head.get("hash") != prev:
        achados.append({"tipo": "ultimo_removido", "numero": n})
    return {"conferidos": n, "estado": "adulterado" if achados else "integro", "achados": achados}


@api.get("/office/conflicts/verify")
async def office_conflicts_verify(ctx=Depends(office_ctx)):
    return await verificar_conflitos(ctx["office_id"])


@api.get("/office/conflicts/audit")
async def office_conflicts_audit(user_id: Optional[str] = None, desde: Optional[str] = None, ate: Optional[str] = None, limit: int = 100, ctx=Depends(office_ctx)):
    """Auditoria por escritório, usuário e período; sempre com limite e ordem estável."""
    if ctx["role"] not in ("proprietario", "compliance"):
        raise HTTPException(status_code=403, detail="sem_permissao")
    q = _repo(ctx).f({**({"autor": user_id} if user_id else {})})
    if desde or ate:
        q["at"] = {**({"$gte": desde} if desde else {}), **({"$lte": ate + "T23:59:59"} if ate else {})}
    rows = await db.conflict_log.find(q, {"_id": 0}).sort("seq", ASCENDING).limit(max(1, min(limit, 200))).to_list(200)
    return {"registros": rows, "limite": max(1, min(limit, 200))}


class ShareConsentIn(BaseModel):
    titular_nome: str = Field(min_length=3, max_length=160)
    destinatario: str = Field(min_length=3, max_length=160)
    finalidade: str = Field(min_length=10, max_length=500)
    aceite: bool


@api.post("/office/cases/{case_id}/consent")
async def case_share_consent(case_id: str, body: ShareConsentIn, ctx=Depends(office_ctx)):
    """Consentimento de compartilhamento (Lei 13.709/2018), registrado antes da geração do pacote."""
    if not body.aceite:
        raise HTTPException(status_code=400, detail="consentimento_obrigatorio")
    await _case_of(case_id, ctx)
    doc = _repo(ctx).doc({"consent_id": f"sc_{uuid.uuid4().hex[:12]}", "case_id": case_id, "titular_nome": body.titular_nome.strip(), "destinatario": body.destinatario.strip(),
                          "finalidade": body.finalidade.strip(), "base_legal": "Lei 13.709/2018, art. 7º, I (consentimento)", "registrado_por": ctx["user_id"], "at": now_utc().isoformat()})
    await db.share_consents.insert_one(dict(doc))
    return {"consent_id": doc["consent_id"]}


class PackageIn(BaseModel):
    consent_id: str
    itens: Optional[List[str]] = None  # tipos de artefato escolhidos; vazio = todos
    validade_horas: int = Field(72, ge=1, le=168)


def _hmac_eq(a, b) -> bool:
    import hmac as _hm
    return isinstance(a, str) and _hm.compare_digest(a, b)


def _pkg_sig(m: dict) -> str:
    """Assinatura da plataforma (HMAC): quem altera o pacote e recalcula os SHA-256 não consegue refazer a assinatura."""
    return _hmac(_canon({k: m.get(k) for k in ("case_id", "titulo", "consent_id", "gerado_em", "sha256_conjunto")}))


def _build_package(case: dict, vs: list, consent: dict) -> tuple:
    files = {}
    for v in vs:
        base = f"{v['artifact_type']}_v{v['version']}.json"
        files[f"artefatos/{base}"] = _canon({k: v.get(k) for k in ("version_id", "case_id", "artifact_type", "version", "content", "norm_version", "author_id", "hash")}).encode()
        files[f"memoria/{base}"] = _canon({"version_id": v["version_id"], "memory": v.get("memory")}).encode()
    files["documentos/consentimento.json"] = _canon(consent).encode()
    arquivos = [{"nome": n, "sha256": _hashlib.sha256(b).hexdigest()} for n, b in sorted(files.items())]
    manifest = {"case_id": case["case_id"], "titulo": case.get("title"), "consent_id": consent["consent_id"], "gerado_em": now_utc().isoformat(),
                "arquivos": arquivos, "sha256_conjunto": _hashlib.sha256(_canon(arquivos).encode()).hexdigest()}
    manifest["assinatura"] = _pkg_sig(manifest)
    buf = io.BytesIO()
    with _zip.ZipFile(buf, "w", _zip.ZIP_DEFLATED) as z:
        for n, b in files.items():
            z.writestr(n, b)
        z.writestr("manifesto.json", _canon(manifest))
        z.writestr("LEIA-ME.txt", "Pacote de encaminhamento do Aposentei!.\nO manifesto.json traz o hash SHA-256 de cada arquivo e do conjunto.\n"
                                  "Na importação, qualquer hash divergente interrompe o processo. A importação cria versões novas, com a origem registrada; nada é sobrescrito.\n")
    return buf.getvalue(), manifest


@api.post("/office/cases/{case_id}/package")
async def case_package(case_id: str, body: PackageIn, ctx=Depends(office_ctx)):
    """Gera o pacote (documentos, artefatos, memória, manifesto e leia-me) e um link de uso único com prazo."""
    if ctx["role"] not in SENSITIVE_ROLES:
        raise HTTPException(status_code=403, detail="sem_permissao")
    case = await _case_of(case_id, ctx)
    consent = await db.share_consents.find_one(_repo(ctx).f({"consent_id": body.consent_id, "case_id": case_id}), {"_id": 0, "office_id": 0})
    if not consent:
        raise HTTPException(status_code=400, detail="consentimento_obrigatorio")
    await _conflict_gate(case_id, ctx, encaminhar=True)
    chk = await _case_integrity(case_id)
    if not chk["ok"]:
        raise HTTPException(status_code=409, detail={"integridade": chk["falhas"]})
    q = _repo(ctx).f({"case_id": case_id, **({"artifact_type": {"$in": body.itens}} if body.itens else {})})
    vs = await db.artifact_versions.find(q, {"_id": 0}).sort([("artifact_type", ASCENDING), ("version", ASCENDING)]).to_list(500)
    data, manifest = _build_package(case, vs, consent)
    tok = pysecrets.token_urlsafe(24)
    path = f"{APP_NAME}/pacotes/{ctx['office_id']}/{tok[:12]}.zip"
    await run_in_threadpool(_put_object_sync, path, data, "application/zip")
    await db.share_links.insert_one({"token": tok, "office_id": ctx["office_id"], "case_id": case_id, "storage_path": path, "used": False, "consent_id": body.consent_id,
                                     "titulo": case.get("title"), "expires_at": now_utc() + timedelta(hours=body.validade_horas), "created_by": ctx["user_id"], "created_at": now_utc()})
    return {"token": tok, "link": f"/api/share/{tok}", "expira_em": (now_utc() + timedelta(hours=body.validade_horas)).isoformat(), "manifesto": manifest}


@api.get("/share/{token}")
async def share_download(token: str):
    """Link de uso único com prazo: a primeira abertura consome o link."""
    lk = await db.share_links.find_one_and_update({"token": token, "used": False, "expires_at": {"$gt": now_utc()}}, {"$set": {"used": True, "used_at": now_utc()}})
    if not lk:
        raise HTTPException(status_code=404, detail="link_invalido_ou_usado")
    data, _ = await run_in_threadpool(_get_object_sync, lk["storage_path"])
    return Response(content=data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="pacote_{lk["case_id"]}.zip"'})


def _read_package(data: bytes) -> tuple:
    try:
        z = _zip.ZipFile(io.BytesIO(data))
        names = set(z.namelist())
        manifest = json.loads(z.read("manifesto.json"))
    except Exception:
        raise HTTPException(status_code=422, detail="pacote_invalido")
    if "documentos/consentimento.json" not in names or not manifest.get("consent_id"):
        raise HTTPException(status_code=422, detail="pacote_sem_consentimento")
    arqs = manifest.get("arquivos")
    if not isinstance(arqs, list) or any(not isinstance(f, dict) or not isinstance(f.get("nome"), str) or not isinstance(f.get("sha256"), str) for f in arqs):
        raise HTTPException(status_code=422, detail="manifesto_invalido")
    for f in arqs:
        if f["nome"] not in names or _hashlib.sha256(z.read(f["nome"])).hexdigest() != f["sha256"]:
            raise HTTPException(status_code=422, detail={"hash_divergente": f["nome"]})
    if _hashlib.sha256(_canon(manifest.get("arquivos") or []).encode()).hexdigest() != manifest.get("sha256_conjunto"):
        raise HTTPException(status_code=422, detail={"hash_divergente": "manifesto.json"})
    if not _hmac_eq(manifest.get("assinatura"), _pkg_sig(manifest)):
        raise HTTPException(status_code=422, detail={"hash_divergente": "manifesto.json", "motivo": "assinatura_invalida"})
    listed = {f["nome"] for f in manifest["arquivos"]}
    if any(n.startswith(("artefatos/", "memoria/", "documentos/")) and n not in listed for n in names):
        raise HTTPException(status_code=422, detail="arquivo_fora_do_manifesto")
    consent = json.loads(z.read("documentos/consentimento.json"))
    if consent.get("consent_id") != manifest["consent_id"]:
        raise HTTPException(status_code=422, detail="pacote_sem_consentimento")
    try:
        arts = [json.loads(z.read(n)) for n in sorted(listed) if n.startswith("artefatos/")]
        mems = {m["version_id"]: m.get("memory") for m in (json.loads(z.read(n)) for n in listed if n.startswith("memoria/"))}
    except Exception:
        raise HTTPException(status_code=422, detail="pacote_invalido")
    if not arts:
        raise HTTPException(status_code=422, detail="pacote_vazio")
    for a in arts:  # o código de origem de cada versão também precisa bater
        if not _hmac_eq(a.get("hash"), _version_hash({**a, "memory": mems.get(a.get("version_id"))})):
            raise HTTPException(status_code=422, detail={"hash_divergente": f"artefatos/{a.get('artifact_type')}_v{a.get('version')}.json"})
    return manifest, arts, mems


@api.post("/office/import")
async def office_import(file: UploadFile = File(...), case_id: Optional[str] = Form(None), ctx=Depends(office_ctx)):
    """Importa o pacote conferindo o manifesto e continua do ponto: cria versões NOVAS com a origem registrada; nunca sobrescreve."""
    if ctx["role"] not in SENSITIVE_ROLES:
        raise HTTPException(status_code=403, detail="sem_permissao")
    manifest, arts, mems = _read_package(await file.read())
    if case_id:
        await _case_of(case_id, ctx)
        await _conflict_gate(case_id, ctx)
    else:
        case_id = f"cs_{uuid.uuid4().hex[:12]}"
        await db.office_cases.insert_one(_repo(ctx).doc({"case_id": case_id, "title": f"{manifest.get('titulo') or 'Caso'} (importado)", "client_id": None,
                                                          "created_by": ctx["user_id"], "created_at": now_utc(), "origem": {"case_id": manifest["case_id"], "consent_id": manifest["consent_id"]}}))
        await _case_event(case_id, ctx["office_id"], "caso.importado", manifest["case_id"], ctx["user_id"])
    out = []
    for a in arts:
        if a.get("artifact_type") not in ARTIFACT_TYPES:
            continue
        art_id, n = await _artifact_next(ctx, case_id, a["artifact_type"])
        content = {**(a.get("content") or {}), "_origem": {"case_id": a.get("case_id"), "version_id": a.get("version_id"), "versao": a.get("version"), "hash": a.get("hash"),
                                                           "consent_id": manifest["consent_id"]}}
        v = _repo(ctx).f({"version_id": f"vr_{uuid.uuid4().hex[:12]}", "artifact_id": art_id, "case_id": case_id, "artifact_type": a["artifact_type"], "version": n,
                          "content": content, "memory": mems.get(a.get("version_id")), "norm_version": a.get("norm_version") or "importado", "author_id": ctx["user_id"], "created_at": now_utc()})
        v["hash"] = _version_hash(v)
        await db.artifact_versions.insert_one(dict(v))
        await _case_event(case_id, ctx["office_id"], "versao.gravada", v["version_id"], ctx["user_id"])
        out.append({"version_id": v["version_id"], "artifact_type": v["artifact_type"], "version": n, "origem": a.get("version_id")})
    return {"case_id": case_id, "versoes": out}


# ---------------------------------------------------------------- Etapa 7: cobrança, consumo e estorno (regras em cobranca.py)
import cobranca as _cob  # noqa: E402
import catalogo as _cat  # noqa: E402


class ServicoPedidoIn(BaseModel):
    forma: str = Field(default="PIX", pattern=r"^(PIX|BOLETO|CREDIT_CARD)$")
    periodicidade: str = Field(default="mensal", pattern=r"^(mensal|anual)$")


@api.post("/servicos/{slug}/pedido")
async def servico_pedido(slug: str, body: ServicoPedidoIn, user=Depends(get_user)):
    """Link de serviço do aplicativo leva ao pagamento: preço em real do catálogo do consumidor, forma escolhida pelo cliente."""
    item = next((i for i in _cat.vitrine(_cob.CATALOGO) if i["slug"] == slug), None)
    if not item:
        raise HTTPException(status_code=404, detail="servico_inexistente")
    cent = (item.get("preco_anual_centavos") if body.periodicidade == "anual" else item.get("preco_mensal_centavos")) if item.get("modelo") == "assinatura" else item.get("preco_centavos")
    pid = f"sp_{uuid.uuid4().hex[:12]}"
    doc = {"pedido_id": pid, "user_id": user["user_id"], "slug": slug, "nome": item["nome"], "centavos": int(cent or 0), "forma": body.forma,
           "periodicidade": body.periodicidade if item.get("modelo") == "assinatura" else None, "status": "aguardando_pagamento", "created_at": now_utc()}
    if "admin" in (user.get("role"), user.get("real_role")) or not cent:  # conta interna ou serviço gratuito: liberado sem cobrança
        doc.update({"status": "pago", "isento": "admin" in (user.get("role"), user.get("real_role"))})
        await db.servico_pedidos.insert_one(dict(doc))
        return _iso_all(doc)
    if not user.get("cpf"):
        raise HTTPException(status_code=422, detail="cpf_obrigatorio")
    try:
        cust = await _asaas_customer(user)
        pay = await _asaas("POST", "/payments", {"customer": cust, "billingType": body.forma, "value": round(cent / 100, 2), "externalReference": f"servico:{pid}",
                                                 "dueDate": (now_utc() + timedelta(days=3)).date().isoformat(), "description": f"Aposentei! - {item['nome']}"})
        doc.update({"payment_id": pay.get("id"), "invoice_url": pay.get("invoiceUrl")})
    except HTTPException:
        raise
    except Exception:
        doc["status"] = "aguardando_link"  # sem provedor agora: a equipe envia o link de pagamento
    await db.servico_pedidos.insert_one(dict(doc))
    return _iso_all(doc)


@api.get("/catalogo")
async def catalogo_get(perfil: str = "consumidor", user=Depends(get_user)):
    """Consumidor vê preço e nunca crédito; escritório/empresa veem crédito e nunca preço de varejo; contábil é estrutura provisória."""
    c = _cob.CATALOGO
    if perfil == "consumidor":
        return {"perfil": perfil, "itens": _cat.vitrine(c)}
    if perfil in ("escritorio", "empresa"):
        return {"perfil": perfil, "itens": _cat.prateleira(c, perfil), **({"faixas_planos": _cat.faixas_planos(_cob.PLANOS), "grupos": _cat.grupos(c, perfil)} if perfil == "escritorio" else {})}
    if perfil == "contabil":  # 11 de 17: os 6 bloqueados não aparecem e a rota de consumo recusa (403)
        return {"perfil": perfil, "itens": _cat.prateleira(c, "contabil"), "grupos": _cat.grupos(c, "contabil"), "provisorio": any(x["provisorio"] for x in c["contabil"])}
    raise HTTPException(status_code=404, detail="perfil_inexistente")


class BillingOrderIn(BaseModel):
    plano: Optional[str] = None
    forma: str = Field(default="UNDEFINED", pattern=r"^(PIX|BOLETO|CREDIT_CARD|UNDEFINED)$")
    periodicidade: str = "mensal"
    marca_propria: bool = False
    ia: bool = False
    assentos_extra: int = Field(0, ge=0, le=50)
    pacote_creditos: int = Field(0, ge=0, le=500)

    @field_validator("plano")
    @classmethod
    def _p(cls, v):
        if v is not None and v not in _cob.PLANOS:
            raise ValueError("plano_invalido")
        return v

    @field_validator("periodicidade")
    @classmethod
    def _per(cls, v):
        if v not in ("mensal", "anual"):
            raise ValueError("periodicidade_invalida")
        return v


class ConsumeIn(BaseModel):
    key: str = Field(min_length=8, max_length=120)
    servico: str
    rascunho: bool = False
    reaproveita_versao_id: Optional[str] = None
    funcoes: int = Field(0, ge=0, le=100000)  # auditoria de exposição: regra condicional acima de 50 funções

    @field_validator("servico")
    @classmethod
    def _s(cls, v):
        if v not in _cob.CUSTOS and not v.startswith("contabil-"):
            raise ValueError("servico_invalido")
        return v


class RefundIn(BaseModel):
    motivo: str
    grant_id: Optional[str] = None
    consumo_key: Optional[str] = None

    @field_validator("motivo")
    @classmethod
    def _m(cls, v):
        if v not in _cob.MOTIVOS:
            raise ValueError("motivo_invalido")
        return v


class OfficeAiIn(BaseModel):
    pergunta: str = Field(min_length=3, max_length=2000)


def _billing_reader(ctx: dict):
    if ctx["role"] not in ("proprietario", "contabil", "compliance"):
        raise HTTPException(status_code=403, detail="sem_permissao")


def _iso_all(r: dict) -> dict:
    return {k: (_aware(v).isoformat() if isinstance(v, datetime) else v) for k, v in r.items()}


@api.get("/office/billing")
async def office_billing(ctx=Depends(office_ctx)):
    """Saldo por tipo, assinatura, fatura com linhas separadas e últimos consumos (o escritório vê crédito; o consumidor nunca)."""
    _billing_reader(ctx)
    await _cob.garantir_boas_vindas(db, ctx["office_id"])
    s = await _cob.saldo(db, ctx["office_id"])
    sub = await db.subscriptions.find_one({"office_id": ctx["office_id"]}, {"_id": 0}) or {}
    cons = await db.consumos.find(_repo(ctx).f(), {"_id": 0}).sort("at", DESCENDING).limit(50).to_list(50)
    orders = await db.billing_orders.find(_repo(ctx).f(), {"_id": 0}).sort("created_at", DESCENDING).limit(20).to_list(20)
    fat = await _cob.fatura(db, ctx["office_id"])
    for c in fat["ciclos"]:
        c["linhas"] = [_iso_all(x) for x in c["linhas"]]
    return {"saldo": {"total": s["total"], "por_tipo": s["por_tipo"], "concessoes": [_iso_all(g) for g in s["concessoes"]]},
            "assinatura": _iso_all(sub), "consumos": [_iso_all(c) for c in cons], "pedidos": [_iso_all(o) for o in orders], "fatura": fat,
            "catalogo": {"planos": _cob.PLANOS, "taxas": {k: {"nome": v[0], "valor": v[1]} for k, v in _cob.TAXAS.items()}, "credito_avulso": _cob.CREDITO_AVULSO,
                         "pacotes": _cob.PACOTES, "prateleira": _cat.prateleira(_cob.CATALOGO, "empresa" if ctx["office"]["kind"] == "empresa" else "escritorio"),
                         "faixas_planos": _cat.faixas_planos(_cob.PLANOS)}}


@api.post("/office/billing/orders")
async def office_billing_order(body: BillingOrderIn, ctx=Depends(office_ctx)):
    """Pedido de plano, taxas e pacote. Os créditos só entram com o pagamento confirmado."""
    _office_owner(ctx)
    itens = _cob.montar_itens(body.plano, body.periodicidade, body.marca_propria, body.ia, body.assentos_extra, body.pacote_creditos)
    if not itens:
        raise HTTPException(status_code=400, detail="pedido_vazio")
    total = round(sum(i["valor"] for i in itens), 2)
    oid = f"bo_{uuid.uuid4().hex[:12]}"
    order = _repo(ctx).doc({"order_id": oid, "itens": itens, "total": total, "status": "aguardando_pagamento", "forma": body.forma, "created_by": ctx["user_id"], "created_at": now_utc()})
    if ctx.get("isento"):  # conta interna: plano ativado sem cobrança
        order.update({"total": 0, "isento": True})
        await db.billing_orders.insert_one(dict(order))
        await _cob.pagar_pedido(db, oid)
        return _iso_all({**order, "status": "pago"})
    u = await db.users.find_one({"user_id": ctx["user_id"]}, {"_id": 0})
    if u and u.get("cpf"):  # cobrança real pelo Asaas; sem CPF/CNPJ a equipe envia o link e dá baixa manual
        try:
            cust = await _asaas_customer(u)
            p = await _asaas("POST", "/payments", {"customer": cust, "billingType": body.forma, "value": total, "externalReference": f"office:{ctx['office_id']}",
                                                   "dueDate": (datetime.now(TZ).date() + timedelta(days=3)).isoformat(),
                                                   "description": f"Aposentei! — {ctx['office']['name']}: " + "; ".join(i["descricao"] for i in itens)[:400]})
            order.update({"asaas_payment_id": p["id"], "invoice_url": p.get("invoiceUrl")})
        except Exception as e:
            logger.warning("office billing asaas failed: %s", e)
    await db.billing_orders.insert_one(dict(order))
    _notify_admin_bg("Novo pedido de plano do escritório", [f"Escritório: {ctx['office']['name']}", f"Total: {_brl(total)}", f"Pedido {oid}"])
    return _iso_all(order)


async def _billing_on_paid(p: dict):
    o = await db.billing_orders.find_one({"asaas_payment_id": p.get("id")}, {"_id": 0, "order_id": 1})
    if o:
        await _cob.pagar_pedido(db, o["order_id"])


@api.post("/admin/billing/orders/{order_id}/paid")
async def admin_billing_paid(order_id: str, admin=Depends(require_admin)):
    """Baixa manual (pagamento recebido fora do Asaas). Repetir não duplica crédito nem linha."""
    o = await _cob.pagar_pedido(db, order_id)
    if not o:
        raise HTTPException(status_code=404, detail="not_found")
    await db.audit_log.insert_one({"action": "billing_paid_manual", "order_id": order_id, "by": admin["user_id"], "created_at": now_utc()})
    return {"ok": True, "status": o["status"]}


@api.get("/admin/billing/orders")
async def admin_billing_orders(admin=Depends(require_admin)):
    rows = await db.billing_orders.find({}, {"_id": 0}).sort("created_at", DESCENDING).limit(100).to_list(100)
    return [_iso_all(r) for r in rows]


@api.post("/office/billing/consume")
async def office_billing_consume(body: ConsumeIn, ctx=Depends(office_ctx)):
    """Consumo com chave de idempotência: a 2ª chamada com a mesma chave devolve o resultado anterior sem novo débito."""
    if ctx["role"] == "apoio":
        raise HTTPException(status_code=403, detail="apoio_sem_conteudo")
    reap = False
    if body.reaproveita_versao_id:
        reap = bool(await db.artifact_versions.find_one(_repo(ctx).f({"version_id": body.reaproveita_versao_id}), {"_id": 1}))
        if not reap:
            raise HTTPException(status_code=404, detail="versao_nao_encontrada")
    await _cob.garantir_boas_vindas(db, ctx["office_id"])
    try:
        perfil = {"empresa": "empresa", "contabil": "contabil"}.get(ctx["office"]["kind"], "escritorio")
        if perfil == "empresa" and _emp.servico_de_beneficio(body.servico):
            raise HTTPException(status_code=403, detail="servico_de_beneficio_do_trabalhador")
        if ctx.get("isento"):  # administrador interno: todas as funções sem custo
            return {"key": body.key, "status": "isento", "servico": body.servico, "creditos": 0, "repetido": False}
        return await _cob.consumir(db, ctx["office_id"], body.key, body.servico, reap, body.rascunho, ctx["user_id"], perfil, body.funcoes)
    except KeyError:
        raise HTTPException(status_code=422, detail="servico_fora_do_catalogo_do_perfil")
    except PermissionError:
        raise HTTPException(status_code=403, detail="servico_bloqueado")
    except LookupError:
        raise HTTPException(status_code=409, detail="servico_provisorio")
    except _cob.SaldoInsuficiente:
        raise HTTPException(status_code=402, detail="saldo_insuficiente")


@api.post("/office/billing/refunds")
async def office_billing_refund(body: RefundIn, ctx=Depends(office_ctx)):
    """Estorno: integral em até 7 dias sem consumo e em falha técnica/de leitura; proporcional ao crédito não usado; nunca por resultado negativo."""
    _office_owner(ctx)
    try:
        r = await _cob.estornar(db, ctx["office_id"], body.motivo, body.grant_id, body.consumo_key)
    except _cob.SemEstorno as e:
        raise HTTPException(status_code=400 if str(e) == "resultado_negativo_e_entrega" else 404, detail=str(e))
    if r["tipo"] == "valor" and not r["repetido"]:
        _notify_admin_bg("Estorno a devolver ao escritório", [f"Escritório: {ctx['office']['name']}", f"Valor: {_brl(r['valor'])}", f"Concessão {body.grant_id}"])
    return {**r, "linha": _iso_all(r["linha"])}


@api.post("/office/ai/ask")
async def office_ai_ask(body: OfficeAiIn, ctx=Depends(office_ctx)):
    """Consulta de IA do escritório: franquia mensal de 150; esgotada bloqueia pergunta nova sem cobrar e o histórico fica."""
    try:
        await _cob.ia_debitar(db, ctx["office_id"])
    except _cob.FranquiaEsgotada:
        raise HTTPException(status_code=402, detail="franquia_esgotada")
    try:
        resp = await _llm_send("Você apoia a equipe de um escritório previdenciário com informação técnica e objetiva, sem prometer resultado.", body.pergunta, fast=True)
    except Exception as e:
        logger.warning("office ai failed: %s", e)
        await _cob.ia_devolver(db, ctx["office_id"])  # falha técnica: a consulta volta para a franquia
        raise HTTPException(status_code=502, detail="ia_indisponivel")
    row = _repo(ctx).doc({"user_id": ctx["user_id"], "pergunta": body.pergunta, "resposta": resp, "at": now_utc()})
    await db.office_ai_history.insert_one(dict(row))
    return _iso_all(row)


@api.get("/office/ai/history")
async def office_ai_history(ctx=Depends(office_ctx)):
    rows = await db.office_ai_history.find(_repo(ctx).f(), {"_id": 0}).sort("at", ASCENDING).limit(300).to_list(300)
    sub = await db.subscriptions.find_one({"office_id": ctx["office_id"]}, {"_id": 0, "ia": 1}) or {}
    return {"franquia": sub.get("ia"), "historico": [_iso_all(r) for r in rows]}


# ---------------------------------------------------------------- Encerramento do marketplace (uma vez; só muda status, nada é apagado)
async def _marketplace_shutdown_once():
    """EXCLUI (hard delete) o que saiu do escopo — decisão explícita do responsável em 03/12/2026 (app ainda não lançado; sem aviso a clientes).
    Roda uma única vez. Filtros estreitos: só coleções do marketplace e só contas de advogado/médico."""
    key = "marketplace_purge_2026_12"
    r = await db.launch_cleanups.update_one({"key": key}, {"$setOnInsert": {"key": key, "at": now_utc(), "status": "rodando"}}, upsert=True)
    if not r.upserted_id:
        return
    async for o in db.laudo_orders.find({"status": "aguardando_pagamento", "asaas_payment_id": {"$ne": None}}, {"_id": 0, "asaas_payment_id": 1}):
        with suppress(Exception):
            await _asaas("DELETE", f"/payments/{o['asaas_payment_id']}")  # cobrança em aberto não pode ficar viva
    pro_ids = [u["user_id"] async for u in db.users.find({"role": {"$in": ["lawyer", "doctor"]}}, {"_id": 0, "user_id": 1})]
    res = {}
    for coll in ("mural_posts", "pro_sessions", "pro_payouts", "lawyer_payouts", "laudo_orders", "legal_meetings", "appointments", "procuracoes",
                 "legal_messages", "med_messages", "legal_folder_links", "med_folder_links", "exam_links", "leads", "chat_messages", "chat_reports", "lawyers", "doctors"):
        res[coll] = (await db[coll].delete_many({})).deleted_count
    if pro_ids:
        res["user_sessions_pro"] = (await db.user_sessions.delete_many({"user_id": {"$in": pro_ids}})).deleted_count
        res["notifications_pro"] = (await db.notifications.delete_many({"user_id": {"$in": pro_ids}})).deleted_count
        res["users_pro"] = (await db.users.delete_many({"user_id": {"$in": pro_ids}, "role": {"$in": ["lawyer", "doctor"]}})).deleted_count
    res["avisos_encerramento"] = (await db.notifications.delete_many({"title": {"$in": ["Atendimento com profissional encerrado", "A contratação direta pelo app foi encerrada"]}})).deleted_count
    await db.launch_cleanups.update_one({"key": key}, {"$set": {"status": "concluido", "resultado": res}})
    logger.info("marketplace purge: %s", res)


async def _texts_cleanup_once():
    """Textos guardados no banco que ainda citavam diretório/mural voltam ao padrão novo; o cadastro antigo de advogados não volta."""
    r = await db.launch_cleanups.update_one({"key": "texts_2026_12"}, {"$setOnInsert": {"key": "texts_2026_12", "at": now_utc()}}, upsert=True)
    if not r.upserted_id:
        return
    await db.app_settings.update_one({"key": "config"}, {"$set": {"help_message": DEFAULT_CONFIG["help_message"], "govbr_steps": DEFAULT_CONFIG.get("govbr_steps")}})
    await db.lawyers.delete_many({"lawyer_id": {"$in": ["lw_ana_silva", "lw_carlos_mendes", "lw_mariana_costa", "lw_roberto_alves"]}})


app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
from starlette.middleware.gzip import GZipMiddleware  # noqa: E402


class _GZipExceptMedia(GZipMiddleware):
    """Não comprime vídeos/mídia (respostas parciais Range quebram com gzip) nem arquivos já pré-comprimidos da web."""
    async def __call__(self, scope, receive, send):
        p = scope.get("path", "") if scope.get("type") == "http" else ""
        has_range = any(k == b"range" for k, _ in scope.get("headers") or []) if p else False
        if has_range or p.startswith("/api/media/") or p.endswith((".mp4", ".webm", ".mov", ".m4v")) or p.startswith("/api/web/_expo/") or p.startswith("/api/web/assets/"):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)


app.add_middleware(_GZipExceptMedia, minimum_size=1024)

INDEXES: dict[str, list[IndexModel]] = {
    "rescissions": [IndexModel([("user_id", ASCENDING)], name="rescission_user", unique=True)],
    "invoices": [IndexModel([("payment_id", ASCENDING)], name="invoice_payment", unique=True)],
    "lawyer_payouts": [IndexModel([("kind", ASCENDING), ("ref", ASCENDING)], name="payout_ref", unique=True),
                       IndexModel([("lawyer_id", ASCENDING), ("created_at", DESCENDING)], name="lawyer_date")],
    "password_resets": [IndexModel([("email", ASCENDING), ("created_at", DESCENDING)], name="reset_email")],
    "web_delete_attempts": [IndexModel([("at", ASCENDING)], name="attempt_ttl", expireAfterSeconds=3600)],
    "referrals": [IndexModel([("friend_id", ASCENDING)], name="referral_friend", unique=True)],
    "users": [
        IndexModel([("user_id", ASCENDING)], name="user_id", unique=True),
        IndexModel([("email", ASCENDING)], name="email", unique=True),
        IndexModel([("referral_code", ASCENDING)], name="referral_code", unique=True, partialFilterExpression={"referral_code": {"$type": "string"}}),
    ],
    "user_sessions": [
        IndexModel([("session_token", ASCENDING)], name="session_token", unique=True),
        IndexModel([("user_id", ASCENDING)], name="user_id"),
        IndexModel([("expires_at", ASCENDING)], name="ttl", expireAfterSeconds=0),
    ],
    "triages": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date")],
    "documents": [
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date"),
        IndexModel([("doc_id", ASCENDING)], name="doc_id", unique=True),
    ],
    "appointments": [IndexModel([("user_id", ASCENDING), ("scheduled_at", ASCENDING)], name="user_sched")],
    "adhesions": [IndexModel([("user_id", ASCENDING), ("accepted_at", DESCENDING)], name="user_date")],
    "chat_messages": [IndexModel([("user_id", ASCENDING), ("lawyer_id", ASCENDING), ("created_at", ASCENDING)], name="thread")],
    "lawyers": [IndexModel([("lawyer_id", ASCENDING)], name="lawyer_id", unique=True)],
    "quizzes": [IndexModel([("quiz_id", ASCENDING)], name="quiz_id", unique=True)],
    "notifications": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date")],
    "cases": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "gov_credentials": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "billings": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "asaas_events": [IndexModel([("event_id", ASCENDING)], name="event_id", unique=True)],
    "ppp_analyses": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date"), IndexModel([("status", ASCENDING)], name="status")],
    "doc_requests": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date")],
    "cnis_support": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date"), IndexModel([("status", ASCENDING)], name="status")],
    "guia_support": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date"), IndexModel([("status", ASCENDING)], name="status")],
    "support_messages": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date")],
    "offices": [IndexModel([("office_id", ASCENDING)], name="office_id", unique=True)],
    "office_members": [IndexModel([("office_id", ASCENDING), ("email", ASCENDING)], name="office_email"), IndexModel([("user_id", ASCENDING), ("status", ASCENDING)], name="user_status"),
                       IndexModel([("invite_token", ASCENDING)], name="invite_token", sparse=True)],
    "office_clients": [IndexModel([("office_id", ASCENDING), ("created_at", DESCENDING)], name="office_date"), IndexModel([("client_id", ASCENDING)], name="client_id", unique=True)],
    "read_log": [IndexModel([("office_id", ASCENDING), ("at", DESCENDING)], name="office_at")],
    "artifact_versions": [IndexModel([("artifact_id", ASCENDING), ("version", ASCENDING)], name="artifact_version", unique=True),
                          IndexModel([("case_id", ASCENDING), ("artifact_type", ASCENDING), ("version", ASCENDING)], name="case_type_version", unique=True)],
    "artifacts": [IndexModel([("artifact_id", ASCENDING)], name="artifact_id", unique=True),
                  IndexModel([("office_id", ASCENDING), ("case_id", ASCENDING), ("artifact_type", ASCENDING)], name="office_case_type", unique=True)],
    "integrity_checks": [IndexModel([("artifact_id", ASCENDING), ("at", DESCENDING)], name="artifact_at")],
    "integrity_alerts": [IndexModel([("key", ASCENDING)], name="open_key", unique=True, partialFilterExpression={"open": True})],
    "deliveries": [IndexModel([("artifact_id", ASCENDING), ("version", ASCENDING)], name="artifact_version")],
    "case_events": [IndexModel([("case_id", ASCENDING), ("seq", ASCENDING)], name="case_seq", unique=True)],
    "office_cases": [IndexModel([("office_id", ASCENDING), ("created_at", DESCENDING)], name="office_date")],
    "case_parties": [IndexModel([("office_id", ASCENDING), ("raiz", ASCENDING)], name="office_raiz"), IndexModel([("office_id", ASCENDING), ("grupo_n", ASCENDING)], name="office_grupo"),
                     IndexModel([("office_id", ASCENDING), ("case_id", ASCENDING)], name="office_case")],
    "conflict_log": [IndexModel([("office_id", ASCENDING), ("seq", ASCENDING)], name="office_seq", unique=True), IndexModel([("office_id", ASCENDING), ("case_id", ASCENDING), ("chave", ASCENDING)], name="office_case_chave")],
    "share_consents": [IndexModel([("consent_id", ASCENDING)], name="consent_id", unique=True)],
    "share_links": [IndexModel([("token", ASCENDING)], name="token", unique=True)],
    "norm_items": [IndexModel([("serie", ASCENDING), ("inicio", ASCENDING), ("versao", ASCENDING)], name="serie_inicio_versao", unique=True), IndexModel([("status", ASCENDING)], name="status")],
    "ai_reports": [IndexModel([("created_at", DESCENDING)], name="date")],
    "audit_log": [IndexModel([("created_at", DESCENDING)], name="date")],
    # Desempenho: consultas que rodam a cada poucos segundos (chats) ou em toda tela do painel
    "legal_messages": [IndexModel([("user_id", ASCENDING), ("created_at", ASCENDING)], name="user_date"), IndexModel([("sender", ASCENDING), ("created_at", DESCENDING)], name="sender_date")],
    "med_messages": [IndexModel([("order_id", ASCENDING), ("created_at", ASCENDING)], name="order_date")],
    "laudo_orders": [IndexModel([("order_id", ASCENDING)], name="order_id"), IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_date"),
                     IndexModel([("doctor_id", ASCENDING), ("status", ASCENDING)], name="doctor_status"), IndexModel([("asaas_payment_id", ASCENDING)], name="asaas_pay")],
    "legal_meetings": [IndexModel([("user_id", ASCENDING), ("status", ASCENDING)], name="user_status"), IndexModel([("asaas_payment_id", ASCENDING)], name="asaas_pay")],
    "legal_doc_requests": [IndexModel([("user_id", ASCENDING), ("status", ASCENDING)], name="user_status"), IndexModel([("status", ASCENDING), ("last_reminded_at", ASCENDING)], name="status_remind")],
    "legal_folder_links": [IndexModel([("token", ASCENDING)], name="token", unique=True), IndexModel([("expires_at", ASCENDING)], name="ttl", expireAfterSeconds=0)],
    "exam_links": [IndexModel([("token", ASCENDING)], name="token"), IndexModel([("expires_at", ASCENDING)], name="ttl", expireAfterSeconds=0)],
    "oauth_states": [IndexModel([("created_at", ASCENDING)], name="ttl", expireAfterSeconds=900)],
    "revoked_tokens": [
        IndexModel([("token", ASCENDING)], name="token", unique=True),
        IndexModel([("expires_at", ASCENDING)], name="ttl", expireAfterSeconds=0),
    ],
}


async def ensure_indexes() -> None:
    # Migração única: percentual do Apoio Jurídico sobre o retroativo passa de 10% para 20%.
    with suppress(Exception):
        if not await db.app_settings.find_one({"key": "migr_retro20"}):
            await db.app_settings.update_one({"key": "config", "retro_pct": 10}, {"$set": {"retro_pct": 20}})
            await db.app_settings.insert_one({"key": "migr_retro20", "at": now_utc()})
        if not await db.app_settings.find_one({"key": "migr_retro_adh"}):
            # Planos jurídicos aceitos antes da mudança mantêm os 10% que o cliente assinou.
            await db.adhesions.update_many({"with_lawyer": True, "retro_pct": {"$exists": False}}, {"$set": {"retro_pct": 10.0}})
            await db.app_settings.insert_one({"key": "migr_retro_adh", "at": now_utc()})
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)
    await _apply_validators()
    faltam = [f"{c}.{n}" for c, ns in REQUIRED_INDEXES.items() for n in ns if n not in await db[c].index_information()]
    if faltam:  # índice obrigatório ausente = garantia de unicidade que não existe: o start falha
        raise RuntimeError(f"indices_obrigatorios_ausentes: {faltam}")


# ---------------------------------------------------------------- Limpeza única para o lançamento (pedido do dono do app)
_KEEP_COLLECTIONS = {"app_settings", "lawyers", "doctors", "testimonials", "users", "audit_log", "launch_cleanups"}
LAUNCH_CLEANUP_ID = "lancamento_2026_12"


async def _launch_cleanup_once():
    """Apaga UMA única vez os clientes de teste e tudo que é deles (pedidos, pagamentos, documentos...).
    Mantém equipe, médicos, advogados, conta demo das lojas, depoimentos e ajustes. Registro em launch_cleanups impede repetir."""
    try:
        await db.launch_cleanups.insert_one({"_id": LAUNCH_CLEANUP_ID, "started_at": now_utc()})
    except Exception:
        return  # já foi feita (neste banco)
    q = {"role": {"$nin": ["admin", "doctor", "lawyer"]}, "is_demo": {"$ne": True}}
    ids = [u["user_id"] async for u in db.users.find(q, {"_id": 0, "user_id": 1}) if u.get("user_id")]
    report = {"users": len(ids)}
    if ids:
        for name in await db.list_collection_names():
            if name in _KEEP_COLLECTIONS or name.startswith("system."):
                continue
            r = await db[name].delete_many({"user_id": {"$in": ids}})
            if r.deleted_count:
                report[name] = r.deleted_count
        await db.users.delete_many({"user_id": {"$in": ids}, **q})
    await db.launch_cleanups.update_one({"_id": LAUNCH_CLEANUP_ID}, {"$set": {"done_at": now_utc(), "report": report}})
    logger.warning("launch cleanup done: %s", report)


LEGACY_PURGE_ID = "planos_antigos_2026_11"
_LOGIN_FIELDS = {"_id", "user_id", "email", "password_hash", "provider", "role", "created_at", "apple_sub", "google_sub", "is_demo"}


async def _legacy_plans_purge_once():
    """Encerra os planos antigos (uma vez por banco): cancela no Asaas as cobranças em aberto e apaga tudo do cliente, menos o login (e-mail e senha)."""
    try:
        await db.launch_cleanups.insert_one({"_id": LEGACY_PURGE_ID, "started_at": now_utc()})
    except Exception:
        return
    all_ids = list({i for c in ("adhesions", "billings", "debit_auth", "rescissions") for i in await db[c].distinct("user_id") if i})
    staff = {u["user_id"] async for u in db.users.find({"user_id": {"$in": all_ids}, "role": {"$in": ["admin", "doctor", "lawyer"]}}, {"_id": 0, "user_id": 1})}
    ids = [i for i in all_ids if i not in staff]  # clientes (inclusive registros órfãos de contas já apagadas)
    report, cancelled = {"users": len(ids), "staff_plan_only": len(staff)}, 0
    for uid in staff:  # contas da equipe/profissionais: apaga só o plano antigo, o resto do cadastro fica
        async for b in db.billings.find({"user_id": uid}, {"_id": 0, "payments": 1}):
            for p in b.get("payments") or []:
                if p.get("asaas_payment_id") and p.get("status") not in ("RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH", "REFUNDED", "DELETED"):
                    with suppress(Exception):
                        await _asaas("DELETE", f"/payments/{p['asaas_payment_id']}")
                        cancelled += 1
        for c in ("adhesions", "billings", "debit_auth", "rescissions"):
            await db[c].delete_many({"user_id": uid})
        await db.billing_locks.delete_many({"_id": {"$regex": f"^{re.escape(uid)}:"}})
    for uid in ids:
        async for b in db.billings.find({"user_id": uid}, {"_id": 0, "payments": 1}):
            for p in b.get("payments") or []:
                if p.get("asaas_payment_id") and p.get("status") not in ("RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH", "REFUNDED", "DELETED"):
                    with suppress(Exception):
                        await _asaas("DELETE", f"/payments/{p['asaas_payment_id']}")
                        cancelled += 1
        _GOV_VAULT.pop(uid, None)
        async for d in db.documents.find({"user_id": uid, "storage_path": {"$exists": True}}, {"_id": 0, "storage_path": 1}):
            with suppress(Exception):
                await run_in_threadpool(_put_object_sync, d["storage_path"], b"", "application/octet-stream")
    if ids:
        for name in await db.list_collection_names():
            if name in _KEEP_COLLECTIONS or name.startswith("system.") or name in ("user_sessions", "sessions"):
                continue
            r = await db[name].delete_many({"user_id": {"$in": ids}})
            if r.deleted_count:
                report[name] = r.deleted_count
        await db.med_folder_links.delete_many({"patient_id": {"$in": ids}})
        await db.referrals.delete_many({"$or": [{"friend_id": {"$in": ids}}, {"referrer_id": {"$in": ids}}]})
        for uid in ids:
            await db.billing_locks.delete_many({"_id": {"$regex": f"^{re.escape(uid)}:"}})
        async for u in db.users.find({"user_id": {"$in": ids}}):
            extra = {k: "" for k in u if k not in _LOGIN_FIELDS}
            if extra:
                await db.users.update_one({"_id": u["_id"]}, {"$unset": extra})
    report["asaas_cancelled"] = cancelled
    await db.launch_cleanups.update_one({"_id": LEGACY_PURGE_ID}, {"$set": {"done_at": now_utc(), "report": report}})
    await db.audit_log.insert_one({"action": "legacy_plans.purge", "report": report, "at": now_utc()})  # só contagens, sem dados pessoais
    logger.warning("legacy plans purge done: %s", report)


@app.on_event("startup")
async def _acesso_indices():
    with suppress(Exception):
        await db.acesso_log.create_index("at", expireAfterSeconds=_ac.RETENCAO_LOG_DIAS * 86400)
        await db.acesso_pedidos.create_index("at", expireAfterSeconds=2 * 86400)
        await db.acesso_codigos.create_index("expira", expireAfterSeconds=86400)
        await db.acesso_codigos.create_index([("ck", ASCENDING), ("criado", DESCENDING)])
        await db.acesso_bloqueios.create_index("ate", expireAfterSeconds=3600)
        await db.acesso_sessoes.create_index("sid", unique=True)


@app.on_event("startup")
async def _relaunch_steps_v6():
    # Relançamento: troca o passo a passo antigo salvo pela equipe pelo novo (uma vez só).
    with suppress(Exception):
        await db.app_settings.update_one({"key": "config", "steps_v6": {"$ne": True}}, {"$set": {"govbr_steps": DEFAULT_CONFIG["govbr_steps"], "steps_v6": True}})


@app.on_event("startup")
async def _compliance_purge_saved_gov_passwords():
    # Dossiê v6: nenhuma senha gov.br gravada no banco. Remove as que foram salvas no modelo antigo.
    with suppress(Exception):
        await db.gov_credentials.update_many({"password_enc": {"$exists": True}}, {"$unset": {"password_enc": ""}, "$set": {"purged_at": now_utc()}})


@app.get("/api/admin/bases/verificacao")  # registrado no app: o router api já foi incluído acima
async def bases_verificacao(admin=Depends(require_admin)):
    """Conferência de contagem das bases (mesma da aba 99) e última execução da carga."""
    ult = await db.bases_cargas.find_one({}, {"_id": 0}, sort=[("at", DESCENDING)])
    pend = {a: len(_bases.pendentes(a)) for a in _bases.ABAS if _bases.pendentes(a)}
    return {"verificacao": _bases.verificacao(), "ultima_carga": _iso_all(ult) if ult else None, "a_preencher": pend}


import bases as _bases  # noqa: E402


@app.on_event("startup")
async def startup():
    falhas = [r for r in _bases.verificacao() if not r["confere"]]  # o start falha quando alguma contagem obrigatória diverge
    if falhas:
        raise RuntimeError(f"bases: contagem divergente {falhas}")
    asyncio.create_task(_bases.gravar(db))
    app.state.index_task = asyncio.create_task(ensure_indexes())
    asyncio.create_task(_cob.ensure_indexes(db))
    asyncio.create_task(_norm_seed())
    asyncio.create_task(_marketplace_shutdown_once())
    asyncio.create_task(_texts_cleanup_once())
    app.state.weekly_task = asyncio.create_task(_weekly_loop())
    app.state.reminder_task = asyncio.create_task(_reminder_loop())
    try:
        await _seed_admin()
        await _seed_demo()
    except Exception as e:
        logger.error("lawyer seed failed: %s", e)
    try:
        await _launch_cleanup_once()
    except Exception as e:
        logger.error("launch cleanup failed: %s", e)
    try:
        await _legacy_plans_purge_once()
    except Exception as e:
        logger.error("legacy plans purge failed: %s", e)
    try:
        await run_in_threadpool(_init_storage_sync)
        logger.info("Object storage initialized")
    except Exception as e:
        logger.warning("Storage init deferred: %s", e)


@app.on_event("shutdown")
async def shutdown():
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()
