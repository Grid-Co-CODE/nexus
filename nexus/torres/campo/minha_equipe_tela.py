"""A página Minha equipe (Usinas 360° > Visão do responsável, 30/11/2026): a montagem, fora do `__init__` da torre (que
já passa de 2 mil linhas). A rota é `torre_campo.responsaveis_equipe` (`/t/campo/responsaveis/equipe`), debaixo de
`/t/campo/responsaveis/`: herda o portão da Visão do responsável.

Levi, 30/11/2026: "Kanban da programação semanal do quadro da semana do PCM [...] vai estar escrito ali qual é a equipe
[...] a pessoa pode filtrar por equipe. E embaixo desse Kanban aí pode ter OS pausadas, últimas rondas, backlog,
pendências da equipe. Na coluna lateral, uma coluna de localização da equipe"; "clicando ali no onde a equipe está agora
[...] vai marcar as OS desse lugar na programação semanal"; "Dinamismo e garanta que o back-end está bom".

Nenhuma regra de dado nova: cada número vem da tela dona (o Quadro do PCM pelo `_ctx_quadro` com o recorte das usinas
dele, a Visão do responsável, o Radar de Backlog do Acompanhamento PCM, o Mapa de equipe) e as contas puras moram em
`nexus/campo/minha_equipe.py`. Cada fonte no `try` dela, como o `campo_resp._ler_fonte`: a que falha vira um aviso curto
no bloco dela e a página abre com as outras. Nada no pedido da página lê o Fracttal (só as cópias).

Rodada 3 (Levi, 01/12/2026: "Essa visão de equipe é voltada para campo, voltada para tempo real. [...] OS pausadas
mantém, últimas rondas vai ficar ali junto dos técnicos. Em verificação vai sumir. Pendências, você compara com o backlog
[...] E fora da programação virou uma tabela abaixo"): as horas e a linha de baixo do título saíram (o texto foi para o
"!"), as tarefas sem usina do cadastro viraram aviso do administrador (`sem_usina_da_semana`, lido pelo sino), as rondas
foram para cada técnico (`coluna`), as Pendências viraram as Tarefas atrasadas e o Em verificação saiu; o Fora da
programação é uma tabela com o "Voltar para a programação" (`voltar`, o "Tirar motivo" do PCM).

Rodada 4 (Levi, 01/12/2026): o Backlog com o filtro de tipo (sem administrativa e zeladoria ao abrir) e o "Voltar para a
programação" também no menu de cada OS pausada com motivo (`voltar` aceita os itens da OS, um ou mais).

A página leve (11/12/2026): com os filtros no navegador (c8dce299) a página passou a trazer a semana inteira dele, e a do
responsável de mais usinas foi de ~660 KB / 0,7 s para 1,8 MB / 1,2 a 11 s no ar. `montar` serve três coisas, pela
mesma conta: a página LEVE (o padrão: o kanban, a coluna e o topo; os blocos, o Fora e os cartões do "Não couberam" no
lugar de um "Carregando…"), o PEDAÇO (`montar(pedaco=True)`, a rota irmã `/equipe/blocos`: exatamente essas partes,
pedidas pela página logo depois de abrir) e a página INTEIRA (`inteira=1`, a de antes: a do formulário sem
JavaScript)."""
from __future__ import annotations

import logging
import re
import threading
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode

from flask import abort, current_app, make_response, redirect, render_template, request, session
from markupsafe import Markup
from werkzeug.datastructures import ImmutableMultiDict

from ...campo import minha_equipe as ME
from ...campo import responsaveis as campo_resp
from ...campo import visao
from ...pcm import quadro as Q
from ...prefixo import na_raiz

_log = logging.getLogger(__name__)
_BRT = timezone(timedelta(hours=-3))
CAMINHO = "/t/campo/responsaveis/equipe"
TODAS = "Todas as equipes"
# o motivo do botão apagado (a senha de administrador não diz quem é a pessoa: `demandas._quem` recusa)
SEM_LOGIN = "Pedir a um setor exige o login de pessoa (Microsoft ou Fracttal)"
# o que o endereço da Minha equipe leva e o Quadro não lê (a pessoa e o aviso da demanda que voltou)
_SO_DAQUI = ("responsavel", "ok", "erro")
# o que cada fonte que falhou diz no bloco dela
FONTES = {"cadastro": "o cadastro do Nexus", "quadro": "a semana do PCM", "backlog": "o Radar de Backlog (Gestão PCM)",
          "atrasadas": "as tarefas atrasadas (Gestão PCM)",
          "onde": "onde a equipe está agora", "pessoas": "os técnicos do cadastro",
          "fora": "o Fora da programação (PCM)"}
# o aviso do "Voltar para a programação" que volta para cá (o ok ou o erro do `pcm.telas.tirar_motivo`), na sessão: a
# chave é desta página, para a frase não aparecer depois no painel do PCM
AVISO_FORA = "minha_equipe_fora_aviso"
# os filtros que a volta do "Voltar para a programação" leva de volta (o caminho é fixo: só a query); o `inteira` é o da
# página sem JavaScript (11/12/2026), que volta para a página inteira
_VOLTA = ("semana", "rodada", "equipe", "usina", "q", "inteira")
# o pedaço da página leve (11/12/2026): a rota irmã e o que ele leva do endereço da página (a semana e o filtro dela)
PEDACO = CAMINHO + "/blocos"
_DO_PEDACO = ("semana", "rodada", "equipe", "q", "pend", "usina")
# o recuo entre as tags (as linhas em branco e a indentação dos templates): na página leve e no pedaço sai, e a tela não
# muda (o espaço entre duas tags, com ou sem recuo, vira um espaço só; nenhuma parte delas é `pre`). Medido no kanban do
# responsável de mais usinas: 131 KB dos 664
_RECUO = re.compile(r">\s*\n\s*<")
# a pergunta antes de tirar (Levi, 01/12/2026: "tem um jeito do supervisor fazer voltar para a programação")
CONFIRMA_VOLTAR = "A tarefa volta para a programação na próxima geração."


def _sem_recuo(html: str) -> str:
    return _RECUO.sub(">\n<", html)


def _sem_acento(s) -> str:
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().split())


def _hoje():
    return datetime.now(_BRT).date()


def _fonte(nome, f, avisos: dict, vazio=None):
    """Uma fonte da página (a regra 13, a mesma do `campo_resp._ler_fonte`): a que falha volta `vazio` e a página diz qual
    foi, no bloco dela; as outras seguem."""
    try:
        return f()
    except Exception as e:      # noqa: BLE001 — fonte fora: o bloco dela avisa, a página abre
        _log.exception("Minha equipe: %s não abriu", FONTES.get(nome, nome))
        avisos[nome] = type(e).__name__
        return vazio


def responsavel_pedido(d: dict, leitura) -> tuple[str, int | None]:
    """(nome, pessoa_id) do responsável da página: o do endereço; sem ele, o do login (como o Painel). O pessoa_id sai da
    Visão (`responsaveis_por_pessoa`): o nome que não é de responsável nenhum, "Todos" ou vazio dão None."""
    from . import TODOS, _responsavel_do_login
    pedido = request.args.get("responsavel")
    nome = ("" if leitura.erro else _responsavel_do_login(d)) if pedido is None else pedido.strip()
    if not nome or nome == TODOS:
        return nome, None
    return nome, next((p for p, n in (d.get("responsaveis_por_pessoa") or {}).items() if n == nome), None)


