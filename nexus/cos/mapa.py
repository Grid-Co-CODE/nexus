"""O mapa do Monitoramento do COS (16/12/2026): a etapa 2 do desenho do protótipo v4, aprovado pelo dono ("aprovado, vamos
seguir"). Só a aba Monitoramento: o mapa mora ao lado da grade (Grade | Mapa), cada usina no seu lugar, na cor do cartão,
e todas ligadas ao COS.

A COORDENADA DA USINA É SENSÍVEL NO NEXUS: latitude e longitude ficam cifradas no armazém do cadastro e só se abrem aqui,
no processo do Nexus; o NÚMERO nunca vira texto (a regra da seção "Coordenada" de `nexus/performance/CLAUDE.md`, a mesma
de `campo/mapa_responsaveis.py`). O navegador recebe a POSIÇÃO no plano do mapa (`plano`, uma casa), e o desenho do
contorno (o IBGE e os vizinhos, geografia pública) vem do `static/cos/mapa-brasil.json`.

O plano é o do desenho do protótipo: Mercator, com o x em graus de longitude a partir de `LNG0` e o y em graus de Mercator
a partir de `M0`, os dois vezes `ESCALA`. O `static/cos/monitoramento-v4-mapa.js` usa as mesmas três constantes.

Qual usina é qual: o código do cartão da Ronda COS ("THPN-ALT100") casa com o código do cadastro pelo código CURTO (o que
vem depois do último hífen, "ALT100"), a mesma régua do Mapa de equipe (`torres/campo/equipe_tela._monitoramento_tv`).
Usina sem coordenada no cadastro não some da tela: fica na grade, e o mapa diz quantas ficaram de fora.
"""
import logging
import math
import time

from flask import current_app

log = logging.getLogger("nexus.cos")

LNG0 = -54.4                       # o meio do Brasil na horizontal (o do protótipo)
ESCALA = 20.0                      # unidades do plano por grau: uma casa é ~0,005 grau, uns 500 m
TTL_S = 300                        # o cadastro muda pouco: 5 min de cópia das posições por app


def merc(lat: float) -> float:
    """O y de Mercator em graus (o mesmo `merc` do JavaScript do mapa)."""
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


M0 = (merc(5.3) + merc(-33.8)) / 2           # o meio do Brasil na vertical


def plano(lat: float, lon: float) -> tuple:
    """A posição da usina no plano do mapa, com uma casa: ((lon − LNG0) × ESCALA, (merc(lat) − M0) × ESCALA)."""
    return round((lon - LNG0) * ESCALA, 1), round((merc(lat) - M0) * ESCALA, 1)


def curto(codigo) -> str:
    """O código curto ("THPN-ALT100" → "ALT100"), o que casa o cartão da Ronda COS com o cadastro do Nexus."""
    return str(codigo or "").split("-")[-1].strip().upper()


def posicoes_das_usinas(usinas, codigos: dict) -> dict:
    """{código curto: (x, y)}. `usinas` são as do cadastro já com coordenada no Brasil e em operação
    (`performance/clima/usinas.Cadastro.usinas`, a mesma régua do Clima e do Mapa de equipe); `codigos` = {usina_id em
    texto: código do cadastro}. Código repetido com outra posição fica com a primeira, e o log diz quantos."""
    saida, repetidos = {}, 0
    for u in usinas:
        cod = curto(codigos.get(str(u.id)))
        if not cod or u.lat is None or u.lon is None:
            continue
        p = plano(u.lat, u.lon)
        if cod in saida and saida[cod] != p:
            repetidos += 1
            continue
        saida[cod] = p
    if repetidos:
        log.warning("mapa do monitoramento: %d código(s) curto(s) do cadastro repetido(s) com outra posição", repetidos)
    return saida


def codigos_do_cadastro() -> dict:
    """{usina_id em texto: código} das fichas de usina do cadastro desta máquina (a ficha ilegível fica de fora)."""
    from ..cadastro.telas import servico
    return {str(r.id): str(r.valor("codigo") or "") for r in servico().registros("usinas") if not r.ilegivel}


_GUARDA: dict = {}


def posicoes() -> tuple[dict, str]:
    """({código curto: (x, y)}, erro) do cadastro desta máquina, numa cópia de 5 min por app. Sem o cadastro (a chave, o
    armazém, o teste sem armazém), ({}, o porquê): o mapa não entra e a grade segue igual."""
    from ..performance.clima import usinas as CU
    chave = id(current_app._get_current_object())
    g = _GUARDA.get(chave)
    if g and time.monotonic() - g[0] < TTL_S:
        return g[1], g[2]
    try:
        pos, erro = posicoes_das_usinas(CU.do_app().usinas, codigos_do_cadastro()), ""
    except CU.SemCadastro as e:
        pos, erro = {}, str(e)
    except Exception as e:      # noqa: BLE001 — sem o cadastro, a grade continua
        log.exception("mapa do monitoramento: o cadastro não abriu")
        pos, erro = {}, type(e).__name__
    _GUARDA[chave] = (time.monotonic(), pos, erro)
    return pos, erro


def limpar() -> None:
    _GUARDA.clear()
