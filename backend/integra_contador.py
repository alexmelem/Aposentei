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

# Catálogo (idSistema, idServico, versão) conforme o Catálogo de Serviços do Serpro. "campos": parâmetros pedidos na tela.
# "grupo" organiza a tela; "auto": sem parâmetro além do contribuinte.
SERVICOS = {
    "procuracoes": {"nome": "Procurações: consultar", "grupo": "Procurações", "tipo": "Consultar", "idSistema": "PROCURACOES", "idServico": "OBTERPROCURACAO41", "versaoSistema": "1"},
    "caixa_postal": {"nome": "Caixa Postal: mensagens", "grupo": "Caixa Postal e-CAC", "tipo": "Consultar", "idSistema": "CAIXAPOSTAL", "idServico": "MSGCONTRIBUINTE61", "versaoSistema": "1.0"},
    "caixa_postal_novas": {"nome": "Caixa Postal: há mensagens novas?", "grupo": "Caixa Postal e-CAC", "tipo": "Monitorar", "idSistema": "CAIXAPOSTAL", "idServico": "INNOVAMSG63", "versaoSistema": "1.0"},
    "pgdasd_consultar": {"nome": "Simples (PGDAS-D): declarações do ano", "grupo": "Simples Nacional", "tipo": "Consultar", "idSistema": "PGDASD", "idServico": "CONSDECLARACAO13", "versaoSistema": "1.0",
                         "campos": [("anoCalendario", "Ano (AAAA)")]},
    "pgdasd_ultima": {"nome": "Simples (PGDAS-D): última declaração do período", "grupo": "Simples Nacional", "tipo": "Consultar", "idSistema": "PGDASD", "idServico": "CONSULTIMADECREC14", "versaoSistema": "1.0",
                      "campos": [("periodoApuracao", "Período (AAAAMM)")]},
    "pgdasd_das": {"nome": "Simples (PGDAS-D): gerar DAS", "grupo": "Simples Nacional", "tipo": "Emitir", "idSistema": "PGDASD", "idServico": "GERARDAS12", "versaoSistema": "1.0",
                   "campos": [("periodoApuracao", "Período (AAAAMM)")]},
    "pgdasd_extrato": {"nome": "Simples (PGDAS-D): extrato do DAS", "grupo": "Simples Nacional", "tipo": "Consultar", "idSistema": "PGDASD", "idServico": "CONSEXTRATO16", "versaoSistema": "1.0",
                       "campos": [("numeroDas", "Número do DAS")]},
    "pgmei_das": {"nome": "MEI (PGMEI): gerar DAS", "grupo": "MEI", "tipo": "Emitir", "idSistema": "PGMEI", "idServico": "GERARDASPDF21", "versaoSistema": "1.0",
                  "campos": [("periodoApuracao", "Período (AAAAMM)")]},
    "pgmei_divida": {"nome": "MEI (PGMEI): dívida ativa", "grupo": "MEI", "tipo": "Consultar", "idSistema": "PGMEI", "idServico": "DIVIDAATIVA24", "versaoSistema": "1.0",
                     "campos": [("anoCalendario", "Ano (AAAA)")]},
    "ccmei_dados": {"nome": "MEI (CCMEI): dados do certificado", "grupo": "MEI", "tipo": "Consultar", "idSistema": "CCMEI", "idServico": "DADOSCCMEI122", "versaoSistema": "1.0"},
    "ccmei_emitir": {"nome": "MEI (CCMEI): emitir certificado", "grupo": "MEI", "tipo": "Emitir", "idSistema": "CCMEI", "idServico": "EMITIRCCMEI121", "versaoSistema": "1.0"},
    "dctfweb_guia": {"nome": "DCTFWeb: emitir guia (DARF)", "grupo": "DCTFWeb", "tipo": "Emitir", "idSistema": "DCTFWEB", "idServico": "GERARGUIA31", "versaoSistema": "1.0",
                     "campos": [("categoria", "Categoria (ex.: GERAL_MENSAL)"), ("anoPA", "Ano (AAAA)"), ("mesPA", "Mês (MM)")]},
    "dctfweb_recibo": {"nome": "DCTFWeb: recibo de transmissão", "grupo": "DCTFWeb", "tipo": "Consultar", "idSistema": "DCTFWEB", "idServico": "CONSRECIBO32", "versaoSistema": "1.0",
                       "campos": [("categoria", "Categoria (ex.: GERAL_MENSAL)"), ("anoPA", "Ano (AAAA)"), ("mesPA", "Mês (MM)")]},
    "dctfweb_completa": {"nome": "DCTFWeb: declaração completa", "grupo": "DCTFWeb", "tipo": "Consultar", "idSistema": "DCTFWEB", "idServico": "CONSDECCOMPLETA33", "versaoSistema": "1.0",
                         "campos": [("categoria", "Categoria (ex.: GERAL_MENSAL)"), ("anoPA", "Ano (AAAA)"), ("mesPA", "Mês (MM)")]},
    "sitfis_protocolo": {"nome": "Situação fiscal: pedir relatório", "grupo": "Situação fiscal", "tipo": "Apoiar", "idSistema": "SITFIS", "idServico": "SOLICITARPROTOCOLO91", "versaoSistema": "2.0"},
    "sitfis_relatorio": {"nome": "Situação fiscal: baixar relatório", "grupo": "Situação fiscal", "tipo": "Emitir", "idSistema": "SITFIS", "idServico": "RELATORIOSITFIS92", "versaoSistema": "2.0",
                         "campos": [("protocoloRelatorio", "Protocolo (do pedido)")]},
    "pagamentos": {"nome": "Pagamentos (PagtoWeb): consultar", "grupo": "Pagamentos", "tipo": "Consultar", "idSistema": "PAGTOWEB", "idServico": "PAGAMENTOS71", "versaoSistema": "1.0",
                   "campos": [("dataInicial", "De (AAAA-MM-DD)"), ("dataFinal", "Até (AAAA-MM-DD)")]},
    "pagamento_comprovante": {"nome": "Pagamentos: comprovante de arrecadação", "grupo": "Pagamentos", "tipo": "Emitir", "idSistema": "PAGTOWEB", "idServico": "COMPARRECADACAO72", "versaoSistema": "1.0",
                              "campos": [("numeroDocumento", "Número do documento")]},
    "sicalc_darf": {"nome": "SICALC: consolidar e gerar DARF", "grupo": "DARF", "tipo": "Emitir", "idSistema": "SICALC", "idServico": "CONSOLIDARGERARDARF51", "versaoSistema": "2.9",
                    "campos": [("codigoReceita", "Código da receita"), ("periodoApuracao", "Período (DD/MM/AAAA)"), ("dataVencimento", "Vencimento (DD/MM/AAAA)"), ("valorImposto", "Valor (R$)")]},
}
GRUPOS = list(dict.fromkeys(v["grupo"] for v in SERVICOS.values()))

