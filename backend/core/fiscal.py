"""Franquia fiscal do mês (notas e declarações): resumo e trava do excedente.
Dentro da franquia não cobra. Acima dela, a próxima nota ou declaração só sai depois que o dono do espaço autoriza o excedente do mês."""
from __future__ import annotations

from core import precos

UNIDADE = {"emissao-nfse": "notas", "integra-contador": "declaracoes"}


class SemFranquia(Exception):
    def __init__(self, unidade: str, usado: int, franquia: int):
        super().__init__(unidade)
        self.unidade, self.usado, self.franquia = unidade, usado, franquia


def resumo(perfil: str, codigo: str, uso: dict, autorizado: dict) -> dict:
    f = precos.franquia(perfil, codigo)
    saida = {}
    for k, nome in (("notas", "Notas fiscais"), ("declaracoes", "Declarações e guias")):
        usado, lim = int(uso.get(k) or 0), int(f.get(k) or 0)
        saida[k] = {"nome": nome, "franquia": lim, "usado": usado, "restam": max(0, lim - usado),
                    "excedente_unit": float(precos.EXCEDENTE["nota" if k == "notas" else "declaracao"]), "autorizado": bool(autorizado.get(k))}
    return saida


def conferir(perfil: str, codigo: str, slug: str, uso: dict, autorizado: dict) -> None:
    """Levanta SemFranquia quando o próximo uso passa da franquia e o excedente do mês ainda não foi autorizado."""
    unidade = UNIDADE[slug]
    lim = int(precos.franquia(perfil, codigo).get(unidade) or 0)
    usado = int(uso.get(unidade) or 0)
    if usado >= lim and not autorizado.get(unidade):
        raise SemFranquia(unidade, usado, lim)
