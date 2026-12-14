"""Quadro do tempo de contribuição no formato de demonstrativo (períodos calculados e totais por marco legal).
Cada período: início, término, descrição, contagem, tempo simples (anos/meses/dias), fator, tempo convertido, carência e idade no início.
Totais sem contar duas vezes o mesmo dia (concomitância): até a DER, até a EC 20/1998, até a Lei 9.876/1999 e até a EC 103/2019."""
import re
from datetime import date, timedelta

MARCOS = [("EC 20/1998", date(1998, 12, 16)), ("Lei 9.876/1999", date(1999, 11, 28)), ("EC 103/2019", date(2019, 11, 13))]


def _data(v, fim=False):
    s = str(v or "").strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2}).*", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return date(int(m[3]), int(m[2]), int(m[1]))
    m = re.fullmatch(r"(\d{1,2})/(\d{4})", s)  # competência mm/aaaa: início no dia 1, fim no último dia
    if m:
        d = date(int(m[2]), int(m[1]), 1)
        return (date(d.year + d.month // 12, d.month % 12 + 1, 1) - timedelta(days=1)) if fim else d
    return None


def _amd(dias: int) -> tuple:
    """Dias corridos em anos, meses e dias (ano de 365 dias e mês de 30, como no extrato do INSS)."""
    dias = max(0, int(round(dias)))
    return dias // 365, (dias % 365) // 30, (dias % 365) % 30


def _cal(a: date, b: date) -> tuple:
    """Tempo de calendário de a até b (inclusive), em anos, meses e dias, como no demonstrativo da contagem judicial/administrativa."""
    e = b + timedelta(days=1)
    y, m, d = e.year - a.year, e.month - a.month, e.day - a.day
    if d < 0:
        m -= 1
        pm = (e.replace(day=1) - timedelta(days=1))
        d += pm.day if a.day <= pm.day else a.day
    if m < 0:
        y, m = y - 1, m + 12
    return y, m, d


def _soma(ts) -> tuple:
    y, m, d = (sum(t[i] for t in ts) for i in range(3))
    m, d = m + d // 30, d % 30
    return y + m // 12, m % 12, d


def _uniao(ints):
    out = []
    for a, b in sorted(ints):
        if out and a <= out[-1][1] + timedelta(days=1):
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _dias(ints, ate=None):
    t = 0
    for a, b in ints:
        b = min(b, ate) if ate else b
        if b >= a:
            t += (b - a).days + 1
    return t


def _meses(ints, ate=None):
    ms = set()
    for a, b in ints:
        b = min(b, ate) if ate else b
        y, m = a.year, a.month
        while (y, m) <= (b.year, b.month) and b >= a:
            ms.add((y, m))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return len(ms)


def montar(vinculos: list, *, sexo: str = "", nascimento=None, der=None, categoria: str = "geral", carencia_excluida: int = 0) -> dict:
    der = _data(der) or date.today()
    nasc = _data(nascimento)
    mulher = str(sexo).upper().startswith("F")
    fator_esp = 1.2 if mulher else 1.4  # especial de 25 anos convertido em comum (até 13/11/2019)
    per = []
    for v in vinculos or []:
        if not isinstance(v, dict):
            continue
        a = _data(v.get("inicio"))
        b = _data(v.get("fim"), True) or _data(v.get("ultima"), True) or der
        if not a or b < a:
            continue
        b = min(b, der)
        desc = str(v.get("empregador") or v.get("orgao") or "Vínculo").split(" (")[0][:60]
        rpps = bool(v.get("rpps") or v.get("regime") == "rpps")
        cont = ("Magistério" if categoria == "professor" or v.get("magisterio") else
                "Especial" if v.get("especial") else "RPPS (CTC)" if rpps else "Guia (GPS)" if v.get("fonte") == "guia" else "Comum")
        per.append({"a": a, "b": b, "desc": desc, "cont": cont})
    per.sort(key=lambda p: p["a"])
    linhas, conv_total = [], 0.0
    for i, p in enumerate(per, 1):
        d = (p["b"] - p["a"]).days + 1
        f = fator_esp if p["cont"] == "Especial" else 1.0
        # conversão do especial só até 13/11/2019 (EC 103/2019, art. 25, § 2º)
        lim = MARCOS[2][1]
        dc = d if f == 1.0 else (min(p["b"], lim) - p["a"]).days + 1 if p["a"] <= lim else 0
        conv = d + (dc * (f - 1) if dc > 0 else 0)
        conv_total += conv - d
        idade = ""
        if nasc:
            idade = p["a"].year - nasc.year - ((p["a"].month, p["a"].day) < (nasc.month, nasc.day))
        linhas.append({"n": i, "inicio": p["a"].strftime("%d/%m/%Y"), "fim": p["b"].strftime("%d/%m/%Y"), "descricao": p["desc"], "contagem": p["cont"],
                       "simples": _cal(p["a"], p["b"]), "fator": f"{f:.2f}".replace(".", ","), "convertido": _soma([_cal(p["a"], p["b"]), _amd(conv - d)]) if conv > d else _cal(p["a"], p["b"]),
                       "carencia": _meses([(p["a"], p["b"])]), "idade": idade})
    un = _uniao([(p["a"], p["b"]) for p in per])
    tot = []
    for rot, ate in [("Até a DER " + der.strftime("%d/%m/%Y"), None)] + [(f"Até {d.strftime('%d/%m/%Y')} ({n})", d) for n, d in MARCOS]:
        if ate and ate > der:
            continue
        dd = _dias(un, ate)
        extra = 0.0
        for p in per:
            if p["cont"] == "Especial":
                lim = min(MARCOS[2][1], ate or der)
                if p["a"] <= lim:
                    extra += ((min(p["b"], lim) - p["a"]).days + 1) * (fator_esp - 1)
        idade = ""
        if nasc:
            ref = ate or der
            idade = ref.year - nasc.year - ((ref.month, ref.day) < (nasc.month, nasc.day))
        simp = _soma([_cal(a, min(b, ate) if ate else b) for a, b in un if not ate or a <= ate])
        ex = _amd(extra)
        tot.append({"rotulo": rot, "simples": simp, "convertido": _soma([simp, ex]) if extra else simp, "carencia": max(0, _meses(un, ate) - (carencia_excluida if not ate else 0)), "idade": idade})
    mag = [(p["a"], p["b"]) for p in per if p["cont"] == "Magistério"]
    if mag:
        dm = _dias(_uniao(mag))
        sm = _soma([_cal(a, b) for a, b in _uniao(mag)])
        tot.append({"rotulo": "Magistério", "simples": sm, "convertido": sm, "carencia": _meses(_uniao(mag)), "idade": ""})
    esp = [(p["a"], p["b"]) for p in per if p["cont"] == "Especial"]
    if esp:
        de = _dias(_uniao(esp))
        se = _soma([_cal(a, b) for a, b in _uniao(esp)])
        tot.append({"rotulo": "Atividade especial", "simples": se, "convertido": se, "carencia": _meses(_uniao(esp)), "idade": ""})
    conc = sum((p["b"] - p["a"]).days + 1 for p in per) - _dias(un)
    return {"periodos": linhas, "totais": tot,
            "parametros": [("Sexo", "Feminino" if mulher else "Masculino" if sexo else "—"), ("Nascimento", nasc.strftime("%d/%m/%Y") if nasc else "—"),
                           ("DER (data de referência)", der.strftime("%d/%m/%Y")), ("Contagem", "Magistério" if categoria == "professor" else "Tempo de contribuição"),
                           ("Concomitância", f"{_amd(conc)[0]}a {_amd(conc)[1]}m {_amd(conc)[2]}d contados uma só vez" if conc > 0 else "não há"),
                           ("Conversão do especial", f"fator {fator_esp:.1f} até 13/11/2019".replace(".", ",") if esp else "não se aplica")]}
