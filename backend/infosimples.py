"""Infosimples (FGTS e CRF da Caixa): cliente do servidor com a conta única do Aposentei!.
O token fica só no servidor; senha GOV.BR vai só na consulta e nunca é guardada nem registrada."""
from __future__ import annotations

import os
from typing import Any

import httpx

BASE = "https://api.infosimples.com/api/v2/consultas/"
SERVICOS = {"crf": "caixa/regularidade", "guia_rapida": "fgts/guia-rapida", "guias": "fgts/guia"}
_COBRADOS = {200, 606, 607, 608, 611, 612, 619, 620}  # cobrados pela Infosimples (o usuário só paga o 200)
_TRANSITORIOS = {600, 605, 609, 610, 613, 614, 615, 617, 618, 621, 622}
MSG = {
    601: "A chave da Infosimples do Aposentei! não foi aceita. A equipe já precisa revisar a configuração.",
    603: "A conta Infosimples do Aposentei! está sem permissão ou sem saldo para esta consulta.",
    605: "A Caixa demorou demais para responder. Tente de novo em alguns minutos.",
    606: "Falta um dado obrigatório para a consulta.",
    607: "Um dos dados informados é inválido. Confira o CNPJ/CPF e o período.",
    608: "A Caixa recusou os dados informados (login, senha ou CNPJ representado).",
    611: "A Caixa devolveu dados incompletos.",
    612: "A Caixa não encontrou dados para o que foi informado.",
    613: "A Caixa bloqueou a consulta temporariamente. Tente mais tarde.",
    615: "O site da Caixa está fora do ar agora. Tente mais tarde.",
    620: "A Caixa não conseguiu emitir o documento (erro que tende a se repetir).",
    622: "A mesma consulta acabou de ser feita. Aguarde um pouco antes de repetir.",
}


def _cripto(texto: str, chave: str) -> str:
    import aes_bridge  # AES-256-GCM exigido pela Infosimples; formato URL-safe sem "="
    return aes_bridge.encrypt(texto, chave).decode("ascii").replace("+", "-").replace("/", "_").rstrip("=")


def certificado(pfx: bytes, senha: str) -> dict:
    """Criptogramas do certificado A1 para a consulta (nada é guardado: o PFX e a senha só existem nesta chamada)."""
    import base64
    chave = (os.environ.get("INFOSIMPLES_CHAVE_CRIPTO") or "").strip()
    if not chave:
        raise ErroInfo(503, "O uso de certificado digital no FGTS ainda não foi ativado pela equipe do Aposentei!.")
    return {"pkcs12_cert": _cripto(base64.b64encode(pfx).decode(), chave), "pkcs12_pass": _cripto(senha, chave)}


class ErroInfo(Exception):
    def __init__(self, status: int, texto: str, code: int | None = None):
        self.status, self.texto, self.code = status, texto, code


def configurado() -> bool:
    return bool((os.environ.get("INFOSIMPLES_TOKEN") or "").strip())


async def consultar(servico: str, valores: dict[str, Any]) -> dict:
    """POST form-urlencoded; devolve o corpo quando code == 200. Os erros viram texto seguro (nunca o token ou a senha)."""
    tk = (os.environ.get("INFOSIMPLES_TOKEN") or "").strip()
    if not tk:
        raise ErroInfo(503, "A consulta ao FGTS ainda não foi configurada pela equipe do Aposentei!.")
    form = {"token": tk, "timeout": "300"}
    form.update({k: str(v) for k, v in valores.items() if v not in (None, "")})
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(330.0, connect=15.0), follow_redirects=False) as c:
            r = await c.post(BASE + SERVICOS[servico], data=form)
        body = r.json()
    except httpx.TimeoutException:
        raise ErroInfo(504, "A consulta demorou demais e não foi confirmada. Tente de novo em alguns minutos.")
    except (httpx.HTTPError, ValueError):
        raise ErroInfo(502, "Falha de conexão com o serviço de consulta. Nada foi cobrado.")
    code = body.get("code") if isinstance(body, dict) else None
    if code == 200:
        return body
    texto = MSG.get(code) or (str(body.get("code_message") or "")[:300] if isinstance(body, dict) else "") or "A consulta não foi concluída."
    st = 503 if code in (601, 603) else 429 if code == 622 else 502 if code in _TRANSITORIOS else 422
    raise ErroInfo(st, texto, code)


def resumo(servico: str, body: dict) -> dict:
    """Só o que a tela precisa (sem cabeçalho técnico): dados, links do documento e se foi parcial."""
    dados = [d for d in body.get("data") or [] if isinstance(d, dict)]
    d0 = dados[0] if dados else {}
    links = [u for u in body.get("site_receipts") or [] if isinstance(u, str)]
    if servico == "crf":
        out = {k: d0.get(k) for k in ("crf", "inscricao", "razao_social", "nome", "situacao", "validade_inicio_data", "validade_fim_data")}
        out["parcial"] = not d0.get("situacao")
    elif servico == "guia_rapida":
        out = {k: d0.get(k) for k in ("competencia", "data_vencimento", "quantidade_trabalhadores", "valor_mensal", "valor_rescisorio", "valor_encargos", "valor_total")}
        out["empregador"] = d0.get("empregador")
        if d0.get("guia_pdf_url"):
            links = [d0["guia_pdf_url"]] + links
        out["parcial"] = not d0.get("valor_total")
    else:
        guias = [g for g in d0.get("guias") or [] if isinstance(g, dict)]
        out = {"total_guias": d0.get("total_guias"), "guias": [{k: g.get(k) for k in ("numero", "tipo", "situacao", "data_emissao", "data_vencimento", "valor_total", "guia_pdf_url")} for g in guias[:10]],
               "parcial": not guias}
    out["documentos"] = links[:5]
    return out
