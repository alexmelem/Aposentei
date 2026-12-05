"""Resposta à exigência do INSS num recurso já protocolado: a IA lê o que foi pedido, o app cruza com os documentos já enviados
e monta o texto de resposta e o passo a passo. O texto se ajusta ao perfil (próprio titular ou profissional que o representa)."""
import json
import re

TIPOS = ("rg", "cpf", "cnis", "ctps", "ppp", "laudo", "carta_inss", "certidao_casamento", "comprovante", "declaracao", "procuracao", "outro")
PROMPT = ("Você lê uma carta ou tela de EXIGÊNCIA do INSS (pedido de documentos ou informações num processo). Responda SOMENTE JSON: "
          '{"resumo":"uma frase simples do que o INSS pediu","prazo_dias":30,"numero_processo":"","itens":[{"pedido":"o que foi pedido, em linguagem simples",'
          '"como_cumprir":"como o titular consegue cumprir","documento":"nome do documento","tipo":"' + "|".join(TIPOS) + '"}]}. '
          "Use null em prazo_dias se a carta não disser. Não invente itens que não estão na exigência.")
PRAZO_PADRAO = 30


def ler(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw or "", re.S)
    d = json.loads(m.group(0)) if m else {}
    itens = [{"pedido": str(x.get("pedido") or "")[:300], "como_cumprir": str(x.get("como_cumprir") or "")[:300], "documento": str(x.get("documento") or "")[:120],
              "tipo": x.get("tipo") if x.get("tipo") in TIPOS else "outro"} for x in d.get("itens") or [] if isinstance(x, dict) and x.get("pedido")][:12]
    pz = d.get("prazo_dias")
    return {"resumo": str(d.get("resumo") or "O INSS pediu documentos ou informações.")[:300], "prazo_dias": pz if isinstance(pz, int) and 1 <= pz <= 120 else None,
            "numero_processo": str(d.get("numero_processo") or "")[:60], "itens": itens}


def montar(d: dict, kinds: list | None, nome: str, profissional: bool, escritorio: str = "") -> dict:
    """kinds=None (escritório): não sabe o que o titular já enviou, então não marca nada como enviado."""
    for x in d["itens"]:
        x["ja_enviado"] = kinds is not None and (x["tipo"] in kinds or (x["tipo"] == "rg" and "cnh" in kinds))
    quem = (f"{nome or 'O(A) requerente'}, por seu(sua) representante{(' ' + escritorio) if escritorio else ''},") if profissional else f"Eu, {nome or 'titular do pedido'},"
    proc = f" no processo {d['numero_processo']}" if d.get("numero_processo") else ""
    linhas = [f"{quem} em atenção à exigência{proc}, {'apresenta' if profissional else 'apresento'} o que foi pedido:"]
    for i, x in enumerate(d["itens"], 1):
        linhas.append(f"{i}. {x['pedido']}: segue em anexo {x['documento'] or 'o documento correspondente'}"
                      + (" (já apresentado antes no processo; segue novamente para facilitar a análise)." if x["ja_enviado"] else "."))
    linhas.append(("Requer" if profissional else "Peço") + " que a análise do recurso continue com os documentos agora juntados.")
    prazo = d.get("prazo_dias") or PRAZO_PADRAO
    if profissional:
        passos = ["Entre no Meu INSS com a conta gov.br do titular ou pela Central de Serviços do INSS, se o escritório tiver acesso.",
                  "Abra “Consultar pedidos”, localize o recurso e toque em “Cumprir exigência”.",
                  "Cole o texto da resposta e anexe a procuração com cada documento da lista, em PDF.",
                  "Envie e guarde o comprovante; registre no caso a data do cumprimento.",
                  f"Cumpra dentro de {prazo} dias da ciência da exigência para o recurso não ser arquivado."]
    else:
        passos = ["Entre no Meu INSS (aplicativo ou meu.inss.gov.br) com a sua conta gov.br.",
                  "Toque em “Consultar pedidos” e abra o seu recurso.",
                  "Toque em “Cumprir exigência”.",
                  "No campo de texto, cole a resposta abaixo (botão Copiar).",
                  "Anexe cada documento da lista, um por um, em PDF ou foto legível.",
                  "Envie e anote o comprovante. O recurso volta para análise.",
                  f"Faça isso em até {prazo} dias, senão o recurso pode ser arquivado."]
    return {**d, "prazo_dias": prazo, "resposta": "\n".join(linhas), "passos": passos}