# Tabela de preços do Serpro (Anexo I), por requisição e faixa mensal; Apoiar e Monitorar não entram na tabela (sem cobrança).
FAIXAS = {"Consultar": [(300, 0.24), (1000, 0.21), (3000, 0.18), (7000, 0.16), (15000, 0.14), (23000, 0.11), (30000, 0.09), (None, 0.06)],
          "Declarar": [(100, 0.40), (500, 0.36), (1000, 0.32), (3000, 0.28), (5000, 0.24), (8000, 0.20), (10000, 0.16), (None, 0.12)],
          "Emitir": [(500, 0.32), (5000, 0.29), (10000, 0.26), (15000, 0.22), (25000, 0.19), (35000, 0.16), (50000, 0.12), (None, 0.08)]}
MULTIPLICADOR = 2  # o escritório paga 2 vezes o valor do Serpro
# em créditos (crédito avulso R$ 9,98): 1 crédito a cada 20 consultas, 15 emissões ou 12 declarações (2x a 1ª faixa do Serpro)
# Catálogo completo do Serpro (dez/2026): os serviços acima têm campos guiados; os demais recebem os dados do pedido em JSON,
# no formato da documentação de cada serviço (apicenter.estaleiro.serpro.gov.br/documentacao/api-integra-contador).
def _completar():
    import pathlib
    p = pathlib.Path(__file__).parent / "data" / "integra_catalogo_serpro.json"
    ja = {v["idServico"] for v in SERVICOS.values()}
    for x in json.loads(p.read_text(encoding="utf-8")):
        if x["idServico"] not in ja:
            SERVICOS[x["id"]] = {"nome": x["nome"], "grupo": x["grupo"], "tipo": x["tipo"], "idSistema": x["idSistema"], "idServico": x["idServico"],
                                 "versaoSistema": "1.0", "livre": True}


