"""O Início do setor PCM: as fontes e a cópia (12/12/2026).

Levi, 12/12/2026, com o Início da Performance aprovado: "já começa a montar o de chamados e o de segurança [...] e o de
PCM [...] eu quero que siga esse mesmo padrão visual"; e, com o esboço pronto: "Monta tudo, deixa pronto. E aí, se eu
quiser mudar alguma coisa, eu mudo." O padrão é o de `nexus/inicio/CLAUDE.md`; a seção do setor está nele ("O Início do setor PCM").

Cada número é o da tela dona, pela função que ela já usa (nenhuma conta nova, nenhum livro novo, nada pedido ao
Fracttal):
- a semana: o Quadro da semana (`pcm.telas._quadro_semana`, a semana que ele abre sem pedir, e `pcm.quadro.estado`);
- fora da programação: a tela Fora da programação (`pcm.telas.linhas_fora`, com as justificativas do App);
- religamento, MPM do mês, handover, OS parada e OS que rola: os Insights do PCM (`pcm.insights_pcm.montar`); as linhas
  das OS paradas são as do Radar de Backlog, pela mesma conta do cartão (`acompanhamento.dados.abertas` e `backlog`);
- peças abaixo do mínimo: o Almoxarifado (`pcm.almoxarifado.montar`); o inventário a revisar, o número da aba
  Inventário (`pcm.inventario.revisao.resumo`); as demandas, a Caixa de entrada (`comando.demandas.contas_do_setor`).

A página nunca espera: lê a `Copia`, relida por trás. A validade é de 5 minutos (e não o minuto do padrão): a Gestão PCM
é um arquivo de ~15 MB e as fontes daqui já guardam o que leram por 5 minutos; reler a cada minuto só gastaria conta.
"""
from __future__ import annotations

from collections import Counter
from datetime import date

from .copia import Copia

NOME = "PCM"                                # o que o registro dos Inícios (`nexus/inicio`) pede de cada setor
TEMPLATE = "_inicio_pcm.html"
CSS = "inicio-pcm.css"
VALIDADE_S = 300

# a conta da Gestão PCM de uma versão do arquivo, num dia: a cópia relê de 30 em 30 s enquanto alguma parte falha, e
# percorrer as ~40 mil tarefas de novo sem o arquivo ter mudado seria conta jogada fora
_MEMO: dict = {}


def _num(sem: dict) -> int | None:
    """O número da semana ("2026-W50" → 50)."""
    try:
        return int(sem.get("num") or str(sem.get("week"))[-2:])
    except (TypeError, ValueError):
        return None


def _conta(c: Counter) -> dict:
    """Os quatro estados do Quadro (`quadro.ESTADOS`) nos três baldes do painel: a pausada é tarefa em andamento."""
    return {"n": sum(c.values()), "feitas": c["Finalizada"], "andamento": c["Em progresso"] + c["Pausada"],
            "nao": c["Não iniciada"], "pausadas": c["Pausada"]}