# ── as cópias desta página (o que pesava em cada abertura) ─────────────────────────────────────────────────────────
# o mapa nome -> pessoa do cadastro: decifrar as fichas a cada abertura pesava; vale enquanto a Visão serve a MESMA lista
# de pessoas (o `_livro` de 2 min). Guarda a própria lista: o `is` não confunde uma lista nova com a velha
_PESSOAS: dict = {"lista": None, "mapa": {}}
# o Radar de Backlog e as tarefas atrasadas: as contas sobre as ~14 MB de tarefas da Gestão PCM só se refazem quando a
# cópia dela muda ou o dia vira (as atrasadas entraram na rodada 3, 01/12/2026, na mesma passada e com a mesma chave)
_RADAR: dict = {"chave": None, "itens": [], "atrasadas": []}
# as tarefas da semana do PCM sem usina do cadastro (Levi, 01/12/2026: "Isso aí tem que chegar de notificação para mim.
# Não tem que estar na parte de equipe"): o número que o recorte da semana já conta (o mesmo para todo responsável: é a
# semana inteira), guardado a cada abertura da Minha equipe na semana que vale, para o sino do administrador ler sem
# conta nenhuma (`casca._sino_admin`). Vale no dia em que foi contado
_SEM_USINA: dict = {"n": 0, "semana": "", "dia": None, "hora": ""}
# o Fora da programação: o `linhas_fora` do PCM decifra o livro dos motivos e refaz o histórico de cada linha (medido em
# 01/12/2026 com um livro de mentira de 3.000 decisões: 3,2 s a cada abertura, quente). A conta só se refaz quando o livro
# muda (quantas decisões e a última), o cadastro dos motivos muda, a cópia da Gestão PCM muda ou o dia vira
# Medido no ar em 01/12/2026, logo depois de subir: a Minha equipe ia de 0,6 s a 23 s entre uma abertura e outra (a coluna
# "onde" e a lista em verificação, 0,2 a 0,7 s): o livro dos motivos relido no pedido (cópia de 1 min) e a conta refeita a
# cada justificativa nova. Desde então a conta roda POR TRÁS (`_disparar`), com o livro pela cópia que já está na memória
# (`M.copia`, a do aviso do topo de toda página), e a página serve a última conta pronta; sem nenhuma ainda, o bloco diz
# "lendo". `erro` é o da última conta que falhou (sem conta boa, vira o aviso do bloco)
_FORA: dict = {"chave": None, "linhas": [], "lendo": False, "erro": ""}
_TRAVA_FORA = threading.Lock()


def _disparar(alvo, *args) -> None:
    """A thread da conta (a costura dos testes: trocada por uma chamada direta)."""
    threading.Thread(target=alvo, args=args, name="nexus-minha-equipe-fora", daemon=True).start()


def _contar_fora(app, est, g, chave) -> None:
    """A conta do Fora da programação por trás: grava as linhas com a chave, ou o erro; nunca derruba nada."""
    from ...pcm import telas as PT
    try:
        with app.app_context():
            linhas, _finalizadas, _ilegiveis = PT.linhas_fora(app.config, g, est)
        with _TRAVA_FORA:
            _FORA.update(chave=chave, linhas=linhas, erro="")
    except Exception as e:      # noqa: BLE001 — a conta que falhou: a página segue com a última boa, ou avisa
        _log.exception("Minha equipe: a conta do Fora da programação falhou")
        with _TRAVA_FORA:
            _FORA["erro"] = type(e).__name__
    finally:
        with _TRAVA_FORA:
            _FORA["lendo"] = False


def _pessoa_por_nome(cfg, b) -> dict:
    """{nome normalizado: pessoa_id} do cadastro: o MESMO mapa do fato da programação (`ligacao_campo.mapas_de`, com as
    linhas que a Visão já leu), para o técnico do cartão (`resp_os`) ser a pessoa da coluna da posição."""
    from ...cadastro.ligacao_campo import mapas_de
    if _PESSOAS["lista"] is not b.pessoas:
        _PESSOAS.update(mapa=mapas_de(cfg, b.de_para, b.pessoas)["pessoa"], lista=b.pessoas)
    return _PESSOAS["mapa"]


def sem_usina_da_semana() -> dict | None:
    """O aviso do administrador (o sino, `casca._sino_admin`): {n, semana, hora} das tarefas da semana do PCM sem usina do
    cadastro, contadas hoje pela Minha equipe; None sem nenhuma (ou de outro dia). Só lê a cópia: nenhuma conta."""
    c = dict(_SEM_USINA)
    return c if c["n"] and c["dia"] == _hoje() else None


def _radar(cfg, hoje) -> dict | None:
    """{"itens", "atrasadas"}: os itens do Radar de Backlog do Acompanhamento PCM (`acompanhamento.dados.backlog`, OS em
    processo abertas há mais de `IDADE_BACKLOG` dias) e as tarefas atrasadas de todas as usinas
    (`minha_equipe.atrasadas_da_gestao`, a régua da Visão do gestor), pela cópia da Gestão PCM que já está na memória
    (`ler_gestao_sem_esperar`: a página não espera o GitHub, o caso do Comando › Usinas preso 37 s em 16/11/2026). None =
    a 1ª leitura ainda está a caminho."""
    from ...pcm import fonte
    from ...pcm.acompanhamento import dados as AD
    lei = fonte.ler_gestao_sem_esperar(cfg)
    if lei is None:
        return None
    if lei.dados is None:
        raise RuntimeError(lei.erro or "a Gestão PCM não abriu")
    chave = (lei.fonte, lei.baixado_em, hoje)
    if lei.baixado_em is None or _RADAR["chave"] != chave:
        tarefas = lei.dados.get("tarefas") or []
        _RADAR.update(chave=chave, itens=AD.backlog(tarefas, AD.abertas(tarefas, hoje), hoje),
                      atrasadas=ME.atrasadas_da_gestao(tarefas, hoje))
    return {"itens": _RADAR["itens"], "atrasadas": _RADAR["atrasadas"]}


def _usinas_dos_tecnicos(cfg) -> dict:
    """{pessoa_id: {usina_id}}: as usinas de cada técnico pela atribuição do PCM no Nexus (Técnicos por usina,
    `pcm.atribuicoes`, o papel `executa` que vale hoje), a mesma fonte da Visão do responsável (`visao.equipes_das_usinas`).
    Levi, 01/12/2026: "a regra é o nexus". A leitura que falha sem nenhuma boa sobe (quem chama usa as usinas da equipe)."""
    from ...pcm import atribuicoes as A
    est = A.ler(cfg)
    if est.get("erro") and not est.get("velha"):
        raise RuntimeError(est["erro"])
    out: dict = {}
    for (uid, pid, _papel), x in A.atuais(est, A.hoje_id()).items():
        if x.get("status") == "vale":
            out.setdefault(pid, set()).add(uid)
    return out


