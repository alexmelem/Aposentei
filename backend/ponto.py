"""Ponto eletrônico, RPA e PPP (dez/2026): cálculos puros, sem banco.
Espelho do ponto pela jornada cadastrada (tolerância de 10 min/dia, art. 58 §1º da CLT); RPA com INSS 11% do contribuinte individual, IRRF e ISS."""
import calendar
import math
from datetime import date, timedelta

import folha as _fp

JORNADA_PADRAO = {"entrada": "08:00", "saida": "17:00", "intervalo": 60, "dias": [0, 1, 2, 3, 4]}  # seg a sex, 8h/dia
TOLERANCIA = 10
INSS_CI = 0.11
TETO_INSS = 8475.55
PATRONAL = 0.20
SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def _min(h: str) -> int:
    """'HH:MM' em minutos; 'HH:MM+1' = batida do dia seguinte que fecha um turno noturno."""
    extra = 1440 if h.endswith("+1") else 0
    a, b = h.replace("+1", "").split(":")
    return int(a) * 60 + int(b) + extra


def hhmm(m: int) -> str:
    m = int(round(m))
    return f"{'-' if m < 0 else ''}{abs(m) // 60:02d}:{abs(m) % 60:02d}"


def minutos_dia(j: dict) -> int:
    """Minutos de um turno; saída antes da entrada = vira o dia (ex.: 19:00 às 07:00)."""
    ent, sai = _min(j["entrada"]), _min(j["saida"])
    return max(0, (sai if sai > ent else sai + 1440) - ent - int(j.get("intervalo") or 0))


def vira_dia(t: dict) -> bool:
    return _min(t["saida"]) <= _min(t["entrada"])


def turno_do_dia(j: dict, dt: date):
    """Turno previsto no dia ou None (folga). Tipos:
    semanal: dias fixos da semana; ciclo: trabalha N dias e folga M a partir de 'inicio' (12x36 = 1x1, 6x1, 4x2...);
    alternado: lista de turnos que troca a cada semana a partir de 'inicio' (ex.: manhã / tarde), nos dias da semana marcados."""
    tipo = j.get("tipo") or "semanal"
    if tipo == "ciclo":
        ini = date.fromisoformat(j["inicio"])
        n = (dt - ini).days
        ciclo = int(j.get("trabalha") or 1) + int(j.get("folga") or 1)
        return {k: j[k] for k in ("entrada", "saida", "intervalo")} if n >= 0 and n % ciclo < int(j.get("trabalha") or 1) else None
    if dt.weekday() not in (j.get("dias") or []):
        return None
    if tipo == "alternado" and j.get("turnos"):
        ini = date.fromisoformat(j["inicio"])
        semana = ((dt - timedelta(days=dt.weekday())) - (ini - timedelta(days=ini.weekday()))).days // 7
        return j["turnos"][semana % len(j["turnos"])]
    return {k: j[k] for k in ("entrada", "saida", "intervalo")}


def descricao(j: dict) -> str:
    tipo = j.get("tipo") or "semanal"
    if tipo == "ciclo":
        nome = "12x36" if (j.get("trabalha"), j.get("folga")) == (1, 1) and minutos_dia(j) + int(j.get("intervalo") or 0) == 720 else f"{j.get('trabalha')}x{j.get('folga')}"
        return f"Escala {nome}: {j['entrada']}–{j['saida']} desde {j['inicio'][8:]}/{j['inicio'][5:7]}/{j['inicio'][:4]}"
    dias = ", ".join(SEMANA[x] for x in j.get("dias") or [])
    if tipo == "alternado" and j.get("turnos"):
        return "Turnos alternados por semana: " + " / ".join(f"{t['entrada']}–{t['saida']}" for t in j["turnos"]) + f" ({dias})"
    return f"{j['entrada']}–{j['saida']}, intervalo {j.get('intervalo', 0)} min ({dias})"


