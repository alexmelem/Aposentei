"""Slug antigo -> slug canônico. Slug nunca muda: quando um serviço ganha outro slug, o antigo entra aqui."""
from __future__ import annotations

APELIDOS: dict = {}


def resolver(slug: str) -> str:
    return APELIDOS.get(slug, slug)