_completar()

REQ_POR_CREDITO = {"Consultar": 20, "Emitir": 15, "Declarar": 12}


def preco_centavos(tipo: str, n_no_mes: int) -> int:
    """Valor cobrado do escritório pela n-ésima requisição do mês daquele tipo (0 = sem cobrança)."""
    for ate, v in FAIXAS.get(tipo, []):
        if ate is None or n_no_mes <= ate:
            return round(v * 100 * MULTIPLICADOR)
    return 0


_token = {"exp": 0.0, "access": "", "jwt": ""}


def so_digitos(v: str) -> str:
    return re.sub(r"\D", "", v or "")


def ativo() -> bool:
    """Ligado quando as credenciais e o certificado do contratante estão no servidor; INTEGRA_CONTADOR_ATIVO = 0/nao/false desliga."""
    if str(os.environ.get("INTEGRA_CONTADOR_ATIVO", "")).strip().lower() in ("0", "nao", "não", "false", "off"):
        return False
    return credenciais_ok() and certificado_ok()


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


def chamar(tipo: str, autor_cnpj: str, contribuinte: str, servico: dict, dados: dict, proc_token: str = "") -> dict:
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
    r = requests.post(f"{GATEWAY}/{tipo}", json=corpo, timeout=60, headers={"Authorization": f"Bearer {access}", "jwt_token": jwt, "Content-Type": "application/json",
                               **({"autenticar_procurador_token": proc_token} if proc_token else {})})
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


TERMO = ("Autorizo a empresa CONTRATANTE, identificada neste termo de autorização como DESTINATÁRIO, a executar as requisições dos serviços web disponibilizados pela API INTEGRA CONTADOR, "
         "onde terei o papel de AUTOR PEDIDO DE DADOS no corpo da mensagem enviada na requisição do serviço web. Esse termo de autorização está assinado digitalmente com o certificado digital "
         "do PROCURADOR ou OUTORGADO DO CONTRIBUINTE responsável, identificado como AUTOR DO PEDIDO DE DADOS.")
AVISO = ("O acesso a estas informações foi autorizado pelo próprio PROCURADOR ou OUTORGADO DO CONTRIBUINTE, responsável pela informação, via assinatura digital. É dever do destinatário da "
         "autorização e consumidor deste acesso observar a adoção de base legal para o tratamento dos dados recebidos conforme artigos 7º ou 11º da LGPD (Lei n.º 13.709, de 14 de agosto de 2018), "
         "aos direitos do titular dos dados (art. 9º, 17 e 18, da LGPD) e aos princípios que norteiam todos os tratamentos de dados no Brasil (art. 6º, da LGPD).")
FINALIDADE = ("A finalidade única e exclusiva desse TERMO DE AUTORIZAÇÃO, é garantir que o CONTRATANTE apresente a API INTEGRA CONTADOR esse consentimento do PROCURADOR ou OUTORGADO DO "
              "CONTRIBUINTE assinado digitalmente, para que possa realizar as requisições dos serviços web da API INTEGRA CONTADOR em nome do AUTOR PEDIDO DE DADOS (PROCURADOR ou OUTORGADO DO CONTRIBUINTE).")


def ler_certificado(pfx: bytes, senha: str) -> dict:
    """Valida o e-CNPJ/e-CPF A1 do escritório: senha, validade e o CNPJ/CPF do titular (ICP-Brasil, OID 2.16.76.1.3.3 / 2.16.76.1.3.1)."""
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
    chave, cert, _ = pkcs12.load_key_and_certificates(pfx, senha.encode())
    if not chave or not cert:
        raise ValueError("certificado_sem_chave")
    nome = (cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME) or [None])[0]
    nome = nome.value if nome else ""
    doc = ""
    m = re.search(r":(\d{14}|\d{11})$", nome)
    if m:
        doc = m.group(1)
    else:
        raw = cert.public_bytes(__import__("cryptography.hazmat.primitives.serialization", fromlist=["Encoding"]).Encoding.DER)
        for oid in (b"\x60\x4c\x01\x03\x03", b"\x60\x4c\x01\x03\x01"):  # CNPJ (e-CNPJ) e dados do titular (e-CPF)
            k = raw.find(oid)
            if k > 0:
                mm = re.search(rb"(\d{14})" if oid.endswith(b"\x03") else rb"\d{8}(\d{11})", raw[k:k + 80])
                if mm:
                    doc = mm.group(1).decode()
                    break
    return {"nome": nome.split(":")[0], "documento": doc, "valido_ate": cert.not_valid_after_utc.date().isoformat(),
            "valido_de": cert.not_valid_before_utc.date().isoformat()}


