"""O Início do setor Performance: de onde vêm os números (12/12/2026).

Levi, 12/12/2026: "o início vai ser baseado no setor da pessoa [...] vamos começar pela performance"; "ser um geralzão
[...] KPIs com gráficos, e aí a pessoa clica e vai se direcionando"; e, aprovado o esboço: "pode implementar para o time
de performance, inclusive os administradores".

O Início NÃO calcula nada de novo: cada número é o da tela dona, e o painel leva a ela.
- Da Plataforma de Performance, UM pedido pela ponte: `GET /api/inicio/performance` (a conta mora lá, em
  `plataforma/inicio_performance.py`): o resultado do mês pelo PR com expurgos (a Análise das usinas), os dados
  suspeitos, os trackers parados sem chamado nem OS e as strings sem corrente (Ocorrências), as usinas sem comunicação
  (o tempo real) e os chamados de tracker em aberto.
- Do próprio Nexus: os furos de coleta (a conta guardada da Validação de dados › Furos de coleta, pela regra da tela:
  `coletas/furos_resumo.py`), os casos de ETM que esperam o analista (o retrato da Validação de dados › ETMs) e as
  demandas para o setor (a Caixa de entrada).

A página NUNCA espera: `copia()` devolve o que há guardado e, vencido (60 s), relê por trás, numa thread só. Sem cópia
(o Nexus acabou de subir) a página abre dizendo que está lendo, e o `inicio-setor.js` busca o bloco de novo. Cada
parte que não veio diz o motivo e as outras seguem; nada vira zero por falta de leitura.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

NOME = "Performance"                            # o que o registro dos Inícios (`nexus/inicio`) pede de cada setor
TEMPLATE = "_inicio_performance.html"
CAMINHO = "/api/inicio/performance"
VALIDADE_S = 60                     # a plataforma guarda a resposta dela por 60 s: reler antes disso traz a mesma
ESPERA_FALHA_S = 30
# os estados do caso de ETM em que a vez é do analista (`etm/fluxo.QUEM_AGE`): a sugestão que ele confirma ou descarta, o
# caso aberto que ele assume e o que voltou com as OS concluídas, a conferir. O "tratando" espera o campo, não ele
ESPERAM_O_ANALISTA = ("sug", "abe", "con")
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_COPIA = {"t": 0.0, "lido": False, "plataforma": None, "motivo": "", "nexus": {}, "lido_em": ""}
_EM_CURSO = [False]


def limpar() -> None:
    """Os testes começam sem cópia."""
    with _TRAVA:
        _COPIA.update(t=0.0, lido=False, plataforma=None, motivo="", nexus={}, lido_em="")
        _EM_CURSO[0] = False


# ── a plataforma, pela ponte ─────────────────────────────────────────────────────────
def ler(cfg) -> tuple[dict | None, str]:
    """(o resumo da plataforma, "") ou (None, por que não veio). Nunca levanta."""
    from . import ponte
    url, token = cfg.get("NEXUS_PLATAFORMA_URL"), cfg.get("NEXUS_PLATAFORMA_TOKEN")
    if not url or not token:
        return None, "A Plataforma de Performance não está ligada a este Nexus (a ponte)."
    try:
        r = ponte.enviar(**ponte.montar_pedido(url, token, "GET", CAMINHO, [], None, None))
        ok = {str(k).lower(): v for k, v in r.headers.items()}.get("x-nexus-leitura-ok") == "1"
        if r.status_code != 200 or not ok:
            return None, f"A Plataforma de Performance não entregou o resumo agora (resposta {r.status_code})."
        d = r.json()
    except Exception as e:          # noqa: BLE001 — a plataforma fora (ou ocupada) não derruba o Início
        return None, f"A Plataforma de Performance não respondeu agora ({type(e).__name__})."
    if not isinstance(d, dict) or not d.get("ok"):
        return None, "A Plataforma de Performance respondeu sem o resumo."
    return d, ""


# ── o que é do próprio Nexus ─────────────────────────────────────────────────────────
def _etm(app) -> dict:
    """Os casos de ETM em que a vez é do analista (Levi, 12/12/2026: "casos de ETMs esperando analista, está na parte de
    validação de dados, ETMs")."""
    from .etm import retrato as RT
    r = RT.retrato()
    if not r.lido:
        return {"ok": False, "motivo": r.erro or "A leitura das OS de ETM ainda não terminou."}
    por: dict[str, int] = {}
    for c in r.casos.values():
        por[c.estado] = por.get(c.estado, 0) + 1
    return {"ok": True, "n": sum(por.get(k, 0) for k in ESPERAM_O_ANALISTA), "sug": por.get("sug", 0),
            "abe": por.get("abe", 0), "con": por.get("con", 0), "tra": por.get("tra", 0), "aviso": r.erro or ""}


def _demandas(app) -> dict:
    """As demandas para o setor Performance (a aba "Do meu setor" da Caixa de entrada)."""
    from ..cadastro import setor_ids as SID
    from ..comando import demandas as DM
    c = DM.contas_do_setor(SID.PERFORMANCE)
    if c is None:
        return {"ok": False, "motivo": "As demandas ainda estão sendo lidas."}
    return dict(c, ok=True)


def _furos(app) -> dict:
    """O resumo dos furos de coleta do mês pela conta guardada, com as validações da equipe e o que os casos de ETM
    explicam (as paradas do COS já vêm na conta). Não pede a recontagem: só quando não há conta ou ela é de outro dia."""
    from ..torres.performance import furos_tela as FT
    from .coletas import furos_etm as FE
    from .coletas import furos_resumo as FR
    s = FT.servico(app)
    res, rodando = s.guardado()
    hoje = FT._hoje(app)
    if not res or res.get("_dia") != hoje.isoformat():
        res, rodando = s.resultado()
    if not res or not res.get("months"):
        return {"ok": False, "motivo": "A conta dos furos de coleta está rodando." if rodando
                else (s.erro or "A conta dos furos de coleta ainda não rodou.")}
    avisos = []
    try:
        conf, _rev = FT._conf().ler()
    except Exception as e:          # noqa: BLE001 — sem as validações o número sai maior, e o bloco diz
        conf = {}
        avisos.append(f"as validações da equipe não abriram ({type(e).__name__})")
    etm = {}
    try:
        janelas, aviso = FT._janelas_etm(app)
        if janelas:
            etm = FE.cruzar(res["months"], janelas, lambda _cid: "")
        elif aviso:
            avisos.append("os casos de ETM não entraram")
    except Exception as e:          # noqa: BLE001
        avisos.append(f"os casos de ETM não entraram ({type(e).__name__})")
    r = FR.resumo(res, conf, etm, FR.mes_da_conta(res, hoje.strftime("%Y-%m")))
    if not r:
        return {"ok": False, "motivo": "A conta dos furos de coleta não tem o mês."}
    feito = res.get("_feito")
    return dict(r, ok=True, calculando=bool(rodando), aviso="; ".join(avisos),
                feito_em=datetime.fromtimestamp(feito, _BRT).strftime("%d/%m %H:%M") if feito else "")


FONTES = {"etm": _etm, "demandas": _demandas, "furos": _furos}


def do_nexus(app, fontes=None) -> dict:
    out = {}
    for nome, f in (fontes or FONTES).items():
        try:
            out[nome] = f(app)
        except Exception as e:      # noqa: BLE001 — uma parte fora não derruba as outras
            app.logger.warning("Início da Performance: a parte %s não respondeu", nome, exc_info=True)
            out[nome] = {"ok": False, "motivo": f"Não respondeu agora ({type(e).__name__})."}
    return out


# ── a cópia ──────────────────────────────────────────────────────────────────────────────────
def atualizar(app, leitor=None, fontes=None) -> None:
    """Relê tudo agora (a thread por trás; os testes chamam direto, com o leitor e as fontes de mentira)."""
    try:
        with app.app_context():
            d, motivo = (leitor or ler)(app.config)
            nx = do_nexus(app, fontes)
    except Exception as e:          # noqa: BLE001
        d, motivo, nx = None, f"A leitura falhou ({type(e).__name__}).", None
    with _TRAVA:
        # a plataforma que falhou agora não apaga a leitura boa de antes: ela segue na tela, com a hora dela e o motivo
        if d is not None:
            _COPIA.update(plataforma=d, lido_em=datetime.now(_BRT).strftime("%d/%m %H:%M"))
        if nx is not None:
            _COPIA["nexus"] = nx
        _COPIA.update(t=time.monotonic(), lido=True, motivo=motivo)
        _EM_CURSO[0] = False


def aquecer(app) -> bool:
    """A leitura feita agora, na thread de quem chama (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min). Com
    outra em curso, não começa uma segunda. True = releu."""
    with _TRAVA:
        if _EM_CURSO[0]:
            return False
        _EM_CURSO[0] = True
    atualizar(app)
    return True


def copia(app, em_fundo=True) -> dict:
    """{"lido", "plataforma", "motivo", "nexus", "lido_em", "renovando"} SEM esperar ninguém; vencida, a leitura começa
    por trás (`renovando`: a página busca o bloco de novo e troca os números).
    `lido` False = nunca leu (logo depois de subir). Nos testes nada é lido sozinho (nem rede, nem banco): o teste chama
    `atualizar` com as fontes dele."""
    agora = time.monotonic()
    with _TRAVA:
        prazo = ESPERA_FALHA_S if (_COPIA["motivo"] or not _COPIA["lido"]) else VALIDADE_S
        dispara = (not _COPIA["lido"] or agora - _COPIA["t"] > prazo) and not _EM_CURSO[0]
        dispara = dispara and em_fundo and not app.config.get("TESTING")
        if dispara:
            _EM_CURSO[0] = True
        renovando = _EM_CURSO[0]
    if dispara:
        threading.Thread(target=atualizar, args=(app,), name="nexus-inicio-performance", daemon=True).start()
    with _TRAVA:
        return {"lido": _COPIA["lido"], "plataforma": _COPIA["plataforma"], "motivo": _COPIA["motivo"],
                "nexus": dict(_COPIA["nexus"]), "lido_em": _COPIA["lido_em"], "renovando": renovando}


def bloco(app) -> dict:
    """O que o `_inicio_performance.html` desenha, sem esperar ninguém (o contrato do registro `nexus/inicio`)."""
    from . import inicio_vista as IV
    return IV.vista(copia(app))
