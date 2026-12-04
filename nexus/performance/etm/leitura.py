"""As OS das Estações Meteorológicas (ETM) para a tela ETMs da Engenharia (Levi, 26/10/2026: "Quero que inclua essa
visão de ETMs no Nexus, engenharia, aba própria"): o Planner do app de ETM da Engenharia, lido pelo Nexus. Desenho em
docs/superpowers/specs/2026-10-26-engenharia-etm-design.md.

Leitura (medida em 26/10/2026, só leitura): `items?field_1=Estação Meteorológica` dá as ETMs (172, duas páginas; a
descrição confere) e `work_orders?items_log_description=Estação Meteorológica` as OS delas (1213, 13 páginas; o filtro é
por trecho). Fica a OS cujo código é de uma ETM: 15 pedidos por leitura, contra os 172 do app (um por ETM). As linhas do
REST são por tarefa; a tela é por OS (o número), como o Quadro da equipe, e o cartão é o dele (`os_equipe._cartao`). A
usina de cada ETM (o `groups_1_description` do ativo) dá as usinas do Histórico, com quantas ETMs cada uma tem.

Engenharia, Chamados e Campo (Levi, 26/10/2026: "Engenharia e Chamados vai pelas pessoas dos setores, Campo é o
restante!"): o setor de quem está com a OS, pelo id do Fracttal, nos setores de Base → Acessos → Pessoas e setores (livro
`nexus_setores`, a última decisão de cada pessoa); quem não é de nenhum dos dois é Campo. Sem o banco dos setores, a
Engenharia vem da lista do Quadro da equipe (`os_equipe.nomes`, pelo nome), Chamados não se separa e a tela diz.
O grupo Chamados é o setor PERFORMANCE desde 13/11/2026: em 05/11 o Levi excluiu o setor Chamados e pôs as pessoas dele
na Performance, e o grupo, que era achado pelo NOME do setor, ficou vazio (as OS delas iam para Campo). Levi, 13/11: "o
setor vira performance mas continua na aba chamados". Os setores vão pelo setor_id (`GRUPO_DO_SETOR`), não pelo nome.

Quais OS entram (a regra do app, sem nome no código): as Corretivas e as Administrativas, mais as de responsável ou
solicitante da Engenharia ou de Chamados. O solicitante do Fracttal é texto livre: casa pelo nome do Fracttal das
pessoas dos setores, sem acento nem caixa.

A cópia vale 5 min e é relida por trás enquanto a tela é usada (o mesmo do `os_equipe`); a leitura que falha guarda a
anterior e diz. Nada vai para o banco.

A CÓPIA EM DISCO (24/11/2026, Levi, quando a tela passou para a Performance: "Não está salvando na tela as ETMs que
carregaram. Então, toda vez que sai e volta, lê o fractal tudo de novo e dá uma recusa de leitura do fractal. Tem que ver
como é que o OS Creator está fazendo com a parte de histórico para a gente copiar essa técnica"). A cópia morava só na
memória, e o servidor reinicia a cada push na `main` (~10 vezes por dia útil): a 1ª pessoa depois de cada reinício esperava
as 15 páginas do Fracttal na hora, e no meio das leituras de subida dos outros (o porteiro, a cota de 200/min da empresa)
o Fracttal recusava, e a tela ficava vazia com o erro. A técnica é a do OS Creator (`os_central` e `os_disco`) e a das OS de
falha (`os_falhas`): a cópia vai para `<pasta de dados>/performance/etm.json.gz` depois de cada leitura que deu certo
(trocada de uma vez: rascunho ao lado e `os.replace`), a subida lê o disco sem pedido nenhum ao Fracttal e a idade é a de
verdade (a cópia de 3 min atrás não é relida só porque o processo é novo). Com cópia, a tela nunca espera o Fracttal: relê
por trás e, se ele recusar, mostra a cópia com a hora dela. A OS que a pessoa acabou de mexer (a volta da página da OS
depois de trocar o responsável) entra sozinha, num pedido só (`reler_os`), como a ação do OS Creator entra na lista dele.
É cache do Fracttal, com texto de OS e nomes: não vai ao banco nem ao git. Arquivo de outro formato ou ilegível é ignorado.
"""
import gzip
import json
import logging
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from ...cadastro import setor_ids as SID
from ...engenharia import os_equipe

