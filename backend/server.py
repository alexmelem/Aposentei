import asyncio
import os
import logging
import uuid
import base64
import secrets as pysecrets
from contextlib import suppress
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List, Optional

import bcrypt
import httpx
import jwt
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Form, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel
from pydantic import BaseModel, Field, EmailStr

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# ---------------------------------------------------------------- Mongo
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

# ---------------------------------------------------------------- Env
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret")
JWT_ALG = "HS256"
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
APP_NAME = "inss-facil"

# ---------------------------------------------------------------- App
app = FastAPI(title="INSS Fácil API")
api = APIRouter(prefix="/api")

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
}

# ---------------------------------------------------------------- Models
class UserOut(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    provider: str = "email"
    created_at: datetime


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class SessionIn(BaseModel):
    session_id: str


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
    created_at: datetime


class AdhesionIn(BaseModel):
    with_lawyer: bool
    accepted: bool
    notes: Optional[str] = None


class AdhesionOut(BaseModel):
    adhesion_id: str
    with_lawyer: bool
    percentage: int
    installments: int
    accepted: bool
    accepted_at: Optional[datetime] = None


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
    topic: str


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
        if user_id:
            user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
            if user:
                return user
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
    if not user:
        raise HTTPException(status_code=401, detail="user_not_found")
    return user


# ---------------------------------------------------------------- Health
@app.get("/health", include_in_schema=False)
@app.head("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


# ---------------------------------------------------------------- Auth
@api.post("/auth/signup", response_model=AuthOut)
async def signup(body: SignupIn):
    existing = await db.users.find_one({"email": body.email.lower()}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=409, detail="email_already_exists")
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user = {
        "user_id": user_id,
        "email": body.email.lower(),
        "name": body.name.strip(),
        "picture": None,
        "provider": "email",
        "password_hash": hash_password(body.password),
        "created_at": now_utc(),
    }
    await db.users.insert_one(user)
    token = make_jwt(user_id)
    user_out = {k: v for k, v in user.items() if k != "password_hash"}
    return {"session_token": token, "user": UserOut(**user_out)}


@api.post("/auth/login", response_model=AuthOut)
async def login(body: LoginIn):
    user = await db.users.find_one({"email": body.email.lower()}, {"_id": 0})
    if not user or not user.get("password_hash") or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="invalid_credentials")
    token = make_jwt(user["user_id"])
    user_out = {k: v for k, v in user.items() if k != "password_hash"}
    return {"session_token": token, "user": UserOut(**user_out)}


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
            "created_at": now_utc(),
        })
    expires_at = now_utc() + timedelta(days=7)
    await db.user_sessions.insert_one({
        "session_token": session_token,
        "user_id": user_id,
        "expires_at": expires_at,
        "created_at": now_utc(),
    })
    user_doc = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return {"session_token": session_token, "user": UserOut(**user_doc)}


@api.get("/auth/me", response_model=UserOut)
async def me(user=Depends(get_user)):
    clean = {k: v for k, v in user.items() if k != "password_hash"}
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
        answers=doc["answers"],
        recommended_benefit=doc.get("recommended_benefit"),
        benefit_name=BENEFIT_INFO.get(doc.get("recommended_benefit") or "", None),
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
    "no Meu INSS e GOV.br. Nunca prometa resultado — explique que depende da análise do INSS. "
    "Seja acolhedor e paciente."
)


async def _stream_claude(session_id: str, text: str):
    from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=session_id,
        system_message=SYSTEM_PROMPT,
    ).with_model("anthropic", "claude-sonnet-5")
    try:
        async for ev in chat.stream_message(UserMessage(text=text)):
            if isinstance(ev, TextDelta):
                content = ev.content.replace("\n", "\\n")
                yield f"data: {content}\n\n"
            elif isinstance(ev, StreamDone):
                break
    except Exception as e:
        logger.error("claude stream error: %s", e)
        yield f"data: [Erro: {str(e)}]\n\n"
    yield "data: [DONE]\n\n"


