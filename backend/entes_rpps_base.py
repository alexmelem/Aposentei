"""Base inicial dos regimes próprios (RPPS) por estado e municípios de exemplo.
Fonte: base enviada pelo cliente (dez/2026). Entra como "a conferir": a equipe revisa e corrige no painel (o que for editado lá não é sobrescrito)."""

# UF, grupo, legislação, idade mulher, idade homem, observação, conferência (None = a conferir)
# Grupo 1 = alinhado à EC 103/2019; Grupo 2 = reforma com idades próprias; Grupo 3 = sem reforma de idade (regras anteriores à EC 103/2019)
# Professor: BA 56/59, RN 53/58, SE 55/60, TO 55/60 (norma do estado); nos demais, 5 anos a menos (CF, art. 40, § 5º).
# Revisão dez/2026: conferido com a norma oficial ou com o estudo do IPEA (TD 3069, 2025) e o boletim FIPE sobre as reformas estaduais.
ESTADOS = [
    ("AC", 1, "EC estadual 52/2019", 62, 65, "Alinhado à EC 103/19.", "Constituição do Acre (legis.ac.gov.br)"),
    ("AL", 1, "LC 52/2019", 62, 65, "Alinhado à EC 103/19. Alíquota de 14%.", "AL Previdência e Assembleia de AL"),
    ("AM", 3, "Sem emenda de idade após a EC 103/19", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19.", "IPEA, TD 3069 (2025) e boletim FIPE"),
    ("AP", 3, "Sem emenda de idade após a EC 103/19", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19.", "IPEA, TD 3069 (2025) e boletim FIPE"),
    ("BA", 2, "EC estadual 26/2020", 61, 64, "Idades próprias (mulher 61, homem 64) e pedágio de 60%.", "EC 26/2020 (UEFS/PGE-BA, Manual de Aposentadoria)"),
    ("CE", 1, "EC estadual 97/2019; LC 210/2019", 62, 65, "Alinhado à EC 103/19 (vigência 19/12/2019).", "Cearáprev (LC 210/2019)"),
    ("DF", 3, "Sem emenda de idade após a EC 103/19", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19.", "IPEA, TD 3069 (2025) e boletim FIPE"),
    ("ES", 1, "EC estadual 114/2019; LC 938/2020", 62, 65, "Alinhado à EC 103/19 (regras em vigor desde 01/07/2020).", "Assembleia do ES (EC 114/2019 e LC 938/2020) e IPAJM"),
    ("GO", 1, "EC estadual 65/2019", 62, 65, "Alinhado à EC 103/19.", "Legislação de Goiás (Casa Civil) e GoiásPrev"),
    ("MA", 3, "Sem emenda de idade após a EC 103/19", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19.", "IPEA, TD 3069 (2025) e boletim FIPE"),
    ("MG", 1, "EC estadual 104/2020; LC 156/2020", 62, 65, "Alinhado à EC 103/19. Alíquotas de 11% a 16%.", "Assembleia de MG (EC 104/2020)"),
    ("MS", 1, "EC estadual 82/2019", 62, 65, "Alinhado à EC 103/19; até lei própria vale a EC 103/19.", "Legislação de MS (EC 82/2019)"),
    ("MT", 1, "EC estadual 92/2020", 62, 65, "Alinhado à EC 103/19 (arts. 140-A a 140-F).", "Assembleia de MT (EC 92/2020)"),
    ("PA", 1, "EC estadual 77/2019", 62, 65, "Alinhado à EC 103/19.", "Legislação do PA (EC 77/2019)"),
    ("PB", 1, "EC estadual 46/2020", 62, 65, "Alinhado à EC 103/19; transição igual à da União (art. 34-A).", "Assembleia da PB (EC 46/2020) e PBPrev"),
    ("PR", 1, "EC estadual 45/2019", 62, 65, "Alinhado à EC 103/19: 25 anos de contribuição, 10 no serviço público e 5 no cargo.", "Assembleia do PR (EC 45/2019)"),
    ("PE", 3, "Sem emenda de idade (reforma de 2019 só nas alíquotas)", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19.", "IPEA, TD 3069 (2025) e boletim FIPE"),
    ("PI", 1, "EC estadual 54/2019", 62, 65, "Alinhado à EC 103/19 na regra permanente; transição com pedágio de 50%.", "Legislação do PI (EC 54/2019)"),
    ("RJ", 1, "EC estadual 90/2021; LC 195/2021", 62, 65, "Alinhado à EC 103/19: 60% da média + 2% por ano acima de 20.", "LC 195/2021 (texto oficial)"),
    ("RN", 2, "EC estadual 20/2020", 60, 65, "Mulher 60 anos; professor 53 (mulher) e 58 (homem).", "Aprovação na Assembleia do RN (09/2020)"),
    ("RS", 1, "EC estadual 78/2020; LC 15.429/2019", 62, 65, "Alinhado à EC 103/19.", "Governo do RS (LC 15.429/2019)"),
    ("RO", 1, "EC estadual 146/2021; LC 1.100/2021", 62, 65, "Alinhado à EC 103/19: 25 anos de contribuição, 10 no serviço público e 5 no cargo.", "Assembleia de RO (LC 1.100/2021)"),
    ("RR", 3, "Sem emenda de idade após a EC 103/19", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19.", "IPEA, TD 3069 (2025) e boletim FIPE"),
    ("SC", 1, "EC estadual 82/2021; LC 773/2021", 62, 65, "Alinhado à EC 103/19.", "Assembleia de SC (EC 82/2021)"),
    ("SP", 1, "EC estadual 49/2020; LC 1.354/2020", 62, 65, "Alinhado à EC 103/19: pedágio de 100% e pontos.", "Assembleia de SP (EC 49/2020)"),
    ("SE", 2, "EC estadual 50/2019; LC 338/2019", 60, 65, "Mulher 60 anos.", "Assembleia de SE (EC 50/2019) e SergipePrevidência"),
    ("TO", 2, "EC estadual 52/2023; LC 150/2023", 60, 65, "Reforma de 2023: mulher 60 anos.", "Assembleia do TO (2023)"),
]

# municípios de exemplo: (UF, com RPPS (instituto próprio), sem RPPS (servidor no INSS))
MUNICIPIOS = [
    ("AC", "Rio Branco, Cruzeiro do Sul, Tarauacá, Sena Madureira", "Assis Brasil, Jordão, Santa Rosa do Purus, Marechal Thaumaturgo, Manoel Urbano"),
    ("AL", "Maceió, Arapiraca, Palmeira dos Índios, Penedo, Rio Largo", "Japaratinga, Maragogi, Branquinha, Cacimbinhas, Chã Preta, Coité do Nóia"),
    ("AM", "Manaus, Parintins, Itacoatiara, Manacapuru, Coari", "Barcelos, Japurá, Eirunepé, Atalaia do Norte, Amaturá, Envira, Ipixuna"),
    ("AP", "Macapá, Santana, Laranjal do Jari, Oiapoque", "Amapá, Calçoene, Cutias, Itaubal, Pracuúba, Tartarugalzinho, Vitória do Jari"),
    ("BA", "Salvador, Feira de Santana, Vitória da Conquista, Camaçari, Juazeiro, Ilhéus", "Abaré, Aporá, Baianópolis, Caetanos, Canudos, Ibirapitanga, Itapé, Pindaí, Taperoá"),
    ("CE", "Fortaleza, Caucaia, Juazeiro do Norte, Sobral, Maracanaú, Crato", "Acarape, Apuiarés, Baixio, Cariré, Frecheirinha, Graça, Hidrolândia, Meruoca, Piquet Carneiro"),
    ("ES", "Vitória, Vila Velha, Serra, Cariacica, Cachoeiro de Itapemirim", "Apiacá, Divino de São Lourenço, Dores do Rio Preto, Ibitirama, Ponto Belo"),
    ("GO", "Goiânia, Aparecida de Goiânia, Anápolis, Rio Verde, Catalão", "Abadia de Goiás, Adelândia, Aporé, Damolândia, Heitoraí, Israelândia, Mambaí"),
    ("MA", "São Luís, Imperatriz, Caxias, Timon, Codó, Balsas", "Alcântara, Apicum-Açu, Carutapera, Guimarães, Mirinzal, Penalva, Peri Mirim, Turiaçu"),
    ("MG", "Belo Horizonte, Uberlândia, Contagem, Juiz de Fora, Betim", "Aiuruoca, Araponga, Bias Fortes, Camacho, Dom Cavati, Faria Lemos, Grupiara, Wenceslau Braz"),
    ("MS", "Campo Grande, Dourados, Três Lagoas, Corumbá, Ponta Porã", "Alcinópolis, Caracol, Figueirão, Jateí, Rochedo, Taquarussu, Vicentina"),
    ("MT", "Cuiabá, Várzea Grande, Rondonópolis, Sinop, Tangará da Serra", "Araguaiana, Canabrava do Norte, Gaúcha do Norte, General Carneiro, Ribeirãozinho"),
    ("PA", "Belém, Ananindeua, Santarém, Marabá, Castanhal, Parauapebas", "Aveiro, Bagre, Chaves, Curuá, Faro, Gurupá, Melgaço, Oeiras do Pará, Terra Santa"),
    ("PB", "João Pessoa, Campina Grande, Santa Rita, Patos, Bayeux", "Algodão de Jandaíra, Areia de Baraúnas, Coxixola, Lastro, Quixaba, Zabelê"),
    ("PR", "Curitiba, Londrina, Maringá, Ponta Grossa, Cascavel", "Adrianópolis, Altamira do Paraná, Guaraqueçaba, Laranjal, Mato Rico, Porto Barreiro"),
    ("PE", "Recife, Jaboatão dos Guararapes, Olinda, Caruaru, Petrolina, Paulista", "Afrânio, Belém de Maria, Calumbi, Dormentes, Maraial, Solidão, Triunfo, Verdejante"),
    ("PI", "Teresina, Parnaíba, Picos, Floriano, Piripiri", "Acauã, Betânia do Piauí, Cajueiro da Praia, Dom Inocêncio, Guaribas, Pajeú do Piauí"),
    ("RJ", "Rio de Janeiro, Niterói, Duque de Caxias, Nova Iguaçu, Campos dos Goytacazes", "Aperibé, Comendador Levy Gasparian, Laje do Muriaé, São José de Ubá, Sumidouro"),
    ("RN", "Natal, Mossoró, Parnamirim, Caicó, Macaíba", "Barcelona, Bodó, Galinhos, Japi, Passa e Fica, Riacho de Santana, Taboleiro Grande"),
    ("RS", "Porto Alegre, Caxias do Sul, Canoas, Pelotas, Santa Maria", "Aceguá, Benjamin Constant do Sul, Coqueiro Baixo, Engenho Velho, Pedras Altas"),
    ("RO", "Porto Velho, Ji-Paraná, Ariquemes, Cacoal, Vilhena", "Castanheiras, Corumbiara, Primavera de Rondônia, Rio Crespo, Teixeirópolis"),
    ("RR", "Boa Vista, Rorainópolis, Caracaraí", "Alto Alegre, Amajari, Cantá, Mucajaí, Normandia, Pacaraima, Uiramutã"),
    ("SC", "Florianópolis, Joinville, Blumenau, São José, Chapecó", "Anitápolis, Calmon, Cerro Negro, Entre Rios, Painel, Romelândia, Santiago do Sul"),
    ("SP", "São Paulo, Campinas, Guarulhos, São Bernardo do Campo, Santo André", "Alfredo Marcondes, Borá, Fernão, Flora Rica, Nova Guataporanga, Pracinha, Torre de Pedra"),
    ("SE", "Aracaju, Nossa Senhora do Socorro, Lagarto, Itabaiana", "Amparo de São Francisco, Canhoba, Cumbe, General Maynard, Pedra Mole, Telha"),
    ("TO", "Palmas, Araguaína, Gurupi, Porto Nacional, Paraíso do Tocantins", "Abreulândia, Chapada de Areia, Ipueiras, Lavandeira, Recursolândia, Tupiratins"),
]


PROFESSOR = {"BA": (56, 59), "RN": (53, 58), "SE": (55, 60), "TO": (55, 60)}


def registros() -> list:
    out = []
    for uf, g, lei, im, ih, obs, conf in ESTADOS:
        out.append({"tipo": "estado", "nome": uf, "uf": uf, "grupo": g, "reforma": "nao" if g == 3 else "sim", "possui_rpps": True, "lei": lei,
                    "idade_f": im, "idade_m": ih, "prof_f": PROFESSOR.get(uf, (im - 5, ih - 5))[0], "prof_m": PROFESSOR.get(uf, (im - 5, ih - 5))[1], "obs": obs, "fonte": f"base conferida: {conf}" if conf else "base importada (a conferir)"})
    for uf, com, sem in MUNICIPIOS:
        for n in com.split(", "):
            out.append({"tipo": "municipio", "nome": f"{n}/{uf}", "uf": uf, "possui_rpps": True, "reforma": None, "lei": "", "obs": "Tem instituto de previdência próprio (RPPS): confira se adotou a reforma.",
                        "fonte": "base importada (a conferir)"})
        for n in sem.split(", "):
            out.append({"tipo": "municipio", "nome": f"{n}/{uf}", "uf": uf, "possui_rpps": False, "reforma": None, "lei": "CF, art. 201; EC 103/2019",
                        "obs": "Sem RPPS: o servidor é segurado do INSS (sem integralidade nem paridade).", "fonte": "base importada (a conferir)"})
    return out
