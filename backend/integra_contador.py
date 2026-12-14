"""Integra Contador (Serpro) — preparado, ainda NÃO ativo (INTEGRA_CONTADOR_ATIVO=1 liga).

Modelo software-house: o Aposentei! autentica com o e-CNPJ dele (contratante) e o escritório contábil pede os dados
como procurador (autorPedidoDados), com procuração eletrônica ativa no e-CAC para cada cliente (contribuinte).

Variáveis (nunca no código):
  SERPRO_CONSUMER_KEY, SERPRO_CONSUMER_SECRET   credenciais da API (área do cliente Serpro)
  SERPRO_CERT_PFX_B64, SERPRO_CERT_SENHA         e-CNPJ A1 (.pfx/.p12) em base64 e a senha
  SERPRO_CNPJ_CONTRATANTE                         CNPJ do e-CNPJ acima (precisa ser o mesmo, senão 403 ICGERENCIADOR-016)
  INTEGRA_CONTADOR_ATIVO                          "1" para ligar
Docs: https://apicenter.estaleiro.serpro.gov.br/documentacao/api-integra-contador/
"""
import base64
import json
import os
import re
import tempfile
import time

import requests

AUTH_URL = "https://autenticacao.sapi.serpro.gov.br/authenticate"
GATEWAY = "https://gateway.apiserpro.serpro.gov.br/integra-contador/v1"
TIPOS = ("Consultar", "Emitir", "Declarar", "Apoiar", "Monitorar")

# serviços mais usados pela contabilidade (idSistema, idServico, versão) — conferir no catálogo do Serpro ao ativar
SERVICOS = {
    "pgdasd_consultar": {"nome": "PGDAS-D: consultar declarações", "tipo": "Consultar", "idSistema": "PGDASD", "idServico": "CONSDECLARACAO13", "versaoSistema": "1.0"},
    "pgdasd_das": {"nome": "PGDAS-D: gerar DAS", "tipo": "Emitir", "idSistema": "PGDASD", "idServico": "GERARDAS12", "versaoSistema": "1.0"},
    "dctfweb_guia": {"nome": "DCTFWeb: emitir guia (DARF)", "tipo": "Emitir", "idSistema": "DCTFWEB", "idServico": "GERARGUIA31", "versaoSistema": "1.0"},
    "caixa_postal": {"nome": "Caixa Postal do e-CAC: mensagens", "tipo": "Consultar", "idSistema": "CAIXAPOSTAL", "idServico": "MSGCONTRIBUINTE61", "versaoSistema": "1.0"},
    "procuracoes": {"nome": "Procurações eletrônicas: consultar", "tipo": "Consultar", "idSistema": "PROCURACOES", "idServico": "OBTERPROCURACAO41", "versaoSistema": "1"},
    "sitfis": {"nome": "Situação fiscal (relatório)", "tipo": "Apoiar", "idSistema": "SITFIS", "idServico": "SOLICITARPROTOCOLO91", "versaoSistema": "2.0"},
}

_token = {"exp": 0.0, "access": "", "jwt": ""}


def so_digitos(v: str) -> str:
    return re.sub(r"\D", "", v or "")


def ativo() -> bool:
    return os.environ.get("INTEGRA_CONTADOR_ATIVO") == "1"


def credenciais_ok() -> bool:
    return bool(os.environ.get("SERPRO_CONSUMER_KEY") and os.environ.get("SERPRO_CONSUMER_SECRET"))


def certificado_ok() -> bool:
    return bool(os.environ.get("SERPRO_CERT_PFX_B64") and os.environ.get("SERPRO_CERT_SENHA") and len(so_digitos(os.environ.get("SERPRO_CNPJ_CONTRATANTE", ""))) == 14)


