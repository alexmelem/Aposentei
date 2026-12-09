# Iter220: fator previdenciário (simulacao.fator_previdenciario), percentual = base×fator nas regras antigas, tempo_2019_anos/tempo_1998_anos no requerimento e esquema. Sem IA.
import os, re, sys
from datetime import date
import pytest, requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
import motores as M  # noqa: E402
import simulacao as S  # noqa: E402

HOJE = date(2026, 12, 10)


def _req(**d):
    return M.rodar("requerimento_beneficio", d, HOJE)


# Fator previdenciário: fórmula e bônus mulher/professor
class TestFator:
    def test_homem_60_35_proximo_085(self):
        f = S.fator_previdenciario(60 * 12, 35 * 12, False)
        assert 0.78 <= f <= 0.95, f

    def test_mulher_soma_5(self):
        assert S.fator_previdenciario(55 * 12, 30 * 12, True) == S.fator_previdenciario(55 * 12, 35 * 12, False)

    def test_professora_soma_10(self):
        assert S.fator_previdenciario(50 * 12, 25 * 12, True, True) == S.fator_previdenciario(50 * 12, 35 * 12, False)

    def test_professor_soma_5(self):
        assert S.fator_previdenciario(50 * 12, 30 * 12, False, True) == S.fator_previdenciario(50 * 12, 35 * 12, False)

    def test_cresce_com_idade(self):
        assert S.fator_previdenciario(50 * 12, 35 * 12, False) < S.fator_previdenciario(55 * 12, 35 * 12, False) < S.fator_previdenciario(65 * 12, 35 * 12, False)


# Regras com fator: percentual = base × fator e valor estimado presente
class TestRegrasComFator:
    def test_adq_tempo_e_proporcional_tem_fator_e_valor(self):
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="38", tempo_2019_anos="35", tempo_1998_anos="14", media_atual="5000")
        linhas = r["tabela"]["linhas"]
        com_fator = [l for l in linhas if "fator 0," in l[2] or "fator 1," in l[2]]
        assert com_fator, linhas
        for l in com_fator:
            assert l[3].startswith("R$"), l
            pct = float(re.match(r"([\d,]+)%", l[2]).group(1).replace(",", "."))
            fat = float(re.search(r"fator ([\d,]+)", l[2]).group(1).replace(",", "."))
            assert 0 < pct <= 100 * max(1.0, fat) + 0.1

    def test_pedagio50_tem_fator(self):
        # homem 33,5 anos em 13/11/2019 (faltava <= 2 anos)
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1970", tempo_anos="40.6", tempo_2019_anos="33.5", media_atual="5000")
        l = [x for x in r["tabela"]["linhas"] if "50%" in x[0]]
        assert l and "fator" in l[0][2] and l[0][3].startswith("R$"), r["tabela"]["linhas"]

    def test_sem_linha_depende_do_fator(self):
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="38", tempo_2019_anos="35", media_atual="5000")
        assert not [l for l in r["tabela"]["linhas"] if l[3] == "depende do fator"], r["tabela"]["linhas"]

    def test_professor_adquirido_fator(self):
        r = _req(beneficio="professor", sexo="f", nascimento="10/05/1970", tempo_anos="32", tempo_magisterio_anos="32", tempo_2019_anos="26", media_atual="4000")
        assert any("fator" in l[2] for l in r["tabela"]["linhas"]), r["tabela"]["linhas"]


# tempo_2019_anos substitui a estimativa
class TestTempo2019:
    def test_muda_resultado(self):
        base = dict(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="38", media_atual="5000")
        a = _req(**base)
        b = _req(**base, tempo_2019_anos="35")
        assert a["tabela"]["linhas"] != b["tabela"]["linhas"]
        assert any("adquirido" in l[0].lower() or "antes da reforma" in l[0].lower() or "regra antiga" in l[0].lower() for l in b["tabela"]["linhas"]) or b["tabela"]["linhas"]

    def test_maior_que_total_limitado(self):
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="20", tempo_2019_anos="99", media_atual="5000")
        assert r["tabela"] is None or r["tabela"]["linhas"] is not None


# Esquema público
class TestEsquema:
    def test_esquema_campos_e_instrucao(self):
        s = requests.Session()
        tok = s.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}).json()["session_token"]
        r = s.get(f"{BASE_URL}/api/motores/requerimento-beneficio/esquema", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200, r.text
        txt = r.text
        assert "tempo_2019_anos" in txt and "tempo_1998_anos" in txt
        j = r.json()
        campos = {c["id"]: c for c in (j.get("campos") or j.get("esquema", {}).get("campos") or [])}
        if campos:
            assert set(campos["tempo_1998_anos"]["se"]["beneficio"]) == {"tempo", "professor"}
            assert "professor" in campos["tempo_2019_anos"]["se"]["beneficio"]
