"""O Início do setor Segurança: de onde vêm os números (12/12/2026).

Levi, 12/12/2026, com o Início da Performance aprovado: "já começa a montar o de chamados e o de segurança [...] eu quero
que siga esse mesmo padrão visual [...] as bases que você usou, todo o background construído, eu quero que seja passado
para os demais"; e, antes de descansar: "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa,
eu mudo." Nasceu só para o administrador e foi liberado ao setor Segurança no mesmo dia, depois de ele ver
(o registro `nexus/inicio`).

O Início NÃO calcula nada de novo: cada número é o da tela dona, pela função que ela já usa, e o painel leva a ela.
- `pts`: as PTs esperando o De acordo, pela leitura da APR e PT (`campo/visao.pts`, a mesma da Central de atenção).
- `ext`: os extintores pela leitura da tela Extintores (`hseq/extintores.extintores`), com as exclusões e as edições da
  Segurança (`hseq/decisoes.separar`), a conta da faixa de números dela (`extintores.contar`), o agrupamento por usina
  dela (`extintores.por_usina`) e os vencidos por dia do "O que mudou nos atrasados" (`extintores_mudou.comparar`, pela
  foto diária de `extintores_historico`).
- `luvas`: as luvas isolantes pela leitura da EPI e EPC (`hseq/epi.luvas` e `epi.contar`).
- `mesa`: o que pede ação por cliente e as pendências, pela conta da Mesa da Segurança (`torres/hseq._pendencias` e
  `_cartoes`, as mesmas da Mesa, da planilha e do e-mail semanal).

As leituras das telas donas já ficam guardadas por elas (5 min, `visao._ler`; as decisões, 1 min); aqui só mora a cópia
do bloco (`copia.Copia`, 60 s) para a página nunca esperar. Nada de Fracttal, de fonte paga nem de gravação.

Ficaram de fora (no esboço estavam "a ligar"): a documentação dos colaboradores e os incidentes. A documentação tem nome
de pessoa em cada linha e a conta dela mora na tela Colaboradores; os incidentes são lidos do App de Campo a cada
visita. Entram quando o Levi pedir, cada um pela função da tela dele.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from . import seguranca_vista as SV
from .copia import Copia

NOME = "Segurança"                      # o que o registro dos Inícios (`nexus/inicio`) pede de cada setor
TEMPLATE = "_inicio_seguranca.html"
CSS = "inicio-seguranca.css"            # só a largura da gaveta das PTs; o resto é o visual comum (`inicio-setor.css`)
FOTO_VALE_S = 1800                      # a foto diária muda uma vez por dia (06:00): relida a cada 30 min, não a cada 60 s
_BRT = timezone(timedelta(hours=-3))
_FOTO = {"t": 0.0, "cru": None}


def _hm(leitura) -> str:
    """A hora de Brasília em que a tela dona leu (o `lido_em` da leitura dela)."""
    try:
        return datetime.fromtimestamp(leitura.lido_em, _BRT).strftime("%H:%M")
    except Exception:       # noqa: BLE001 — sem a hora, o bloco só não a mostra
        return ""


def _porque(erro) -> str:
    """O erro da leitura numa frase curta (a tela dona mostra o texto inteiro)."""
    t = " ".join(str(erro or "").split())
    return t if len(t) <= 110 else t[:107] + "..."


# ── as fontes: cada uma é a leitura de uma tela dona ────────────────────────────────────────────────────────────────
def _pts(app) -> dict:
    """As PTs esperando o De acordo, pela leitura da APR e PT. Sem pessoa nenhuma: só a usina, o cliente e a idade."""
    from ..campo import visao
    lp = visao.pts()
    if lp.erro:
        return {"ok": False, "motivo": f"As PTs do App não foram lidas agora: {_porque(lp.erro)}."}
    d = lp.dados or {}
    hoje = visao._agora().date()
    ag = d.get("aguardando") or []
    desde = (hoje - timedelta(days=SV.DIAS_SERIE - 1)).isoformat()
    pedidas: dict[str, int] = {}
    for p in ag + (d.get("historico") or []):       # as pedidas por dia: as que esperam e as já decididas
        k = p["criada"].date().isoformat() if p.get("criada") else ""
        if k >= desde:
            pedidas[k] = pedidas.get(k, 0) + 1
    return {"ok": True, "lido": _hm(lp), "hoje": hoje.isoformat(), "parada_min": visao.PT_PARADA_MIN,
            "mediana_min": (d.get("resumo") or {}).get("espera_mediana_min"), "pedidas": pedidas,
            "aguardando": [{"usina": p.get("usina") or "", "usina_id": p.get("usina_id"), "cliente": p.get("cliente") or "",
                            "idade_min": p.get("idade_min") or 0, "parada": bool(p.get("parada")),
                            "nao": bool(p.get("respostas_nao")),
                            "dia": p["criada"].date().isoformat() if p.get("criada") else ""} for p in ag]}


def _foto(cfg) -> dict:
    """O livro da foto diária dos extintores, guardado por 30 min (a tela dona só o lê quando alguém abre a seção)."""
    agora = time.monotonic()
    if _FOTO["cru"] is None or agora - _FOTO["t"] > FOTO_VALE_S:
        from ..hseq import extintores_historico as HIST
        _FOTO.update(cru=HIST.ler(cfg), t=agora)
    return _FOTO["cru"]


def _vencidos_por_dia(app, todas, nrs, excluidos, hoje) -> tuple[list | None, str]:
    """([[dia, vencidos ou None, como]], "") dos últimos 30 dias, pela conta do "O que mudou nos atrasados" (a foto diária
    e, hoje, a conta de agora), ou (None, por que não há barras). Só de onde há foto: antes da 1ª foto a tela dona
    ESTIMA pela validade de hoje, e a estimativa não entra aqui (não sabe o que foi resolvido). Dia sem foto: None."""
    from ..hseq import extintores_historico as HIST
    from ..hseq import extintores_mudou as MUDOU
    try:
        cru = _foto(app.config)
    except Exception as e:      # noqa: BLE001 — sem a foto, o painel fica com o número e diz que as barras não vieram
        return None, f"A foto diária dos extintores não foi lida agora ({type(e).__name__})."
    gravados = HIST.dias_gravados(cru)
    if not gravados:
        return None, "A foto diária dos extintores ainda não tem dias gravados."
    de = max(hoje - timedelta(days=SV.DIAS_SERIE - 1), min(gravados))
    # o código da foto que saiu da tela liga pela usina dele, como na tela dona (sem filtro nenhum: todos passam)
    por_usina = {x["usina_id"]: x for x in todas + nrs + excluidos if x.get("usina_id")}
    r = MUDOU.comparar(cru, todas, hoje, de, lambda _x: True, por_usina)
    return [[b["dia"].isoformat(), None if b["antigos"] is None else b["antigos"] + b["novos"], b["como"]]
            for b in r["barras"]], ""


def _ext(app) -> dict:
    """Os extintores como a tela Extintores os conta: o livro do App com as exclusões e as edições da Segurança, os não
    reconhecidos fora de todas as contas."""
    from ..campo import visao
    from ..hseq import decisoes as DEC
    from ..hseq import extintores as EXT
    le = EXT.extintores()
    d = le.dados or {}
    if le.erro:
        return {"ok": False, "motivo": f"Os extintores não foram lidos agora: {_porque(le.erro)}."}
    if not d.get("aba_existe"):
        return {"ok": False, "motivo": "Os extintores ainda não chegaram ao banco."}
    if d.get("colunas_faltando"):
        return {"ok": False, "motivo": "O livro dos extintores chegou sem uma coluna da conta: "
                                       + ", ".join(d["colunas_faltando"]) + "."}
    est = DEC.ler(app.config)
    todas, nrs, excluidos = DEC.separar(d.get("extintores") or [], d.get("nao_reconhecidos") or [], est)
    hoje = d.get("hoje") or visao._agora().date()
    usinas = []
    for s in EXT.por_usina(todas):
        venc = [x["vence"] for x in s["extintores"] if x["atrasado"] and x.get("vence")]
        perto = [x["vence"] for x in s["extintores"] if x["perto"] and x.get("vence")]
        usinas.append({"usina": s["usina"], "cliente": s["cliente"], "qtd": s["qtd"], "atrasado": s["atrasado"],
                       "perto": s["perto"], "sem_validade": s["sem_validade"], "sem_atualizacao": s["sem_atualizacao_qtd"],
                       "venceu": min(venc).isoformat() if venc else "", "vence": min(perto).isoformat() if perto else "",
                       "conferencia": s["conferencia"].isoformat() if s.get("conferencia") else ""})
    vencem: dict[str, int] = {}
    sem_conf = dict.fromkeys(("ate60", "ate90", "mais90", "nunca"), 0)
    for x in todas:
        if not x["atrasado"] and x.get("vence"):
            k = x["vence"].strftime("%Y-%m")
            vencem[k] = vencem.get(k, 0) + 1
        if x["sem_atualizacao"]:
            dias = x.get("dias_conferencia")
            sem_conf["nunca" if dias is None else "ate60" if dias <= 60 else "ate90" if dias <= 90 else "mais90"] += 1
    serie, serie_motivo = _vencidos_por_dia(app, todas, nrs, excluidos, hoje)
    return {"ok": True, "lido": _hm(le), "publicado_em": d.get("publicado_em") or "", "hoje": hoje.isoformat(),
            "contas": EXT.contar(todas), "usinas": usinas, "vencem": vencem, "sem_conferencia": sem_conf,
            "serie": serie, "serie_motivo": serie_motivo,
            # sem as decisões lidas, as exclusões da Segurança não saíram da conta: o bloco diz
            "aviso": "as exclusões e as edições da Segurança não foram lidas agora" if est.get("erro") else ""}


def _luvas(app) -> dict:
    """As luvas isolantes pela última resposta da ronda diária, como a tela EPI e EPC conta."""
    from ..hseq import epi as EPI
    lu = EPI.luvas()
    if lu.erro:
        return {"ok": False, "motivo": f"As rondas das luvas não foram lidas agora: {_porque(lu.erro)}."}
    d = lu.dados or {}
    us = d.get("usinas") or []
    hoje = d.get("hoje")
    return {"ok": True, "lido": _hm(lu), "contas": EPI.contar(us), "dias_sem": EPI.DIAS_SEM_VERIFICAR,
            "nunca": sum(1 for u in us if u["situacao"] == "sem_verificacao" and not u.get("ultima")),
            # o App mudou o rótulo da pergunta? há rondas com checklist e nenhuma resposta das luvas (a tela dona diz)
            "sem_resposta": bool(d.get("rondas_com_checklist")) and not d.get("respostas"),
            # a lista já vem da tela na ordem dela: a que está sem luvas há mais tempo primeiro
            "sem_luvas": [{"usina": u["usina"], "cliente": u.get("cliente") or "",
                           "desde": u["desde"].isoformat() if u.get("desde") else "",
                           "ha": (hoje - u["desde"]).days if hoje and u.get("desde") else None,
                           "ultima": u["ultima"]["dia"].isoformat() if u.get("ultima") else ""}
                          for u in us if u["situacao"] == "sem_luvas"]}


def _mesa(app) -> dict:
    """O que pede ação, por cliente, e as pendências: a conta da Mesa da Segurança sem filtro nenhum (a mesma chamada do
    e-mail semanal, `hseq/email_semanal.da_semana`). A fonte que a Mesa não leu vai em `erros` e as outras seguem."""
    from ..hseq import epi as EPI
    from ..hseq import extintores as EXT
    from ..torres.hseq import AGIR, _cartoes, _pendencias
    p = _pendencias({})
    erros = {k: _porque(v) for k, v in (p.get("erros") or {}).items()}
    if len(erros) >= 3:
        return {"ok": False, "motivo": "Nenhuma das fontes da Mesa da Segurança respondeu agora."}
    L = p["listas"]
    return {"ok": True, "lido": p.get("lido") or "", "erros": erros, "n": {k: len(v) for k, v in L.items()},
            "nr_usinas": len({EXT.chave_usina(x) for x in L["nr"]}), "dias_sem": EPI.DIAS_SEM_VERIFICAR,
            "clientes": [{"nome": c["nome"], "total": c["total"], **{k: c[k] for k, _rot in AGIR}}
                         for c in _cartoes(L, "cliente")],
            "rondas": [{"usina": r["usina"], "pedida_em": str(r.get("pedida_em") or ""), "feitos": r["feitos"],
                        "total": r["total"]} for r in L["ronda"]]}


FONTES = {"pts": _pts, "ext": _ext, "luvas": _luvas, "mesa": _mesa}
_C = Copia("seguranca", FONTES)


def limpar() -> None:
    """Os testes começam sem cópia e sem a foto diária guardada."""
    _C.limpar()
    _FOTO.update(t=0.0, cru=None)


def aquecer(app) -> None:
    """A leitura feita agora, por trás (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min)."""
    _C.aquecer(app)


def bloco(app) -> dict:
    """O que o `_inicio_seguranca.html` desenha, sem esperar ninguém (o contrato do registro `nexus/inicio`)."""
    return SV.vista(_C.ler(app))
