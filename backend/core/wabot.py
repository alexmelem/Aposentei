"""Robô do WhatsApp com menu fixo (dez/2026): o escritório monta as perguntas; cada resposta pode responder, abrir um submenu
ou passar a conversa para a equipe (cria o contato no CRM na etapa/área escolhida e uma tarefa de retorno)."""
import re
from typing import Optional

ACOES = ("responder", "menu", "atendente")


def _op(titulo, acao, resposta="", area="", etapa="", filhos=None):
    return {"titulo": titulo, "acao": acao, "resposta": resposta, "area": area, "etapa": etapa, "filhos": filhos or []}


_FIM = "Certo! Já avisei a equipe e alguém vai continuar o seu atendimento por aqui. Nosso horário: {horario}."
PADRAO = {
    "escritorio": [
        _op("Benefício do INSS (aposentadoria, auxílio, BPC)", "menu", "Qual destes é o seu caso?", filhos=[
            _op("Aposentadoria", "atendente"), _op("Auxílio-doença ou incapacidade", "atendente"),
            _op("BPC/LOAS", "atendente"), _op("Pensão por morte", "atendente"), _op("Revisão de benefício", "atendente")]),
        _op("Já sou cliente: andamento do meu processo", "atendente"),
        _op("Enviar documentos", "responder", "Pode enviar fotos ou PDFs dos documentos por aqui mesmo. Assim que recebermos, a equipe confere e avisa se faltar algo."),
        _op("Endereço e horário", "responder", "Atendemos {horario}. Se preferir, marcamos uma conversa por ligação ou vídeo."),
        _op("Falar com a equipe", "atendente"),
    ],
    "contabil": [
        _op("Quero abrir empresa ou contratar a contabilidade", "atendente"),
        _op("Já sou cliente: guias, notas ou folha", "menu", "Sobre o que você precisa falar?", filhos=[
            _op("Segunda via de guia", "atendente"), _op("Nota fiscal", "atendente"), _op("Folha e funcionários", "atendente")]),
        _op("Enviar documentos do mês", "responder", "Pode enviar por aqui mesmo as notas, extratos e informações da folha. A equipe confere e avisa se faltar algo."),
        _op("Horário de atendimento", "responder", "Atendemos {horario}."),
        _op("Falar com a equipe", "atendente"),
    ],
    "empresa": [
        _op("Orçamento ou pedido", "atendente"),
        _op("Já sou cliente: acompanhar pedido", "atendente"),
        _op("Financeiro e boletos", "atendente"),
        _op("Horário de atendimento", "responder", "Atendemos {horario}."),
        _op("Falar com a equipe", "atendente"),
    ],
}


def padrao(kind: Optional[str]) -> dict:
    return {"ativo": False, "saudacao": "Olá, {nome}! Este é o atendimento automático do {escritorio}. Responda com o número da opção:",
            "opcoes": PADRAO.get(kind or "escritorio", PADRAO["escritorio"]), "msg_atendente": _FIM,
            "msg_invalida": "Não entendi. Responda só com o número de uma das opções:", "pausa_h": 12, "reinicio_h": 6}


def menu_txt(opcoes: list, raiz: bool) -> str:
    linhas = [f"{i + 1} - {o['titulo']}" for i, o in enumerate(opcoes)]
    if not raiz:
        linhas.append("0 - Voltar ao início")
    return "\n".join(linhas)


def escolher(opcoes: list, txt: str) -> Optional[int]:
    """Número da opção (aceita '2', '2.', 'opção 2') ou o título digitado; None se não reconhecer."""
    t = (txt or "").strip().lower()
    m = re.fullmatch(r"(?:op[cç][aã]o\s*)?(\d{1,2})[.)]?", t)
    if m:
        n = int(m.group(1)) - 1
        return n if 0 <= n < len(opcoes) else None
    for i, o in enumerate(opcoes):
        if t and t == o["titulo"].strip().lower():
            return i
    return None


def passo(cfg: dict, no: Optional[str], txt: str, invalidas: int) -> dict:
    """Decide a próxima resposta. no: None (início), 'raiz' ou o índice do submenu ('2').
    Devolve {texto, no, invalidas, atendente: opção|None, caminho: [títulos]}."""
    raiz = cfg.get("opcoes") or []
    if no is None:
        return {"texto": f"{cfg['saudacao']}\n\n{menu_txt(raiz, True)}", "no": "raiz", "invalidas": 0, "atendente": None, "caminho": []}
    if (txt or "").strip() == "0":
        return {"texto": menu_txt(raiz, True), "no": "raiz", "invalidas": 0, "atendente": None, "caminho": []}
    pai = raiz[int(no)] if no != "raiz" and no.isdigit() and int(no) < len(raiz) else None
    if pai is not None and not (pai.get("acao") == "menu" and pai.get("filhos")):  # o menu mudou enquanto a pessoa estava no submenu
        pai = None
    atuais = pai["filhos"] if pai else raiz
    i = escolher(atuais, txt)
    if i is None:
        if invalidas + 1 >= 3:  # três respostas que o robô não entende: passa para a equipe
            return {"texto": cfg["msg_atendente"], "no": no, "invalidas": 0, "atendente": pai or {"titulo": "Não escolheu opção", "area": "", "etapa": ""},
                    "caminho": [pai["titulo"]] if pai else []}
        return {"texto": f"{cfg['msg_invalida']}\n\n{menu_txt(atuais, pai is None)}", "no": no, "invalidas": invalidas + 1, "atendente": None, "caminho": []}
    op = atuais[i]
    caminho = ([pai["titulo"]] if pai else []) + [op["titulo"]]
    if op["acao"] == "menu" and op.get("filhos") and pai is None:
        return {"texto": ((op.get("resposta") or "").strip() + "\n\n" + menu_txt(op["filhos"], False)).strip(), "no": str(i), "invalidas": 0, "atendente": None, "caminho": caminho}
    if op["acao"] == "atendente":
        herda = {"area": op.get("area") or (pai or {}).get("area") or "", "etapa": op.get("etapa") or (pai or {}).get("etapa") or ""}
        return {"texto": (op.get("resposta") or "").strip() or cfg["msg_atendente"], "no": no, "invalidas": 0, "atendente": {**op, **herda}, "caminho": caminho}
    return {"texto": ((op.get("resposta") or "").strip() + "\n\nDigite 0 para voltar ao início.").strip(), "no": no, "invalidas": 0, "atendente": None, "caminho": caminho}
