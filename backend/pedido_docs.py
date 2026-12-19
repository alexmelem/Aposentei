"""Pedido de documentos ao cliente: passo a passo de cada item (dez/2026).
O escritório escolhe o que pedir; o cliente recebe um link com o passo a passo e envia os arquivos pela página."""
from __future__ import annotations

import secrets

DIAS = 30

# kind -> (rótulo, passo a passo em tom sugestivo, precisa de arquivo?)
PASSOS = {
    "cnis": ("Extrato do INSS (CNIS)", ["Entre no aplicativo ou no site Meu INSS com a sua conta gov.br.",
             "Toque em \"Extrato de Contribuição (CNIS)\".", "Escolha \"Baixar PDF\" e envie o arquivo aqui."], True),
    "ctps": ("Carteira de Trabalho", ["Se for a carteira digital: abra o app Carteira de Trabalho Digital, entre em \"Contratos\" e salve em PDF.",
             "Se for a de papel: fotografe a página da foto, a de qualificação e todas as páginas com contratos.", "Envie os arquivos aqui."], True),
    "rg_cpf": ("Documento com foto e CPF", ["Fotografe a frente e o verso do RG ou da CNH, num lugar claro e sem reflexo.", "Envie as fotos aqui."], True),
    "residencia": ("Comprovante de residência", ["Pode ser conta de luz, água, telefone ou internet dos últimos 3 meses.", "Fotografe ou baixe o PDF e envie aqui."], True),
    "ppp": ("PPP (Perfil Profissiográfico)", ["Peça o PPP ao RH de cada empresa em que trabalhou com risco (barulho, calor, produtos químicos).",
            "A empresa é obrigada a entregar. Envie o PDF ou as fotos aqui."], True),
    "ltcat": ("LTCAT (Laudo Técnico)", ["Peça o laudo técnico ao RH junto com o PPP.", "Envie o arquivo aqui."], True),
    "laudos": ("Laudos médicos e exames", ["Junte os laudos, receitas e exames mais recentes, com CID quando houver.", "Fotografe ou baixe e envie aqui."], True),
    "procuracao": ("Procuração e contrato assinados", ["Assine a procuração e o contrato que enviamos (pode ser pelo gov.br, em \"Assinar documento\").", "Envie os arquivos assinados aqui."], True),
    "procuracao_ecac": ("Procuração eletrônica no e-CAC", [
        "Entre no e-CAC (cav.receita.fazenda.gov.br) com a sua conta gov.br nível prata ou ouro.",
        "Abra \"Senhas e Procurações\" e depois \"Cadastro, Consulta e Cancelamento - Procuração para e-CAC\".",
        "Toque em \"Cadastrar Procuração\" e informe o CPF ou CNPJ do procurador: {procurador}.",
        "Marque os serviços (sugestão: \"Todos os serviços\") e escolha a validade (sugestão: 5 anos).",
        "Confirme. Quando terminar, toque em \"Já fiz\" aqui embaixo para nos avisar."], False),
}


PASSOS.update({
    "contrato_social": ("Contrato social e alterações", ["Junte o contrato social e a última alteração registrada na Junta Comercial.", "Envie o PDF aqui."], True),
    "cartao_cnpj": ("Cartão CNPJ", ["Emita o cartão no site da Receita (solucoes.receita.fazenda.gov.br, \"Emissão de Comprovante de Inscrição e de Situação Cadastral\").", "Salve em PDF e envie aqui."], True),
    "certificado_digital": ("Certificado digital A1", ["Localize o arquivo do certificado (.pfx ou .p12) no computador onde ele foi instalado.", "Envie o arquivo pelo canal seguro que combinamos com você. A senha nunca vai por aqui."], False),
    "extratos": ("Extratos bancários do mês", ["Entre no aplicativo do banco e baixe o extrato do mês em PDF ou OFX.", "Envie aqui um arquivo por conta."], True),
    "notas_fiscais": ("Notas fiscais do mês", ["Junte as notas de compra e de venda do mês (PDF).", "Envie aqui. Pode mandar várias, uma de cada vez."], True),
    "folha": ("Dados da folha do mês", ["Informe admissões, demissões, férias, faltas e horas extras do mês.", "Pode enviar uma planilha ou foto da lista aqui."], True),
    "alvara": ("Alvará de funcionamento", ["Baixe o alvará no site da prefeitura ou fotografe o documento.", "Envie aqui."], True),
})

