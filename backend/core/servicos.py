from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
from core import nomes as _nomes, precos
MEDIDOR = {"emissao-nfse": "nota", "integra-contador": "declaracao"}
PERFIS = ("consumidor", "escritorio", "contabil", "empresa")
ETAPAS = (
    (1, "Entender o caso"),
    (2, "Conferir a prova"),
    (3, "Calcular"),
    (4, "Pedir e recorrer"),
    (5, "Entregar"),
    (6, "Fechar o financeiro"),
)
ETAPA_NOME = dict(ETAPAS)
@dataclass(frozen=True)
class Servico:
    slug: str
    nome: str
    etapa: int
    perfis: tuple
    usa_ia: bool
    docs: tuple = ()
    @property
    def creditos(self) -> int:
        return precos.credito_servico(self.usa_ia)
    @property
    def etapa_nome(self) -> str:
        return ETAPA_NOME[self.etapa]
    @property
    def medidor(self) -> Optional[str]:
        """Franquia que o serviço consome: ia, nota ou declaracao (None quando não consome nada)."""
        return MEDIDOR.get(self.slug) or ("ia" if self.usa_ia else None)
    def nome_em(self, perfil: str) -> str:
        t = _nomes.texto(perfil, self.slug)
        return t[0] if t else self.nome
    def descricao_em(self, perfil: str) -> Optional[str]:
        t = _nomes.texto(perfil, self.slug)
        return t[1] if t else None