def _cert_pem() -> tuple:
    """Converte o e-CNPJ (.pfx) em arquivos PEM temporários para o TLS mútuo exigido pelo Serpro."""
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, pkcs12
    chave, cert, extras = pkcs12.load_key_and_certificates(base64.b64decode(os.environ["SERPRO_CERT_PFX_B64"]), os.environ["SERPRO_CERT_SENHA"].encode())
    fc = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    fc.write(cert.public_bytes(Encoding.PEM) + b"".join(x.public_bytes(Encoding.PEM) for x in extras or []))
    fc.close()
    fk = tempfile.NamedTemporaryFile(delete=False, suffix=".pem")
    fk.write(chave.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    fk.close()
    return fc.name, fk.name


def _autenticar() -> tuple:
    if _token["access"] and time.time() < _token["exp"] - 60:
        return _token["access"], _token["jwt"]
    basic = base64.b64encode(f"{os.environ['SERPRO_CONSUMER_KEY']}:{os.environ['SERPRO_CONSUMER_SECRET']}".encode()).decode()
    c, k = _cert_pem()
    try:
        r = requests.post(AUTH_URL, data={"grant_type": "client_credentials"}, cert=(c, k), timeout=30,
                          headers={"Authorization": f"Basic {basic}", "Role-Type": "TERCEIROS", "Content-Type": "application/x-www-form-urlencoded"})
    finally:
        os.unlink(c)
        os.unlink(k)
    r.raise_for_status()
    j = r.json()
    _token.update({"access": j["access_token"], "jwt": j.get("jwt_token", ""), "exp": time.time() + int(j.get("expires_in") or 3000)})
    return _token["access"], _token["jwt"]


def chamar(tipo: str, autor_cnpj: str, contribuinte: str, servico: dict, dados: dict) -> dict:
    """Uma chamada ao Integra Contador (síncrona: rodar em threadpool)."""
    if tipo not in TIPOS:
        raise ValueError("tipo_invalido")
    access, jwt = _autenticar()
    doc = so_digitos(contribuinte)
    corpo = {"contratante": {"numero": so_digitos(os.environ["SERPRO_CNPJ_CONTRATANTE"]), "tipo": 2},
             "autorPedidoDados": {"numero": so_digitos(autor_cnpj), "tipo": 2 if len(so_digitos(autor_cnpj)) == 14 else 1},
             "contribuinte": {"numero": doc, "tipo": 2 if len(doc) == 14 else 1},
             "pedidoDados": {"idSistema": servico["idSistema"], "idServico": servico["idServico"], "versaoSistema": servico["versaoSistema"],
                             "dados": json.dumps(dados or {}, ensure_ascii=False)}}
    r = requests.post(f"{GATEWAY}/{tipo}", json=corpo, timeout=60, headers={"Authorization": f"Bearer {access}", "jwt_token": jwt, "Content-Type": "application/json"})
    try:
        out = r.json()
    except ValueError:
        out = {"texto": r.text[:2000]}
    return {"status_http": r.status_code, "resposta": out}


def resumo(r: dict) -> dict:
    """Resumo legível da resposta do Serpro: situação, mensagens e se veio dado."""
    out = r.get("resposta") if isinstance(r.get("resposta"), dict) else {}
    msgs = [f"{m.get('codigo', '')} {m.get('texto', '')}".strip() for m in out.get("mensagens") or [] if isinstance(m, dict)]
    st = r.get("status_http")
    sit = "ok" if st == 200 else "sem_permissao" if st in (401, 403) else "limite" if st == 429 else "erro"
    return {"situacao": sit, "mensagens": msgs[:5], "tem_dados": bool(out.get("dados"))}


def procuracao_de(r: dict) -> dict:
    """Situação da procuração lida da resposta do serviço OBTERPROCURACAO41."""
    if r.get("status_http") != 200:
        return {"status": "erro", "mensagem": (resumo(r)["mensagens"] or ["Não foi possível consultar agora."])[0]}
    dados = (r.get("resposta") or {}).get("dados")
    try:
        lst = json.loads(dados) if isinstance(dados, str) else dados
    except ValueError:
        lst = None
    lst = lst if isinstance(lst, list) else [lst] if isinstance(lst, dict) else []
    if not lst:
        return {"status": "sem_procuracao", "mensagem": "Nenhuma procuração ativa deste cliente para o escritório."}
    p = lst[0]
    ate = str(p.get("dtexpiracao") or p.get("dataExpiracao") or "")
    if re.fullmatch(r"\d{8}", ate):
        ate = f"{ate[6:]}/{ate[4:6]}/{ate[:4]}"
    sist = p.get("sistemas") or []
    return {"status": "ativa", "ate": ate, "servicos": len(sist) if isinstance(sist, list) else None, "mensagem": "Procuração ativa" + (f" até {ate}" if ate else "")}
