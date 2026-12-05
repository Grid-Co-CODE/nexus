"""O retrato da hora dos casos de ETM (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos): o livro
`nexus_etm_casos`, a cópia das OS de ETM do Fracttal (`leitura`), a cópia das filhas e das OS ligadas à mão (`filhas`) e o
cadastro (a ligação da OS com a usina), juntados pelo `casos.montar`. É o que a tela, a gaveta, as ações e a página da OS
leem: uma conta só, para as quatro nunca discordarem do estado de um caso.

Sem a cópia do Fracttal não há casos (`lido=False`, `casos={}`): os passos automáticos (a OS nova, a 1ª filha, a conclusão
das OS pai) saem dela, e montar sem ela devolveria cada caso ao estado da virada (Review Focus do plano: a subida a frio
sem `etm.json.gz`, ou o Fracttal fora). Pelo mesmo motivo o cadastro fora também dá `casos={}`: sem ele nenhuma OS liga à
usina. Nos dois, o retrato NÃO levanta: `erro` diz o que faltou e quem lê decide o que mostrar (a tela, "lendo"; as ações,
a recusa). A `virada` sai do livro sozinho e vale mesmo assim.

Os campos (`Retrato`, em dia em 04/12/2026, M4 da revisão final): `casos` e `contas` (o `casos.montar`: `sem_ligacao`,
`ignorados`, `virada_em`, `sem_hora`); `oss` (folio → a OS, das três cópias); `etms_da_usina` e `usina` (o cadastro);
`lido` (a cópia de ETM existe), `filhas_lidas` e `filhas_erro` (a cópia das filhas leu uma vez; a última releitura dela
que não veio inteira), `livro_lido` (o livro respondeu alguma vez) e `virada`; `erro` (o que faltou, em texto para a
tela). E o que as ações precisam para refazer a conta dentro da trava com o livro relido: `eventos`, `copia`,
`usina_da_os` (None = sem cadastro) e `cadastro` (os `usina_id`, para o Apontar). E `diagnosticos` (05/12/2026), o
catálogo dos diagnósticos do caso ({id: nome}).
"""
from dataclasses import dataclass, field
from typing import Callable

from . import casos as _casos
from . import diagnosticos as _diag
from . import filhas, leitura, livro
from .casos import Caso, _folio, _inteiro


@dataclass
class Retrato:
    casos: dict[int, Caso]
    contas: dict
    oss: dict[str, dict]                  # folio → a OS da cópia de ETM, das ligadas ou das filhas (nessa ordem)
    etms_da_usina: dict[int, list[str]]   # os códigos das ETMs de cada usina no Fracttal
    usina: Callable[[int], dict]          # {"usina", "cliente"} do cadastro
    lido: bool                            # a cópia das OS de ETM do Fracttal existe
    filhas_lidas: bool                    # a cópia das filhas já foi lida uma vez
    virada: bool                          # o livro tem o `migracao`: sem ele não há caso
    erro: str
    # o que o `casos.montar` recebeu: as ações refazem a conta com o livro relido DENTRO da trava e as mesmas cópias
    eventos: list[dict] = field(default_factory=list, repr=False)
    copia: dict = field(default_factory=lambda: {"oss": [], "filhas": {}, "ligadas": {}}, repr=False)
    usina_da_os: Callable | None = field(default=None, repr=False)   # None = sem o cadastro
    cadastro: frozenset = field(default_factory=frozenset, repr=False)   # os `usina_id` do cadastro (o Apontar)
    livro_lido: bool = field(default=True, repr=False)   # False: o livro nunca respondeu (nem a leitura de antes)
    # a última releitura da cópia das filhas que não veio inteira (`filhas.dados()["erro"]`): a tela diz numa linha e
    # segue com a cópia guardada (R31 da revisão final, 04/12/2026: até então ficava só no dado)
    filhas_erro: str = field(default="", repr=False)
    # o catálogo dos diagnósticos (05/12/2026): {id: nome}, os 4 do app de ETM e os que as pessoas acrescentaram na gaveta
    # (`diagnosticos.catalogo`, lido do livro); a gaveta, a linha do tempo e a página da OS dizem o nome por ele
    diagnosticos: dict = field(default_factory=lambda: _diag.catalogo([]), repr=False)


