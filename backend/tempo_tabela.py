"""Quadro do tempo de contribuição no formato de demonstrativo (períodos calculados e totais por marco legal).
Cada período: início, término, descrição, contagem, tempo simples (anos/meses/dias), fator, tempo convertido, carência e idade no início.
Totais sem contar duas vezes o mesmo dia (concomitância): até a DER, até a EC 20/1998, até a Lei 9.876/1999 e até a EC 103/2019."""
import re
from datetime import date, timedelta

TIPOS = {"comum": "Normal", "especial": "Especial", "professor": "Professor", "rural": "Rural", "deficiente": "Deficiente"}
# fator de conversão do especial em comum (Decreto 3.048/99, art. 70): {grau: (mulher, homem)}
FATOR = {25: (1.2, 1.4), 20: (1.5, 1.75), 15: (2.0, 2.33)}


def chave(v: dict) -> str:
    """Identifica o vínculo para guardar o tipo escolhido pelo cliente."""
    return f"{v.get('inicio') or ''}|{str(v.get('empregador') or v.get('orgao') or '')[:40]}"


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


def montar(vinculos: list, *, sexo: str = "", nascimento=None, der=None, categoria: str = "geral", carencia_excluida: int = 0, tipos: dict = None) -> dict:
    """tipos: {chave: {"tipo": comum|especial|professor|rural|deficiente, "grau": 15|20|25 ou leve|moderada|grave, "origem": cliente|sugerido, "motivo": ""}}."""
    tipos = tipos or {}
    der = _data(der) or date.today()
    nasc = _data(nascimento)
    mulher = str(sexo).upper().startswith("F")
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
        k = chave(v)
        tp = dict(tipos.get(k) or {})
        if not tp.get("tipo"):
            tp = {"tipo": "professor" if categoria == "professor" or v.get("magisterio") else "especial" if v.get("especial") else "comum", "origem": "sugerido", "motivo": ""}
        t = tp["tipo"] if tp["tipo"] in TIPOS else "comum"
        g = int(tp.get("grau") or 25) if t == "especial" and str(tp.get("grau") or "25").isdigit() else 25
        rot = TIPOS[t] + (f" {g}" if t == "especial" and g != 25 else "") + (f" ({tp['grau']})" if t == "deficiente" and tp.get("grau") else "")
        if t == "comum" and rpps:
            rot = "RPPS (CTC)"
        elif t == "comum" and v.get("fonte") == "guia":
            rot = "Guia (GPS)"
        fe = FATOR.get(g, FATOR[25])[0 if mulher else 1] if t == "especial" else 1.0
        base = {"desc": desc, "chave": k, "origem": tp.get("origem") or "sugerido", "motivo": tp.get("motivo") or "", "confirmado": bool(tp.get("confirmado"))}
        ds = _data(tp.get("desde"))
        if ds and a < ds <= b:  # parte antes do início (ex.: da deficiência) conta como Normal
            per.append({**base, "a": a, "b": ds - timedelta(days=1), "cont": "Normal", "tipo": "comum", "fator": 1.0, "grau": None, "motivo": f"antes de {ds.strftime('%d/%m/%Y')}"})
            a = ds
        per.append({**base, "a": a, "b": b, "cont": rot, "tipo": t, "fator": fe, "grau": tp.get("grau") or (25 if t == "especial" else None)})
    per.sort(key=lambda p: p["a"])
    linhas, conv_total = [], 0.0
    for i, p in enumerate(per, 1):
        d = (p["b"] - p["a"]).days + 1
        f = p["fator"]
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
                       "carencia": _meses([(p["a"], p["b"])]), "idade": idade,
                       "chave": p["chave"], "tipo": p["tipo"], "grau": p["grau"], "origem": p["origem"], "motivo": p["motivo"], "confirmado": p["confirmado"]})
    un = _uniao([(p["a"], p["b"]) for p in per])
    tot = []
    for rot, ate in [("Até a DER " + der.strftime("%d/%m/%Y"), None)] + [(f"Até {d.strftime('%d/%m/%Y')} ({n})", d) for n, d in MARCOS]:
        if ate and ate > der:
            continue
        dd = _dias(un, ate)
        extra = 0.0
        for p in per:
            if p["fator"] > 1:
                lim = min(MARCOS[2][1], ate or der)
                if p["a"] <= lim:
                    extra += ((min(p["b"], lim) - p["a"]).days + 1) * (p["fator"] - 1)
        idade = ""
        if nasc:
            ref = ate or der
            idade = ref.year - nasc.year - ((ref.month, ref.day) < (nasc.month, nasc.day))
        simp = _soma([_cal(a, min(b, ate) if ate else b) for a, b in un if not ate or a <= ate])
        ex = _amd(extra)
        tot.append({"rotulo": rot, "simples": simp, "convertido": _soma([simp, ex]) if extra else simp, "carencia": max(0, _meses(un, ate) - (carencia_excluida if not ate else 0)), "idade": idade})
    mag = [(p["a"], p["b"]) for p in per if p["tipo"] == "professor"]
    if mag:
        dm = _dias(_uniao(mag))
        sm = _soma([_cal(a, b) for a, b in _uniao(mag)])
        tot.append({"rotulo": "Professor (magistério)", "simples": sm, "convertido": sm, "carencia": _meses(_uniao(mag)), "idade": ""})
    esp = [(p["a"], p["b"]) for p in per if p["tipo"] == "especial"]
    if esp:
        de = _dias(_uniao(esp))
        se = _soma([_cal(a, b) for a, b in _uniao(esp)])
        tot.append({"rotulo": "Atividade especial", "simples": se, "convertido": se, "carencia": _meses(_uniao(esp)), "idade": ""})
    for t, rot in (("rural", "Atividade rural"), ("deficiente", "Com deficiência")):
        xs = _uniao([(p["a"], p["b"]) for p in per if p["tipo"] == t])
        if xs:
            st = _soma([_cal(a, b) for a, b in xs])
            tot.append({"rotulo": rot, "simples": st, "convertido": st, "carencia": _meses(xs), "idade": ""})
    meses = {t: _meses(_uniao([(p["a"], p["b"]) for p in per if p["tipo"] == t])) for t in TIPOS}
    total_m = _meses(un) or 1
    princ = max(("especial", "professor", "rural", "deficiente"), key=lambda t: meses[t])
    principal = princ if meses[princ] * 2 >= total_m else "geral"
    lim = MARCOS[2][1]
    bonus = sum(((min(p["b"], lim) - p["a"]).days + 1) * (p["fator"] - 1) for p in per if p["fator"] > 1 and p["a"] <= lim)
    conc = sum((p["b"] - p["a"]).days + 1 for p in per) - _dias(un)
    pe = max((p for p in per if p["tipo"] == "especial"), key=lambda p: (p["b"] - p["a"]).days, default=None)
    pd = max((p for p in per if p["tipo"] == "deficiente"), key=lambda p: (p["b"] - p["a"]).days, default=None)
    return {"periodos": linhas, "totais": tot, "grau_especial": int(pe["grau"]) if pe and str(pe["grau"]).isdigit() else None,
            "grau_deficiencia": pd["grau"] if pd and pd["grau"] in ("leve", "moderada", "grave") else None, "meses_por_tipo": meses, "categoria_principal": principal, "bonus_conversao_meses": int(bonus // 30),
            "parametros": [("Sexo", "Feminino" if mulher else "Masculino" if sexo else "—"), ("Nascimento", nasc.strftime("%d/%m/%Y") if nasc else "—"),
                           ("DER (data de referência)", der.strftime("%d/%m/%Y")), ("Contagem", "Magistério" if categoria == "professor" else "Tempo de contribuição"),
                           ("Concomitância", f"{_amd(conc)[0]}a {_amd(conc)[1]}m {_amd(conc)[2]}d contados uma só vez" if conc > 0 else "não há"),
                           ("Conversão do especial", "fator do grau, só até 13/11/2019" if esp else "não se aplica"),
                           ("Base do cálculo", {"geral": "tempo comum (os demais cenários seguem no relatório)", "especial": "aposentadoria especial", "professor": "professor (magistério)",
                                                "rural": "aposentadoria rural", "deficiente": "pessoa com deficiência (LC 142/2013)"}[principal])]}
