"""Carga oficial pesquisada nas fontes (03/12/2026). Tudo entra em QUARENTENA até a equipe aprovar no painel.

Idempotente: rodar de novo não duplica. Valores conferidos nas publicações citadas em cada item.
"""
import asyncio
import json
import os
import sys
import urllib.request
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

load_dotenv("/app/backend/.env")
P24 = "Portaria Interministerial MPS/MF nº 2, de 11/01/2024"
P25 = "Portaria Interministerial MPS/MF nº 6, de 10/01/2025"
P26 = "Portaria Interministerial MPS/MF nº 13, de 09/01/2026"
ITENS = [
    ("salario_minimo", "2024-01", "2024-12", "1412.00", "Decreto nº 11.864, de 27/12/2023"),
    ("salario_minimo", "2025-01", "2025-12", "1518.00", "Decreto nº 12.342, de 30/12/2024"),
    ("salario_minimo", "2026-01", None, "1621.00", "Decreto nº 12.797, de 23/12/2025"),
    ("teto_contribuicao", "2024-01", "2024-12", "7786.02", P24), ("teto_contribuicao", "2025-01", "2025-12", "8157.41", P25), ("teto_contribuicao", "2026-01", None, "8475.55", P26),
    ("maior_teto_beneficio", "2024-01", "2024-12", "7786.02", P24), ("maior_teto_beneficio", "2025-01", "2025-12", "8157.41", P25), ("maior_teto_beneficio", "2026-01", None, "8475.55", P26),
    # reajuste anual dos benefícios acima do mínimo (INPC); o fator proporcional do 1º ano fica na tabela da própria portaria
    ("reajuste", "2024-01", "2024-12", "0.0371", P24), ("reajuste", "2025-01", "2025-12", "0.0477", P25), ("reajuste", "2026-01", "2026-12", "0.0390", P26),
]
FONTE_SELIC = "EC nº 113/2021, art. 3º — taxa SELIC mensal (Banco Central, série SGS 4390)"
FIXOS = [("01-01", "Confraternização Universal", "Lei nº 662/1949"), ("04-21", "Tiradentes", "Lei nº 662/1949"), ("05-01", "Dia do Trabalho", "Lei nº 662/1949"),
         ("09-07", "Independência do Brasil", "Lei nº 662/1949"), ("10-12", "Nossa Senhora Aparecida", "Lei nº 6.802/1980"), ("11-02", "Finados", "Lei nº 662/1949"),
         ("11-15", "Proclamação da República", "Lei nº 662/1949"), ("11-20", "Dia Nacional de Zumbi e da Consciência Negra", "Lei nº 14.759/2023"), ("12-25", "Natal", "Lei nº 662/1949")]
MOVEIS = [{"pascoa_mais": -2, "nome": "Sexta-feira da Paixão", "tipo": "feriado", "escopo": "nacional", "norma": "Lei nº 9.093/1995"},
          {"pascoa_mais": -48, "nome": "Carnaval (segunda-feira)", "tipo": "ponto_facultativo", "escopo": "nacional", "norma": "Portaria anual do MGI (ponto facultativo)"},
          {"pascoa_mais": -47, "nome": "Carnaval (terça-feira)", "tipo": "ponto_facultativo", "escopo": "nacional", "norma": "Portaria anual do MGI (ponto facultativo)"},
          {"pascoa_mais": 60, "nome": "Corpus Christi", "tipo": "ponto_facultativo", "escopo": "nacional", "norma": "Portaria anual do MGI (ponto facultativo)"}]
PRAZOS = [{"especie": "recurso_pagamento", "dias": 30, "contagem": "corridos", "norma": "Decreto nº 3.048/1999, art. 305, § 1º"},
          {"especie": "recurso_ordinario", "dias": 30, "contagem": "corridos", "norma": "Decreto nº 3.048/1999, art. 305, § 1º"},
          {"especie": "contrarrazoes", "dias": 30, "contagem": "corridos", "norma": "Decreto nº 3.048/1999, art. 305, § 1º"}]


def selic() -> list:
    url = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.4390/dados?formato=json&dataInicial=01/12/2021&dataFinal=30/11/2026"
    rows = json.loads(urllib.request.urlopen(url, timeout=30).read())
    out = []
    for r in rows:
        _, m, y = r["data"].split("/")
        out.append(("juros_mora", f"{y}-{m}", f"{y}-{m}", _pct(r["valor"]), FONTE_SELIC))  # % -> fração decimal exata
    return out


def _pct(p: str) -> str:
    from decimal import Decimal
    return str(Decimal(p) / Decimal(100))


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    now = datetime.now(timezone.utc)
    n = 0
    for serie, ini, fim, valor, norma in ITENS + selic():
        r = await db.norm_items.update_one({"serie": serie, "inicio": ini, "fonte_carga": "carga_oficial_2026-12"},
                                           {"$setOnInsert": {"serie": serie, "inicio": ini, "fim": fim, "valor": valor, "norma": norma, "versao": "pendente",
                                                             "status": "quarentena", "item_id": f"ni_{uuid.uuid4().hex[:10]}", "criado_por": "carga_oficial",
                                                             "fonte_carga": "carga_oficial_2026-12", "at": now}}, upsert=True)
        n += bool(r.upserted_id)
    for ano in (2025, 2026, 2027):
        for mmdd, nome, norma in FIXOS:
            await db.feriados.update_one({"data": mmdd, "escopo": "nacional", "uf": None, "municipio": None},
                                         {"$set": {"data": mmdd, "escopo": "nacional", "uf": None, "municipio": None, "nome": nome, "tipo": "feriado", "norma": norma}}, upsert=True)
        await db.calendario_anos.update_one({"ano": ano}, {"$set": {"ano": ano, "fonte": "Feriados nacionais (Leis 662/1949, 6.802/1980, 9.093/1995, 14.759/2023); estaduais e municipais: carregar por UF/município",
                                                                    "at": now, "por": "carga_oficial"}}, upsert=True)
    for m in MOVEIS:
        await db.feriados_moveis.update_one({"pascoa_mais": m["pascoa_mais"], "nome": m["nome"]}, {"$set": m}, upsert=True)
    for p in PRAZOS:
        await db.prazo_params.update_one({"especie": p["especie"]}, {"$set": {**p, "por": "carga_oficial", "at": now}}, upsert=True)
    print("itens novos em quarentena:", n)


if __name__ == "__main__":
    asyncio.run(main())
