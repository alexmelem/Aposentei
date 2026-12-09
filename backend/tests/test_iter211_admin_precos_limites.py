"""Iter 211: /api/admin/precos — inf/nan, negativos, 0 em plano/pacote, >100000 e tipos errados: 400 sem aplicar nada (tudo ou nada)."""
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
ORIG = {"planos": {"Básico": 49.9, "Intermediário": 149.9, "Pró": 229.9}, "usuario_extra": 49.9,
        "extras": {"marca_propria": 149, "peca": 60, "folha": 100, "ia": 129},
        "pacotes_ia": {"5": 49.9, "10": 99.8, "20": 199.6}}


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login falhou")
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.put(f"{BASE}/admin/precos", json=ORIG, headers=h, timeout=30).status_code == 200
    yield h
    assert requests.put(f"{BASE}/admin/precos", json=ORIG, headers=h, timeout=30).status_code == 200  # restaura sempre


def _get(h):
    return requests.get(f"{BASE}/admin/precos", headers=h, timeout=30).json()


BAD = [
    ("inf_plano", {"planos": {"Básico": "inf"}}),
    ("Infinity_plano", {"planos": {"Básico": "Infinity"}}),
    ("nan_pacote", {"pacotes_ia": {"5": "nan"}}),
    ("inf_extra", {"extras": {"peca": "inf"}}),
    ("neg_usuario_extra", {"usuario_extra": -1}),
    ("neg_extra", {"extras": {"folha": -0.5}}),
    ("zero_plano", {"planos": {"Pró": 0}}),
    ("zero_pacote", {"pacotes_ia": {"10": 0}}),
    ("acima_100k_plano", {"planos": {"Básico": 100000.01}}),
    ("acima_100k_extra", {"extras": {"ia": 1e9}}),
    ("virgula_string", {"planos": {"Básico": "49,90"}}),
    ("null_plano", {"planos": {"Básico": None}}),
    ("planos_lista", {"planos": [1, 2]}),
    ("pacotes_string", {"pacotes_ia": "x"}),
]


# Cada payload inválido junto com uma mudança VÁLIDA: tem de dar 400 e NADA pode mudar (tudo ou nada)
@pytest.mark.parametrize("nome,bad", BAD, ids=[b[0] for b in BAD])
def test_rejeita_sem_aplicar(adm, nome, bad):
    before = _get(adm)
    body = {"usuario_extra": 77.7, "extras": {"marca_propria": 222}, **bad} if "usuario_extra" not in bad and "extras" not in bad else {"planos": {"Intermediário": 777}, **bad}
    r = requests.put(f"{BASE}/admin/precos", json=body, headers=adm, timeout=30)
    assert r.status_code == 400, f"{nome}: {r.status_code} {r.text[:120]}"
    assert _get(adm) == before, f"{nome}: aplicou parcialmente"


# Limites aceitos: 0 em extra/usuario_extra, 100000 exato, 0.01 em plano; depois restaura
def test_limites_validos(adm):
    r = requests.put(f"{BASE}/admin/precos", json={"usuario_extra": 0, "extras": {"peca": 0}, "planos": {"Básico": 100000}, "pacotes_ia": {"5": 0.01}}, headers=adm, timeout=30)
    assert r.status_code == 200, r.text[:200]
    d = _get(adm)
    assert d["planos"]["Básico"] == 100000 and d["usuario_extra"] == 0 and d["pacotes_ia"]["5"] == 0.01
    assert requests.put(f"{BASE}/admin/precos", json=ORIG, headers=adm, timeout=30).status_code == 200
    d = _get(adm)
    assert d["planos"] == ORIG["planos"] and d["usuario_extra"] == 49.9 and {str(k): v for k, v in d["pacotes_ia"].items()} == ORIG["pacotes_ia"]
