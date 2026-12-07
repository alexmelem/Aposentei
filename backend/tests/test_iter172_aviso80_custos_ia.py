"""Iter172: aviso de 80% dos usos com IA (e-mail ao titular, um por mês), medidor de custo de IA (db.ai_custos) e GET /api/admin/custos-ia."""
import os
import struct
import sys
import time
import uuid
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402

UTC = timezone.utc
BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/")
API = BASE + "/api"
T = 60
MES = (datetime.now(UTC) - timedelta(hours=3)).strftime("%Y-%m")


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def esc():
    uid, tok = seed.criar_usuario("TEST_ Iter172 escritorio")
    r = requests.post(f"{API}/offices", json={"name": "TEST_ Iter172 escritorio", "kind": "escritorio"}, headers=H(tok), timeout=T)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    # sem CPF (não chama Asaas); e-mail de teste para o aviso de 80%
    seed.db.users.update_one({"user_id": uid}, {"$unset": {"cpf": ""}, "$set": {"email": f"test_iter172_{uuid.uuid4().hex[:6]}@exemplo.com"}})
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": "ilim_advogado", "periodicidade": "mensal",
                                                                    "pago_ate": datetime.now(UTC) + timedelta(days=20), "bloqueado": False}}, upsert=True)
    e = {"uid": uid, "tok": tok, "oid": oid}
    yield e
    seed.db.office_ai_history.delete_many({"office_id": oid})
    seed.db.ai_custos.delete_many({"office_id": oid})
    seed.db.motor_leituras.delete_many({"office_id": oid})
    seed.apagar(uid, [oid])


def _usar(e, k):
    return requests.post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": k}, headers=H(e["tok"]), timeout=T)


# ---------------- aviso de 80%
def test_aviso_80(esc):
    oid = esc["oid"]
    agora = datetime.now(UTC)
    seed.db.consumos.insert_many([{"office_id": oid, "key": f"svc:seed172_{i}", "servico": "leitura-cnis", "creditos": 0, "status": "ilimitado",
                                   "custo_normal": 1, "autor": esc["uid"], "at": agora} for i in range(22)])
    u23 = _usar(esc, f"k23_{uuid.uuid4().hex}")
    assert u23.status_code == 200 and u23.json()["consumo"]["status"] == "ilimitado", u23.text
    time.sleep(2)
    key = f"{oid}:uso80:{MES}"
    assert seed.db.cobranca_avisos.count_documents({"key": key}) == 0, "aviso disparou antes de 80% (23/30)"
    u24 = _usar(esc, f"k24_{uuid.uuid4().hex}")
    assert u24.status_code == 200 and u24.json()["consumo"]["status"] == "ilimitado", u24.text
    av = None
    for _ in range(10):
        time.sleep(1)
        av = seed.db.cobranca_avisos.find_one({"key": key})
        sub = seed.db.subscriptions.find_one({"office_id": oid})
        if av and sub.get("aviso_uso"):
            break
    assert av and av["etapa"] == "uso80", av
    au = sub.get("aviso_uso") or {}
    assert au.get("usados") == 24 and au.get("limite") == 30 and au.get("mes") == MES, au
    # usos seguintes no mesmo mês não criam novo aviso
    for i in range(2):
        r = _usar(esc, f"k2{5 + i}_{uuid.uuid4().hex}")
        assert r.status_code == 200, r.text
    time.sleep(3)
    assert seed.db.cobranca_avisos.count_documents({"office_id": oid, "etapa": "uso80"}) == 1
    au2 = (seed.db.subscriptions.find_one({"office_id": oid}) or {}).get("aviso_uso") or {}
    assert au2.get("usados") == 24, au2


