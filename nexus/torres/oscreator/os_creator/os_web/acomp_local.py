# os_creator/os_web/acomp_local.py
"""O local da falha do chamado de garantia (Levi, 10/12/2026: "Na parte de chamados, em dados, tem que ter a opção de
escolher onde foi a falha ... às vezes é motor, às vezes é no próprio inversor, às vezes é no próprio tracker, às vezes
é alguma coisa específica"). PURO — sem Flask e sem rede; a rota mora em `rotas_acomp.py`.

ONDE MORA: como o status do chamado, uma linha por escolha na aba `os_creator · chamados_obs` (tipo "local", a lista em
`extra.locais` e o texto do "Outro" em `extra.outro`), com quem e quando; vale a última. Não vai ao Fracttal. O fato
`nexus_chamados · fato_chamado` leva só o escolhido na tela (`local_falha`, `local_falha_por` = "tela"), na lista
fechada (`nexus/dados/dominios.LOCAL_FALHA`, cópia conferida por teste); o texto do "Outro" fica na aba (a API do banco
tem leitura aberta: texto livre não vai ao fato).

AS OPÇÕES saíram do levantamento dos 168 chamados de tracker abertos em 10/12/2026 (a nota de cada um, lida pela
bancada, só leitura): 91 na TCU, 20 no motor ou atuador, 5 na RSU, 4 na NCU, 3 na estrutura, 3 na TCU e no motor juntos
(o RMA dos dois), 1 na bateria, 1 na fonte, 1 na placa de comunicação, e 39 sem nada escrito. Dos inversores, o que a
nota diz é o inversor inteiro ou a ventoinha. Por isso a escolha é de UM OU MAIS locais.

A SUGESTÃO: enquanto ninguém escolheu, a tela mostra o que a nota diz, com de onde veio e o trecho, para a pessoa
confirmar com um clique. Só texto explícito; sem ele, nada (Levi: "que não tiver, fica vazio"). Nunca vira dado sozinha:
o fato só leva o que foi escolhido na tela. As regras e os casos reais que as criaram estão em cada passo de `sugerir`.
"""
from __future__ import annotations

import re

# ── as opções ────────────────────────────────────────────────────────────────────────────────────────────────────────
TCU, MOTOR, NCU, RSU = "TCU (controlador do tracker)", "Motor / atuador", "NCU", "RSU"
BATERIA, PAINEL, ESTRUTURA = "Bateria", "Painel / módulo dedicado", "Estrutura do tracker / mecânica"
INVERSOR, VENTOINHA, EQUIPAMENTO = "O próprio inversor", "Ventoinha", "O próprio equipamento"
PLACA_COM, FONTE, CABOS, OUTRO = "Placa de comunicação", "Fonte de alimentação", "Cabos e conectores", "Outro"

DO_TRACKER = (TCU, MOTOR, NCU, RSU, BATERIA, PAINEL, ESTRUTURA)
DO_INVERSOR = (INVERSOR, VENTOINHA)
DOS_OUTROS = (EQUIPAMENTO,)
COMUNS = (PLACA_COM, FONTE, CABOS, OUTRO)
# a lista inteira, na ordem em que a escolha é escrita ("TCU (controlador do tracker) + Motor / atuador")
LOCAIS = DO_TRACKER + DO_INVERSOR + DOS_OUTROS + COMUNS
LIMITE_OUTRO = 120
# de onde veio a escolha (`extra.por`): a pessoa na tela ou a carga do levantamento de 10/12/2026 (Levi: "Pode gravar os
# 129 em lote"), que gravou a sugestão pela nota dos chamados de tracker abertos, com a marca, para não passar por
# escolha de gente. A tela mostra a marca; o "trocar" de alguém vira "tela"
POR = ("tela", "levantamento")

# o tipo do chamado pelo tipo, pelo nome e pelo código do ativo (o tracker tem a TCU, a NCU e a RSU; ETKR é a estrutura)
_RX_TRACKER = re.compile(r"tracker|\bTCUs?\b|\bNCU\d*\b|\bRSU\d*\b|ETKR", re.I)
_RX_INVERSOR = re.compile(r"inversor|\bINV\d", re.I)


def grupo(c: dict) -> str:
    """"tracker", "inversor" ou "outro", pelo tipo do chamado e pelo ativo."""
    txt = " ".join(str(c.get(k) or "") for k in ("tipo", "ativo_nome", "code"))
    if _RX_TRACKER.search(txt):
        return "tracker"
    if _RX_INVERSOR.search(txt):
        return "inversor"
    return "outro"


