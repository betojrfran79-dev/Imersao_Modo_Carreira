# -*- coding: utf-8 -*-
"""
Resolvedor dinâmico de Estádio, CT e Cidade para qualquer clube do EA FC / FCM.
Elimina qualquer referência fixa a clubes específicos (como Madureira / Conselheiro Galvão)
e adapta automaticamente ScoutPad Pro, Coletiva, Mídias Sociais e análises ao clube ativo.
"""

import unicodedata


def _norm(text):
    if not text:
        return ""
    s = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in s if not unicodedata.combining(c)).strip().lower()


# Mapeamento (chave normalizada -> (estadio_curto, estadio_completo, cidade_uf, ct_nome))
CLUB_VENUES = {
    # Pernambuco
    "santa cruz": ("Estádio do Arruda", "Estádio José do Rego Maciel (Arruda)", "Recife/PE", "CT Ninho das Cobras"),
    "santa cruz fc": ("Estádio do Arruda", "Estádio José do Rego Maciel (Arruda)", "Recife/PE", "CT Ninho das Cobras"),
    "nautico": ("Estádio dos Aflitos", "Estádio Eládio de Barros Carvalho (Aflitos)", "Recife/PE", "CT Wilson Campos"),
    "sport": ("Ilha do Retiro", "Estádio Adelmar da Costa Carvalho (Ilha do Retiro)", "Recife/PE", "CT José de Andrade Médicis"),
    "sport recife": ("Ilha do Retiro", "Estádio Adelmar da Costa Carvalho (Ilha do Retiro)", "Recife/PE", "CT José de Andrade Médicis"),
    "retro": ("Arena de Pernambuco", "Arena de Pernambuco", "São Lourenço da Mata/PE", "CT do Retrô"),
    # Rio de Janeiro
    "flamengo": ("Maracanã", "Estádio do Maracanã", "Rio de Janeiro/RJ", "CT Ninho do Urubu"),
    "fluminense": ("Maracanã", "Estádio do Maracanã", "Rio de Janeiro/RJ", "CT Carlos Castilho"),
    "botafogo": ("Nilton Santos", "Estádio Nilton Santos (Engenhão)", "Rio de Janeiro/RJ", "CT Lonier"),
    "vasco": ("São Januário", "Estádio São Januário", "Rio de Janeiro/RJ", "CT Moacyr Barbosa"),
    "vasco da gama": ("São Januário", "Estádio São Januário", "Rio de Janeiro/RJ", "CT Moacyr Barbosa"),
    "volta redonda": ("Raulino de Oliveira", "Estádio Raulino de Oliveira", "Volta Redonda/RJ", "CT do Volta Redonda"),
    "bangu": ("Moça Bonita", "Estádio Proletário Guilherme da Silveira (Moça Bonita)", "Rio de Janeiro/RJ", "CT de Moça Bonita"),
    "nova iguacu": ("Laranjão", "Estádio Jânio Moraes (Laranjão)", "Nova Iguaçu/RJ", "CT do Nova Iguaçu"),
    "boavista": ("Elcyr Resende", "Estádio Elcyr Resende de Mendonça", "Saquarema/RJ", "CT de Saquarema"),
    "portuguesa-rj": ("Luso-Brasileiro", "Estádio Luso-Brasileiro", "Rio de Janeiro/RJ", "CT da Ilha do Governador"),
    "madureira": ("Conselheiro Galvão", "Estádio Aniceto Moscoso (Conselheiro Galvão)", "Rio de Janeiro/RJ", "CT Conselheiro Galvão"),
    # São Paulo
    "palmeiras": ("Allianz Parque", "Allianz Parque", "São Paulo/SP", "Academia de Futebol"),
    "corinthians": ("Neo Química Arena", "Neo Química Arena", "São Paulo/SP", "CT Dr. Joaquim Grava"),
    "sao paulo": ("MorumBIS", "Estádio do MorumBIS", "São Paulo/SP", "CT da Barra Funda"),
    "santos": ("Vila Belmiro", "Estádio Urbano Caldeira (Vila Belmiro)", "Santos/SP", "CT Rei Pelé"),
    "red bull bragantino": ("Nabi Abi Chedid", "Estádio Nabi Abi Chedid", "Bragança Paulista/SP", "CT de Atibaia"),
    "bragantino": ("Nabi Abi Chedid", "Estádio Nabi Abi Chedid", "Bragança Paulista/SP", "CT de Atibaia"),
    "guarani": ("Brinco de Ouro", "Estádio Brinco de Ouro da Princesa", "Campinas/SP", "CT do Guarani"),
    "ponte preta": ("Moisés Lucarelli", "Estádio Moisés Lucarelli", "Campinas/SP", "CT do Jardim Eulina"),
    "mirassol": ("Maião", "Estádio José Maria de Campos Maia (Maião)", "Mirassol/SP", "CT do Mirassol"),
    "novorizontino": ("Jorjão", "Estádio Dr. Jorge Ismael de Biasi (Jorjão)", "Novo Horizonte/SP", "CT do Novorizontino"),
    "ituano": ("Novelli Júnior", "Estádio Dr. Novelli Júnior", "Itu/SP", "CT do Ituano"),
    "botafogo-sp": ("Arena Nicnet", "Estádio Santa Cruz (Arena Nicnet)", "Ribeirão Preto/SP", "CT Manoel Leão"),
    "portuguesa": ("Canindé", "Estádio do Canindé", "São Paulo/SP", "CT do Parque Ecológico"),
    "ferroviaria": ("Fonte Luminosa", "Arena Fonte Luminosa", "Araraquara/SP", "CT do Pinheirinho"),
    "sao bernardo": ("Primeiro de Maio", "Estádio Primeiro de Maio", "São Bernardo do Campo/SP", "CT do São Bernardo"),
    "agua santa": ("Distrital do Inamar", "Estádio Distrital do Inamar", "Diadema/SP", "CT do Água Santa"),
    # Minas Gerais
    "atletico mineiro": ("Arena MRV", "Arena MRV", "Belo Horizonte/MG", "Cidade do Galo"),
    "atletico-mg": ("Arena MRV", "Arena MRV", "Belo Horizonte/MG", "Cidade do Galo"),
    "cruzeiro": ("Mineirão", "Estádio Governador Magalhães Pinto (Mineirão)", "Belo Horizonte/MG", "Toca da Raposa II"),
    "cruzeiro esporte clube": ("Mineirão", "Estádio Governador Magalhães Pinto (Mineirão)", "Belo Horizonte/MG", "Toca da Raposa II"),
    "america mineiro": ("Independência", "Arena Independência", "Belo Horizonte/MG", "CT Lanna Drumond"),
    "america-mg": ("Independência", "Arena Independência", "Belo Horizonte/MG", "CT Lanna Drumond"),
    "tombense": ("Almeidão", "Estádio Antônio Guimarães de Almeida", "Tombos/MG", "CT do Tombense"),
    "athletic club": ("Arena Sicredi", "Estádio Joaquim Portugal (Arena Sicredi)", "São João del-Rei/MG", "CT do Athletic"),
    # Rio Grande do Sul
    "gremio": ("Arena do Grêmio", "Arena do Grêmio", "Porto Alegre/RS", "CT Luiz Carvalho"),
    "internacional": ("Beira-Rio", "Estádio Beira-Rio", "Porto Alegre/RS", "CT Parque Gigante"),
    "juventude": ("Alfredo Jaconi", "Estádio Alfredo Jaconi", "Caxias do Sul/RS", "CT do Juventude"),
    "caxias": ("Centenário", "Estádio Francisco Stédile (Centenário)", "Caxias do Sul/RS", "CT do Caxias"),
    "ypiranga": ("Colosso da Lagoa", "Estádio Colosso da Lagoa", "Erechim/RS", "CT do Ypiranga"),
    "brasil de pelotas": ("Bento Freitas", "Estádio Bento Freitas", "Pelotas/RS", "CT do Brasil de Pelotas"),
    # Bahia / Ceará / Nordeste
    "bahia": ("Arena Fonte Nova", "Casa de Apostas Arena Fonte Nova", "Salvador/BA", "CT Evaristo de Macedo"),
    "vitoria": ("Barradão", "Estádio Manoel Barradas (Barradão)", "Salvador/BA", "Toca do Leão"),
    "fortaleza": ("Arena Castelão", "Arena Castelão", "Fortaleza/CE", "Centro de Excelência Alcides Santos"),
    "ceara": ("Arena Castelão", "Arena Castelão", "Fortaleza/CE", "CT de Porangabuçu"),
    "ferroviario": ("Presidente Vargas", "Estádio Presidente Vargas", "Fortaleza/CE", "CT Elzir Cabral"),
    "crb": ("Rei Pelé", "Estádio Rei Pelé", "Maceió/AL", "CT Ninho do Galo"),
    "csa": ("Rei Pelé", "Estádio Rei Pelé", "Maceió/AL", "CT Gustavo Paiva"),
    "asa": ("Coaracy da Mata", "Estádio Coaracy da Mata Fonseca (Fumeirão)", "Arapiraca/AL", "CT do ASA"),
    "abc": ("Frasqueirão", "Estádio Maria Lamas Farache (Frasqueirão)", "Natal/RN", "CT Alberi Ferreira de Matos"),
    "america-rn": ("Arena das Dunas", "Arena das Dunas", "Natal/RN", "CT Abílio Medeiros"),
    "botafogo-pb": ("Almeidão", "Estádio José Américo de Almeida Filho (Almeidão)", "João Pessoa/PB", "CT Maravilha do Contorno"),
    "treze": ("Amigão", "Estádio Governador Ernani Sátyro (Amigão)", "Campina Grande/PB", "CT Presidente Vargas"),
    "sampaio correa": ("Castelão", "Estádio Governador João Castelo (Castelão)", "São Luís/MA", "CT José Carlos Macieira"),
    "confianca": ("Batistão", "Arena Batistão", "Aracaju/SE", "CT Sabino Ribeiro"),
    "itabaiana": ("Etelvino Mendonça", "Estádio Etelvino Mendonça", "Itabaiana/SE", "CT do Itabaiana"),
    # Paraná / Santa Catarina
    "athletico paranaense": ("Ligga Arena", "Ligga Arena (Arena da Baixada)", "Curitiba/PR", "CT do Caju"),
    "athletico-pr": ("Ligga Arena", "Ligga Arena (Arena da Baixada)", "Curitiba/PR", "CT do Caju"),
    "coritiba": ("Couto Pereira", "Estádio Major Antônio Couto Pereira", "Curitiba/PR", "CT da Graciosa"),
    "operario": ("Germano Krüger", "Estádio Germano Krüger", "Ponta Grossa/PR", "CT do Operário"),
    "operario-pr": ("Germano Krüger", "Estádio Germano Krüger", "Ponta Grossa/PR", "CT do Operário"),
    "londrina": ("Estádio do Café", "Estádio do Café", "Londrina/PR", "CT da SM Sports"),
    "maringa": ("Willie Davids", "Estádio Willie Davids", "Maringá/PR", "CT do Maringá"),
    "parana": ("Vila Capanema", "Estádio Durival Britto e Silva (Vila Capanema)", "Curitiba/PR", "CT Ninho da Gralha"),
    "criciuma": ("Heriberto Hülse", "Estádio Heriberto Hülse (Majestoso)", "Criciúma/SC", "CT Antenor Angeloni"),
    "avai": ("Ressacada", "Estádio Aderbal Ramos da Silva (Ressacada)", "Florianópolis/SC", "CFA João Nilson Zunino"),
    "figueirense": ("Orlando Scarpelli", "Estádio Orlando Scarpelli", "Florianópolis/SC", "CFT do Cambirela"),
    "chapecoense": ("Arena Condá", "Arena Condá", "Chapecó/SC", "CT da Água Amarela"),
    "brusque": ("Augusto Bauer", "Estádio Augusto Bauer", "Brusque/SC", "CT do Brusque"),
    "joinville": ("Arena Joinville", "Arena Joinville", "Joinville/SC", "CT Morro do Meio"),
    # Centro-Oeste / Norte
    "goias": ("Serrinha", "Estádio Hailé Pinheiro (Serrinha)", "Goiânia/GO", "CT Edmo Pinheiro"),
    "vila nova": ("OBA", "Estádio Onésio Brasileiro Alvarenga (OBA)", "Goiânia/GO", "CT Toca do Tigre"),
    "atletico goianiense": ("Antônio Accioly", "Estádio Antônio Accioly", "Goiânia/GO", "CT do Dragão"),
    "atletico-go": ("Antônio Accioly", "Estádio Antônio Accioly", "Goiânia/GO", "CT do Dragão"),
    "cuiaba": ("Arena Pantanal", "Arena Pantanal", "Cuiabá/MT", "CT Manoel Dresch"),
    "remo": ("Mangueirão", "Estádio Mangueirão / Baenão", "Belém/PA", "CT do Remo"),
    "paysandu": ("Curuzu", "Estádio Leônidas Sodré de Castro (Curuzu)", "Belém/PA", "CT Raul Aguilera"),
    "amazonas": ("Arena da Amazônia", "Arena da Amazônia", "Manaus/AM", "CT do Amazonas"),
    "manaus": ("Arena da Amazônia", "Arena da Amazônia", "Manaus/AM", "CT do Manaus"),
    # Sul-Americanos e Europeus tradicionais
    "boca juniors": ("La Bombonera", "Estádio Alberto J. Armando (La Bombonera)", "Buenos Aires/ARG", "Boca Predio"),
    "river plate": ("Más Monumental", "Estádio Más Monumental", "Buenos Aires/ARG", "River Camp"),
    "racing club": ("El Cilindro", "Estádio Presidente Perón (El Cilindro)", "Avellaneda/ARG", "Predio Tita Mattiussi"),
    "real madrid": ("Santiago Bernabéu", "Estádio Santiago Bernabéu", "Madri/ESP", "Valdebebas"),
    "fc barcelona": ("Camp Nou", "Spotify Camp Nou", "Barcelona/ESP", "Ciutat Esportiva"),
    "barcelona": ("Camp Nou", "Spotify Camp Nou", "Barcelona/ESP", "Ciutat Esportiva"),
    "manchester city": ("Etihad Stadium", "Etihad Stadium", "Manchester/ING", "City Football Academy"),
    "liverpool": ("Anfield", "Anfield", "Liverpool/ING", "AXA Training Centre"),
    "arsenal": ("Emirates Stadium", "Emirates Stadium", "Londres/ING", "Sobha Realty Training Centre"),
    "chelsea": ("Stamford Bridge", "Stamford Bridge", "Londres/ING", "Cobham Training Centre"),
    "manchester united": ("Old Trafford", "Old Trafford", "Manchester/ING", "Carrington"),
    "paris saint-germain": ("Parc des Princes", "Parc des Princes", "Paris/FRA", "Campus PSG"),
    "bayern munchen": ("Allianz Arena", "Allianz Arena", "Munique/ALE", "Säbener Straße"),
    "juventus": ("Allianz Stadium", "Allianz Stadium", "Turim/ITA", "Continassa"),
    "ac milan": ("San Siro", "Stadio San Siro", "Milão/ITA", "Milanello"),
    "inter": ("San Siro", "Stadio Giuseppe Meazza (San Siro)", "Milão/ITA", "Appiano Gentile"),
    "benfica": ("Estádio da Luz", "Estádio da Luz", "Lisboa/POR", "Benfica Campus"),
    "fc porto": ("Estádio do Dragão", "Estádio do Dragão", "Porto/POR", "CTFD PortoGaia"),
    "sporting cp": ("José Alvalade", "Estádio José Alvalade", "Lisboa/POR", "Academia Cristiano Ronaldo"),
}