ETM = "Estação Meteorológica"
BRT = timezone(timedelta(hours=-3))
VALIDADE_S = 300
FORCAR_S = 5
USO_S = 2 * 3600
QUENTE_S = 60
TETO_ETMS = 5       # páginas de 100 (172 ETMs em 26/10/2026)
TETO_OS = 40        # páginas de 100 (1213 OS em 26/10/2026): um filtro ignorado não vira o Fracttal inteiro
TIPOS_SEMPRE = ("corretiva", "administrativa")
SETORES = ("engenharia", "chamados")      # os grupos que separam a OS (Campo é o resto)
# o setor de Base → Acessos de cada grupo, pelo setor_id: Chamados é o setor Performance desde 13/11/2026 (ver o topo)
GRUPO_DO_SETOR = {SID.ENGENHARIA: "engenharia", SID.PERFORMANCE: "chamados"}
COLUNAS = (("nao_iniciada", "Não iniciadas"), ("em_andamento", "Em andamento"), ("finalizada", "Finalizadas"),
           ("cancelada", "Canceladas"))
# a coluna do quadro da equipe → a do Planner do app (a verificação ainda não fechou: está em andamento)
_DA_COLUNA = {"fazer": "nao_iniciada", "execucao": "em_andamento", "verificacao": "em_andamento",
              "concluida": "finalizada", "cancelada": "cancelada"}
