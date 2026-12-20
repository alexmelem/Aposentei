"""NF-e (modelo 55) e NFC-e (65) guiadas: o formulário simples vira o JSON da ACBr (layout SEFAZ 4.00). Simples Nacional (CSOSN 102).
Também lê um XML de NF-e para sugerir destinatário e itens (autopreenchimento só quando o usuário pede)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

UF_COD = {"RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17", "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25",
          "PE": "26", "AL": "27", "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41", "SC": "42", "RS": "43", "MS": "50",
          "MT": "51", "GO": "52", "DF": "53"}
PAGAMENTOS = {"01": "Dinheiro", "03": "Cartão de crédito", "04": "Cartão de débito", "15": "Boleto", "17": "PIX", "99": "Outros"}


def _dig(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


def _r(v: float) -> float:
    return round(float(v or 0) + 1e-9, 2)


def montar(modelo: int, emit: dict, numero: int, agora_iso: str, f: dict, producao: bool) -> dict:
    """f: natureza, consumidor_final, destinatario{nome,documento,email,logradouro,numero,bairro,codigo_municipio,municipio,uf,cep}, itens[{codigo,descricao,ncm,cfop,unidade,quantidade,valor_unitario}], pagamento{forma}."""
    itens, det = f["itens"], []
    for n, i in enumerate(itens, 1):
        q, vu = float(i["quantidade"]), float(i["valor_unitario"])
        det.append({"nItem": n, "prod": {"cProd": str(i.get("codigo") or n), "cEAN": "SEM GTIN", "xProd": i["descricao"][:120], "NCM": _dig(i["ncm"]), "CFOP": _dig(i["cfop"]),
                                         "uCom": i.get("unidade") or "UN", "qCom": q, "vUnCom": vu, "vProd": _r(q * vu), "cEANTrib": "SEM GTIN", "uTrib": i.get("unidade") or "UN",
                                         "qTrib": q, "vUnTrib": vu, "indTot": 1},
                    "imposto": {"ICMS": {"ICMSSN102": {"orig": 0, "CSOSN": "102"}}, "PIS": {"PISOutr": {"CST": "99", "vBC": 0, "pPIS": 0, "vPIS": 0}},
                                "COFINS": {"COFINSOutr": {"CST": "99", "vBC": 0, "pCOFINS": 0, "vCOFINS": 0}}}})
    total = _r(sum(d["prod"]["vProd"] for d in det))
    zeros = {k: 0 for k in ("vBC", "vICMS", "vICMSDeson", "vFCP", "vBCST", "vST", "vFCPST", "vFCPSTRet", "vFrete", "vSeg", "vDesc", "vII", "vIPI", "vIPIDevol", "vPIS", "vCOFINS", "vOutro")}
    d = f.get("destinatario") or {}
    doc = _dig(d.get("documento"))
    inf = {"versao": "4.00",
           "ide": {"cUF": UF_COD[emit["uf"]], "natOp": (f.get("natureza") or "Venda de mercadoria")[:60], "mod": modelo, "serie": int(emit.get("serie_nfe") or 1), "nNF": numero, "dhEmi": agora_iso,
                   "tpNF": 1, "idDest": 1 if not d.get("uf") or d.get("uf") == emit["uf"] else 2, "cMunFG": emit["codigo_municipio"], "tpImp": 1 if modelo == 55 else 4, "tpEmis": 1,
                   "finNFe": 1, "indFinal": 1 if f.get("consumidor_final", True) else 0, "indPres": 1, "procEmi": 0, "verProc": "Aposentei 1.0"},
           "emit": {"CNPJ": emit["cnpj"], "xNome": emit.get("nome") or emit.get("nome_razao_social") or "", **({"IE": _dig(emit["ie"])} if emit.get("ie") else {}), "CRT": 1,
                    "enderEmit": {"xLgr": emit["logradouro"], "nro": emit["numero"], "xBairro": emit["bairro"], "cMun": emit["codigo_municipio"], "xMun": emit.get("municipio") or "",
                                  "UF": emit["uf"], "CEP": emit["cep"], "cPais": "1058", "xPais": "Brasil"}},
           "det": det, "total": {"ICMSTot": {**zeros, "vProd": total, "vNF": total}}, "transp": {"modFrete": 9},
           "pag": {"detPag": [{"tPag": (f.get("pagamento") or {}).get("forma") or "01", "vPag": total}]}}
    if doc:
        dest = {("CNPJ" if len(doc) == 14 else "CPF"): doc, "xNome": (d.get("nome") or "")[:60], "indIEDest": 9, **({"email": d["email"]} if d.get("email") else {})}
        if d.get("logradouro") and d.get("codigo_municipio"):
            dest["enderDest"] = {"xLgr": d["logradouro"], "nro": d.get("numero") or "S/N", "xBairro": d.get("bairro") or "", "cMun": d["codigo_municipio"], "xMun": d.get("municipio") or "",
                                 "UF": d.get("uf") or emit["uf"], "CEP": _dig(d.get("cep")), "cPais": "1058", "xPais": "Brasil"}
        inf["dest"] = dest
    return {"ambiente": "producao" if producao else "homologacao", "infNFe": inf}


def conferir(modelo: int, f: dict) -> list:
    """Avisos em tom sugestivo antes de emitir (lista vazia = pronto)."""
    av = []
    if not f.get("itens"):
        av.append("Inclua pelo menos um item.")
    for n, i in enumerate(f.get("itens") or [], 1):
        if len(_dig(i.get("ncm"))) != 8:
            av.append(f"Item {n}: o NCM tem 8 números (veja na nota de compra do produto).")
        if len(_dig(i.get("cfop"))) != 4:
            av.append(f"Item {n}: o CFOP tem 4 números (venda dentro do estado costuma ser 5102).")
        if float(i.get("quantidade") or 0) <= 0 or float(i.get("valor_unitario") or 0) <= 0:
            av.append(f"Item {n}: confira a quantidade e o valor.")
    d = f.get("destinatario") or {}
    if modelo == 55:
        if len(_dig(d.get("documento"))) not in (11, 14):
            av.append("A NF-e pede o CPF ou CNPJ de quem compra.")
        if not (d.get("logradouro") and re.fullmatch(r"\d{7}", str(d.get("codigo_municipio") or ""))):
            av.append("A NF-e pede o endereço de quem compra, com o código IBGE do município (7 números).")
    return av


def ler_xml(texto: str) -> dict:
    """Lê uma NF-e (XML) e devolve sugestões de destinatário e itens."""
    try:
        if "<!DOCTYPE" in (texto if isinstance(texto, str) else texto.decode("utf-8", "ignore")).upper() or "<!ENTITY" in str(texto).upper():
            raise ValueError("xml com DTD")  # NF-e não usa DTD: recusa entidades (proteção contra XML malicioso)
        raiz = ET.fromstring(texto.encode("utf-8") if isinstance(texto, str) else texto)
    except ET.ParseError:
        raise ValueError("xml_invalido")
    def acha(no, nome):
        return next((x for x in no.iter() if x.tag.split("}")[-1] == nome), None)
    def txt(no, nome):
        x = acha(no, nome) if no is not None else None
        return (x.text or "").strip() if x is not None and x.text else ""
    inf = acha(raiz, "infNFe")
    if inf is None:
        raise ValueError("xml_sem_nfe")
    dest = acha(inf, "dest")
    end = acha(dest, "enderDest") if dest is not None else None
    sug = {"destinatario": {"nome": txt(dest, "xNome"), "documento": txt(dest, "CNPJ") or txt(dest, "CPF"), "email": txt(dest, "email"),
                            "logradouro": txt(end, "xLgr"), "numero": txt(end, "nro"), "bairro": txt(end, "xBairro"), "codigo_municipio": txt(end, "cMun"),
                            "municipio": txt(end, "xMun"), "uf": txt(end, "UF"), "cep": txt(end, "CEP")} if dest is not None else {},
           "natureza": txt(acha(inf, "ide"), "natOp"), "itens": []}
    emit, ide, tot, dup = acha(inf, "emit"), acha(inf, "ide"), acha(inf, "ICMSTot"), acha(inf, "dup")
    sug["nota"] = {"chave": (inf.get("Id") or "").replace("NFe", ""), "numero": txt(ide, "nNF"), "emissao": (txt(ide, "dhEmi") or txt(ide, "dEmi"))[:10],
                   "emitente": {"nome": txt(emit, "xNome"), "documento": txt(emit, "CNPJ") or txt(emit, "CPF")},
                   "total": float(txt(tot, "vNF") or 0), "vencimento": txt(dup, "dVenc") if dup is not None else ""}
    for det in (x for x in inf.iter() if x.tag.split("}")[-1] == "det"):
        p = acha(det, "prod")
        sug["itens"].append({"codigo": txt(p, "cProd"), "descricao": txt(p, "xProd"), "ncm": txt(p, "NCM"), "cfop": txt(p, "CFOP"), "unidade": txt(p, "uCom") or "UN",
                             "quantidade": float(txt(p, "qCom") or 0), "valor_unitario": float(txt(p, "vUnCom") or 0)})
    return sug