def get_club_venue_info(team_name):
    """
    Retorna dict com stadium_short, stadium_full, city, ct_name para qualquer clube.
    Nunca fixa dados de outro clube quando o time não estiver no mapa.
    """
    clean_name = str(team_name or "Clube").strip()
    key = _norm(clean_name)

    # 1. Match exato
    if key in CLUB_VENUES:
        short_s, full_s, city, ct = CLUB_VENUES[key]
        return {
            "stadium_short": short_s,
            "stadium_full": f"{full_s} ({city})" if city else full_s,
            "city": city,
            "city_only": city.split("/")[0] if city else "",
            "ct_name": ct,
        }

    # 2. Match parcial seguro (ex: "Santa Cruz Futebol Clube" -> "santa cruz")
    for k, vals in sorted(CLUB_VENUES.items(), key=lambda x: -len(x[0])):
        if len(k) >= 4 and (k in key or key in k):
            short_s, full_s, city, ct = vals
            return {
                "stadium_short": short_s,
                "stadium_full": f"{full_s} ({city})" if city else full_s,
                "city": city,
                "city_only": city.split("/")[0] if city else "",
                "ct_name": ct,
            }

    # 3. Fallback 100% neutro baseado apenas no clube atual
    return {
        "stadium_short": f"Estádio do {clean_name}",
        "stadium_full": f"Estádio do {clean_name} (Casa)",
        "city": "",
        "city_only": "",
        "ct_name": f"CT do {clean_name}",
    }