def coluna(cfg, onde: dict, d: dict, nome: str) -> dict:
    """A coluna "Onde a equipe está agora" com as rondas de cada técnico (rodada 3; Levi, 01/12/2026: "essa parte de
    últimas rondas, a gente podia embutir com a parte dos técnicos. [...] Conseguir direcionar quais técnicos estão
    piores em relação a rondas"). A mesma conta na página e no pedaço relido a cada 2 min:
    - os técnicos com posição (`onde["linhas"]`) e os das equipes dele sem o Nexus Field (`onde["sem_field"]`), estes sem
      posição nenhuma, no estado "sem Nexus Field";
    - as usinas de cada um pela atribuição do PCM (`_usinas_dos_tecnicos`); sem atribuição, as usinas dele (do
      responsável) da equipe do técnico, e o `title` diz;
    - o indicador pela régua das Últimas rondas (`minha_equipe.rondas_do_tecnico`);
    - a ordem: dentro do mesmo estado de posição (a dos grupos do Mapa de equipe), quem tem mais usina sem ronda primeiro.
    Sem `pode` (quem não vê o Mapa, o registro da LGPD que falhou), só o aviso, como antes."""
    if not onde.get("pode"):
        return onde
    from . import equipe_tela
    todas = d.get("usinas") or []
    por_id = {u["usina_id"]: u for u in todas}
    minhas = ME.usinas_do_responsavel(todas, nome)
    try:
        atrib, erro = _usinas_dos_tecnicos(cfg), ""
    except Exception as e:      # noqa: BLE001 — sem a atribuição do PCM: as usinas da equipe de cada técnico, e diz
        _log.exception("Minha equipe: a atribuição dos técnicos por usina não abriu")
        atrib, erro = {}, type(e).__name__
    linhas = [dict(l) for l in onde.get("linhas") or ()]
    for x in onde.get("sem_field") or ():
        linhas.append({"pid": x["pid"], "nome": x["nome"], "equipe": x.get("equipe") or "", "sem_field": True,
                       "s": {"chave": "sem_field", "tom": "neutro", "rotulo": "sem Nexus Field"}, "usina_id": None,
                       "perto": "", "onde": "", "hora": "", "q_ponto": None})
    for l in linhas:
        us = [por_id[u] for u in sorted(atrib.get(l["pid"]) or ()) if u in por_id]
        if us:
            fonte = "pela atribuição do PCM no Nexus (Técnicos por usina)"
        else:
            us = [u for u in minhas if l.get("equipe") and u.get("equipe") == l["equipe"]]
            fonte = (f"sem atribuição no Nexus: as usinas da equipe {l['equipe']}" if l.get("equipe")
                     else "sem atribuição no Nexus e sem equipe no cadastro")
            if erro:
                fonte = f"a atribuição do PCM não abriu agora ({erro}): as usinas da equipe {l.get('equipe') or '—'}"
        l["rondas"] = dict(ME.rondas_do_tecnico(us), fonte=fonte)
    ordem = tuple(k for k, _t in equipe_tela.GRUPOS) + ("sem_field",)
    return dict(onde, linhas=ME.ordenar_tecnicos(linhas, ordem))


def _fora(cfg, b, usinas: list[dict]) -> dict:
    """O bloco "Fora da programação" (Levi, 01/12/2026: "eu também quero que apareça as OS que estão fora da
    programação"): as linhas do painel do PCM (`pcm.telas.linhas_fora`, a mesma conta, sem o `session.pop` do
    `_ctx_fora`) das `usinas` (as dele, com a equipe e a usina escolhidas), ligadas pelo ligador do recorte da semana.
    NÃO está no Quadro da semana (lá é o "Não couberam na semana"). A Gestão PCM nunca é esperada: sem a cópia na memória,
    as finalizadas no Fracttal não têm como sair e o bloco diz (`sem_gestao`). O livro dos motivos que não abriu (sem
    nenhuma leitura boa) é falha da fonte, nunca "nenhuma tarefa"."""
    from ...pcm import motivos as M
    from ...pcm import telas as PT
    testes = bool(cfg.get("TESTING"))
    # o livro pela cópia que já está na memória (renova por trás); nos testes, a leitura direta (o arquivo do teste)
    est = M.ler(cfg) if testes else M.copia(cfg)
    lendo = {"itens": [], "sem_usina": 0, "sem_gestao": False, "lendo": True}
    if est is None:
        return lendo                    # logo depois de subir: a 1ª leitura do livro está a caminho
    if est.get("erro") and not est.get("lido_em"):
        raise RuntimeError(est["erro"])
    g = PT._gestao_tarefas(cfg, esperar=False)
    marcas = est.get("marcas") or []
    chave = (str(M._arquivo_local(cfg) or "banco"), len(marcas),
             max((str(x.get("decidida_em") or "") for x in marcas), default=""),
             tuple((m["id"], m["nome"], m["tira"]) for m in M.ativos(est)), (g or {}).get("chave"),
             M._agora().astimezone(_BRT).date(), Q.hoje())
    if _FORA["chave"] != chave:
        if testes:
            linhas, _finalizadas, _ilegiveis = PT.linhas_fora(cfg, g, est)
            _FORA.update(chave=chave, linhas=linhas, erro="")
        else:
            with _TRAVA_FORA:
                vai = not _FORA["lendo"]
                if vai:
                    _FORA["lendo"] = True
            if vai:
                try:
                    _disparar(_contar_fora, current_app._get_current_object(), est, g, chave)
                except Exception:
                    with _TRAVA_FORA:
                        _FORA["lendo"] = False       # a thread que não subiu não prende a próxima conta
                    raise
    with _TRAVA_FORA:
        pronta, linhas, erro = _FORA["chave"] is not None, _FORA["linhas"], _FORA["erro"]
    if not pronta:
        if erro:
            raise RuntimeError(erro)        # nenhuma conta boa ainda e a última falhou: o aviso do bloco, nunca "nenhuma"
        return lendo
    itens, sem_usina = ME.fora_da_programacao(linhas, usinas, lambda t, c: b.lig.usina(t, c)[0])
    return {"itens": itens, "sem_usina": sem_usina, "sem_gestao": g is None, "lendo": False}


def _ids_vigentes(cfg) -> set | None:
    """Os itens que ainda têm motivo no livro de agora (`motivos.ids_vigentes`), pela cópia que já está na memória (a do
    aviso do topo, que renova por trás e que o "Voltar para a programação" atualiza na hora; nos testes, a leitura
    direta). Sem o livro, None: a lista das pausadas fica com a cópia da Visão."""
    from ...pcm import motivos as M
    est = M.ler(cfg) if cfg.get("TESTING") else M.copia(cfg)
    if not est or (est.get("erro") and not est.get("lido_em")):
        return None
    return M.ids_vigentes(est)


def _args_do_quadro(b) -> ImmutableMultiDict:
    """O endereço como o Quadro lê: sem o que é só daqui; "Todas as equipes" (a 1ª opção da lista) tira o filtro, e cada
    equipe (`equipe=` repetido ou "A|B", o `Q.SEP` que a volta do Gravar leva) ganha a grafia do cadastro ("sp norte 02"
    acha "SP Norte 02"; o filtro digitável do Nexus)."""
    nomes = {_sem_acento(n): n for n in ((b.nome_equipe.values() if b else ()) or ()) if n}
    out = []
    for k, v in request.args.items(multi=True):
        if k in _SO_DAQUI:
            continue
        if k == "equipe":
            out += [(k, nomes.get(_sem_acento(e), e)) for e in sorted(Q.varios(v))
                    if _sem_acento(e) != _sem_acento(TODAS)]
            continue
        out.append((k, v))
    return ImmutableMultiDict(out)


