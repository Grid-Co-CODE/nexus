"""O tipo de equipamento de uma peça, para filtrar o Nº de série (25/12/2026).

Levi: "Eu quero um filtro focado no tipo de equipamento, então, se é um inversor, se é um Unidut [...] se é um Smart Logger,
algo que seja fácil de filtrar. E se não tiver o tipo [...], tudo bem."

O Fracttal não tem esse campo: a Família do catálogo junta inversor com módulo, mufla e bucha ("Instalação"), e o código
(`SP-INS-601`) separa o mesmo inversor por fabricante. O que diz o tipo é o NOME, que no catálogo começa por ele ("Inversor
Sungrow SG250HX", "TCU Suntrack T1A"). A regra é uma só: **o tipo é a palavra com que o nome começa**. O meio do nome não
vale: "Fusível para inversor" e "Exaustor do inversor" não são inversor. O nome que não começa por nenhum da lista fica sem
tipo (vazio), e a tela oferece "Sem tipo": nada é adivinhado. Tipo novo: uma linha em `TIPOS`.
"""
from __future__ import annotations

import re

from ...dados.dominios import norm

SEM_TIPO = "Sem tipo"
# (o tipo na tela, como o nome começa, já sem acento e em minúscula). Vale a primeira que casa: a mais específica vem antes
TIPOS = tuple((rotulo, re.compile(r"(?:" + padrao + r")\b")) for rotulo, padrao in (
    ("Abraçadeira", r"abracadeiras?"),
    ("Anemômetro", r"anemometros?|sensor de direcao"),
    ("Antena", r"antenas?"),
    ("Arruela", r"arruelas?"),
    ("Bateria", r"baterias?|banco de baterias?"),
    ("Cabo de rede", r"cabo utp|cabo de rede|cabo internet|patch cord"),
    ("Fibra óptica", r"cord[ao]o de fibra|cord[ao]o optico|cabo de fibra|bobina de cabo de fibra|cabo de extensao de fibra"),
    ("Cabo", r"cabos?|rolo de cabo|cordoalha"),
    ("Câmera", r"cameras?"),
    ("Central de alarme", r"central de alarme"),
    ("Computador", r"computador(?:es)?"),
    ("Conector MC4", r"(?:pares de |par de )?(?:conc?e?tor(?:es)? )?mc ?4"),
    ("Conector", r"conector(?:es)?"),
    ("Conversor", r"conversor(?:es)?|gateway|gatewaiy"),
    ("Datalogger", r"data ?loggers?"),
    ("Disjuntor", r"(?:mini )?disjuntor(?:es)?|moulded case circuit breaker"),
    ("DPS", r"dps"),
    ("Eletroduto", r"eletrodutos?|tubulacao"),
    ("Espuma expansiva", r"espuma expansiva"),
    ("Estaca", r"estacas?"),
    ("Fonte de alimentação", r"fontes?"),
    ("Porta-fusível", r"porta[ -]fusive(?:l|is)|base para fusivel"),
    ("Chave fusível", r"chave fusivel"),
    ("Fusível", r"fusive(?:l|is)|elo fusivel"),
    ("Gravador de vídeo", r"gravador(?:es)?|nvr|dvr"),
    ("Inversor", r"inversor(?:es)?"),
    ("Medidor de energia", r"medidor(?:es)? de energia|multimedidor(?:es)?"),
    ("Mini módulo", r"mini[ -]?modulos?|painel dedicado"),
    ("Módulo fotovoltaico", r"modulos? (?:fotovoltaic[oa]s?|solar(?:es)?|bi-?facia(?:l|is)|canadian|ja ?solar|risen)|placa solar"),
    ("Motor de tracker", r"motor(?:es)?|atuador(?:es)?|convert: atuador"),
    ("Mufla", r"muflas?|terminal mufla|terminal polimerico"),
    ("NCU", r"ncu"),
    ("Nobreak", r"no-?break|ups"),
    ("Para-raios", r"para[ -]?raios?"),
    ("Parafuso", r"parafusos?"),
    ("Piranômetro", r"piranometros?|albedometros?"),
    ("Porca", r"porcas?"),
    ("Relé", r"reles?|(?:\w+ )?protection relay"),
    ("Roteador", r"roteador(?:es)?|cloud router"),
    ("RSU", r"rsu"),
    ("Seccionadora", r"(?:chave )?seccionadoras?"),
    ("Sensor de temperatura", r"sensor(?:es)? de temperatura|controlador(?:es)? de temperatura|termostatos?|termopar"),
    ("SmartLogger", r"smart ?loggers?|loggers?"),
    ("Switch", r"(?:mini |cloud )?switch(?:es)?"),
    ("TCU", r"tcu"),
    ("Terminal de cabo", r"termina(?:l|is)"),
    ("Termo-higrômetro", r"termo-?i?h?i?gr?ometros?|termoigometros?"),
    ("TC e TP", r"tc|tp"),
    ("Transformador", r"tra(?:n)?s?formador(?:es)?|trafos?"),
    ("Unidut", r"unidut[es]?s?"),
    ("Ventilador", r"ventilador(?:es)?|ventoinhas?|exaustor(?:es)?"),
))
_PREFIXO = re.compile(r"^(?:\[?avariad[oa]s?\]?[ :-]*|\W+)+")


def tipo_da_peca(*nomes) -> str:
    """O tipo pelo primeiro dos `nomes` que começa por um da lista (o do catálogo e, sem ele, o que o técnico escreveu); vazio
    quando nenhum começa."""
    for nome in nomes:
        t = _PREFIXO.sub("", " ".join(norm(nome).split()))
        for rotulo, comeco in TIPOS:
            if comeco.match(t):
                return rotulo
    return ""
