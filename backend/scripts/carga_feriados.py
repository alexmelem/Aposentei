"""Carga dos feriados ESTADUAIS (27 UFs) e MUNICIPAIS das 27 capitais, anos 2025 a 2027, com a fonte de cada um.

Estaduais: gerados pela biblioteca holidays 0.108 (Vacanza), subdivisão por UF, só o que é diferente do nacional; a referência legal
de cada estado está no próprio item (pt.wikipedia.org/wiki/Feriados_no_Brasil e as leis estaduais citadas na biblioteca).
Municipais: decretos e leis das prefeituras (2025/2026) e compilações de calendário 2026 (Valor, Folha). Itens de compilação
ficam com "conferencia": "pendente" para a equipe conferir no diário oficial do município.
Data móvel municipal (Corpus Christi) entra como data do ano (AAAA-MM-DD), calculada pela Páscoa.
Idempotente: rodar de novo não duplica. Distrito Federal não tem municípios; Campo Grande não tem feriado municipal fixo em 2026.
"""
import asyncio
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, "/app/backend")
import holidays as pyholidays  # noqa: E402
from dotenv import load_dotenv  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

from normas import pascoa  # noqa: E402

load_dotenv("/app/backend/.env")
ANOS = (2025, 2026, 2027)
UFS = ("AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO")
LEI_UF = {"PR": "Lei estadual PR nº 18.384/2014", "PE": "Leis estaduais PE nº 13.386/2007 e nº 16.059/2017", "RJ": "Leis estaduais RJ nº 5.198/2008 e nº 5.243/2008",
          "SP": "Lei estadual SP nº 9.497/1997", "RS": "Lei estadual RS nº 4.850/1964", "BA": "Constituição do Estado da Bahia, art. 6º"}
FONTE_UF = "Biblioteca holidays 0.108 (github.com/vacanza/holidays), subdivisão {uf}; referência: pt.wikipedia.org/wiki/Feriados_no_Brasil"
CC = "corpus"  # marca de data móvel: Páscoa + 60
F_VALOR = "Calendário de feriados 2026 nas capitais (Valor Econômico, 01/01/2026; Folha de S.Paulo, jan/2026)"
CAPITAIS = [  # (município, UF, [(data MM-DD ou CC, nome, fonte, confirmado)])
    ("Rio Branco", "AC", [("12-28", "Aniversário de Rio Branco", "Lei municipal nº 330/1981", False)]),
    ("Maceió", "AL", [(CC, "Corpus Christi", "Decreto municipal nº 10.234/2025", True), ("08-27", "Nossa Senhora dos Prazeres", "Decreto municipal nº 10.234/2025", True),
                      ("12-08", "Nossa Senhora da Conceição", "Decreto municipal nº 10.234/2025", True)]),
    ("Macapá", "AP", [("02-04", "Aniversário de Macapá", F_VALOR, False)]),
    ("Manaus", "AM", [(CC, "Corpus Christi", "Lei municipal nº 970/2006", True), ("10-24", "Aniversário de Manaus", "Lei Orgânica do Município de Manaus", True),
                      ("12-08", "Nossa Senhora da Conceição", "Lei municipal nº 496/1999", True)]),
    ("Salvador", "BA", [(CC, "Corpus Christi", F_VALOR, False), ("06-24", "São João", F_VALOR, False), ("12-08", "Nossa Senhora da Conceição da Praia", "Lei municipal nº 1.997/1967", False)]),
    ("Fortaleza", "CE", [("04-13", "Aniversário de Fortaleza", F_VALOR, False), (CC, "Corpus Christi", F_VALOR, False)]),
    ("Vitória", "ES", [(CC, "Corpus Christi", "Diário Oficial de Vitória, 08/01/2026 (calendário 2026)", True),
                       ("09-08", "Nossa Senhora da Vitória", "Diário Oficial de Vitória, 08/01/2026 (calendário 2026)", True)]),
    ("Goiânia", "GO", [("10-24", "Aniversário de Goiânia", "Calendário do TJGO 2026", False)]),
    ("São Luís", "MA", [("06-29", "São Pedro", "Decreto municipal nº 62.168/2025", True), ("09-08", "Aniversário de São Luís", "Decreto municipal nº 62.168/2025", True),
                        ("12-08", "Nossa Senhora da Conceição", "Decreto municipal nº 62.168/2025", True)]),
    ("Cuiabá", "MT", [("04-08", "Fundação de Cuiabá", "Decreto municipal nº 11.585/2025", True), (CC, "Corpus Christi", "Decreto municipal nº 11.585/2025", True),
                      ("12-08", "Nossa Senhora da Conceição", "Decreto municipal nº 11.585/2025", True)]),
    ("Belo Horizonte", "MG", [(CC, "Corpus Christi", F_VALOR, False), ("08-15", "Assunção de Nossa Senhora", F_VALOR, False),
                              ("12-08", "Imaculada Conceição", "Lei municipal nº 1.327/1967", False)]),
    ("Belém", "PA", [(CC, "Corpus Christi", F_VALOR, False), ("12-08", "Nossa Senhora da Conceição", F_VALOR, False)]),
    ("João Pessoa", "PB", [("06-24", "São João", F_VALOR, False), ("12-08", "Nossa Senhora da Conceição", F_VALOR, False)]),
    ("Curitiba", "PR", [(CC, "Corpus Christi", "Decreto municipal de Curitiba (calendário 2026, legisladocexterno id 458542)", True),
                        ("09-08", "Nossa Senhora da Luz dos Pinhais", "Decreto municipal de Curitiba (calendário 2026, legisladocexterno id 458542)", True)]),
    ("Recife", "PE", [(CC, "Corpus Christi", F_VALOR, False), ("07-16", "Nossa Senhora do Carmo", F_VALOR, False), ("12-08", "Nossa Senhora da Conceição", "Lei municipal nº 9.777/1967", False)]),
    ("Teresina", "PI", [(CC, "Corpus Christi", F_VALOR, False), ("08-16", "Aniversário de Teresina", F_VALOR, False), ("12-08", "Nossa Senhora da Conceição", F_VALOR, False)]),
    ("Rio de Janeiro", "RJ", [("01-20", "São Sebastião", F_VALOR, False), (CC, "Corpus Christi", F_VALOR, False)]),
    ("Natal", "RN", [("01-06", "Santos Reis", "Decreto municipal nº 13.643/2025", True), (CC, "Corpus Christi", "Decreto municipal nº 13.643/2025", True),
                     ("11-21", "Nossa Senhora da Apresentação", "Decreto municipal nº 13.643/2025", True)]),
    ("Porto Alegre", "RS", [("02-02", "Nossa Senhora dos Navegantes", F_VALOR, False), (CC, "Corpus Christi", F_VALOR, False)]),
    ("Porto Velho", "RO", [("01-24", "Instalação do município", F_VALOR, False), ("05-24", "Nossa Senhora Auxiliadora", F_VALOR, False), ("10-02", "Criação do município", F_VALOR, False)]),
    ("Boa Vista", "RR", [("12-08", "Nossa Senhora da Conceição", "Decreto municipal nº 123/E/2025", True)]),
    ("Florianópolis", "SC", [("03-23", "Aniversário de Florianópolis", F_VALOR, False), (CC, "Corpus Christi", F_VALOR, False)]),
    ("São Paulo", "SP", [("01-25", "Aniversário da Cidade", "Lei municipal nº 14.485/2007; Decreto nº 64.862/2025", True),
                         (CC, "Corpus Christi", "Lei municipal nº 14.485/2007; Decreto nº 64.862/2025", True)]),
    ("Aracaju", "SE", [("03-17", "Aniversário de Aracaju", F_VALOR, False), ("12-08", "Nossa Senhora da Conceição", F_VALOR, False)]),
    ("Palmas", "TO", [("03-19", "São José", F_VALOR, False), ("05-20", "Aniversário de Palmas", F_VALOR, False)]),
]
SEM_FERIADO = [("(estado)", "MT", "Mato Grosso sem feriado estadual próprio desde 2024 (Consciência Negra passou a nacional, Lei nº 14.759/2023)"),
               ("(estado)", "MG", "Minas Gerais: Data Magna em 21/04, mesmo dia do feriado nacional de Tiradentes"),
               ("Brasília", "DF", "Distrito Federal não tem municípios (feriados distritais na carga estadual)"),
               ("Campo Grande", "MS", "Sem feriado municipal fixo no calendário 2026 (Valor, Folha)")]