def _so_as_dele(args: ImmutableMultiDict, dele: list[str]) -> tuple[ImmutableMultiDict, list[str]]:
    """(o endereço só com as equipes dele, na grafia da lista; as pedidas que não são dele). Revisão final de 30/11/2026:
    o texto digitado no campo da equipe e não confirmado ia junto quando o Enter era dado na busca, e o quadro voltava
    vazio, com "0,0 h" e sem dizer por quê. A equipe que não é das usinas dele sai do filtro e a página avisa (como o
    "Nenhuma equipe com esse nome" do JS); nunca um quadro vazio por ela."""
    lista = {_sem_acento(e): e for e in dele}
    pedidas = [e for v in args.getlist("equipe") for e in Q.varios(v)]
    boas = sorted({lista[_sem_acento(e)] for e in pedidas if _sem_acento(e) in lista})
    fora = sorted({e[:80] for e in pedidas if _sem_acento(e) not in lista})
    resto = [(k, v) for k, v in args.items(multi=True) if k != "equipe"]
    return ImmutableMultiDict(resto + [("equipe", e) for e in boas]), fora


def _aviso_de_equipe(fora: list[str], sobraram: int) -> str:
    """A frase ao lado do campo da equipe (o mesmo lugar do "Nenhuma equipe com esse nome" do JS)."""
    if not fora:
        return ""
    quais = (f"A equipe {fora[0]} não é" if len(fora) == 1
             else "As equipes " + ", ".join(fora[:-1]) + f" e {fora[-1]} não são")
    resto = ("a página mostra todas as equipes dele." if not sobraram
             else "vale só a outra escolhida." if sobraram == 1 else "valem só as outras escolhidas.")
    return f"{quais} das usinas deste responsável: {resto}"


def semanas_da_revisao(chips: list[dict], hoje) -> list[dict]:
    """As semanas do topo (02/01/2027: o supervisor revisa na sexta a próxima semana, que ainda é o rascunho do Nexus, e a
    página só abria a que vale): a aberta, a publicada mais nova, as que não acabaram e os rascunhos. As antigas ficam no
    Quadro da semana. Com uma só não há o que escolher, e o seletor não aparece. [{rotulo, atual, pede}], `pede` o
    pedaço do endereço ("rodada=..." ou "semana=...")."""
    nova = max((c["w"] for c in chips if c["o"] == 1), default="")
    out = [{"rotulo": c["rotulo"], "atual": c["atual"],
            "pede": urlencode([(k, v) for k, v in parse_qsl(c["href"].lstrip("?")) if k in ("semana", "rodada")])}
           for c in chips if c["atual"] or c["o"] == 0 or c["w"] == nova or Q.HB.segunda(c["w"]) + timedelta(days=4) >= hoje]
    return out if len(out) > 1 else []


def _url_quadro(sem, rodada, equipes) -> str:
    """O "Abrir no Quadro da semana": a mesma semana com as equipes dele (`equipe=` repetido). O Quadro não filtra por
    usina, e 78 das 80 equipes têm um Responsável O&M só (medido em 23/11/2026)."""
    q = [("rodada", rodada)] if rodada else [("semana", sem["week"])] if sem else []
    return "/t/pcm/quadro?" + urlencode(q + [("equipe", e) for e in equipes])


def _janela(uid, os_=None) -> str:
    """A janela "Pedir a um setor" da usina (a do prontuário: `comando.conversa_janela`, aba Pedir), com a OS já escolhida
    quando a linha tem uma (o `pre.os` de lá aceita só número)."""
    s = f"/t/comando/conversa/usina/{int(uid)}/janela?aba=pedir"
    return s + (f"&os={os_}" if str(os_ or "").isdigit() else "")


def _pode_a_janela() -> bool:
    """A pessoa abre a janela da conversa da usina? A régua do portão (`setor_telas.pode`), como o prontuário faz."""
    from ...auth import setor_telas as ST
    liberadas = ST.liberadas_do_menu()
    return liberadas is None or ST.pode("/t/comando/conversa/usina/1/janela", liberadas)


def _aviso_do_pedido() -> tuple[str, str] | None:
    """O `?ok=`/`?erro=` da Nova demanda que voltou para cá (`demandas_tela._no_chamado`, contexto `equipe=`)."""
    from ..comando import _AVISO
    for tipo in ("ok", "erro"):
        txt = " ".join(str(request.args.get(tipo) or "").split())[:400]
        if txt:
            # o formulário vencido também deixa o aviso na sessão do Comando: já foi dito aqui, não se repete na Caixa
            session.pop(_AVISO, None)
            return tipo, txt
    return None


