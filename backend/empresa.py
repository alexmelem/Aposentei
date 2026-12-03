"""Etapa 15: perfil empresa. Auditoria por função (EX-01 a EX-24), guia de orientação em seis blocos (uma pergunta por tela,
com "não sei"), base de teses com dispositivo obrigatório e quarentena, conflitos de argumentação sem resolução automática,
cobertura da notificação ponto a ponto, desfechos sem percentual e entrega com aviso antes do download.

Perguntas e teses são PROVISÓRIAS até a base curada. Nenhum nome de trabalhador e nenhum diagnóstico no artefato da empresa.
"""
import re

import protocolos

BLOCOS = [
    {"bloco": 1, "titulo": "Empresa e atividade", "perguntas": ["Qual é a atividade principal do estabelecimento?", "Quantas pessoas trabalham no estabelecimento?"]},
    {"bloco": 2, "titulo": "Funções e setores", "perguntas": ["Quais funções existem em cada setor?", "Houve mudança de setor ou de processo no período?"]},
    {"bloco": 3, "titulo": "Agentes e medições", "perguntas": ["Há medição atualizada dos agentes do setor?", "Quem assina o laudo técnico?"]},
    {"bloco": 4, "titulo": "Proteção coletiva e individual", "perguntas": ["Há proteção coletiva instalada?", "A entrega de proteção individual é registrada?"]},
    {"bloco": 5, "titulo": "Documentação", "perguntas": ["O perfil profissiográfico é emitido no desligamento?", "Os programas de risco estão vigentes?"]},
    {"bloco": 6, "titulo": "Notificação recebida", "perguntas": ["Qual órgão enviou a notificação?", "Qual é o prazo indicado na notificação?"]},
]
NAO_SEI = "nao_sei"
TIPOS_CONFLITO = ("mesmo_fato_conclusoes_opostas", "dispositivo_revogado_x_vigente", "periodo_sobreposto", "prova_contraditoria",
                  "tese_principal_x_subsidiaria", "competencia_divergente")
DESFECHOS = ("acolhimento_total", "acolhimento_parcial", "nao_acolhimento", "arquivamento", "conversao_em_diligencia", "sem_decisao")
AVISO = "Este documento é apoio técnico de organização. A estratégia de defesa e a decisão são do profissional jurídico responsável."
SERVICOS_BENEFICIO = ("cnis", "ppp", "revisao", "pagamento", "simulacao", "beneficio", "aposentadoria")
_PROIBIDO = re.compile(r"\b(nome_trabalhador|nome_do_trabalhador|cid|diagnostico|diagnóstico)\b", re.I)
_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")


def guia_telas() -> list:
    """Uma pergunta por tela, sempre com a opção 'não sei'."""
    out = []
    for b in BLOCOS:
        for i, q in enumerate(b["perguntas"]):
            out.append({"id": f"B{b['bloco']}-{i + 1}", "bloco": b["bloco"], "titulo": b["titulo"], "pergunta": q, "opcoes_extra": [NAO_SEI], "provisorio": True})
    return out


def documento_guia(respostas: dict) -> dict:
    telas = guia_telas()
    itens = [{"id": t["id"], "pergunta": t["pergunta"], "resposta": respostas.get(t["id"]) or NAO_SEI,
              "situacao": "nao_verificavel" if (respostas.get(t["id"]) or NAO_SEI) == NAO_SEI else "respondido"} for t in telas]
    sanitizar(itens)
    return {"itens": itens, "entrega": {"ordem": ["aviso", "botao_download"], "aviso": AVISO}}


def sanitizar(obj) -> None:
    """Recusa nome de trabalhador, diagnóstico e CPF no artefato da empresa."""
    txt = repr(obj)
    if _PROIBIDO.search(txt) or _CPF.search(txt):
        raise ValueError("dado_do_trabalhador_no_artefato_da_empresa")


def auditoria(estados: dict) -> dict:
    return protocolos.avaliar("exposicao", estados)


def teses_citaveis(base: list) -> list:
    """Só tese vigente e com dispositivo; quarentena e item sem dispositivo nunca são citados."""
    return [t for t in base if t.get("status") == "vigente" and (t.get("dispositivo") or "").strip()]


def conflitos(selecionadas: list, pares: list) -> list:
    """pares da base: [{"a","b","tipo"}]. Lista o conflito e NÃO resolve (sem escolha automática)."""
    s = set(selecionadas)
    out = [{"teses": [p["a"], p["b"]], "tipo": p["tipo"], "resolucao": None} for p in pares if p["a"] in s and p["b"] in s]
    if any(c["tipo"] not in TIPOS_CONFLITO for c in out):
        raise ValueError("tipo_de_conflito_invalido")
    return out


def cobertura(pontos_notificacao: list, defesa: dict) -> list:
    """Mapa ponto a ponto: cada ponto da notificação com o item de defesa que o cobre ou 'sem_cobertura'."""
    return [{"ponto": p, "coberto_por": defesa.get(p), "situacao": "coberto" if defesa.get(p) else "sem_cobertura"} for p in pontos_notificacao]


def desfecho(tipo: str) -> dict:
    if tipo not in DESFECHOS:
        raise ValueError("desfecho_invalido")
    return {"desfecho": tipo}  # nenhum percentual de chance


def servico_de_beneficio(slug: str) -> bool:
    return any(k in (slug or "").lower() for k in SERVICOS_BENEFICIO)
