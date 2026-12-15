from __future__ import annotations
from dataclasses import dataclass
@dataclass(frozen=True)
class Etapa:
    id: str
    nome: str
    ordem: int
    gera_aviso: bool
    cobra_honorario: bool = False
FUNIL = (
    Etapa("venda", "Venda", 1, False),
    Etapa("desenvolvimento", "Desenvolvimento", 2, True, True),
    Etapa("conclusao", "Conclusao", 3, True, True),
    Etapa("pos_venda", "Pos-venda", 4, True),
)
POR_ID = {e.id: e for e in FUNIL}
TRANSICOES = {
    "venda": {"desenvolvimento"},
    "desenvolvimento": {"conclusao", "venda"},
    "conclusao": {"pos_venda", "desenvolvimento"},
    "pos_venda": {"desenvolvimento"},
}
AVISO_PADRAO = {
    "desenvolvimento": "Ola {nome}, seu caso entrou em andamento no escritorio {espaco}.",
    "conclusao": "Ola {nome}, seu caso foi concluido. Vamos conversar sobre os proximos passos?",
    "pos_venda": "Ola {nome}, seguimos a disposicao para qualquer duvida.",
}
def valida_etapa(origem: str, destino: str) -> None:
    if destino not in POR_ID:
        raise ValueError("etapa_inexistente:" + destino)
    if origem and destino not in TRANSICOES.get(origem, set()):
        raise PermissionError("transicao_invalida:" + origem + "->" + destino)
def texto_aviso(etapa: str, nome: str, espaco: str) -> str:
    modelo = AVISO_PADRAO.get(etapa, "")
    return modelo.replace("{nome}", nome).replace("{espaco}", espaco) if modelo else ""
def valida() -> list:
    erros = []
    if [e.ordem for e in FUNIL] != sorted(e.ordem for e in FUNIL):
        erros.append("funil_fora_de_ordem")
    for origem, destinos in TRANSICOES.items():
        if origem not in POR_ID:
            erros.append("transicao_de_etapa_inexistente:" + origem)
        for d in destinos:
            if d not in POR_ID:
                erros.append("transicao_para_etapa_inexistente:" + d)
    for e in FUNIL:
        if e.gera_aviso and e.id not in AVISO_PADRAO:
            erros.append("etapa_sem_aviso:" + e.id)
    return erros
