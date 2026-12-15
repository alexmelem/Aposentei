from __future__ import annotations
from dataclasses import dataclass
from core import precos as P
TETO_MENSAGENS_DIA = 30
TETO_CUSTO_DIA = P.q("1.20")
MAX_TOKENS = 400
ESCALADA = ("prazo", "recurso", "indefer", "negativa", "meu caso", "meu cliente",
            "quanto vou receber", "quanto ele recebe", "prescreveu", "decaden")
SISTEMA = (
    "Voce e o suporte do Aposentei!, app de servicos previdenciarios, juridicos, "
    "contabeis e empresariais. Responda em portugues simples, em ate 3 frases. "
    "Responda apenas sobre: como usar um servico, quais documentos sao exigidos, "
    "o que cada plano inclui, como emitir nota fiscal, como funciona o DJEN no app, "
    "e como falar com uma pessoa. "
    "NUNCA: interpretar direito, opinar sobre o caso de alguem, estimar valor de "
    "beneficio, dizer se o pedido sera deferido, ou calcular prazo processual. "
    "Se a pergunta for sobre isso, responda que a analise e feita pelo proprio "
    "servico no app e ofereca falar com o time. "
    "Nunca invente prazo, valor, nome de lei ou artigo."
)
@dataclass
class Sessao:
    usuario: str
    mensagens: int = 0
    custo: float = 0.0
    def permite(self) -> tuple:
        if self.mensagens >= TETO_MENSAGENS_DIA:
            return False, "limite_dia"
        if self.custo >= float(TETO_CUSTO_DIA):
            return False, "limite_custo"
        return True, ""
def precisa_escalar(texto: str) -> bool:
    t = (texto or "").lower()
    return any(g in t for g in ESCALADA)
async def responder(pergunta: str, sessao: Sessao, ia) -> dict:
    ok, motivo = sessao.permite()
    if not ok:
        return {"resposta": "Você chegou ao limite de hoje do suporte. Posso abrir um pedido para o time.",
                "escalar": True, "motivo": motivo}
    if precisa_escalar(pergunta):
        return {"resposta": "Essa é uma questão do seu caso. O próprio serviço no app analisa "
                            "com os documentos. Quer que eu chame o time para ajudar?",
                "escalar": True, "motivo": "assunto_de_caso"}
    try:
        texto = await ia(SISTEMA, pergunta[:1500], True)
    except Exception:
        return {"resposta": "Não consegui responder agora. Quer falar com o time?",
                "escalar": True, "motivo": "falha_ia"}
    sessao.mensagens += 1
    sessao.custo += 0.02
    return {"resposta": texto[:1200], "escalar": False, "motivo": ""}
