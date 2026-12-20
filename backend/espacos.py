"""Primeiro ato, espaços de trabalho e registro declarado (Primeiro Ato, Conta e Navegação v1.0 + Matriz de Serviço e Perfil v1).

O perfil nunca é perguntado: vem do catálogo do serviço escolhido. A trava fica na rota (servico_permitido).
O registro profissional é DECLARADO pelo titular; o sistema não consulta conselho de classe e nunca usa a palavra de confirmação oficial.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

_MATRIZ = json.loads((Path(__file__).parent / "data" / "matriz_servico_perfil_v1.json").read_text(encoding="utf-8"))
SERVICOS = _MATRIZ["01_carga"]
for _x in [x for x in SERVICOS if x["slug"] == "conferencia-evento-folha"]:  # dez/2026: folha de pagamento completa, mesmas regras da conferência
    SERVICOS.append({**_x, "slug": "folha-pagamento", "nome": "Folha de pagamento", "ordem": "0", "observacao": "dez/2026"})
    SERVICOS.append({**_x, "slug": "conferencia-enquadramento", "nome": "Enquadramento tributário", "ordem": "99", "observacao": "dez/2026"})
# dez/2026: serviços do trabalhador liberados no espaço contábil (a peça para a Justiça segue privativa de advogado) e serviços novos
for _x in SERVICOS:
    if _x["perfil_catalogo"] == "contabil" and _x["slug"] in ("revisao-beneficio-trabalhador", "requerimento-beneficio-trabalhador", "recurso-indeferimento-trabalhador",
                                                              "simulacao-aposentadoria-trabalhador", "preparacao-pericia-trabalhador"):
        _x.update({"espaco_exigido": "contabil", "status_no_espaco": "liberado", "acao_quando_indisponivel": "", "observacao": "liberado dez/2026"})
for _p, _o in (("consumidor", 10), ("escritorio", 16), ("contabil", 18)):
    for _i, (_sl, _nm) in enumerate((("isencao-ir-doenca-grave", "Isenção de IR por doença grave"), ("restituicao-teto", "Restituição de contribuição acima do teto"),
                                     ("guia-contribuicao-atraso", "Guia de contribuição em atraso"))):
        SERVICOS.append({"perfil_catalogo": _p, "ordem": str(_o + _i), "slug": _sl, "nome": _nm, "espaco_exigido": _p, "cria_espaco": "sim", "status_no_espaco": "liberado",
                         "exige_registro": "nao", "registro": "", "papel_minimo": "titular" if _p == "consumidor" else "responsavel_tecnico", "acao_quando_indisponivel": "", "observacao": "dez/2026"})
SERVICOS.append({"perfil_catalogo": "escritorio", "ordem": "20", "slug": "mapa-auto-infracao", "nome": "Leitura do auto de infração e minuta de defesa", "espaco_exigido": "escritorio",
                 "cria_espaco": "sim", "status_no_espaco": "liberado", "exige_registro": "nao", "registro": "", "papel_minimo": "responsavel_tecnico", "acao_quando_indisponivel": "", "observacao": "dez/2026"})
SERVICOS.append({"perfil_catalogo": "escritorio", "ordem": "21", "slug": "requerimento-beneficio-cliente", "nome": "Pedido de benefício do cliente", "espaco_exigido": "escritorio",
                 "cria_espaco": "sim", "status_no_espaco": "liberado", "exige_registro": "nao", "registro": "", "papel_minimo": "responsavel_tecnico", "acao_quando_indisponivel": "", "observacao": "dez/2026"})
for _p, _o in (("consumidor", 13), ("escritorio", 19), ("contabil", 21), ("empresa", 7)):
    SERVICOS.append({"perfil_catalogo": _p, "ordem": str(_o), "slug": "planejamento-empresario", "nome": "Planejamento previdenciário do empresário", "espaco_exigido": _p, "cria_espaco": "sim",
                     "status_no_espaco": "liberado", "exige_registro": "nao", "registro": "", "papel_minimo": "titular" if _p == "consumidor" else "responsavel_tecnico",
                     "acao_quando_indisponivel": "", "observacao": "dez/2026"})
for _p, _o in (("escritorio", 30), ("contabil", 30), ("empresa", 30)):  # dez/2026: peças, recursos, pareceres e análise documental para todos
    for _i, (_sl, _nm) in enumerate((("peca-administrativa-previdenciaria", "Peça administrativa previdenciária (requerimento ou defesa no INSS)"),
                                     ("recurso-administrativo-previdenciario", "Recurso administrativo previdenciário (com a decisão do INSS)"),
                                     ("parecer-exigencia-mob", "Parecer sobre exigência e MOB do INSS"),
                                     ("peca-judicial-previdenciaria", "Peça judicial previdenciária"),
                                     ("recurso-judicial-previdenciario", "Recurso judicial previdenciário (com a sentença ou decisão)"),
                                     ("peca-administrativa-fiscal", "Peça administrativa fiscal (impugnação ou defesa)"),
                                     ("peca-judicial-fiscal", "Peça judicial fiscal"),
                                     ("analise-documental", "Análise documental com objetivo declarado"))):
        SERVICOS.append({"perfil_catalogo": _p, "ordem": str(_o + _i), "slug": _sl, "nome": _nm, "espaco_exigido": _p, "cria_espaco": "sim", "status_no_espaco": "liberado",
                         "exige_registro": "nao", "registro": "", "papel_minimo": "responsavel_tecnico", "acao_quando_indisponivel": "", "observacao": "dez/2026"})
REGRAS = _MATRIZ["02_regras"]
NAVEGACAO = _MATRIZ["03_navegacao"]

CATALOGOS = ("consumidor", "escritorio", "contabil", "empresa")
UFS = ("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO").split()
TIPOS_REGISTRO = ("OAB", "CRC")
ESTADOS_REGISTRO = ("declarado", "em_contestacao", "vencido", "recusado")
REEXAME = timedelta(days=365)
TOLERANCIA = timedelta(days=30)

TEXTO_DECLARACAO = ("Declaro que o registro informado é verdadeiro e que sou responsável pela informação. "
                    "O sistema não consulta o conselho de classe e não confirma este número.")
VERSAO_DECLARACAO = "regra05-v1.0"

RECUSAS = {
    "TR-01": "Este serviço roda no espaço de casos de clientes. Quer abrir esse espaço agora?",
    "TR-02": "Este serviço é do aplicativo. Abra o Aposentei no celular para continuar.",
    "TR-03": "Este serviço é da pessoa jurídica. Informe o CNPJ da empresa para continuar.",
    "TR-04": "Este serviço é ato privativo de advogado. Declare seu registro para continuar.",
    "TR-05": "Seu registro está em análise. Os serviços que dependem dele ficam suspensos até a conclusão.",
    "TR-06": "Este convite expirou. Peça um novo convite ao administrador do escritório.",
    "TR-07": "Este convite foi enviado para outro e-mail. Entre com o contato que recebeu o convite.",
    "TR-08": "O acesso a este caso foi cancelado pelo titular.",
    "TR-09": "Esta função não faz parte do seu perfil. Ela está em outro perfil do Aposentei!, com assinatura própria.",
}
NOME_ESPACO = {"escritorio": "espaço de casos de clientes", "contabil": "espaço contábil", "empresa": "espaço de empresa", "consumidor": "aplicativo"}


def recusa(codigo: str, **extra) -> dict:
    return {"pode": False, "codigo": codigo, "texto": RECUSAS[codigo], **extra}


def so_digitos(v: str) -> str:
    return re.sub(r"\D", "", v or "")


def cnpj_valido(v: str) -> bool:
    d = so_digitos(v)
    if len(d) != 14 or d == d[0] * 14:
        return False
    def dv(base, pesos):
        s = sum(int(a) * b for a, b in zip(base, pesos)) % 11
        return "0" if s < 2 else str(11 - s)
    p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    d1 = dv(d[:12], p1)
    d2 = dv(d[:12] + d1, [6] + p1)
    return d[12:] == d1 + d2


def registro_formato_ok(tipo: str, numero: str, uf: str) -> bool:
    """Regra 05: só formato. UF válida e número com 4 a 6 dígitos."""
    return tipo in TIPOS_REGISTRO and (uf or "").upper() in UFS and 4 <= len(so_digitos(numero)) <= 6 and so_digitos(numero) == (numero or "").strip()


def aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def estado_atual(reg: dict, agora: datetime) -> str:
    """Declarado vira vencido sem reconfirmação em 30 dias depois dos 12 meses."""
    e = reg.get("estado", "declarado")
    if e == "declarado" and reg.get("reconfirmar_em") and agora > aware(reg["reconfirmar_em"]) + TOLERANCIA:
        return "vencido"
    return e


# dez/2026: divisão aprovada pelo responsável pelo produto — peças e recursos judiciais só no Jurídico (ato de advogado);
# serviços de PPP e autuação também na Empresa; leitura do CNIS também no Contador
_SO_JURIDICO = {"peca-judicial-previdenciaria", "recurso-judicial-previdenciario", "peca-judicial-fiscal", "peca-judicial-recurso", "acao-justica"}
SERVICOS[:] = [x for x in SERVICOS if not (x["slug"] in _SO_JURIDICO and x["perfil_catalogo"] in ("contabil", "empresa"))]
for _de, _para, _sl in (("contabil", "empresa", "mapa-tecnico-tempo-especial"), ("contabil", "empresa", "tese-defensiva-auto"),
                        ("contabil", "empresa", "simulacao-desoneracao"), ("escritorio", "contabil", "leitura-cnis")):
    _x = next((x for x in SERVICOS if x["perfil_catalogo"] == _de and x["slug"] == _sl), None)
    if _x and not any(x["perfil_catalogo"] == _para and x["slug"] == _sl for x in SERVICOS):
        SERVICOS.append({**_x, "perfil_catalogo": _para, "espaco_exigido": _para, "status_no_espaco": "liberado", "acao_quando_indisponivel": "",
                         "papel_minimo": "responsavel_tecnico", "observacao": "divisão de perfis dez/2026"})

# dez/2026: perfis autônomos — a equipe interna liga e desliga funções por perfil (coleção perfil_funcoes, carregada pelo servidor)
AJUSTES: dict = {}  # (perfil, chave) -> bool; chave = slug do serviço ou "mod:<id>" do módulo
PERFIS_PRO = ("escritorio", "contabil", "empresa")
MODULOS = [  # módulos de gestão: só desligam nos perfis onde existem
    {"id": "pdv", "nome": "PDV e caixa", "perfis": ("empresa",), "prefixos": ("/api/office/pdv",)},
    {"id": "os", "nome": "Ordem de Serviço", "perfis": ("empresa",), "prefixos": ("/api/office/os",)},
    {"id": "estoque", "nome": "Estoque e Kardex", "perfis": ("empresa",), "prefixos": ("/api/office/gestao/estoque",)},
    {"id": "folha", "nome": "Folha, ponto, férias, VA e PLR", "perfis": ("contabil", "empresa"), "prefixos": ("/api/folha/",)},
    {"id": "esocial", "nome": "eSocial", "perfis": ("contabil", "empresa"), "prefixos": ("/api/office/esocial",)},
    {"id": "notas", "nome": "Notas fiscais (NFS-e, NF-e e NFC-e)", "perfis": PERFIS_PRO, "prefixos": ("/api/office/nfse", "/api/office/acbr", "/api/office/conferencia-nf")},
    {"id": "djen", "nome": "Prazos e publicações (DJEN)", "perfis": PERFIS_PRO, "prefixos": ("/api/office/djen",), "desligado": ("contabil", "empresa")},
    {"id": "agenda", "nome": "Agenda", "perfis": PERFIS_PRO, "prefixos": ("/api/office/agenda",)},
    {"id": "financeiro", "nome": "Financeiro e gastos", "perfis": PERFIS_PRO, "prefixos": ("/api/office/financeiro", "/api/office/gastos")},
    {"id": "conta-digital", "nome": "Conta Digital", "perfis": PERFIS_PRO, "prefixos": ("/api/office/conta-digital",)},
]


def padrao(kind: str, slug: str) -> bool:
    return bool(linha(kind, slug))  # linha do próprio perfil vale (a bloqueada sai como relatório simplificado no servidor)


def ligado(kind: str, slug: str) -> bool:
    return AJUSTES.get((kind, slug), padrao(kind, slug))


def modulo_desligado(kind: str, caminho: str):
    """Módulo que a equipe desligou neste perfil (None = liberado)."""
    return next((m for m in MODULOS if kind in m["perfis"] and caminho.startswith(m["prefixos"]) and not modulo_ligado(kind, m)), None)


def modulo_padrao(kind: str, m: dict) -> bool:
    return kind not in m.get("desligado", ())


def modulo_ligado(kind: str, m: dict) -> bool:
    return AJUSTES.get((kind, "mod:" + m["id"]), modulo_padrao(kind, m))


def linha(catalogo: str, slug: str):
    return next((x for x in SERVICOS if x["perfil_catalogo"] == catalogo and x["slug"] == slug), None)


def linha_qualquer(slug: str):
    return next((x for x in SERVICOS if x["slug"] == slug and x["perfil_catalogo"] != "consumidor"), None)


def servico_permitido(kind: str, slug: str, cnpj: str | None, registro_oab_estado: str | None) -> dict:
    """Trava na rota (Tabela 5 e Regras 5 a 9). kind = tipo do espaço resolvido na sessão."""
    x = linha(kind, slug)
    aj = AJUSTES.get((kind, slug))  # escolha da equipe interna vale antes do catálogo
    if aj is False:
        return {**recusa("TR-09"), "nome": (x or linha_qualquer(slug) or {}).get("nome")}
    if not x:
        outros = [s for s in SERVICOS if s["slug"] == slug]
        if not outros:
            return {"pode": False, "codigo": "servico_desconhecido", "texto": "Serviço não encontrado no catálogo."}
        if all(s["perfil_catalogo"] == "consumidor" for s in outros):
            return {**recusa("TR-02"), "nome": outros[0].get("nome")}
        # dez/2026: perfis autônomos — serviço de outro perfil só quando a equipe liga neste perfil
        alvo = next((s for s in outros if s["perfil_catalogo"] != "consumidor" and s["status_no_espaco"] != "bloqueado"), None)
        if not alvo or aj is not True:
            return {**recusa("TR-09"), "nome": outros[0].get("nome")}
        return {"pode": True, "nome": alvo.get("nome"), "papel_minimo": alvo.get("papel_minimo"), "outro_perfil": alvo["perfil_catalogo"]}
    if x["status_no_espaco"] == "bloqueado":
        alvo = next((s for s in SERVICOS if s["slug"] == slug and s["perfil_catalogo"] not in ("consumidor", kind) and s["status_no_espaco"] != "bloqueado"), None)
        if alvo and aj is True:
            return {"pode": True, "nome": alvo.get("nome"), "papel_minimo": alvo.get("papel_minimo"), "outro_perfil": alvo["perfil_catalogo"]}
        return recusa(x.get("acao_quando_indisponivel") or "TR-01", espaco_correto=x["espaco_exigido"], oferta=f"Abrir {NOME_ESPACO[x['espaco_exigido']]}")
    # Registro na Ordem ou no conselho é declaratório e opcional: nunca trava serviço (decisão do responsável pelo produto, dez/2026)
    return {"pode": True, "nome": x["nome"], "papel_minimo": x["papel_minimo"]}


# Papéis atuais do espaço, com o que cada um pode (mostrado no cartão do convite)
ACESSO_PAPEL = {
    "advogado": ("Responsável técnico", ["Executar serviços e assinar a entrega técnica", "Ver todos os casos do espaço"]),
    "contabil": ("Responsável técnico", ["Executar serviços e assinar a entrega técnica", "Ver todos os casos do espaço"]),
    "apoio": ("Assistente", ["Cadastrar clientes e acompanhar a situação", "Sem acesso ao conteúdo das análises"]),
    "compliance": ("Leitor", ["Ver casos e entregas, sem executar nada", "Baixar documento só com permissão do administrador"]),
}