_CONSUMIDOR = (
    ("diagnostico-caso", "Descobrir o meu direito", 1, False, ()),
    ("relatorio-caso", "Raio-X do CNIS e da carteira", 2, True, ("cnis",)),
    ("relatorio-caso-especial", "Raio-X com tempo especial", 2, True, ("cnis", "ppp")),
    ("revisao-beneficio", "Conferir o valor do beneficio", 2, True, ("carta_inss",)),
    ("pagamento-nao-recebido", "Meu pagamento nao caiu", 2, True, ("carta_inss", "extrato_pagamento")),
    ("simulacao-beneficio", "Quando e com quanto me aposento", 3, False, ("cnis",)),
    ("planejamento-empresario", "Planejar a aposentadoria do socio", 3, False, ("cnis",)),
    ("guia-contribuicao-atraso", "Pagar contribuicoes atrasadas", 3, False, ("cnis",)),
    ("requerimento-beneficio", "Pedir o meu beneficio ao INSS", 4, False, ("cnis", "ctps")),
    ("recurso-negativa", "Recorrer da negativa do INSS", 4, True, ("carta_inss",)),
    ("preparacao-pericia", "Preparar a pericia medica", 4, True, ("laudo",)),
    ("bpc-loas", "BPC/LOAS", 4, False, ("cadunico",)),
    ("auxilio-acidente", "Auxilio-acidente", 4, False, ("cat",)),
    ("acompanhamento-caso", "Acompanhar o pedido no INSS", 4, False, ()),
    ("isencao-ir-doenca-grave", "Parar de pagar IR por doenca grave", 6, False, ("laudo",)),
    ("restituicao-teto", "Receber o INSS pago acima do teto", 6, False, ("cnis",)),
)
_ESCRITORIO = (
    ("diagnostico-caso", "Triagem do caso", 1, False, ()),
    ("leitura-cnis", "Leitura e conferencia do CNIS", 2, True, ("cnis",)),
    ("leitura-cnis-ppp", "Leitura do CNIS e do PPP", 2, True, ("cnis", "ppp")),
    ("conferencia-carta", "Conferencia da carta de concessao", 2, True, ("carta_inss",)),
    ("conferencia-pagamento", "Conferencia dos pagamentos", 2, True, ("extrato_pagamento",)),
    ("correcao-vinculos", "Correcao de vinculos do CNIS", 3, False, ("cnis", "ctps")),
    ("simulacao-aposentadoria", "Simulacao de aposentadoria", 3, False, ("cnis",)),
    ("analise-revisao", "Analise de revisao", 3, True, ("cnis", "carta_inss")),
    ("recurso-indeferimento", "Recurso administrativo", 4, True, ("carta_inss",)),
    ("peca-judicial-recurso", "Peca judicial a partir do recurso", 4, True, ("carta_inss",)),
    ("acao-justica", "Peticao inicial", 4, True, ("cnis", "carta_inss")),
    ("requerimento-pagamento", "Pedido dos meses nao pagos", 4, True, ("extrato_pagamento",)),
    ("preparacao-pericia", "Preparacao do cliente para a pericia", 4, True, ("laudo",)),
    ("acompanhamento-caso", "Acompanhamento dos casos", 4, False, ()),
    ("relatorio-pendencias", "Relatorio de pendencias", 5, False, ()),
    ("procuracao", "Procuracao e contrato", 5, False, ()),
    ("honorarios", "Honorarios e parcelamento", 6, False, ()),
    ("emissao-nfse", "Emissao de NFS-e", 5, False, ()),
    ("consulta-receita", "Consulta Receita de CNPJ", 5, False, ()),
    ("integra-contador", "Integra Contador", 5, False, ()),
    ("gestao-caixa", "Caixa e a receber", 6, False, ()),
    ("mapa-auto-infracao", "Leitura do auto de infracao", 2, True, ("auto_infracao",)),
    ("planejamento-empresario", "Planejamento do socio", 3, False, ()),
    ("guia-contribuicao-atraso", "Contribuicoes em atraso", 3, False, ("cnis",)),
    ("peticao-revisao", "Peticao de revisao", 4, True, ("carta_inss",)),
    ("requerimento-beneficio-cliente", "Pedido de beneficio do cliente", 4, False, ("cnis", "ctps")),
    ("isencao-ir-doenca-grave", "Isencao de IR por doenca grave", 6, False, ("laudo",)),
    ("restituicao-teto", "Restituicao acima do teto", 6, False, ("cnis",)),
)
_CONTABIL = (
    ("mapa-envelhecimento", "Mapa de envelhecimento da equipe", 1, False, ()),
    ("conferencia-evento-folha", "Conferencia do eSocial", 2, False, ()),
    ("mapa-auto-infracao", "Leitura do auto de infracao", 2, True, ("auto_infracao",)),
    ("auditoria-exposicao", "Exposicao por funcao", 3, True, ()),
    ("mapa-tecnico-tempo-especial", "Mapa de tempo especial por funcao", 3, True, ()),
    ("diagnostico-passivo", "Passivo previdenciario", 3, True, ()),
    ("conferencia-retencao", "Retencao de 11 por cento", 3, False, ()),
    ("simulacao-desoneracao", "Desoneracao da folha", 3, False, ()),
    ("conferencia-compensacao", "Compensacao previdenciaria", 3, False, ()),
    ("conferencia-enquadramento", "Conferencia de enquadramento", 3, False, ()),
    ("simulacao-aposentadoria-trabalhador", "Simulacao do funcionario", 3, False, ()),
    ("revisao-beneficio-trabalhador", "Revisao do beneficio do funcionario", 3, True, ()),
    ("folha-pagamento", "Folha de pagamento completa", 4, False, ()),
    ("tese-defensiva-auto", "Escolha da tese de defesa", 4, True, ()),
    ("guia-defesa-administrativa", "Defesa administrativa do auto", 4, True, ()),
    ("requerimento-beneficio-trabalhador", "Pedido de beneficio do funcionario", 4, False, ()),
    ("recurso-indeferimento-trabalhador", "Recurso da negativa do funcionario", 4, True, ()),
    ("preparacao-pericia-trabalhador", "Preparacao para a pericia", 4, True, ()),
    ("peca-judicial-recurso", "Peca judicial a partir do recurso", 4, True, ("carta_inss",)),
    ("honorarios", "Honorarios e parcelamento", 6, False, ()),
    ("emissao-nfse", "Emissao de NFS-e", 5, False, ()),
    ("consulta-receita", "Consulta Receita de CNPJ", 5, False, ()),
    ("integra-contador", "Integra Contador", 5, False, ()),
    ("gestao-caixa", "Caixa e a receber", 6, False, ()),
    ("planejamento-empresario", "Planejamento do socio", 3, False, ()),
    ("guia-contribuicao-atraso", "Contribuicoes em atraso", 3, False, ("cnis",)),
    ("isencao-ir-doenca-grave", "Isencao de IR por doenca grave", 6, False, ("laudo",)),
    ("restituicao-teto", "Restituicao acima do teto", 6, False, ("cnis",)),
)
_EMPRESA = (
    ("mapa-envelhecimento", "Mapa de envelhecimento da equipe", 1, False, ()),
    ("conferencia-evento-folha", "Conferencia do eSocial", 2, False, ()),
    ("mapa-auto-infracao", "Leitura do auto de infracao", 2, True, ("auto_infracao",)),
    ("auditoria-exposicao", "Exposicao por funcao", 3, True, ()),
    ("diagnostico-passivo", "Passivo previdenciario", 3, True, ()),
    ("planejamento-empresario", "Planejamento do socio", 3, False, ()),
    ("conferencia-enquadramento", "Conferencia de enquadramento", 3, False, ()),
    ("folha-pagamento", "Folha de pagamento completa", 4, False, ()),
    ("guia-orientacao-defesa", "Defesa administrativa do auto", 4, True, ()),
    # v6 (dez/2026), seção 18.5: a empresa recebe a defesa completa, a retenção, a desoneração, a compensação e o tempo especial
    ("tese-defensiva-auto", "Escolha da tese de defesa", 4, True, ()),
    ("conferencia-retencao", "Retencao de 11 por cento", 3, False, ()),
    ("simulacao-desoneracao", "Desoneracao da folha", 3, False, ()),
    ("conferencia-compensacao", "Compensacao previdenciaria", 3, False, ()),
    ("mapa-tecnico-tempo-especial", "Mapa de tempo especial por funcao", 3, True, ()),
    ("gestao-caixa", "Caixa e a receber", 6, False, ()),
    ("emissao-nfse", "Emissao de NFS-e", 5, False, ()),
    ("consulta-receita", "Consulta Receita de CNPJ", 5, False, ()),
    ("integra-contador", "Integra Contador", 5, False, ()),
)
def _montar() -> tuple:
    acumulado = {}
    for perfil, tabela in (("consumidor", _CONSUMIDOR), ("escritorio", _ESCRITORIO),
                           ("contabil", _CONTABIL), ("empresa", _EMPRESA)):
        for slug, nome, etapa, usa_ia, docs in tabela:
            atual = acumulado.get(slug)
            if atual is None:
                acumulado[slug] = {"slug": slug, "nome": nome, "etapa": etapa,
                                   "usa_ia": usa_ia, "docs": tuple(docs), "perfis": (perfil,)}
                continue
            if (atual["etapa"], atual["usa_ia"]) != (etapa, usa_ia):
                raise ValueError("servico_divergente_entre_perfis:" + slug)
            atual["perfis"] = atual["perfis"] + (perfil,)
    return tuple(sorted((Servico(**d) for d in acumulado.values()), key=lambda s: (s.etapa, s.nome)))
