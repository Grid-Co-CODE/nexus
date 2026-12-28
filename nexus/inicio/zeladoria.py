"""O Início do setor Zeladoria: as fontes e a cópia (26/12/2026).

Levi, 26/12/2026: "faz uma visão de início focada na zeladoria, puxando ali programações, o que está mais urgente. Dá
uma olhada em tudo que está, todas as abas da zeladoria e puxa o que foi importante ali para o início deles"; e, com o
esboço na tela: "Pode implementar". O padrão é o de `nexus/inicio/CLAUDE.md`; a seção do setor está nele ("O Início do
setor Zeladoria").

De onde vem cada número: da tela dona, pela REGRA dela. As telas da Zeladoria são o clone do Radar, e as contas dele
rodam no navegador; no servidor quem as faz é o pacote `nexus/zeladoria/contas_radar` (a cópia fiel das funções do
clone, provada valor a valor contra ele: `tests/test_zeladoria_contas_radar_26_12.py`). Aqui não nasce conta nenhuma: cada
fonte chama a função do Radar com o nome que ela tem no clone e separa o que a página desenha.
- a programação: Planejamento, a Linha do tempo (`itensLinhaDoTempo`), sem o que já foi feito;
- os serviços atrasados: Serviços › Em andamento (`emAndamento`, a lista do `renderAndamento`, com os serviços do App);
- as cotações que esperam decisão: a fila do Analista e a do Head (`cotacoesComRank`) e as rodadas (`periodoStatusEfetivo`);
- as usinas críticas: Criticidade (`criticidadeAtivos`, `pontuacaoCriticidade`) e as rondas atrasadas (`raLinhas`);
- a lavagem vencida: o Farol Contratual (`analiseFiltrados` e os indicadores `ANALISE_IND`);
- os pagamentos: Financeiro › Pagamentos (`statusPagamento`);
- as pendências: Fornecedores e Documentação (`farolCalculado`, `docStatus`), Controle de Danos, Prioridades
  (`statusPipelinePrioridade`) e Contratos Anuais (`contratoResumo`).

O que a página NÃO mostra, de propósito: nome de fornecedor, de equipe ou de pessoa (o Início é uma capa, e o dado da
Zeladoria é reservado); só a usina, o cliente e o serviço (nos pagamentos, o cliente da parcela, como o Financeiro o
tem). O estado é o que a torre já lê (`zeladoria/leitura.estado`, o estado vivo do gravador): nenhum pedido novo ao
banco, nada ao Fracttal, nenhum livro novo.

Ficou de fora: o mês contra a meta do Financeiro (o motor do mês do clone, `finMesInfo`, não foi copiado para o
servidor; o número segue na Visão Geral e no Financeiro) e a Segurança das OS (o mural ainda marca quase toda OS).

Os nomes de cliente reservados (a ficha `ZLTRECHO01` do clone, que casa o apelido do cliente com o cadastro) vêm do
banco pelo `textos_reservados`, como a página do clone os recebe. Sem eles as contas sairiam diferentes das da tela:
as fontes dizem que não leram, e a página mostra "sem leitura agora" (nunca um número que a tela desmente).

A página nunca espera: lê a `Copia`, relida por trás. A validade é de 5 minutos, a mesma da leitura do Radar.
"""
from __future__ import annotations

import functools
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

from .copia import Copia

NOME = "Zeladoria"                          # o que o registro dos Inícios (`nexus/inicio`) pede de cada setor
TEMPLATE = "_inicio_zeladoria.html"
CSS = "inicio-zeladoria.css"
VALIDADE_S = 300
AREA_RESERVADA = "zeladoria_radar"          # a mesma área dos textos reservados que a torre usa
# as fontes de uma mesma releitura usam um Radar só (montar o estado e casar as usinas é o que custa: 0,3 s nos dados
# de 26/12/2026); a cópia relê de 5 em 5 minutos, e de 30 em 30 s enquanto alguma parte falha
MEMO_S = 30
QUEM = {"status": "aprovado", "papel": "HEAD"}      # a leitura inteira, como o HEAD a recebe na tela
_BRT = timezone(timedelta(hours=-3))
_MEMO: dict = {}


class _Fora(RuntimeError):
    """A fonte não tem como responder agora; a mensagem é o motivo que a página mostra."""


