# Shared: dossiê v6 exige accept_terms no /api/auth/signup — injeta accept_terms=True nos testes antigos que não enviam (quem envia False explícito continua False)
import requests

_orig_request = requests.Session.request


def _request_with_terms(self, method, url, *args, **kwargs):
    if str(method).upper() == "POST" and str(url).rstrip("/").endswith("/api/auth/signup") and isinstance(kwargs.get("json"), dict):
        kwargs["json"] = {**kwargs["json"]}
        kwargs["json"].setdefault("accept_terms", True)
        kwargs["json"].setdefault("phone", "11987654321")  # telefone virou obrigatório depois de testes antigos
    return _orig_request(self, method, url, *args, **kwargs)


requests.Session.request = _request_with_terms
