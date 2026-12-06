"""O fluxo do caso de ETM no quadro (03/12/2026): os estados, as colunas e o que soltar o cartão de uma coluna em outra
faz. Levi: "conseguir mover de uma para outra [...] A ideia mesmo é ficar bem direto".

A regra é PURA (só recebe os dois estados e devolve a resposta) de propósito: ela existe aqui e, igual, em
`nexus/static/etm-casos.js` (`EtmCasos.moverPara`). A página usa a do JS para avisar na hora, sem ir ao servidor; o
servidor refaz a conta com esta ao gravar, porque o que vale é o que o servidor aceita. Mudou a regra num, muda no outro
no mesmo trabalho; o teste compara os dois nas 25 combinações.
"""

import uuid

from ...dados.dominios import ESTADOS_CASO_ETM

# Os estados vêm do domínio (uma fonte só, a mesma do livro). "des" (descartado) é estado, mas não é coluna: sai do quadro.
ESTADOS = ESTADOS_CASO_ETM
COLUNAS = ("sug", "abe", "tra", "con", "res")

NOME = {"sug": "Sugerido", "abe": "Aberto", "tra": "Em tratamento", "con": "Em conferência", "res": "Resolvido",
        "des": "Descartado"}

# Quem age em cada coluna: o subtítulo de cada destino no menu Mover para da gaveta (a cópia da página é o `QUEM_AGE` do
# etm-casos.js). Saiu do cabeçalho das colunas do quadro (Levi, 06/12/2026: "Pode tirar a informação das OSs filhas").
QUEM_AGE = {"sug": "o analista confirma ou descarta", "abe": "o analista de ETM assume",
            "tra": "OS filhas e diagnóstico", "con": "OS concluídas, a conferir", "res": "nos últimos 30 dias"}



def caso_id_da_usina(usina_id: int) -> str:
    """Um caso por usina, para sempre: o id sai da usina, igual em qualquer máquina e em qualquer carga. Mora aqui (e o
    `livro` o reexporta) para o `casos`, que é puro, não carregar o livro, o banco e o Cofre só por causa dele."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"nexus/etm-caso/{int(usina_id)}").hex


AVISO_CONFIRME = "Primeiro confirme o problema: solte o cartão no Aberto."
AVISO_SUGERIDO = "O Sugerido é a entrada do robô e de quem aponta: o caso confirmado não volta para lá."
AVISO_RESOLVIDO = "O caso resolvido volta pelo Aberto: soltar lá reabre, com um ciclo novo."
AVISO_DESCARTADO = "O caso descartado não está no quadro."


def mover_para(de: str, para: str) -> dict:
    """O que soltar um cartão da coluna `de` na coluna `para` faz: `{"acao", "aviso"}`, com `acao` em "confirmar",
    "resolver", "reabrir", "mover" ou None (nada a fazer; o `aviso` diz por quê, e vem vazio se foi só soltar no mesmo
    lugar). A ordem dos testes importa."""
    if de == para:
        return {"acao": None, "aviso": ""}
    if de == "des" or para == "des":
        return {"acao": None, "aviso": AVISO_DESCARTADO}
    if de == "sug":
        if para == "abe":
            return {"acao": "confirmar", "aviso": ""}
        return {"acao": None, "aviso": AVISO_CONFIRME}
    if para == "sug":
        return {"acao": None, "aviso": AVISO_SUGERIDO}
    if de == "res":
        if para == "abe":
            return {"acao": "reabrir", "aviso": ""}
        return {"acao": None, "aviso": AVISO_RESOLVIDO}
    if para == "res":
        return {"acao": "resolver", "aviso": ""}
    return {"acao": "mover", "aviso": ""}