def montar(pedaco: bool = False):
    """A resposta da rota: a página, ou o redirecionamento ao Painel quando não há UM responsável (Todos, vazio ou um
    nome que não é de responsável: a Minha equipe não abre com o dado de outro).

    Três saídas da MESMA conta (11/12/2026; Levi: a página tinha ido a 1,8 MB e 1,2 a 11 s no ar):
    - a página LEVE (o padrão): o topo, o kanban e a coluna; os blocos, o Fora e os cartões do "Não couberam" ficam no
      lugar de um "Carregando…" e nem são contados aqui. O cartão do kanban e o q-dados vão sem repetição
      (`me_leve`, `minha_equipe.itens_compactos`);
    - o PEDAÇO (`pedaco`, a rota `/equipe/blocos`): só essas partes, iguais às da página inteira, com o filtro do
      endereço (o navegador aplica o de agora quando ele chega). Não pede a posição dos técnicos (a linha da LGPD é da
      página e da releitura da coluna) nem consome os avisos da página; o nome que não é de responsável dá 404;
    - a página INTEIRA (`inteira=1`): a de antes, com tudo (a do formulário sem JavaScript; o servidor decide pelo
      parâmetro)."""
    from . import _comum, _dia_curto, _responsavel_do_login, equipe_tela
    from ...pcm import telas as PT
    from ..comando import _meu_hmac
    if session.get("via") == "cliente":
        abort(403)                  # o portão do cliente já barra; a posição dos técnicos nunca vai ao cliente
    leitura = campo_resp.visao_responsaveis()
    d = leitura.dados or {}
    nome, pid = responsavel_pedido(d, leitura)
    if pid is None:
        if pedaco:
            abort(404)              # o pedaço não volta ao Painel: a página que o pediu diz no bloco que não leu
        from . import TODOS
        q = ([("responsavel", TODOS)] if nome == TODOS else []) + \
            ([("aviso", "minha_equipe")] if d.get("responsaveis_por_pessoa") else [])
        return redirect(na_raiz("/t/campo/responsaveis") + ("?" + urlencode(q) if q else ""))
    inteira = not pedaco and request.args.get("inteira") == "1"
    leve = not pedaco and not inteira
    cfg = current_app.config
    avisos: dict = {}
    hoje = _hoje()
    minhas = ME.usinas_do_responsavel(d.get("usinas") or [], nome)
    uids = {u["usina_id"] for u in minhas}
    # o filtro de usina (Levi, 01/12/2026: "eu quero um filtro para a usina, com a lista no estilo grid"): a usina dele
    # escolhida vale em tudo da página; o nome que não é dele sai do filtro com o aviso ao lado do campo
    escolhida, usina_fora = ME.usina_pedida(minhas, request.args.get("usina") or "")
    b = _fonte("cadastro", visao._Base, avisos)
    pessoas = _fonte("pessoas", lambda: _pessoa_por_nome(cfg, b), avisos, {}) if b else {}
    from ...dados.programacao import _pessoa
    conta = {"sem_usina": 0, "dele": []}

    def recorte(sem):
        # Levi, 30/11/2026: só as usinas dele, pela usina do cadastro (nunca o `responsavel` da linha, o gestor de contrato)
        novo, fora = ME.recortar_semana(sem, uids, lambda t, c: b.lig.usina(t, c)[0], lambda n: _pessoa(pessoas, n))
        conta["sem_usina"] = fora
        conta["dele"] = novo.get("rows") or []
        # a usina escolhida NÃO recorta mais a semana (11/12/2026): a página leva todas as usinas dele e esconde as outras
        return novo
    # o endereço leva a usina na grafia da lista, ou nenhuma (a que não é dele não segue no "mostrar todas")
    args = _args_do_quadro(b)
    args = ImmutableMultiDict([(k, v) for k, v in args.items(multi=True) if k != "usina"]
                              + ([("usina", escolhida["usina"])] if escolhida else []))
    # Os filtros filtram no navegador (Levi, 11/12/2026: "Os filtros recarregam a página ao invés de só mostrar os dados
    # filtrados, corrija!"): o Quadro monta a semana inteira dele, SEM a equipe, a usina e a busca, com todos os cartões e
    # todas as que não couberam (`todos`, `pend`), e a página esconde o que não passa no filtro do endereço
    # (`ME.passa`, a mesma regra do minha-equipe-filtro.js). Assim a página aberta com uma equipe (um link, o recarregar,
    # a volta do Gravar ou do "Voltar para a programação") tem também as outras, e o navegador alarga o filtro sem pedir
    # nada. O teto de cartões por dia e o das que não couberam valem sobre o que passa, como antes (`kanban_filtrado`)
    args_quadro = ImmutableMultiDict([(k, v) for k, v in args.items(multi=True)
                                      if k not in ("equipe", "q", "usina", "todos", "pend")]
                                     + [("todos", "1"), ("pend", "1")])
    # sem o cadastro nenhuma linha liga: o kanban fica de fora com o aviso (e não "todas sem usina do cadastro")
    # a visão Por cluster (02/01/2027, a do Quadro do PCM): a escolha fica na sessão, só desta página. O pedaço diz a
    # dele no endereço (`ver`), para a aba que ficou aberta na outra visão não receber as partes trocadas
    ver = PT._ver_do_quadro(request.args, "equipe_ver") if not pedaco else request.args.get("ver", "semana")
    qctx = _fonte("quadro", lambda: PT._ctx_quadro(cfg, args_quadro, recorte=recorte, ver=ver), avisos) if b else None
    sem = (qctx or {}).get("sem")
    rows = (sem or {}).get("rows") or []
    # as OS retiradas na criação da semana, só as das usinas dele (19/12/2026; o mesmo bloco do Quadro e de Tarefas e OS,
    # `pcm/_retiradas.html`): na página inteira e na leve, não no pedaço (o bloco fica no alto, perto do kanban)
    if qctx and sem and not pedaco:
        try:
            qctx["retiradas"] = ME.retiradas_dele(PT._retiradas(cfg, sem, esperar=False), uids,
                                                  lambda t, c: b.lig.usina(t, c)[0])
        except Exception:      # noqa: BLE001 — a lista que não abriu não derruba a página: o bloco só não aparece
            _log.warning("minha equipe: retiradas não abriram", exc_info=True)
    # as equipes dele: as da semana recortada e as do cadastro das usinas dele
    equipes = ME.equipes(conta["dele"], minhas)
    # a equipe pedida que não é dele sai do filtro, com o aviso. Sem a semana do PCM a lista dele é só a do cadastro, e o
    # filtro nem vale (os blocos ficam com todas): não se confere
    fora: list[str] = []
    if sem:
        args, fora = _so_as_dele(args, equipes)
    escolhidas = set(args.getlist("equipe")) if sem else set()
    # a busca como o Quadro a lê (`_ctx_quadro._valores`): o 1º valor, sem os espaços das pontas, até 160 caracteres
    q_txt = str((args.getlist("q") or [""])[0]).strip()[:160] if sem else ""
    # os outros filtros do Quadro que vierem no endereço (a página não os mostra) seguem valendo no servidor, como antes
    filtros_base = dict((qctx or {}).get("filtros") or {}, equipe="", q="")
    filtros = dict(filtros_base, equipe=Q.SEP.join(sorted(escolhidas)), q=q_txt)
    f = ME.filtro(escolhidas, escolhida["usina_id"] if escolhida else None, q_txt)
    todos = request.args.get("todos") == "1"
    base = Q.filtrar(rows, filtros_base) if sem else []
    if sem and not pedaco:
        ME.kanban_filtrado(qctx["q"], f, Q.TETO_CARTOES, todos)
    # a linha acima da semana só quando a busca ou a usina estreitam a semana (Levi, 01/12/2026: "Se a gente já tiver
    # informação, não precisa ficar repetindo": o número de tarefas já está em "Programadas"): N de M, com M as da semana
    # dele com a equipe escolhida, sem a busca e sem a usina
    els = [ME.el_tarefa(r) for r in base]
    n_sel = sum(ME.passa(e, f) for e in els)
    de = sum(ME.passa(e, dict(f, us=None, q="")) for e in els)
    recorte_n = ({"n": n_sel, "de": de} if sem and (f["q"] or escolhida) and n_sel != de else None)
    # as linhas sem dia da semana não têm cartão, mas contam no "N de M": o navegador as recebe à parte
    sem_dia = [[e["eq"], e["us"], e["busca"]] for r, e in zip(base, els) if not Q.dia_de(r.get("dia"))]
    # o "Não couberam na semana": todas as dele, com o resumo do que passa (na página leve, só para saber se a faixa existe)
    nc = (ME.pendentes_filtradas(qctx["q"]["pendentes"], f, Q.TETO_PENDENTES, request.args.get("pend") == "1")
          if sem else {"n": 0, "usinas": 0, "horas": 0.0, "total": 0, "mostradas": False})
    if ver == "cluster":        # cada cluster já traz as dele, em "Fora da semana neste cluster"
        nc = dict(nc, total=0)
    # o que vai e volta com o "Voltar para a programação" (a semana e os filtros desta página; a equipe junta pelo "|" do
    # Quadro: o servidor lê só o 1º de dois campos com o mesmo nome) e, na página inteira, o `inteira`
    volta = ([(k, v) for k, v in args.items(multi=True) if k in ("semana", "rodada")]
             + ([("equipe", Q.SEP.join(sorted(escolhidas)))] if escolhidas else [])
             + ([("usina", escolhida["usina"])] if escolhida else []) + ([("q", q_txt)] if q_txt else [])
             + ([("inteira", "1")] if inteira else []))
    # o "Abrir no Quadro da semana" (e o "veja no Quadro da semana" do "Não couberam")
    url_quadro = _url_quadro(sem, (qctx or {}).get("rodada"), sorted(escolhidas) or equipes)
    # os blocos e o Fora (na página leve, vêm no pedaço: nem se contam aqui)
    blocos = _blocos(cfg, b, minhas, uids, rows, filtros_base, f, hoje, avisos) if not leve else {
        "pausadas": [], "atrasadas": [], "backlog": [], "fora_prog": None, "n_vis": {}, "lendo_gestao": False,
        "lendo_backlog": False}
    pode_voltar = PT.pode_marcar()
    # o que os pedaços de baixo (o "Não couberam", os blocos e o Fora) leem, na página e no pedaço
    partes = dict(blocos, responsavel=nome, avisos=avisos, fontes=FONTES, carregando=leve, q=(qctx or {}).get("q"),
                  destino=(qctx or {}).get("destino"), url_quadro=url_quadro, pode_voltar=pode_voltar,
                  confirma_voltar=CONFIRMA_VOLTAR, url_voltar=CAMINHO + "/fora/voltar", volta_fora=volta,
                  url_justificar=CAMINHO + "/pausada/justificar",
                  motivos_marcar=_motivos_para_marcar(cfg) if pode_voltar and not leve else [],
                  tem_login=bool(_meu_hmac()), sem_login=SEM_LOGIN, pode_janela=_pode_a_janela(), janela=_janela,
                  dia_curto=_dia_curto,
                  # o campo "Tipo" do Backlog (rodada 4; Levi, 01/12/2026: "E ficar mostrando sem essas administrativas
                  # e zeladoria [...] se ele quiser ver, ele vai lá e filtra"): as duas opções fixas e os tipos dele
                  tipos_backlog=ME.tipos_do_backlog(blocos["backlog"]), sem_adm_zel=ME.SEM_ADM_ZEL,
                  nao_couberam=dict(nc, grupos=(qctx["q"]["pendentes"] if sem else [])))
    if pedaco:
        # os itens da janela dos cartões do "Não couberam" (os do pedaço: a página leve não os leva), em colunas, e as
        # tarefas das OS deles; o pcm-quadro.js os junta aos da página (`QuadroPagina.ligarPendentes`)
        pacote = None
        if sem and nc["total"]:
            itens = qctx["q"]["itens"]
            idx = [p["i"] for g in qctx["q"]["pendentes"] for p in g["itens"]]
            oss = qctx["q"].get("oss") or {}
            pacote = Markup(ME.json_na_pagina({
                "idx": idx, "itens": ME.itens_compactos([itens[i] for i in idx]),
                "oss": {o: oss[o] for o in sorted({itens[i].get("os") for i in idx}) if o in oss}}))
        r = make_response(_sem_recuo(render_template("campo/_minha_equipe_pedaco.html", pacote_nc=pacote, **partes)))
        r.headers["Cache-Control"] = "no-store"
        return r
    onde = _fonte("onde", lambda: coluna(cfg, equipe_tela.posicoes_do_responsavel(pid), d, nome), avisos)
    if onde is None:
        onde = {"pode": False, "aviso": "Não consegui ler onde a equipe está agora: a coluna tenta de novo em 2 minutos.",
                "linhas": [], "resumo": [], "hora": ""}
    # a cópia curta das tarefas sem usina do cadastro, para o aviso do administrador: só a semana que vale (a pedida pelo
    # endereço, uma semana antiga, não troca o número de agora)
    if sem and not request.args.get("semana") and not request.args.get("rodada"):
        _SEM_USINA.update(n=conta["sem_usina"], semana=sem.get("label") or sem.get("week") or "", dia=hoje,
                          hora=datetime.now(_BRT).strftime("%H:%M"))
    # o aviso do "Voltar para a programação" que voltou para cá
    aviso_fora = session.pop(AVISO_FORA, None) or {}
    logado = "" if leitura.erro else _responsavel_do_login(d)
    # o endereço desta página sem o "mostrar todas" e sem o aviso do Gravar (que não se repete ao pedir as colunas inteiras)
    semana_args = [(k, v) for k, v in args.items(multi=True) if k not in ("todos", "feito", "n", "o", "commit")]
    # o Quadro que não abriu (ou a semana pedida que não existe) deixa a página com os blocos e a coluna
    ctx = {"sem": None, "q": None, "filtros": {}, "ok": None, "ok_link": "", "rodada": None, "destino": None,
           "origem_txt": "", "fonte_erro": "", "fonte_velha": False, "motivos_erro": "", **(qctx or {})}
    # os filtros DESTA página (o Quadro foi montado sem eles): a busca no campo e o Gravar da fila voltam com eles
    if qctx:
        ctx["filtros"] = filtros
        if qctx.get("cluster"):
            ctx["dados"] = dict(qctx["dados"], url_os=na_raiz(CAMINHO + "/os?") + str(qctx["dados"]["url_os"]).partition("?")[2])
    me_filtro = {"equipes": sorted(escolhidas), "usina": escolhida["usina"] if escolhida else "",
                 "usina_id": escolhida["usina_id"] if escolhida else None, "q": q_txt, "todos": todos,
                 "pend": request.args.get("pend") == "1", "teto": Q.TETO_CARTOES, "teto_pend": Q.TETO_PENDENTES,
                 "quadro": na_raiz(_url_quadro(sem, (qctx or {}).get("rodada"), [])),
                 "usinas": [[u["usina"], u["usina_id"]] for u in minhas if u.get("usina")],
                 "sem_dia": sem_dia, "so_usina": not sem}
    leve_ctx = _leve(ctx if qctx else None, me_filtro, nome, args, ver) if leve else {}
    ctx.update(partes)
    ctx.update(_comum(
        "responsaveis", leitura, responsavel=nome, responsavel_pid=pid,
        titulo="Minha equipe" if logado and logado == nome else "Equipe",
        # o campo leva as equipes com o "|" do Quadro (`Q.SEP`), o que o servidor separa (com ", " voltava como uma equipe
        # só, que não existe); a pedida que não é dele vem no aviso ao lado do campo
        equipes=equipes, equipe_atual=Q.SEP.join(sorted(escolhidas)), todas_rot=TODAS,
        aviso_equipe=_aviso_de_equipe(fora, len(escolhidas)),
        usinas_lista=ME.nomes_das_usinas(minhas), usina_atual=escolhida["usina"] if escolhida else "",
        todas_usinas=ME.TODAS_AS_USINAS,
        aviso_usina=f"A usina {usina_fora} não é deste responsável: a página mostra todas." if usina_fora else "",
        recorte_n=recorte_n, aviso_fora=aviso_fora,
        # o estado do filtro e o que o minha-equipe.js precisa para refazer os números e os links no navegador
        me_filtro=me_filtro,
        # a contagem da semana inteira (de responsável nenhum): só no "!" da página e no aviso do administrador
        sem_usina=conta["sem_usina"],
        onde=onde, mostrar_equipe=True, volta_equipe=nome,
        aviso_pedido=_aviso_do_pedido(), url_quadro=url_quadro,
        ver=ver, url_ver={v: CAMINHO + "?" + urlencode([("responsavel", nome)] + [x for x in volta if x[0] != "inteira"]
                                                        + [("ver", v)]) for v in ("semana", "cluster")},
        semanas=[dict(s, href=CAMINHO + "?" + urlencode(
            [("responsavel", nome)] + [x for x in volta if x[0] not in ("inteira", "semana", "rodada")]) + "&" + s["pede"])
            for s in semanas_da_revisao((qctx or {}).get("chips") or [], hoje)],
        url_painel="/t/campo/responsaveis?" + urlencode({"responsavel": nome}),
        url_onde=CAMINHO + "/onde?" + urlencode({"responsavel": nome}),
        url_pedir=CAMINHO + "/pedir?" + urlencode({"responsavel": nome}),
        # o "mostrar todas" das colunas cheias: o endereço DESTA página (o do Quadro perderia o responsável)
        url_todos="?" + urlencode([("responsavel", nome)] + semana_args + [("todos", "1")]), **leve_ctx))
    # as Anotações do responsável e a barra de filtros compacta (Levi, 01/12/2026), em minha_equipe_notas.py. As notas
    # entram no topo da coluna do dia do kanban (Levi, 02/12/2026: "Vai entrar dentro do Kanban") pela
    # `me_notas_por_dia`, que SÓ esta página define: o Quadro do PCM, que usa o mesmo kanban, não a tem e não muda
    from . import minha_equipe_notas as MN
    notas = MN.contexto(cfg, nome, pid, minhas, equipes, sem=ctx.get("sem"), quadro=ctx.get("q"))
    # as anotações seguem a usina e a equipe da nota (11/12/2026), e voltam com os filtros desta página (os mesmos do
    # "Voltar para a programação", com a equipe já conferida)
    for xs in (notas.get("por_dia") or {}).values():
        for x in xs:
            x["me"] = ME.marca(ME.el_nota(x), f)
    notas["volta"] = volta
    ctx.update(notas=notas, me_notas_por_dia=notas["por_dia"], me_barra=MN.barra(), me_filtro_local=True)
    html = render_template("campo/minha_equipe.html", **ctx)
    r = make_response(_sem_recuo(html) if leve else html)
    # a posição dos técnicos está na página: nunca na cópia do navegador (como o pedaço da coluna)
    r.headers["Cache-Control"] = "no-store"
    return r


