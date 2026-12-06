"""Consulta da validade do CA (Certificado de Aprovação) do EPI na base oficial CAEPI do Ministério do Trabalho.
A base é baixada do FTP oficial (atualizada diariamente pelo MTE) e guardada no banco; a consulta é local."""
import ftplib
import io
import zipfile
from datetime import date, datetime

HOST, PASTA, ARQ = "ftp.mtps.gov.br", "portal/fiscalizacao/seguranca-e-saude-no-trabalho/caepi/", "tgg_export_caepi.zip"


def baixar() -> list:
    """Baixa e lê o arquivo (colunas separadas por |). Devolve uma linha por CA (a última ocorrência vale)."""
    f = ftplib.FTP(HOST, timeout=60)
    f.login()
    f.cwd(PASTA)
    buf = io.BytesIO()
    f.retrbinary(f"RETR {ARQ}", buf.write)
    f.quit()
    z = zipfile.ZipFile(buf)
    txt = z.read(z.namelist()[0]).decode("utf-8", errors="replace").splitlines()
    cab = [c.strip().upper() for c in txt[0].split("|")]
    ix = {c: i for i, c in enumerate(cab)}
    out = {}
    for ln in txt[1:]:
        p = ln.split("|")
        if len(p) < len(cab) - 2:
            continue
        ca = p[ix["NR REGISTRO CA"]].strip()
        if not ca.isdigit():
            continue
        out[ca] = {"ca": ca, "validade": p[ix["DATA DE VALIDADE"]].strip(), "situacao": p[ix["SITUACAO"]].strip(),
                   "equipamento": p[ix["EQUIPAMENTO"]].strip()[:200], "aprovado_para": p[ix["APROVADO PARA LAUDO"]].strip()[:400],
                   "fabricante": p[ix["RAZAO SOCIAL"]].strip()[:160]}
    return list(out.values())


def _d(v: str):
    try:
        return datetime.strptime(v.strip(), "%d/%m/%Y").date()
    except (ValueError, AttributeError):
        return None


def avaliar(reg: dict | None, ca: str, ini: date | None, fim: date | None) -> dict:
    """CA inexistente, vencido antes ou durante o período, ou válido em todo o período."""
    if not reg:
        return {"ca": ca, "situacao": "nao_encontrado", "texto": f"CA {ca} não foi encontrado na base oficial do Ministério do Trabalho (CAEPI)."}
    val = _d(reg.get("validade"))
    base = {"ca": ca, "equipamento": reg.get("equipamento"), "validade": reg.get("validade"), "situacao_mte": reg.get("situacao")}
    if val and ini and val < ini:
        return {**base, "situacao": "vencido_no_periodo", "texto": f"CA {ca} ({reg.get('equipamento')}) venceu em {reg.get('validade')}, antes do início do período."}
    if val and fim and val < fim:
        return {**base, "situacao": "vence_durante", "texto": f"CA {ca} ({reg.get('equipamento')}) venceu em {reg.get('validade')}, no meio do período: depois disso o EPI estava sem certificado válido."}
    return {**base, "situacao": "valido", "texto": f"CA {ca} ({reg.get('equipamento')}) válido até {reg.get('validade') or '-'}. A base oficial mostra só a validade atual: confira se o CA já existia no período."}
