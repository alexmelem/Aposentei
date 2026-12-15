"""Leitura de extrato bancário (OFX dos bancos brasileiros ou CSV exportado) e pareamento com contas a pagar/receber."""
import csv
import hashlib
import io
import re
from datetime import date, datetime, timedelta


def _txt(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1", "ignore")


def _num(s: str) -> float:
    s = re.sub(r"[^\d,.\-]", "", (s or "").strip())
    if not s or s in "-.,":
        raise ValueError
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def _data(s: str) -> date:
    s = (s or "").strip()[:10]
    for f in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            continue
    raise ValueError


def _ofx(t: str) -> list:
    out = []
    for bloco in re.split(r"<STMTTRN>", t, flags=re.I)[1:]:
        bloco = re.split(r"</STMTTRN>|</BANKTRANLIST>", bloco, flags=re.I)[0]
        tag = lambda n: (re.search(rf"<{n}>([^<\r\n]*)", bloco, re.I) or [None, ""])[1].strip()
        try:
            v, d = float(tag("TRNAMT").replace(",", ".")), datetime.strptime(tag("DTPOSTED")[:8], "%Y%m%d").date()
        except ValueError:
            continue
        out.append({"data": d, "valor": v, "descricao": (tag("MEMO") or tag("NAME") or tag("TRNTYPE"))[:160], "fitid": tag("FITID")})
    return out


def _csv(t: str) -> list:
    linhas = [l for l in t.splitlines() if l.strip()]
    if not linhas:
        return []
    sep = max((";", ",", "\t"), key=lambda c: linhas[0].count(c))
    rows = list(csv.reader(io.StringIO("\n".join(linhas)), delimiter=sep))
    cab = [c.strip().lower() for c in rows[0]]
    achar = lambda *ks: next((i for i, c in enumerate(cab) if any(k in c for k in ks)), None)
    i_d, i_v = achar("data"), achar("valor", "montante", "quantia")
    i_desc = achar("hist", "descr", "lançamento", "lancamento", "memo", "detalhe")
    i_cred, i_deb = achar("crédito", "credito", "entrada"), achar("débito", "debito", "saída", "saida")
    corpo = rows[1:]
    if i_d is None:  # sem cabeçalho: data, descrição, valor
        corpo, i_d, i_desc, i_v = rows, 0, 1, len(rows[0]) - 1
    pega = lambda r, i: r[i].strip() if i is not None and i < len(r) else ""
    out = []
    for r in corpo:
        try:
            d = _data(pega(r, i_d))
            if pega(r, i_v):
                v = _num(pega(r, i_v))
            else:
                v = (_num(pega(r, i_cred)) if pega(r, i_cred) else 0.0) - (abs(_num(pega(r, i_deb))) if pega(r, i_deb) else 0.0)
        except ValueError:
            continue
        desc = pega(r, i_desc)
        if not v or re.search(r"\bsaldo\b", desc, re.I):
            continue
        out.append({"data": d, "valor": v, "descricao": desc[:160], "fitid": ""})
    return out


def ler(nome: str, conteudo: bytes) -> list:
    """Movimentos {data, valor (+ entrada / - saída), descricao, chave} do extrato."""
    t = _txt(conteudo)
    movs = _ofx(t) if ("<OFX" in t.upper() or "<STMTTRN>" in t.upper() or nome.lower().endswith(".ofx")) else _csv(t)
    vistos: dict = {}
    for m in movs:
        base = m["fitid"] or f"{m['data']}|{m['valor']:.2f}|{m['descricao']}"
        vistos[base] = vistos.get(base, 0) + 1  # dois pagamentos iguais no mesmo dia são movimentos diferentes
        if not m["fitid"]:
            base += f"|{vistos[base]}"
        m["chave"] = hashlib.sha256(base.encode()).hexdigest()[:24]
    return movs


def candidatos(mov: dict, abertos: list) -> list:
    """Contas em aberto do mesmo tipo e valor com vencimento de 45 dias antes a 10 dias depois do movimento; mais próximas primeiro."""
    tipo = "receber" if mov["valor"] > 0 else "pagar"
    ini, fim = (mov["data"] - timedelta(days=45)).isoformat(), (mov["data"] + timedelta(days=10)).isoformat()
    c = [l for l in abertos if l["tipo"] == tipo and abs(l["valor"] - abs(mov["valor"])) < 0.01 and ini <= l["vencimento"] <= fim]
    return sorted(c, key=lambda l: abs((date.fromisoformat(l["vencimento"]) - mov["data"]).days))
