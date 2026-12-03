"""Etapa 8: fila e captura. Natureza do arquivo por página, qualidade medida antes do reconhecimento,
teto de confiança por natureza, trava de páginas por crédito e recebimento de papel com quatro portões de devolução.

Nenhum formato é recusado por natureza. Camada de reconhecimento prévio (texto invisível sobre imagem) nunca eleva a confiança.
"""
import math
from decimal import Decimal

NATUREZAS = ("nativo", "imagem", "camada_invisivel")
TETO = {"nativo": Decimal("1"), "imagem": Decimal("0.85"), "camada_invisivel": Decimal("0.85")}  # parâmetro de produto, não valor normativo
PAGINAS_POR_CREDITO = 20
QUALIDADE_MIN = {"dpi": 200, "nitidez": Decimal("0.5"), "contraste": Decimal("0.4")}
PORTOES = ("copia_conferida", "folhas_conferidas", "identidade_do_recebedor", "termo_de_devolucao_assinado")


def natureza_pagina(p: dict) -> str:
    if p.get("texto_nativo"):
        return "nativo"
    return "camada_invisivel" if p.get("camada_ocr") else "imagem"


def qualidade(p: dict) -> dict:
    """Medida antes do reconhecimento; abaixo do mínimo sinaliza, mas não recusa."""
    if natureza_pagina(p) == "nativo":
        return {"medida": False, "baixa": False, "motivos": []}
    mot = [k for k, v in QUALIDADE_MIN.items() if p.get(k) is not None and Decimal(str(p[k])) < Decimal(str(v))]
    faltam = [k for k in QUALIDADE_MIN if p.get(k) is None]
    return {"medida": True, "baixa": bool(mot), "motivos": mot, "nao_medido": faltam}


def confianca(p: dict) -> str:
    """Confiança final = mínimo entre a confiança bruta e o teto da natureza (a camada invisível fica com o teto de imagem)."""
    bruta = Decimal(str(p.get("confianca_bruta", "0")))
    return str(min(bruta, TETO[natureza_pagina(p)]))


def avaliar(paginas: list, creditos_disponiveis: int) -> dict:
    linhas = [{"pagina": i + 1, "natureza": natureza_pagina(p), "qualidade": qualidade(p), "confianca": confianca(p)} for i, p in enumerate(paginas)]
    nat = {ln["natureza"] for ln in linhas}
    precisa = math.ceil(len(paginas) / PAGINAS_POR_CREDITO) if paginas else 0
    liberadas = min(len(paginas), creditos_disponiveis * PAGINAS_POR_CREDITO)
    return {"arquivo": "hibrido" if len(nat) > 1 else (nat.pop() if nat else None), "paginas": linhas, "creditos_necessarios": precisa,
            "paginas_liberadas": liberadas, "travado": liberadas < len(paginas)}


def devolucao(portoes: dict, termo_excecao: str = "") -> dict:
    """Devolução de papel: bloqueada sem cópia conferida, salvo termo de exceção (motivo com pelo menos 40 caracteres)."""
    faltam = [g for g in PORTOES if not portoes.get(g)]
    excecao = len((termo_excecao or "").strip()) >= 40
    bloqueada = bool(faltam) and not (faltam == ["copia_conferida"] and excecao)
    return {"liberada": not bloqueada, "faltam": faltam, "por_excecao": excecao and "copia_conferida" in faltam and not bloqueada}