def opcoes(c: dict, escolhidos=()) -> list:
    """As opções da tela para este chamado: as do grupo dele e as comuns; um escolhido de outro grupo (o tipo que mudou)
    continua na lista, para não sumir da tela."""
    base = {"tracker": DO_TRACKER, "inversor": DO_INVERSOR}.get(grupo(c), DOS_OUTROS) + COMUNS
    return [x for x in LOCAIS if x in base or x in (escolhidos or ())]


# ── o escolhido ──────────────────────────────────────────────────────────────────────────────────────────────────────
def limpar(locais, outro) -> tuple:
    """(locais na ordem da lista, texto do outro) ou ValueError. Só da lista; o "Outro" pede o texto; sem "Outro", o
    texto vai fora. Lista vazia = local retirado."""
    vistos = []
    for x in locais or ():
        x = " ".join(str(x or "").split())
        if x not in LOCAIS:
            raise ValueError("Local fora da lista: %s." % x)
        if x not in vistos:
            vistos.append(x)
    outro = " ".join(str(outro or "").split())
    if OUTRO in vistos:
        if not outro:
            raise ValueError('Escreva qual é o local em "Outro".')
        if len(outro) > LIMITE_OUTRO:
            raise ValueError('O texto de "Outro" passa de %d caracteres.' % LIMITE_OUTRO)
    else:
        outro = ""
    return [x for x in LOCAIS if x in vistos], outro


def texto(locais, outro) -> str:
    """Como a escolha aparece na tela e nas observações: "TCU (controlador do tracker) + Motor / atuador", "Outro: ..."."""
    return " + ".join(("%s: %s" % (OUTRO, outro)) if x == OUTRO else x for x in locais or ())


def escolhido(obs) -> dict | None:
    """A última escolha entre as observações desta OS: {"locais", "outro", "texto", "quem", "quando", "por"}; None se
    nunca escolheram. Lista vazia = retirado na tela (vale como escolha: a sugestão não volta)."""
    for o in reversed(obs or []):
        if o.get("tipo") != "local":
            continue
        e = o.get("extra") or {}
        locais = [x for x in (e.get("locais") or []) if x in LOCAIS]
        outro = str(e.get("outro") or "").strip() if OUTRO in locais else ""
        por = str(e.get("por") or "").strip()
        return {"locais": locais, "outro": outro, "texto": texto(locais, outro), "quem": o.get("quem") or "",
                "quando": o.get("quando") or "", "por": por if por in POR else "tela"}
    return None


# ── a sugestão pela nota ─────────────────────────────────────────────────────────────────────────────────────────────
# cada local e as palavras que o nomeiam, com fronteira de palavra ("vínculo" não é NCU)
_PADROES = (
    (TCU, r"\bTCUs?(?=\b|\d)|\bcontroladora? do tracker\b"),               # "TCU01-AL" é o modelo da TCU (OS 17776)
    (MOTOR, r"(?<![Bb]i-)\bmotor(?:es)?\b|\batuador(?:es)?\b|\bencoder\b"),  # "Brametal Bi-motor" é o modelo (OS 19383)
    (NCU, r"\bNCUs?\b"),
    (RSU, r"\bRSUs?\b|\banem[oô]metro\b"),
    (BATERIA, r"\bbaterias?\b"),
    (PAINEL, r"\b(?:painel|m[oó]dulo|placa) dedicad[oa]\b"),
    # "eixo" ficou fora: "Axial 1V bilinha (um eixo de rotação horizontal)" é o modelo, no título de 5 chamados
    (ESTRUTURA, r"\bestrutura d[eo] tracker\b|\bredutor\b|\bbiela\b|\brolamento\b|\bmancal\b|\btorque tube\b"),
    (VENTOINHA, r"\bventoinhas?\b|\bventilador(?:es)?\b"),
    (PLACA_COM, r"\bplaca de comunica[cç][aã]o\b"),
    (FONTE, r"\bfonte de alimenta[cç][aã]o\b"),
    (CABOS, r"\bcabos?\b|\bconector(?:es)?\b"),
)
# o que o técnico marcou em "Componente com falha" (o campo `tipo_equip` da nota)
_DO_TECNICO = {"tcu": TCU, "motor": MOTOR, "ncu": NCU, "rsu": RSU, "bateria": BATERIA}
# "o motor só gira com auxílio da bateria" é o teste do técnico, não o local (OS 16574, 19211 e 21843)
_RX_TESTE_BATERIA = re.compile(r"aux[ií]lio d[aeo]s? baterias?", re.I)
# a linha do histórico que fala do que foi trocado, devolvido ou testado por defeito
_RX_HIST = re.compile(r"\btroca|\bsubstitui|\bRMA\b|\benvio d[oa]s?\b|\bdefeituos|\bdevolu|\bcom o pro\w*ma\b", re.I)


