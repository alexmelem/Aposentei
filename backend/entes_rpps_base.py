"""Base inicial dos regimes próprios (RPPS) por estado e municípios de exemplo.
Fonte: base enviada pelo cliente (dez/2026). Entra como "a conferir": a equipe revisa e corrige no painel (o que for editado lá não é sobrescrito)."""

# UF, grupo, legislação, idade mulher, idade homem, observação
# Grupo 1 = alinhado à EC 103/2019; Grupo 2 = reforma atenuada; Grupo 3 = sem reforma de idade (regras anteriores à EC 103/2019)
ESTADOS = [
    ("AC", 1, "EC 52/2020; LC 367/2020", 62, 65, "Alinhamento total à EC 103/19."),
    ("AL", 1, "EC 47/2019; LC 52/2019", 62, 65, "Alinhamento total. Alíquota de 14%."),
    ("AM", 1, "EC 120/2021; LC 221/2021", 62, 65, "Segue a transição federal (pontos e pedágio de 100%)."),
    ("AP", 3, "LC 125/2019 (só alíquota de 14%)", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19."),
    ("BA", 1, "EC 26/2020; LC 151/2020", 62, 65, "Alinhamento total. Pedágio de 100% e pontos."),
    ("CE", 1, "EC 97/2019; LC 210/2019", 62, 65, "Alinhamento total."),
    ("DF", 2, "LC 991/2021; EC distrital 122/2021", 62, 65, "Transição de pedágio suavizada e cálculo mais protetivo."),
    ("ES", 1, "EC 113/2021; LC 981/2021", 62, 65, "Alinhamento total. Previdência complementar."),
    ("GO", 1, "EC 65/2019; LC 161/2020", 62, 65, "Alinhamento integral."),
    ("MA", 1, "EC 85/2019; LC 222/2019", 62, 65, "Transição de pontos e pedágio."),
    ("MG", 1, "EC 104/2020; LC 156/2020", 62, 65, "Integralidade pelo pedágio de 100%."),
    ("MS", 1, "EC 84/2019; LC 274/2020", 62, 65, "Alinhamento integral. Alíquota de 14%."),
    ("MT", 1, "EC 92/2020; LC 654/2020", 62, 65, "Alinhamento total."),
    ("PA", 1, "EC 56/2019; LC 130/2020", 62, 65, "Alinhamento total à regra federal."),
    ("PB", 1, "EC 44/2019; LC 158/2020", 62, 65, "Alinhamento integral."),
    ("PR", 2, "EC 45/2019; LC 219/2019", 60, 65, "Atenuada: idade da mulher 60 anos."),
    ("PE", 2, "EC 46/2020; LC 432/2020", 60, 65, "Atenuada: idade da mulher 60 anos."),
    ("PI", 1, "EC 54/2019; LC 247/2019", 62, 65, "Alinhamento total."),
    ("RJ", 1, "EC 90/2021; LC 195/2021", 62, 65, "Alinhamento após o Regime de Recuperação Fiscal."),
    ("RN", 2, "EC 49/2020; LC 674/2020", 60, 65, "Atenuada: idade da mulher 60 anos, transição suave."),
    ("RS", 1, "EC 78/2020; LC 15.429/2019", 62, 65, "Alinhamento pleno."),
    ("RO", 1, "EC 136/2020; LC 1.050/2020", 62, 65, "Alinhamento total."),
    ("RR", 3, "LC 286/2020 (só alíquota)", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19."),
    ("SC", 1, "EC 81/2021; LC 773/2021", 62, 65, "Alinhamento total. Alíquota de 14%."),
    ("SP", 1, "EC 49/2020; LC 1.354/2020", 62, 65, "Pedágio de 100% e transição de pontos."),
    ("SE", 2, "EC 49/2020; LC 338/2020", 60, 65, "Atenuada: idade da mulher 60 anos."),
    ("TO", 3, "LC 132/2021 (só alíquota)", 55, 60, "Sem reforma de idade: regras anteriores à EC 103/19."),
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


def registros() -> list:
    out = []
    for uf, g, lei, im, ih, obs in ESTADOS:
        out.append({"tipo": "estado", "nome": uf, "uf": uf, "grupo": g, "reforma": "nao" if g == 3 else "sim", "possui_rpps": True, "lei": lei,
                    "idade_f": im, "idade_m": ih, "obs": obs, "fonte": "base importada (a conferir)"})
    for uf, com, sem in MUNICIPIOS:
        for n in com.split(", "):
            out.append({"tipo": "municipio", "nome": f"{n}/{uf}", "uf": uf, "possui_rpps": True, "reforma": None, "lei": "", "obs": "Tem instituto de previdência próprio (RPPS): confira se adotou a reforma.",
                        "fonte": "base importada (a conferir)"})
        for n in sem.split(", "):
            out.append({"tipo": "municipio", "nome": f"{n}/{uf}", "uf": uf, "possui_rpps": False, "reforma": None, "lei": "CF, art. 201; EC 103/2019",
                        "obs": "Sem RPPS: o servidor é segurado do INSS (sem integralidade nem paridade).", "fonte": "base importada (a conferir)"})
    return out
