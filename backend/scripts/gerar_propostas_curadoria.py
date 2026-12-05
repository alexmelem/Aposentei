"""Gera o rascunho de curadoria (atos e enunciados das teses) em data/propostas_curadoria.json.
Nada aqui vale sozinho: cada item só entra na base depois do OK da curadoria na tela Saúde da Base."""
import asyncio
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
import base_curada as bc  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "data" / "propostas_curadoria.json"
PL = "https://www.planalto.gov.br/ccivil_03/"
ATOS = {
    "AT-01": {"numero": "8.213", "data": "1991-07-24", "vigencia_inicio": "1991-07-25", "fonte": PL + "leis/l8213cons.htm", "observacao": "Planos de Benefícios da Previdência Social. DOU de 25/07/1991."},
    "AT-02": {"numero": "8.906", "data": "1994-07-04", "vigencia_inicio": "1994-07-05", "fonte": PL + "leis/l8906.htm", "observacao": "Estatuto da Advocacia e da OAB. DOU de 05/07/1994."},
    "AT-03": {"numero": "8.078", "data": "1990-09-11", "vigencia_inicio": "1991-03-11", "fonte": PL + "leis/l8078compilado.htm", "observacao": "Código de Defesa do Consumidor. Vigência 180 dias após a publicação (DOU de 12/09/1990)."},
    "AT-04": {"numero": "13.709", "data": "2018-08-14", "vigencia_inicio": "2020-09-18", "fonte": PL + "_ato2015-2018/2018/lei/l13709compilado.htm", "observacao": "LGPD. Sanções (arts. 52 a 54) desde 01/08/2021."},
    "AT-05": {"numero": "9.295", "data": "1946-05-27", "vigencia_inicio": "1946-05-28", "fonte": PL + "decreto-lei/del9295compilado.htm", "observacao": "Cria o Conselho Federal de Contabilidade e define o registro profissional."},
    "AT-06": {"numero": "128/2022 (PRES/INSS)", "data": "2022-03-28", "vigencia_inicio": "2022-03-29", "fonte": "https://www.in.gov.br/en/web/dou/-/instrucao-normativa-pres/inss-n-128-de-28-de-marco-de-2022-389275446", "observacao": "Normas de reconhecimento de direitos no INSS. Confira a versão compilada vigente."},
    "AT-10": {"numero": "991/2022 (DIRBEN/INSS)", "data": "2022-03-28", "vigencia_inicio": "2022-03-29", "fonte": "https://www.in.gov.br/en/web/dou/-/portaria-dirben/inss-n-991-de-28-de-marco-de-2022-389275230", "observacao": "Livros normativos que complementam a IN 128/2022. Confira se esta é a portaria desejada nesta linha."},
    "AT-12": {"numero": "3.048", "data": "1999-05-06", "vigencia_inicio": "1999-05-07", "fonte": PL + "decreto/d3048compilado.htm", "observacao": "Regulamento da Previdência Social."},
    "AT-14": {"numero": "RISTF", "data": "1980-10-15", "vigencia_inicio": "1980-12-01", "fonte": "https://portal.stf.jus.br/textos/verTexto.asp?servico=legislacaoRegimentoInterno", "observacao": "Regimento Interno do STF (arts. 326 e 327). Confira a emenda regimental vigente."},
    "AT-15": {"numero": "RISTJ", "data": "1989-06-22", "vigencia_inicio": "1989-07-07", "fonte": "https://www.stj.jus.br/sites/portalp/Institucional/Regimento-interno", "observacao": "Regimento Interno do STJ (arts. 256 e 257). Confira a emenda regimental vigente."},
    "AT-16": {"numero": "142/2013", "data": "2013-05-08", "vigencia_inicio": "2013-11-09", "fonte": PL + "leis/lcp/lcp142.htm", "observacao": "Aposentadoria da pessoa com deficiência. Mantida pelo art. 22 da EC 103/2019."},
}
# AT-07, AT-08, AT-09 e AT-11 não têm o ato identificado na planilha: ficam para a curadoria indicar.

SYS = ("Você é curador de uma base de teses previdenciárias brasileiras. Escreva rascunhos objetivos, em português simples, sem citar súmula, "
       "acórdão, valores ou chance de êxito. Use só os atos da lista. Responda SOMENTE JSON.")


async def main():
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    base = bc.carregar()
    atos = "\n".join(f"{c}: {a['tipo']} {v['numero']} ({v['observacao']})" for c, v in ATOS.items() for a in base["atos"] if a["codigo"] == c)
    atos += "\nAT-13: Portaria MPS 125/2026, Regimento Interno do CRPS (recursos administrativos)"
    out = {"atos": ATOS, "teses": {}}
    teses = base["teses"]
    for i in range(0, len(teses), 8):
        lote = [{k: t.get(k) for k in ("codigo", "titulo", "modulo", "familia_servico", "requisitos", "nao_afirma", "observacao")} for t in teses[i:i + 8]]
        txt = (f"Atos disponíveis:\n{atos}\n\nPara cada tese abaixo, escreva: enunciado (2 a 3 frases, o que a tese afirma), requisitos (o que precisa estar provado, "
               "em lista separada por ponto e vírgula), nao_afirma (o que a tese NÃO afirma), ato_fundamento (UM código AT-xx da lista que melhor fundamenta). "
               "Mantenha requisitos/nao_afirma já preenchidos se fizerem sentido, só melhore a redação. "
               f'Formato: {{"CODIGO": {{"enunciado": "", "requisitos": "", "nao_afirma": "", "ato_fundamento": "AT-xx"}}}}\n\nTeses:\n{json.dumps(lote, ensure_ascii=False)}')
        chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=f"cur_{i}", system_message=SYS).with_model("anthropic", "claude-sonnet-5-5")
        r = await chat.send_message(UserMessage(text=txt))
        r = r if isinstance(r, str) else getattr(r, "text", str(r))
        d = json.loads(re.search(r"\{.*\}", r, re.S).group(0))
        for c, v in d.items():
            if c in {t["codigo"] for t in teses} and v.get("ato_fundamento") in set(ATOS) | {"AT-13"}:
                out["teses"][c] = {k: str(v.get(k) or "").strip() for k in ("enunciado", "requisitos", "nao_afirma", "ato_fundamento")}
        print("lote", i, len(out["teses"]))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("ok", len(out["atos"]), len(out["teses"]))


asyncio.run(main())
