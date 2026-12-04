"""Acesso sem senha por código de 6 dígitos (Textos de Erro do Acesso v1.0).

Regras fixas: código de 6 dígitos, validade de 10 minutos, 5 tentativas por código, 3 códigos por hora por contato,
10 códigos por dia por dispositivo, espera de 15 minutos após excesso de tentativas, sessão de 30 dias.
Anti-enumeração: o mesmo caminho, o mesmo registro e o mesmo tempo para contato com e sem conta. Todo contato com formato
válido recebe o código; a conta só é criada quando o código é confirmado (primeiro acesso cria a conta no mesmo ato).
O código em texto só existe na mensagem enviada ao titular: no banco fica o resumo HMAC com sal; nunca vai para log.
"""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

VALIDADE = timedelta(minutes=10)
MAX_TENTATIVAS = 5
POR_HORA = 3
POR_DIA_DISPOSITIVO = 10
ESPERA = timedelta(minutes=15)
SESSAO_DIAS = 30
RETENCAO_LOG_DIAS = 90  # proposta; depende do documento de tratamento de dados
TEMPO_MINIMO = 1.2  # segundos: piso de resposta igual para os dois casos

# Os seis estados (texto literal fica na tela; a API só devolve o estado e números).
ESTADOS = ("codigo_incorreto", "codigo_expirado", "tentativas_excessivas", "reenvio_bloqueado", "falha_no_envio", "contato_invalido")
PROIBIDAS = ("contato não cadastrado", "e-mail não encontrado", "usuário não existe", "conta não localizada", "verifique seus dados")

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def agora() -> datetime:
    return datetime.now(timezone.utc)


def aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def normalizar(contato: str):
    """Devolve (tipo, valor) ou None. Celular: DDD + número (10 ou 11 dígitos), guardado com 55."""
    c = (contato or "").strip()
    if "@" in c:
        c = c.lower()
        return ("email", c) if _EMAIL.match(c) and len(c) <= 200 else None
    d = re.sub(r"\D", "", c)
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    if len(d) in (10, 11) and d[0] != "0":
        return ("whatsapp", "55" + d)
    return None


def mascarar(tipo: str, valor: str) -> str:
    if tipo == "email":
        nome, dom = valor.split("@", 1)
        return f"{nome[:1]}{'•' * max(1, min(5, len(nome) - 1))}@{dom}"
    return f"({valor[2:4]}) •••••-{valor[-4:]}"


def chave_contato(pepper: str, valor: str) -> str:
    """Identificador estável do contato para limites e registro, sem guardar o contato em claro no log."""
    return hmac.new(pepper.encode(), f"contato:{valor}".encode(), hashlib.sha256).hexdigest()


def novo_codigo() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def resumo(pepper: str, sal: str, valor: str, codigo: str) -> str:
    return hmac.new(pepper.encode(), f"{sal}:{valor}:{codigo}".encode(), hashlib.sha256).hexdigest()


def confere(pepper: str, doc: dict, valor: str, codigo: str) -> bool:
    return hmac.compare_digest(resumo(pepper, doc["sal"], valor, codigo), doc["resumo"])  # tempo constante


def minutos_ate(fim: datetime) -> int:
    return max(1, int((aware(fim) - agora()).total_seconds() + 59) // 60)


def email_html(codigo: str) -> str:
    return (f"<div style='font-family:Arial,sans-serif;color:#1F1F1F;padding:24px'><p style='font-size:16px'>Seu código de acesso ao Aposentei:</p>"
            f"<p style='font-size:34px;font-weight:800;letter-spacing:6px;margin:8px 0'>{codigo}</p>"
            f"<p style='font-size:14px;color:#7C8583'>Ele vale 10 minutos e só pode ser usado uma vez. Se você não pediu, ignore esta mensagem.</p></div>")


def whatsapp_texto(codigo: str) -> str:
    return f"{codigo} é o seu código de acesso ao Aposentei. Vale 10 minutos. Não compartilhe."
