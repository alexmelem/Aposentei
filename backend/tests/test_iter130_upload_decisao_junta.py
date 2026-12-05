"""Iter130: upload real do tipo decisao_junta (passo 1 do segundo grau) libera tem_decisao na página do serviço."""
import uuid
import requests
from test_iter123_servicos_perfis import BASE, DB


def test_upload_decisao_junta():
    email = f"test_it130up_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ up", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid, h = r.json()["user"]["user_id"], {"Authorization": f"Bearer {r.json()['session_token']}"}
    try:
        pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
        up = requests.post(f"{BASE}/upload", headers=h, data={"kind": "decisao_junta"}, files={"file": ("TEST_decisao.pdf", pdf, "application/pdf")}, timeout=60)
        assert up.status_code == 200, up.text
        assert up.json()["kind"] == "decisao_junta"
        lst = requests.get(f"{BASE}/documents", headers=h, timeout=30)
        assert lst.status_code == 200 and any(d["kind"] == "decisao_junta" for d in lst.json())
        sg = requests.get(f"{BASE}/servicos/recurso-negativa/pagina", headers=h, timeout=30).json()["segundo"]
        assert sg["tem_decisao"] is True and sg["tem_primeiro"] is False and sg["pode_contratar"] is False
    finally:
        for c in ("documents", "user_sessions", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
