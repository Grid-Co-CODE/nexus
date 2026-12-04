"""A cópia das filhas das OS pai dos casos de ETM e das OS que as pessoas ligaram à mão (spec 4.3 de
docs/superpowers/specs: "Hoje isso é leitura ao vivo, uma por OS pai [...] passa a ser lido por trás de 30 em 30 min [...]
respeitando o limite de 200 pedidos por minuto da empresa; a filha concluída não se relê").

Por que existe: o caso de ETM (`casos.py`) nasce do livro de eventos mais o que o Fracttal diz das OS. As filhas de uma OS
pai custam um pedido por pai (`work_orders?id_parent_wo=`) e as ligadas um por OS; ao vivo, abrir a tela com dezenas de
casos em andamento gastava a cota de 200/min da empresa, que é do Fracttal inteiro (o porteiro recusava o resto). Aqui o
pedido vai por trás, de 30 em 30 min, e só enquanto a tela é usada (a regra das 2 h é a do `leitura`).

Só se relê o que ainda pode mudar: a OS pai `Concluída`/`Cancelada` cujas filhas da cópia estão todas `Concluída`/
`Cancelada` fica como está (a pai sem filha na cópia se relê uma vez: sem cópia não dá para dizer que acabou); a pai sem
`wid` nunca se lê; a ligada já encerrada na cópia também não. A falha de uma OS não apaga o que a cópia já tinha dela (a
cota recusou no meio da rodada e a tela não pode perder as filhas de ontem): o `erro` diz quantas falharam.

Disco no molde do `leitura._gravar`: `<pasta de dados>/performance/etm_filhas.json.gz`, rascunho com pid e thread +
`os.replace`, para o reinício do deploy (~10 por dia útil) não esperar o Fracttal. É cache do Fracttal: não vai ao banco
nem ao git. Arquivo de outro formato ou ilegível é ignorado. Quem liga o `manter_quente` é o `instalar` (nunca o
create_app).
"""
import gzip
import json
import logging
import os
import threading
import time
from typing import Callable

from ...engenharia import os_equipe
from . import leitura

ARQUIVO = ("performance", "etm_filhas.json.gz")
FORMATO = 1                     # outro número = arquivo de outra versão do código, ignorado na subida
VALIDADE_S = 1800               # 30 min (spec 4.3)
QUENTE_S = 60
ENCERRADAS = ("Concluída", "Cancelada")
_EST = {"filhas": {}, "ligadas": {}, "ts": 0.0, "erro": "", "lendo": False, "carregado": False}
_TRAVA = threading.Lock()
_TRAVA_DISCO = threading.Lock()


def _arquivo():
    """O arquivo da cópia; None fora de um app ou sem pasta de dados (aí a cópia fica só na memória)."""
    from flask import current_app, has_app_context
    if not has_app_context():
        return None
    from ...cadastro.ligacoes import pasta_dados
    try:
        return pasta_dados(current_app.config).joinpath(*ARQUIVO)
    except RuntimeError:
        return None


def _carregar():
    """A cópia do disco, uma vez por processo; a memória que já tem leitura não é trocada pelo disco."""
    if _EST["carregado"]:
        return
    arq = _arquivo()
    if arq is None:
        return
    with _TRAVA_DISCO:
        if _EST["carregado"]:
            return
        _EST["carregado"] = True
        if _EST["ts"]:
            return
        try:
            d = json.loads(gzip.decompress(arq.read_bytes()).decode("utf-8"))
        except (OSError, ValueError, EOFError):
            return
        if not isinstance(d, dict) or d.get("formato") != FORMATO or not isinstance(d.get("filhas"), dict) \
                or not isinstance(d.get("ligadas"), dict):
            return
        _EST.update(filhas=d["filhas"], ligadas=d["ligadas"], ts=float(d.get("ts") or 0), erro=d.get("erro") or "")