def _fonte(f):
    """A fonte que não leu devolve o motivo em português (a cópia do Radar ausente, o banco fora, os nomes reservados
    sem leitura) no lugar do nome do erro."""
    @functools.wraps(f)
    def g(app):
        from ..zeladoria import leitura
        try:
            return f(app)
        except (leitura.CopiaAusente, _Fora) as e:
            m = str(e)
            return {"ok": False, "motivo": m[:1].upper() + m[1:]}
    return g


def _radar(app):
    """O Radar do servidor sobre o estado de agora. O estado com a gravação ligada é o vivo do gravador: as linhas são
    copiadas com a trava dele, para a conta não ler uma linha pela metade."""
    g = _MEMO.get("radar")
    if g and time.monotonic() - g[0] < MEMO_S:
        return g[1]
    from ..dados import textos_reservados as TR
    from ..zeladoria import contas_radar as CR
    from ..zeladoria import gravacao, leitura
    est = leitura.estado(app.config)

    def montar():
        return CR.estado.montar({v: leitura.linhas(est, v, [], None, QUEM) for v in CR.estado.VIEWS})

    if gravacao.ativo(app.config):
        with gravacao.do_app(app.config)._trava:
            state = montar()
    else:
        state = montar()
    apelidos = CR.apelidos_de_cliente((TR.ler(AREA_RESERVADA).get("textos") or {}).get(CR.FICHA_DOS_APELIDOS))
    if not apelidos:
        raise _Fora("Os nomes de cliente reservados da Zeladoria não foram lidos agora; sem eles as contas sairiam "
                    "diferentes das da tela.")
    r = CR.Radar(state, CR.agora_do_clone(), apelidos)
    _MEMO["radar"] = (time.monotonic(), r)
    return r


def _servicos_app(app) -> tuple[list, str]:
    """(os serviços do App em andamento, o aviso quando o livro do App não abriu). O livro fora não tira os outros
    serviços da lista: Em andamento do clone também segue sem eles, com o aviso."""
    from ..sso import gravacao as SG
    from ..sso import osg_rotas
    from ..torres.zeladoria import os_campo
    try:
        g = SG.do_app(app.config)
    except SG.ForaDoAr as e:
        return [], str(e)
    with g._trava:
        return os_campo.em_andamento_sem_link(g.estado["abas"], osg_rotas._agora().date()), ""


def _n(v):
    """O número do Radar para a página: o NaN do JavaScript (a data que não é data) vira None; o inteiro sai inteiro."""
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        return None
    return int(v) if float(v).is_integer() else v


class _Nomes:
    """O cliente de uma linha: o da usina no cadastro (pelo id ou pelo nome, como o Radar casa) e, sem ela, o cliente
    que vem escrito junto do nome ("Cliente - Usina")."""

    def __init__(self, r):
        self.r = r
        self.clientes = {str(u["cliente"]).strip().lower(): u["cliente"] for u in r.usinasAtivas() if u.get("cliente")}

    def cliente(self, usina_id, nome) -> str:
        u = self.r.usinaById(usina_id) if usina_id else (self.r.usinaPorNome(nome) if nome else None)
        if u and u.get("cliente"):
            return u["cliente"]
        return next((self.clientes[p.strip().lower()] for p in str(nome or "").split(" - ")
                     if p.strip().lower() in self.clientes), "")


# ── as fontes ───────────────────────────────────────────────────────────────────────
@_fonte
def _programacao(app) -> dict:
    """O que está por fazer no cronograma (a Linha do tempo do Planejamento, sem o que já foi feito). `hoje` é o dia de
    Brasília: a semana do painel é a de quem abre a página."""
    r = _radar(app)
    nm = _Nomes(r)
    return {"ok": True, "hoje": datetime.now(_BRT).date().isoformat(),
            "itens": [{"usina": i.get("usinaNome") or "", "cliente": nm.cliente(i.get("usinaId"), i.get("usinaNome")),
                       "servico": i.get("servico") or "", "inicio": i.get("inicio") or "", "fim": i.get("fim") or "",
                       "plan_ini": i.get("planIni") or "", "plan_fim": i.get("planFim") or "", "status": i["status"],
                       "atrasado": bool(i.get("atrasado")), "fonte": i.get("fonte") or ""}
                      for i in r.itensLinhaDoTempo() if i["status"] != "feito"]}