CATALOGO = _montar()
POR_SLUG = {s.slug: s for s in CATALOGO}
DESTAQUES = {
    "consumidor": ("diagnostico-caso", "simulacao-beneficio", "requerimento-beneficio"),
    "escritorio": ("leitura-cnis", "analise-revisao", "recurso-indeferimento"),
    "contabil": ("folha-pagamento", "auditoria-exposicao", "conferencia-enquadramento"),
    "empresa": ("gestao-caixa", "emissao-nfse", "folha-pagamento"),
}
TRAVAS = {
    "peca-judicial-recurso": {"contabil": "ato privativo de advogado (Lei 8.906/1994, art. 1)"},
    "acao-justica": {"contabil": "ato privativo de advogado (Lei 8.906/1994, art. 1)"},
}
PROVISORIOS = frozenset()
FUNCOES_DO_ESPACO = frozenset({"consulta-receita", "emissao-nfse", "gestao-caixa", "honorarios", "integra-contador", "procuracao", "relatorio-pendencias"})
def obter(slug: str) -> Servico:
    try:
        return POR_SLUG[slug]
    except KeyError:
        raise ValueError("servico_inexistente:" + slug) from None
def da_etapa(perfil: str, etapa: int) -> tuple:
    return tuple(s for s in CATALOGO if s.etapa == etapa and perfil in s.perfis)
def fluxo(perfil: str) -> tuple:
    if perfil not in PERFIS:
        raise ValueError("perfil_inexistente:" + perfil)
    saida = []
    for numero, nome in ETAPAS:
        itens = da_etapa(perfil, numero)
        if itens:
            saida.append((numero, nome, itens))
    return tuple(saida)
def destaques(perfil: str) -> tuple:
    return tuple(obter(s) for s in DESTAQUES.get(perfil, ()) if perfil in obter(s).perfis)
def credito(slug: str) -> int:
    return obter(slug).creditos
def pode(perfil: str, slug: str) -> None:
    s = obter(slug)
    if perfil not in s.perfis:
        raise PermissionError("perfil_sem_acesso:" + perfil + ":" + slug)
    if s.slug in PROVISORIOS:
        raise LookupError("servico_provisorio")
    motivo = TRAVAS.get(slug, {}).get(perfil)
    if motivo:
        raise PermissionError("servico_travado:" + slug + ":" + motivo)
def proximo(perfil: str, slug: str) -> Optional[Servico]:
    atual = obter(slug)
    mesma = [s for s in da_etapa(perfil, atual.etapa) if s.slug != slug]
    if mesma:
        return mesma[0]
    for numero, _ in ETAPAS:
        if numero <= atual.etapa:
            continue
        seguinte = da_etapa(perfil, numero)
        if seguinte:
            return seguinte[0]
    return None
def abrir(perfil: str, papel: str, slug: str) -> dict:
    s = obter(slug)
    if perfil not in s.perfis:
        return {"estado": "fora_do_perfil", "slug": slug}
    motivo = TRAVAS.get(slug, {}).get(perfil)
    if motivo:
        return {"estado": "travado", "slug": slug, "motivo": motivo,
                "pedir": "responsavel_tecnico"}
    if s.slug in PROVISORIOS:
        return {"estado": "em_preparacao", "slug": slug}
    nxt = proximo(perfil, slug)
    return {"estado": "liberado", "slug": slug, "creditos": s.creditos,
            "proximo": nxt.slug if nxt else None}
def valida() -> list:
    erros = list(precos.valida())
    for perfil in PERFIS:
        if not da_etapa(perfil, 1):
            erros.append("perfil_sem_entrada:" + perfil)
        marcados = DESTAQUES.get(perfil, ())
        if len(marcados) > 3:
            erros.append("destaque_acima_de_tres:" + perfil)
        for slug in marcados:
            if slug not in POR_SLUG or perfil not in POR_SLUG[slug].perfis:
                erros.append("destaque_invalido:" + perfil + ":" + slug)
    for numero, _ in ETAPAS:
        if not any(s.etapa == numero for s in CATALOGO):
            erros.append("etapa_sem_servico:" + str(numero))
    return erros
