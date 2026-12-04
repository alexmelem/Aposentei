"""Módulo de Estorno v1 (Modulo_Estorno_Estados_Prazo_v1): quatro gatilhos, sete estados, regras de valor e prazo
de sete dias corridos. Estorno não é favor, é consequência: valor, prazo e estado são definidos pelo gatilho."""
from datetime import datetime, timedelta

GATILHOS = {
    "falha_tecnica": {"nome": "Falha técnica", "analise": timedelta(hours=48), "texto": "TE-01"},
    "documento_nao_verificavel": {"nome": "Documento não verificável", "analise": timedelta(days=7), "texto": "TE-02"},
    "consumo_parcial": {"nome": "Consumo parcial", "analise": timedelta(days=7), "texto": "TE-03"},
    "arrependimento": {"nome": "Arrependimento", "analise": timedelta(days=7), "texto": "TE-04"},
    "cancelamento": {"nome": "Cancelamento após 7 dias", "analise": timedelta(days=7), "texto": "TE-13"},
}
MULTA_CANCELAMENTO = 30  # por cento do residual do plano ou dos créditos, no cancelamento após 7 dias
ESTADOS = {"solicitado": "Estorno solicitado", "em_analise": "Em análise", "aprovado": "Estorno aprovado", "em_processamento": "Devolvendo o valor",
           "concluido": "Valor devolvido", "recusado": "Estorno não aprovado", "falhou": "Não conseguimos devolver"}
TRANSICOES = {("solicitado", "em_analise"), ("em_analise", "aprovado"), ("em_analise", "recusado"), ("aprovado", "em_processamento"),
              ("em_processamento", "concluido"), ("em_processamento", "falhou"), ("falhou", "em_processamento"), ("recusado", "em_analise")}
ATIVOS = ("solicitado", "em_analise", "aprovado", "em_processamento", "falhou")  # bloqueiam nova cobrança no caso
DESISTENCIA_DIAS = 7
CONTESTACAO_DIAS = 30
CREDITO_DIAS = 7
TEXTOS = {
    "TE-01": "Não conseguimos concluir a leitura do seu documento. O valor será devolvido integralmente.",
    "TE-02": "O documento enviado não permite leitura suficiente. Você pode enviar de novo, sem pagar outra vez, ou receber o valor de volta.",
    "TE-03": "O serviço cobriu {lido} dos {coberto} meses informados. A devolução é proporcional à parte não utilizada.",
    "TE-04": "Você pode desistir em até 7 dias da compra e receber o valor integral.",
    "TE-05": "Estorno solicitado. Você acompanha o andamento por aqui.",
    "TE-06": "Estorno aprovado no valor de {valor}. A devolução será feita para o mesmo meio de pagamento.",
    "TE-07": "Valor devolvido. O comprovante está disponível.",
    "TE-08": "Não foi possível aprovar o estorno. Motivo: {motivo}",
    "TE-09": "Se você não concorda, pode contestar em até 30 dias.",
    "TE-10": "Não conseguimos devolver o valor. Confira o dado de pagamento ou fale com o suporte.",
    "TE-11": "O prazo de devolução passou. Estamos escalando o caso e você será avisado da nova data.",
    "TE-12": "Existe um estorno em análise neste caso. Você poderá contratar de novo quando ele for concluído.",
    "TE-13": "Cancelamento após 7 dias: devolvemos o valor do período não usado, descontada a multa de 30% sobre esse residual.",
}
APOIO = "A devolução vai para o mesmo meio de pagamento usado na compra."


class TransicaoInvalida(Exception):
    pass


def reais(c: int) -> str:
    r, cc = divmod(int(c), 100)
    return f"{r} reais" + (f" e {cc} centavos" if cc else "")