@_fonte
def _andamento(app) -> dict:
    """A lista de Serviços › Em andamento: a cotação escolhida e a OS de contrato, a rota da equipe, os planejados e os
    serviços do App. Atrasado = o estado diz atraso ou alguma etapa em falta passou da data."""
    from ..zeladoria.contas_radar import andamentoSituacao
    r = _radar(app)
    nm = _Nomes(r)
    apps, aviso = _servicos_app(app)
    ea = r.emAndamento(apps)

    def linha(a, tipo):
        fal = r.andamentoFaltas(a)
        est, g = r.andamentoEstado(a, fal), a.get("grupo") or {}
        vencidas = sum(1 for x in fal if x["atrasada"])
        return {"tipo": tipo, "usina": g.get("usina") or "", "cliente": nm.cliente(None, g.get("usina")),
                "servico": g.get("servico") or "", "situacao": andamentoSituacao(a), "texto": est["texto"],
                "faltas": len(fal), "vencidas": vencidas, "atrasado": bool(est.get("atraso")) or bool(vencidas)}

    return {"ok": True, "aviso_app": aviso, "paradas": ea["rotaParadas"],
            "itens": [linha(a, "os" if a.get("os") else "cot") for a in ea["cot"]] + [linha(a, "rota") for a in ea["rota"]]
            + [linha(a, "plan") for a in ea["plan"]] + [linha(a, "app") for a in ea["app"]]}


@_fonte
def _cotacoes(app) -> dict:
    """As cotações que esperam o Analista e as que esperam o Head, com o tempo de espera de cada uma (a do Head conta
    da análise; sem essa data, da cotação), e as rodadas pela situação de agora."""
    from ..zeladoria.contas_radar.js import analiseDiasEntre
    r = _radar(app)
    nm, hj, itens = _Nomes(r), r.hoje(), []
    for c in r.cotacoesComRank():
        quem = ("analista" if c.get("statusAnalista") == "Aguardando Análise" else
                "head" if c.get("statusAnalista") == "Aprovado p/ Head Zeladoria"
                and c.get("statusHead") == "Aguardando Decisão" else "")
        if not quem:
            continue
        dias = _n(analiseDiasEntre(c.get("data"), hj))
        if quem == "head" and c.get("dataAnalista"):
            da_analise = _n(analiseDiasEntre(str(c["dataAnalista"])[:10], hj))
            # a analisada hoje espera há 0 dias (o 0 não pode cair na data da cotação); só a data ilegível cai
            dias = dias if da_analise is None else da_analise
        # a espera nunca é negativa (a data lançada com o dia de amanhã)
        itens.append({"usina": c.get("usina") or "", "cliente": nm.cliente(None, c.get("usina")),
                      "servico": c.get("servico") or "", "quem": quem, "dias": max(0, dias or 0)})
    return {"ok": True, "itens": itens, "head_usinas": r.familiaPendencias()["head"],
            "rodadas": dict(Counter(r.periodoStatusEfetivo(p) for p in r.periodosAtivos()))}


@_fonte
def _criticidade(app) -> dict:
    """A última ronda de cada usina, com os pontos e o farol da tela Criticidade, e a contagem das rondas atrasadas."""
    from ..zeladoria.contas_radar import criticidadeFarolClasse, pontuacaoCriticidade, raContagem
    r = _radar(app)
    nm, linhas = _Nomes(r), []
    for c in r.criticidadeAtivos():
        p, u = pontuacaoCriticidade(c), r.usinaDaCriticidade(c)
        linhas.append({"usina": c.get("usina") or "", "pont": _n(p), "classe": criticidadeFarolClasse(p),
                       "cliente": (u or {}).get("cliente") or nm.cliente(None, c.get("usina")),
                       "veg": _n(c.get("vegetacao")), "suj": _n(c.get("sujidade")), "dias": _n(c.get("diasSemRonda")),
                       "ultima": c.get("ultimaRondaData") or "", "recente": bool(c.get("servicoRecente"))})
    return {"ok": True, "linhas": linhas, "ra": {k: _n(v) for k, v in raContagem(r.raLinhas()).items()}}


@_fonte
def _farol(app) -> dict:
    """O placar do Farol Contratual (as usinas em operação que não são responsabilidade do cliente) e as usinas com a
    lavagem vencida e não feita: o ano de contrato anterior fechou sem a lavagem e ela segue sem ser feita no atual."""
    from ..zeladoria.contas_radar import ANALISE_IND
    r = _radar(app)
    d = r.analiseFiltrados()
    return {"ok": True, "n": len(d["semCliente"]), "do_cliente": len(d["comCliente"]),
            "cont": {k: sum(1 for i in d["semCliente"] if teste(i)) for k, (_rot, teste) in ANALISE_IND.items()},
            "vencidas": [{"usina": i["usina"].get("usina") or "", "cliente": i["usina"].get("cliente") or "",
                          "dias_lm": _n(i["diasSemLm"]), "venceu_ha": _n(i["venceuHa"]) or 0, "sv": i["situacaoSv"]}
                         for i in d["semCliente"] if i["situacaoLm"] == "nao_feita_vencido"]}