# dez/2026: documentos próprios de cada benefício previdenciário (balões do advogado)
PASSOS.update({
    "certidao_obito": ("Certidão de óbito", ["Fotografe ou baixe a certidão de óbito de quem faleceu (cartório ou site do registro civil).", "Envie aqui."], True),
    "prova_uniao": ("Prova de casamento ou união estável", ["Envie a certidão de casamento ou, na união estável, ao menos 2 provas: conta conjunta, comprovante do mesmo endereço, filhos em comum, plano de saúde ou declaração de IR.", "Envie os arquivos aqui."], True),
    "docs_dependentes": ("Documentos dos dependentes", ["Envie RG/CPF ou certidão de nascimento de cada filho ou dependente.", "Envie aqui."], True),
    "docs_rurais": ("Provas do trabalho rural", ["Junte o que tiver: notas do produtor, ITR, contrato de arrendamento, declaração do sindicato, certidões com a profissão de lavrador.", "Envie os arquivos aqui."], True),
    "magisterio": ("Declaração do tempo de magistério", ["Peça à escola ou à secretaria de educação a declaração de que deu aulas na educação básica, com os períodos.", "Envie aqui."], True),
    "laudo_deficiencia": ("Laudos da deficiência", ["Junte laudos e relatórios que mostrem a deficiência, o início e o grau (CID e limitações do dia a dia).", "Envie aqui."], True),
    "cat": ("CAT ou boletim do acidente", ["Envie a Comunicação de Acidente de Trabalho (CAT) ou o boletim de ocorrência do acidente.", "Envie aqui."], True),
    "atestado_afastamento": ("Atestado de afastamento", ["Envie o atestado médico com o período de afastamento e o CID.", "Envie aqui."], True),
    "certidao_nascimento": ("Certidão de nascimento ou termo de adoção", ["Envie a certidão de nascimento do bebê ou o termo de guarda/adoção.", "Envie aqui."], True),
    "carta_inss": ("Carta ou decisão do INSS", ["No Meu INSS, abra \"Consultar pedidos\", escolha o pedido e baixe a carta de decisão (indeferimento ou concessão).", "Envie o PDF aqui."], True),
    "protocolo_inss": ("Comprovante do pedido no INSS", ["No Meu INSS, abra \"Consultar pedidos\" e baixe o comprovante com o número do protocolo e a data.", "Envie aqui."], True),
    "carta_concessao": ("Carta de concessão do benefício", ["No Meu INSS, baixe a carta de concessão e o histórico de créditos do benefício.", "Envie aqui."], True),
})

# o que cada perfil costuma pedir (o espaço pode editar o texto e criar modelos próprios)
PERFIL = {
    "escritorio": ["cnis", "ctps", "rg_cpf", "residencia", "ppp", "ltcat", "laudos", "procuracao", "procuracao_ecac"],
    "contabil": ["contrato_social", "cartao_cnpj", "rg_cpf", "residencia", "certificado_digital", "extratos", "notas_fiscais", "folha", "alvara", "procuracao", "procuracao_ecac"],
    "empresa": ["rg_cpf", "residencia", "ctps", "cartao_cnpj", "contrato_social", "notas_fiscais", "procuracao"],
}


def opcoes(kind: str, modelos: list) -> list:
    """Itens do perfil com os modelos do espaço por cima (texto editado ou modelo novo)."""
    por = {m["kind"]: m for m in modelos}
    out = []
    for k in PERFIL.get(kind, PERFIL["escritorio"]):
        rot, passos, arq = PASSOS[k]
        m = por.pop(k, None)
        out.append({"kind": k, "rotulo": (m or {}).get("rotulo") or rot, "passos": (m or {}).get("passos") or passos, "arquivo": arq, "editado": bool(m), "proprio": False})
    for m in por.values():
        out.append({"kind": m["kind"], "rotulo": m["rotulo"], "passos": m["passos"], "arquivo": m.get("arquivo", True), "editado": True, "proprio": True})
    return out


def novo_token() -> str:
    return secrets.token_urlsafe(24)


def itens(kinds: list, procurador: str, ops: list) -> list:
    por = {o["kind"]: o for o in ops}
    for k in kinds:  # documentos próprios dos balões previdenciários que não estão na lista padrão do perfil
        if k not in por and k in PASSOS:
            por[k] = {"rotulo": PASSOS[k][0], "passos": PASSOS[k][1], "arquivo": PASSOS[k][2]}
    return [{"kind": k, "rotulo": por[k]["rotulo"], "passos": [p.replace("{procurador}", procurador or "informado pelo escritório") for p in por[k]["passos"]],
             "arquivo": por[k]["arquivo"], "feito": False} for k in kinds if k in por]


def texto_whatsapp(cliente: str, espaco: str, url: str, lista: list) -> str:
    itens_txt = "\n".join(f"• {i['rotulo']}" for i in lista)
    return (f"Olá, {cliente}! Aqui é do {espaco}. Para seguir com o seu atendimento, precisamos de:\n{itens_txt}\n\n"
            f"Neste link tem o passo a passo de cada um e você pode enviar por lá mesmo: {url}\nO link vale {DIAS} dias.")