def _blocos(cfg, b, minhas: list[dict], uids: set, rows: list[dict], filtros_base: dict, f: dict, hoje,
            avisos: dict) -> dict:
    """Os blocos (OS pausadas, Tarefas atrasadas, Backlog) e o Fora da programação, com a marca do filtro `f` em cada
    linha e quantas passam (`n_vis`). Na página inteira e no pedaço; a página leve não os conta (11/12/2026)."""
    # a equipe escolhida vale nos blocos pela usina: as equipes de cada usina são a do cadastro e as que ela tem na semana
    # do PCM (a equipe da linha pode não ser a da ficha da usina); os blocos levam TODAS as usinas dele, com a marca
    por_usina = ME.equipes_por_usina(rows, minhas)
    radar = _fonte("backlog", lambda: _radar(cfg, hoje), avisos)
    # o Radar diz a idade em `idade`; a ordem do `ME.backlog` lê `dias`. A ligação pela usina do Fracttal fica no `try` da
    # fonte também (revisão final de 30/11/2026): o de-para que estoura vira o aviso do bloco, nunca um 500 na página
    backlog = (_fonte("backlog", lambda: ME.backlog([dict(x, dias=x.get("idade")) for x in radar["itens"]], uids,
                                                   b.lig.usina_do_fracttal), avisos, [])
               if radar is not None and b else [])
    # as Tarefas atrasadas (rodada 3; Levi, 01/12/2026: "Seria interessante trocar por tarefas atrasadas"): a régua da
    # Visão do gestor tarefa a tarefa, das usinas dele, SEM as OS que já estão no Backlog (o Radar inteiro: a OS velha é do
    # Backlog, aqui fica o que venceu e precisa ir a campo agora). A equipe, a usina e a busca vão pela marca de cada linha
    atrasadas = (_fonte("atrasadas", lambda: ME.tarefas_atrasadas(
        radar["atrasadas"], minhas, b.lig.usina_do_fracttal, {str(x.get("os")) for x in radar["itens"]}),
        avisos, []) if radar is not None and b else [])
    if radar is None and "backlog" in avisos:
        avisos.setdefault("atrasadas", avisos["backlog"])    # a Gestão PCM que não abriu: o bloco diz, nunca "nenhuma"
    # sem o cadastro nada liga: o bloco fica com o aviso do cadastro (e não "nenhuma tarefa")
    fora_prog = _fonte("fora", lambda: _fora(cfg, b, minhas), avisos) if b else None
    # a marca de cada linha dos blocos e do Fora (a usina, as equipes dela e, nas Tarefas atrasadas, a busca), e quantas
    # passam no filtro do endereço (o número de cada bloco; o navegador o refaz a cada filtro)
    # as OS pausadas são da equipe, não da busca (revisão final de 30/11/2026: a metade do Quadro seguia a busca e a das
    # paradas da Visão não); a parada cujo motivo acabou de sair do livro (o "Voltar" do menu) não volta pela cópia da Visão
    pausadas = ME.pausadas(Q.filtrar(rows, filtros_base), minhas, hoje, _fonte("pausadas", lambda: _ids_vigentes(cfg), {}))
    for x in pausadas:
        x["me"] = ME.marca(ME.el_pausada(x, por_usina), f)
    for x in atrasadas:
        x["me"] = ME.marca(ME.el_bloco(x, por_usina, x.get("busca")), f)
    for x in backlog:
        x["me"] = ME.marca(ME.el_bloco(x, por_usina), f)
    for x in (fora_prog or {}).get("itens") or ():
        x["me"] = ME.marca(ME.el_bloco(x, por_usina), f)
    n_vis = {k: sum(1 for x in lst if x["me"]["ver"]) for k, lst in
             (("pausadas", pausadas), ("atrasadas", atrasadas), ("backlog", backlog),
              ("fora", (fora_prog or {}).get("itens") or []))}
    return {"pausadas": pausadas, "atrasadas": atrasadas, "backlog": backlog, "fora_prog": fora_prog, "n_vis": n_vis,
            "lendo_gestao": radar is None and "backlog" not in avisos,
            "lendo_backlog": radar is None and "backlog" not in avisos}


