"""Ponto eletrônico, RPA e PPP (dez/2026): cálculos puros, sem banco.
Espelho do ponto pela jornada cadastrada (tolerância de 10 min/dia, art. 58 §1º da CLT); RPA com INSS 11% do contribuinte individual, IRRF e ISS."""
import calendar
import math
from datetime import date

import folha as _fp

JORNADA_PADRAO = {"entrada": "08:00", "saida": "17:00", "intervalo": 60, "dias": [0, 1, 2, 3, 4]}  # seg a sex, 8h/dia
TOLERANCIA = 10
INSS_CI = 0.11
TETO_INSS = 8475.55
PATRONAL = 0.20
SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def _min(h: str) -> int:
    a, b = h.split(":")
    return int(a) * 60 + int(b)


def hhmm(m: int) -> str:
    m = int(round(m))
    return f"{'-' if m < 0 else ''}{abs(m) // 60:02d}:{abs(m) % 60:02d}"


def minutos_dia(j: dict) -> int:
    return max(0, _min(j["saida"]) - _min(j["entrada"]) - int(j.get("intervalo") or 0))


def distancia_m(lat1, lng1, lat2, lng2) -> float:
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


TIPOS_BATIDA = ["entrada", "saída para almoço", "volta do almoço", "saída"]


def tipo_batida(n: int) -> str:
    """n = batidas já feitas no dia: entrada, saída para almoço, volta do almoço, saída (depois disso, extras em pares)."""
    return TIPOS_BATIDA[n] if n < 4 else ("entrada extra" if n % 2 == 0 else "saída extra")


def espelho(comp: str, jornada: dict, marcas: dict, abonos: set, ferias: set, admissao: str, demissao: str, hoje: date,
            tolerancia: int = TOLERANCIA, decisoes: dict = None) -> dict:
    """marcas: 'AAAA-MM-DD' -> ['HH:MM', ...]; decisoes: data -> 'aceito' | 'justificado'.
    Divergência do horário (extra, atraso, falta, batida faltando, almoço curto) vale como foi batida; só não conta se a empresa justificar. Tolerância por dia definida pela empresa (padrão 10 min, art. 58 §1º)."""
    j = {**JORNADA_PADRAO, **(jornada or {})}
    esp_dia = minutos_dia(j)
    tol = max(0, int(tolerancia if tolerancia is not None else TOLERANCIA))
    dec = decisoes or {}
    y, m = map(int, comp.split("-"))
    dias = []
    tot = {"trabalhado": 0, "previsto": 0, "extra50": 0, "extra100": 0, "atraso": 0, "faltas": 0, "incompletos": 0, "divergencias": 0, "justificados": 0}
    for d in range(1, calendar.monthrange(y, m)[1] + 1):
        dt = date(y, m, d)
        iso = dt.isoformat()
        fora = iso < (admissao or "") or (demissao and iso > demissao)
        hs = sorted(marcas.get(iso, []))
        ms = [_min(h) for h in hs]
        trab = sum(ms[i + 1] - ms[i] for i in range(0, len(ms) - 1, 2))
        prev = 0 if (fora or iso in ferias or iso in abonos or dt.weekday() not in j["dias"]) else esp_dia
        st, ex50, ex100, atr, falta, div = "", 0, 0, 0, 0, False
        incompleto = len(ms) % 2 == 1
        almoco = ms[2] - ms[1] if len(ms) >= 4 else None
        if fora:
            st = "fora do contrato"
        elif iso in ferias:
            st = "férias"
        elif iso in abonos:
            st = "abonado"
        elif incompleto and dt < hoje:
            st, div = "batida faltando", True
        elif not ms and prev and dt < hoje:
            st, falta, div = "falta", 1, True
        elif ms and not incompleto:
            dif = trab - prev
            if dif > tol:
                ex100, ex50 = (dif, 0) if dt.weekday() == 6 else (0, dif)
                st, div = "hora extra", True
            elif prev and -dif > tol:
                st, atr, div = "atraso/saída antecipada", -dif, True
            else:
                st = "ok"
            if prev and almoco is not None and j.get("intervalo") and almoco + tol < int(j["intervalo"]):
                st, div = (st + " · almoço curto") if st != "ok" else "almoço curto", True
        elif not prev:
            st = "folga"
        decisao = dec.get(iso) if div else None
        if decisao == "justificado":  # empresa justificou: não paga extra nem desconta
            ex50 = ex100 = atr = falta = 0
            tot["justificados"] += 1
        elif div:
            tot["divergencias"] += 1
        if st == "batida faltando" and decisao != "justificado":
            tot["incompletos"] += 1
        dias.append({"data": iso, "semana": SEMANA[dt.weekday()], "batidas": hs, "trabalhado": trab, "previsto": prev, "extra50": ex50, "extra100": ex100, "atraso": atr,
                     "almoco": almoco, "situacao": st, "divergente": div, "decisao": decisao})
        tot["trabalhado"] += trab
        tot["previsto"] += prev if dt < hoje or ms else 0
        tot["extra50"] += ex50
        tot["extra100"] += ex100
        tot["atraso"] += atr
        tot["faltas"] += falta
    folha = {"he50": round(tot["extra50"] / 60, 2), "he100": round(tot["extra100"] / 60, 2), "faltas_dias": tot["faltas"], "atrasos_horas": round(tot["atraso"] / 60, 2)}
    return {"jornada": j, "minutos_dia": esp_dia, "tolerancia": tol, "dias": dias, "totais": tot, "folha": folha}


def rpa(bruto: float, iss_pct: float = 0, iss_retido: bool = False, dependentes: int = 0) -> dict:
    """Recibo de autônomo: INSS 11% até o teto (retido pela empresa), IRRF da tabela mensal e ISS quando o município manda reter."""
    bruto = _fp.r2(bruto)
    inss = _fp.r2(min(bruto, TETO_INSS) * INSS_CI)
    irrf = _fp.irrf(bruto, inss, dependentes)
    iss = _fp.r2(bruto * (iss_pct or 0) / 100)
    liquido = _fp.r2(bruto - inss - irrf - (iss if iss_retido else 0))
    return {"bruto": bruto, "inss": inss, "irrf": irrf, "iss": iss, "iss_pct": iss_pct or 0, "iss_retido": bool(iss_retido), "liquido": liquido,
            "patronal": _fp.r2(bruto * PATRONAL), "custo_total": _fp.r2(bruto + bruto * PATRONAL)}