def valor(gatilho: str, pago: int, coberto: int | None = None, lido: int | None = None) -> dict:
    """Regras 1 a 4 e 7: integral nos três gatilhos sem consumo; proporcional ao não usado, arredondado para cima."""
    if gatilho == "cancelamento":
        if not coberto or lido is None or not (0 <= lido <= coberto):
            raise ValueError("cobertura_invalida")
        residual = -(-int(pago) * (coberto - lido) // coberto)
        multa = residual * MULTA_CANCELAMENTO // 100  # multa arredondada para baixo: a favor do titular
        devolver = residual - multa
        return {"devolver": devolver, "memoria": {"valor_pago": int(pago), "periodo_coberto": coberto, "periodo_lido": lido, "residual": residual, "multa": multa,
                                                  "fracao_usada": f"{lido} de {coberto} dias", "fracao_devolvida": f"{coberto - lido} de {coberto} dias",
                                                  "conta": f"residual {reais(residual)} menos multa de 30% ({reais(multa)}) = {reais(devolver)}"}}
    if gatilho != "consumo_parcial":
        return {"devolver": int(pago), "memoria": None}
    if not coberto or lido is None or not (0 <= lido < coberto):
        raise ValueError("cobertura_invalida")
    devolver = -(-int(pago) * (coberto - lido) // coberto)  # teto em centavos: a favor do titular
    return {"devolver": devolver, "memoria": {"valor_pago": int(pago), "periodo_coberto": coberto, "periodo_lido": lido,
                                              "fracao_usada": f"{lido} de {coberto} meses", "fracao_devolvida": f"{coberto - lido} de {coberto} meses",
                                              "conta": f"{reais(pago)} × {coberto - lido} ÷ {coberto}, arredondado para cima = {reais(devolver)}"}}


def transicionar(e: dict, para: str, por: str, em: datetime, motivo: str | None = None) -> dict:
    de = e["estado"]
    if (de, para) not in TRANSICOES and not (para == "solicitado" and de != "concluido"):
        raise TransicaoInvalida(f"{de}->{para}")
    if para == "recusado" and not (motivo or "").strip():
        raise TransicaoInvalida("recusa_sem_motivo")
    return {"estado": para, "historico": list(e.get("historico") or []) + [{"de": de, "para": para, "por": por, "em": em, "motivo": motivo}]}


def prazo_analise(gatilho: str, pedido_em: datetime) -> datetime:
    return pedido_em + GATILHOS[gatilho]["analise"]


def prazo_devolucao(aprovado_em: datetime, forma: str | None) -> datetime:
    return aprovado_em + (timedelta(days=60) if forma == "CREDIT_CARD" else timedelta(days=CREDITO_DIAS))  # cartão: dois ciclos de fatura


def arrependimento_ok(compra_em: datetime, agora: datetime) -> bool:
    return agora - compra_em <= timedelta(days=DESISTENCIA_DIAS)


def contestacao_ok(recusado_em: datetime, agora: datetime) -> bool:
    return agora - recusado_em <= timedelta(days=CONTESTACAO_DIAS)


def acompanhamento(e: dict) -> dict:
    """Texto literal do acompanhamento: título, estado, valor, prazo, motivo e ações."""
    prazo = e.get("devolucao_ate") or e.get("analise_ate")
    return {"titulo": "Estorno do serviço", "estado": ESTADOS[e["estado"]],
            "valor": f"Valor pago {reais(e['valor_pago'])}. {'Valor devolvido' if e['estado'] == 'concluido' else 'Valor a devolver'} {reais(e['valor_devolver'])}.",
            "prazo": f"Previsão de devolução até {prazo.strftime('%d/%m/%Y')}." if prazo and e["estado"] not in ("concluido", "recusado") else None,
            "motivo": e.get("motivo_texto"), "acao_primaria": "Ver comprovante" if e["estado"] == "concluido" else None,
            "acao_secundaria": "Contestar" if e["estado"] == "recusado" else ("Atualizar dados de pagamento" if e["estado"] == "falhou" else None),
            "apoio": APOIO, "aviso": TEXTOS["TE-11"] if e.get("escalado") and e["estado"] not in ("concluido", "recusado") else
            TEXTOS["TE-10"] if e["estado"] == "falhou" else TEXTOS["TE-09"] if e["estado"] == "recusado" else None}