def _leve(qctx, me_filtro: dict, nome: str, args, ver: str = "semana") -> dict:
    """O que só a página leve leva (11/12/2026): o endereço do pedaço e o da página inteira (a do <noscript>), o q-dados em
    colunas e a marca de cada cartão do kanban cuja busca o navegador refaz.

    O q-dados (os itens da janela do Quadro, 377 KB na página do responsável de mais usinas): em colunas, sem os campos
    que nenhuma janela lê e sem os itens do "Não couberam" (que chegam com o pedaço). A busca do cartão (53 KB): o
    navegador a refaz do item da janela, do número da OS e do texto da usina no PCM (`usinas_busca`, um por usina do
    cadastro); o cartão cuja busca não sai igual (a usina com outro texto no PCM) leva a dele no HTML."""
    pedaco = ([("responsavel", nome)] + [(k, v) for k in _DO_PEDACO for v in args.getlist(k)]
              + ([("ver", ver)] if ver == "cluster" else []))
    inteira = [(k, v) for k, v in request.args.items(multi=True) if k != "inteira"] + [("inteira", "1")]
    out = {"me_leve": True, "me_pedaco_url": PEDACO + "?" + urlencode(pedaco),
           "url_inteira": CAMINHO + "?" + urlencode(inteira), "q_dados_leve": Markup("null")}
    q = (qctx or {}).get("q")
    if not q:
        return out
    if qctx.get("cluster"):     # sem os cartões do kanban: a janela da OS pede os itens dela (`/equipe/os`)
        out["q_dados_leve"] = Markup(ME.json_na_pagina(qctx.get("dados") or {}))
        return out
    cartoes = [k for c in q["colunas"] for k in c["cartoes"]]
    usinas = ME.usinas_da_busca(cartoes)
    me_filtro["usinas_busca"] = usinas
    itens = q["itens"]
    for k in cartoes:
        if k.get("me"):
            k["me"]["refeita"] = ME.busca_do_item(itens[k["i"]], usinas.get(str(k.get("uid")), "")) == k["me"]["busca"]
    nos_cartoes = {k["i"] for k in cartoes}
    dados = {k: v for k, v in (qctx.get("dados") or {}).items() if k != "itens"}
    dados.update(ME.itens_compactos([x if i in nos_cartoes else None for i, x in enumerate(itens)]))
    out["q_dados_leve"] = Markup(ME.json_na_pagina(dados))
    return out