def test_uso_painel_80(esc):
    r = requests.get(f"{API}/office/uso", headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    print("office/uso:", {k: v for k, v in r.json().items() if k != "ia"})


# ---------------- medidor
def test_medidor_quiz_visitante():
    t0 = datetime.now(UTC) - timedelta(seconds=1)
    r = requests.post(f"{API}/ai/quiz/start", json={}, timeout=120)
    assert r.status_code == 200, r.text[:300]
    d = None
    for _ in range(10):
        time.sleep(1)
        d = seed.db.ai_custos.find_one({"rota": "/api/ai/quiz/start", "at": {"$gte": t0.replace(tzinfo=None)}})
        if d:
            break
    assert d, "ai_custos não gravou o quiz"
    assert d["servico"] == "triagem" and d["office_id"] is None and d["user_id"] is None and d["mes"] == MES, d
    assert d["tok_in"] > 0 and d["custo_brl"] > 0 and d["provider"] and d["model"], d


def test_medidor_assistente_ia(esc, admin_tok):
    r = requests.post(f"{API}/office/billing/orders", json={"ia": True}, headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 200, r.text
    p = requests.post(f"{API}/admin/billing/orders/{r.json()['order_id']}/paid", headers=H(admin_tok), timeout=T)
    assert p.status_code == 200, p.text
    q = requests.post(f"{API}/office/ai/ask", json={"pergunta": "TEST_ Qual serviço uso para conferir uma carta de indeferimento?"}, headers=H(esc["tok"]), timeout=120)
    assert q.status_code == 200, q.text[:300]
    d = None
    for _ in range(10):
        time.sleep(1)
        d = seed.db.ai_custos.find_one({"office_id": esc["oid"], "servico": "assistente-ia"})
        if d:
            break
    assert d and d["user_id"] == esc["uid"] and d["rota"] == "/api/office/ai/ask", d


def _png():
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * 32 for _ in range(32))
    ch = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")


def test_medidor_servico_slug(esc):
    r = requests.post(f"{API}/office/motores/conferencia-carta/ler", files={"f": ("carta.png", _png(), "image/png")}, headers=H(esc["tok"]), timeout=180)
    print("motor ler:", r.status_code, r.text[:200])
    assert r.status_code in (200, 502), r.text[:300]
    d = None
    for _ in range(10):
        time.sleep(1)
        d = seed.db.ai_custos.find_one({"office_id": esc["oid"], "servico": "conferencia-carta"})
        if d:
            break
    assert d and d["user_id"] == esc["uid"], d


# ---------------- painel de custos (admin)
def test_admin_custos_ia(esc, admin_tok):
    r = requests.get(f"{API}/admin/custos-ia", params={"mes": MES}, headers=H(admin_tok), timeout=T)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["mes"] == MES and isinstance(d["total"], (int, float)) and d["chamadas"] >= 2 and d["usd_brl"] > 0, d
    assert all({"servico", "nome", "custo", "chamadas", "usos", "custo_por_uso"} <= set(s) for s in d["servicos"]), d["servicos"]
    assert all({"nome", "tipo", "custo", "chamadas", "mensalidade", "margem"} <= set(c) for c in d["clientes"]), d["clientes"]
    serv = {s["servico"]: s for s in d["servicos"]}
    assert "triagem" in serv and "assistente-ia" in serv, list(serv)
    cli = next((c for c in d["clientes"] if c.get("office_id") == esc["oid"]), None)
    assert cli and cli["tipo"] == "escritorio" and cli["nome"] == "TEST_ Iter172 escritorio", cli
    assert cli["mensalidade"] and cli["margem"] == round(cli["mensalidade"] - cli["custo"], 2), cli
    assert any(c["tipo"] == "visitante" for c in d["clientes"]), d["clientes"]
    print("servicos:", [(s["servico"], s["nome"], s["custo"], s["usos"], s["custo_por_uso"]) for s in d["servicos"]])
    print("cliente:", cli)


def test_admin_custos_ia_default_mes(admin_tok):
    r = requests.get(f"{API}/admin/custos-ia", headers=H(admin_tok), timeout=T)
    assert r.status_code == 200 and r.json()["mes"] == MES, r.text[:200]


@pytest.mark.parametrize("mes", ["abc", "2026-1", "202612"])
def test_admin_custos_ia_mes_invalido(admin_tok, mes):
    r = requests.get(f"{API}/admin/custos-ia", params={"mes": mes}, headers=H(admin_tok), timeout=T)
    assert r.status_code == 400 and r.json()["detail"] == "mes_invalido", r.text


def test_admin_custos_ia_mes_13(admin_tok):
    r = requests.get(f"{API}/admin/custos-ia", params={"mes": "2026-13"}, headers=H(admin_tok), timeout=T)
    assert r.status_code == 400, f"mês 13 deveria ser 400: {r.status_code} {r.text[:200]}"


def test_admin_custos_ia_nao_admin(esc):
    r = requests.get(f"{API}/admin/custos-ia", headers=H(esc["tok"]), timeout=T)
    assert r.status_code == 403, r.text
    assert requests.get(f"{API}/admin/custos-ia", timeout=T).status_code == 401