def agrupar_noturno(j: dict, marcas: dict) -> dict:
    """Turno que vira o dia: batidas da madrugada que fecham o turno da véspera passam para a véspera como 'HH:MM+1'."""
    out = {k: sorted(v, key=_min) for k, v in marcas.items()}
    for iso in sorted(out):
        dt = date.fromisoformat(iso)
        ontem = (dt - timedelta(days=1)).isoformat()
        t_ontem = turno_do_dia(j, dt - timedelta(days=1))
        if not t_ontem or not vira_dia(t_ontem) or not out.get(ontem):
            continue
        limite = _min(t_ontem["saida"]) + 360  # até 6h depois da saída prevista
        while out.get(iso) and _min(out[iso][0]) <= limite:
            out[ontem] = out[ontem] + [out[iso].pop(0) + "+1"]
    return {k: v for k, v in out.items() if v}


def distancia_m(lat1, lng1, lat2, lng2) -> float:
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher, calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    return date(ano, mes, (h + l - 7 * m + 114) % 31 + 1)


def feriados_nacionais(ano: int, facultativos: bool = False) -> dict:
    """Feriados nacionais (Lei 662/49, 6.802/80, 14.759/23) e Sexta-feira Santa; Carnaval e Corpus Christi só se a empresa adotar."""
    p = pascoa(ano)
    fx = {"01-01": "Confraternização Universal", "04-21": "Tiradentes", "05-01": "Dia do Trabalho", "09-07": "Independência", "10-12": "Nossa Senhora Aparecida",
          "11-02": "Finados", "11-15": "Proclamação da República", "11-20": "Consciência Negra", "12-25": "Natal"}
    out = {f"{ano}-{k}": v for k, v in fx.items()}
    out[(p - timedelta(days=2)).isoformat()] = "Sexta-feira Santa"
    if facultativos:
        out[(p - timedelta(days=48)).isoformat()] = "Carnaval (segunda)"
        out[(p - timedelta(days=47)).isoformat()] = "Carnaval (terça)"
        out[(p + timedelta(days=60)).isoformat()] = "Corpus Christi"
    return dict(sorted(out.items()))


def feriados_ano(ano: int, facultativos: bool = False, locais: list = None) -> dict:
    """Nacionais + os da cidade/estado cadastrados pela empresa ('dd/mm' repete todo ano; 'aaaa-mm-dd' vale só naquela data)."""
    out = feriados_nacionais(ano, facultativos)
    for x in locais or []:
        d = str(x.get("data") or "")
        if len(d) == 5 and d[2] == "/":
            iso = f"{ano}-{d[3:5]}-{d[:2]}"
        elif d[:4] == str(ano):
            iso = d
        else:
            continue
        out[iso] = x.get("nome") or "Feriado local"
    return dict(sorted(out.items()))


TIPOS_BATIDA = ["entrada", "saída para almoço", "volta do almoço", "saída"]


def tipo_batida(n: int) -> str:
    """n = batidas já feitas no dia: entrada, saída para almoço, volta do almoço, saída (depois disso, extras em pares)."""
    return TIPOS_BATIDA[n] if n < 4 else ("entrada extra" if n % 2 == 0 else "saída extra")