def voltar():
    """O "Voltar para a programação" da tabela Fora da programação (Levi, 01/12/2026: "tem um jeito do supervisor fazer
    voltar para a programação, tá certo? Tanto como o PCM faz, ele tem que ter esse poder") e, desde a rodada 4, do menu
    de cada OS pausada com motivo ("ao passar o mouse poderia aparecer os 3 pontos aqui, que ele clica e manda voltar para
    a programação"). É o "Tirar motivo" do painel do PCM: a MESMA permissão (`pode_marcar()`: administrador, setor PCM e
    Responsáveis UFV), o MESMO `_de_outro_site()` e a MESMA conta (`pcm.telas.tirar_motivo`, que grava pelo
    `motivos.marcar` e publica pelo `_publicar_arquivo`). A linha da tabela manda um `item` (uma tarefa); a da pausada, os
    da OS (uma linha por OS: com duas tarefas marcadas, as duas saem). Volta à Minha equipe do responsável, com a semana e
    os filtros (caminho fixo, só a query; cada valor até 80 caracteres) e a frase de sempre (ok ou erro, sem repetir) na
    sessão. A conta do Fora (`_FORA`) se refaz na abertura seguinte: a decisão nova muda a chave dela (quantas decisões e
    a última)."""
    from ...pcm import telas as PT
    if session.get("via") == "cliente":
        abort(403)
    if not PT.pode_marcar() or PT._de_outro_site():
        abort(403)
    f = request.form
    itens = list(dict.fromkeys(i.strip() for i in f.getlist("item") if i.strip()))[:20] or [""]
    oks, erros, tirados = [], [], set()
    for item in itens:
        aviso = PT.tirar_motivo(current_app.config, item)
        if aviso.get("ok"):
            tirados.add(item)
        oks += [aviso["ok"]] if aviso.get("ok") and aviso["ok"] not in oks else []
        erros += [aviso["erro"]] if aviso.get("erro") and aviso["erro"] not in erros else []
    if tirados:
        # a conta do Fora roda por trás (`_FORA`): a abertura logo depois do "Voltar" serviria a conta de antes, com a
        # tarefa ainda lá. O item sai da cópia na hora; a decisão nova muda a chave e a conta inteira se refaz por trás
        with _TRAVA_FORA:
            _FORA["linhas"] = [l for l in _FORA["linhas"] if l.get("item_id") not in tirados]
    session[AVISO_FORA] = {"ok": " ".join(oks), "erro": " ".join(erros)}
    nome = str(f.get("responsavel") or "").replace("\r", "").replace("\n", "").strip()[:160]
    q = [("responsavel", nome)] + [(k, str(f.get("v_" + k))[:80]) for k in _VOLTA if f.get("v_" + k)]
    return redirect(na_raiz(CAMINHO) + "?" + urlencode(q), code=303)


def justificar():
    """O Justificar da OS pausada sem motivo (14/12/2026; um supervisor: o técnico pausou a OS e ele "não está conseguindo
    justificar na parte de programação semanal"): a OS pausada que a semana do PCM não tem não ganha cartão nem janela,
    e o menu da linha só dizia "retome pelo App ou pelo Fracttal". O motivo vai a todas as tarefas abertas da OS, pela
    OS (`pcm.telas.justificar_os`), com a MESMA permissão e o MESMO portão do Voltar; volta à Minha equipe com o aviso."""
    from ...pcm import telas as PT
    if session.get("via") == "cliente":
        abort(403)
    if not PT.pode_marcar() or PT._de_outro_site():
        abort(403)
    f = request.form
    aviso = PT.justificar_os(current_app.config, str(f.get("os") or "").strip()[:12], f.get("motivo_id"),
                             str(f.get("obs") or "")[:600])
    session[AVISO_FORA] = {"ok": aviso.get("ok") or "", "erro": aviso.get("erro") or ""}
    nome = str(f.get("responsavel") or "").replace("\r", "").replace("\n", "").strip()[:160]
    q = [("responsavel", nome)] + [(k, str(f.get("v_" + k))[:80]) for k in _VOLTA if f.get("v_" + k)]
    return redirect(na_raiz(CAMINHO) + "?" + urlencode(q), code=303)


def _motivos_para_marcar(cfg) -> list:
    """[[id, nome, tira]] do cadastro dos motivos, para o Justificar das OS pausadas; o banco fora dá [] (o menu volta a
    dizer só como retomar)."""
    from ...pcm import motivos as M
    try:
        est = M.ler(cfg)
        return [] if est.get("erro") else [[m["id"], m["nome"], m["tira"]] for m in M.ativos(est)]
    except Exception:      # noqa: BLE001
        return []


def pedir():
    """O pedaço da Nova demanda do botão do alto (sem usina): os campos de sempre da Caixa de entrada
    (`comando/_demanda_nova.html`, o mesmo `demandas_tela.contexto`), que a página põe na janela no clique; o Enviar vai à
    rota de sempre (`demandas.abrir`) com `?equipe=` e volta para a Minha equipe com o aviso."""
    from ..comando import _codigo, _meu_hmac
    from ..comando.demandas_tela import contexto
    leitura = campo_resp.visao_responsaveis()
    nome, pid = responsavel_pedido(leitura.dados or {}, leitura)
    if pid is None:
        abort(404)
    tem_login = bool(_meu_hmac())
    dem = contexto() if tem_login else {"falta": []}
    r = make_response(render_template("campo/_minha_equipe_pedir.html", dem=dem, codigo=_codigo(), tem_login=tem_login,
                                      sem_login=SEM_LOGIN, responsavel=nome,
                                      acao="/t/comando/caixa-de-entrada/demandas/nova?" + urlencode({"equipe": nome})))
    r.headers["Cache-Control"] = "no-store"
    return r