SEM_USINA = "Usina não identificada"
UFS = frozenset("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())
# "etms" = {código da ETM: a usina dela no Fracttal}; "usinas" = {usina: quantas ETMs} (o Histórico lista por elas)
_EST = {"ts": 0.0, "os": [], "etms": {}, "usinas": {}, "lendo": False, "erro": "", "erro_em": 0.0, "usado": 0.0,
        "erro_setores": "", "setores": {}, "carregado": False, "disco": ""}
_TRAVA = threading.Lock()
_TRAVA_DISCO = threading.Lock()
FORMATO = 1                     # o formato da cópia em disco; outro número = arquivo de outra versão do código, ignorado
ARQUIVO = ("performance", "etm.json.gz")


def _arquivo():
    """O arquivo da cópia (`<pasta de dados>/performance/etm.json.gz`); None fora de um app ou no teste sem pasta própria
    (aí a cópia fica só na memória, como sempre foi)."""
    from flask import current_app, has_app_context
    if not has_app_context():
        return None
    from ...cadastro.ligacoes import pasta_dados
    try:
        return pasta_dados(current_app.config).joinpath(*ARQUIVO)
    except RuntimeError:
        return None


def _carregar():
    """A cópia do disco, uma vez por processo, antes da 1ª decisão de reler: com a idade de verdade (o `ts` gravado), o
    reinício do deploy não relê a cópia de minutos atrás. A memória que já tem leitura não é trocada pelo disco."""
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
        except FileNotFoundError:
            _EST["disco"] = "sem cópia ainda"
            return
        except (OSError, ValueError, EOFError) as e:
            _EST["disco"] = f"cópia ilegível ({type(e).__name__}), ignorada"
            return
        if not isinstance(d, dict) or d.get("formato") != FORMATO or not isinstance(d.get("os"), list):
            _EST["disco"] = "cópia de outro formato, ignorada"
            return
        _EST.update(os=d["os"], etms=d.get("etms") or {}, usinas=d.get("usinas") or {}, ts=float(d.get("ts") or 0),
                    erro_setores=d.get("erro_setores") or "", setores=d.get("setores") or {},
                    disco="lida do disco")


def _gravar():
    """A cópia vai ao disco de uma vez (rascunho ao lado + `os.replace`): o reinício no meio nunca lê meio arquivo. A falha
    do disco só vai ao log (a tela segue com a memória)."""
    arq = _arquivo()
    if arq is None or not _EST["ts"]:
        return
    corpo = {"formato": FORMATO, "ts": _EST["ts"], "os": _EST["os"], "etms": _EST["etms"], "usinas": _EST["usinas"],
             "erro_setores": _EST["erro_setores"], "setores": _EST["setores"]}
    with _TRAVA_DISCO:
        tmp = arq.with_name(f"{arq.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            arq.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_bytes(gzip.compress(json.dumps(corpo, ensure_ascii=False).encode("utf-8"), 6))
            os.replace(tmp, arq)
            _EST["disco"] = "gravada"
        except OSError as e:
            logging.warning("ETMs: não gravei a cópia em disco (%s)", e)
            _EST["disco"] = f"não gravou ({type(e).__name__})"
            try:
                tmp.unlink()
            except OSError:
                pass


def _ler_fracttal(path):
    from ...campo import fracttal
    return fracttal.ler(path)


def cliente_de(usina) -> str:
    """O cliente é o trecho antes do primeiro " - " do nome da usina no Fracttal ("Cliente - Usina - UF")."""
    u = str(usina or "").strip()
    if not u or u == SEM_USINA:
        return "Não identificado"
    return u.split(" - ", 1)[0].strip() or u


def usina_curta(usina) -> str:
    """O nome da usina sem o cliente e o estado (Levi, 26/10/2026: "o nome da usina está vindo completo, o ideal seria
    sem a informação do nome do cliente e estado!"): do "Cliente - Usina - UF" do Fracttal fica o meio. Se não sobra
    nada ("Cliente - MG"), o nome inteiro."""
    u = " ".join(str(usina or "").split())
    if not u:
        return SEM_USINA
    partes = [p.strip() for p in u.split(" - ")]
    if len(partes) == 1:
        return u
    meio = partes[1:]
    if meio[-1].upper() in UFS:
        meio = meio[:-1]
    return " - ".join(meio) or u


def coluna_etm(coluna: str) -> str:
    return _DA_COLUNA.get(coluna, "em_andamento")


def _limpo(v) -> str:
    return " ".join(str(v or "").split())


def _id(v) -> str:
    """O id do Fracttal como texto (a API pode devolver "123.0")."""
    try:
        return str(int(float(v)))
    except (TypeError, ValueError):
        return ""


def _setor_pelo_nome(nome, setores: dict) -> str:
    """O setor pelo nome do Fracttal: igual ou começando pelo nome da pessoa do setor, sem acento nem caixa (o nome da
    lista pode ser o curto; o do Fracttal, mais comprido). "campo" quando não casa."""
    n = os_equipe._norm(nome)
    for s in SETORES:
        if n and any(n == e or n.startswith(e + " ") for e in (setores.get("nomes") or {}).get(s) or []):
            return s
    return "campo"


def _setor_do_responsavel(w0: dict, setores: dict) -> str:
    """Pelo id do Fracttal nos setores de Base → Acessos; sem eles (o banco fora), pelo nome."""
    if setores.get("por_id"):
        return setores["por_id"].get(_id(w0.get("id_personnel")), "campo")
    return _setor_pelo_nome(w0.get("personnel_description"), setores)


def montar(linhas: list[dict], codigos_etm: set, setores: dict, hoje) -> list[dict]:
    """As OS de ETM que a tela mostra (uma por número), no cartão do Quadro da equipe com o que o Planner pede.
    `setores` = {"por_id": {id do Fracttal: setor}, "nomes": {setor: [nomes do Fracttal, sem acento nem caixa]}}."""
    por: dict = {}
    for w in linhas:
        if _limpo(w.get("code")) in codigos_etm:
            por.setdefault(str(w.get("wo_folio") or w.get("id_work_order")), []).append(w)
    out = []
    for folio, ts in por.items():
        w0 = ts[0]
        tipo = os_equipe._norm(w0.get("tasks_log_task_type_main"))
        resp, solic = _limpo(w0.get("personnel_description")), _limpo(w0.get("requested_by"))
        setor = _setor_do_responsavel(w0, setores)
        if not (tipo in TIPOS_SEMPRE or setor != "campo" or _setor_pelo_nome(solic, setores) != "campo"):
            continue
        c = os_equipe._cartao(folio, ts, {"id": w0.get("id_personnel"), "nome": resp}, hoje)
        # a usina com o mesmo nome limpo da ETM (`_ler_etms`): a OS sem grupo virava "" (o cartão dela não abria) e o
        # espaço dobrado separava uma usina em duas (revisão de 26/10/2026)
        usina = _limpo(c["usina"]) or SEM_USINA
        c.update(usina=usina, coluna_etm=coluna_etm(c["coluna"]), trabalho=setor, cliente=cliente_de(usina),
                 responsavel=resp, solicitante=solic, criado_por=_limpo(w0.get("created_by")))
        out.append(c)
    return out


def _ler_setores(app) -> dict:
    """Os grupos Engenharia e Chamados pelos setores de Base → Acessos → Pessoas e setores (`GRUPO_DO_SETOR`: o setor
    Engenharia e o Performance): quem é de cada um pela última decisão (o id do Fracttal) e o nome do Fracttal dessas
    pessoas (para o solicitante, que é texto livre)."""
    from ...cadastro import setores as S
    from ...dados import conexao
    st = S.ler(*conexao.banco())
    if not st.get("lido_em"):
        raise RuntimeError(st.get("erro") or "o livro dos setores não veio")
    ativos = {s["setor_id"] for s in S.ativos(st.get("setores") or [])}
    alvo = {sid: g for sid, g in GRUPO_DO_SETOR.items() if sid in ativos}
    por_id = {_id(fid): alvo[sid] for fid, sid in S.vigentes(st.get("decisoes") or []).items()
              if sid in alvo and _id(fid)}
    nomes: dict = {s: [] for s in SETORES}
    try:
        from ...cadastro import fracttal_pessoal as FP
        pessoal = {_id(p.get("id")): p.get("nome") for p in (FP.ler_pessoal().get("pessoas") or [])}
    except Exception:           # noqa: BLE001 — sem os nomes, o solicitante não separa; o responsável vai pelo id
        pessoal = {}
    for fid, s in por_id.items():
        n = os_equipe._norm(pessoal.get(fid))
        if n:
            nomes[s].append(n)
    return {"por_id": por_id, "nomes": nomes}


def _setores(app) -> tuple[dict, str]:
    """Os setores e o erro: sem o banco, a Engenharia pela lista do Quadro da equipe (os nomes) e Chamados vazio."""
    try:
        return _ler_setores(app), ""
    except Exception as e:      # noqa: BLE001 — a tela lê assim mesmo, e diz
        equipe = [os_equipe._norm(n) for n in os_equipe.nomes(app.config) if os_equipe._norm(n)]
        return {"por_id": {}, "nomes": {"engenharia": equipe, "chamados": []}}, f"{type(e).__name__}: {str(e)[:160]}"


_setores_original = _setores


def _paginas(path: str, teto: int) -> list[dict]:
    out, inicio = [], 0
    for _ in range(teto):
        r = _ler_fracttal(f"{path}&limit=100&start={inicio}")
        d = (r.get("data") if isinstance(r, dict) else r) or []
        out += d
        if len(d) < 100:
            return out
        inicio += 100
    raise RuntimeError(f"a leitura passou do teto de {teto} páginas de {path.split('?')[0]}: nada foi trocado")


def _ler_etms() -> dict:
    """{código da ETM: a usina dela} (o `groups_1_description` do ativo, o mesmo que o app de ETM agrupava)."""
    alvo = os_equipe._norm(ETM)
    return {_limpo(i.get("code")): _limpo(i.get("groups_1_description")) or SEM_USINA
            for i in _paginas(f"items?field_1={quote(ETM)}", TETO_ETMS)
            if i.get("code") and alvo in os_equipe._norm(i.get("description"))}


def _reler(app):
    try:
        with app.app_context():
            setores, erro_setores = _setores(app)
            etms = _ler_etms()
            linhas = _paginas(f"work_orders?items_log_description={quote(ETM)}", TETO_OS)
            oss = montar(linhas, etms, setores, datetime.now(BRT).date())
            usinas: dict = {}
            for u in etms.values():
                usinas[u] = usinas.get(u, 0) + 1
            _EST.update(os=oss, etms=etms, usinas=usinas, ts=time.time(), erro="", erro_em=0.0,
                        erro_setores=erro_setores, setores=setores)
            _gravar()
    except Exception as e:      # noqa: BLE001 — 429 ou rede: fica a leitura anterior, e a tela diz
        _EST.update(erro=str(e)[:200], erro_em=time.time())
    finally:
        _EST["lendo"] = False


def pedir_releitura(app=None, esperar=False, forcar=False):
    """Relê se a cópia tem mais de 5 min (`forcar`: mais de 5 s). Sem cópia nenhuma, `esperar` lê na hora; com cópia (a da
    memória ou a do disco), a leitura vai sempre por trás e a tela mostra a cópia."""
    if app is not None:
        with app.app_context():
            _carregar()
    else:
        _carregar()
    if _EST["ts"]:
        esperar = False
    if time.time() - _EST["ts"] < (FORCAR_S if forcar else VALIDADE_S):
        return
    with _TRAVA:
        if _EST["lendo"] or time.time() - _EST["erro_em"] < 60:     # depois de um 429, um minuto de folga
            return
        _EST["lendo"] = True
    if app is None:
        from flask import current_app
        app = current_app._get_current_object()
    if esperar or app.config.get("TESTING"):
        _reler(app)                     # na thread de quem pediu: com `esperar`, é o clique, e segue clique no porteiro
    else:
        from ...casca import fracttal_conta          # a releitura por trás declara o fundo (o teto de 90 do porteiro)
        threading.Thread(target=fracttal_conta.de_fundo("fundo:nexus-etm", _reler), args=(app,), daemon=True,
                         name="nexus-etm").start()


def marcar_uso():
    """A tela foi aberta agora: o `manter_quente` segue relendo por trás pelas próximas 2 h."""
    _EST["usado"] = time.time()


def usada_ha(segundos: float, agora: float | None = None) -> bool:
    """A tela foi usada nos últimos `segundos`? A regra das 2 h mora aqui só: a cópia das filhas dos casos (`filhas.py`)
    pergunta a mesma coisa em vez de guardar uma segunda hora de uso."""
    agora = time.time() if agora is None else agora
    return bool(_EST["usado"]) and agora - _EST["usado"] <= segundos


def _tique(app, agora: float | None = None) -> bool:
    agora = time.time() if agora is None else agora
    if not _EST["usado"] or agora - _EST["usado"] > USO_S:
        return False
    if _EST["ts"] and agora - _EST["ts"] < VALIDADE_S:
        return False
    pedir_releitura(app, forcar=True)
    return True


def manter_quente(app):
    """A volta de cada minuto (`_tique`), numa thread. Quem chama é o `instalar` da engenharia, nunca o create_app."""
    def laco():
        while True:
            time.sleep(QUENTE_S)
            try:
                _tique(app)
            except Exception:       # noqa: BLE001 — a volta seguinte tenta de novo; a tela relê na visita
                pass
    threading.Thread(target=laco, daemon=True, name="nexus-etm-quente").start()


def reler_os(folio) -> bool:
    """A OS que a pessoa acabou de mexer (a volta da página da OS depois de trocar o responsável, `?releia=<nº>`): só ela,
    lida agora num pedido (o do clique, no porteiro), entra na cópia no lugar da de antes, e a cópia vai ao disco. A OS que
    deixou de ser da tela sai. Sem cópia nenhuma, nada (a leitura inteira é que enche a tela). False quando não trocou."""
    _carregar()
    if not _EST["etms"]:
        return False
    f = str(int(folio))
    linhas = [w for w in os_equipe._paginas_ate(f"work_orders?wo_folio={f}") if str(w.get("wo_folio")) == f]
    if not linhas:
        return False
    from flask import current_app
    setores = _EST["setores"] or _setores(current_app)[0]
    novas = montar(linhas, set(_EST["etms"]), setores, datetime.now(BRT).date())
    velhas = list(_EST["os"])
    i = next((k for k, o in enumerate(velhas) if str(o.get("os")) == f), None)
    if i is None:
        velhas += novas
    else:
        velhas[i:i + 1] = novas
    _EST["os"] = velhas
    _gravar()
    return True


def dados() -> dict:
    """A cópia. `etms` = {código da ETM: a usina dela no Fracttal}: o retrato dos casos (`retrato.py`, 03/12/2026) liga
    cada código à usina do cadastro, para o Confirmar saber se a usina tem uma ETM, várias ou nenhuma (spec 4.1)."""
    _carregar()
    return {"os": list(_EST["os"]), "etms": dict(_EST["etms"]), "usinas": dict(_EST["usinas"]), "lido": _EST["ts"],
            "lendo": _EST["lendo"], "erro": _EST["erro"], "erro_em": _EST["erro_em"],
            "erro_setores": _EST["erro_setores"], "disco": _EST["disco"]}


def eh_etm(codigo) -> bool | None:
    """O código é de uma ETM? None sem leitura nenhuma (não se chuta)."""
    _carregar()
    if not _EST["etms"]:
        return None
    return _limpo(codigo) in _EST["etms"]


def limpar():
    _EST.update(ts=0.0, os=[], etms={}, usinas={}, lendo=False, erro="", erro_em=0.0, usado=0.0, erro_setores="",
                setores={}, carregado=False, disco="")
