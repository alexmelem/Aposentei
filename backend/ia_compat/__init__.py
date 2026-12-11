"""Camada própria de IA (texto, visão, imagem e voz) sobre o LiteLLM, pacote público do PyPI.

Substitui o pacote privado do construtor com a mesma interface usada no server.py.
Chaves, conferidas nesta ordem:
- chave da plataforma (EMERGENT_LLM_KEY, prefixo "sk-emergent-"): segue pelo proxy de integrações (INTEGRATION_PROXY_URL), como antes;
- chave passada pelo app (ex.: a chave Gemini própria que a equipe salva no painel);
- chaves oficiais por provedor: OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY.
IA_MODELOS (JSON opcional) troca o nome de um modelo pelo nome oficial do provedor, ex.: {"claude-sonnet-5-5": "claude-sonnet-4-5"}.
"""
import json
import os

CHAVE_ENV = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}


def chave_plataforma(k: str | None) -> bool:
    return bool(k) and str(k).startswith("sk-emergent-")


def proxy_llm() -> str:
    return ((os.getenv("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com").rstrip("/") + "/llm"


def modelo(nome: str) -> str:
    try:
        mapa = json.loads(os.getenv("IA_MODELOS") or "{}")
    except ValueError:
        mapa = {}
    return mapa.get(nome, nome)


def parametros(provider: str, model: str, api_key: str | None, headers: dict | None = None) -> dict:
    """Modelo, chave e endereço para o LiteLLM."""
    if chave_plataforma(api_key):
        p = {"model": f"gemini/{model}" if provider == "gemini" else model, "api_key": api_key,
             "api_base": proxy_llm(), "custom_llm_provider": "openai"}
        app = os.getenv("APP_URL")
        h = {**(headers or {}), **({"X-App-ID": app} if app else {})}
        if h:
            p["extra_headers"] = h
        return p
    key = api_key or os.getenv(CHAVE_ENV.get(provider, ""), "")
    if not key:
        raise RuntimeError(f"ia_sem_chave: defina {CHAVE_ENV.get(provider, 'a chave do provedor')}")
    return {"model": f"{provider}/{modelo(model)}", "api_key": key}
