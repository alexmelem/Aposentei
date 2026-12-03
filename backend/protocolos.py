"""Etapa 3 (RQ-015 a RQ-023): quatro catálogos de pontos com total independente.

Regras: o total é dado CALCULADO a partir da carga (catalogs/protocolos.json), nunca constante; nenhuma função soma dois protocolos;
impedimento de documento para o documento e impedimento de bloco para só o bloco."""
import json
from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).parent / "catalogs" / "protocolos.json"


@lru_cache(maxsize=1)
def _carga() -> dict:
    return json.loads(_FILE.read_text(encoding="utf-8"))


def protocolos() -> list:
    return list(_carga()["protocolos"])


def _pontos(protocolo: str) -> list:
    p = _carga()["protocolos"].get(protocolo)
    if p is None:
        raise KeyError(f"protocolo_inexistente: {protocolo}")
    return p["pontos"]


def total(protocolo: str) -> int:
    """Total de UM protocolo. Não existe função de total geral: os protocolos nunca são somados."""
    return len(_pontos(protocolo))


def total_por_documento(protocolo: str) -> dict:
    out = {}
    for p in _pontos(protocolo):
        out[p["documento"]] = out.get(p["documento"], 0) + 1
    return out


def por_bloco(protocolo: str) -> dict:
    out = {}
    for p in _pontos(protocolo):
        out.setdefault(f"{p['documento']}::{p['bloco']}", []).append(p["codigo"])
    return out


def buscar(codigo: str) -> dict:
    for pid in protocolos():
        for p in _pontos(pid):
            if p["codigo"] == codigo:
                return {**p, "protocolo": pid}
    raise KeyError(f"codigo_inexistente: {codigo}")


def blocos_sem_amostravel(protocolo: str) -> list:
    """Todo bloco precisa ter ao menos um ponto amostrável."""
    ok = {}
    for p in _pontos(protocolo):
        k = f"{p['documento']}::{p['bloco']}"
        ok[k] = ok.get(k, False) or bool(p["amostravel"])
    return [k for k, v in ok.items() if not v]


def avaliar(protocolo: str, estados: dict) -> dict:
    """Cascata de impedimento. estados = {codigo: 'ok'|'falha'|'impedido'|'nao_verificavel'}; ausência é 'nao_verificavel', nunca zero.
    Ponto de impedimento 'documento' impedido => todo o documento fica impedido; ponto 'bloco' impedido => só o bloco."""
    pts = _pontos(protocolo)
    doc_imp = {p["documento"] for p in pts if p["impedimento"] == "documento" and estados.get(p["codigo"]) == "impedido"}
    blk_imp = {(p["documento"], p["bloco"]) for p in pts if p["impedimento"] == "bloco" and estados.get(p["codigo"]) == "impedido"}
    res = {}
    for p in pts:
        if p["documento"] in doc_imp:
            res[p["codigo"]] = "impedido_documento"
        elif (p["documento"], p["bloco"]) in blk_imp:
            res[p["codigo"]] = "impedido_bloco"
        else:
            res[p["codigo"]] = estados.get(p["codigo"]) or "nao_verificavel"
    return {"protocolo": protocolo, "total": len(pts), "estados": res}