def _base():
    """O cadastro e o ligador (o mesmo do Campo · App e da Confiabilidade); o teste troca esta função."""
    from ...campo import visao
    return visao._Base()


def _sem_usina(_o) -> tuple:
    return None, None


def _sem_cadastro(uid) -> dict:
    return {"usina": f"Usina {uid}", "cliente": ""}


def _todas_as_os(oss_etm: list[dict], fil: dict, lig: dict) -> dict[str, dict]:
    """A mesma OS em mais de uma cópia vale a PRIMEIRA que a tem, nesta ordem: a de ETM (relida de 5 em 5 min, contra 30
    das outras duas), as ligadas à mão e as filhas. Não é "a mais nova": as cópias não guardam a hora de cada OS, e a de
    ETM é a que se relê mais vezes (M4 da revisão final, 04/12/2026: a docstring dizia outra coisa que o código)."""
    out: dict[str, dict] = {}
    for o in oss_etm:
        if _folio(o.get("os")):
            out.setdefault(_folio(o.get("os")), o)
    for chave, o in lig.items():
        f = _folio(o.get("os")) or _folio(chave)
        if f:
            out.setdefault(f, o)
    for lista in fil.values():
        for o in lista or []:
            if _folio(o.get("os")):
                out.setdefault(_folio(o.get("os")), o)
    return out


def retrato() -> Retrato:
    """O retrato de agora. Não levanta com o cadastro ou o banco fora: `erro` diz, e os casos saem vazios."""
    ld, fd, lv = leitura.dados(), filhas.dados(), livro.ler()
    eventos = list(lv.get("eventos") or [])
    erros = []
    if lv.get("erro"):
        antes = "; vale a leitura de antes" if lv.get("lido_em") else ""
        erros.append(f"O livro dos casos não respondeu agora ({lv['erro']}){antes}.")
    oss_etm, fil, lig = list(ld.get("os") or []), dict(fd.get("filhas") or {}), dict(fd.get("ligadas") or {})
    r = Retrato(casos={}, contas={}, oss=_todas_as_os(oss_etm, fil, lig), etms_da_usina={}, usina=_sem_cadastro,
                lido=bool(ld.get("lido")), filhas_lidas=bool(fd.get("lido")), virada=False, erro="", eventos=eventos,
                livro_lido=bool(lv.get("lido_em")), filhas_erro=str(fd.get("erro") or "").strip(),
                copia={"oss": oss_etm, "filhas": fil, "ligadas": lig},
                diagnosticos=_diag.catalogo(lv.get("diagnosticos") or []))

    def sem_casos(motivo: str) -> Retrato:
        # a virada é do livro sozinho: sai mesmo sem a cópia do Fracttal e sem o cadastro
        r.contas = _casos.montar(eventos, [], {}, {}, _sem_usina)[1]
        r.virada = r.contas["virada_em"] is not None
        r.erro = " ".join(erros + ([motivo] if motivo else []))
        return r

    if not r.lido:
        return sem_casos(f"A leitura do Fracttal falhou ({ld['erro']})." if ld.get("erro") else "")
    try:
        b = _base()
    except Exception as e:      # noqa: BLE001 — banco fora: o retrato diz e não quebra quem chama
        return sem_casos(f"O cadastro do Nexus não respondeu agora ({type(e).__name__}: {str(e)[:160]}): sem ele "
                         "nenhuma OS liga à usina.")
    ligacao: dict = {}

    def usina_da_os(o: dict) -> tuple:
        # a mesma usina e o mesmo código ligam igual: o ligador roda uma vez por par (as 1213 OS são de ~170 ETMs)
        chave = (str(o.get("usina") or ""), str(o.get("codigo") or ""))
        if chave not in ligacao:
            ligacao[chave] = b.lig.usina(chave[0], chave[1])
        return ligacao[chave]

    nomes: dict = {}

    def usina(uid) -> dict:
        if uid not in nomes:
            try:
                o = b.onde(uid)
            except Exception:   # noqa: BLE001 — a usina que o cadastro não descreve sai pelo número
                o = {}
            nomes[uid] = {"usina": o.get("usina") or f"Usina {uid}", "cliente": o.get("cliente") or ""}
        return nomes[uid]

    etms: dict[int, list[str]] = {}
    for codigo, nome in sorted((ld.get("etms") or {}).items()):
        uid = _inteiro(usina_da_os({"usina": nome, "codigo": codigo})[0])
        if uid is not None:
            etms.setdefault(uid, []).append(codigo)
    r.casos, r.contas = _casos.montar(eventos, oss_etm, fil, lig, usina_da_os)
    r.virada = r.contas["virada_em"] is not None
    r.etms_da_usina, r.usina, r.usina_da_os = etms, usina, usina_da_os
    r.cadastro = frozenset(u for u in (_inteiro(k) for k in b.por_id) if u is not None)
    r.erro = " ".join(erros)
    return r