def _semana(app) -> dict:
    """A semana que o Quadro da semana abre sem pedir (a ativa do App; na falta dela, a mais nova), contada pelo estado
    de cada tarefa como o Quadro conta, por dia e por cliente; o que não coube nela e na semana seguinte já publicada."""
    from ..pcm import fama_quadro as FQ
    from ..pcm import quadro as Q
    from ..pcm import telas as T
    base = T._quadro_semana(app.config, None, None)
    lei, sem = base["leitura"], base["sem"]
    if sem is None:
        return {"ok": False, "motivo": "A programação da semana não foi lida agora."}
    sem, _plano = FQ.separar_da_semana(sem)          # as OS da FAMA não são tarefas do Quadro
    semana = str(sem["week"])
    tot, por_dia, por_cli = Counter(), {}, {}
    for r in sem.get("rows") or []:
        e = Q.estado(r)
        tot[e] += 1
        por_dia.setdefault(Q.dia_de(r.get("dia")), Counter())[e] += 1
        por_cli.setdefault(str(r.get("cliente") or "").strip() or "Sem cliente", Counter())[e] += 1
    try:
        seg = date.fromisocalendar(int(semana[:4]), int(semana[-2:]), 1)
    except ValueError:
        seg = None
    datas = sem.get("dates") or {}
    dias = []
    for i, d in enumerate(Q.DIAS):
        if d in por_dia:
            data = datas.get(d) or (date.fromordinal(seg.toordinal() + i).strftime("%d/%m") if seg else "")
            dias.append(dict(_conta(por_dia[d]), dia=d, data=data))
    depois = sorted((s for s in base["publicadas"] if str(s["week"]) > semana), key=lambda s: str(s["week"]))
    prox = None
    if depois:
        p, _plano = FQ.separar_da_semana(depois[0])
        pend = p.get("pendentes") or []
        prox = {"week": str(p["week"]), "num": _num(p), "pend": len(pend),
                "usinas": len({str(x.get("usina") or "") for x in pend} - {""})}
    return dict(_conta(tot), ok=True, week=semana, num=_num(sem), dias=dias, pend=len(sem.get("pendentes") or []),
                rascunho=base["fonte_sem"] == "rascunho", prox=prox, velha=bool(lei.velha),
                gerado=str((lei.dados or {}).get("geradoEm") or ""),
                clientes=[dict(_conta(c), cliente=nome) for nome, c in por_cli.items()])


def _gestao(app) -> dict:
    """Os cinco cartões dos Insights do PCM (`insights_pcm.montar`) e as linhas do Radar de Backlog pela conta do cartão
    "OS parada" (`insights_pcm.paradas`: as mesmas duas chamadas, para o número ser um só)."""
    from ..pcm import fonte
    from ..pcm import gestao as G
    from ..pcm import insights_pcm as I
    from ..pcm.acompanhamento import dados as A
    cfg = app.config
    lg, lb = fonte.ler_gestao(cfg), fonte.ler(cfg)
    if lg.dados is None:
        return {"ok": False, "motivo": "A Gestão PCM não foi lida agora."}
    hoje = G.hoje()
    chave = (id(lg.dados), lg.baixado_em, id(lb.dados), lb.baixado_em, hoje)
    if _MEMO.get("chave") == chave:
        return dict(_MEMO["r"], velha=bool(lg.velha))
    d = I.montar(lg.dados, lb.dados, hoje)
    ts = I._tarefas(lg.dados)
    ab = A.abertas(ts, hoje)
    radar = A.backlog(ts, ab, hoje)
    # o cliente de cada usina (os cartões dos Insights trazem só o nome curto dela), pelo nome do Fracttal
    cli = {}
    for u in {str(t.get("usina") or "") for t in ts} - {""}:
        cli.setdefault(A.curta(u), A.cliente_de(u))
    rel, mpm, ho, rol = d["religamento"], d["mpm"], d["handover"], d["rolagem"]
    r = {"ok": True, "gerado": str(lg.dados.get("geradoEm") or ""), "bd_lido": lb.dados is not None,
         "rel": {"abertas": rel["abertas"], "n": rel["n"], "regua": d["religamento_dias"],
                 "linhas": [{"os": x["os"], "usina": x["usina"], "cliente": cli.get(x["usina"], ""), "dias": x["dias"]}
                            for x in rel["linhas"]]},
         "mpm": {"n": mpm["n"], "mes": mpm["mes"],
                 "linhas": [{"usina": x["usina"], "cliente": cli.get(x["usina"], ""), "total": x["total"],
                             "feitas": x["feitas"], "vencidas": x["vencidas"]} for x in mpm["linhas"]]},
         "ho": {"n": ho["n"], "pior": ho["linhas"][0]["dias"] if ho["linhas"] else None},
         "rol": {"n": rol["n"], "min": d["rolagem_min"], "pior": rol["linhas"][0]["vezes"] if rol["linhas"] else None},
         "bkl": {"n": d["parada"]["n"], "idade": d["parada"]["dias"], "abertas": len(ab),
                 "linhas": [{"os": o["os"], "usina": o["u"], "cliente": o["cli"], "tipo": o["tipo"], "idade": o["idade"],
                             "pct": o["pct"]} for o in radar]}}
    _MEMO.update(chave=chave, r=r)
    return dict(r, velha=bool(lg.velha))


