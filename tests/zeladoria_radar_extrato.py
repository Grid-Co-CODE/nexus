"""Apoio do teste cruzado das contas do Radar: o MESMO extrato tirado dos dois lados.

`BLOCO_JS` roda dentro do clone (no node, por `tests/zeladoria_radar_node.js`) e `extrato` roda sobre o pacote
`nexus.zeladoria.contas_radar`; os dois devolvem a mesma estrutura, chaveada por id para não depender de ordem.
`diferencas` compara valor a valor (o `NaN` do JavaScript sai `null` no JSON; a chave que falta vale `null`).

Fica fora de `test_*.py` porque a prova com os dados reais (feita à mão, fora do repositório) usa o mesmo extrato.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from nexus.zeladoria.contas_radar import (ANALISE_IND, andamentoChave, andamentoPrevisto, andamentoSituacao,
                                          criticidadeFarolClasse, pontuacaoCriticidade, raContagem)
from nexus.zeladoria.contas_radar._servicos import groupKeyOf
from nexus.zeladoria.contas_radar.js import analiseDiasEntre

RAIZ = Path(__file__).resolve().parent.parent
CLONE = RAIZ / "nexus" / "torres" / "zeladoria" / "clone" / "radar.html"
RODA = Path(__file__).resolve().parent / "zeladoria_radar_node.js"

BLOCO_JS = r"""
(function(){
  var hj = hoje(), out = { hoje: hj };
  function porId(lista, chave, f){ var m = {}; lista.forEach(function(x){ m[chave(x)] = f(x); }); return m; }
  var k = kpis(); delete k.lixeiraCount; out.kpis = k;
  ui.familia = 'fam-cotacoes'; out.pend = familiaPendencias();

  var textos = {};
  state.cotacoes.forEach(function(c){ if (c.usina) textos[c.usina] = 1; });
  (state.gastosEquipe || []).forEach(function(g){ if (g.usina) textos[g.usina] = 1; });
  (state.filaPrioridade || []).forEach(function(p){ if (p.usina) textos[p.usina] = 1; });
  planejadosAtivos().forEach(function(p){ if (p.usinaNome) textos[p.usinaNome] = 1; });
  out.usinas = {};
  Object.keys(textos).forEach(function(t){ var u = usinaPorNome(t); out.usinas[t] = u ? u.id : null; });

  out.linha = porId(itensLinhaDoTempo(), function(i){ return i.chave; }, function(i){
    return { fonte: i.fonte, usinaId: i.usinaId || null, usina: i.usinaNome, servico: i.servico, planIni: i.planIni, planFim: i.planFim,
      realIni: i.realIni, realFim: i.realFim, status: i.status, atrasado: !!i.atrasado, inicio: i.inicio, fim: i.fim,
      conflito: i.conflito || null, rotulo: i.fonteLabel || null,
      segs: i.segmentos.map(function(s){ return s.tipo + ':' + s.de + ':' + s.ate; }).join('|') }; });

  function and(a){
    var fal = andamentoFaltas(a), est = andamentoEstado(a, fal), g = a.grupo || {};
    return { usina: g.usina || '', servico: g.servico || '', situacao: andamentoSituacao(a), texto: est.texto, atraso: !!est.atraso,
      faltas: fal.map(function(x){ return x.key + (x.pulada ? ':pulada' : '') + (x.atrasada ? ':atrasada' : '') + ':' + (x.previsto || ''); }),
      fase: a.faseAtualIdx, iniPrev: andamentoPrevisto(a, 'execucaoInicio'), fimPrev: andamentoPrevisto(a, 'execucaoFim'),
      etapas: a.etapas.map(function(e){ return e.key + '=' + (e.feito ? 1 : 0) + '=' + (e.data || ''); }) };
  }
  function chv(a){ return andamentoChave(a) + '|' + a.grupo.servico; }
  var todos = andamentosAtivos().filter(function(a){ if (!a.cotacao) return false; var u = usinaPorNome(a.grupo.usina);
    return !paradaQueDuplicaCotacao(a.cotacao, u ? u.id : null, a.grupo.servico); });
  var rotaAb = rotaEquipeAtiva().filter(function(r){ return !rotaFinalizada(r); }), rl = [];
  rotaAb.forEach(function(r){ servicosDaRota(r).forEach(function(sv){ var a = andamentoDaRotaServico(r, sv); if (!a.concluido) rl.push(a); }); });
  out.andamento = { cot: porId(todos, chv, and), rota: porId(rl, chv, and), rotaParadas: rotaAb.length,
    plan: porId(planejadosEmAndamento(), chv, and), app: porId(servicosAppEmAndamento(), chv, and), ativosMenu: andamentosAtivos().length,
    equipes: porId(rotaEquipeAtiva(), function(r){ return r.id; }, function(r){ var e = equipeDaParada(r); return e ? [e.id, e.nome, e.inferida] : null; }) };

  out.cotacoes = porId(cotacoesComRank(), function(c){ return c.id; }, function(c){
    return { ticket: c.ticket, rank: c.rank, dias: analiseDiasEntre(c.data, hj), grupo: groupKeyOf(c) }; });
  out.periodos = porId(periodosAtivos(), function(p){ return p.id; }, function(p){ return periodoStatusEfetivo(p); });

  var mapaCrit = mapaCriticidadePorUsina(), mapaIds = {};
  Object.keys(mapaCrit).forEach(function(u){ mapaIds[u] = mapaCrit[u].id; });
  out.crit = { criticas: porId(criticidadeCriticas(), function(c){ return c.id; }, function(){ return 1; }), ra: raContagem(raLinhas()), mapa: mapaIds,
    linhas: porId(criticidadeAtivos(), function(c){ return c.id; }, function(c){ var p = pontuacaoCriticidade(c), u = usinaDaCriticidade(c);
      return { usinaId: u ? u.id : null, suj: c.sujidade, veg: c.vegetacao, dias: c.diasSemRonda, ultima: c.ultimaRondaData, rondas: c.rondas, pont: p,
        classe: criticidadeFarolClasse(p), recente: !!c.servicoRecente, frt: !!c.fonteFracttal }; }),
    ra_linhas: porId(raLinhas(), function(x){ return x.id; }, function(x){ return { faixa: x.faixa, dias: x.dias, cliente: x.cliente, uf: x.uf, nome: x.nome, ultima: x.ultima }; }) };

  var d = analiseFiltrados(), cont = {};
  Object.keys(ANALISE_IND).forEach(function(i){ cont[i] = d.semCliente.filter(ANALISE_IND[i].f).length; });
  out.farol = { n: d.semCliente.length, doCliente: d.comCliente.length, cont: cont,
    linhas: porId(d.todasInfo, function(i){ return i.usina.id; }, function(i){
      return { sv: i.situacaoSv, lm: i.situacaoLm, diasSv: i.diasSemSv, diasLm: i.diasSemLm, nada: !!i.nadaFeito, exp: !!i.exp, mob: i.mob || null, ini: i.ini, lim: i.lim,
        ano: i.ano, meses: i.meses, venceuHa: i.venceuHa, pq1: i.pq1, svAnt: i.svAnt, lmAnt: i.lmAnt, left: i.left, sv1: i.sv1, lm1: i.lm1, svTotal: i.svTotal, lmTotal: i.lmTotal, pqTotal: i.pqTotal, minR: i.minRocagens, minL: i.minLavagens,
        mobilizada: !!i.mobilizada, temMeta: !!i.temMeta, ultimaSv: i.ultimaSv, ultimaLm: i.ultimaLm, cli: !!i.responsabilidadeCliente }; }) };
  var tl = analiseTimelinePorUsina(); out.timeline = {};
  Object.keys(tl).forEach(function(u){ out.timeline[u] = tl[u].map(function(s){ return [s.tipo || '', s.data || '', s.origem || '', s.empresa || ''].join('|'); }).sort(); });

  var emServico = {};
  andamentosAtivos().forEach(function(a){ if (a.cotacao && a.cotacao.fornecedorId) emServico[a.cotacao.fornecedorId] = true; });
  out.docs = { fornecedores: porId(fornecedoresAtivos(), function(f){ return f.id; }, function(f){
      return { farol: farolCalculado(f), docs: documentosEfetivos(f).map(function(x){ return x.tipo + '=' + docStatus(x); }), emServico: !!emServico[f.id] }; }),
    colaboradores: porId(colaboradoresAtivos(), function(c){ return c.id; }, function(c){ return farolColaborador(c); }) };

  out.fin = porId(financeiroAtivos(), function(f){ return f.id; }, function(f){ return statusPagamento(f); });
  out.danos = porId(danosAtivos(), function(x){ return x.id; }, function(x){
    return { encerrado: danoEncerrado(x), dias: danoDiasEmAberto(x), falta: danoFaltaRepor(x), pend: danoPendenciasAbertas(x).length }; });
  out.contratos = porId(contratosAtivos(), function(c){ return c.id; }, function(c){ var r = contratoResumo(c, tl, mapaCrit);
    return { fim: r.fim, decorridos: r.decorridos, restantes: r.restantes, pct: r.pct, alertas: r.alertas, nR: r.nR, nL: r.nL,
      parcelas: r.parcelas.map(function(f){ return f.id; }), pagas: r.pagas.length,
      escopo: (c.escopo || []).map(function(i){ var s = situacaoEscopo(c, i, tl, mapaCrit);
        return [i.usinaId || null, s.rocagensFeitas, s.lavagensFeitas, s.diasSemRocagem, s.diasSemLavagem, s.alertaRocagem, s.avisoRocagem, s.critAlerta,
          s.lavagensEsgotadas, s.lavagensAMais, s.extras]; }) }; });
  out.fila = porId(filaPrioridadeAtiva(), function(p){ return p.id; }, function(p){
    return statusPipelinePrioridade(p).map(function(e){ return (e.done ? 1 : 0) + ':' + e.detalhe; }); });
  return out;
})()
"""


def extrato(r, servicos_app=()) -> dict:
    """O mesmo que o `BLOCO_JS`, sobre um `Radar` do servidor."""
    hj = r.hoje()
    out = {"hoje": hj, "kpis": r.kpis(), "pend": r.familiaPendencias()}

    textos = {}
    for c in r.state["cotacoes"]:
        if c.get("usina"):
            textos[c["usina"]] = 1
    for lista, campo in ((r.state.get("gastosEquipe"), "usina"), (r.state.get("filaPrioridade"), "usina"),
                         (r.planejadosAtivos(), "usinaNome")):
        for x in lista or []:
            if x.get(campo):
                textos[x[campo]] = 1
    out["usinas"] = {t: (r.usinaPorNome(t) or {}).get("id") for t in textos}

    out["linha"] = {i["chave"]: {
        "fonte": i["fonte"], "usinaId": i.get("usinaId") or None, "usina": i.get("usinaNome"), "servico": i.get("servico"),
        "planIni": i["planIni"], "planFim": i["planFim"], "realIni": i["realIni"], "realFim": i["realFim"],
        "status": i["status"], "atrasado": bool(i["atrasado"]), "inicio": i["inicio"], "fim": i["fim"],
        "conflito": i.get("conflito") or None, "rotulo": i.get("fonteLabel") or None,
        "segs": "|".join(f"{s['tipo']}:{s['de']}:{s['ate']}" for s in i["segmentos"])} for i in r.itensLinhaDoTempo()}

    def andamento(a):
        fal = r.andamentoFaltas(a)
        est, g = r.andamentoEstado(a, fal), a.get("grupo") or {}
        return {"usina": g.get("usina") or "", "servico": g.get("servico") or "", "situacao": andamentoSituacao(a),
                "texto": est["texto"], "atraso": bool(est.get("atraso")),
                "faltas": [x["key"] + (":pulada" if x["pulada"] else "") + (":atrasada" if x["atrasada"] else "") + ":"
                           + (x["previsto"] or "") for x in fal],
                "fase": a["faseAtualIdx"], "iniPrev": andamentoPrevisto(a, "execucaoInicio"),
                "fimPrev": andamentoPrevisto(a, "execucaoFim"),
                "etapas": [f"{e['key']}={1 if e['feito'] else 0}={e['data'] or ''}" for e in a["etapas"]]}

    def chv(a):
        return f"{andamentoChave(a)}|{a['grupo']['servico']}"

    ea = r.emAndamento(servicos_app)
    equipes = {}
    for p in r.rotaEquipeAtiva():
        e = r.equipeDaParada(p)
        equipes[p["id"]] = [e["id"], e["nome"], e["inferida"]] if e else None
    out["andamento"] = {"cot": {chv(a): andamento(a) for a in ea["cot"]},
                        "rota": {chv(a): andamento(a) for a in ea["rota"]}, "rotaParadas": ea["rotaParadas"],
                        "plan": {chv(a): andamento(a) for a in ea["plan"]},
                        "app": {chv(a): andamento(a) for a in ea["app"]},
                        "ativosMenu": len(r.andamentosAtivos()), "equipes": equipes}

    out["cotacoes"] = {c["id"]: {"ticket": c["ticket"], "rank": c["rank"], "dias": analiseDiasEntre(c.get("data"), hj),
                                 "grupo": groupKeyOf(c)} for c in r.cotacoesComRank()}
    out["periodos"] = {p["id"]: r.periodoStatusEfetivo(p) for p in r.periodosAtivos()}

    mapa_crit = r.mapaCriticidadePorUsina()
    ra = r.raLinhas()

    def crit(c):
        p, u = pontuacaoCriticidade(c), r.usinaDaCriticidade(c)
        return {"usinaId": u["id"] if u else None, "suj": c.get("sujidade"), "veg": c.get("vegetacao"),
                "dias": c.get("diasSemRonda"), "ultima": c.get("ultimaRondaData"), "rondas": c.get("rondas"),
                "pont": p, "classe": criticidadeFarolClasse(p), "recente": bool(c.get("servicoRecente")),
                "frt": bool(c.get("fonteFracttal"))}

    out["crit"] = {"criticas": {c["id"]: 1 for c in r.criticidadeCriticas()}, "ra": raContagem(ra),
                   "mapa": {u: c["id"] for u, c in mapa_crit.items()},
                   "linhas": {c["id"]: crit(c) for c in r.criticidadeAtivos()},
                   "ra_linhas": {x["id"]: {"faixa": x["faixa"], "dias": x["dias"], "cliente": x["cliente"],
                                           "uf": x["uf"], "nome": x["nome"], "ultima": x["ultima"]} for x in ra}}

    d = r.analiseFiltrados()
    out["farol"] = {"n": len(d["semCliente"]), "doCliente": len(d["comCliente"]),
                    "cont": {k: sum(1 for i in d["semCliente"] if teste(i)) for k, (_rot, teste) in ANALISE_IND.items()},
                    "linhas": {i["usina"]["id"]: {
                        "sv": i["situacaoSv"], "lm": i["situacaoLm"], "diasSv": i["diasSemSv"], "diasLm": i["diasSemLm"],
                        "nada": bool(i["nadaFeito"]), "exp": bool(i["exp"]), "mob": i["mob"] or None, "ini": i["ini"], "lim": i["lim"],
                        "ano": i["ano"], "meses": i["meses"], "venceuHa": i["venceuHa"], "pq1": i["pq1"],
                        "svAnt": i["svAnt"], "lmAnt": i["lmAnt"],
                        "left": i["left"], "sv1": i["sv1"], "lm1": i["lm1"], "svTotal": i["svTotal"],
                        "lmTotal": i["lmTotal"], "pqTotal": i["pqTotal"], "minR": i["minRocagens"],
                        "minL": i["minLavagens"], "mobilizada": bool(i["mobilizada"]), "temMeta": bool(i["temMeta"]),
                        "ultimaSv": i["ultimaSv"], "ultimaLm": i["ultimaLm"], "cli": bool(i["responsabilidadeCliente"])}
                        for i in d["todasInfo"]}}
    tl = r.analiseTimelinePorUsina()
    out["timeline"] = {u: sorted("|".join([s.get("tipo") or "", s.get("data") or "", s.get("origem") or "",
                                           s.get("empresa") or ""]) for s in itens) for u, itens in tl.items()}

    em_servico = {a["cotacao"]["fornecedorId"] for a in r.andamentosAtivos()
                  if a["cotacao"] and a["cotacao"].get("fornecedorId")}
    out["docs"] = {"fornecedores": {f["id"]: {"farol": r.farolCalculado(f),
                                              "docs": [f"{x['tipo']}={r.docStatus(x)}" for x in r.documentosEfetivos(f)],
                                              "emServico": f["id"] in em_servico} for f in r.fornecedoresAtivos()},
                   "colaboradores": {c["id"]: r.farolColaborador(c) for c in r.colaboradoresAtivos()}}

    out["fin"] = {f["id"]: r.statusPagamento(f) for f in r.financeiroAtivos()}
    out["danos"] = {x["id"]: {"encerrado": r.danoEncerrado(x), "dias": r.danoDiasEmAberto(x),
                              "falta": r.danoFaltaRepor(x), "pend": len(r.danoPendenciasAbertas(x))}
                    for x in r.danosAtivos()}
    contratos = {}
    for c in r.contratosAtivos():
        res, escopo = r.contratoResumo(c, tl, mapa_crit), []
        for i in c.get("escopo") or []:
            s = r.situacaoEscopo(c, i, tl, mapa_crit)
            escopo.append([i.get("usinaId") or None, s["rocagensFeitas"], s["lavagensFeitas"], s["diasSemRocagem"],
                           s["diasSemLavagem"], s["alertaRocagem"], s["avisoRocagem"], s["critAlerta"],
                           s["lavagensEsgotadas"], s["lavagensAMais"], s["extras"]])
        contratos[c["id"]] = {"fim": res["fim"], "decorridos": res["decorridos"], "restantes": res["restantes"],
                              "pct": res["pct"], "alertas": res["alertas"], "nR": res["nR"], "nL": res["nL"],
                              "parcelas": [f["id"] for f in res["parcelas"]], "pagas": len(res["pagas"]),
                              "escopo": escopo}
    out["contratos"] = contratos
    out["fila"] = {p["id"]: [f"{1 if e['done'] else 0}:{e['detalhe']}" for e in r.statusPipelinePrioridade(p)]
                   for p in r.filaPrioridadeAtiva()}
    return out


def no_node(pasta: Path, rf: dict, hoje: str, apelidos: str = "", servicos_app=(), clone: Path = CLONE) -> dict:
    """O extrato tirado do clone, no node. `pasta` é um diretório de rascunho. None sem node na máquina."""
    if not shutil.which("node"):
        return None
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "rf.json").write_text(json.dumps(rf, ensure_ascii=False), encoding="utf-8")
    (pasta / "bloco.js").write_text(BLOCO_JS, encoding="utf-8")
    (pasta / "opcoes.json").write_text(json.dumps({"hoje": hoje, "apelidos": apelidos,
                                                   "servicosApp": list(servicos_app)}, ensure_ascii=False),
                                       encoding="utf-8")
    p = subprocess.run(["node", str(RODA), str(clone), str(pasta)], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout)


def diferencas(js, py, onde: str = "", limite: int = 60) -> list:
    """["caminho: no clone X, no servidor Y"]: vazio quando os dois extratos dizem o mesmo."""
    out = []

    def nulo(v):
        return v is None or (isinstance(v, float) and math.isnan(v))

    def anda(a, b, caminho):
        if len(out) >= limite:
            return
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(set(a) | set(b), key=str):
                anda(a.get(k), b.get(k), f"{caminho}.{k}")
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                out.append(f"{caminho}: {len(a)} itens no clone, {len(b)} no servidor ({a!r} x {b!r})"[:400])
                return
            for i, (x, y) in enumerate(zip(a, b)):
                anda(x, y, f"{caminho}[{i}]")
        elif nulo(a) and nulo(b):
            return
        elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) \
                and not isinstance(b, bool):
            if abs(a - b) > 1e-6 * max(1.0, abs(a), abs(b)):
                out.append(f"{caminho}: no clone {a!r}, no servidor {b!r}")
        elif a != b:
            out.append(f"{caminho}: no clone {a!r}, no servidor {b!r}"[:400])

    anda(js, py, onde)
    return out


# ── os dados de mentira ─────────────────────────────────────────────────────────────────�
# Tabelas inventadas no formato das do Radar (as colunas e os valores de situação que o app usa), sorteadas por uma
# semente: clientes, usinas e fornecedores com nome de mentira, e de propósito os casos que dão trabalho às contas
# (a usina escrita de vários jeitos, a data que não é data, a etapa pela metade, o serviço parado, a ronda só no
# Fracttal). Nenhum dado real entra aqui: o repositório é público.
SERVICOS = ("ROÇAGEM", "LIMPEZA DE MÓDULOS", "PODA QUÍMICA")
CLIENTES = ("Alfa Solar", "Beta Energia", "Gama", "Delta Group", "Épsilon")
APELIDOS = "'beta': 'beta energia', 'grupo delta': 'delta group', 'alfa': 'alfa solar'"
_BASES = ("Campo Belo", "Serra Azul", "São João", "Vale Verde", "Boa Vista", "Rio Claro", "Monte Alto", "Pedra Branca",
          "Água Fria", "Três Irmãos", "Santa Luz", "Morro Alto")
_UFS = ("SP", "PR", "MT", "RN", "ES", "MG")
_STATUS_USINA = ("OPERAÇÃO",) * 7 + ("A MOBILIZAR", "AGUARDANDO LIBERAÇÃO", "FINALIZADO")
_ETAPAS = ("documentosSeguranca", "contratoJuridico", "osVistoriaInterna", "vistoriaExternaPre", "vistoriaFinalInterna",
           "vistoriaFinalExterna")
_DOCS = ("NR-12", "NR-10", "NR-35", "NR-06", "ASO", "Integração", "DDS", "Autorização Formal", "Ficha EPI",
         "Contrato de Serviço", "FISPQ", "Manuseio Químico", "RG", "CPF", "Cartão CNPJ", "CND Federal",
         "CND Estadual", "Certidão Negativa de Protesto")


def rf_de_mentira(semente: int = 1, hoje: str = "2026-12-26") -> tuple:
    """({view: [linhas]}, os serviços do App) de mentira, sempre os mesmos para a mesma semente."""
    import random
    from datetime import date, timedelta
    R, h = random.Random(semente), date.fromisoformat(hoje)

    def dia(a, b):
        return (h + timedelta(days=R.randint(a, b))).isoformat()

    def talvez(v, p=.5):
        return v if R.random() < p else None

    def etapas(execucao: bool = True) -> dict:
        e = {}
        for k in _ETAPAS:
            if R.random() < .45:
                feito = R.random() < .7
                e[k] = {"feito": feito, "data": dia(-60, 5) if feito else None, "previsto": talvez(dia(-30, 30), .4)}
                if R.random() < .15:
                    e[k]["auto"] = R.choice(("apr", "os", "prazo"))
        if R.random() < .6:
            i = R.randint(-40, 30)
            feito = R.random() < .8
            e["agendamento"] = ({"feito": True, "dataInicio": dia(i, i), "dataFim": dia(i + 1, i + 12)} if feito
                                else {"feito": False, "previsto": talvez(dia(-10, 20), .5)})
        if execucao and R.random() < .6:
            i = R.randint(-40, 30)
            e["execucaoInicio"] = {"previsto": talvez(dia(i, i), .7)}
            e["execucaoFim"] = {"previsto": talvez(dia(i + 2, i + 15), .7)}
        if R.random() < .12:
            e["standby"] = True
        return e

    def execucao() -> tuple:
        """(início, fim) de uma execução: nada, só começou, ou terminou."""
        s = R.random()
        if s < .5:
            return None, None
        i = R.randint(-70, -1)
        return dia(i, i), (dia(i + 1, i + 20) if s > .75 else None)

    usinas, nomes = [], []
    for n in range(36):
        base, num = _BASES[n % len(_BASES)], n // len(_BASES) + 1
        nome = f"{base} {('I', 'II', 'III')[num - 1] if n % 5 == 0 else num}"
        cliente = CLIENTES[n % len(CLIENTES)]
        nomes.append(nome)
        status = R.choice(_STATUS_USINA)
        # a mobilização que não é data ("N/A") só na usina fora de operação: no Farol do clone, a usina em operação com
        # meta de contrato e essa data quebra a tela (`analiseAddMeses`), e o servidor quebra igual
        mobilizacao = R.choice((dia(-900, -200), dia(-420, -300), dia(-200, -10), None)
                               + (("N/A", "TBD") if status != "OPERAÇÃO" else ()))
        usinas.append({
            "id": f"US-{n + 1:03d}", "usina": nome.upper() if n % 7 == 0 else nome, "codigo": talvez(f"UFV-{n + 1:03d}", .7),
            "status": status, "cliente": cliente, "cliente_anterior": talvez(R.choice(CLIENTES), .1),
            "nome_anterior": talvez(f"Antiga {base} {num}", .08), "area_ha": talvez(round(R.uniform(2, 40), 2), .7),
            "capacidade_mwp": talvez(round(R.uniform(1, 6), 3), .8), "numero_modulos": talvez(R.randint(2000, 12000), .7),
            "cidade": f"Cidade {n % 9}", "uf": _UFS[n % len(_UFS)], "regiao": R.choice(("Norte", "Sul", "Oeste")),
            "cluster": talvez(f"Cluster {n % 4}", .6), "responsavel_om": None, "tecnico_om": None,
            "data_mobilizacao": mobilizacao,
            "responsabilidade_cliente": R.random() < .1, "excluido": R.random() < .05})

    def texto_usina(n=None) -> str:
        """O nome como as pessoas o escrevem nas cotações e na fila: certo, gritado, com o cliente, com a UF, errado."""
        n = R.randrange(len(usinas)) if n is None else n
        u, jeito = usinas[n], R.random()
        if jeito < .4:
            return nomes[n]
        if jeito < .55:
            return nomes[n].upper()
        if jeito < .7:
            return f"{u['cliente']} - {nomes[n]}"
        if jeito < .8:
            return f"{nomes[n]} - {u['uf']}"
        if jeito < .88:
            return f"{R.choice(('Beta', 'Grupo Delta', 'Alfa'))} - {nomes[n]}"
        if jeito < .95:
            return "UFV " + nomes[n].replace("ã", "a").replace("ê", "e").replace("Á", "A")
        return f"Usina Nova {R.randint(1, 4)}"

    fornecedores = [{"id": f"F-{n + 1:02d}", "empresa": f"Fornecedor {n + 1:02d}", "contato": None, "telefone": None,
                     "estado": R.choice(_UFS), "usinas": "", "servicos": R.choice(("Roçagem", "Roçagem, Poda Química",
                                                                                 "Limpeza de módulos")),
                     "obs": None, "excecao_liberada": R.random() < .15, "excluido": R.random() < .08,
                     "tipo": talvez("Primarizado", .3) or talvez("Terceirizado", .8),
                     "excecao_motivo": None, "excecao_liberada_em": None, "excecao_liberada_por": None}
                    for n in range(10)]
    ids_f = [f["id"] for f in fornecedores]
    colaboradores = [{"id": f"COL-{n + 1:03d}", "nome": f"Colaborador {n + 1:02d}", "telefone": None,
                      "papel": talvez("Supervisor", .2), "fornecedor_id": R.choice(ids_f),
                      "fornecedor_ids": R.sample(ids_f, R.randint(0, 3)) if n % 3 else None, "obs": None,
                      "excluido": R.random() < .1} for n in range(7)]
    documentos = []
    for n in range(110):
        do_colab = R.random() < .35
        documentos.append({
            "id": f"D-{n + 1:03d}", "fornecedor_id": None if do_colab else R.choice(ids_f),
            "colaborador_id": R.choice(colaboradores)["id"] if do_colab else None, "tipo": R.choice(_DOCS),
            "data_validade": R.choice((dia(-200, -1), dia(1, 25), dia(40, 400), None)), "sem_vencimento": R.random() < .2,
            "nao_aplicavel": R.random() < .1, "invalido": R.random() < .08, "obs": None, "excluido": R.random() < .05})
    tipos_doc = [] if semente % 2 else [
        {"id": f"TD-{n + 1:02d}", "nome": nome, "responsavel": "Zeladoria", "excluido": n == 3,
         "aplicavel_a": ("Todos", "Colaborador", None)[n % 3]} for n, nome in enumerate(_DOCS[:12])]

    contratos = []
    for n in range(2):
        escopo = [{"id": f"E-{n}-{k}", "usinaId": usinas[k]["id"], "usinaNome": nomes[k], "rocagem": R.random() < .7,
                   "lavagens": R.randint(0, 3), "areaHa": talvez(round(R.uniform(2, 30), 1), .9),
                   "modulos": talvez(R.randint(2000, 9000), .9), "uf": usinas[k]["uf"], "cidade": usinas[k]["cidade"],
                   "obs": None} for k in R.sample(range(len(usinas)), 9)]
        ini = R.randint(-300, -30)
        contratos.append({"id": f"CT-{n + 1}", "nome": f"Contrato anual {n + 1}", "fornecedor_id": ids_f[n],
                          "fornecedor_nome": fornecedores[n]["empresa"], "data_inicio": dia(ini, ini),
                          "data_fim": dia(ini + 364, ini + 364), "escopo": escopo, "grupo_orcamento_id": f"GO-{n + 1}",
                          "excluido": False})

    cotacoes = []
    for n in range(70):
        sa = R.choice(("Aguardando Análise",) * 2 + ("Aprovado p/ Head Zeladoria",) * 6 + ("Reprovado",))
        sh = (R.choice(("Aguardando Decisão",) * 3 + ("Fornecedor Escolhido",) * 3 + ("Não Escolhido",) * 2)
              if sa.startswith("Aprovado") else "Aguardando Decisão")
        escolhido = sh == "Fornecedor Escolhido"
        ini, fim = execucao() if escolhido else (None, None)
        d = R.randint(-120, -1)
        cotacoes.append({
            "id": f"C-{n + 1:03d}", "fornecedor_id": R.choice(ids_f), "usina": texto_usina(n % 14 if n % 3 else None),
            "estado": R.choice(_UFS), "servico": R.choice(SERVICOS), "area": R.choice((0.0, round(R.uniform(1, 30), 2))),
            "valor": talvez(round(R.uniform(900, 40000), 2), .93), "data": dia(d, d), "obs": None,
            "periodo_id": talvez(f"P-{R.randint(1, 20):02d}", .85), "status_analista": sa, "status_head": sh,
            "data_analista": None if sa == "Aguardando Análise" else R.choice((dia(d + 1, d + 9), dia(d, d) + "T12:30:00Z")),
            "data_head": dia(d + 3, d + 20) if sh != "Aguardando Decisão" else None, "obs_head": talvez("Renegociar", .2),
            "excluido": R.random() < .06, "data_prevista": talvez(dia(-20, 40), .3) if escolhido else None,
            "data_execucao_inicio": ini, "data_execucao_fim": fim, "avaliacao_nota": talvez(4.5, .1),
            "etapas": etapas() if escolhido else {}, "numero_os": talvez(str(R.randint(1000, 9999)), .3),
            "equipe": None, "extra_contrato_id": talvez(R.choice(contratos)["id"], .12)})
    periodos = [{"id": f"P-{n + 1:02d}", "usina": texto_usina(n % 14), "servico": R.choice(SERVICOS),
                 "data_inicio": dia(-90, -20), "data_fim": dia(-19, 30), "status": R.choice(("Aberto",) * 3 + ("Fechado",)),
                 "obs": None, "excluido": R.random() < .08} for n in range(20)]
    fila = [{"id": f"FP-{n + 1:02d}", "usina": texto_usina(n % 14), "servico": R.choice(SERVICOS),
             "ordem": talvez(n + 1, .9), "obs": None, "concluido": R.random() < .15, "concluido_em": None,
             "excluido": R.random() < .1} for n in range(14)]
    financeiro = []
    for n in range(50):
        prev = R.choice((dia(-60, -1), dia(0, 7), dia(8, 120), None))
        financeiro.append({
            "id": f"FIN-{n + 1:03d}", "criado_em": None, "cliente": talvez(R.choice(CLIENTES), .9),
            "ufv": talvez(R.choice(nomes), .8), "investimento": "Zeladoria", "fornecedor": talvez(R.choice(fornecedores)["empresa"], .9),
            "valor_previsto_total": round(R.uniform(1000, 90000), 2), "valor_parcela": talvez(round(R.uniform(300, 30000), 2), .95),
            "numero_parcelas": R.randint(1, 12), "parcela": R.randint(1, 12), "data_previsto_pagamento": prev,
            "data_realizado_pagamento": talvez(dia(-50, -1), .35), "status": talvez("FORECAST", .2),
            "excluido": R.random() < .06, "via": talvez("Cliente", .1), "status_manual": talvez("Congelado", .06),
            "grupo_orcamento_id": talvez(R.choice(contratos)["grupo_orcamento_id"], .3)})
    planejados = []
    for n in range(24):
        i = R.randint(-50, 50)
        st = R.choice(("proposto", "confirmado", "standby", "feito", "proposto"))
        real_i = dia(i, i + 3) if st == "feito" or R.random() < .25 else None
        planejados.append({
            "id": f"PL-{n + 1:03d}", "usinaId": usinas[n % len(usinas)]["id"], "usinaNome": nomes[n % len(usinas)],
            "servico": R.choice(SERVICOS), "status": st, "inicio": dia(i, i), "fim": dia(i + 1, i + 14),
            "inicioReal": real_i, "fimReal": dia(i + 4, i + 18) if st == "feito" and R.random() < .9 else None,
            "numeroOs": talvez(str(R.randint(1000, 9999)), .4), "obs": None, "executor": R.choice(("Diarista", "Técnico")),
            "emergencial": R.random() < .1, "excluido": R.random() < .15,
            "partes": [[dia(i, i), dia(i + 2, i + 2)], [dia(i + 6, i + 6), dia(i + 9, i + 9)]] if n % 6 == 0 else None})
    config = [{"chave": "meta_mensal_zeladoria", "valor": "150000"},
              {"chave": "cronograma_planejado", "valor": json.dumps(planejados, ensure_ascii=False)}]
    criticidade = []
    for n in range(26):
        sem_nota = R.random() < .2
        criticidade.append({
            "id": f"CR-{n + 1:03d}", "usina": texto_usina(n), "regiao": "Sul", "sinais": None,
            "dias_sem_ronda": R.choice((999, R.randint(0, 20), R.randint(21, 120))), "sujidade": None if sem_nota else R.randint(0, 5),
            "vegetacao": None if sem_nota else R.randint(0, 5), "piranometro_sujo": R.randint(0, 1), "praga": R.randint(0, 1),
            "rondas": R.randint(0, 9), "servico_recente": R.random() < .12, "servico_recente_obs": None,
            "ultima_ronda_data": dia(-150, -1), "excluido": R.random() < .06, "usina_id": talvez(usinas[n]["id"], .3)})
    gastos = [{"id": f"G-{n + 1:03d}", "data": dia(-80, 0), "tipo_gasto": R.choice(("Diária", "Combustível", "Hospedagem")),
               "fornecedor_id": talvez(R.choice(ids_f), .95), "colaborador_id": talvez(R.choice(colaboradores)["id"], .4),
               "valor": round(R.uniform(50, 900), 2), "excluido": R.random() < .05, "usina": talvez(texto_usina(n % 10), .9),
               "servicos": R.sample(SERVICOS[:2], R.randint(0, 2))} for n in range(40)]
    rota = []
    for n in range(12):
        i = R.randint(-40, 25)
        servs = R.sample(SERVICOS[:2], R.randint(0, 2))
        et = {}
        for sv in servs:
            if R.random() < .7:
                ini, fim = execucao()
                et[sv] = {"dataExecucaoInicio": ini, "dataExecucaoFim": fim, "numeroOs": talvez(str(R.randint(1000, 9999)), .5)}
                if R.random() < .5:
                    et[sv]["etapas"] = etapas(False)
        rota.append({"id": f"RT-{n + 1:02d}", "usina_id": usinas[n * 2 % len(usinas)]["id"], "ordem": talvez(n + 1, .9),
                     "data_inicio": dia(i, i), "data_fim": dia(i + 1, i + 9), "servicos": servs, "concluida": R.random() < .2,
                     "problema": R.random() < .1, "problema_obs": None, "observacao": None, "excluido": R.random() < .08,
                     "equipe_id": talvez(R.choice(ids_f), .3), "etapas": talvez(et, .9)})
    servicos = [{"id": f"SZ-{n + 1:03d}", "usina_id": R.choice(usinas)["id"], "tipo": R.choice(SERVICOS),
                 "data_termino": talvez(dia(-700, -1), .88), "empresa": talvez(R.choice(fornecedores)["empresa"], .8),
                 "observacao": None, "origem": R.choice(("planilha_historica", "manual", "app")),
                 "excluido": R.random() < .05} for n in range(90)]
    regras = [{"id": "RC-1", "cliente": "Gama", "periodo_meses": 6, "min_rocagens": 2, "min_lavagens": 1, "regra": "E",
               "observacao": None},
              {"id": "RC-2", "cliente": "beta", "periodo_meses": None, "min_rocagens": None, "min_lavagens": 2,
               "regra": "OU", "observacao": None}]
    danos = [{"id": f"DN-{n + 1:02d}", "usina_id": talvez(R.choice(usinas)["id"], .8), "usina_nome": R.choice(nomes),
              "fornecedor_id": talvez(R.choice(ids_f), .4), "data_ocorrencia": dia(-200, -1), "quantidade": R.randint(1, 40),
              "reposicao_status": R.choice(("substituido", "pendente", "aguardando_compra", "sobressalente", None)),
              "qtd_substituida": talvez(R.randint(0, 40), .8), "ressarc_forma": R.choice(("desconto_parcela", "a_definir", None)),
              "ressarc_status": R.choice(("a_apurar", "cobrado", "recuperado", "sem_cobranca", None)),
              "pendencias": talvez([{"id": f"PD-{n}-{k}", "texto": "Pendência", "feito": R.random() < .4,
                                     "prazo": talvez(dia(-20, 20), .4)} for k in range(R.randint(0, 3))], .9),
              "excluido": R.random() < .08} for n in range(12)]
    contrato_os = []
    for n in range(26):
        c = R.choice(contratos)
        e = R.choice(c["escopo"])
        ini, fim = execucao()
        i = R.randint(-40, 40)
        et = etapas(False)
        et["execucaoInicio"], et["execucaoFim"] = {"previsto": dia(i, i)}, {"previsto": dia(i + 2, i + 12)}
        contrato_os.append({"id": f"OS-{n + 1:03d}", "contrato_id": c["id"], "usina_id": e["usinaId"],
                            "usina_nome": e["usinaNome"], "servico": R.choice(SERVICOS),
                            "origem": talvez("solicitacao", .25), "numero_os": talvez(str(R.randint(1000, 9999)), .7),
                            "data_acionamento": talvez(dia(-60, 0), .6), "etapas": et, "data_execucao_inicio": ini,
                            "data_execucao_fim": fim, "observacao": None, "excluido": R.random() < .06})
    fracttal = []
    for n in range(16):
        k = n * 2 % len(usinas)
        fracttal.append({"codigo_ativo": f"UFV-{k + 1:03d}", "data": dia(-100, -1), "data_nota": dia(-100, -1),
                         "folio": str(5000 + n), "folio_nota": str(5000 + n), "qualidade": R.randint(1, 5),
                         "sujidade": talvez(R.randint(0, 5), .9), "vegetacao": talvez(R.randint(0, 5), .9),
                         "tipo": R.choice(("Curta", "Longa")), "total_rondas": talvez(R.randint(1, 30), .9),
                         "usina_chave": nomes[k].lower() if n % 4 else f"chave solta {n}",
                         "usina_texto": texto_usina(k) if n % 5 else f"Usina de Fora {n}"})
    contratual = [{"id": n + 1, "cliente": R.choice(CLIENTES + ("Beta", "ALFA SOLAR", None)),
                   "ufv": R.choice((nomes[n], nomes[n].upper(), f"UFV {nomes[n]}", "—", None)),
                   "lavagens_ano": talvez(float(R.randint(0, 4)), .6), "lavagens_ano_tipo": R.choice(("fixo", "sob_demanda", None)),
                   "rocagens_ano": talvez(float(R.randint(0, 6)), .6), "rocagens_ano_tipo": R.choice(("fixo", "sob_demanda", None)),
                   "termino_previsto": talvez(dia(-100, 600), .5), "status": R.choice(("OK", "VERIFICAR: solicitar contrato", None)),
                   "nivel_alerta": R.choice(("ok", "atencao", "divergencia", "outro"))} for n in range(22)]
    apps = [{"codigo": f"S{n + 1}", "usina_id": talvez(usinas[n * 3]["id"], .8), "usina": nomes[n * 3],
             "servico": R.choice(SERVICOS + ("OUTRO",)), "descricao": "", "empresa": "Fornecedor 01",
             "status": R.choice(("em_campo", "finalizado")), "inicio": dia(-20, 5), "fim": dia(6, 30),
             "primeira_apr": talvez(dia(-15, -1), .6), "ultimo_rdo": talvez(dia(-5, -1), .5),
             "dias": {"completos": 1, "justificados": 0, "vazios": 2}} for n in range(4)]
    return {"rf_fornecedores": fornecedores, "rf_documentos": documentos, "rf_colaboradores": colaboradores,
            "rf_cotacoes": cotacoes, "rf_periodos": periodos, "rf_tipos_documento": tipos_doc, "rf_fila_prioridade": fila,
            "rf_usinas": usinas, "rf_financeiro_parcelas": financeiro, "rf_config": config,
            "rf_criticidade_rondas": criticidade, "rf_gastos_equipe": gastos, "rf_rota_equipe": rota,
            "rf_servicos_zeladoria": servicos, "rf_regras_cliente_zeladoria": regras, "rf_danos_modulos": danos,
            "rf_contratos_anuais": contratos, "rf_contrato_os": contrato_os, "rf_fracttal_ultimas": fracttal,
            "rf_zeladoria_contratual": contratual}, apps


def os_dois_lados(pasta: Path, semente: int, hoje: str = "2026-12-26"):
    """(o extrato do clone no node, o do servidor) sobre os dados de mentira da semente. (None, None) sem node."""
    from nexus.zeladoria import contas_radar as CR
    rf, apps = rf_de_mentira(semente, hoje)
    js = no_node(pasta, rf, hoje, APELIDOS, apps)
    if js is None:
        return None, None
    r = CR.Radar(CR.estado.montar(rf), hoje, CR.apelidos_de_cliente(APELIDOS))
    return js, json.loads(json.dumps(extrato(r, apps), ensure_ascii=False).replace("NaN", "null"))
