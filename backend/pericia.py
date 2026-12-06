"""Preparação para a perícia do INSS: roteiro do que levar, como se preparar e o que fazer depois, conforme o tipo de benefício."""
from datetime import date

TIPOS = {
    "temporaria": "Benefício por incapacidade temporária (auxílio-doença)",
    "permanente": "Aposentadoria por incapacidade permanente (invalidez)",
    "acidente": "Auxílio-acidente ou benefício por acidente de trabalho",
    "bpc": "BPC/LOAS da pessoa com deficiência",
}


def roteiro(tipo: str, condicao: str, tem_laudo: bool, data_pericia: date | None, hoje: date, trabalho: str = "") -> dict:
    levar = ["Documento oficial com foto e CPF", "Carteira de trabalho e/ou carnês de contribuição (se tiver)",
             "Laudo médico recente (de preferência dos últimos 30 dias) com o diagnóstico, o CID, o tempo estimado de afastamento, a assinatura e o CRM do médico",
             "Exames que comprovam a condição (imagem, laboratório, laudos de especialista), do mais recente ao mais antigo",
             "Receitas e comprovantes de tratamento (fisioterapia, terapia, internação, cirurgia)", "Atestados anteriores e o histórico do tratamento"]
    if tipo == "acidente":
        levar += ["CAT (Comunicação de Acidente de Trabalho) ou boletim de ocorrência", "Prontuário do primeiro atendimento após o acidente"]
    if tipo == "bpc":
        levar += ["Comprovante de inscrição no CadÚnico atualizado", "Relatórios da escola, do CRAS ou de terapeutas sobre as barreiras do dia a dia"]
    if tipo in ("temporaria", "permanente"):
        levar.append("Descrição da sua função no trabalho (o que você faz e o esforço que exige)" + (f": {trabalho}" if trabalho else ""))
    preparo = ["Chegue 30 minutos antes; se a perícia for presencial, leve um acompanhante se precisar de ajuda.",
               "Organize os papéis por data em uma pasta e leve cópias; o perito pode ficar com alguma.",
               "Explique com suas palavras o que você não consegue mais fazer no trabalho e em casa, com exemplos do dia a dia.",
               "Fale a verdade, sem aumentar nem diminuir: diga como está nos dias bons e nos dias ruins.",
               "Leve a lista dos remédios que usa, com a dose; tome os remédios normalmente no dia.",
               "Se a condição piorou depois do laudo, peça ao médico um relatório novo antes da perícia."]
    if not tem_laudo:
        preparo.insert(0, "Sem laudo, a chance de negativa é alta: marque consulta e peça ao médico um laudo com CID, limitações, tempo de afastamento, data, assinatura e CRM.")
    perguntas = ["Qual é o seu trabalho e o que ele exige do corpo?", "Desde quando você tem os sintomas e quando parou de trabalhar?",
                 "Quais tratamentos já fez e quais faz hoje?", "O que você consegue e o que não consegue fazer sozinho?"]
    depois = ["O resultado sai no Meu INSS (Consultar pedidos) e na carta. Guarde o número do pedido.",
              "Se for negado, você tem 30 dias da ciência para recorrer. O app monta o recurso guiado.",
              "Se for concedido por prazo certo e você ainda não melhorou, peça a prorrogação nos 15 dias antes do fim do benefício."]
    dias = (data_pericia - hoje).days if data_pericia else None
    agenda = None
    if dias is not None:
        agenda = "A perícia já passou." if dias < 0 else "A perícia é hoje: revise a lista e leve tudo." if dias == 0 else (
            f"Faltam {dias} dias. " + ("Dá tempo de pedir um laudo novo ao médico." if dias >= 7 else "Separe os documentos hoje mesmo."))
    return {"tipo": TIPOS.get(tipo, tipo), "condicao": condicao[:200], "levar": levar, "preparo": preparo, "perguntas": perguntas, "depois": depois, "agenda": agenda,
            "aviso": "Roteiro de orientação: não substitui a avaliação do seu médico nem a análise de um advogado."}