def _fora(app) -> dict:
    """As linhas da tela Fora da programação (`telas.linhas_fora`, como o `_ctx_fora` chama): as marcas que tiram a
    tarefa da programação e as justificativas do App do dia, menos as finalizadas no Fracttal. Só o que o painel
    desenha sai daqui: nem quem marcou nem a observação."""
    from ..pcm import motivos as M
    from ..pcm import telas as T
    cfg = app.config
    est = M.ler(cfg)
    if est.get("erro") and not est.get("lido_em"):
        return {"ok": False, "motivo": "O livro dos motivos não foi lido agora."}
    g = T._gestao_tarefas(cfg)
    linhas, finalizadas, _ilegiveis = T.linhas_fora(cfg, g, est)
    return {"ok": True, "gestao_ok": g is not None, "finalizadas": finalizadas, "velha": bool(est.get("velha")),
            "linhas": [{"os": str(l.get("os") or ""), "usina": l.get("usina_nome") or "", "cliente": l.get("cliente") or "",
                        "tarefa": l.get("tarefa") or "", "motivo": l.get("motivo") or "", "tira": bool(l.get("tira")),
                        "desde": str(l.get("desde") or ""), "desde_txt": str(l.get("desde_txt") or "")[:5],
                        "dias": l.get("dias")} for l in linhas]}


def _almox(app) -> dict:
    """Os números do alto do Almoxarifado e os cartões por almoxarifado, da conta guardada da tela (`almoxarifado.montar`)."""
    from ..pcm import almoxarifado as AX
    g = AX.montar()
    d = g.dados or {}
    if d.get("estado") != "ok":
        return {"ok": False, "motivo": d.get("aviso") or "O saldo do almoxarifado não foi lido agora."}
    k = d["kpis"]
    return {"ok": True, "abaixo": k["abaixo"], "no_limite": k["no_limite"], "unitario": k["saldo_unitario"],
            "almoxarifados": k["almoxarifados"], "ciclo": (d.get("ciclo") or {}).get("fim") or "", "aviso": d.get("aviso") or "",
            "linhas": [{"id": str(c.get("id") or ""), "nome": c.get("nome") or "", "abaixo": int(c.get("abaixo") or 0),
                        "no_limite": int(c.get("no_limite") or 0), "pecas": int(c.get("pecas") or 0)}
                       for c in d["por_almoxarifado"] if c.get("abaixo") or c.get("no_limite")]}


def _inventario(app) -> dict:
    """Quantas contagens do inventário esperam o PCM: o número da aba Inventário (`revisao.resumo`)."""
    from ..pcm.inventario import revisao as R
    r = R.resumo(app.config)
    if r is None:
        return {"ok": False, "motivo": "As contagens do inventário não foram lidas agora."}
    return {"ok": True, "n": int(r["n"])}


def _demandas(app) -> dict:
    """As demandas para o setor PCM (a aba "Do meu setor" da Caixa de entrada)."""
    from ..cadastro import setor_ids as SID
    from ..comando import demandas as DM
    c = DM.contas_do_setor(SID.PCM)
    if c is None:
        return {"ok": False, "motivo": "As demandas ainda estão sendo lidas."}
    return dict(c, ok=True)


FONTES = {"semana": _semana, "gestao": _gestao, "fora": _fora, "almox": _almox, "inventario": _inventario,
          "demandas": _demandas}
_C = Copia("pcm", FONTES, validade_s=VALIDADE_S)


def limpar() -> None:
    """Os testes começam sem cópia."""
    _C.limpar()
    _MEMO.clear()


def atualizar(app, fontes: dict | None = None) -> None:
    """Relê as fontes agora (os testes e a prova chamam com as fontes deles)."""
    _C.atualizar(app, fontes)


def bloco(app) -> dict:
    """O que o `_inicio_pcm.html` desenha, sem esperar ninguém (o contrato do registro `nexus/inicio`)."""
    from . import pcm_vista as V
    return V.vista(_C.ler(app))
