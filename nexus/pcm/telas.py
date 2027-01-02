"""Telas da programação semanal, penduradas na torre PCM (a torre chama registrar_pcm(bp)).

Etapa 1: Semana e Tarefas e OS mostram a programação que está valendo (a mesma do App de Campo).
Etapa 2: Gerar a semana roda o motor do PCM no Nexus, em sombra, e compara com a semana oficial do PCM.
Etapa 3 (09/10/2026, Levi: "semana que vem já quero full nexus sem falta"): Publicar no App manda a semana gerada para o
repositório do PCM, pelo mesmo caminho do PC do PCM (`publicar.py`): administrador ou setor PCM (`pode_programar`,
16/10/2026), com a tela de confirmação.
Quadro da semana (09/10/2026): o quadro da aba Semana do painel do PCM e a reprogramação de tarefas (`quadro.py`).
"""
import json
import logging
import re
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

from markupsafe import Markup, escape

from flask import abort, current_app, jsonify, redirect, render_template, request, session

from . import geracao_pc as GPC
from . import fonte, geracao, gestao as G, historico_banco as HB, insumos as I, motivos as M, motivos_app as MA
from . import gestao_confiab as GC, observacoes as O
from ..cadastro import setor_ids as SID
from . import atribuicoes as AT, tecnicos_usina as TU
from . import fama_quadro as FQ
from . import copias_pcm as CP
from . import nota_os as NO, publicar as PB, quadro as Q, quadro_cluster as QC, retiradas as RT, semana as S
from . import tarefas_tela as TT
from ..auth import setor_telas as ST
from ..prefixo import na_raiz
from ..auth.origem import de_outro_site as _de_outro_site

log = logging.getLogger("nexus.pcm")
POR_PAGINA = 150
SETOR_PCM = SID.PCM
# quem marca e tira o motivo de uma tarefa (16/10/2026, Levi: "PCM no Nexus" e "Supervisores no Nexus"), pelo setor_id; o
# administrador também. Pelo nome até 04/11/2026: o "responsaveis ufv" daqui não casava com o "Responsável UFV" do banco
# Supervisão Campo desde 10/12/2026: os supervisores de hoje estão nela, e o Responsável UFV ficou sem ninguém; um
# supervisor não via o "Técnico não consegue fazer?" na Minha equipe
SETORES_MARCAM = (SID.PCM, SID.SUPERVISAO_CAMPO, SID.RESPONSAVEL_UFV)


def pode_programar() -> bool:
    """Publicar a semana no App e gravar a reprogramação do Quadro: administrador ou pessoa do setor PCM (16/10/2026,
    Levi: "mude as configurações para administradores e pessoas do setor de PCM conseguir gerar uma programação
    semanal!"). O setor é o da pessoa do login (Base → Acessos → Pessoas e setores, `setor_telas.acesso`), pelo
    setor_id. Gerar e as observações já eram de quem abre a tela Gerar a semana, que agora é do setor PCM."""
    if session.get("admin"):
        return True
    if not session.get("logado"):
        return False
    try:
        setor = ST.acesso().get("setor")
    except Exception:      # noqa: BLE001 — sem saber o setor, só o administrador
        return False
    return bool(setor) and setor.get("id") == SETOR_PCM


def pode_marcar() -> bool:
    """Marcar e tirar o motivo de uma tarefa (16/10/2026): administrador, setor PCM e os supervisores (Supervisão Campo
    e o antigo Responsáveis UFV). O cadastro dos motivos é de quem `pode_programar` (Levi: "Administrador e setor PCM")."""
    if session.get("admin"):
        return True
    if not session.get("logado"):
        return False
    try:
        setor = ST.acesso().get("setor")
    except Exception:      # noqa: BLE001 — sem saber o setor, só o administrador
        return False
    return bool(setor) and setor.get("id") in SETORES_MARCAM


def _usuario() -> dict | None:
    u = session.get("usuario")
    return u if isinstance(u, dict) else None


def _quem() -> str:
    return (session.get("usuario") or {}).get("email") or "administrador (senha)"
_BRT = timezone(timedelta(hours=-3))


def _h(v) -> str:
    """Horas no jeito brasileiro: 7,5 h; inteiro sem casa decimal."""
    v = round(float(v or 0), 1)
    return (("%d" % v) if v == int(v) else ("%.1f" % v).replace(".", ",")) + " h"


def _quando(iso: str | None) -> str:
    try:
        dt = datetime.strptime(str(iso)[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).astimezone(_BRT)
        return dt.strftime("%d/%m às %H:%M")
    except (TypeError, ValueError):
        return ""


def _contexto_fonte(leitura) -> dict:
    d = leitura.dados or {}
    return {"fonte_erro": leitura.erro, "fonte_velha": leitura.velha,
            "fonte_gerada": _quando(d.get("geradoEm")),
            "fonte_padrao": leitura.fonte == fonte.URL_PADRAO}


def _ctx_gerar(cfg, rodada=None, erro=None, semana=None, ok=None) -> dict:
    sel = geracao.ler_status(cfg, rodada) if rodada else None
    if sel and sel.get("estado") == "rodando" and not geracao.ativa(cfg, sel["id"]):
        sel = dict(sel, estado="interrompida")
    semana = semana if semana and geracao.SEMANA_RE.match(semana) else (sel or {}).get("semana") or geracao.semana_padrao()
    origem = geracao.pasta_origem(cfg)
    trab = geracao.pasta_trabalho(cfg)
    # semana sem nada salvo mostra os dias por usina da última salva (o mesmo texto que o motor recebe)
    texto_obs, herdada_de = I.observacoes_efetivas(trab, semana)
    regras = O.ler(texto_obs)
    anterior = O.semana_anterior(semana)
    # Todas as usinas do Fracttal, do cache que o motor grava ao ler o Fracttal (pasta do PCM ou rodada do Nexus)
    rodadas = sorted((trab / "geracoes").glob("*/")) if (trab / "geracoes").is_dir() else []
    # a pasta de trabalho entra também: no servidor não há pasta do PCM, e o cache vai junto com os dados
    nomes_fr, quando_fr = O.ler_usinas_fracttal([origem, trab] + rodadas)
    usinas = O.usinas_por_dia(regras, nomes_fr)
    clientes = {}
    for u in usinas:
        c = clientes.setdefault(u["cliente"], {"nome": u["cliente"], "usinas": 0, "restritas": 0})
        c["usinas"] += 1
        c["restritas"] += len(u["dias"]) < len(O.DIAS)
    app_sel = None
    if sel and sel.get("publicacao"):
        leitura = fonte.ler(cfg)                    # a semana já chegou ao App? (o banco_dados.json que ele lê)
        app_sel = {"semana": PB.semana_no_app(leitura.dados, sel["semana"]), "erro": leitura.erro}
    # a lista do backoffice (16/10/2026, Levi: "Lista fixa no Nexus", editável aqui) e o aviso do que se gravou nela
    est_m = M.ler(cfg)
    aviso_m = session.pop("pcm_motivos_aviso", None) or {}
    ok, erro = ok or aviso_m.get("ok"), erro or aviso_m.get("erro")
    # o histórico das gerações (27/11/2026, uma pessoa do PCM: "deixar o histórico visível? todas as que foram geradas"):
    # todas na página, de 8 em 8 pelo paginas-lista.js (25/12/2026)
    # A que o servidor derrubou no meio fica "rodando" no arquivo: sem o processo, é interrompida (25/12/2026, na lista
    # inteira as rodadas de 18 e 21/12 apareciam "Rodando")
    ultimas = [dict(u, estado="interrompida") if u.get("estado") == "rodando" and not geracao.ativa(cfg, u["id"]) else u
               for u in geracao.ultimas(cfg, None)]
    # o caminho da semana no alto: o rascunho mais novo dela e a rodada que foi ao App
    da_semana = [u for u in ultimas if u.get("semana") == semana]
    rascunho = sel if sel and sel.get("semana") == semana else (da_semana[0] if da_semana else None)
    # as rodadas que têm a planilha para baixar (19/10/2026: "tem que ter a opção de baixar!")
    com_planilha = {u["id"] for u in ultimas + ([sel] if sel else []) if geracao.planilha(cfg, u.get("id") or "")}
    return {"conf": geracao.conferir(cfg, semana), "ultimas": ultimas, "sel": sel, "com_planilha": com_planilha,
            "rascunho": rascunho, "publicada": next((u for u in da_semana if u.get("publicacao")), None),
            # o motor daqui atrás do do PCM (24/11/2026): a semana gerada aqui pode sair diferente da do robô
            "copias_pcm": CP.diferentes(cfg, "motor"),
            "admin": bool(session.get("admin")), "pode": pode_programar(), "app_sel": app_sel,
            "computadores": GPC.computadores(cfg) if pode_programar() else [],
            "app_pcm_url": str(cfg.get("NEXUS_PCM_APP_URL") or "").strip(),
            "pode_publicar": bool(sel) and not PB.motivos_para_nao_publicar(cfg, sel["id"]),
            "log": geracao.log(cfg, sel["id"], 40) if sel else "", "semana_sugerida": semana,
            "observacoes": texto_obs, "herdada_de": herdada_de,
            "regras": list(enumerate(regras)), "obs_resumo": O.resumo(regras),
            "dias_sp": _dias_sem_programacao(trab, semana, texto_obs),
            "resp_sp": _responsaveis_da_folga(cfg),
            "dias": O.DIAS, "nomes_dia": O.NOMES_DIA, "turnos": O.TURNOS,
            "semana_anterior": anterior, "semana_seguinte": O.semana_anterior(semana, -1),
            "tem_anterior": bool(I.observacoes(trab, anterior).strip()),
            "usinas": usinas, "clientes": sorted(clientes.values(), key=lambda c: (-c["restritas"], -c["usinas"], c["nome"])),
            "sem_usina": O.regras_sem_usina(regras, usinas) if usinas else [],
            "usinas_por_dia": {d: sum(1 for u in usinas if d in u["dias"]) for d in O.DIAS},
            "usinas_restritas": sum(1 for u in usinas if len(u["dias"]) < len(O.DIAS)),
            "fracttal_em": datetime.fromtimestamp(quando_fr, _BRT).strftime("%d/%m %H:%M") if quando_fr else "",
            "tem_origem": bool(origem and origem.is_dir()),
            "backoffice": M.backoffice(cfg, est_m), "backoffice_erro": est_m.get("erro") or "",
            "campo": geracao.horario_de_campo(), "erro": erro, "ok": ok}


def _ctx_publicar(cfg, st: dict, motivos: list, erro: str | None = None) -> dict:
    """O que a pessoa precisa ver antes de mandar a semana para o campo."""
    pasta = geracao.pasta_trabalho(cfg) / "geracoes" / st["id"]
    try:
        regras = O.ler((pasta / I.OBSERVACOES).read_text(encoding="utf-8"))
    except OSError:
        regras = []
    horas = None
    try:
        fim = datetime.fromisoformat(st.get("fim") or st.get("inicio"))
        horas = int((datetime.now(_BRT) - fim).total_seconds() // 3600)
    except (TypeError, ValueError):
        pass
    return {"st": st, "motivos": motivos, "erro": erro, "negado": False, "conf": st.get("conferencia") or {},
            "obs": O.resumo(regras), "repo": PB.estado_no_repositorio(cfg, st["semana"]),
            "planilha": PB.nome_planilha(st["semana"]), "horas_desde": horas, "ja_comecou": PB.ja_comecou(st["semana"])}


def _semana_do_form() -> str | None:
    s = (request.form.get("semana") or "").strip()
    return s if geracao.SEMANA_RE.match(s) else None


def gerar():
    cfg = current_app.config
    if request.method == "GET":
        avisos = {"importado": "Importado da pasta do PCM.", "observacoes": "Observações salvas.",
                  "copiado": "Observações copiadas da semana anterior.",
                  "importado_repo": "Observações importadas do repositório do PCM.",
                  "publicada": "Semana publicada no repositório do PCM. O robô do PCM regrava o banco_dados.json do "
                               "App em 5 a 10 minutos.",
                  "pc_desligado": "Computador desligado: o aplicativo dele não gera mais."}
        return render_template("pcm/gerar.html", **_ctx_gerar(
            cfg, rodada=request.args.get("rodada"), semana=request.args.get("semana"),
            ok=avisos.get(request.args.get("feito") or "")))
    if _de_outro_site():
        abort(403)
    semana_pedida = (request.form.get("semana") or "").strip()
    if not geracao.SEMANA_RE.match(semana_pedida):
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, erro="Semana inválida. Use o formato 2026-W41.")), 400
    if geracao.horario_de_campo() and not request.form.get("confirmo"):
        return render_template("pcm/gerar.html", **_ctx_gerar(
            cfg, erro="No horário de campo o motor divide a cota do Fracttal com o App de Campo. Marque a "
                      "confirmação para rodar mesmo assim.")), 400
    try:
        r = geracao.iniciar(cfg, semana_pedida)
    except geracao.NaoPronto as ex:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, erro=f"Ainda não dá para gerar: {ex}.")), 400
    except geracao.Ocupado as ex:
        return render_template("pcm/gerar.html", **_ctx_gerar(
            cfg, erro=f"Já tem uma geração rodando (rodada {ex}). Espere ela terminar.")), 409
    return redirect(na_raiz("/t/pcm/gerar?rodada=") + r["id"], code=303)


def gerar_planilha():
    """A planilha da rodada (a `sombra.xlsx`, a mesma que o Publicar no App manda), para baixar. Levi, 19/10/2026:
    "tem que ter a opção de baixar!" (ela só existia no disco do servidor). Vale para quem abre a tela Gerar."""
    from flask import send_file
    rid = str(request.args.get("rodada") or "")
    f = geracao.planilha(current_app.config, rid)
    if not f:
        abort(404)
    st = geracao.ler_status(current_app.config, rid) or {}
    semana = str(st.get("semana") or rid[-8:])
    return send_file(f, as_attachment=True, max_age=0,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     download_name=f"Programação Semana {semana[-2:]} - rodada {rid[:15]}.xlsx")


def gerar_importar():
    """Na sombra, traz para o Nexus os arquivos que a pasta do PCM tem hoje: as duas gerações partem do mesmo dado.
    As observações entram na semana escolhida."""
    cfg = current_app.config
    if _de_outro_site():
        abort(403)
    semana = _semana_do_form()
    if not semana:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, erro="Semana inválida. Use o formato 2026-W41.")), 400
    origem = geracao.pasta_origem(cfg)
    if not (origem and origem.is_dir()):
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, semana=semana,
                               erro="A pasta do PCM não está nesta máquina.")), 400
    try:
        I.importar(geracao.pasta_trabalho(cfg), origem, semana)
    except I.InsumoErro as ex:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, semana=semana,
                               erro=f"Não importei: {ex}")), 400
    return redirect(na_raiz(f"/t/pcm/gerar?semana={semana}&feito=importado"), code=303)


def gerar_importar_repositorio():
    """As observações que estão no repositório do PCM (o Observacoes_Semana.txt que o PC do PCM ou o painel mandou)
    entram na semana escolhida. Funciona no servidor, onde a pasta do PCM não existe."""
    cfg = current_app.config
    if _de_outro_site():
        abort(403)
    semana = _semana_do_form()
    if not semana:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, erro="Semana inválida. Use o formato 2026-W41.")), 400
    ler = geracao.leitor_do_repositorio(cfg)
    try:
        dados = ler(I.OBSERVACOES) if ler else None
    except Exception as ex:      # noqa: BLE001
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, semana=semana,
                               erro=f"Não consegui ler o repositório do PCM ({type(ex).__name__}).")), 502
    if not dados:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, semana=semana,
                               erro="O repositório do PCM não tem o Observacoes_Semana.txt.")), 404
    repo, ramo = fonte.repositorio(cfg)
    I.salvar_observacoes(geracao.pasta_trabalho(cfg), semana, dados.decode("utf-8", errors="replace"),
                         autor="repositório do PCM", origem={"arquivo": f"{repo} · {I.OBSERVACOES}",
                                                              "importado_em": I._agora()})
    return redirect(na_raiz(f"/t/pcm/gerar?semana={semana}&feito=importado_repo"), code=303)


def gerar_publicar():
    """Publicar no App: a confirmação (GET) e o envio (POST). Administrador ou setor PCM (`pode_programar`): muda a
    semana de todo o campo."""
    cfg = current_app.config
    if request.method == "POST" and _de_outro_site():
        abort(403)
    rid = (request.values.get("rodada") or "").strip()
    st = geracao.ler_status(cfg, rid)
    if st is None:
        abort(404)
    if not pode_programar():
        return render_template("pcm/publicar.html", st=st, negado=True), 403
    motivos = PB.motivos_para_nao_publicar(cfg, rid)
    if request.method == "POST":
        repo_ja_tem = request.form.get("repo_ja_tem") == "1"
        comecou = PB.ja_comecou(st["semana"])
        if (not request.form.get("confirmo") or (repo_ja_tem and not request.form.get("substituir"))
                or (comecou and not request.form.get("ciente_comecou"))):
            return render_template("pcm/publicar.html", **_ctx_publicar(cfg, st, motivos,
                                   erro="Marque a confirmação para publicar.")), 400
        quem = _quem()
        try:
            PB.publicar(cfg, rid, quem)
        except PB.PublicacaoErro as ex:
            return render_template("pcm/publicar.html", **_ctx_publicar(cfg, st, motivos,
                                   erro=f"Não publiquei: {ex}.")), 400
        except Exception as ex:      # noqa: BLE001 — rede, GitHub fora: a tela diz e nada muda na rodada
            return render_template("pcm/publicar.html", **_ctx_publicar(cfg, st, motivos,
                                   erro=f"O GitHub não respondeu ({type(ex).__name__}): nada foi publicado, ou "
                                        f"só parte; confira o repositório antes de tentar de novo.")), 502
        return redirect(na_raiz(f"/t/pcm/gerar?rodada={rid}&feito=publicada"), code=303)
    return render_template("pcm/publicar.html", **_ctx_publicar(cfg, st, motivos))


def gerar_observacoes():
    cfg = current_app.config
    if _de_outro_site():
        abort(403)
    semana = _semana_do_form()
    if not semana:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, erro="Semana inválida. Use o formato 2026-W41.")), 400
    I.salvar_observacoes(geracao.pasta_trabalho(cfg), semana, request.form.get("texto") or "", autor=_quem())
    return redirect(na_raiz(f"/t/pcm/gerar?semana={semana}&feito=observacoes"), code=303)


def gerar_observacoes_copiar():
    """Os dias de atendimento das usinas quase não mudam de uma semana para outra: começa pela anterior. Só
    copia para semana VAZIA, para nunca apagar o que alguém já escreveu."""
    cfg = current_app.config
    if _de_outro_site():
        abort(403)
    semana = _semana_do_form()
    if not semana:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, erro="Semana inválida. Use o formato 2026-W41.")), 400
    trab = geracao.pasta_trabalho(cfg)
    anterior = O.semana_anterior(semana)
    if I.observacoes(trab, semana).strip():
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, semana=semana,
                               erro=f"A semana {semana} já tem observações: não copiei por cima.")), 409
    texto = I.observacoes(trab, anterior)
    if not texto.strip():
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, semana=semana,
                               erro=f"A semana {anterior} não tem observações para copiar.")), 400
    I.salvar_observacoes(trab, semana, texto, autor=_quem())
    return redirect(na_raiz(f"/t/pcm/gerar?semana={semana}&feito=copiado"), code=303)


def gerar_estado():
    cfg = current_app.config
    st = geracao.ler_status(cfg, request.args.get("rodada") or "")
    if st is None:
        abort(404)
    estado = st.get("estado")
    if estado == "rodando" and not geracao.ativa(cfg, st["id"]):
        estado = "interrompida"
    return jsonify({"id": st["id"], "estado": estado, "duracao_s": st.get("duracao_s")})


