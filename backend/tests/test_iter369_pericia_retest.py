# Iter369 retest: PUT /api/casos/{id}/periodos/incapacidade -> calendário (perícia/prorrogação). Usa /tmp/iter336.json.
from datetime import timedelta

import requests

from test_iter363_tempo_historico import API, H, OID, db, limpeza  # noqa: F401
from test_iter368_inicio_pericia import HOJE, _ag, _inc, _novo


def _ativos(cid, kind):
    return [x for x in _ag(cid, kind) if not x.get("removido_em")]


def teardown_module():
    db.office_agenda.delete_many({"office_id": OID, "ref": {"$regex": "^(pericia|prorrogacao):"}, "titulo": {"$regex": "TEST_i363 i369"}})


# Prorrogação: DCB no passado não cria lembrete
class TestDcbPassada:
    def test_dcb_passada_sem_prorrogacao(self):
        _, cid = _novo("i369 DcbPass")
        r = _inc(cid, temporaria=True, dcb=(HOJE - timedelta(days=3)).isoformat())
        assert r.status_code == 200, r.text
        assert _ag(cid, "prorrogacao") == [], _ag(cid, "prorrogacao")

    def test_dcb_hoje_cria(self):
        _, cid = _novo("i369 DcbHoje")
        assert _inc(cid, temporaria=True, dcb=HOJE.isoformat()).status_code == 200
        pr = _ativos(cid, "prorrogacao")
        assert len(pr) == 1 and pr[0]["data"] == HOJE.isoformat(), pr

    def test_dcb_futura_depois_passada(self):
        # lembrete criado com DCB futura; DCB corrigida para o passado -> lembrete antigo deveria sair (ou ficar sinalizado)
        _, cid = _novo("i369 DcbMuda")
        _inc(cid, temporaria=True, dcb=(HOJE + timedelta(days=30)).isoformat())
        assert len(_ativos(cid, "prorrogacao")) == 1
        _inc(cid, temporaria=True, dcb=(HOJE - timedelta(days=2)).isoformat())
        assert _ativos(cid, "prorrogacao") == [], _ativos(cid, "prorrogacao")


# Perícia apagada no calendário não volta ao salvar outros campos
class TestPericiaRemovida:
    def test_nao_recria_e_muda_data_recria(self):
        _, cid = _novo("i369 PerRem")
        pd = (HOJE + timedelta(days=10)).isoformat()
        assert _inc(cid, temporaria=True, pericia_data=pd, pericia_hora="10:00").status_code == 200
        pe = _ativos(cid, "pericia")
        assert len(pe) == 1, pe
        d = requests.delete(f"{API}/office/agenda/{pe[0]['ag_id']}", headers=H, timeout=30)
        assert d.status_code == 200, d.text
        assert _ativos(cid, "pericia") == []
        # salva outros campos, mesma perícia
        r = _inc(cid, temporaria=True, pericia_data=pd, pericia_hora="10:00", doenca_grave=True, inicio=(HOJE - timedelta(days=60)).isoformat())
        assert r.status_code == 200, r.text
        assert _ativos(cid, "pericia") == [], _ativos(cid, "pericia")
        # agenda do mês não mostra
        ag = requests.get(f"{API}/office/agenda", headers=H, params={"mes": pd[:7]}, timeout=30)
        if ag.status_code == 200:
            body = ag.json()
            rows = body if isinstance(body, list) else body.get("itens") or body.get("eventos") or []
            assert not any(x.get("ag_id") == pe[0]["ag_id"] for x in rows)
        # muda a data -> volta 1 ativo com a nova data
        pd2 = (HOJE + timedelta(days=12)).isoformat()
        _inc(cid, temporaria=True, pericia_data=pd2, pericia_hora="10:00", doenca_grave=True)
        at = _ativos(cid, "pericia")
        assert len(at) == 1 and at[0]["data"] == pd2 and at[0]["hora"] == "10:00" and at[0]["status"] == "marcado", at

    def test_muda_data_atualiza_mesmo_evento(self):
        _, cid = _novo("i369 PerUpd")
        _inc(cid, temporaria=True, pericia_data=(HOJE + timedelta(days=8)).isoformat())
        a = _ativos(cid, "pericia")
        pd2 = (HOJE + timedelta(days=9)).isoformat()
        _inc(cid, temporaria=True, pericia_data=pd2, pericia_hora="15:15")
        b = _ativos(cid, "pericia")
        assert len(b) == 1 and b[0]["ag_id"] == a[0]["ag_id"] and b[0]["data"] == pd2 and b[0]["hora"] == "15:15", b
        # salvar de novo idêntico não duplica
        _inc(cid, temporaria=True, pericia_data=pd2, pericia_hora="15:15")
        assert len(_ag(cid, "pericia")) == 1

    def test_prorrogacao_removida_nao_volta(self):
        _, cid = _novo("i369 ProRem")
        dcb = (HOJE + timedelta(days=30)).isoformat()
        _inc(cid, temporaria=True, dcb=dcb)
        pr = _ativos(cid, "prorrogacao")
        assert requests.delete(f"{API}/office/agenda/{pr[0]['ag_id']}", headers=H, timeout=30).status_code == 200
        _inc(cid, temporaria=True, dcb=dcb, ajuda_terceiro=True)
        assert _ativos(cid, "prorrogacao") == []