def _gravar():
    """Trocada de uma vez (rascunho ao lado + `os.replace`): o reinício no meio nunca lê meio arquivo. A falha do disco só
    vai ao log (a tela segue com a memória)."""
    arq = _arquivo()
    if arq is None or not _EST["ts"]:
        return
    corpo = {"formato": FORMATO, "ts": _EST["ts"], "filhas": _EST["filhas"], "ligadas": _EST["ligadas"],
             "erro": _EST["erro"]}
    with _TRAVA_DISCO:
        tmp = arq.with_name(f"{arq.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            arq.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_bytes(gzip.compress(json.dumps(corpo, ensure_ascii=False).encode("utf-8"), 6))
            os.replace(tmp, arq)
        except OSError as e:
            logging.warning("Filhas dos casos de ETM: não gravei a cópia em disco (%s)", e)
            try:
                tmp.unlink()
            except OSError:
                pass


def _encerrada(o) -> bool:
    return (o or {}).get("status") in ENCERRADAS


def dados() -> dict:
    _carregar()
    return {"filhas": {k: list(v) for k, v in _EST["filhas"].items()}, "ligadas": dict(_EST["ligadas"]),
            "lido": _EST["ts"], "erro": _EST["erro"]}


def reler(pais: list[dict], ligadas: list[str], carimbar: bool = True) -> dict:
    """Relê (síncrona) as filhas das `pais` e as `ligadas`; devolve o novo `dados()`. Nada que a cópia já leu sai dela: o
    caso que se resolve tira as pais da lista, mas a dobra (`casos.montar`) refaz a história inteira a cada vez e as filhas
    de ciclos passados não podem sumir da linha do tempo (spec: "História perdida. Nada do que já existe [...] some"). O que
    falhou ou não precisou de releitura fica como estava.

    `carimbar=False` é a releitura parcial da OS que alguém acabou de ligar ao caso (03/12/2026): só as pedidas mudam, e a
    hora (`ts`) e o `erro` da cópia ficam como estavam. A hora é da rodada INTEIRA: carimbada por uma OS só, a cópia
    pareceria nova e o `manter_quente` adiaria por 30 min a volta de todas as outras pai.

    A resposta traz também `falhas`, as chaves (o `wid` da pai, o nº da ligada) que não vieram: a virada relê só essas
    (04/12/2026, o 429 no fim da rajada das 79 pai; reler todas encheria a cota de novo)."""
    _carregar()
    velhas, velhas_lig = _EST["filhas"], _EST["ligadas"]
    filhas, lig, falharam = dict(velhas), dict(velhas_lig), []
    for p in pais:
        wid = p.get("wid")
        if not wid:
            continue
        k = str(wid)
        antes = velhas.get(k)
        if antes is not None:
            filhas[k] = antes
        # a filha concluída não se relê (spec 4.3). A lista vazia é dado lido ("sem filhas"), não falta de cópia: com o
        # `and antes` a pai concluída sem filha se relia a cada volta (M2 da revisão final, 04/12/2026)
        if _encerrada(p) and antes is not None and all(_encerrada(f) for f in antes):
            continue
        try:
            filhas[k] = os_equipe.filhas(wid)
        except Exception:               # noqa: BLE001 — 429 ou rede: fica o que a cópia tinha dessa pai
            falharam.append(k)
    for folio in ligadas:
        k = str(folio)
        antes = velhas_lig.get(k)
        if antes is not None:
            lig[k] = antes
            if _encerrada(antes):
                continue
        try:
            o = os_equipe.ler_os(k)
        except Exception:               # noqa: BLE001
            falharam.append(k)
            continue
        if o is not None:
            lig[k] = o
    _EST.update(filhas=filhas, ligadas=lig)
    falhas = len(falharam)
    if carimbar:
        _EST.update(ts=time.time(), erro=f"{falhas} OS não puderam ser relidas; ficou a cópia anterior" if falhas else "")
    elif falhas:
        logging.warning("Filhas dos casos de ETM: %s OS da releitura parcial não puderam ser relidas", falhas)
    _gravar()
    return {**dados(), "falhas": falharam}


def _reler(app, pais, ligadas, carimbar=True):
    try:
        with app.app_context():
            reler(pais, ligadas, carimbar)
    except Exception as e:              # noqa: BLE001 — a rodada seguinte tenta de novo
        if carimbar:
            _EST["erro"] = str(e)[:200]
        else:                           # a parcial não fala pela cópia inteira
            logging.warning("Filhas dos casos de ETM: a releitura parcial falhou (%s)", str(e)[:200])
    finally:
        _EST["lendo"] = False


def pedir_releitura(app, pais: list[dict], ligadas: list[str], carimbar: bool = True) -> None:
    """A releitura por trás (síncrona com TESTING); uma só por vez. `carimbar`: o do `reler`."""
    with _TRAVA:
        if _EST["lendo"]:
            return
        _EST["lendo"] = True
    if app.config.get("TESTING"):
        _reler(app, pais, ligadas, carimbar)
        return
    from ...casca import fracttal_conta          # a leitura por trás declara o fundo (o teto do porteiro)
    threading.Thread(target=fracttal_conta.de_fundo("fundo:nexus-etm-filhas", _reler),
                     args=(app, pais, ligadas, carimbar), daemon=True, name="nexus-etm-filhas").start()


def _tique(app, fonte: Callable[[], tuple[list[dict], list[str]]], agora: float | None = None) -> bool:
    agora = time.time() if agora is None else agora
    if not leitura.usada_ha(leitura.USO_S, agora):
        return False
    with app.app_context():
        _carregar()
        if _EST["ts"] and agora - _EST["ts"] < VALIDADE_S:
            return False
        pais, ligadas = fonte()
    pedir_releitura(app, pais, ligadas)
    return True


def manter_quente(app, fonte: Callable[[], tuple[list[dict], list[str]]]) -> None:
    """A volta de cada minuto (`_tique`), numa thread; a `fonte` roda dentro do `app_context`."""
    def laco():
        while True:
            time.sleep(QUENTE_S)
            try:
                _tique(app, fonte)
            except Exception:           # noqa: BLE001 — a volta seguinte tenta de novo
                pass
    threading.Thread(target=laco, daemon=True, name="nexus-etm-filhas-quente").start()


def limpar() -> None:
    _EST.update(filhas={}, ligadas={}, ts=0.0, erro="", lendo=False, carregado=False)