def _achados(txt) -> list:
    """[(local, match)] na ordem da lista."""
    t = _RX_TESTE_BATERIA.sub(lambda m: "x" * len(m.group(0)), str(txt or ""))
    out = []
    for nome, pad in _PADROES:
        m = re.search(pad, t, re.I)
        if m:
            out.append((nome, m))
    return out


def _trecho(txt, m, raio=70) -> str:
    t = str(txt or "")
    s = re.sub(r"\s+", " ", t[max(0, m.start() - raio):m.end() + raio]).strip()
    return s if len(t) > len(s) + 2 else re.sub(r"\s+", " ", t).strip()


def _campo(n: dict, chave: str) -> str:
    return next((str(x.get("valor") or "") for x in n.get("campos") or [] if x.get("chave") == chave), "")


def _resposta(n: dict, comeco: str) -> str:
    return next((str(x.get("resposta") or "") for x in n.get("demais") or []
                 if str(x.get("pergunta") or "").startswith(comeco)), "")


def _info(n: dict, rotulo: str) -> str:
    return next((str(x.get("valor") or "") for x in n.get("info") or [] if x.get("rotulo") == rotulo), "")


def sugerir(c: dict, n: dict, titulo: str = "") -> dict | None:
    """O local que a nota diz, ou None. {"locais", "de" (de onde veio), "trecho"}. `c` = o cartão (tipo e código do
    ativo); `n` = `acomp_web.ler_nota`; `titulo` = o título da OS. Os campos com forma (o que o técnico marcou, o ativo,
    o Equipamento, o Modelo, a TAG, o título, o tipo) vêm antes do texto livre; o texto livre só vale com UM local e sem
    outro citado antes (o "Tcus sem comunicação e algumas com problema de bateria ... a antena da ncu" da OS 18288 fica
    sem sugestão)."""
    citados = set()
    te = _campo(n, "tipo_equip").strip().lower()
    if te in _DO_TECNICO:
        return {"locais": [_DO_TECNICO[te]], "de": "o técnico marcou em Componente com falha", "trecho": te.upper()
                if te in ("tcu", "ncu", "rsu") else te.capitalize()}
    code, tipo = str(c.get("code") or ""), str(c.get("tipo") or "")
    for sigla, nome in (("NCU", NCU), ("RSU", RSU)):
        if tipo.strip().upper() == sigla or re.search(r"-%s\d*\b" % sigla, code, re.I):
            return {"locais": [nome], "de": "o ativo do chamado", "trecho": code or tipo}
    for de, txt in (("o campo Equipamento da nota", _info(n, "Equipamento")),
                    ("o Modelo que o técnico escreveu", _campo(n, "modelo")),
                    ("a TAG que o técnico escreveu", _campo(n, "tag")),
                    ("o título da OS", titulo),
                    ("o tipo do chamado", tipo)):
        a = _achados(txt)
        # "CPP100: trackers 4, 5, 12 ... + RSU 1 e RSU 2" (OS 17200): vários trackers sem o componente, não é só a RSU.
        # Só no Equipamento: no título, "Estrutura Trackers" é o nome do ativo
        if (de.startswith("o campo Equipamento") and len(a) == 1 and a[0][0] != TCU
                and re.search(r"\btrackers\b", txt, re.I)):
            citados |= {a[0][0], "vários trackers"}
            continue
        # dois locais no mesmo campo ("Diversos trackers (3 TCUs e 2 motores)", OS 17123) valem os dois
        if a and not (citados - {x for x, _ in a}):
            return {"locais": [x for x, _ in a], "de": de, "trecho": _trecho(txt, a[0][1])}
        citados |= {x for x, _ in a}
    for de, txt in (("a descrição do problema", _campo(n, "problema")),
                    ("o alarme que o técnico anotou", _resposta(n, "Foto do alarme"))):
        a = _achados(txt)
        if len(a) == 1 and not (citados - {a[0][0]}):
            return {"locais": [a[0][0]], "de": de, "trecho": _trecho(txt, a[0][1])}
        citados |= {x for x, _ in a}
    for h in n.get("historico") or []:
        t = str(h.get("texto") or "")
        if not _RX_HIST.search(t):
            continue
        a = _achados(t)
        de = "o histórico do chamado (%s)" % (h.get("data") or "")
        # "RMA de motor e TCU" (OS 17301): a linha do RMA nomeia os dois, valem os dois
        if a and re.search(r"\bRMA\b", t) and not (citados - {x for x, _ in a}):
            return {"locais": [x for x, _ in a], "de": de, "trecho": " ".join(t.split())[:200]}
        if len(a) == 1 and not (citados - {a[0][0]}):
            return {"locais": [a[0][0]], "de": de, "trecho": " ".join(t.split())[:200]}
        citados |= {x for x, _ in a}
    return None
