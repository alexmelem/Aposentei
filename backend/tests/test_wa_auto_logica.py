# Lógica server._wa_auto (resposta automática) dentro do app, com motor async e envio mockado (server._wa_envio_bruto). Rodar: pytest -n 0
import asyncio
import json
import os
import sys
import uuid

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402

load_dotenv("/app/backend/.env")
import server  # noqa: E402

OID = json.load(open("/tmp/iter375.json"))["contabil"]["office_id"]
ENVIADOS = []


async def _fake_envio(o, phone, texto):
    ENVIADOS.append((phone, texto))
    return "TEST_mid_" + uuid.uuid4().hex[:8]


async def _cfg(**kw):
    base = {**server.WA_AUTO_PADRAO, "ativo": True, "link_extra": "", "palavras": []}
    base.update(kw)
    await server.db.offices.update_one({"office_id": OID}, {"$set": {"wa_auto": base, "wa": {"instance": "t-TEST_fake", "segredo": "TEST_seg"}}})


async def _cv(fone, **kw):
    await server.db.office_wa_conversas.update_one({"office_id": OID, "phone": fone}, {"$setOnInsert": {"office_id": OID, "phone": fone, **kw}}, upsert=True)
    return await server.db.office_wa_conversas.find_one({"office_id": OID, "phone": fone}, {"_id": 0})


async def _msg(fone, txt):
    await server.db.office_wa_msgs.insert_one({"office_id": OID, "phone": fone, "msg_id": "TEST_" + uuid.uuid4().hex[:10], "de_mim": False, "texto": txt, "em": server.now_utc()})