async def _analyze_image_gemini(image_bytes: bytes, mime: str, prompt: str) -> str:
    """Use Gemini (via emergentintegrations) for vision analysis of document photos."""
    from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContentWithMimeType, TextDelta, StreamDone
    import tempfile
    ext_map = {"image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png", "image/webp": "webp", "application/pdf": "pdf"}
    ext = ext_map.get(mime, "bin")
    tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
    tmp.write(image_bytes)
    tmp.flush()
    tmp.close()
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"vision_{uuid.uuid4().hex[:8]}",
            system_message=SYSTEM_PROMPT,
        ).with_model("gemini", "gemini-2.5-flash")
        fc = FileContentWithMimeType(file_path=tmp.name, mime_type=mime)
        out = []
        async for ev in chat.stream_message(UserMessage(text=prompt, file_contents=[fc])):
            if isinstance(ev, TextDelta):
                out.append(ev.content)
            elif isinstance(ev, StreamDone):
                break
        return "".join(out).strip()
    finally:
        try:
            os.unlink(tmp.name)
        except Exception:
            pass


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
    prompt = (
        f"O cliente respondeu a triagem:\n"
        f"- Idade: {ans.get('idade')} | Sexo: {ans.get('sexo')}\n"
        f"- Anos de contribuição ao INSS: {ans.get('anos_contribuicao')}\n"
        f"- Tem doença ou sofreu acidente: {ans.get('tem_doenca_ou_acidente')}\n"
        f"- Tem laudo médico: {ans.get('tem_laudo_medico')}\n"
        f"- Dias afastado do trabalho: {ans.get('tempo_afastado_dias')}\n"
        f"- Incapacidade permanente: {ans.get('incapacidade_permanente')}\n"
        f"- Contribuiu INSS (carteira assinada): {ans.get('trabalhou_com_carteira')}\n"
        f"- Trabalho perigoso/insalubre: {ans.get('trabalho_perigoso')}\n"
        f"- Trabalho rural: {ans.get('trabalho_rural')}\n"
        f"- Professor: {ans.get('professor')}\n"
        f"- Familiar faleceu: {ans.get('familiar_faleceu')}\n"
        f"- Renda familiar baixa: {ans.get('renda_familiar_baixa')}\n"
        f"- Tem deficiência: {ans.get('tem_deficiencia')}\n"
        f"- Acidente no trabalho: {ans.get('acidente_no_trabalho')}\n"
        f"- Sintomas: {ans.get('sintomas')}\n\n"
        f"Benefício sugerido pelo sistema: {benefit_name}.\n\n"
        f"Escreva uma resposta curta em português bem simples, em 3 partes:\n"
        f"1) 'O que você provavelmente tem direito' (2 frases).\n"
        f"2) 'Documentos que você vai precisar' (lista com bullets).\n"
        f"3) 'Próximos passos' (3 passos numerados).\n"
        f"Nunca prometa aprovação. Use palavras simples. Máximo 350 palavras."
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
    return DocumentOut(**{k: doc[k] for k in ["doc_id", "kind", "filename", "storage_path", "size", "content_type", "created_at", "analysis", "detected_type"]})


@api.get("/documents", response_model=List[DocumentOut])
async def list_documents(user=Depends(get_user)):
    cur = db.documents.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", DESCENDING)
    docs = await cur.to_list(200)
    return [DocumentOut(**{k: d[k] for k in ["doc_id", "kind", "filename", "storage_path", "size", "content_type", "created_at", "analysis", "detected_type"]}) for d in docs]


@api.get("/files/{doc_id}")
async def download_document(doc_id: str, user=Depends(get_user)):
    doc = await db.documents.find_one({"doc_id": doc_id, "user_id": user["user_id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="not_found")
    try:
        content, ctype = await run_in_threadpool(_get_object_sync, doc["storage_path"])
    except Exception as e:
        logger.error("storage get failed: %s", e)
        raise HTTPException(status_code=500, detail="storage_download_failed")
    return Response(content=content, media_type=ctype)


@api.post("/documents/{doc_id}/analyze", response_model=DocumentOut)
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
        "1) Identifique o tipo do documento em UMA palavra (laudo_medico, rg, cpf, cnis, "
        "comprovante_residencia, carteira_trabalho, certidao_obito, atestado, receita, outros).\n"
        "2) Diga o que você entendeu dele em até 3 frases curtas.\n"
        "3) Diga qual benefício do INSS esse documento ajuda a pedir (auxílio-doença, "
        "aposentadoria por invalidez, BPC, pensão por morte, aposentadoria por idade, etc.).\n"
        "4) Diga se está legível ou se precisa tirar outra foto.\n\n"
        "Responda no formato EXATO:\n"
        "TIPO: <uma_palavra>\n"
        "RESUMO: <texto curto>\n"
        "BENEFICIO: <nome do benefício>\n"
        "QUALIDADE: <boa|ruim> - <motivo>"
    )
    try:
        text = await _analyze_image_gemini(content, ctype, prompt)
    except Exception as e:
        logger.error("vision analyze error: %s", e)
        raise HTTPException(status_code=500, detail="ai_analysis_failed")

    detected = None
    for line in text.splitlines():
        if line.upper().startswith("TIPO:"):
            detected = line.split(":", 1)[1].strip().lower().replace(" ", "_")
            break

    await db.documents.update_one(
        {"doc_id": doc_id, "user_id": user["user_id"]},
        {"$set": {"analysis": text, "detected_type": detected}},
    )
    doc["analysis"] = text
    doc["detected_type"] = detected
    return DocumentOut(**{k: doc[k] for k in ["doc_id", "kind", "filename", "storage_path", "size", "content_type", "created_at", "analysis", "detected_type"]})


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
    for lw in LAWYER_SEED:
        await db.lawyers.update_one({"lawyer_id": lw["lawyer_id"]}, {"$set": lw}, upsert=True)


@api.get("/lawyers", response_model=List[LawyerOut])
async def list_lawyers(user=Depends(get_user)):
    cur = db.lawyers.find({}, {"_id": 0}).sort("rating", DESCENDING)
    rows = await cur.to_list(50)
    return [LawyerOut(**r) for r in rows]


@api.get("/lawyers/{lawyer_id}", response_model=LawyerOut)
async def get_lawyer(lawyer_id: str, user=Depends(get_user)):
    r = await db.lawyers.find_one({"lawyer_id": lawyer_id}, {"_id": 0})
    if not r:
        raise HTTPException(status_code=404, detail="not_found")
    return LawyerOut(**r)


# ---------------------------------------------------------------- Appointments
def _fake_meet_link() -> str:
    code = pysecrets.token_hex(4)
    return f"https://meet.google.com/inss-{code[:4]}-{code[4:]}"


@api.post("/appointments", response_model=AppointmentOut)
async def create_appointment(body: AppointmentIn, user=Depends(get_user)):
    lw = await db.lawyers.find_one({"lawyer_id": body.lawyer_id}, {"_id": 0})
    if not lw:
        raise HTTPException(status_code=404, detail="lawyer_not_found")
    appt_id = f"apt_{uuid.uuid4().hex[:12]}"
    meet_link = _fake_meet_link()
    doc = {
        "appointment_id": appt_id,
        "user_id": user["user_id"],
        "lawyer_id": body.lawyer_id,
        "lawyer_name": lw["name"],
        "scheduled_at": body.scheduled_at,
        "topic": body.topic,
        "meet_link": meet_link,
        "status": "confirmado",
        "created_at": now_utc(),
    }
    await db.appointments.insert_one(doc)
    return AppointmentOut(**{k: doc[k] for k in ["appointment_id", "lawyer_id", "lawyer_name", "scheduled_at", "topic", "meet_link", "status", "created_at"]})


@api.get("/appointments", response_model=List[AppointmentOut])
async def list_appointments(user=Depends(get_user)):
    cur = db.appointments.find({"user_id": user["user_id"]}, {"_id": 0}).sort("scheduled_at", ASCENDING)
    rows = await cur.to_list(50)
    return [AppointmentOut(**{k: r[k] for k in ["appointment_id", "lawyer_id", "lawyer_name", "scheduled_at", "topic", "meet_link", "status", "created_at"]}) for r in rows]


# ---------------------------------------------------------------- Adhesion
@api.post("/adhesion", response_model=AdhesionOut)
async def save_adhesion(body: AdhesionIn, user=Depends(get_user)):
    if not body.accepted:
        raise HTTPException(status_code=400, detail="must_accept_terms")
    adh_id = f"adh_{uuid.uuid4().hex[:12]}"
    pct = 30 if body.with_lawyer else 15
    doc = {
        "adhesion_id": adh_id,
        "user_id": user["user_id"],
        "with_lawyer": body.with_lawyer,
        "percentage": pct,
        "installments": 12,
        "accepted": True,
        "accepted_at": now_utc(),
        "notes": body.notes,
    }
    await db.adhesions.insert_one(doc)
    return AdhesionOut(**{k: doc[k] for k in ["adhesion_id", "with_lawyer", "percentage", "installments", "accepted", "accepted_at"]})


@api.get("/adhesion", response_model=Optional[AdhesionOut])
async def get_adhesion(user=Depends(get_user)):
    doc = await db.adhesions.find_one({"user_id": user["user_id"]}, {"_id": 0}, sort=[("accepted_at", DESCENDING)])
    if not doc:
        return None
    return AdhesionOut(**{k: doc[k] for k in ["adhesion_id", "with_lawyer", "percentage", "installments", "accepted", "accepted_at"]})


# ---------------------------------------------------------------- Chat
@api.post("/chat", response_model=ChatMessageOut)
async def send_message(body: ChatMessageIn, user=Depends(get_user)):
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="empty_message")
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
    async for row in db.chat_messages.aggregate(pipeline):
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
        "aposentadoria_professor, aposentadoria_rural, ou indefinido.\n\n"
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
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"voice_{user['user_id']}_{uuid.uuid4().hex[:6]}",
        system_message=SYSTEM_PROMPT,
    ).with_model("anthropic", "claude-sonnet-5")
    try:
        resp = await chat.send_message(UserMessage(text=prompt))
        raw = resp.text if hasattr(resp, "text") else str(resp)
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
app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

INDEXES: dict[str, list[IndexModel]] = {
    "users": [
        IndexModel([("user_id", ASCENDING)], name="user_id", unique=True),
        IndexModel([("email", ASCENDING)], name="email", unique=True),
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
    "revoked_tokens": [
        IndexModel([("token", ASCENDING)], name="token", unique=True),
        IndexModel([("expires_at", ASCENDING)], name="ttl", expireAfterSeconds=0),
    ],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)


@app.on_event("startup")
async def startup():
    app.state.index_task = asyncio.create_task(ensure_indexes())
    try:
        await _seed_lawyers()
    except Exception as e:
        logger.error("lawyer seed failed: %s", e)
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
