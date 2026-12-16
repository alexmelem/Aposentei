"""Crédito fiscal unificado (Especificação v6, seção 3): todo crédito vale R$ 9,60 de custo real e é vendido a R$ 9,98.
1 crédito = 20 usos de R$ 0,48. O saldo fica em centésimos de uso (UC), porque Emitir (R$ 0,64) e Declarar (R$ 0,80) não fecham em uso inteiro."""
from __future__ import annotations

import re

from core import precos

CUSTO_UC_CENT = 48
PRECO_CREDITO_CENT = 998
UC_POR_CREDITO = PRECO_CREDITO_CENT // CUSTO_UC_CENT  # 20
CENT_POR_CREDITO = UC_POR_CREDITO * 100  # 2.000 centésimos de uso por crédito
CUSTO = {
    "acbr": 100,  # R$ 0,48 por documento ou requisição cobrada
    "esocial": 100,  # evento do eSocial enviado pela eMensageria
    "infosimples": 100,
    "autentique": 100,  # documento enviado para assinatura eletrônica (Autentique); recusa não cobra  # consulta do FGTS ou CRF concluída (Infosimples); erro não cobra
    "integra:Consultar": 100,
    "integra:Emitir": 133,
    "integra:Declarar": 167,
    "integra:Apoiar": 0,
    "integra:Monitorar": 0,
}
# Tabela 2 (consumo por endpoint da ACBr): o que não está aqui não consome (consulta de status, cadastro, certificado)
_ACBR_COBRA = (
    ("POST", re.compile(r"/(dps|nfe|nfce|cte|cteos|mdfe|nfcom|dce)(/lotes)?$")),  # emissão: 1 por documento
    ("POST", re.compile(r"/cancelamento(/analise-fiscal)?$")),
    ("POST", re.compile(r"/(sincronizar|email|encerramento|carta-correcao|inutilizacoes)$")),
    ("GET", re.compile(r"/eventos$")),
)
_DOWNLOAD = re.compile(r"/(xml|pdf)(/dps)?$|/cancelamento/xml$")


def debitar(saldo_uc_cent: int, operacao: str, qtd: int = 1) -> tuple[int, bool]:
    custo = CUSTO[operacao] * qtd
    if custo == 0:
        return saldo_uc_cent, True
    if saldo_uc_cent < custo:
        return saldo_uc_cent, False
    return saldo_uc_cent - custo, True


def custo_acbr(metodo: str, caminho: str, ja_baixado: bool = False, documentos: int = 1) -> int:
    """Centésimos de uso de uma chamada à ACBr. Download (PDF/XML): o primeiro é isento, os seguintes custam 1 uso."""
    c = caminho.split("?")[0].rstrip("/")
    if metodo == "GET" and _DOWNLOAD.search(c):
        return CUSTO["acbr"] if ja_baixado else 0
    if any(m == metodo and r.search(c) for m, r in _ACBR_COBRA):
        return CUSTO["acbr"] * max(1, documentos)
    return 0


def custo_integra(tipo: str) -> int:
    return CUSTO.get(f"integra:{tipo}", CUSTO["integra:Consultar"])


def orcamento_mes(perfil: str, codigo: str) -> int:
    """Usos do mês do plano, em centésimos: a franquia de notas e declarações do plano convertida para o modelo por custo."""
    f = precos.franquia(perfil, codigo)
    return int(f.get("notas") or 0) * CUSTO["acbr"] + int(f.get("declaracoes") or 0) * CUSTO["integra:Declarar"]


def usos(cent: int) -> float:
    return round(cent / 100, 2)