async def main():
    orig = server._wa_envio_bruto
    server._wa_envio_bruto = _fake_envio
    res = {}
    try:
        FORA = {"dias": []}  # nenhum dia → sempre fora do horário
        DENTRO = {"dias": [0, 1, 2, 3, 4, 5, 6], "inicio": "00:00", "fim": "23:59"}
        # 1) desligado não responde
        await _cfg(ativo=False, **FORA)
        f = "5511900001001"
        res["desligado_none"] = await server._wa_auto(OID, f, "oi", await _cv(f)) is None and not ENVIADOS
        # 2) fora do horário com cliente → horário + link docs + doc_pedidos
        await _cfg(**FORA, docs_kinds=["rg_cpf", "residencia"], link_extra="https://exemplo.com/TEST")
        f = "5511900001002"
        n0 = len(ENVIADOS)
        out = await server._wa_auto(OID, f, "oi", await _cv(f, client_id="TEST_cli_wa", nome="João Silva"))
        res["fora_out"] = out
        res["fora_enviou_1"] = len(ENVIADOS) == n0 + 1
        res["fora_tem_nome_horario_link"] = bool(out) and "João" in out and "sem dias, das 08:00 às 18:00" in out and "/api/pedido/" in out and "https://exemplo.com/TEST" in out
        pd = await server.db.doc_pedidos.find_one({"office_id": OID, "client_id": "TEST_cli_wa", "por": "auto"}, {"_id": 0})
        res["doc_pedido_criado"] = bool(pd) and len(pd.get("itens") or []) >= 1
        # padrão do backend (WA_AUTO_PADRAO.docs_kinds) gera link?
        await _cfg(**FORA)
        fp = "5511900001010"
        outp = await server._wa_auto(OID, fp, "oi", await _cv(fp, client_id="TEST_cli_wa2", nome="Pedro"))
        res["padrao_docs_kinds_gera_link"] = bool(outp) and "/api/pedido/" in outp
        await _cfg(**FORA, docs_kinds=["rg_cpf", "residencia"], link_extra="https://exemplo.com/TEST")
        # repete antes do intervalo → não responde
        n1 = len(ENVIADOS)
        out2 = await server._wa_auto(OID, f, "oi de novo", await _cv(f))
        res["fora_nao_repete"] = out2 is None and len(ENVIADOS) == n1
        # msg do auto gravada na caixa com por=auto
        res["msg_auto_gravada"] = bool(await server.db.office_wa_msgs.find_one({"office_id": OID, "phone": f, "por": "auto", "de_mim": True}))
        # 3) fora sem cliente → sem link de documentos
        f = "5511900001003"
        out = await server._wa_auto(OID, f, "oi", await _cv(f, nome="Ana"))
        res["fora_sem_cliente_sem_link"] = bool(out) and "/api/pedido/" not in out
        # 4) palavra-chave a qualquer hora (dentro do horário), 1x/hora
        await _cfg(**DENTRO, palavras=[{"palavra": "Preço", "resposta": "TEST_ tabela {link}"}], link_extra="https://exemplo.com/p")
        f = "5511900001004"
        out = await server._wa_auto(OID, f, "qual o PREÇO?", await _cv(f))
        res["palavra_out"] = out
        res["palavra_ok"] = out == "TEST_ tabela https://exemplo.com/p"
        res["palavra_1x_hora"] = await server._wa_auto(OID, f, "preço?", await _cv(f)) is None
        # palavra fora do horário tem precedência sobre "fora"
        await _cfg(**FORA, palavras=[{"palavra": "endereço", "resposta": "TEST_ Rua X"}])
        f = "5511900001005"
        res["palavra_fora_precedencia"] = await server._wa_auto(OID, f, "qual o endereço", await _cv(f)) == "TEST_ Rua X"
        # 5) dentro do horário sem palavra e sem boas-vindas → nada
        await _cfg(**DENTRO)
        f = "5511900001006"
        res["dentro_sem_nada_none"] = await server._wa_auto(OID, f, "oi", await _cv(f)) is None
        # 6) boas-vindas só no 1º contato em horário
        await _cfg(**DENTRO, boas_vindas_ativo=True)
        f = "5511900001007"
        await _msg(f, "oi")
        out = await server._wa_auto(OID, f, "oi", await _cv(f, nome="Carla Souza"))
        res["boas_out"] = out
        res["boas_ok"] = bool(out) and "Carla" in out
        await _msg(f, "ainda aí?")
        res["boas_so_1x"] = await server._wa_auto(OID, f, "ainda aí?", await _cv(f)) is None
        # boas-vindas desligada no 1º contato → nada
        await _cfg(**DENTRO, boas_vindas_ativo=False)
        f = "5511900001008"
        await _msg(f, "oi")
        res["boas_off_none"] = await server._wa_auto(OID, f, "oi", await _cv(f)) is None
        # 7) envio falhando (servidor fora): carimbo 'auto' é gravado mesmo assim?
        server._wa_envio_bruto = orig
        await _cfg(**FORA)
        f = "5511900001009"
        out = await server._wa_auto(OID, f, "oi", await _cv(f))
        cv = await server.db.office_wa_conversas.find_one({"office_id": OID, "phone": f}, {"_id": 0})
        res["falha_envio_marcou_auto"] = bool((cv or {}).get("auto", {}).get("fora"))
        res["falha_envio_retorna_texto"] = out is not None
    finally:
        server._wa_envio_bruto = orig
        for c in ("office_wa_msgs", "office_wa_conversas", "office_crm_contatos"):
            await server.db[c].delete_many({"office_id": OID})
        await server.db.doc_pedidos.delete_many({"office_id": OID, "por": "auto"})
        await server.db.offices.update_one({"office_id": OID}, {"$unset": {"wa": "", "wa_auto": ""}})
    return res


def test_wa_auto_logica():
    r = asyncio.run(main())
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
    for k in ("desligado_none", "fora_enviou_1", "fora_tem_nome_horario_link", "doc_pedido_criado", "fora_nao_repete", "msg_auto_gravada", "fora_sem_cliente_sem_link",
              "padrao_docs_kinds_gera_link", "palavra_ok", "palavra_1x_hora", "palavra_fora_precedencia", "dentro_sem_nada_none", "boas_ok", "boas_so_1x", "boas_off_none"):
        assert r[k], k


if __name__ == "__main__":
    print(json.dumps(asyncio.run(main()), ensure_ascii=False, indent=1, default=str))