def tarefas():
    """Tarefas e OS (17/12/2026, Levi): a lista da semana com os filtros no modelo A do Histórico de OS (o painel do
    Quadro, vários valores por campo, em cascata), o atraso em três níveis e o dia da semana no passar do mouse. As
    regras estão em `tarefas_tela.py`."""
    leitura = fonte.ler(current_app.config)
    ctx = _contexto_fonte(leitura)
    if leitura.dados is None:
        return render_template("pcm/tarefas.html", sem=None, **ctx)
    a = request.args
    sem = S.achar(leitura.dados, a.get("semana") or None)
    if sem is None:
        abort(404)
    sem = _tipo_do_fracttal(current_app.config, sem)

    def _valores(k):
        lista = a.getlist(k)
        if k == "q":
            return str(lista[0] if lista else "").strip()[:160]
        return Q.SEP.join(sorted({x for v in lista for x in Q.varios(v)}))[:400]
    filtros = {k: _valores(k) for k in TT.FILTROS}
    horario = "fora" if a.get("horario") == "fora" else None
    todas_semana = TT.linhas(sem, Q.hoje())
    base = [r for r in todas_semana if S.fora_do_horario(r)] if horario else todas_semana
    todas = TT.filtrar(base, filtros)
    try:
        pagina = max(1, int(a.get("pagina") or 1))
    except ValueError:
        pagina = 1
    paginas = max(1, -(-len(todas) // POR_PAGINA))
    pagina = min(pagina, paginas)
    linhas = [dict(r, _duracao=_h(r.get("duracao"))) for r in todas[(pagina - 1) * POR_PAGINA: pagina * POR_PAGINA]]
    # o que a URL leva (vários valores repetidos, `dia=seg&dia=qua`), para as etiquetas e a paginação
    sel_qs = [("semana", sem["week"])] + ([("horario", "fora")] if horario else []) + \
        ([("q", filtros["q"])] if filtros["q"] else []) + \
        [(c, v) for c, *_ in TT.CAMPOS for v in sorted(Q.varios(filtros[c]))]
    etiquetas = []
    for campo, rot, _todos, plural in TT.CAMPOS:
        vs = sorted(Q.varios(filtros[campo]), key=lambda v: v.lower())
        if vs:
            txt = [TT.rotulo(campo, v) for v in vs]
            etiquetas.append({"campo": campo, "rot": rot, "texto": txt[0] if len(txt) == 1 else f"{len(txt)} {plural}",
                              "todos": ", ".join(txt),
                              "href": "/t/pcm/tarefas?" + urlencode([kv for kv in sel_qs if kv[0] != campo])})
    # as OS retiradas na criação da semana e o Voltar à programação (17/12/2026): pela fila do Quadro
    dest = Q.destino(sem["week"], "publicada", Q.nexus_gera(current_app.config, sem["week"]), Q.hoje())
    retiradas = _retiradas(current_app.config, sem, esperar=False)
    aviso = {"aplicado": "Gravado nos ajustes da semana em curso: o robô do PCM traz a OS na próxima rodada (15 a 30 min).",
             "salvo": "Gravado nas observações desta semana no Nexus: vale na próxima geração."}.get(a.get("feito") or "")
    datas = {d: dm for d, dm in ((r["_d"], r["_dm"]) for r in todas_semana) if d}
    rotulos = {"dia": {d: f"{S.NOMES_DIA[d]} · {datas[d]}" if d in datas else S.NOMES_DIA[d] for d in S.DIAS}}
    rotulos["rol"] = {v: TT.rotulo("rol", v) for v in {str(r["_rol"]) for r in todas_semana}}
    kpis = TT.kpis(base, filtros, sem["week"], horario)
    return render_template("pcm/tarefas.html", sem=sem, semanas=S.semanas(leitura.dados), linhas=linhas,
                           total=len(todas), total_semana=len(sem.get("rows") or []), pagina=pagina, paginas=paginas,
                           filtros=filtros, horario=horario, campos_painel=TT.CAMPOS, painel=TT.painel(base, filtros),
                           contas=TT.contas(base, filtros), rotulos=rotulos, etiquetas=etiquetas, kpis=kpis,
                           url_limpar="/t/pcm/tarefas?" + urlencode([("semana", sem["week"])]),
                           url_pagina=lambda n: "?" + urlencode(sel_qs + [("pagina", n)]), retiradas=retiradas,
                           destino=dest, pode=pode_programar(), dias_rp=[(d, Q.NOMES_DIA[d]) for d in Q.DIAS_REPROGRAMAR],
                           turnos=Q.TURNOS, ret_aviso=aviso, ret_erro=str(a.get("erro") or "")[:300],
                           ret_aberto=bool(aviso or a.get("erro")), **ctx)


def gestao():
    # as tarefas pendentes de uma célula do Plano, para o painel lateral (12/10/2026): o mesmo endereço com
    # pu=<usina>&pc=<coluna>, pedido pelo fetch da própria tela
    if request.args.get("pu") is not None:
        ctx = _ctx_pendentes(current_app.config, request.args)
        if ctx is None:
            return render_template("pcm/_gestao_pendentes_erro.html"), 503
        return render_template("pcm/_gestao_pendentes.html", **ctx)
    # a tabela de um tipo da árvore Cliente ▸ Usina ▸ Tipo (04/11/2026): o mesmo endereço com arv/ac/au/at (e os
    # filtros de cima), pedido pelo fetch da tela quando o nó abre
    if request.args.get("arv") is not None:
        ctx = _ctx_arvore(current_app.config, request.args)
        if ctx is None:
            return render_template("pcm/_gestao_arvore.html", erro=True), 503
        return render_template("pcm/_gestao_arvore.html", **ctx)
    # as partes seguintes do Só atrasadas (04/11/2026): o mesmo endereço com ap=<de onde seguir>
    if request.args.get("ap") is not None:
        ctx = _ctx_atrasadas(current_app.config, request.args)
        if ctx is None:
            return render_template("pcm/_gestao_arvore.html", erro=True), 503
        return render_template("pcm/_gestao_atrasadas.html", parte=True, **ctx)
    # a Confiabilidade por ativo e o MTTR por equipe cluster (parte C, 04/11/2026), pedidos quando o bloco abre:
    # cf=conf | mttr | usina (com cc e cu)
    if request.args.get("cf") is not None:
        return _confiab(request.args)
    return render_template("pcm/gestao.html", **_ctx_gestao(current_app.config, request.args))


def quadro():
    if ST.visao_de_cliente():
        return _quadro_do_cliente()
    ctx = _ctx_quadro(current_app.config, request.args)
    if ctx is None:
        abort(404)
    return render_template("pcm/quadro.html", **ctx)


def quadro_os():
    """As tarefas de UMA OS na semana, para a janela da OS na visão Por cluster (01/01/2027): {itens, oss}, os mesmos da
    página do Quadro. Lá os itens vão com a página (só os dos cartões à vista); na visão por cluster todas as 1.300 tarefas
    estão à vista, e os itens delas dariam mais de 1 MB por abertura."""
    if ST.visao_de_cliente():
        abort(404)
    cfg, alvo = current_app.config, (request.args.get("os") or "").strip()
    base = _quadro_semana(cfg, (request.args.get("semana") or "").strip() or None,
                          (request.args.get("rodada") or "").strip() or None)
    sem = base["sem"]
    if sem is None or not alvo:
        abort(404)
    sem = dict(sem, **{k: [x for x in sem.get(k) or [] if str(x.get("os_id") or "") == alvo] for k in ("rows", "pendentes")})
    if not (sem["rows"] or sem["pendentes"]):
        abort(404)
    q = Q.montar(_tipo_do_fracttal(cfg, sem, sem_esperar=True), base["publicadas"], {}, todos=True, mostrar_pendentes=True)
    _motivos_no_quadro(cfg, q)
    return jsonify(itens=q["itens"], oss=q["oss"])


def quadro_do_cliente(semana: str = "", cluster: bool = False) -> dict:
    """{"r", "kb", "erro", "mes"} do Quadro da semana nas usinas do cliente da sessão: a conta da tela, que o Início do
    cliente usa para o número do cartão (`campo/inicio_cliente.py`)."""
    from ..campo import responsaveis as campo_resp
    from ..campo import versao_cliente as VCL
    from ..campo import visao
    leitura = fonte.ler(current_app.config)
    mes = ST.mes_do_cliente()
    usinas = ST.usinas_do_cliente() or set()
    try:
        b = visao._Base()
        nomes = campo_resp.Nomes(b)
        nome_de = {uid: str(u.get("nome") or "") for uid, u in b.por_id.items()}
    except Exception:            # noqa: BLE001 — sem o cadastro, nenhuma usina liga: a tela diz que não carregou
        nomes, nome_de = None, {}
    semanas = [s for s in (leitura.dados or {}).get("semanas") or [] if isinstance(s, dict)]
    usina_de = (lambda n: nomes.usina(n, fracttal=n)[0]) if nomes else (lambda n: None)
    # o Kanban da semana (16/12/2026, Levi: "Quadro da semana eu quero conforme tá no PCM, como Kanban"); a semana vem
    # do endereço (`semana`, a segunda), dentro do mês do topo
    return {"r": VCL.quadro(semanas, usina_de, usinas, mes, Q.hoje(), nome_de),
            "kb": VCL.kanban(semanas, usina_de, usinas, mes, Q.hoje(), nome_de, semana),
            # a visão Por cluster (02/01/2027), só quando é a escolhida
            "kc": VCL.por_cluster(semanas, usina_de, usinas, mes, Q.hoje(), nome_de, semana) if cluster else None,
            "erro": leitura.dados is None or nomes is None, "mes": mes}


def _quadro_do_cliente():
    """O Quadro da semana na versão do cliente (09/11/2026, entrega 2): a programação do mês do topo só nas usinas dele,
    por usina e por OS, sem equipe, responsável, horas nem reprogramação (`campo.versao_cliente.quadro`). A semana do
    endereço não vale aqui: o mês é o do topo, e o resto do Quadro (filtros, janela, motivos) é da Grid.
    Desde 16/12/2026 a tela é o Kanban da semana, como o do PCM (`VCL.kanban`), com a semana escolhida entre as do mês."""
    ver = _ver_do_quadro(request.args, "cliente_ver")
    d = quadro_do_cliente(request.args.get("semana", ""), cluster=ver == "cluster")
    return render_template("pcm/quadro_cliente.html", r=d["r"], kb=d["kb"], kc=d["kc"], ver=ver,
                           mes_nome=ST.nome_do_mes(d["mes"]), erro=d["erro"])


def _volta_equipe(f) -> str:
    """O responsável da Minha equipe de onde veio o Gravar (Levi, 30/11/2026: gravar a fila na Minha equipe volta para
    ela, não para o Quadro do PCM). Só texto limpo: sem quebra de linha e até 160 caracteres; o caminho do destino é
    fixo, o nome vai só na query (nada de redirecionamento aberto). Vazio = sem desvio."""
    return str(f.get("volta_equipe") or "").replace("\r", "").replace("\n", "").strip()[:160]


# os filtros do Quadro que a Minha equipe tem na página (o campo da equipe e a busca): só eles voltam para ela
_FILTROS_DA_EQUIPE = ("equipe", "q")


def _url_da_equipe(volta_equipe: str, volta: dict, **q) -> str:
    """O endereço da Minha equipe de onde veio o Gravar, com a MESMA semana (`semana`, `rodada`) e os filtros que existem
    nela (`equipe`, `q`). Revisão final de 30/11/2026: só com o responsável, a página voltava na semana padrão e com todas
    as equipes; numa semana que não era a padrão, a frase "N linhas gravadas nas observações da ..." dizia a semana errada
    e o `D.feito` do pcm-quadro.js limpava a fila de outra semana. Caminho fixo: só a query muda."""
    ida = [("responsavel", volta_equipe)] + [(k, volta[k]) for k in ("semana", "rodada") + _FILTROS_DA_EQUIPE
                                             if volta.get(k)]
    return "/t/campo/responsaveis/equipe?" + urlencode(ida + list(q.items()))


def quadro_reprogramar():
    """Grava a fila de reprogramação da página. Administrador ou setor PCM (`pode_programar`). Semana que o Nexus
    gera: nas observações dela no Nexus, direto. Semana em curso: nos ajustes da semana em curso do repositório do
    PCM, depois da confirmação."""
    cfg = current_app.config
    if _de_outro_site():
        abort(403)
    if not pode_programar():
        abort(403)
    f = request.form
    base = _quadro_semana(cfg, (f.get("semana") or "").strip() or None, (f.get("rodada") or "").strip() or None)
    sem = base["sem"]
    if sem is None:
        abort(404)
    try:
        itens = json.loads(f.get("itens") or "[]")
    except ValueError:
        itens = []
    # a retirada na criação que volta (17/12/2026, Tarefas e OS): só quando a fila traz uma
    voltam = RT.por_os(_retiradas(cfg, sem)) if any(isinstance(i, dict) and i.get("volta") for i in
                                                    (itens if isinstance(itens, list) else [])) else None
    linhas, problemas = Q.linhas_da_fila(sem, itens, voltam)
    dest = _destino_quadro(cfg, base)
    # a ordem do dia (01/01/2027, a visão Por cluster): só a semana que o Nexus gera a aceita; o arquivo da semana em curso
    # do robô do PCM só tem dia e turno
    try:
        ordem = QC.ordem_valida(sem, json.loads(f.get("ordem") or "{}"))[0] if dest["id"] == "nexus" else {}
    except ValueError:
        ordem = {}
    quem = _quem()
    volta = {"semana": sem["week"]}
    if base["rodada"]:
        volta["rodada"] = base["rodada"]
    volta_equipe = _volta_equipe(f)
    de_tarefas = f.get("de") == "tarefas"

    def _depois(**q):
        if de_tarefas:
            return redirect(na_raiz("/t/pcm/tarefas?") + urlencode(dict(semana=sem["week"], **q)) + "#retiradas",
                            code=303)
        if volta_equipe:
            return redirect(na_raiz(_url_da_equipe(volta_equipe, volta, **q)), code=303)
        return redirect(na_raiz("/t/pcm/quadro?") + urlencode(dict(volta, **q)), code=303)
    # os filtros da tela voltam junto: quem reprogramou a equipe dele continua nela
    volta.update({k: str(f.get("f_" + k))[:160] for k in Q.FILTROS if f.get("f_" + k)})
    if dest["id"] == "nexus":
        if problemas or not (linhas or ordem):
            msg = "Nada foi gravado: " + ("; ".join(problemas) if problemas else "a fila está vazia") + "."
            if de_tarefas:
                return _depois(erro=msg[:300])
            ctx = _ctx_quadro(cfg, volta, erro=msg)
            return render_template("pcm/quadro.html", **ctx), 400
        Q.salvar_no_nexus(cfg, sem["week"], linhas, quem, Q.tarefas_por_os(sem), ordem)
        return _depois(feito="salvo", n=len(linhas), **({"o": len(ordem)} if ordem else {}))
    if dest["id"] != "atual":
        if de_tarefas:
            return _depois(erro=("Esta semana não aceita gravar reprogramação: " + dest["texto"])[:300])
        ctx = _ctx_quadro(cfg, volta, erro="Esta semana não aceita gravar reprogramação: " + dest["texto"])
        return render_template("pcm/quadro.html", **ctx), 400
    itens_json = json.dumps(itens if isinstance(itens, list) else [], ensure_ascii=False)
    if not f.get("confirmo"):
        return render_template("pcm/reprogramar.html", **_ctx_reprogramar(cfg, sem["week"], linhas, problemas,
                                                                          itens_json,
                                                                          volta_equipe=volta_equipe, volta=volta,
                                                                          de_tarefas=de_tarefas))
    if problemas or not linhas:
        return render_template("pcm/reprogramar.html", **_ctx_reprogramar(
            cfg, sem["week"], linhas, problemas, itens_json, erro="Nada foi gravado.",
            volta_equipe=volta_equipe, volta=volta, de_tarefas=de_tarefas)), 400
    try:
        res = Q.aplicar_na_semana_em_curso(cfg, sem["week"], linhas, quem, f.get("sha_visto") or "",
                                           apagar_sem_semana=f.get("apagar") == "1", ativos=Q.tarefas_por_os(sem))
    except (Q.QuadroErro, PB.PublicacaoErro) as ex:
        return render_template("pcm/reprogramar.html", **_ctx_reprogramar(
            cfg, sem["week"], linhas, problemas, itens_json, erro=f"Não gravei: {ex}.",
            volta_equipe=volta_equipe, volta=volta, de_tarefas=de_tarefas)), 409
    except Exception as ex:      # noqa: BLE001 — rede, GitHub fora: a tela diz e nada muda
        return render_template("pcm/reprogramar.html", **_ctx_reprogramar(
            cfg, sem["week"], linhas, problemas, itens_json,
            erro=f"O GitHub não respondeu ({type(ex).__name__}): confira o repositório antes de tentar de novo.",
            volta_equipe=volta_equipe, volta=volta, de_tarefas=de_tarefas)), 502
    return _depois(feito="aplicado", n=len(linhas), commit=res.get("commit") or "")


def quadro_reprogramacoes():
    """As reprogramações da semana em curso (19/10/2026; o programador do PCM: "eu não achei isso da reprogramação",
    "ainda tá meio que fantasma pra mim, sem poder editar"): o Observacoes_Semana_Atual.txt inteiro, cada linha
    editável e removível, num bloco no fim do Quadro (Levi escolheu "Dentro do Quadro"). GET ?parte=1 = o bloco, que
    o pcm-reprogramacoes.js busca (ler o GitHub não atrasa o Quadro). Ver é de quem vê o Quadro; gravar, do PCM e
    do administrador (`pode_programar`), na semana em curso, com o sha que a pessoa viu."""
    cfg = current_app.config
    if request.method == "GET":
        if request.args.get("parte") != "1":
            return redirect(na_raiz("/t/pcm/quadro#reprogramacoes"), code=303)
        return render_template("pcm/_reprogramacoes.html", rp=_ctx_reprogramacoes(cfg))
    if not pode_programar() or _de_outro_site():
        abort(403)
    f = request.form
    tela = _linhas_do_form(f)
    sha = f.get("sha_visto") or ""
    sem, _ = _semana_em_curso(cfg)
    if sem is None or sem["week"] != (f.get("semana") or ""):
        return _quadro_com_reprogramacoes(cfg, f.get("semana"), 409, _ctx_reprogramacoes(
            cfg, erro="Não gravei: a semana em curso não é mais a que você abriu. Confira o arquivo de novo.",
            tentativa=[t for t, x in tela if not x]))
    if not f.get("confirmo"):
        return _quadro_com_reprogramacoes(cfg, sem["week"], 400, _ctx_reprogramacoes(
            cfg, tela=tela, sha=sha, erro="Nada foi gravado: marque o \"Confirmo\" antes de gravar."))
    ficam = [t for t, x in tela if not x]
    if Q.problemas_das_linhas(ficam):
        return _quadro_com_reprogramacoes(cfg, sem["week"], 400, _ctx_reprogramacoes(
            cfg, tela=tela, sha=sha, erro="Nada foi gravado: arrume ou tire as linhas marcadas em vermelho."))
    try:
        res = Q.regravar_semana_em_curso(cfg, sem["week"], ficam, _quem(), sha)
    except (Q.QuadroErro, PB.PublicacaoErro) as ex:
        return _quadro_com_reprogramacoes(cfg, sem["week"], 409, _ctx_reprogramacoes(
            cfg, erro=f"Não gravei: {ex}.", tentativa=ficam))
    except Exception as ex:      # noqa: BLE001 — rede, GitHub fora: a tela diz e nada muda
        return _quadro_com_reprogramacoes(cfg, sem["week"], 502, _ctx_reprogramacoes(
            cfg, erro=f"O GitHub não respondeu ({type(ex).__name__}): confira o repositório antes de tentar de novo.",
            tentativa=ficam))
    volta = {"semana": sem["week"], "rp": "gravado" if res["mudou"] else "igual"}
    if res["mudou"]:
        volta.update(commit=res["commit"] or "", entram=len(res["entram"]), saem=len(res["saem"]))
    return redirect(na_raiz("/t/pcm/quadro?") + urlencode(volta) + "#reprogramacoes", code=303)


# ── os motivos das tarefas e o backoffice (16/10/2026, nexus/pcm/motivos.py) ──────────────────────────────────
def quadro_motivo():
    """Marca, troca ou tira o motivo de uma tarefa pela janela da OS. JSON {semana, rodada, os, tarefa, codigo,
    motivo_id, obs, tirar}. A tarefa vem da SEMANA (a página só diz qual): OS e tarefa que a semana não tem não
    gravam. Com a marca feita pela OS (vale em todos os ativos dela), trocar ou tirar mexe nela."""
    cfg = current_app.config
    if not pode_marcar() or _de_outro_site():
        abort(403)
    d = request.get_json(silent=True) or {}
    base = _quadro_semana(cfg, str(d.get("semana") or "").strip() or None, str(d.get("rodada") or "").strip() or None)
    sem = base["sem"]
    if sem is None:
        return jsonify(ok=False, erro="A semana não foi achada: atualize a página."), 404
    linha = _tarefa_da_semana(sem, d)
    if linha is None:
        return jsonify(ok=False, erro="Esta tarefa não está nesta semana: atualize a página."), 400
    tirar = bool(d.get("tirar"))
    if not tirar and not str(d.get("motivo_id") or "").strip():
        return jsonify(ok=False, erro="Escolha o motivo."), 400
    est = M.ler(cfg, forcar=True)
    if est.get("erro"):
        return jsonify(ok=False, erro=f"Não consegui ler os motivos no banco ({est['erro']}): nada foi gravado."), 503
    antes = M.indice(M.vigentes(cfg, est))
    atual = M.motivo_de(antes, linha["os"], linha["codigo"], linha["tarefa"])
    # a marca que vale na linha é a da OS (sem código): trocar ou tirar mexe nela, em todos os ativos
    alvo = dict(linha, codigo="") if atual and not atual["codigo"] else linha
    try:
        r = M.marcar(cfg, alvo, None if tirar else d.get("motivo_id"), "" if tirar else str(d.get("obs") or ""),
                     _usuario(), semana=sem["week"], origem="quadro")
    except M.Recusada as ex:
        return jsonify(ok=False, erro=str(ex)), 400
    arq = _publicar_arquivo(cfg) if r["gravou"] else {"ok": True, "texto": ""}
    marca = r["marca"]
    geral = not alvo["codigo"]
    # a nota da OS no Fracttal ao ESCOLHER o motivo (20/10/2026, `nota_os`): marcar ou trocar; a observação e o tirar,
    # não. Quem escreve é a ponte /os/_nexus/pcm/nota, que a janela chama com este pedido (o cookie do Fracttal não
    # vem a /t/pcm; 26/10/2026)
    nota_pedido = None
    if not tirar and r["gravou"] and marca and (not atual or atual["motivo_id"] != marca["motivo_id"]):
        nota_pedido = NO.pedido(current_app._get_current_object(), linha["os"], NO.linha(
            M._agora(), marca["motivo"], linha["tarefa"], alvo["codigo"], str(d.get("obs") or "")), _usuario())
    os_, t_ = linha["os"], M.norm(linha["tarefa"])
    # a que passou a valer na linha: a do ativo vence a da OS
    efetiva = ((antes.get((os_, M.canon(linha["codigo"]), t_)) if linha["codigo"] else None) or marca) if geral             else (marca or antes.get((os_, "", t_)))
    return jsonify(ok=True, gravou=r["gravou"], geral=geral, marca=_marca_curta(marca) if marca else None,
                   efetiva=_marca_curta(efetiva) if efetiva else None, arquivo=arq, nota_pedido=nota_pedido,
                   efeito=_efeito(efetiva, _destino_quadro(cfg, base)["id"], tirou=tirar and not efetiva))


def motivo_do_app():
    """A marca do técnico pelo App de Campo (16/10/2026, Levi: "Sim, e já vale"; `motivos_app.py`). Sem sessão: vale
    a assinatura (a rota está em `auth.ROTAS_PUBLICAS`). Com a marca da OS valendo na tarefa, trocar ou tirar mexe
    nela, como na janela do Quadro."""
    cfg = current_app.config
    status, d = MA.conferir(cfg, request.headers.get("X-Nexus-Ts"), request.headers.get("X-Nexus-Assinatura"),
                            request.get_data())
    if status != 200:
        return jsonify(ok=False, erro=d), status
    # na fila do gravador, numa leitura e numa gravação do livro com as outras que esperam; das 8 threads do Nexus,
    # o App segura no máximo duas, por no máximo 15 s (22/10/2026, `motivos_app.entregar`)
    corpo, st = MA.entregar(current_app._get_current_object(), d, _motivos_do_app)
    return jsonify(corpo), st


def fora():
    cfg = current_app.config
    if request.args.get("ver") == "cadastro":
        return render_template("pcm/motivos_cadastro.html", **_ctx_cadastro(cfg))
    if request.args.get("ver") == "historico":
        return render_template("pcm/motivos_historico.html", **_ctx_historico(cfg, request.args))
    return render_template("pcm/fora.html", **_ctx_fora(cfg, request.args))


def _marca_vigente(cfg, iid: str) -> tuple[dict, dict]:
    """(a marca que vale na tarefa `iid`, a tarefa como o livro a guarda), lidas do banco agora; senão M.Recusada com a
    frase da tela. O alvo sai do livro, nunca da página."""
    if not iid or iid.startswith("_"):
        raise M.Recusada("A tarefa não foi achada: atualize a página.")
    est = M.ler(cfg, forcar=True)
    if est.get("erro"):
        raise M.Recusada(f"Não consegui ler os motivos no banco ({est['erro']}): nada foi gravado.")
    m = M.vigentes(cfg, est).get(iid)
    if not m:
        raise M.Recusada("Essa tarefa não tem mais motivo (alguém mudou agora): atualize a página.")
    return m, {k: m[k] for k in ("os", "codigo", "tarefa", "usina", "cliente", "tipo", "cluster", "data_prog")}


def tirar_motivo(cfg, iid: str) -> dict:
    """Tira o motivo da tarefa `iid` (o "Retornar à programação" do painel) e devolve o aviso da tela ({ok, erro,
    nota_pedido}). Saiu do `fora_marcar` em 01/12/2026 para a Minha equipe ter o mesmo poder (Levi: "tem um jeito do
    supervisor fazer voltar para a programação, tá certo? Tanto como o PCM faz, ele tem que ter esse poder"): as duas
    rotas chamam ESTA conta, cada uma com o `pode_marcar()` e o `_de_outro_site()` antes. O motivo do App também se
    tira (só a troca dele é recusada). A origem gravada é "painel": o livro não conhece outra (`motivos.ORIGENS`)."""
    try:
        _m, alvo = _marca_vigente(cfg, iid)
        r = M.marcar(cfg, alvo, None, "", _usuario(), origem="painel")
    except M.Recusada as ex:
        return {"erro": str(ex)}
    arq = _publicar_arquivo(cfg) if r["gravou"] else {"ok": True, "texto": ""}
    ok = f"Motivo tirado da OS {alvo['os']}." if r["gravou"] else "Nada mudou."
    return {"ok": " ".join(x for x in (ok, arq["texto"] if arq["ok"] else "") if x),
            "erro": "" if arq["ok"] else arq["texto"], "nota_pedido": None}


def fora_marcar():
    """Do painel, numa tarefa que já tem motivo (`item`): troca o motivo marcado pelo PCM (na própria célula Motivo),
    edita a observação (na própria célula Observação) ou tira o motivo. O motivo que o técnico mandou pelo App não
    se troca aqui (Levi, 16/10/2026: "se o técnico disse tá dito"); a observação e o "Tirar motivo", sim. O
    "Marcar pela OS" saiu ("atrapalha mais que ajuda"): marca-se no Quadro da semana e pelo App. O tirar é o
    `tirar_motivo`, o mesmo do "Voltar para a programação" da Minha equipe."""
    cfg = current_app.config
    if not pode_marcar() or _de_outro_site():
        abort(403)
    f = request.form
    volta = {k: str(f.get("v_" + k))[:80] for k in FILTROS_FORA if f.get("v_" + k)}
    destino = na_raiz("/t/pcm/fora-da-programacao") + ("?" + urlencode(volta) if volta else "")
    if f.get("tirar") == "1":
        session["pcm_motivos_aviso"] = tirar_motivo(cfg, (f.get("item") or "").strip())
        return redirect(destino, code=303)
    try:
        m, alvo = _marca_vigente(cfg, (f.get("item") or "").strip())
        pedido = str(f.get("motivo_id") or "").strip()
        motivo_id = pedido or m["motivo_id"]
        if m["origem_motivo"] == "app" and str(motivo_id) != str(m["motivo_id"]):
            raise M.Recusada("O motivo que o técnico mandou pelo App não se troca: dá para editar a observação ou "
                             "tirar o motivo.")
        obs = f.get("obs") if f.get("obs") is not None else m["obs"]
        r = M.marcar(cfg, alvo, motivo_id, obs, _usuario(), origem="painel")
    except M.Recusada as ex:
        session["pcm_motivos_aviso"] = {"erro": str(ex)}
    else:
        arq = _publicar_arquivo(cfg) if r["gravou"] else {"ok": True, "texto": ""}
        nova = r["marca"]
        # trocar o motivo é escolher: a nota da OS no Fracttal (20/10/2026, `nota_os`), que a página escreve pela ponte
        # /os/_nexus/pcm/nota ao abrir com este pedido (o cookie do Fracttal não vem a /t/pcm; 26/10/2026)
        nota_pedido = None
        if r["gravou"] and nova and nova["motivo_id"] != m["motivo_id"]:
            nota_pedido = NO.pedido(current_app._get_current_object(), alvo["os"], NO.linha(
                M._agora(), nova["motivo"], alvo["tarefa"], alvo["codigo"], obs), _usuario())
        ok = ("Nada mudou." if not r["gravou"] else
              f"OS {alvo['os']}: {nova['motivo']}." if nova and nova["motivo_id"] != m["motivo_id"] else
              f"OS {alvo['os']}: observação salva.")
        session["pcm_motivos_aviso"] = {"ok": " ".join(x for x in (ok, arq["texto"] if arq["ok"] else "") if x),
                                        "erro": "" if arq["ok"] else arq["texto"], "nota_pedido": nota_pedido}
    return redirect(destino, code=303)


def fora_cadastro():
    """O cadastro dos motivos: incluir, editar (nome, descrição, se tira da programação) e tirar. Administrador e
    setor PCM (Levi, 16/10/2026: "Administrador e setor PCM")."""
    cfg = current_app.config
    if not pode_programar() or _de_outro_site():
        abort(403)
    f = request.form
    acao = f.get("acao") or ""
    try:
        r = M.cadastro(cfg, acao, _usuario(), motivo_id=f.get("motivo_id"), nome=f.get("nome"),
                       descricao=f.get("descricao"), tira=f.get("tira") == "1", etiqueta=f.get("etiqueta"),
                       setor=f.get("setor_id"))
    except M.Recusada as ex:
        session["pcm_motivos_aviso"] = {"erro": str(ex)}
    else:
        mudou = acao != "editar" or r.get("mudou")
        arq = _publicar_arquivo(cfg) if mudou else {"ok": True, "texto": ""}
        ok = {"criar": f"Motivo {r['nome']} incluído.", "excluir": f"Motivo {r['nome']} tirado do cadastro.",
              "editar": f"Motivo {r['nome']} salvo." if mudou else "Nada mudou."}.get(acao, "Salvo.")
        session["pcm_motivos_aviso"] = {"ok": " ".join(x for x in (ok, arq["texto"] if arq["ok"] else "") if x),
                                        "erro": "" if arq["ok"] else arq["texto"]}
    return redirect(na_raiz("/t/pcm/fora-da-programacao?ver=cadastro"), code=303)


def fora_publicar():
    """Manda de novo o arquivo do robô (quando a última marca não chegou ao repositório do PCM)."""
    cfg = current_app.config
    if not pode_marcar() or _de_outro_site():
        abort(403)
    arq = _publicar_arquivo(cfg, agora=True)
    session["pcm_motivos_aviso"] = ({"ok": arq["texto"] or "O arquivo do robô já estava em dia."} if arq["ok"]
                                    else {"erro": arq["texto"]})
    return redirect(na_raiz("/t/pcm/fora-da-programacao"), code=303)


def gerar_backoffice():
    """A lista do backoffice (Gerar a semana, no fim da tela): pôr ou tirar um nome. Quem abre a tela Gerar mexe nela,
    como nas observações."""
    cfg = current_app.config
    if _de_outro_site():
        abort(403)
    semana = _semana_do_form() or ""
    f = request.form
    try:
        r = M.backoffice_definir(cfg, f.get("nome"), f.get("acao") == "por", _usuario())
    except M.Recusada as ex:
        session["pcm_motivos_aviso"] = {"erro": str(ex)}
    else:
        arq = _publicar_arquivo(cfg) if r["gravou"] else {"ok": True, "texto": ""}
        ok = (f"{r['nome']} {'entrou na' if f.get('acao') == 'por' else 'saiu da'} lista do backoffice."
              if r["gravou"] else "Nada mudou.")
        session["pcm_motivos_aviso"] = {"ok": " ".join(x for x in (ok, arq["texto"] if arq["ok"] else "") if x),
                                        "erro": "" if arq["ok"] else arq["texto"]}
    return redirect(na_raiz("/t/pcm/gerar?") + urlencode({"semana": semana}) + "#backoffice", code=303)


# ── Técnicos por usina (17/10/2026; nexus/pcm/atribuicoes.py e tecnicos_usina.py) ──────────────────────────────
def tecnicos():
    """Quem vê e pode rondar cada usina no App de Campo (Levi, 17/10/2026: "cria uma estrutura que liga usina e
    técnico e o PCM pode editar a vontade"). Veem os setores PCM e Responsáveis UFV; edita quem `pode_programar`."""
    cfg = current_app.config
    ctx = TU.montar(cfg, request.args)
    aviso = session.pop("pcm_tecnicos_aviso", None) or {}
    # a aba Histórico (24/11/2026): todas as decisões, no modelo do Histórico de OS
    hist = None
    if ctx["ver"] == "historico" and not ctx["erro_cadastro"]:
        base = TU.ler_base()
        hist = TU.historico_geral(cfg, base, TU.pessoas_de_campo(base, cfg), request.args)
    return render_template("pcm/tecnicos.html", **ctx, hist=hist, pode=pode_programar() and not ctx["erro_cadastro"],
                           admin=bool(session.get("admin")),
                           ok=aviso.get("ok", ""), erro_acao=aviso.get("erro", ""),
                           algum_filtro=any(ctx["pedido"].values()))


def tecnicos_decidir():
    """Pôr (fixo, ou apoio com datas) ou tirar um técnico de uma usina, e reenviar ao App as ligações de uma usina
    cujo nome no Fracttal (ou o e-mail de um técnico) mudou. O nome da usina e o código da pessoa saem do cadastro,
    nunca da página."""
    cfg = current_app.config
    if not pode_programar() or _de_outro_site():
        abort(403)
    f = request.form
    volta = {k: str(f.get("v_" + k))[:80] for k in ("ver", "todas") + TU.FILTROS if f.get("v_" + k)}
    try:
        session["pcm_tecnicos_aviso"] = {"ok": _tecnicos_decidir(cfg, f)}
    except (AT.Recusada, TU.SemCadastro) as ex:
        session["pcm_tecnicos_aviso"] = {"erro": str(ex)}
    return redirect(na_raiz("/t/pcm/tecnicos-por-usina") + ("?" + urlencode(volta) if volta else ""), code=303)


def tecnicos_usinas_do_tecnico():
    """As usinas que o técnico vê, escolhidas de uma vez na aba Por técnico (24/11/2026; Levi: "clicar no técnico e
    escolher as usinas, que ele vai ver"): põe como fixo as marcadas que ele não tem e tira as desmarcadas, numa gravação
    só (`TU.pedidos_do_tecnico`, montados dentro da trava). Quem `pode_programar`."""
    cfg = current_app.config
    if not pode_programar() or _de_outro_site():
        abort(403)
    f = request.form
    volta = {k: str(f.get("v_" + k))[:80] for k in ("ver", "todas") + TU.FILTROS if f.get("v_" + k)}
    try:
        pid = _num_arg(f.get("pessoa_id"))
        base = TU.ler_base()
        pessoas = TU.pessoas_de_campo(base, cfg)
        if not pid or pid not in pessoas:
            raise AT.Recusada("Essa pessoa não é de campo no cadastro: atualize a página. Nada foi gravado.")
        antes = {uid for (uid, p, _papel) in AT.atuais(AT.ler(cfg, forcar=True), AT.hoje_id()) if p == pid}
        quer = {u for u in (_num_arg(x) for x in f.getlist("usina")) if u}
        fr = TU._fracttal(base, est=AT.ler(cfg), hoje=AT.hoje_id())
        n = AT.decidir_varias(cfg, TU.pedidos_do_tecnico(base, pessoas, fr, pid, f.getlist("usina")), _usuario(), "tela")
        postas, tiradas = len(quer - antes), len(antes - quer)
        nome = pessoas[pid]["nome"]
        partes = [f"{postas} {'usina posta' if postas == 1 else 'usinas postas'}" if postas else "",
                  f"{tiradas} {'tirada' if tiradas == 1 else 'tiradas'}" if tiradas else ""]
        session["pcm_tecnicos_aviso"] = {"ok": (f"{nome}: {' e '.join(x for x in partes if x)}." if n else
                                                f"{nome}: nada mudou.")}
    except (AT.Recusada, TU.SemCadastro) as ex:
        session["pcm_tecnicos_aviso"] = {"erro": str(ex)}
    return redirect(na_raiz("/t/pcm/tecnicos-por-usina") + ("?" + urlencode(volta) if volta else ""), code=303)


def tecnicos_reemitir_tudo():
    """O "Reenviar tudo ao App" (05/11/2026): as ligações de todas as usinas cujo nome no Fracttal ou código da
    pessoa mudou, numa gravação só, com as regras do Reenviar de uma usina. Quem `pode_programar`. O `esperado` é a
    conta que a pessoa confirmou: diferente da de agora (alguém mudou a lista no meio), nada grava."""
    cfg = current_app.config
    if not pode_programar() or _de_outro_site():
        abort(403)
    f = request.form
    volta = {k: str(f.get("v_" + k))[:80] for k in ("ver", "todas") + TU.FILTROS if f.get("v_" + k)}
    try:
        session["pcm_tecnicos_aviso"] = {"ok": _tecnicos_reemitir_tudo(cfg, f)}
    except (AT.Recusada, TU.SemCadastro) as ex:
        session["pcm_tecnicos_aviso"] = {"erro": str(ex)}
    return redirect(na_raiz("/t/pcm/tecnicos-por-usina") + ("?" + urlencode(volta) if volta else ""), code=303)


def tecnicos_carga_inicial():
    """A regra da equipe (cada pessoa de campo recebe as usinas da equipe dela), uma vez, com o livro vazio: a lista
    nasce perto do que o App mostra hoje. Só administrador."""
    cfg = current_app.config
    if not session.get("admin") or _de_outro_site():
        abort(403)
    try:
        est = AT.ler(cfg, forcar=True)
        if est.get("erro"):
            raise AT.Recusada(f"Não consegui ler os técnicos por usina no banco ({est['erro']}): nada foi gravado.")
        if est["decisoes"]:
            raise AT.Recusada("A carga inicial é só para o começo: o livro já tem decisões, e nada foi gravado.")
        base = TU.ler_base()
        n = AT.decidir_varias(cfg, TU.pedidos_da_carga_inicial(base, TU.pessoas_de_campo(base, cfg)), _usuario(),
                              "carga_inicial")
        session["pcm_tecnicos_aviso"] = {"ok": f"Carga inicial feita: {n} ligações pela regra da equipe."}
    except (AT.Recusada, TU.SemCadastro) as ex:
        session["pcm_tecnicos_aviso"] = {"erro": str(ex)}
    return redirect(na_raiz("/t/pcm/tecnicos-por-usina"), code=303)


def tecnicos_historico():
    """O histórico de uma usina (a tela pede por fetch e põe na janela ao lado)."""
    cfg = current_app.config
    uid = _num_arg(request.args.get("usina"))
    try:
        base = TU.ler_base()
    except TU.SemCadastro:
        abort(503)
    if not uid or uid not in base.por_id:
        abort(404)
    hist = TU.historico_da_usina(cfg, base, TU.pessoas_de_campo(base, cfg), uid)
    return render_template("pcm/_tecnicos_historico.html", hist=hist,
                           usina=str(base.por_id[uid].get("nome") or f"Usina {uid}"))


# ── Gerar no PC (27/11/2026, `geracao_pc.py`): o computador ligado e a API do aplicativo "Nexus PCM" ────────────────────
# o aplicativo para baixar (`NEXUS_PCM_APP_URL`, o .exe publicado): sem ele, a tela diz que o administrador o entrega (27/11/2026:
# o 1º foi mandado à pessoa do PCM pelo Levi). Link direto, e não um redirecionamento do Nexus para fora


def _endereco_publico() -> str:
    """O endereço do Nexus como a pessoa o vê, para o código do aplicativo. Atrás do proxy o `host_url` é o endereço de
    dentro do servidor (a prova de 27/11/2026: o código saiu com https://10.32.28.19:5070, e o aplicativo não conectava);
    o `Origin` do POST da própria tela é o de fora (o `_de_outro_site` já o confere)."""
    origem = (request.headers.get("Origin") or "").strip().rstrip("/")
    return origem if origem.startswith(("https://", "http://")) else request.host_url.rstrip("/")


def gerar_pc_ligar():
    """Liga um computador ao "Gerar no PC": o código aparece uma vez, na própria tela. Quem programa (PCM, admin)."""
    cfg = current_app.config
    if _de_outro_site() or not pode_programar():
        abort(403)
    try:
        cod = GPC.ligar(cfg, request.form.get("nome"), _quem(), _endereco_publico() + na_raiz(""))
    except GPC.Recusado as ex:
        return render_template("pcm/gerar.html", **_ctx_gerar(cfg, erro=str(ex))), 400
    resp = render_template("pcm/gerar.html", **_ctx_gerar(cfg, ok="Computador ligado. Copie o código agora: ele não "
                                                                     "aparece de novo."), codigo_pc=cod)
    return resp, 200, {"Cache-Control": "no-store"}


def gerar_pc_desligar():
    cfg = current_app.config
    if _de_outro_site() or not pode_programar():
        abort(403)
    GPC.desligar(cfg, str(request.form.get("id") or ""), _quem())
    return redirect(na_raiz("/t/pcm/gerar?feito=pc_desligado"), code=303)


def _computador():
    """O computador ligado do pedido do aplicativo (a chave no `Authorization: Bearer`), ou 401."""
    cab = request.headers.get("Authorization") or ""
    comp = GPC.quem_e(current_app.config, cab[7:] if cab.lower().startswith("bearer ") else "")
    if comp is None:
        abort(401)
    return comp


def _erro_pc(msg: str, status: int = 400):
    return jsonify({"ok": False, "erro": msg}), status


def pc_ola():
    """O aplicativo confere a conexão: o nome do computador e a semana que a tela de Gerar sugere."""
    comp = _computador()
    return jsonify({"ok": True, "computador": comp.get("nome"), "semana": geracao.semana_padrao()})


def pc_rodada():
    comp = _computador()
    semana = str((request.get_json(silent=True) or {}).get("semana") or "").strip()
    try:
        st = GPC.abrir_rodada(current_app.config, semana, comp)
    except ValueError:
        return _erro_pc("Semana inválida. Use o formato 2026-W49.")
    except geracao.NaoPronto as ex:
        return _erro_pc(f"Ainda não dá para gerar: {ex}.", 409)
    except Exception as ex:      # noqa: BLE001 — o aplicativo mostra o motivo (a prova de 27/11/2026 só via "500")
        logging.getLogger(__name__).exception("Gerar no PC: a preparação da rodada falhou")
        msg = f"O Nexus não conseguiu preparar a rodada ({type(ex).__name__}: {str(ex)[:200]})."
        if isinstance(ex, OSError) and getattr(ex, "errno", None) in (28, 122):     # sem espaço / cota de disco
            msg += " O disco do servidor está cheio: avise o administrador do Nexus."
        return _erro_pc(msg, 500)
    return jsonify({"ok": True, "id": st["id"], "semana": st["semana"],
                    "tela": request.host_url.rstrip("/") + na_raiz("/t/pcm/gerar?rodada=") + st["id"]})


def pc_pacote(rid):
    comp = _computador()
    try:
        dados = GPC.pacote(current_app.config, rid, comp)
    except GPC.Recusado as ex:
        return _erro_pc(str(ex), 409)
    return dados, 200, {"Content-Type": "application/zip", "Cache-Control": "no-store"}


def pc_credencial():
    _computador()
    try:
        cred = GPC.credencial(current_app.config)
    except GPC.Recusado as ex:
        return _erro_pc(str(ex), 409)
    resp = jsonify(dict(cred, ok=True))
    resp.headers["Cache-Control"] = "no-store"
    return resp


def pc_andamento(rid):
    comp = _computador()
    try:
        GPC.andamento(current_app.config, rid, comp, (request.get_json(silent=True) or {}).get("etapa"))
    except GPC.Recusado as ex:
        return _erro_pc(str(ex), 409)
    return jsonify({"ok": True})


def pc_entregar(rid):
    comp = _computador()
    try:
        relato = json.loads(request.form.get("relato") or "{}")
    except ValueError:
        relato = {}
    plan = request.files.get("planilha")
    log_ = request.files.get("log")
    try:
        r = GPC.entregar(current_app.config, rid, comp, plan.read() if plan else None, log_.read() if log_ else b"",
                         relato if isinstance(relato, dict) else {})
    except GPC.Recusado as ex:
        return _erro_pc(str(ex), 409)
    return jsonify(dict(r, ok=True, tela=request.host_url.rstrip("/") + na_raiz("/t/pcm/gerar?rodada=") + rid))


def registrar_pcm(bp) -> None:
    """As rotas da programação semanal na torre PCM, na ordem de antes. Cada uma mora no alto deste módulo desde
    08/11/2026 (o mapa do desembaraço: eram 25 funções dentro desta, que não se testavam nem se trocavam sozinhas);
    aqui só se ligam ao `bp` da torre, com o mesmo endereço, os mesmos métodos e o mesmo endpoint (o nome da
    função), e o PCM segue sem importar a torre."""
    bp.add_url_rule("/gerar", view_func=gerar, methods=["GET", "POST"])
    bp.add_url_rule("/gerar/planilha", view_func=gerar_planilha)
    bp.add_url_rule("/gerar/importar", view_func=gerar_importar, methods=["POST"])
    bp.add_url_rule("/gerar/importar-repositorio", view_func=gerar_importar_repositorio, methods=["POST"])
    bp.add_url_rule("/gerar/publicar", view_func=gerar_publicar, methods=["GET", "POST"])
    bp.add_url_rule("/gerar/observacoes", view_func=gerar_observacoes, methods=["POST"])
    bp.add_url_rule("/gerar/observacoes/copiar", view_func=gerar_observacoes_copiar, methods=["POST"])
    bp.add_url_rule("/gerar/estado", view_func=gerar_estado)
    bp.add_url_rule("/gerar/pc/ligar", view_func=gerar_pc_ligar, methods=["POST"])
    bp.add_url_rule("/gerar/pc/desligar", view_func=gerar_pc_desligar, methods=["POST"])
    # a API do aplicativo "Nexus PCM": rotas públicas no portão (`auth.ROTAS_PUBLICAS`), protegidas pela chave do
    # computador ligado (`_computador`), como as rotas do App de Campo pela chave dele
    bp.add_url_rule("/pc/ola", view_func=pc_ola)
    bp.add_url_rule("/pc/rodada", view_func=pc_rodada, methods=["POST"])
    bp.add_url_rule("/pc/rodada/<rid>/pacote", view_func=pc_pacote)
    bp.add_url_rule("/pc/credencial", view_func=pc_credencial)
    bp.add_url_rule("/pc/rodada/<rid>/andamento", view_func=pc_andamento, methods=["POST"])
    bp.add_url_rule("/pc/rodada/<rid>/entregar", view_func=pc_entregar, methods=["POST"])
    bp.add_url_rule("/tarefas", view_func=tarefas)
    bp.add_url_rule("/gestao", view_func=gestao)
    bp.add_url_rule("/quadro", view_func=quadro)
    bp.add_url_rule("/quadro/os", view_func=quadro_os)
    bp.add_url_rule("/quadro/reprogramar", view_func=quadro_reprogramar, methods=["POST"])
    bp.add_url_rule("/quadro/reprogramacoes", view_func=quadro_reprogramacoes, methods=["GET", "POST"])
    bp.add_url_rule("/quadro/motivo", view_func=quadro_motivo, methods=["POST"])
    bp.add_url_rule("/motivos/app", view_func=motivo_do_app, methods=["POST"])
    bp.add_url_rule("/fora-da-programacao", view_func=fora)
    bp.add_url_rule("/fora-da-programacao/marcar", view_func=fora_marcar, methods=["POST"])
    bp.add_url_rule("/fora-da-programacao/cadastro", view_func=fora_cadastro, methods=["POST"])
    bp.add_url_rule("/fora-da-programacao/publicar", view_func=fora_publicar, methods=["POST"])
    bp.add_url_rule("/gerar/backoffice", view_func=gerar_backoffice, methods=["POST"])
    bp.add_url_rule("/tecnicos-por-usina", view_func=tecnicos)
    bp.add_url_rule("/tecnicos-por-usina/decidir", view_func=tecnicos_decidir, methods=["POST"])
    bp.add_url_rule("/tecnicos-por-usina/reemitir-tudo", view_func=tecnicos_reemitir_tudo, methods=["POST"])
    bp.add_url_rule("/tecnicos-por-usina/usinas-do-tecnico", view_func=tecnicos_usinas_do_tecnico, methods=["POST"])
    bp.add_url_rule("/tecnicos-por-usina/carga-inicial", view_func=tecnicos_carga_inicial, methods=["POST"])
    bp.add_url_rule("/tecnicos-por-usina/historico", view_func=tecnicos_historico)


def _tecnicos_decidir(cfg, f) -> str:
    """A decisão de um formulário da tela Técnicos por usina; devolve o texto do aviso ou levanta `AT.Recusada` (ou
    `TU.SemCadastro`, sem o cadastro do banco)."""
    acao = f.get("acao")
    uid = _num_arg(f.get("usina_id"))
    est = AT.ler(cfg, forcar=True)
    if est.get("erro"):
        raise AT.Recusada(f"Não consegui ler os técnicos por usina no banco ({est['erro']}): nada foi gravado.")
    base = TU.ler_base()
    u = base.por_id.get(uid) if uid else None
    if not u or str(u.get("excluido") or "").strip().lower() == "sim":
        raise AT.Recusada("A usina não foi achada no cadastro: atualize a página.")
    pessoas = TU.pessoas_de_campo(base, cfg)
    if acao == "reemitir":
        n = _reemitir(cfg, base, pessoas, f, usina_id=uid)
        return f"{n} {'ligação reenviada' if n == 1 else 'ligações reenviadas'} ao App."
    pid = _num_arg(f.get("pessoa_id"))
    if not pid:
        raise AT.Recusada("Escolha a pessoa.")
    if acao == "por":
        if pid not in pessoas:
            raise AT.Recusada("Essa pessoa não é de campo ativa no cadastro: confira a ficha dela.")
        # sem a foto do App, a usina de duas grafias vai com o nome das linhas que já valem nela (o livro, `est`)
        r = AT.decidir(cfg, usina_id=uid, usina_fracttal=TU.nome_no_fracttal(base, uid, est), pessoa_id=pid,
                       pessoa_hmac=pessoas[pid]["hmac"], na_usina=True, usuario=_usuario(), de=f.get("de") or "",
                       ate=f.get("ate") or "", obs=f.get("obs") or "")
    elif acao == "tirar":
        # o tirar leva o nome e o código da linha que pôs: é por eles que o App acha a ligação a tirar
        x = AT.atuais(est, AT.hoje_id()).get((uid, pid, "executa")) or {}
        r = AT.decidir(cfg, usina_id=uid, usina_fracttal=str(x.get("usina_fracttal") or ""), pessoa_id=pid,
                       pessoa_hmac=str(x.get("pessoa_hmac") or ""), na_usina=False, usuario=_usuario())
    else:
        abort(400)
    return r["texto"]


def _tecnicos_reemitir_tudo(cfg, f) -> str:
    """O "Reenviar tudo ao App"; devolve o texto do aviso ou levanta `AT.Recusada` (ou `TU.SemCadastro`)."""
    base = TU.ler_base()
    n = _reemitir(cfg, base, TU.pessoas_de_campo(base, cfg), f)
    return f"{n} {'ligação reenviada' if n == 1 else 'ligações reenviadas'} ao App, numa gravação só."


def _reemitir(cfg, base, pessoas: dict, f, usina_id: int | None = None) -> int:
    """A reemissão (de uma usina ou de todas) que a tela confirmou. Revisão de 05/11/2026 (achados 2 e 5): os pedidos
    saem de uma leitura NOVA do livro, dentro da trava do `decidir_varias`, e só gravam se o resumo deles
    (`TU.resumo_da_reemissao`: os pares usina, pessoa, nome e código) for o que a tela mostrou e a pessoa confirmou. O
    `esperado` é obrigatório; sem ele, ou com nada a reenviar, a recusa é clara e nada grava. Antes, a conta da tela e a
    gravação tinham uma janela entre elas, e um "tirar" no meio voltava atrás."""
    esperado = str(f.get("esperado") or "").strip()[:40]
    if not esperado:
        raise AT.Recusada("Faltou a conferência da tela (o resumo das ligações a reenviar): atualize a página e reenvie. "
                          "Nada foi gravado.")
    foto = TU.usinas_do_app()

    def montar(est, hoje):
        fr = TU._fracttal(base, do_app=foto, est=est, hoje=hoje)
        return TU._reemissoes(base, pessoas, est, hoje, usina_id=usina_id, fr=fr)

    def conferir(pedidos):
        if not pedidos:
            raise AT.Recusada("Nada a reenviar: o App já tem o nome e os códigos de hoje. Nada foi gravado.")
        if TU.resumo_da_reemissao(pedidos) != esperado:
            raise AT.Recusada(f"A conta mudou desde que a tela abriu (agora são {len(pedidos)} "
                              f"{'ligação' if len(pedidos) == 1 else 'ligações'} a reenviar): confira na tela e "
                              "reenvie. Nada foi gravado.")
    return AT.decidir_varias(cfg, montar, _usuario(), "reemissao", conferir=conferir)


# ── Gestão PCM: a aba Gestão PCM do painel (nexus/pcm/gestao.py) ────────────────────────────────────────────────
# As 32 mil tarefas do gestao_pcm.json não precisam ser revarridas a cada clique: o escopo, o recorte dos filtros de
# cima, as árvores e a base atômica ficam guardados pela versão do arquivo (dataHash) e pelos filtros (`G.chave`: o
# filtro sem maiúscula e com as escolhas em ordem, então duas URLs que filtram igual dividem a entrada); a Gerencial
# decifrada, pela versão do mpas.json. A rota da tabela de um tipo e as partes do Só atrasadas usam a mesma cópia.
_G_CACHE: dict = {}
# passou disso, limpa tudo (menos a versão): cada combinação de filtros guarda 5 entradas (o recorte, as tarefas do
# Plano, a base, a Fila e a aba); eram 4, e o teto era 40, até 04/11/2026
_G_TETO = 80


def _guardado(chave, fazer):
    # sem ler duas vezes do dicionário: outra requisição pode limpá-lo no meio (o servidor atende em paralelo)
    v = _G_CACHE.get(chave)
    if v is None:
        v = fazer()
        if len(_G_CACHE) > _G_TETO:
            # a versão fica (revisão da parte A, 04/11/2026): sem ela, o pedido seguinte via "outra versão" do arquivo e
            # limpava tudo de novo, inclusive o que este acabou de montar
            versao = _G_CACHE.get("versao")
            _G_CACHE.clear()
            if versao is not None:
                _G_CACHE["versao"] = versao
        _G_CACHE[chave] = v
    return v


def _gestao_lida(cfg):
    """A leitura do gestao_pcm.json, os dados e a versão. Arquivo novo do robô: o que foi guardado da versão anterior
    sai inteiro (cada versão prende ~49 MB de tarefas, medido em 08/10/2026; sem isto, várias versões velhas ficariam
    na memória antes de o teto limpar)."""
    leitura = fonte.ler_gestao(cfg)
    d = leitura.dados
    if d is None:
        return leitura, None, None
    versao = d.get("dataHash") or d.get("geradoEm")
    if _G_CACHE.get("versao") != versao:
        _G_CACHE.clear()
        _G_CACHE["versao"] = versao
    return leitura, d, versao


def _recorte(d, versao, f):
    escopo = _guardado(("escopo", versao), lambda: G.escopo(d.get("tarefas")))
    return _guardado(("recorte", versao, G.chave(f)), lambda: G.recortar(escopo, f))


def _do_plano(d, versao, f, o):
    """As tarefas do Plano & Fila (a matriz, as pendentes da célula, a Fila do Fracttal) e se o Tipo do Plano sobrepôs
    o Tipo de cima (preventivas.js): as mesmas para a tela e para o painel lateral, então o número bate."""
    rec = _recorte(d, versao, f)
    local = G.tipo_local(o, f)
    return _guardado(("plano", versao, G.chave(f), local), lambda: G.tarefas_do_plano(rec, f, local)), local


def _dias_alerta(d) -> int:
    try:
        return int(d.get("diasAlerta") or 10)      # o `diasAlerta||10` do painel
    except (TypeError, ValueError):
        return 10


def _aba(d, versao, f):
    rec = _recorte(d, versao, f)
    return _guardado(("aba", versao, G.chave(f)), lambda: G.aba(rec.todas, _dias_alerta(d), f.atr))


def _pares(args) -> dict:
    """Os parâmetros da URL com TODOS os valores de cada um: o filtro de cima pode repetir (`?cliente=A&cliente=B`), e
    o `args.items()` de antes levava só o primeiro para os links da tela."""
    itens = args.lists() if hasattr(args, "lists") else (
        (k, list(v) if isinstance(v, (list, tuple)) else [v]) for k, v in args.items())
    out = {}
    for k, vs in itens:
        vs = [v for v in vs if v not in ("", None)]
        if vs:
            out[k] = vs
    return out


def _gerencial(cfg) -> tuple[dict | None, str]:
    """A planilha da Gerencial aberta com a senha do .env (só em memória: nunca vai para o banco). Para a página, só a
    Fila do Relatório executivo (o `manut` e o `bd`, nexus/pcm/relatorio_exec, 14/10/2026), porque o JS do painel faz a
    conta no navegador, como o painel faz com a senha do login de administrador; e só para quem a tela deixa entrar."""
    senha = cfg.get("NEXUS_PCM_MPAS_SENHA")
    if not senha:
        return None, "sem_chave"
    lm = fonte.ler_mpas(cfg)
    if lm.dados is None:
        return None, f"não consegui ler o mpas.json ({lm.erro})"
    try:
        return _guardado(("mpas", lm.dados.get("geradoEm"), lm.dados["ct"][:64]), lambda: G.decifrar(lm.dados, senha)), ""
    except Exception:      # noqa: BLE001 — senha errada ou pacote novo: a tela diz, e a Fila segue com o Fracttal
        return None, "a senha da Gerencial do .env não abriu o mpas.json"


def _ctx_pendentes(cfg, args) -> dict | None:
    """As tarefas pendentes de UMA célula do Plano (Levi, 12/10/2026: "Na versão antiga ao clicar em cima do % do que
    tem pendente aparecia as tarefas pendentes"): a mesma leitura, os mesmos filtros de cima (a cópia guardada da tela)
    e os mesmos recortes da matriz. `pu` = a usina; `pc` = a coluna (sigla, CORR ou mês) ou "*" (a coluna Pendentes).
    Coluna que a matriz não tem = 404. None = o arquivo não está legível."""
    _leitura, d, versao = _gestao_lida(cfg)
    if d is None:
        return None
    meses = G.meses(G.hoje())
    o = G.opcoes(args, meses)
    tarefas, _local = _do_plano(d, versao, G.filtros(args), o)
    col = str(args.get("pc") or "")[:12]
    if col != "*" and col not in G.colunas(o, meses):
        abort(404)
    p = G.pendentes(tarefas, o, meses, str(args.get("pu") or "")[:200], col)
    rot = "Geral" if col == "*" else G.rot_col(col)
    return {"p": p, "rot_col": rot, "data_curta": G.data_curta}


def _ctx_arvore(cfg, args) -> dict | None:
    """A tabela de UM tipo da árvore Cliente ▸ Usina ▸ Tipo (04/11/2026), pedida pelo fetch da tela: `arv` = "todas" (a
    árvore principal) ou "nf" (a das não finalizadas no período); `ac`, `au` e `at` = o cliente, a usina e o tipo; mais
    os filtros de cima. A mesma cópia guardada da tela (nada de revarrer as 32 mil tarefas). Árvore ou nó que não
    existe = 404; None = o arquivo não está legível."""
    arv = args.get("arv")
    if arv not in ("todas", "nf"):
        abort(404)
    _leitura, d, versao = _gestao_lida(cfg)
    if d is None:
        return None
    a = _aba(d, versao, G.filtros(args))
    no = [str(args.get(k) or "")[:200] for k in ("ac", "au", "at")]
    linhas = G.tarefas_do_no(a["nf"] if arv == "nf" else a["arr"], *no, _dias_alerta(d))
    if linhas is None:
        abort(404)
    return {"linhas": linhas, "arv": arv, "cliente": no[0], "usina": no[1], "tipo": no[2]}


def _parte_atrasadas(linhas: list, ini: int) -> dict:
    """Uma parte do Só atrasadas: sem filtro são ~2,2 mil linhas, e a página leva só a primeira (100); o resto vem pela
    rota `ap`, da mesma cópia."""
    fim = ini + G.PAGINA_ATRASADAS
    return {"linhas": linhas[ini:fim], "proximo": min(fim, len(linhas)), "restam": max(0, len(linhas) - fim),
            "total": len(linhas)}


def _ctx_atrasadas(cfg, args) -> dict | None:
    """As partes seguintes do Só atrasadas (`ap` = de onde seguir), com os filtros de cima. Sem o Só atrasadas, 404;
    None = o arquivo não está legível."""
    f = G.filtros(args)
    if not f.atr:
        abort(404)
    try:
        ini = max(0, int(str(args.get("ap") or "0")[:9]))
    except ValueError:
        abort(404)
    _leitura, d, versao = _gestao_lida(cfg)
    if d is None:
        return None
    return _parte_atrasadas(_aba(d, versao, f)["so_atrasadas"] or [], ini)


def _confiab(args):
    """A Confiabilidade por ativo e o Tempo médio de reparo por Equipe Cluster (parte C, 04/11/2026), com a conta da
    Engenharia (`gestao_confiab`): a página da Gestão não espera por ela, o bloco pede quando abre. cf=conf | mttr |
    usina (cc e cu: a tabela de uma usina) | ativo (ca: as OS de um ativo, só quando ele abre; uma usina grande tinha
    1.090 OS no pedaço dela). Sem a leitura das OS de falha completa ou sem o cadastro, o pedaço diz por quê (200, sem
    número). cf, usina ou ativo que não existe = 404."""
    cf = args.get("cf")
    if cf not in ("conf", "mttr", "usina", "ativo"):
        abort(404)
    try:
        c, aviso = GC.copia()
    except Exception as e:      # noqa: BLE001 — a conta da Engenharia falhou: o bloco diz, e a Gestão segue
        log.warning("gestão PCM: a confiabilidade não veio (%s: %s)", type(e).__name__, str(e)[:160])
        return render_template("pcm/_gestao_confiab.html", cf=cf, falhou=True), 503
    if c is None:
        return render_template("pcm/_gestao_confiab.html", cf=cf, incompleta=aviso)
    comum = {"horas": GC.horas, "pct": GC.pct, "inteiro": GC.inteiro, "classe_disp": GC.classe_disp,
             "classe_mttr": GC.classe_mttr, "quando": c["quando"]}
    if cf == "usina":
        t = GC.tabela_da_usina(c, str(args.get("cc") or "")[:200], str(args.get("cu") or "")[:200])
        if t is None:
            abort(404)
        return render_template("pcm/_gestao_confiab_usina.html", t=t, **comum)
    if cf == "ativo":
        oss = GC.os_do_ativo(c, str(args.get("ca") or "")[:120])
        if oss is None:
            abort(404)
        return render_template("pcm/_gestao_confiab_ativo.html", oss=oss, **comum)
    f = G.filtros(args)
    if cf == "conf":
        return render_template("pcm/_gestao_confiab.html", cf=cf, clientes=GC.arvore(c, f), **comum)
    return render_template("pcm/_gestao_confiab.html", cf=cf, clusters=GC.clusters(c, f), **comum)


# os parâmetros dos pedaços pedidos por fetch (a tabela de um tipo, o painel da célula, as partes do Só atrasadas e a
# confiabilidade): nunca vão escondidos nos formulários da página
_DOS_PEDACOS = ("pu", "pc", "arv", "ac", "au", "at", "ap", "cf", "cc", "cu", "ca")


def _ms(f, escolhas: dict) -> list[dict]:
    """As 7 listas de várias escolhas da barra (a ordem do painel): as opções em cascata, as marcadas e o rótulo do botão
    ("Todos", o valor escolhido ou "N selecionados", como o `gpMsLabel` do painel, concordando com a lista)."""
    out = []
    for nome, _campo, rot, vazio in G.LISTAS:
        ops, sel = escolhas.get(nome) or [], getattr(f, nome)
        grafia = {v.lower(): v for v in ops}
        marcadas = [grafia.get(v.lower(), v) for v in sel]
        out.append({"nome": nome, "rot": rot, "vazio": vazio, "opcoes": ops, "marcadas": {v.lower() for v in sel},
                    "rotulo": vazio if not sel else (marcadas[0] if len(sel) == 1 else G.selecionados(len(sel), vazio)),
                    "titulo": ", ".join(marcadas)})
    return out


def _pode_ver(caminho: str) -> bool:
    """O link para outra tela só aparece para quem a abre (o portão do setor, Base → Acessos)."""
    try:
        a = ST.acesso()
        return a["tudo"] or ST.pode(caminho, a["telas"])
    except Exception:           # noqa: BLE001 — sem saber, mostra: o portão da outra tela decide
        return True


def _ctx_gestao(cfg, args) -> dict:
    leitura, d, versao = _gestao_lida(cfg)
    ctx = {"fonte_erro": leitura.erro, "fonte_velha": leitura.velha, "fonte_gerada": _quando((d or {}).get("geradoEm")),
           "dados": d is not None}
    if d is None:
        return ctx
    h = G.hoje()
    meses = G.meses(h)
    o = G.opcoes(args, meses)
    f = G.filtros(args)
    # as opções de cada lista com os OUTROS filtros aplicados (09/10/2026: "os filtros tem que se auto filtrar")
    rec = _recorte(d, versao, f)
    tarefas, local = _do_plano(d, versao, f, o)
    base = _guardado(("base", versao, G.chave(f), local, *meses), lambda: G.base(tarefas, meses))
    mp, ger_erro = _gerencial(cfg)
    # a Fila inteira (antes dos filtros do bloco): é dela que saem o par de números do topo e os KPIs. Sem a
    # Gerencial, é o lado do Fracttal, e o par mostra as atrasadas pela Data Programada (o painel só mostra o cadeado)
    # o atraso conta do meio-dia (regra do painel): a cópia guardada vale por meio dia, não pelo dia inteiro
    ver_ger, meio_dia = (mp or {}).get("geradoEm"), G.agora().hour >= 12
    fila = _guardado(("fila", versao, ver_ger, mp is not None, h, meio_dia, G.chave(f), local),
                     lambda: G.fila_universo(tarefas, mp, f, h))
    a = _aba(d, versao, f)
    pares = _pares(args)

    def url(**mud):
        q = {k: list(v) for k, v in pares.items()}
        for k, v in mud.items():
            if v is None:
                q.pop(k, None)
            else:
                q[k] = list(v) if isinstance(v, (list, tuple)) else [v]
        return "?" + urlencode(q, doseq=True) if q else "?"

    ctx.update(o=o, meses=meses, rot_mes=G.rot_mes, par=G.par_topo(base, meses, fila), tem_ger=mp is not None,
               ger_erro=ger_erro, url=url, primarios=G.PRIMARIOS, mais=G.MAIS, rot_tipo=G.ROT_TIPO,
               sub_siglas=[("prev", "Todas")] + [(s, s) for s in G.SIGLAS], dims=G.DIMS, valores=G.VALORES,
               val_rot=G.VAL_ROT, pendencias=G.PENDENCIAS, mes_ops=[("todos", "Todos")] + [(m, G.rot_mes(m)) for m in meses],
               em_prev=o.tipo == "prev" or o.tipo in G.SIGLAS, eh_demanda=G.eh_demanda(o.tipo), data_curta=G.data_curta,
               faixa_atraso=G.faixa_atraso, kpis=G.kpis_fila(fila), corte=d.get("corteData"),
               # os filtros de cima: as escolhas de cada lista, o que está escolhido, os números do alto, as duas
               # árvores (só as contagens; a tabela de um tipo vem pela rota arv/ac/au/at) e o Só atrasadas
               filtros=f, listas=G.LISTAS, pmodos=G.PMODOS, escolhas=rec.escolhas,
               escolhidos={n: [v.lower() for v in getattr(f, n)] for n, *_ in G.LISTAS}, tem_topo=f.ativos(),
               limpar={n: None for n in (*G.PARAMS_FILTRO, "q")}, numeros=a["numeros"],
               arvores=a["arvores"], so_atrasadas=a["so_atrasadas"], dias_alerta=_dias_alerta(d),
               atualizado=G.atualizado(d),
               # a tela (parte B, 04/11/2026): a dica das Finalizadas e as mensagens (as mesmas que a prova confere),
               # a barra de filtros (as listas, os escolhidos em etiquetas, o resto da URL escondido), a 1ª parte do Só
               # atrasadas e a linha de baixo dos blocos da confiabilidade
               dica_finalizadas=G.dica_finalizadas(a["numeros"]), msg_sem_tarefa=G.MSG_SEM_TAREFA,
               msg_so_nf=G.MSG_SO_NF, msg_sem_atrasada=G.MSG_SEM_ATRASADA, ms=_ms(f, rec.escolhas),
               fichas=G.fichas(f, rec.escolhas),
               ocultos=[(k, v) for k, vs in pares.items() for v in vs if k not in G.PARAMS_FILTRO and k not in _DOS_PEDACOS],
               ocultos_busca=[(k, v) for k, vs in pares.items() for v in vs if k != "q" and k not in _DOS_PEDACOS],
               atrasadas=_parte_atrasadas(a["so_atrasadas"], 0) if a["so_atrasadas"] is not None else None,
               pagina_atrasadas=G.PAGINA_ATRASADAS, inteiro=GC.inteiro,
               pode_exec=_pode_ver("/t/relatorios/pcm-executivo"), base_falhas=GC.BASE,
               nao_se_aplicam=GC.nao_se_aplicam(f))
    if o.modo == "plano":
        ctx.update(mx=G.plano(base, o, meses, G.crit_obs(mp) if mp is not None else None), rot_col=G.rot_col,
                   faixa=G.faixa, tom=G.tom)
    else:
        ctx.update(fila=G.fila_filtrada(fila, o))
    return ctx


# ── Quadro da semana (09/10/2026): o quadro da aba Semana do painel do PCM e a reprogramação (nexus/pcm/quadro.py) ────
def _quadro_semana(cfg, semana_pedida: str | None, rodada_pedida: str | None) -> dict:
    """A semana que o quadro mostra: a pedida (publicada no App ou rascunho do Nexus); sem pedir, a semana em curso do
    App. Devolve {sem, fonte_sem ("publicada" | "rascunho"), rodada, st, publicadas, rasc, leitura, dia}."""
    leitura = fonte.ler(cfg)
    dados = leitura.dados or {}
    publicadas = [s for s in dados.get("semanas") or [] if isinstance(s, dict) and s.get("week")]
    dia = Q.hoje()
    rasc = Q.rascunhos(cfg, dia)
    out = {"leitura": leitura, "publicadas": publicadas, "rasc": rasc, "sem": None, "fonte_sem": "", "rodada": None,
           "st": None, "dia": dia}
    st = Q.rodada_ok(cfg, rodada_pedida) if rodada_pedida else None
    if st is None and semana_pedida and not any(s["week"] == semana_pedida for s in publicadas):
        r = next((x for x in rasc if x["semana"] == semana_pedida), None)
        st = Q.rodada_ok(cfg, r["rodada"]) if r else None
    if st is None and not semana_pedida and not publicadas and rasc:
        st = Q.rodada_ok(cfg, rasc[-1]["rodada"])
    if st is not None:
        pasta = Q.pasta_da_rodada(cfg, st["id"])
        out.update(sem=Q.semana_do_rascunho(pasta / "saida" / "sombra.xlsx", st["semana"]), fonte_sem="rascunho",
                   rodada=st["id"], st=st)
        return out
    if semana_pedida:
        sem = next((s for s in publicadas if s["week"] == semana_pedida), None)
    else:
        ativa = dados.get("semana_ativa")
        sem = next((s for s in publicadas if s["week"] == ativa), None) or \
            (max(publicadas, key=lambda s: s["week"]) if publicadas else None)
    if sem is not None:
        out.update(sem=sem, fonte_sem="publicada")
    return out


def _destino_quadro(cfg, base) -> dict:
    w = base["sem"]["week"]
    return Q.destino(w, base["fonte_sem"], base["fonte_sem"] == "rascunho" or Q.nexus_gera(cfg, w), base["dia"])


def _num_semana(w: str) -> int:
    return HB.segunda(w).isocalendar()[1]


def _chips_quadro(base, extra: dict) -> list[dict]:
    """As semanas para escolher: as do arquivo do App e os rascunhos do Nexus que ainda não foram ao App. Os filtros
    vão junto (o gestor que entrou filtrado continua filtrado ao trocar de semana)."""
    dia, sel = base["dia"], base["sem"]
    chips = []
    for s in base["publicadas"]:
        seg = HB.segunda(s["week"])
        quando = " · em curso" if seg <= dia <= seg + timedelta(days=4) else (" · próxima" if seg > dia else "")
        chips.append({"w": s["week"], "o": 1, "rotulo": f"Semana {_num_semana(s['week'])}{quando}",
                      "href": "?" + urlencode(dict(extra, semana=s["week"])),
                      "atual": base["fonte_sem"] == "publicada" and sel is not None and sel["week"] == s["week"]})
    no_app = {s["week"] for s in base["publicadas"]}
    for r in base["rasc"]:
        if r["semana"] in no_app and r["publicada"] and r["rodada"] != base["rodada"]:
            continue
        chips.append({"w": r["semana"], "o": 0, "rotulo": f"Semana {_num_semana(r['semana'])} · rascunho do Nexus",
                      "href": "?" + urlencode(dict(extra, rodada=r["rodada"])), "atual": base["rodada"] == r["rodada"]})
    if base["rodada"] and not any(c["atual"] for c in chips):          # rodada de prova aberta pelo endereço
        w = base["sem"]["week"]
        chips.append({"w": w, "o": 0, "rotulo": f"Semana {_num_semana(w)} · rodada de prova", "atual": True,
                      "href": "?" + urlencode(dict(extra, rodada=base["rodada"]))})
    return sorted(chips, key=lambda c: (c["w"], -c["o"]), reverse=True)


def _gestor_da_sessao(sem) -> str:
    """O gestor de contrato que entrou (estrutura de O&M de 10/2026), como ele aparece na coluna Responsável da
    programação: o nome inteiro ou o primeiro e o último nome. Vazio se não casar com nenhum."""
    sup = session.get("supervisor_padrao") or {}
    if sup.get("papel") != "gestor" or not sup.get("nome"):
        return ""
    alvo = S._norm(sup["nome"]).split()
    for r in sorted({str(x.get("responsavel") or "").strip() for x in sem.get("rows") or []} - {""}):
        n = S._norm(r).split()
        if n == alvo or (len(alvo) >= 2 and len(n) >= 2 and n[0] == alvo[0] and n[-1] == alvo[-1]):
            return r
    return ""


def _tipo_do_fracttal(cfg, sem: dict, sem_esperar: bool = False) -> dict:
    """O "Zeladoria" das semanas geradas antes do motor corrigido (pelo nome da tarefa) volta ao tipo do Fracttal
    (`quadro.tipo_do_fracttal`), no Quadro e em Tarefas e OS. As tarefas da Gestão PCM só são lidas quando a semana tem
    zeladoria; fora do ar, a tela abre com o tipo da planilha.

    `sem_esperar` (a Minha equipe, revisão final de 30/11/2026): a página é a porta de entrada do responsável e não pode
    ficar 10 a 30 s parada. O `ler_gestao` espera o download dos 14,9 MB da Gestão PCM do GitHub quando a cópia está vazia
    (a cada deploy, e quem chega junto espera na mesma trava) ou vencida e mudada: até 30 s, o caso do Comando › Usinas
    preso 37 s em 16/11/2026. Com ele, vale a cópia que já está na memória (`ler_gestao_sem_esperar`, a mesma do `_radar`
    da página); sem cópia ainda, a semana fica com o tipo da planilha, como quando a Gestão PCM está fora do ar. O Quadro
    do PCM e Tarefas e OS seguem esperando, como sempre."""
    if not Q.tem_zeladoria(sem):
        return sem
    try:
        if sem_esperar:
            lei = fonte.ler_gestao_sem_esperar(cfg)
            if lei is None:
                return sem
        else:
            lei = fonte.ler_gestao(cfg)
        return Q.tipo_do_fracttal(sem, (lei.dados or {}).get("tarefas"))[0]
    except Exception:      # noqa: BLE001 — a Gestão PCM fora do ar não derruba a tela
        return sem


def _dias_sem_programacao(trab, semana: str, texto_obs: str) -> list[dict]:
    """Os cinco dias da semana para o bloco "Dias sem programação" do Gerar (20/12/2026): a data, o motivo da regra
    `@sem programação` que tira o dia e o feriado nacional da planilha de feriados (o motor já não programa nele: a tela
    o mostra travado). Semana que não se lê (texto solto no endereço): sem datas."""
    try:
        seg = date.fromisocalendar(int(semana[:4]), int(semana[-2:]), 1)
    except (ValueError, TypeError):
        seg = None
    datas = [seg + timedelta(days=i) for i in range(5)] if seg else []
    fer = I.feriados_nacionais(trab, datas) if datas else {}
    sem = O.dias_sem_programacao(texto_obs)
    # a folga de um responsável (21/12/2026): o dia fica marcado com os nomes; sem nome, vale para todos
    folgas = O.folgas_de_responsavel(texto_obs)
    return [{"d": d, "nome": O.NOMES_DIA[d], "data": datas[i].strftime("%d/%m") if datas else "",
             "feriado": fer.get(datas[i], "") if datas else "", "sem": d in sem or d in folgas,
             "quem": [f["nome"] for f in folgas.get(d, [])],
             "motivo": sem[d] if d in sem else (folgas[d][-1]["motivo"] if d in folgas else "")}
            for i, d in enumerate(O.DIAS)]


def _responsaveis_da_folga(cfg) -> list[dict]:
    """Os responsáveis que o "Para quem" do dia sem programação oferece (21/12/2026), com as usinas de cada um: a
    coluna que o motor lê como Responsável (`auxiliar.linhas`, o Gestor de Contrato do cadastro). Sem o cadastro
    nesta máquina, lista vazia: a tela só oferece "Todos os responsáveis"."""
    from . import auxiliar as A
    try:
        ls = A.linhas(A.servico(cfg))
    except Exception:      # noqa: BLE001 — sem o cadastro a tela segue, só sem a lista de nomes
        return []
    conta: dict[str, int] = {}
    for r in ls:
        nome = " ".join(str(r.get("Gestor de Contrato") or "").split())
        if nome:
            conta[nome] = conta.get(nome, 0) + 1
    return [{"nome": n, "usinas": q} for n, q in sorted(conta.items(), key=lambda x: O.norm_resp(x[0]))]


def _ver_do_quadro(args, chave: str = "quadro_ver") -> str:
    """A visão do Quadro: "semana" (a de sempre) ou "cluster" (01/01/2027, `quadro_cluster.py`). A escolha fica na sessão:
    os filtros, a troca de semana e a volta do Gravar continuam nela sem levar o parâmetro em cada endereço. Cada tela tem
    a sua `chave`: o Quadro do PCM, o do cliente e a Minha equipe."""
    ver = str(args.get("ver") or "")
    if ver in ("semana", "cluster") and session.get(chave, "semana") != ver:
        session[chave] = ver
    return session.get(chave) or "semana"


def _potencias(nomes_da_semana) -> dict[str, float]:
    """{nome da usina na semana: MWp} do Registro mestre (a real; sem ela, a contratual). Sem o cadastro, vazio: a tela sai
    sem a potência."""
    from ..campo import responsaveis as campo_resp
    from ..campo import visao
    try:
        b = visao._Base()
        nomes = campo_resp.Nomes(b)
        out = {}
        for n in nomes_da_semana:
            u = b.por_id.get(nomes.usina(n, fracttal=n)[0]) or {}
            v = Q._num(str(u.get("potencia_real") or "").replace(",", ".")) or \
                Q._num(str(u.get("potencia_contratual") or "").replace(",", "."))
            if v > 0:
                out[n] = round(v, 2)
        return out
    except Exception:      # noqa: BLE001 — a potência é informação a mais: nunca derruba o Quadro
        log.warning("quadro por cluster: o cadastro não abriu", exc_info=True)
        return {}


def _gravadas_depois(cfg, base, destino: str | None) -> list[str]:
    """As linhas gravadas pelo Quadro DEPOIS de esta semana ser gerada, da mais velha para a mais nova: ainda não viraram
    programação, e a visão Por cluster mostra a tarefa já no lugar novo."""
    quando = (base["st"] or {}).get("inicio") if base["fonte_sem"] == "rascunho" else base["sem"].get("geradaEm")
    try:
        ref = datetime.fromisoformat(str(quando or "").replace("Z", "+00:00"))
        return [l for g in reversed(Q.gravadas(cfg, base["sem"]["week"], 400)) if g.get("destino") == destino
                and datetime.fromisoformat(g["quando"]) > ref for l in g.get("linhas") or []]
    except (ValueError, TypeError, KeyError):
        return []


def _ctx_cluster(cfg, base, sem: dict, filtros: dict, fama: dict, sem_prog: dict, folgas: dict, destino: str | None) -> dict:
    """A semana da visão Por cluster (`quadro_cluster.montar`) com o que só a tela lê: os feriados, a potência de cada
    usina, a ordem e as reprogramações já gravadas."""
    trab, seg = geracao.pasta_trabalho(cfg), HB.segunda(sem["week"])
    datas = [seg + timedelta(days=i) for i in range(5)]
    try:
        fer = I.feriados_nacionais(trab, datas)
        ordem = I.ordem(trab, sem["week"])
    except Exception:      # noqa: BLE001 — sem os insumos nesta máquina a semana aparece do mesmo jeito
        log.warning("quadro por cluster: os insumos não abriram", exc_info=True)
        fer, ordem = {}, {}
    usinas = {str(r.get("usina") or "") for k in ("rows", "pendentes") for r in sem.get(k) or []}
    return QC.montar(sem, filtros, sem_prog=sem_prog, folgas=folgas, ordem=ordem, hoje=base["dia"],
                     feriados={Q.DIAS[i]: fer[d] for i, d in enumerate(datas) if fer.get(d)}, potencia=_potencias(usinas),
                     linhas=_gravadas_depois(cfg, base, destino), fama=Q.filtrar(fama.get("linhas") or [], filtros))


def _ctx_quadro(cfg, args, erro: str | None = None, recorte: Callable[[dict], dict] | None = None,
                ver: str | None = None) -> dict | None:
    """O contexto do Quadro da semana. `recorte(sem) -> sem` (30/11/2026, a Minha equipe da Visão do responsável; Levi:
    "Kanban da programação semanal do quadro da semana do PCM [...] só as usinas dele"): a semana passa por ele antes de
    qualquer conta, e os filtros do Quadro (equipe, busca...) valem por cima. Com ele, o filtro do gestor que entrou não
    entra (a Minha equipe já é de um responsável) e as OS da FAMA ficam fora: o cartão da FAMA não traz a usina do
    cadastro até aqui, e sem ela apareceriam as OS das usinas de outros. Sem `recorte`, nada muda."""
    pedida = (args.get("semana") or "").strip() or None
    base = _quadro_semana(cfg, pedida, (args.get("rodada") or "").strip() or None)
    ctx = _contexto_fonte(base["leitura"])
    sem = base["sem"]
    if sem is None:
        if pedida and base["leitura"].dados is not None:
            return None
        return dict(ctx, sem=None, chips=[], erro=erro, ok=None)
    # com o recorte (a Minha equipe), o tipo do Fracttal sai da cópia da Gestão PCM na memória, sem esperar o GitHub
    sem = _tipo_do_fracttal(cfg, sem, sem_esperar=recorte is not None)
    if recorte is not None:
        sem = recorte(sem)
    # vários valores por filtro (27/10/2026): `equipe=A&equipe=B`, ou "A|B" vindo de um link, viram "A|B" (`Q.varios`)
    def _valores(k):
        lista = args.getlist(k) if hasattr(args, "getlist") else [args.get(k)]
        if k == "q":
            return str(lista[0] if lista else "").strip()[:160]
        return Q.SEP.join(sorted({x for v in lista for x in Q.varios(v)}))[:400]
    filtros = {k: _valores(k) for k in Q.FILTROS}
    filtro_gestor = False
    if recorte is None and not pedida and not any(filtros.values()) and not args.get("rodada"):
        g = _gestor_da_sessao(sem)
        if g:
            filtros["resp"], filtro_gestor = g, True
    todos = args.get("todos") == "1"
    # as OS da FAMA da semana (11/11/2026, fase 1: só aparecem; `fama_quadro.py`): os cartões só de leitura depois das
    # tarefas, os avisos e a etiqueta de repetição nas preventivas do Fracttal das usinas com preventiva da FAMA na semana.
    # Pela cópia em memória: este pedido nunca lê o banco (a renovação vai por trás)
    # Desde 13/11/2026 a FAMA está no programador: a semana que já traz as linhas dela (o rascunho da rodada) dá o plano e
    # as perde como tarefas; sem elas, o plano é o da rodada que publicou a semana (`fama_quadro.plano_publicado`)
    sem, plano_fama = FQ.separar_da_semana(sem)
    fama = FQ.para_o_quadro(cfg, sem, base["dia"], plano=plano_fama) if recorte is None else FQ._vazio()
    from . import supervisores
    supervisores.aplicar(fama, supervisores.mapa())   # o supervisor das linhas da FAMA pelo cadastro, como o das outras
    sem = FQ.marcar_repeticao(sem, fama)
    # os dias sem programação das observações da semana (20/12/2026): a coluna aparece, vazia, com o motivo
    try:
        _obs_sem = I.observacoes(geracao.pasta_trabalho(cfg), sem["week"])
        sem_prog, folgas = O.dias_sem_programacao(_obs_sem), O.folgas_de_responsavel(_obs_sem)
    except Exception:      # noqa: BLE001 — sem ler as observações a coluna só não diz o motivo
        log.warning("quadro: observações da semana não abriram", exc_info=True)
        sem_prog, folgas = {}, {}
    q = Q.montar(sem, base["publicadas"], filtros, todos=todos, mostrar_pendentes=True if args.get("pend") == "1" else None,
                 outras_opcoes=fama["linhas"], sem_prog=sem_prog, folgas=folgas)
    FQ.no_quadro(q, sem, fama, filtros, todos=todos)
    mot = _motivos_no_quadro(cfg, q)
    dest = _destino_quadro(cfg, base)
    # a Minha equipe (`recorte`) diz a visão dela; sem dizer, é a da semana
    ver = ver or (_ver_do_quadro(args) if recorte is None else "semana")
    cluster = _ctx_cluster(cfg, base, sem, filtros, fama, sem_prog, folgas, dest["id"]) if ver == "cluster" else None
    pode = pode_programar()
    extra = {k: v for k, v in filtros.items() if v}
    sel_qs = dict(extra, **({"rodada": base["rodada"]} if base["rodada"] else {"semana": sem["week"]}))
    feito = args.get("feito") or ""
    n = int(args.get("n")) if str(args.get("n") or "").isdigit() else 0
    commit = args.get("commit") if re.fullmatch(r"[0-9a-f]{4,40}", str(args.get("commit") or "")) else ""
    ok = None
    if feito == "salvo":
        o = int(args.get("o")) if str(args.get("o") or "").isdigit() else 0
        da_ordem = f"a ordem de {o} {'turno' if o == 1 else 'turnos'}" if o else ""
        ok = ((f"{n} {'linha gravada' if n == 1 else 'linhas gravadas'} nas observações da {sem['week']}"
               + (f", com {da_ordem}" if o else "") + ". Valem" if n or not o else f"Gravada {da_ordem} da {sem['week']}. Vale")
              + " na próxima geração da semana: gere de novo em Gerar a semana.")
    elif feito == "aplicado":
        ok = (f"{n} {'linha gravada' if n == 1 else 'linhas gravadas'} nos ajustes da semana em curso"
              f"{f' (commit {commit})' if commit else ''}. O robô do PCM aplica na rodada seguinte (até 15 minutos); "
              f"o quadro muda quando ele regravar a programação.")
    if base["fonte_sem"] == "rascunho":
        st = base["st"] or {}
        quando = str(st.get("fim") or st.get("inicio") or "")
        origem_txt = (f"rascunho do Nexus, gerado em {quando[8:10]}/{quando[5:7]} às {quando[11:16]}"
                      + (", publicado no App" if st.get("publicacao") else ", ainda não publicado")
                      + (" (rodada de prova)" if len(base["rodada"]) > 24 else ""))
    else:
        g = _quando(sem.get("geradaEm"))
        origem_txt = "publicada no App" + (f", gerada em {g}" if g else "")
    dados = {"semana": sem["week"], "rodada": base["rodada"] or "", "destino": dest["id"], "pode": pode,
             "dias": [[d, Q.NOMES_DIA[d]] for d in Q.DIAS_REPROGRAMAR], "turnos": list(Q.TURNOS),
             # na visão Por cluster os itens da janela vêm um a um, por `/quadro/os`
             "itens": q["itens"] if cluster is None else [], "oss": q["oss"] if cluster is None else {},
             "feito": feito in ("salvo", "aplicado"),
             # os motivos (16/10/2026): o cadastro para a janela e quem marca (PCM, Responsáveis UFV, administrador)
             "motivos": mot["lista"], "pode_marcar": pode_marcar() and not mot["erro"],
             "url_os": na_raiz("/t/pcm/quadro/os?") + urlencode({k: v for k, v in sel_qs.items() if k in ("semana", "rodada")}),
             "url_motivo": na_raiz("/t/pcm/quadro/motivo"), "url_nota": na_raiz("/os/_nexus/pcm/nota")}
    # para onde vai a reprogramação desta semana, dito com o nome do lugar (Levi, 09/10/2026, sobre a frase anterior,
    # "vira linha de observação, que só o PCM grava, e vale onde a fila diz": "Onde o PCM tem essa informação?")
    ctx["fonte_frase"] = {
        "atual": "Reprogramar não muda o quadro na hora: o PCM grava a fila nos ajustes da semana em curso (o "
                 "Observacoes_Semana_Atual.txt do repositório do PCM) e o robô do PCM aplica na rodada seguinte. O arquivo "
                 "inteiro fica em \"Reprogramações da semana em curso\", no fim da página, para editar e tirar linhas.",
        "nexus": "Reprogramar não muda o quadro na hora: o PCM grava a fila nas observações desta semana no Nexus (Gerar "
                 "a semana, Observações), que valem na próxima geração. O que já foi gravado fica em \"Já gravadas para esta "
                 "semana\", no fim da página.",
        "copiar": "Esta semana foi gerada no PC do PCM: a fila de reprogramação é para copiar e colar no painel do PCM.",
    }.get(dest["id"], "A semana já acabou: aqui é só para consulta.")
    ctx["ok_link"] = f"/t/pcm/gerar?semana={sem['week']}" if feito == "salvo" else ""
    # as etiquetas dos filtros aplicados (16/11/2026, o modelo A do Histórico de OS): uma por campo do painel, com o × que
    # é o endereço de agora sem aquele campo (tira só ele e aplica na hora); a busca não vira etiqueta (ela está à vista).
    # O caminho do Quadro, e não "?..." relativo: a página de erro do Reprogramar é servida em /t/pcm/quadro/reprogramar
    etiquetas = []
    for campo, rot, _todos, plural in Q.CAMPOS_PAINEL:
        vs = sorted(Q.varios(filtros.get(campo)), key=lambda v: v.lower())
        if vs:
            etiquetas.append({"campo": campo, "rot": rot, "texto": vs[0] if len(vs) == 1 else f"{len(vs)} {plural}",
                              "todos": ", ".join(vs),
                              "href": "/t/pcm/quadro?" + urlencode({k: v for k, v in sel_qs.items() if k != campo})})
    # as OS retiradas na criação da semana também no Quadro (18/12/2026, Levi: "essas mesmas OS aí, para o cara poder
    # analisar"); na Minha equipe (`recorte`) não: ela mostra só as usinas do responsável, e a lista é da semana toda
    retiradas = _retiradas(cfg, sem, esperar=False) if recorte is None else {"itens": [], "nao_lidas": []}
    st_ordem = (base["st"] or {}) if cluster is not None else {}
    return dict(ctx, sem=sem, q=q, ver=ver, cluster=cluster, ordem_erro=st_ordem.get("ordem_erro"),
                ordem_fora=(st_ordem.get("ordem") or {}).get("nao_deu") or [],
                url_ver={v: "/t/pcm/quadro?" + urlencode(dict(sel_qs, ver=v)) for v in ("semana", "cluster")},
                filtros=filtros, filtro_gestor=filtro_gestor, destino=dest, pode=pode,
                campos_painel=Q.CAMPOS_PAINEL, etiquetas=etiquetas, retiradas=retiradas,
                rodada=base["rodada"], chips=_chips_quadro(base, extra), origem_txt=origem_txt, dados=dados,
                tem_filtro=any(filtros.values()),
                url_limpar="/t/pcm/quadro?" + urlencode({k: v for k, v in sel_qs.items() if k in ("semana", "rodada")}),
                url_todos="?" + urlencode(dict(sel_qs, todos="1")),
                url_pendentes="?" + urlencode(dict(sel_qs, pend="1", **({"todos": "1"} if todos else {}))) + "#pendentes",
                abrir_pendentes=args.get("pend") == "1" or (any(filtros.values()) and q["pend_sel"] <= 80),
                dias_rp=[(d, Q.NOMES_DIA[d]) for d in Q.DIAS_REPROGRAMAR], turnos=Q.TURNOS,
                gravadas=Q.gravadas(cfg, sem["week"]), ok=ok, erro=erro, motivos_erro=mot["erro"],
                # o bloco das reprogramações da semana em curso (19/10/2026): só na semana em curso, carregado depois
                rp_url=na_raiz("/t/pcm/quadro/reprogramacoes?parte=1") if dest["id"] == "atual" else "", rp=None,
                rp_ok=_ok_reprogramacoes(args) if dest["id"] == "atual" else None)


def _ctx_reprogramar(cfg, semana: str, linhas: list, problemas: list, itens_json: str, erro: str | None = None,
                    volta_equipe: str = "", volta: dict | None = None, de_tarefas: bool = False) -> dict:
    atual = Q.ler_atual(cfg)
    novo, res = ("", {"saem": [], "saem_outra_semana": []})
    if not atual["erro"] and linhas:
        novo, res = Q.novo_texto_atual(atual["texto"], semana, linhas)
    # vindo da Minha equipe (revisão final de 30/11/2026): a confirmação leva adiante a equipe e a busca dela (`f_*`), para
    # o "aplicado" voltar à mesma página, e o Voltar leva à Minha equipe, não ao Quadro do PCM. Sem ela, como sempre
    volta = dict(volta or {"semana": semana})
    filtros_volta = {k: volta[k] for k in _FILTROS_DA_EQUIPE if volta.get(k)} if volta_equipe else {}
    return {"semana": semana, "linhas": linhas, "problemas": problemas, "itens_json": itens_json, "atual": atual,
            "novo": novo, "res": res, "erro": erro, "volta_equipe": volta_equipe, "filtros_volta": filtros_volta,
            "url_volta": _url_da_equipe(volta_equipe, volta) if volta_equipe else "", "de_tarefas": de_tarefas}


def _retiradas(cfg, sem: dict, esperar: bool = True) -> dict:
    """As OS retiradas na criação da semana (`retiradas.da_semana`): as observações da semana no Nexus e as tarefas do
    Fracttal da Gestão PCM (fora do ar: a lista sai sem usina e sem as abertas, e todas podem voltar). A tela não espera
    o download da Gestão PCM (`esperar=False`, a cópia da memória: até 30 s depois de um reinício); o Gravar espera."""
    texto = I.observacoes(geracao.pasta_trabalho(cfg), sem["week"])
    tarefas = None
    try:
        lei = fonte.ler_gestao(cfg) if esperar else fonte.ler_gestao_sem_esperar(cfg)
        tarefas = ((lei.dados if lei is not None else None) or {}).get("tarefas")
    except Exception:      # noqa: BLE001 — a Gestão PCM fora do ar não derruba a lista
        log.warning("retiradas: Gestão PCM fora do ar", exc_info=True)
    return RT.da_semana(texto, sem, tarefas)


# ── as reprogramações da semana em curso (19/10/2026, `quadro_reprogramacoes`) ─────────────────────────────────────
def _semana_em_curso(cfg):
    """(semana, leitura): a semana publicada no App que está em curso hoje, de segunda a sexta dela (a mesma regra do
    `Q.destino`), a única que o arquivo de ajustes alcança; None fora disso (fim de semana, semana não publicada)."""
    leitura = fonte.ler(cfg)
    dia = Q.hoje()
    for s in (leitura.dados or {}).get("semanas") or []:
        if not isinstance(s, dict) or not s.get("week"):
            continue
        try:
            seg = HB.segunda(s["week"])
        except (TypeError, ValueError):
            continue
        if seg <= dia <= seg + timedelta(days=4):
            return s, leitura
    return None, leitura


def _linhas_do_form(f) -> list[tuple[str, bool]]:
    """[(texto, tirada)] na ordem da tela: os campos l0, l1... (as novas vêm em seguida) e a marca x<i> de tirar. A
    linha nova deixada em branco não conta."""
    n = min(int(f.get("n")) if str(f.get("n") or "").isdigit() else 0, Q.LINHAS_MAX + 100)
    out = []
    for i in range(n):
        t = f.get(f"l{i}")
        if t is not None and str(t).strip():
            out.append((str(t).strip()[:1000], f.get(f"x{i}") == "1"))
    return out


def _ctx_reprogramacoes(cfg, tela=None, sha=None, erro=None, tentativa=None) -> dict:
    """O bloco das reprogramações. `tela` = as linhas como a pessoa mandou (a gravação barrada volta com o que ela
    escreveu e o problema de cada uma); sem ela, as do arquivo agora. `tentativa` = o que ela tinha deixado quando o
    arquivo mudou no meio (para copiar)."""
    sem, _ = _semana_em_curso(cfg)
    atual = Q.ler_atual(cfg)
    if tela is None:
        tela = [(l, False) for l in Q.linhas_do_atual(atual["texto"])]
    ficam = [k for k, (t, x) in enumerate(tela) if not x]
    probs = Q.problemas_das_linhas([tela[k][0] for k in ficam])
    linhas = [{"i": k, "texto": t, "tirada": x, "desc": Q.descrever(t, sem),
               "problema": probs.get(ficam.index(k)) if k in ficam else None}
              for k, (t, x) in enumerate(tela)]
    w = sem["week"] if sem else ""
    return {"sem": sem, "semana": w, "num": _num_semana(w) if w else None, "atual": atual, "linhas": linhas,
            "sha": atual["sha"] if sha is None else sha, "pode_programar": pode_programar(),
            "pode": pode_programar() and sem is not None and not atual["erro"], "erro": erro, "tentativa": tentativa,
            "lido": datetime.now(_BRT).strftime("%H:%M"), "linha_max": Q.LINHA_MAX,
            "gravadas": [g for g in Q.gravadas(cfg, w) if g.get("destino") == "atual"] if w else []}


def _quadro_com_reprogramacoes(cfg, semana, status: int, rp: dict):
    """A gravação barrada volta ao Quadro com o bloco já aberto, com o que a pessoa escreveu e o porquê."""
    ctx = _ctx_quadro(cfg, {"semana": semana} if semana else {}) or _ctx_quadro(cfg, {})
    ctx["rp"] = rp
    return render_template("pcm/quadro.html", **ctx), status


def _ok_reprogramacoes(args) -> str | None:
    rp = args.get("rp") or ""
    if rp == "igual":
        return "Nada mudou: o arquivo da semana em curso já estava assim."
    if rp != "gravado":
        return None
    commit = args.get("commit") if re.fullmatch(r"[0-9a-f]{4,40}", str(args.get("commit") or "")) else ""
    ent = int(args.get("entram")) if str(args.get("entram") or "").isdigit() else 0
    sai = int(args.get("saem")) if str(args.get("saem") or "").isdigit() else 0
    return (f"Arquivo da semana em curso gravado{f' (commit {commit})' if commit else ''}: {ent} "
            f"{'linha entrou ou mudou' if ent == 1 else 'linhas entraram ou mudaram'}, {sai} "
            f"{'saiu' if sai == 1 else 'saíram'}. O robô do PCM aplica na rodada seguinte (até 15 minutos).")


# ── os motivos das tarefas e o backoffice (16/10/2026, nexus/pcm/motivos.py) ──────────────────────────────────────
def _tarefa_da_semana(sem: dict, d: dict) -> dict | None:
    """A tarefa que a página apontou, tirada da SEMANA: a linha (agenda ou pendentes) com a mesma OS, a mesma tarefa e
    o mesmo código do ativo (a pendente do App ainda vem sem código). None se a semana não a tem."""
    os_s = M.os_de(d.get("os"))
    tarefa = str(d.get("tarefa") or "")
    cod = M.canon(d.get("codigo"))
    if not os_s.isdigit() or not tarefa:
        return None
    for r in (sem.get("rows") or []) + (sem.get("pendentes") or []):
        if M.os_de(r.get("os_id")) != os_s or str(r.get("tarefa") or "") != tarefa or M.canon(r.get("codigo")) != cod:
            continue
        d = Q.dia_de(r.get("dia"))
        data_prog = (HB.segunda(sem["week"]) + timedelta(days=Q.DIAS.index(d))).isoformat()             if d in Q.DIAS and sem.get("week") else ""
        return {"os": os_s, "codigo": str(r.get("codigo") or "").strip(), "tarefa": tarefa,
                "usina": str(r.get("usina") or "").strip(), "cliente": str(r.get("cliente") or "").strip(),
                "tipo": str(r.get("tipo") or "").strip(), "cluster": str(r.get("cluster") or "").strip(),
                "data_prog": data_prog}
    return None


def _motivos_do_app(cfg, ds: list[dict]) -> list[tuple[dict, int]]:
    """As justificativas do App já conferidas (assinatura e formato), num lote do gravador (`motivos_app.entregar`):
    uma leitura e uma gravação do livro para todas (`motivos.marcar_lote`). [(corpo, status)], na ordem."""
    saidas: list = [None] * len(ds)
    pedidos = []
    for i, d in enumerate(ds):
        try:
            linha = _tarefa_do_app(cfg, d)
            if linha is None:
                saidas[i] = {"ok": False, "erro": "a tarefa não está na programação nem aberta na Gestão PCM"}, 404
                continue
            est = M.ler(cfg)
            if est.get("erro"):
                saidas[i] = {"ok": False, "erro": f"não consegui ler os motivos no banco ({est['erro']})"}, 503
                continue
            atual = M.motivo_de(M.indice(M.vigentes(cfg, est)), linha["os"], linha["codigo"], linha["tarefa"])
        except Exception as ex:      # noqa: BLE001 — o defeito numa não segura as outras do lote
            M.log.exception("Motivos do App: a OS %s não foi conferida", d.get("os"))
            saidas[i] = {"ok": False, "erro": f"o Nexus não gravou ({type(ex).__name__}); o App tenta de novo"}, 503
            continue
        alvo = dict(linha, codigo="") if atual and not atual["codigo"] else linha
        pedidos.append((i, {"tarefa": alvo, "motivo_id": d["motivo"], "obs": "" if d["motivo"] is None else d["obs"],
                            "usuario": {"nome": d["tecnico_nome"]}, "semana": linha.get("semana") or "",
                            "origem": "app", "quem_hmac": d["tecnico_hmac"]}))
    gravou = False
    for (i, _p), r in zip(pedidos, M.marcar_lote(cfg, [p for _, p in pedidos]) if pedidos else []):
        if isinstance(r, M.BancoFora):          # passa: o App tenta de novo (o 400 ele descarta)
            saidas[i] = {"ok": False, "erro": str(r)}, 503
        elif isinstance(r, M.Recusada):
            saidas[i] = {"ok": False, "erro": str(r)}, 400
        elif isinstance(r, BaseException):      # a gravação falhou: nada mudou para esta; o App tenta de novo
            M.log.error("Motivos do App: a gravação falhou (%s: %s)", type(r).__name__, str(r)[:200])
            saidas[i] = {"ok": False, "erro": f"o Nexus não gravou ({type(r).__name__}); o App tenta de novo"}, 503
        else:
            gravou = gravou or r["gravou"]
            marca = r["marca"]
            # o reenvio da justificativa que o mesmo técnico já gravou hoje volta "gravou" (`repetida`): a resposta do
            # envio que gravou não chegou ao App, e só com "gravou" ele escreve a nota e a etiqueta no Fracttal. O
            # arquivo do robô vai em instantes, fora do pedido (`arquivo_em_dia` fica por compatibilidade: null)
            saidas[i] = {"ok": True, "gravou": r["gravou"] or r["repetida"],
                         "marca": _marca_curta(marca) if marca else None,
                         "arquivo": "em instantes" if r["gravou"] else "sem mudança", "arquivo_em_dia": None}, 200
    if gravou:
        _publicar_arquivo(cfg)
    return saidas


def _tarefa_do_app(cfg, d: dict) -> dict | None:
    """A tarefa que o App apontou: a linha da programação publicada (a semana ativa primeiro; agenda ou pendentes), pela
    OS, pelo nome e pelo código como o motor compara (sem acento, caixa e espaço a mais); senão, a tarefa ABERTA da
    Gestão PCM com a OS e o nome (a OS avulsa do App), com o código que o App mandou. None se não existir."""
    os_s, t, cod = d["os"], M.norm(d["tarefa"]), M.canon(d.get("codigo"))
    dados = fonte.ler(cfg).dados or {}
    semanas = sorted((s for s in dados.get("semanas") or [] if isinstance(s, dict)),
                     key=lambda s: s.get("week") != dados.get("semana_ativa"))
    for s in semanas:
        for r in (s.get("rows") or []) + (s.get("pendentes") or []):
            if M.os_de(r.get("os_id")) == os_s and M.norm(r.get("tarefa")) == t and M.canon(r.get("codigo")) == cod:
                linha = _tarefa_da_semana(s, {"os": os_s, "tarefa": str(r.get("tarefa") or ""),
                                              "codigo": str(r.get("codigo") or "")})
                if linha:
                    return dict(linha, semana=str(s.get("week") or ""))
    g = _gestao_tarefas(cfg)
    ts = [x for x in (g or {}).get("por_os", {}).get(os_s, [])
          if M.norm(x.get("tarefa")) == t and not _finalizada(x.get("estado"))]
    if not ts:
        return None
    x = ts[0]
    return {"os": os_s, "codigo": str(d.get("codigo") or "").strip(), "tarefa": str(x.get("tarefa") or "").strip(),
            "usina": str(x.get("usina") or "").strip(), "cliente": str(x.get("cliente") or "").strip(),
            "tipo": str(x.get("tipo") or "").strip(), "cluster": str(x.get("cluster") or "").strip(), "data_prog": ""}


def tarefas_da_os(cfg, os_) -> list[dict]:
    """As tarefas ABERTAS de uma OS, para marcar o motivo pela OS (`codigo` vazio: vale em todos os ativos), uma por nome:
    as da programação publicada (a semana ativa primeiro; agenda ou pendentes) e, sem nenhuma lá, as da Gestão PCM. O
    caso (14/12/2026): a OS pausada pelo técnico em 12/12 não estava na semana do PCM, e o supervisor não tinha onde
    justificar (o Justificar das OS pausadas da Minha equipe). Tirada do servidor, nunca da página; [] se não há."""
    os_s = M.os_de(os_)
    if not os_s.isdigit():
        return []
    out: dict[str, dict] = {}
    dados = fonte.ler(cfg).dados or {}
    semanas = sorted((s for s in dados.get("semanas") or [] if isinstance(s, dict)),
                     key=lambda s: s.get("week") != dados.get("semana_ativa"))
    for s in semanas:
        for r in (s.get("rows") or []) + (s.get("pendentes") or []):
            t = str(r.get("tarefa") or "").strip()
            if M.os_de(r.get("os_id")) != os_s or not t or Q.estado(r) == "Finalizada" or M.norm(t) in out:
                continue
            linha = _tarefa_da_semana(s, {"os": os_s, "tarefa": str(r.get("tarefa") or ""),
                                          "codigo": str(r.get("codigo") or "")})
            if linha:
                out[M.norm(t)] = dict(linha, codigo="", semana=str(s.get("week") or ""))
        if out:
            return list(out.values())
    for x in (_gestao_tarefas(cfg) or {}).get("por_os", {}).get(os_s, []):
        t = str(x.get("tarefa") or "").strip()
        if not t or _finalizada(x.get("estado")) or M.norm(t) in out:
            continue
        out[M.norm(t)] = {"os": os_s, "codigo": "", "tarefa": t, "usina": str(x.get("usina") or "").strip(),
                          "cliente": str(x.get("cliente") or "").strip(), "tipo": str(x.get("tipo") or "").strip(),
                          "cluster": str(x.get("cluster") or "").strip(), "data_prog": "", "semana": ""}
    return list(out.values())


def justificar_os(cfg, os_, motivo_id, obs: str) -> dict:
    """O Justificar da OS pausada (Minha equipe, 14/12/2026): o motivo em todas as tarefas abertas da OS, pela OS, numa
    leitura e numa gravação do livro, e o arquivo do robô publicado. Quem chama confere o `pode_marcar()` e o
    `_de_outro_site()` antes. O aviso da tela: {"ok", "erro"}."""
    os_s = M.os_de(os_)
    if not str(motivo_id or "").strip():
        return {"ok": "", "erro": "Escolha o motivo."}
    tarefas = tarefas_da_os(cfg, os_s)
    if not tarefas:
        return {"ok": "", "erro": f"A OS {os_s} não tem tarefa aberta na programação nem na Gestão PCM: nada foi "
                                  "gravado."}
    rs = M.marcar_lote(cfg, [{"tarefa": {k: v for k, v in t.items() if k != "semana"}, "motivo_id": motivo_id,
                              "obs": str(obs or ""), "usuario": _usuario(), "semana": t["semana"], "origem": "quadro"}
                             for t in tarefas])
    erros = list(dict.fromkeys(str(r) for r in rs if isinstance(r, BaseException)))
    gravou = any(not isinstance(r, BaseException) and r["gravou"] for r in rs)
    arq = _publicar_arquivo(cfg) if gravou else {"ok": True, "texto": ""}
    ok = "" if erros and not gravou else (f"Motivo marcado na OS {os_s}." if gravou else "Nada mudou.")
    return {"ok": " ".join(x for x in (ok, arq["texto"] if arq["ok"] else "") if x),
            "erro": " ".join(erros + ([arq["texto"]] if not arq["ok"] else []))}


_GT: dict = {}


def _finalizada(estado) -> bool:
    return M.norm(estado) == "finalizada"


def _gestao_tarefas(cfg, esperar: bool = True) -> dict | None:
    """As tarefas da Gestão PCM (o gestao_pcm.json que o robô do PCM regrava) por OS e por (OS, nome): o painel tira a
    tarefa FINALIZADA (Levi, 16/10/2026: "Sai do painel sozinha") e marca pelo número da OS. None quando a Gestão PCM não
    abre: o painel mostra todas e diz. `esperar=False` (a Minha equipe, Levi, 01/12/2026): vale só a cópia que já está
    na memória (`ler_gestao_sem_esperar`), e sem ela ainda, None; a porta de entrada do responsável nunca espera o
    download dos 14,9 MB do GitHub (o caso do Comando › Usinas preso 37 s em 16/11/2026)."""
    try:
        lei = fonte.ler_gestao(cfg) if esperar else fonte.ler_gestao_sem_esperar(cfg)
        if lei is None:
            return None
        d = lei.dados or {}
    except Exception:      # noqa: BLE001 — fora do ar: o painel segue sem ela
        return None
    tarefas = d.get("tarefas")
    if not isinstance(tarefas, list):
        return None
    chave = (str(d.get("dataHash") or ""), len(tarefas), id(tarefas))   # a cópia da fonte é trocada inteira
    g = _GT.get("x")
    if g and g["chave"] == chave:
        return g
    por_os: dict[str, list[dict]] = {}
    por_tarefa: dict[tuple[str, str], list[str]] = {}
    for t in tarefas:
        if not isinstance(t, dict):
            continue
        o = M.os_de(t.get("os"))
        por_os.setdefault(o, []).append(t)
        por_tarefa.setdefault((o, M.norm(t.get("tarefa"))), []).append(str(t.get("estado") or ""))
    g = {"chave": chave, "por_os": por_os, "por_tarefa": por_tarefa}
    _GT["x"] = g
    return g


def _marca_curta(m: dict) -> dict:
    d = M._brt(m["desde"])
    return {"item": m["item_id"], "id": m["motivo_id"], "n": m["motivo"], "tira": m["tira"],
            "desde": d.strftime("%d/%m/%Y") if d else "", "quem": m.get("quem_motivo") or m["quem"], "obs": m["obs"],
            "geral": not m["codigo"], "app": m.get("origem_motivo", m.get("origem")) == "app"}


def _efeito(marca: dict | None, destino: str | None, tirou: bool = False) -> str:
    """O que a marca faz na programação, dito na hora (a janela e o aviso)."""
    if tirou or not marca:
        return "Sem motivo: a tarefa volta a ser programada na próxima geração da semana."
    if not marca["tira"]:
        return "A tarefa continua na programação; o motivo aparece no Quadro e no App de Campo."
    if destino == "atual":
        return ("Sai da programação: o robô do PCM tira a tarefa da semana em curso na próxima rodada (até 30 minutos) e "
                "não a inclui de novo enquanto o motivo valer.")
    if destino == "nexus":
        return "Sai da programação: a próxima geração desta semana não a programa (gere de novo em Gerar a semana)."
    return "Sai da programação a partir da próxima geração da semana."


def _publicar_arquivo(cfg, agora: bool = False) -> dict:
    """Manda o estado novo ao repositório do PCM (o robô lê de lá). Depois de uma marca, fora do pedido
    (`motivos.publicar_depois`, 16/10/2026: com o GitHub dentro do pedido, o Justificar do App passava de 20 s); o botão
    "Mandar o arquivo de novo" (`agora`) espera e diz o resultado. A marca já está no banco: falhar aqui não desfaz
    nada; a tela diz e o painel Fora da programação tem o botão de mandar de novo."""
    if not agora:
        M.publicar_depois(cfg)
        return {"ok": True, "texto": ""}
    try:
        r = M.publicar_arquivo(cfg)
    except Exception as ex:      # noqa: BLE001 — sem token, GitHub fora: a tela diz
        msg = str(ex) if isinstance(ex, (M.Recusada, PB.PublicacaoErro)) else f"o GitHub não respondeu ({type(ex).__name__})"
        return {"ok": False, "texto": f"Gravado no Nexus, mas o arquivo do robô do PCM não foi atualizado: {msg}. No "
                                      "painel Fora da programação há o botão para mandar de novo."}
    finally:
        M.esquecer_estado_no_repositorio()
    return {"ok": True, "texto": "" if r["igual"] else f"Arquivo do robô do PCM atualizado (commit {r['commit'][:7]})."}


def _motivos_no_quadro(cfg, q: dict) -> dict:
    """O motivo de cada tarefa do quadro (a janela da OS, o selo do cartão e da pendente) e o cadastro para marcar. O
    banco fora do ar não derruba o quadro: sai sem os motivos, com o aviso."""
    est = M.ler(cfg)
    try:
        idx = M.indice(M.vigentes(cfg, est))
    except Exception:      # noqa: BLE001
        idx = {}
    for it in q["itens"]:
        m = M.motivo_de(idx, it.get("os"), it.get("cod"), it.get("t"))
        if m:
            it["mp"] = _marca_curta(m)
    for k in [k for c in q["colunas"] for k in c["cartoes"]] + [p for g in q["pendentes"] for p in g["itens"]]:
        mp = q["itens"][k["i"]].get("mp")
        if mp:
            k["mp"], k["mpt"] = mp["n"], mp["tira"]
    return {"lista": [[m["id"], m["nome"], m["tira"]] for m in M.ativos(est)], "erro": est.get("erro") or ""}


def _num_arg(v) -> int | None:
    s = str(v or "").strip()
    return int(s) if s.isdigit() and int(s) > 0 else None


# os filtros do Fora da programação e do Histórico (Levi, 16/10/2026: "aumente a quantidade de filtros — Técnico, equipe,
# OS, Usina, Responsável"; definições aprovadas por ele, nas duas telas): Técnico = quem justificou (quem pôs o motivo);
# Equipe = a equipe da tarefa na programação e na Gestão PCM (o "cluster" dela, a mesma da usina no cadastro do Nexus:
# 14 de 14 em 16/10); OS = o número digitado; Usina = o nome; Responsável = o responsável da OS no Fracttal (a Gestão
# PCM; em 16/10, os gestores de contrato). Mais o Motivo de antes. As listas mostram só o que existe, e os filtros somam.
FILTROS_FORA = ("motivo", "tecnico", "equipe", "os", "usina", "responsavel")


def _campos_de_filtro(l: dict, g: dict | None) -> dict:
    """O que cada filtro olha numa linha (`tecnico` já posto por quem chama): a equipe, a usina e os responsáveis da OS no
    Fracttal (as tarefas da Gestão PCM com o mesmo número e nome: a mesma tarefa em vários ativos)."""
    n = M.norm(l["tarefa"])
    ts = [t for t in (g or {}).get("por_os", {}).get(l["os"], []) if M.norm(t.get("tarefa")) == n]
    equipe = (str(l.get("cluster") or "").strip()
              or next((str(t.get("cluster") or "").strip() for t in ts if str(t.get("cluster") or "").strip()), ""))
    return {"f_tecnico": l.get("tecnico") or "", "f_equipe": equipe, "f_usina": l.get("usina_nome") or "",
            "f_responsavel": sorted({" ".join(str(t.get("responsavel") or "").split()) for t in ts
                                     if str(t.get("responsavel") or "").strip()})}


def _filtrar(linhas: list[dict], args) -> tuple[list[dict], dict, dict]:
    """(as linhas que passam em todos os filtros, o que foi pedido, as opções de cada lista com a contagem)."""
    pedido = {k: " ".join(str(args.get(k) or "").split())[:80] for k in FILTROS_FORA}
    pedido["motivo"] = _num_arg(args.get("motivo"))
    pedido["os"] = re.sub(r"\D", "", pedido["os"])[:12]

    def passa(l):
        return ((not pedido["motivo"] or l["motivo_id"] == pedido["motivo"])
                and (not pedido["tecnico"] or l["f_tecnico"] == pedido["tecnico"])
                and (not pedido["equipe"] or l["f_equipe"] == pedido["equipe"])
                and (not pedido["usina"] or l["f_usina"] == pedido["usina"])
                and (not pedido["responsavel"] or pedido["responsavel"] in l["f_responsavel"])
                and (not pedido["os"] or l["os"] == pedido["os"]))

    def lista(chave):
        c = Counter(v for l in linhas for v in (l[chave] if isinstance(l[chave], list) else [l[chave]]) if v)
        return sorted(c.items(), key=lambda x: M.norm(x[0]))
    opcoes = {k: lista("f_" + k) for k in ("tecnico", "equipe", "usina", "responsavel")}
    return [l for l in linhas if passa(l)], pedido, opcoes


_NUM_OS = re.compile(r"(?<!\d)(\d{5,6})(?!\d)")      # o nº de uma OS no texto: "OS16290", "OS 16290", "16290"


def _nome_da_usina(nome) -> str:
    """'Thopen - Parelhas 1 - RN' -> 'Parelhas 1' (Levi, 16/10/2026: "Em usina só o nome da usina, sem o nome do cliente
    no início"): o meio do nome do Fracttal (cliente - usina - UF). Fora desse formato, como veio."""
    t = str(nome or "").strip()
    p = [x.strip() for x in re.split(r"\s+-\s*|\s*-\s+", t) if x.strip()]
    return " - ".join(p[1:-1]) if len(p) >= 3 else t


def _botao_os(n: str, g: dict | None) -> str:
    """O nº da OS como botão que abre o card da OS do OS Creator por cima da tela (Levi, 16/10/2026: "quando a pessoa
    clicar vai sobrepor na tela a mesma tela que aparece quando você clica na OS no histórico de OS do OS Creator Web").
    Com a OS na Gestão PCM vão o id do Fracttal e o status do card (como a Gestão PCM abre); sem ela, só o número."""
    ts = (g or {}).get("por_os", {}).get(n) or []
    wid = next((str(t.get("idWO")) for t in ts if t.get("idWO")), "")
    st = next((str(t.get("osStatus") or "") for t in ts if t.get("osStatus")), "")
    st = G.STATUS_DO_CARD.get(G.sem_acento(st).strip(), st)
    return (f'<button type="button" class="fp-os-n" data-os="{escape(n)}"'
            + (f' data-wid="{escape(wid)}"' if wid else "") + (f' data-status="{escape(st)}"' if st else "")
            + f' title="Abrir a OS {escape(n)}">{escape(n)}</button>')


def _com_os(texto, g: dict | None) -> Markup:
    """O texto (a observação) com cada número de 5 a 6 dígitos como botão da OS (`_botao_os`). O texto é escapado antes:
    só o número vira botão."""
    return Markup(_NUM_OS.sub(lambda x: _botao_os(x.group(1), g), str(escape(texto or ""))))


def _ultima_justificativa(hist: list[dict], motivo_id, desde: str = ""):
    """A hora (Brasília) da justificativa mais nova do motivo `motivo_id` desde `desde`, no histórico da tarefa."""
    hs = [M._brt(h["quando"]) for h in hist if h.get("motivo_id") == motivo_id and str(h.get("quando") or "") >= desde]
    hs = [h for h in hs if h]
    return max(hs) if hs else None


def _so_no_dia(tira: bool, ultima, dia_hoje) -> bool:
    """O motivo que NÃO tira da programação fica no painel só no dia em que foi justificado (20/10/2026, Levi: "Se o
    motivo não tira da programação deve ir para o painel só se o motivo for no mesmo dia que eu estou vendo, se já passou
    e a tarefa já voltou para programação deve ir apenas para histórico"). True = sai do painel."""
    return not tira and (ultima is None or ultima.date() != dia_hoje)


def linhas_fora(cfg, g: dict | None, est: dict | None = None) -> tuple[list[dict], int, int]:
    """(as linhas do painel Fora da programação, quantas saíram por estarem finalizadas no Fracttal, quantas marcas não
    abriram com a chave). Saiu do `_ctx_fora` em 01/12/2026 para a Minha equipe da Visão do responsável mostrar as
    mesmas linhas das usinas dele (Levi: "eu também quero que apareça as OS que estão fora da programação") sem chamar o
    `_ctx_fora` inteiro, que consome o aviso da sessão (`session.pop`). `g` é o `_gestao_tarefas` de quem chama (o painel
    espera a Gestão PCM; a Minha equipe, não). As linhas saem com os campos dos filtros (`_campos_de_filtro`)."""
    est = M.ler(cfg) if est is None else est
    vig = M.vigentes(cfg, est)
    ilegiveis = vig.pop("_ilegiveis", 0)
    hoje = Q.hoje()
    dia_hoje = M._agora().astimezone(_BRT).date()        # o mesmo relógio das marcas
    linhas, finalizadas = [], 0
    for m in vig.values():
        # a marca do PCM só aparece se tira; a do App, sempre (16/10/2026: as 10 justificativas "Prioridade" do técnico,
        # que não tira, estavam gravadas e não apareciam em lugar nenhum; Levi escolheu mostrá-las aqui)
        if not (m["tira"] or m["origem_motivo"] == "app"):
            continue
        estados = (g or {}).get("por_tarefa", {}).get((m["os"], M.norm(m["tarefa"])))
        if estados and all(_finalizada(e) for e in estados):
            finalizadas += 1
            continue
        d = M._brt(m["desde"])
        # a usina vem da linha marcada; sem ela (a pendente do App não traz), da Gestão PCM pela OS
        usina = m["usina"] or next((str(t.get("usina") or "") for t in (g or {}).get("por_os", {}).get(m["os"], [])), "")
        # quantas vezes a tarefa foi justificada (uma por dia e motivo), a do ativo e a da tarefa em todos os ativos da OS
        hist = [dict(h, quando_txt=M._brt(h["quando"]).strftime("%d/%m/%Y %H:%M") if M._brt(h["quando"]) else "",
                     do_app=h["origem"] == "app", obs_html=_com_os(h["obs"], g))
                for h in M.historico(cfg, est, {m["item_id"], M.item_id(m["os"], "", m["tarefa"])})]
        if _so_no_dia(m["tira"], _ultima_justificativa(hist, m["motivo_id"]) or d, dia_hoje):
            continue                                     # o que não tira e já passou do dia: só no Histórico
        linhas.append(dict(m, usina=usina, usina_nome=_nome_da_usina(usina), vezes=len(hist), historico=hist,
                           desde_txt=d.strftime("%d/%m/%Y %H:%M") if d else "", os_html=Markup(_botao_os(m["os"], g)),
                           obs_html=_com_os(m["obs"], g),
                           dias=max(0, (hoje - d.date()).days) if d else None, do_app=m["origem_motivo"] == "app",
                           quem_mostra=m["quem_motivo"] or m["quem"], tecnico=m["quem_motivo"] or m["quem"],
                           estado_fr=" · ".join(sorted({e for e in estados or [] if e})),
                           fora_da_gestao=g is not None and not estados))
    for l in linhas:
        l.update(_campos_de_filtro(l, g))
    return linhas, finalizadas, ilegiveis


def _ctx_fora(cfg, args) -> dict:
    """O painel Fora da programação: as tarefas com um motivo que tira da programação e TODA justificativa que veio do
    App, de qualquer motivo, menos as finalizadas no Fracttal; o filtro é só o Motivo (Levi, 16/10/2026). A justificativa
    é do App pelo motivo (`origem_motivo`): a observação editada pelo PCM não a tira daqui nem troca quem marcou. As
    linhas vêm de `linhas_fora` (a mesma conta da Minha equipe)."""
    est = M.ler(cfg)
    motivos = M.ativos(est)
    g = _gestao_tarefas(cfg)
    linhas, finalizadas, ilegiveis = linhas_fora(cfg, g, est)
    passam, pedido, opcoes_f = _filtrar(linhas, args)
    conta = Counter(l["motivo_id"] for l in linhas)
    sel = pedido["motivo"]
    def ordem(l):
        return l["desde"], int(l["os"]) if l["os"].isdigit() else 0, M.norm(l["tarefa"])
    mostradas = sorted(passam, key=ordem)
    # o filtro é na página (17/10/2026): todas as linhas vão, e as que não passam chegam escondidas
    passa_ids = {id(l) for l in passam}
    for l in linhas:
        l["_visivel"] = id(l) in passa_ids
    opcoes = [(m["id"], m["nome"], conta.get(m["id"], 0)) for m in motivos if conta.get(m["id"]) or m["id"] == sel]
    aviso = session.pop("pcm_motivos_aviso", None) or {}
    n_tira = sum(1 for l in mostradas if l["tira"])
    # os números do topo, no estilo da tela de PT (Levi, 17/10/2026: "Quero mesmo estilo de tabela em Fora da
    # programação"): o que está na tabela agora (com os filtros)
    dias = [l["dias"] for l in mostradas if l.get("dias") is not None]
    resumo = {"fora": n_tira, "so_app": len(mostradas) - n_tira, "mais_antiga": max(dias) if dias else None,
              "justificativas": sum(l.get("vezes") or 0 for l in mostradas), "finalizadas": finalizadas}
    return {"linhas": mostradas, "total": len(linhas), "motivos": motivos, "opcoes": opcoes, "sel": sel,
            "resumo": resumo, "lido": datetime.now(_BRT).strftime("%H:%M"), "todas_linhas": sorted(linhas, key=ordem),
            "pedido": pedido, "opcoes_f": opcoes_f, "algum_filtro": any(pedido.values()),
            "n_tira": n_tira,
            "finalizadas": finalizadas, "ilegiveis": ilegiveis, "erro_banco": est.get("erro") or "",
            "gestao_ok": g is not None, "pode": pode_marcar(), "pode_cadastro": pode_programar(),
            "repo": M.estado_no_repositorio(cfg, est),
            "ok": aviso.get("ok"), "erro": aviso.get("erro"), "nota_pedido": aviso.get("nota_pedido")}


# como o período acabou, no Histórico: o texto e o tom (o resolvido em verde, o que segue no painel em âmbar)
_SAIDA = {"tirado": ("Retornou à programação", "ok"), "finalizada": ("Finalizada no Fracttal", "ok"),
          "excluido": ("Motivo tirado do cadastro", "neutro"), "painel": ("Ainda no painel", "alerta"),
          # o motivo que não tira, de um dia que já passou: a tarefa seguiu programada e saiu do painel (20/10/2026)
          "seguiu": ("Seguiu na programação", "ok")}


def _ctx_historico(cfg, args) -> dict:
    """Fora da programação > Histórico (Levi, 16/10/2026: "mas salva um histórico de motivos no fora da programação >
    histórico"): cada período de motivo de cada tarefa (`motivos.episodios`), do mais novo ao mais antigo, com quando
    acabou e como (retornou à programação, trocou de motivo, foi finalizada no Fracttal ou segue no painel). O mesmo
    recorte do painel (o motivo que tira e a justificativa do App, pela origem de quem pôs o motivo; a marca do PCM que
    não tira nunca esteve lá) e o mesmo único filtro, o Motivo."""
    est = M.ler(cfg)
    g = _gestao_tarefas(cfg)
    hoje = Q.hoje()
    dia_hoje = M._agora().astimezone(_BRT).date()
    linhas = []
    for e in M.episodios(cfg, est):
        if not (e["tira"] or e["origem"] == "app"):
            continue
        d, a = M._brt(e["desde"]), M._brt(e["ate"]) if e["ate"] else None
        estados = (g or {}).get("por_tarefa", {}).get((e["os"], M.norm(e["tarefa"])))
        finalizada = bool(estados) and all(_finalizada(x) for x in estados)
        if e["saida"] == "troca":
            saida, tom = f"Trocou para {e['para']}", "neutro"
        else:
            aberto = "excluido" if e["excluido"] else "finalizada" if finalizada else "painel"
            if aberto == "painel" and not e["saida"]:
                hist = M.historico(cfg, est, {e["item_id"], M.item_id(e["os"], "", e["tarefa"])})
                if _so_no_dia(e["tira"], _ultima_justificativa(hist, e["motivo_id"], e["desde"]) or d, dia_hoje):
                    aberto = "seguiu"
            saida, tom = _SAIDA[e["saida"] or aberto]
        usina = e["usina"] or next((str(t.get("usina") or "") for t in (g or {}).get("por_os", {}).get(e["os"], [])), "")
        linhas.append(dict(e, usina=usina, usina_nome=_nome_da_usina(usina), os_html=Markup(_botao_os(e["os"], g)),
                           obs_html=_com_os(e["obs"], g), desde_txt=d.strftime("%d/%m/%Y %H:%M") if d else "",
                           ate_txt=a.strftime("%d/%m/%Y %H:%M") if a else "",
                           dias=max(0, ((a.date() if a else hoje) - d.date()).days) if d else None,
                           do_app=e["origem"] == "app", saida_txt=saida, saida_tom=tom,
                           saiu_pelo_app=e["origem_saida"] == "app", tecnico=e["quem"]))
    for l in linhas:
        l.update(_campos_de_filtro(l, g))
    passam, pedido, opcoes_f = _filtrar(linhas, args)
    passa_ids = {id(l) for l in passam}
    for l in linhas:
        l["_visivel"] = id(l) in passa_ids
    conta = Counter(l["motivo_id"] for l in linhas)
    nomes = {l["motivo_id"]: l["motivo"] for l in linhas}
    sel = pedido["motivo"]
    return {"linhas": passam, "todas_linhas": linhas, "total": len(linhas), "sel": sel, "pedido": pedido,
            "opcoes_f": opcoes_f,
            "algum_filtro": any(pedido.values()),
            "opcoes": sorted(((i, n, conta[i]) for i, n in nomes.items()), key=lambda o: M.norm(o[1])),
            "abertos": sum(1 for l in linhas if l["saida_tom"] == "alerta"), "erro_banco": est.get("erro") or "",
            "gestao_ok": g is not None, "lido": datetime.now(_BRT).strftime("%H:%M")}


def _etiquetas_sugeridas(cfg, motivos) -> list[str]:
    """As etiquetas do Fracttal para sugerir no cadastro (19/10/2026): as que já estão nas OS (as tarefas do
    gestao_pcm.json, a mais usada primeiro; 44 nomes em 19/10) e as que os motivos já usam. O catálogo inteiro do
    Fracttal sai com o login de uma pessoa (a sessão do OS Creator de quem entrou pelo Fracttal), e não é lido aqui; o
    campo aceita qualquer nome (o App casa sem acento e sem caixa)."""
    conta = Counter()
    try:
        for t in (fonte.ler_gestao(cfg).dados or {}).get("tarefas") or []:
            for e in t.get("etiquetas") or []:
                if isinstance(e, str) and e.strip():
                    conta[" ".join(e.split())] += 1
    except Exception:            # noqa: BLE001 — sem o arquivo, o campo segue livre
        pass
    for m in motivos:
        if m.get("etiqueta"):
            conta[m["etiqueta"]] += 0
    return sorted(conta, key=lambda e: (-conta[e], M.norm(e)))[:200]


def _ctx_cadastro(cfg) -> dict:
    """O cadastro dos motivos, com quantas tarefas estão com cada um agora."""
    est = M.ler(cfg)
    vig = M.vigentes(cfg, est)
    vig.pop("_ilegiveis", None)
    conta = Counter(m["motivo_id"] for m in vig.values())
    aviso = session.pop("pcm_motivos_aviso", None) or {}
    setores = _setores_do_cadastro()
    nome_setor = {s["id"]: s["nome"] for s in setores}
    motivos = [dict(m, n=conta.get(m["id"], 0),
                    setor_nome=nome_setor.get(m.get("setor_id")) or (f"Setor {m['setor_id']}" if m.get("setor_id") else ""))
               for m in M.ativos(est)]
    return {"motivos": motivos, "inicial": est.get("inicial"), "etiquetas": _etiquetas_sugeridas(cfg, motivos),
            "erro_banco": est.get("erro") or "", "pode": pode_programar(), "ok": aviso.get("ok"),
            "erro": aviso.get("erro"), "lido": datetime.now(_BRT).strftime("%H:%M"), "setores": setores}


def _setores_do_cadastro() -> list[dict]:
    """[{id, nome}]: os setores ativos de Base → Acessos → Pessoas e setores, para a coluna "Avisa o setor" (16/11/2026),
    da cópia de 1 minuto do portão. Banco fora: lista vazia (o select mostra só o setor de agora de cada motivo)."""
    from ..cadastro import setores as CS
    try:
        st = ST._setores_no_clique(*ST._banco())
        return [{"id": s["setor_id"], "nome": s["nome"]} for s in CS.ativos(st.get("setores") or [])]
    except Exception:            # noqa: BLE001
        log.warning("Cadastro de motivos: os setores não foram lidos", exc_info=True)
        return []
