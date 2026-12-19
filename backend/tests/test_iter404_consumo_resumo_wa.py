"""iter404: conta de consumo (48 dígitos) lida da foto + resumo semanal pelo WhatsApp. Requer /tmp/iter336.json."""
import io
import json
import os

import pytest
import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
CFG = json.load(open('/tmp/iter336.json'))
OWN = {"Authorization": f"Bearer {CFG['owner']['token']}"}
APO = {"Authorization": f"Bearer {CFG['apoio']['token']}"}
OUT = {"Authorization": f"Bearer {CFG['outro']['token']}"} if CFG.get('outro', {}).get('token') else None


def _m10(x):
    t, p = 0, 2
    for c in reversed(x):
        v = int(c) * p
        t += v // 10 + v % 10
        p = 1 if p == 2 else 2
    return str((10 - t % 10) % 10)


def _m11(x):
    t, p = 0, 2
    for c in reversed(x):
        t += int(c) * p
        p = 2 if p == 9 else p + 1
    r = t % 11
    return str(0 if r in (0, 1) else 11 - r)


def conta_consumo(valor_cent, ref="6"):
    """Linha de arrecadação (luz, segmento 3) válida — mesma regra do sim_boleto_resumo_nfwa."""
    dv = _m10 if ref in "67" else _m11
    sem = "83" + ref + f"{valor_cent:011d}" + "0001" + "2" * 25
    barras = sem[:3] + dv(sem) + sem[3:]
    return "".join(barras[i * 11:(i + 1) * 11] + dv(barras[i * 11:(i + 1) * 11]) for i in range(4))


def quebrar(l):
    return l[:5] + ("0" if l[5] != "0" else "1") + l[6:]


def png(linha, valor="157,80"):
    img = Image.new("RGB", (1500, 480), "white")
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    except Exception:
        f = ImageFont.load_default()
    g = " ".join(linha[i * 12:(i + 1) * 12] for i in range(4))
    rows = ["CONTA DE ENERGIA - EQUATORIAL PARA", "CNPJ 04.895.728/0001-80", "Vencimento 28/12/2026",
            f"Total a pagar R$ {valor}", "Linha digitável:", g]
    for i, t in enumerate(rows):
        d.text((30, 30 + i * 70), t, fill="black", font=f)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def ler(data, h=OWN):
    return requests.post(f"{API}/office/fornecedores/nota/ler", headers=h, files={"file": ("conta.png", data, "image/png")}, timeout=150)


# ---- Contas de consumo pela foto
class TestConsumoFoto:
    def test_conta_valida_ref6(self):
        l = conta_consumo(15780)
        r = ler(png(l))
        assert r.status_code == 200, r.text
        j = r.json()
        print("valid:", j)
        assert j.get("linha") == l, f"linha lida {j.get('linha')} != {l}"
        assert j.get("consumo") is True
        assert abs(float(j["valor"]) - 157.80) < 0.01
        assert not j.get("linha_invalida")
        assert j.get("fonte") == "ia"

    def test_conta_invalida(self):
        l = quebrar(conta_consumo(15780))
        r = ler(png(l))
        assert r.status_code == 200, r.text
        j = r.json()
        print("invalid:", j)
        assert j.get("linha_invalida") is True
        assert not j.get("linha")

    def test_conta_valida_ref8_valor_da_linha(self):
        # mod11, e o valor impresso diverge: deve prevalecer o da linha
        l = conta_consumo(23455, "8")
        r = ler(png(l, valor="999,00"))
        assert r.status_code == 200, r.text
        j = r.json()
        print("ref8:", j)
        assert j.get("linha") == l
        assert j.get("consumo") is True
        assert abs(float(j["valor"]) - 234.55) < 0.01

    def test_apoio_bloqueado(self):
        r = ler(png(conta_consumo(15780)), h=APO)
        assert r.status_code == 403, r.text


# ---- Resumo semanal: e-mail + WhatsApp
class TestResumoWhatsapp:
    def test_envio_campos(self):
        r = requests.get(f"{API}/office/conferencia-nf/envio", headers=OWN, timeout=30)
        assert r.status_code == 200
        j = r.json()
        for k in ("resumo_semanal", "resumo_whatsapp", "whatsapp_conectado"):
            assert isinstance(j.get(k), bool), (k, j)
        assert j["whatsapp_conectado"] is False

    def test_put_whatsapp_false_persiste(self):
        r = requests.put(f"{API}/office/resumo-semanal", headers=OWN, json={"ativo": True, "whatsapp": False}, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}
        j = requests.get(f"{API}/office/conferencia-nf/envio", headers=OWN, timeout=30).json()
        assert j["resumo_semanal"] is True and j["resumo_whatsapp"] is False

    def test_put_sem_whatsapp_mantem(self):
        r = requests.put(f"{API}/office/resumo-semanal", headers=OWN, json={"ativo": False}, timeout=30)
        assert r.status_code == 200
        j = requests.get(f"{API}/office/conferencia-nf/envio", headers=OWN, timeout=30).json()
        assert j["resumo_semanal"] is False and j["resumo_whatsapp"] is False

    def test_put_volta(self):
        r = requests.put(f"{API}/office/resumo-semanal", headers=OWN, json={"ativo": True, "whatsapp": True}, timeout=30)
        assert r.status_code == 200
        j = requests.get(f"{API}/office/conferencia-nf/envio", headers=OWN, timeout=30).json()
        assert j["resumo_semanal"] is True and j["resumo_whatsapp"] is True

    def test_put_apoio_403(self):
        r = requests.put(f"{API}/office/resumo-semanal", headers=APO, json={"ativo": False, "whatsapp": False}, timeout=30)
        assert r.status_code == 403, r.text

    def test_get_apoio_403(self):
        r = requests.get(f"{API}/office/conferencia-nf/envio", headers=APO, timeout=30)
        assert r.status_code == 403, r.text

    def test_put_sem_auth(self):
        r = requests.put(f"{API}/office/resumo-semanal", json={"ativo": False}, timeout=30)
        assert r.status_code in (401, 403)

    def test_put_body_invalido(self):
        r = requests.put(f"{API}/office/resumo-semanal", headers=OWN, json={"whatsapp": "x"}, timeout=30)
        assert r.status_code == 422
