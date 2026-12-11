"""Análise padronizada de tempo especial: CNIS, Carteira de Trabalho, PPP e LTCAT lidos juntos, sempre a favor do segurado.
Relatório fixo: requisito, documento, base legal, Cumprido/Não Cumprido e conclusão sobre a possibilidade do tempo especial.
No espaço do advogado sai também o parecer jurídico, como minuta para revisão do profissional."""

TRANSCREVE = ("Transcreva integralmente o texto deste documento previdenciário/trabalhista (CNIS, carteira de trabalho, PPP ou LTCAT), "
              "na ordem em que aparece, mantendo datas, nomes de empresas, cargos, setores, agentes nocivos, intensidades, técnicas, EPI, CA, "
              "responsáveis técnicos e assinaturas. Sem comentários.")

PROMPT = (
    "Você é um software de análise técnica de TEMPO ESPECIAL previdenciário. Recebe o texto do CNIS, da Carteira de Trabalho (CTPS), do(s) PPP(s) e do(s) LTCAT(s), "
    "quando houver, e a conferência técnica automática do PPP. Analise TODOS os documentos em conjunto, cruzando-os entre si. "
    "A análise é SEMPRE EM FAVOR DO SEGURADO (princípio in dubio pro misero e da proteção previdenciária): procure ativamente todos os pontos favoráveis — "
    "enquadramento por categoria profissional até 28/04/1995 (Decretos 53.831/64 e 83.080/79) pela função anotada na CTPS, agente nocivo acima do limite, "
    "agentes cancerígenos da LINACH (sem efeito do EPI), ruído (EPI não afasta — STF ARE 664.335/Tema 555), agentes biológicos (TNU Temas 205 e 211), "
    "habitualidade e permanência pela profissiografia, LTCAT que supre ou corrige falha do PPP, período de afastamento por auxílio-doença intercalado (Tema 998/STJ), "
    "vínculos da CTPS que faltam no CNIS, conversão de tempo especial em comum até 13/11/2019 (fator 1,4 homem / 1,2 mulher, art. 25 §2º EC 103/2019), "
    "direito adquirido e regras de transição (art. 21 da EC 103/2019). Nunca omita um ponto favorável; aponte também, com objetividade, o que é desfavorável e como superar. "
    "Base normativa: Lei 8.213/91 (arts. 57 e 58), Decreto 3.048/99 (arts. 64 a 70 e Anexo IV), EC 103/2019, IN PRES/INSS 128/2022 (arts. 262 a 300), "
    "Portaria DIRBEN/INSS 991/2022, NR-15, NR-09, NHO da Fundacentro, Tema 534/STJ, Tema 1.083/STJ, Tema 174/TNU, Tema 208/TNU, Tema 213/TNU. "
    "Cite a referência legal exata em cada item. Classifique cada item ISOLADAMENTE como 'Cumprido' ou 'Não Cumprido'. "
    "Responda SÓ JSON, neste formato fixo: "
    '{"segurado":"nome se aparecer","itens":[{"requisito":"...","documento":"CNIS|CTPS|PPP|LTCAT|Cruzamento","base_legal":"...","situacao":"Cumprido|Não Cumprido",'
    '"detalhe":"fato objetivo encontrado no documento","favoravel":"o que este item tem a favor do segurado ou como superar a falha"}],'
    '"periodos":[{"empresa":"...","inicio":"dd/mm/aaaa","fim":"dd/mm/aaaa","funcao":"...","agente":"agente nocivo ou categoria profissional","enquadramento":"código do decreto/anexo",'
    '"base_legal":"...","situacao":"Cumprido|Não Cumprido","meses":0,"prova":"documento que comprova","pendencia":"o que falta, se houver"}],'
    '"pontos_favoraveis":["ponto a favor do segurado, com a norma ou precedente"],'
    '"conclusao":{"possibilidade":"Possível|Possível em parte|Não possível com os documentos atuais","tempo_especial":"anos e meses reconhecíveis",'
    '"tempo_convertido":"acréscimo em tempo comum até 13/11/2019","fundamento":"texto corrido e objetivo","proximos_passos":["providência objetiva"]},'
    '"pedidos":{"empresa":["correção ou complemento do PPP/LTCAT que FAVORECE o segurado"],"inss":["inclusão ou acerto no CNIS que FAVORECE o segurado"]}}. '
    "Nos 'pedidos', peça à empresa e ao INSS SÓ as correções de divergências, omissões e inconsistências que levem ao MELHOR resultado para o segurado "
    "(mais tempo especial, mais tempo de contribuição, enquadramento reconhecido). Nunca peça correção de algo que já está a favor dele nem que possa reduzir o tempo ou afastar o enquadramento."
)

PARECER = (
    " Como o usuário é ADVOGADO, inclua também no mesmo JSON o campo 'parecer' — minuta de PARECER JURÍDICO para revisão do profissional, "
    "em linguagem técnico-jurídica, estruturada: "
    '"parecer":{"ementa":"...","relatorio":"síntese dos fatos e documentos","fundamentacao":["parágrafo com norma, súmula, tema repetitivo ou precedente"],'
    '"conclusao":"opinião fundamentada sobre o reconhecimento do tempo especial e a via (administrativa/judicial)","ressalvas":["ponto que o advogado deve conferir"]}. '
    "Não invente número de processo; se não tiver certeza de um precedente, marque 'conferir'."
)

