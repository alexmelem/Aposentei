# Iter 323: GET /api/casos/{caso_id}/parecer-hibrido (pendências críticas que travam a emissão final do parecer)
import os
import uuid

import pytest
import requests

from conftest import _banco, cpf_valido

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"


@pytest.fixture(scope="module")
def conta():
    """Conta TEST_ nova (CPF + PIN), para não mexer no 'meu-caso' das contas de demonstração."""
    cpf = cpf_valido()
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_ Parecer Hibrido", "pin": "4821", "aceite": True})
    assert r.status_code == 200, r.text
    tok, uid = r.json()["session_token"], r.json()["user"]["user_id"]
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}"})
    yield s, uid
    db = _banco()
    db.casos_periodos.delete_many({"chave": f"u:{uid}"})
    db.users.delete_one({"user_id": uid})


class TestParecerHibrido:
    def test_sem_token_401(self):
        r = requests.get(f"{BASE}/casos/meu-caso/parecer-hibrido")
        assert r.status_code == 401

    def test_sem_vinculos_bloqueado(self, conta):
        s, _ = conta
        r = s.get(f"{BASE}/casos/meu-caso/parecer-hibrido")
        assert r.status_code == 200, r.text
        d = r.json()
        assert set(d) >= {"caso_id", "total_vinculos", "pendencias_criticas", "bloqueado_para_emissao_parecer", "aviso_escopo"}
        assert d["caso_id"] == "meu-caso" and d["total_vinculos"] == 0
        assert d["bloqueado_para_emissao_parecer"] is True
        assert any(p["texto"].startswith("Nenhum vínculo") for p in d["pendencias_criticas"])
        assert isinstance(d["aviso_escopo"], str) and d["aviso_escopo"]

    def test_periodos_validos_desbloqueia(self, conta):
        s, _ = conta
        body = {"modo": "periodos", "periodos": [{"pid": "m1", "inicio": "2000-01-01", "fim": "2010-12-31", "empresa": "TEST_ Empresa A", "tipo": "comum"}]}
        r = s.put(f"{BASE}/casos/meu-caso/periodos", json=body)
        assert r.status_code == 200, r.text
        d = s.get(f"{BASE}/casos/meu-caso/parecer-hibrido").json()
        assert d["total_vinculos"] == 1
        assert d["pendencias_criticas"] == [] and d["bloqueado_para_emissao_parecer"] is False

    def test_put_rejeita_fim_antes_inicio(self, conta):
        s, _ = conta
        body = {"modo": "periodos", "periodos": [{"pid": "m2", "inicio": "2010-01-01", "fim": "2005-01-01", "empresa": "TEST_ B"}]}
        r = s.put(f"{BASE}/casos/meu-caso/periodos", json=body)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "TP-01"

    def test_fim_antes_inicio_vira_pendencia(self, conta):
        # PUT bloqueia esse caso; dado legado/gravado direto no banco deve aparecer como pendência
        s, uid = conta
        _banco().casos_periodos.update_one({"chave": f"u:{uid}", "caso_id": "meu-caso"}, {"$set": {"periodos": [
            {"pid": "m1", "inicio": "2000-01-01", "fim": "2010-12-31", "empresa": "TEST_ Empresa A"},
            {"pid": "m3", "inicio": "2015-01-01", "fim": "2012-01-01", "empresa": "TEST_ Invertida"},
            {"pid": "m4", "inicio": "", "fim": "2012-01-01", "empresa": ""},
            {"pid": "m5", "inicio": "2015-01-01", "fim": "2012-01-01", "empresa": "TEST_ Ignorada", "desconsiderar": True}]}})
        d = s.get(f"{BASE}/casos/meu-caso/parecer-hibrido").json()
        assert d["total_vinculos"] == 3
        assert d["bloqueado_para_emissao_parecer"] is True
        txt = {(p["vinculo"], p["texto"]) for p in d["pendencias_criticas"]}
        assert ("TEST_ Invertida", "Data de fim anterior à de início.") in txt
        assert ("Vínculo sem nome", "Data de início ou fim faltando ou inválida.") in txt
        assert not any(v == "TEST_ Ignorada" for v, _ in txt)

    def test_modo_direto_sem_periodos_nao_bloqueia(self, conta):
        s, _ = conta
        r = s.put(f"{BASE}/casos/meu-caso/periodos", json={"modo": "direto", "periodos": [], "tempo_direto_dias": 5000})
        assert r.status_code == 200, r.text
        d = s.get(f"{BASE}/casos/meu-caso/parecer-hibrido").json()
        assert d["bloqueado_para_emissao_parecer"] is False

    def test_caso_alheio_404(self, conta):
        s, _ = conta
        r = s.get(f"{BASE}/casos/case_{uuid.uuid4().hex[:10]}/parecer-hibrido")
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CS-01"

    def test_demo_login_e_parecer(self):
        r = requests.post(f"{BASE}/auth/login", json={"email": "revisao@aposentei.com", "password": "Revisao2026"})
        assert r.status_code == 200, r.text
        tok = r.json()["session_token"]
        r = requests.get(f"{BASE}/casos/meu-caso/parecer-hibrido", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200 and "bloqueado_para_emissao_parecer" in r.json()
