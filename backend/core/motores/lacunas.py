from __future__ import annotations
from datetime import date
EC20 = {"data_marco": date(1998, 12, 16), "pedagio": 0.40,
        "idade": {"H": 53, "M": 48}, "tempo_base": {"H": 30, "M": 25}}
EC41 = {"data_marco": date(2003, 12, 31), "pedagio": 0.20,
        "idade": {"H": 53, "M": 48}, "contribuicao": {"H": 35, "M": 30},
        "servico_publico": 20, "no_cargo": 5}
EC47 = {"contribuicao": {"H": 35, "M": 30}, "servico_publico": 25, "carreira": 15,
        "no_cargo": 5, "idade_base": {"H": 54, "M": 49}, "CONFERIR": True}
PCD = {"grave": {"H": 25, "M": 20}, "moderada": {"H": 29, "M": 24}, "leve": {"H": 33, "M": 28},
       "idade": {"H": 60, "M": 55}}
CONVERSAO = {25: {"H": 1.40, "M": 1.20}, 20: {"H": 1.75, "M": 1.50}, 15: {"H": 2.33, "M": 2.00}}
CORTE_ESPECIAL = date(2019, 11, 13)
def proporcional_ec20(sexo, nascimento, tempo_em_1998, tempo_hoje, hoje=None) -> dict:
    hoje = hoje or date.today()
    idade = (hoje - nascimento).days / 365.25
    idade_em_1998 = (EC20["data_marco"] - nascimento).days / 365.25
    falta = max(0.0, EC20["tempo_base"][sexo] - tempo_em_1998)
    exigido = EC20["tempo_base"][sexo] + falta * EC20["pedagio"]
    cumpre = idade >= EC20["idade"][sexo] and tempo_hoje >= exigido
    excedente = max(0.0, tempo_hoje - EC20["tempo_base"][sexo])
    coeficiente = min(1.0, 0.70 + 0.05 * int(excedente))
    return {"regra": "EC 20/1998 proporcional", "cumpre": cumpre,
            "idade": round(idade, 1), "idade_em_1998": round(idade_em_1998, 1),
            "tempo_exigido": round(exigido, 1), "coeficiente": coeficiente,
            "direito_adquirido": idade_em_1998 >= EC20["idade"][sexo] - 1}
def servidor_ec41(sexo, nascimento, tempo_publico_1998, tempo_contribuicao,
                  anos_servico_publico, anos_no_cargo, hoje=None) -> dict:
    hoje = hoje or date.today()
    idade = (hoje - nascimento).days / 365.25
    falta = max(0.0, EC41["contribuicao"][sexo] - tempo_publico_1998)
    exigido = EC41["contribuicao"][sexo] + falta * EC41["pedagio"]
    cumpre = (idade >= EC41["idade"][sexo] and tempo_contribuicao >= exigido
              and anos_servico_publico >= EC41["servico_publico"]
              and anos_no_cargo >= EC41["no_cargo"])
    return {"regra": "EC 41/2003 art. 2", "cumpre": cumpre, "integral": True,
            "paridade": True, "tempo_exigido": round(exigido, 1), "idade": round(idade, 1)}
def servidor_ec47(sexo, tempo_contribuicao, anos_servico_publico, anos_carreira,
                  anos_no_cargo, idade) -> dict:
    base = EC47["contribuicao"][sexo]
    reducao = max(0.0, tempo_contribuicao - base)
    idade_exigida = max(EC47["idade_base"][sexo] - reducao, 0)
    cumpre = (tempo_contribuicao >= base
              and anos_servico_publico >= EC47["servico_publico"]
              and anos_carreira >= EC47["carreira"]
              and anos_no_cargo >= EC47["no_cargo"]
              and idade >= idade_exigida)
    return {"regra": "EC 47/2005 art. 3", "cumpre": cumpre, "integral": True,
            "paridade": True, "idade_exigida": round(idade_exigida, 1),
            "conferir_parametros": True}
def converter_especial(anos_especial: int, sexo: str) -> dict:
    chave = max((k for k in CONVERSAO if anos_especial >= k), default=None)
    if chave is None:
        return {"regra": "conversao especial", "aplicavel": False,
                "motivo": "menos de 15 anos"}
    fator = CONVERSAO[chave][sexo]
    return {"regra": "conversao especial", "aplicavel": True,
            "anos_especial": anos_especial, "fator": fator,
            "equivalente_comum": round(anos_especial * fator, 1),
            "corte": CORTE_ESPECIAL.isoformat(),
            "aviso": "Somente o periodo ate 13/11/2019 e convertivel."}
def pcd_misto(grau, tempo_pcd, tempo_comum, sexo, idade) -> dict:
    exigido = PCD[grau][sexo]
    total = tempo_pcd + tempo_comum
    cumpre = total >= exigido and idade >= PCD["idade"][sexo]
    return {"regra": "PCD " + grau + " + tempo comum", "cumpre": cumpre,
            "total": round(total, 1), "exigido": exigido,
            "idade_exigida": PCD["idade"][sexo], "conferir_parametros": True,
            "aviso": "Periodos concomitantes nao podem ser somados duas vezes."}
def valida() -> list:
    erros = []
    for sexo in ("H", "M"):
        if proporcional_ec20(sexo, date(1965, 1, 1), 30, 60)["coeficiente"] > 1:
            erros.append("coeficiente_acima_de_100:" + sexo)
        if not (0 < CONVERSAO[25][sexo] <= CONVERSAO[15][sexo]):
            erros.append("fator_conversao_invalido:" + sexo)
    for grau in ("grave", "moderada", "leve"):
        if PCD[grau]["H"] <= 0:
            erros.append("pcd_invalido:" + grau)
    return erros