def espelho(comp: str, jornada: dict, marcas: dict, abonos: set, ferias: set, admissao: str, demissao: str, hoje: date,
            tolerancia: int = TOLERANCIA, decisoes: dict = None, feriados: dict = None, atraso_falta: bool = False, banco: bool = False) -> dict:
    """marcas: 'AAAA-MM-DD' -> ['HH:MM', ...]; decisoes: data -> 'aceito' | 'justificado'.
    Divergência do horário (extra, atraso, falta, batida faltando, almoço curto) vale como foi batida; só não conta se a empresa justificar. Tolerância por dia definida pela empresa (padrão 10 min, art. 58 §1º).
    atraso_falta: a empresa escolheu que chegar depois da tolerância conta como falta do dia (com banco de horas, o dia inteiro vira débito no banco);
    sem isso, só os minutos de atraso são descontados (ou vão ao banco)."""
    j = {**JORNADA_PADRAO, **(jornada or {})}
    esp_dia = minutos_dia(j)
    marcas = agrupar_noturno(j, marcas)
    tol = max(0, int(tolerancia if tolerancia is not None else TOLERANCIA))
    dec = decisoes or {}
    fer = feriados or {}
    y, m = map(int, comp.split("-"))
    dias = []
    tot = {"trabalhado": 0, "previsto": 0, "extra50": 0, "extra100": 0, "atraso": 0, "faltas": 0, "incompletos": 0, "divergencias": 0, "justificados": 0, "feriados": 0}
    for d in range(1, calendar.monthrange(y, m)[1] + 1):
        dt = date(y, m, d)
        iso = dt.isoformat()
        fora = iso < (admissao or "") or (demissao and iso > demissao)
        hs = sorted(marcas.get(iso, []), key=_min)
        ms = [_min(h) for h in hs]
        trab = sum(ms[i + 1] - ms[i] for i in range(0, len(ms) - 1, 2))
        turno = turno_do_dia(j, dt)
        prev = 0 if (fora or iso in ferias or iso in abonos or iso in fer or not turno) else minutos_dia(turno)
        st, ex50, ex100, atr, falta, div = "", 0, 0, 0, 0, False
        incompleto = len(ms) % 2 == 1
        almoco = ms[2] - ms[1] if len(ms) >= 4 else None
        if fora:
            st = "fora do contrato"
        elif iso in ferias:
            st = "férias"
        elif iso in abonos:
            st = "abonado"
        elif iso in fer and not ms:
            st = f"feriado: {fer[iso]}"
        elif iso in fer and not incompleto:  # feriado trabalhado: horas em dobro (Lei 605/49, art. 9º)
            st, ex100, div = f"feriado trabalhado: {fer[iso]}", trab, True
        elif incompleto and dt < hoje:
            st, div = "batida faltando", True
        elif not ms and prev and dt < hoje:
            st, falta, div = "falta", 1, True
        elif ms and not incompleto and atraso_falta and prev and turno and ms[0] - _min(turno["entrada"]) > tol:
            if banco:  # banco de horas: o dia inteiro sai do banco, sem desconto na folha
                st, atr, div = "falta por atraso (débito no banco)", prev, True
            else:
                st, falta, div = "falta por atraso", 1, True
        elif ms and not incompleto:
            dif = trab - prev
            if dif > tol:
                ex100, ex50 = (dif, 0) if dt.weekday() == 6 and not turno else (0, dif)  # domingo fora da escala = 100%
                st, div = "hora extra", True
            elif prev and -dif > tol:
                st, atr, div = "atraso/saída antecipada", -dif, True
            else:
                st = "ok"
            if prev and almoco is not None and turno.get("intervalo") and almoco + tol < int(turno["intervalo"]):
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
        dias.append({"data": iso, "semana": SEMANA[dt.weekday()], "batidas": hs, "turno": f"{turno['entrada']}–{turno['saida']}" if turno else None, "trabalhado": trab, "previsto": prev, "extra50": ex50, "extra100": ex100, "atraso": atr,
                     "almoco": almoco, "situacao": st, "divergente": div, "decisao": decisao})
        tot["trabalhado"] += trab
        tot["previsto"] += prev if dt < hoje or ms else 0
        tot["extra50"] += ex50
        tot["extra100"] += ex100
        tot["atraso"] += atr
        tot["faltas"] += falta
        tot["feriados"] += 1 if iso in fer and not fora else 0
    folha = {"he50": round(tot["extra50"] / 60, 2), "he100": round(tot["extra100"] / 60, 2), "faltas_dias": tot["faltas"], "atrasos_horas": round(tot["atraso"] / 60, 2)}
    return {"jornada": j, "descricao": descricao(j), "minutos_dia": esp_dia, "tolerancia": tol, "feriados": {k: v for k, v in fer.items() if k.startswith(comp)}, "dias": dias, "totais": tot, "folha": folha}


def rpa(bruto: float, iss_pct: float = 0, iss_retido: bool = False, dependentes: int = 0) -> dict:
    """Recibo de autônomo: INSS 11% até o teto (retido pela empresa), IRRF da tabela mensal e ISS quando o município manda reter."""
    bruto = _fp.r2(bruto)
    inss = _fp.r2(min(bruto, TETO_INSS) * INSS_CI)
    irrf = _fp.irrf(bruto, inss, dependentes)
    iss = _fp.r2(bruto * (iss_pct or 0) / 100)
    liquido = _fp.r2(bruto - inss - irrf - (iss if iss_retido else 0))
    return {"bruto": bruto, "inss": inss, "irrf": irrf, "iss": iss, "iss_pct": iss_pct or 0, "iss_retido": bool(iss_retido), "liquido": liquido,
            "patronal": _fp.r2(bruto * PATRONAL), "custo_total": _fp.r2(bruto + bruto * PATRONAL)}
