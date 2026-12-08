"""Modelo de pedido pronto para o cliente entregar ao RH (DTC e DTS) ou ao instituto de previdência do servidor (CTC)."""
from datetime import date

TIPOS = {
    "dtc": "Pedido de DTC e DTS (prefeitura ou órgão público, tempo com INSS)",
    "ctc": "Pedido de CTC (servidor concursado, regime próprio)",
}


def _txt(v) -> str:
    return str(v or "").strip()


def montar(d: dict, nome: str, cpf: str, hoje: date) -> dict:
    tipo = d.get("tipo") if d.get("tipo") in TIPOS else "dtc"
    orgao = _txt(d.get("orgao")) or "[nome do órgão ou da prefeitura]"
    cargo = _txt(d.get("cargo")) or "[cargo]"
    mat = _txt(d.get("matricula"))
    pis = _txt(d.get("pis"))
    ini, fim = _txt(d.get("inicio")) or "[data de entrada]", _txt(d.get("fim")) or "[data de saída]"
    if fim.lower() in ("atual", "hoje", "até hoje", "ate hoje"):
        fim = "hoje"
    cidade = _txt(d.get("cidade")) or "[cidade]"
    ident = f"{nome or '[seu nome completo]'}, CPF {cpf or '[CPF]'}" + (f", PIS/PASEP {pis}" if pis else "") + (f", matrícula {mat}" if mat else "")
    if tipo == "dtc":
        dest = f"Ao Setor de Recursos Humanos (Gestão de Pessoas) — {orgao}"
        corpo = [
            f"Eu, {ident}, que trabalhei neste órgão no cargo de {cargo}, de {ini} até {fim}, com contribuição para o Regime Geral de Previdência Social (INSS), venho requerer:",
            "1) a Declaração de Tempo de Contribuição ao RGPS (DTC), no modelo do Anexo IV da Instrução Normativa PRES/INSS nº 128/2022, com todos os períodos trabalhados e as remunerações de cada mês;",
            "2) a Declaração de Tempo de Serviço (DTS), com o cargo, as datas de admissão e de saída, as faltas, licenças e afastamentos de cada período.",
            "Peço que os documentos sejam assinados pelo responsável, com nome, cargo e matrícula, e com o CNPJ do órgão, para apresentação ao INSS no pedido de benefício.",
        ]
    else:
        parte = _txt(d.get("parte_anos"))
        dest = f"Ao Instituto de Previdência do Servidor (Regime Próprio) — {orgao}"
        corpo = [
            f"Eu, {ident}, servidor(a) efetivo(a) no cargo de {cargo}, de {ini} até {fim}, venho requerer a emissão da Certidão de Tempo de Contribuição (CTC) "
            "para averbação no Regime Geral de Previdência Social (INSS), nos termos do art. 94 da Lei 8.213/1991 e da Portaria MTP nº 1.467/2022.",
            (f"Peço que a CTC certifique somente {parte} anos do período acima (emissão fracionada), mantendo o restante do tempo neste regime próprio."
             if parte else "Peço que a CTC certifique todo o período acima."),
            "Solicito que a certidão traga o tempo líquido em dias, as remunerações de contribuição e a homologação do responsável, e que informe os períodos já certificados antes, se houver.",
            "Declaro estar ciente de que o tempo certificado deixa de ser contado neste regime próprio.",
        ]
    paras = [dest, ""] + corpo + ["", "Peço deferimento.", "", f"{cidade}, {hoje.day:02d}/{hoje.month:02d}/{hoje.year}.", "", "____________________", nome or "[assinatura]"]
    return {"tipo": tipo, "titulo": TIPOS[tipo], "paragrafos": paras, "texto": "\n".join(paras)}