def assinar_termo(pfx: bytes, senha: str, autor_doc: str, autor_nome: str, contratante_cnpj: str, contratante_nome: str, vigencia: str) -> str:
    """Termo de autorização (XML) assinado com o certificado do escritório (XMLDSig enveloped, C14N, RSA-SHA256), em base64."""
    from datetime import date
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, pkcs12
    from lxml import etree
    from signxml import XMLSigner, methods
    chave, cert, _ = pkcs12.load_key_and_certificates(pfx, senha.encode())
    raiz = etree.Element("termoDeAutorizacao")
    d = etree.SubElement(raiz, "dados")
    etree.SubElement(d, "sistema", id="API Integra Contador")
    etree.SubElement(d, "termo", texto=TERMO)
    etree.SubElement(d, "avisoLegal", texto=AVISO)
    etree.SubElement(d, "finalidade", texto=FINALIDADE)
    etree.SubElement(d, "dataAssinatura", data=date.today().strftime("%Y%m%d"))
    etree.SubElement(d, "vigencia", data=vigencia)
    etree.SubElement(d, "destinatario", numero=so_digitos(contratante_cnpj), nome=contratante_nome, tipo="PJ", papel="contratante")
    etree.SubElement(d, "assinadoPor", numero=so_digitos(autor_doc), nome=autor_nome, tipo="PJ" if len(so_digitos(autor_doc)) == 14 else "PF", papel="autor pedido de dados")
    signer = XMLSigner(method=methods.enveloped, signature_algorithm="rsa-sha256", digest_algorithm="sha256", c14n_algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315")
    signer.namespaces = {None: "http://www.w3.org/2000/09/xmldsig#"}
    assinado = signer.sign(raiz, key=chave.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()), cert=cert.public_bytes(Encoding.PEM).decode(), always_add_key_value=False)
    return base64.b64encode(etree.tostring(assinado, encoding="UTF-8")).decode()


def autenticar_procurador(autor_doc: str, xml_b64: str) -> dict:
    """Envia o termo assinado e devolve o autenticar_procurador_token (vale até a meia-noite do dia seguinte)."""
    access, jwt = _autenticar()
    doc = so_digitos(autor_doc)
    corpo = {"contratante": {"numero": so_digitos(os.environ["SERPRO_CNPJ_CONTRATANTE"]), "tipo": 2},
             "autorPedidoDados": {"numero": doc, "tipo": 2 if len(doc) == 14 else 1},
             "contribuinte": {"numero": doc, "tipo": 2 if len(doc) == 14 else 1},
             "pedidoDados": {"idSistema": "AUTENTICAPROCURADOR", "idServico": "ENVIOXMLASSINADO81", "versaoSistema": "1.0", "dados": json.dumps({"xml": xml_b64})}}
    r = requests.post(f"{GATEWAY}/Apoiar", json=corpo, timeout=60, headers={"Authorization": f"Bearer {access}", "jwt_token": jwt, "Content-Type": "application/json"})
    try:
        out = r.json()
    except ValueError:
        out = {}
    dados = out.get("dados")
    if isinstance(dados, str):
        try:
            dados = json.loads(dados)
        except ValueError:
            dados = {}
    tok = (dados or {}).get("autenticar_procurador_token") or r.headers.get("autenticar_procurador_token") or ""
    return {"status_http": r.status_code, "token": tok, "expira": (dados or {}).get("data_hora_expiracao") or "", "mensagens": resumo({"status_http": r.status_code, "resposta": out})["mensagens"]}