def caso_por_id(r: Retrato, caso_id: str) -> Caso | None:
    return next((c for c in r.casos.values() if c.caso_id == caso_id), None)


def _no_ciclo(cic, folio: str) -> bool:
    return folio in cic.pais or any(folio in fs for fs in cic.filhas.values())


def caso_da_os(r: Retrato, folio) -> Caso | None:
    """O caso que tem a OS (pai ou filha) no ciclo atual; senão em algum ciclo passado; senão o caso da usina dela (a OS
    desligada do caso, ou ainda não juntada). None sem caso."""
    f = _folio(folio)
    if not f:
        return None
    for c in r.casos.values():
        if _no_ciclo(c.atual, f):
            return c
    for c in r.casos.values():
        if any(_no_ciclo(cic, f) for cic in c.ciclos):
            return c
    o = r.oss.get(f)
    if o is None or r.usina_da_os is None:
        return None
    return r.casos.get(_inteiro(r.usina_da_os(o)[0]))


def pais_e_ligadas(r: Retrato) -> tuple[list[dict], list[str]]:
    """O que a cópia das filhas relê (`filhas.manter_quente`): as OS pai dos casos em andamento (`{"wid", "os",
    "status"}`) e, delas, as que não estão na cópia de ETM (as ligadas à mão, que só a cópia das filhas lê). O `wid` da
    ligada que a cópia ainda não leu vem do `os_id` que o clique gravou no livro: a 1ª volta já lê as filhas dela, em vez
    de esperar a volta seguinte (30 min) para saber o `wid`.

    Sem o retrato pronto (sem a cópia do Fracttal, sem o cadastro, ou sem nenhuma leitura do livro) LEVANTA, em vez de
    devolver listas vazias: o `reler([], [])` carimbaria a hora da cópia das filhas sem ler nada, o `manter_quente` só
    voltaria 30 min depois (mesmo com a cópia do Fracttal chegando no minuto seguinte, a subida a frio) e a tela diria as
    filhas lidas. O laço do `manter_quente` engole o erro e tenta no minuto seguinte."""
    if not r.lido or r.usina_da_os is None or not r.livro_lido:
        raise RuntimeError(r.erro or "o retrato dos casos ainda não tem a cópia do Fracttal")
    da_copia_etm = {_folio(o.get("os")) for o in r.copia.get("oss") or []}
    wid_do_livro = {}
    for e in r.eventos:
        f, w = _folio(e.get("os_folio")), _inteiro(e.get("os_id"))
        if f and w:
            wid_do_livro[f] = w
    pais, ligadas, vistos = [], [], set()
    for uid in sorted(r.casos):
        c = r.casos[uid]
        if c.estado not in _casos.ANDAMENTO:
            continue
        for f in c.atual.pais:
            if f in vistos:
                continue
            vistos.add(f)
            o = r.oss.get(f) or {}
            wid = _inteiro(o.get("wid")) or wid_do_livro.get(f)
            if wid:
                pais.append({"wid": wid, "os": f, "status": o.get("status") or ""})
            if f not in da_copia_etm:
                ligadas.append(f)
    return pais, ligadas