@_fonte
def _pagamentos(app) -> dict:
    """As parcelas em aberto pela situação de Financeiro › Pagamentos, com as atrasadas e as que vencem em 7 dias."""
    from ..zeladoria.contas_radar.js import analiseDiasEntre
    r = _radar(app)
    hj, cont, valor, atrasadas, breve = r.hoje(), Counter(), Counter(), [], []
    for f in r.financeiroAtivos():
        s, v = r.statusPagamento(f), _n(f.get("valorParcela")) or 0
        cont[s] += 1
        valor[s] += v
        if s in ("Atrasado", "Vence em breve"):
            dias = _n(analiseDiasEntre(f.get("dataPrevistoPagamento"), hj)) or 0
            (atrasadas if s == "Atrasado" else breve).append(
                {"cliente": f.get("cliente") or "", "prev": f.get("dataPrevistoPagamento") or "", "valor": v,
                 "dias": dias if s == "Atrasado" else -dias})
    return {"ok": True, "cont": dict(cont), "valor": dict(valor), "atrasadas": atrasadas, "breve": breve}


@_fonte
def _pendencias(app) -> dict:
    """O que as outras telas da Zeladoria deixam em aberto: Fornecedores e Documentação, Controle de Danos, Prioridades
    e Contratos Anuais."""
    r = _radar(app)
    em_servico = {a["cotacao"]["fornecedorId"] for a in r.andamentosAtivos()
                  if a.get("cotacao") and a["cotacao"].get("fornecedorId")}
    nao_lib = [f for f in r.fornecedoresAtivos() if r.farolCalculado(f) == "Não Liberado"]
    abertos = [d for d in r.danosAtivos() if not r.danoEncerrado(d)]
    fila = r.filaPrioridadeAtiva()
    tl, crit = r.analiseTimelinePorUsina(), r.mapaCriticidadePorUsina()
    alertas = [_n(r.contratoResumo(c, tl, crit)["alertas"]) or 0 for c in r.contratosAtivos()]
    return {"ok": True,
            "nao_liberados": len(nao_lib), "nao_liberados_em_servico": sum(1 for f in nao_lib if f["id"] in em_servico),
            "docs_vencidos": sum(1 for f in r.fornecedoresAtivos() for x in r.documentosEfetivos(f)
                                 if r.docStatus(x) == "Vencido"),
            "docs_vencidos_colab": sum(1 for c in r.colaboradoresAtivos() for x in r.documentosEfetivosColaborador(c)
                                       if r.docStatus(x) == "Vencido"),
            "danos": len(abertos), "danos_mais30": sum(1 for d in abertos if (_n(r.danoDiasEmAberto(d)) or 0) > 30),
            "danos_modulos": sum(max(0, (_n(d.get("quantidade")) or 0) - (_n(d.get("qtdSubstituida")) or 0))
                                 for d in abertos),
            "fila": len(fila), "fila_sem_cotacao": sum(1 for p in fila if not r.statusPipelinePrioridade(p)[0]["done"]),
            "contratos": len(alertas), "contratos_com_alerta": sum(1 for n in alertas if n),
            "contratos_usinas": sum(alertas)}


FONTES = {"programacao": _programacao, "andamento": _andamento, "cotacoes": _cotacoes, "criticidade": _criticidade,
          "farol": _farol, "pagamentos": _pagamentos, "pendencias": _pendencias}
_C = Copia("zeladoria", FONTES, validade_s=VALIDADE_S)


def limpar() -> None:
    """Os testes começam sem cópia."""
    _C.limpar()
    _MEMO.clear()


def atualizar(app, fontes: dict | None = None) -> None:
    """Relê as fontes agora (os testes e a prova chamam com as fontes deles)."""
    _C.atualizar(app, fontes)


def aquecer(app) -> None:
    """A leitura feita agora, por trás (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min)."""
    _C.aquecer(app)


def bloco(app) -> dict:
    """O que o `_inicio_zeladoria.html` desenha, sem esperar ninguém (o contrato do registro `nexus/inicio`)."""
    from . import zeladoria_vista as V
    return V.vista(_C.ler(app))