def estaduais() -> list:
    out = []
    for ano in ANOS:
        nac = pyholidays.Brazil(years=ano, language="pt_BR")
        for uf in UFS:
            for d, nome in sorted(pyholidays.Brazil(years=ano, subdiv=uf, language="pt_BR").items()):
                if d in nac and nac.get(d) == nome:
                    continue
                out.append({"data": d.isoformat(), "escopo": "estadual", "uf": uf, "municipio": None, "nome": nome, "tipo": "feriado",
                            "norma": LEI_UF.get(uf, f"Legislação estadual {uf}"), "fonte": FONTE_UF.format(uf=uf), "conferencia": "pendente" if uf not in LEI_UF else "conferido"})
    return out


def municipais() -> list:
    out = []
    for ano in ANOS:
        for mun, uf, itens in CAPITAIS:
            for d, nome, fonte, ok in itens:
                dt = pascoa(ano) + timedelta(days=60) if d == CC else date(ano, int(d[:2]), int(d[3:]))
                out.append({"data": dt.isoformat(), "escopo": "municipal", "uf": uf, "municipio": mun, "nome": nome, "tipo": "feriado",
                            "norma": fonte, "fonte": fonte, "conferencia": "conferido" if ok else "pendente"})
    return out


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    n = 0
    for f in estaduais() + municipais():
        r = await db.feriados.update_one({"data": f["data"], "escopo": f["escopo"], "uf": f["uf"], "municipio": f["municipio"], "nome": f["nome"]},
                                         {"$set": {**f, "carregado_por": "carga_feriados_2026-12"}}, upsert=True)
        n += bool(r.upserted_id)
    for mun, uf, motivo in SEM_FERIADO:
        await db.feriados_sem_carga.update_one({"municipio": mun, "uf": uf}, {"$set": {"municipio": mun, "uf": uf, "motivo": motivo}}, upsert=True)
    for ano in ANOS:
        await db.calendario_anos.update_one({"ano": ano}, {"$set": {"estaduais": "27 UFs", "municipais": "27 capitais", "fonte_locais": "carga_feriados_2026-12"}})
    print("feriados novos:", n, "estaduais:", len(estaduais()), "municipais:", len(municipais()))


if __name__ == "__main__":
    asyncio.run(main())