PARECER_TEC = (
    " Inclua também no mesmo JSON o campo 'parecer' — PARECER TÉCNICO previdenciário sobre o tempo especial, em linguagem clara e objetiva, "
    "para o usuário baixar e guardar ou levar a um profissional: "
    '"parecer":{"ementa":"...","relatorio":"síntese dos documentos analisados","fundamentacao":["parágrafo com a norma aplicada a cada ponto"],'
    '"conclusao":"conclusão técnica sobre o reconhecimento do tempo especial","ressalvas":["ponto que precisa ser comprovado ou conferido"]}. '
    "Não é parecer jurídico: não indique estratégia processual."
)

AVISO = ("Análise técnica automática, feita a favor do segurado, a partir dos documentos enviados. Não substitui a decisão do INSS nem o trabalho de um advogado.")
AVISO_PARECER = "Minuta gerada por IA para revisão: o parecer só vale depois de conferido e assinado pelo advogado responsável."
AVISO_PARECER_TEC = "Parecer técnico gerado por IA a partir dos documentos enviados. Não é parecer jurídico e não substitui a decisão do INSS."

SIT = ("Cumprido", "Não Cumprido")
POSS = ("Possível", "Possível em parte", "Não possível com os documentos atuais")


def _s(v, n=1200) -> str:
    return str(v or "").strip()[:n]


def normalizar(out: dict, advogado: bool, tecnico: bool = False) -> dict:
    """Formato fixo do relatório: campos ausentes viram vazios e a situação só aceita Cumprido ou Não Cumprido."""
    def sit(v):
        return "Cumprido" if _s(v).lower().startswith("cumprido") else "Não Cumprido"
    itens = [{"requisito": _s(x.get("requisito"), 300), "documento": _s(x.get("documento"), 40) or "Cruzamento", "base_legal": _s(x.get("base_legal"), 300),
              "situacao": sit(x.get("situacao")), "detalhe": _s(x.get("detalhe")), "favoravel": _s(x.get("favoravel"))}
             for x in out.get("itens") or [] if isinstance(x, dict) and x.get("requisito")][:40]
    per = []
    for x in out.get("periodos") or []:
        if isinstance(x, dict):
            try:
                m = int(float(x.get("meses") or 0))
            except (TypeError, ValueError):
                m = 0
            per.append({k: _s(x.get(k), 300) for k in ("empresa", "inicio", "fim", "funcao", "agente", "enquadramento", "base_legal", "prova", "pendencia")}
                       | {"situacao": sit(x.get("situacao")), "meses": max(0, m)})
    c = out.get("conclusao") if isinstance(out.get("conclusao"), dict) else {"fundamento": _s(out.get("conclusao"))}
    poss = _s(c.get("possibilidade"), 60)
    poss = next((p for p in POSS if poss.lower().startswith(p.lower()[:12])), POSS[2] if not per else (POSS[0] if all(p["situacao"] == "Cumprido" for p in per) else POSS[1]))
    r = {"segurado": _s(out.get("segurado"), 120), "itens": itens, "periodos": per[:40],
         "pontos_favoraveis": [_s(p, 600) for p in out.get("pontos_favoraveis") or [] if _s(p)][:20],
         "conclusao": {"possibilidade": poss, "tempo_especial": _s(c.get("tempo_especial"), 80), "tempo_convertido": _s(c.get("tempo_convertido"), 80),
                       "fundamento": _s(c.get("fundamento"), 3000), "proximos_passos": [_s(p, 400) for p in c.get("proximos_passos") or [] if _s(p)][:8]},
         "pedidos": {k: [_s(p, 600) for p in ((out.get("pedidos") or {}).get(k) or []) if _s(p)][:10] for k in ("empresa", "inss")} if isinstance(out.get("pedidos"), dict) else {"empresa": [], "inss": []},
         "cumpridos": sum(1 for x in itens if x["situacao"] == "Cumprido"), "nao_cumpridos": sum(1 for x in itens if x["situacao"] != "Cumprido"),
         "meses_especiais": sum(p["meses"] for p in per if p["situacao"] == "Cumprido"), "aviso": AVISO}
    pa = out.get("parecer") if isinstance(out.get("parecer"), dict) else None
    if (advogado or tecnico) and pa:
        r["parecer"] = {"ementa": _s(pa.get("ementa"), 1500), "relatorio": _s(pa.get("relatorio"), 4000),
                        "fundamentacao": [_s(p, 2500) for p in pa.get("fundamentacao") or [] if _s(p)][:15],
                        "conclusao": _s(pa.get("conclusao"), 3000), "ressalvas": [_s(p, 600) for p in pa.get("ressalvas") or [] if _s(p)][:10],
                        "tipo": "juridico" if advogado else "tecnico", "aviso": AVISO_PARECER if advogado else AVISO_PARECER_TEC}
    return r
