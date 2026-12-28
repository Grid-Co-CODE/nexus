"""O que cada setor vê no Nexus (Base → Acessos, 12/10/2026).

Levi: "Agora que temos os setores separados gostaria de uma seção no BASE > ACESSOS onde eu possa controlar o que cada
pessoa de setor pode ver ao logar no Nexus. A que não tiver setor vai aparecer a mensagem 'Sem setor, fale com o
responsável'. E aí eu teria essas visões do menu onde eu marcaria o que cada setor pode enxergar! Criarei um setor chamado
'Administrador' onde será liberado todas as seções para essas contas! Exclua a parte de cadeiras já que os setores irão
substituir!"

As regras:
- O setor da pessoa é o da tela Base → Acessos → Pessoas e setores (`cadastro/setores.py`): a última decisão de cada pessoa do
  Fracttal. A pessoa do login se acha pelo código do e-mail (`pessoa_hmac`, com a NEXUS_PESSOA_HMAC), o mesmo que a
  decisão grava. Nome e e-mail nunca vão ao banco (regra 8 da governança).
- Administrador do Nexus (a NEXUS_ADMINS, a lista de Administradores desta tela e a senha de administrador) vê tudo,
  com ou sem setor: é quem configura, e não pode ficar trancado fora. Setor NÃO dá administrador (Levi, 12/10/2026:
  "não acho legal deixar como setores pois eu por exemplo sou da performance mas também sou administrador"): um setor
  chamado "Administrador" é um setor como os outros, e o administrador que tem setor segue vendo tudo.
- Os setores veem só as telas marcadas. Tela nunca marcada fica fechada (o setor novo nasce sem nada). O Início
  é de todos, com os cartões das torres liberadas. Sem setor (ou com o setor excluído): só a mensagem.
- O portão vale para as páginas e os dados de cada torre (`/t/<torre>/...`): o endereço que é de uma tela segue a marca
  dela; o resto da torre (os dados e as sub-rotas) abre para quem tem ao menos uma tela da torre. O OS Creator servido
  em `/os/` é o conteúdo da torre OS (as telas `/t/os/*` abrem nele): abre para quem tem ao menos uma tela dela. As ações
  do Nexus em `/os/_nexus/` (decidir PT, o cartão da OS) são das telas do Campo e do HSEQ e seguem a régua de
  cada uma. As telas da plataforma dentro da moldura seguem o login de lá: o que fecha aqui é a tela do Nexus que as abre.

O dado: livro `nexus_setor_telas · fato_decisao_tela_setor`, no catálogo (`nexus/dados/catalogo.py`, fato
`decisao_tela_setor`). Grão: 1 linha = 1 decisão de liberar ou fechar 1 tela do menu (`torre/tela`) para 1 setor. Só
acrescenta: o que vale é a última decisão de cada setor × tela. Quem decidiu vai em `decidida_por_hmac` e no log.
Gravar troca a aba inteira (relida do banco antes, nunca a cópia de 1 minuto) e o `livros.publicar` confere a contagem.

Ligado fora dos testes: `NEXUS_ACESSO_POR_SETOR` (padrão ligado; com TESTING, desligado, para os testes de cada tela não
dependerem do banco de setores). `NEXUS_ACESSO_POR_SETOR=0` desliga numa máquina: todos veem tudo, como antes. Sem a
NEXUS_PESSOA_HMAC também fica desligado: sem ela não há como achar a pessoa do login nas decisões de setor, e ligar
trancaria todo mundo fora. A tela Acessos diz qual é o caso.
"""
import re
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from flask import current_app, has_request_context, jsonify, render_template, request, session

from ..cadastro import setor_ids as SID
from ..cadastro import setores as S
from ..dados import fatos as D
from ..dados import livros
from ..dados.conexao import banco as _banco
from .sessao import email_da_sessao as _email

log = logging.getLogger(__name__)

LIVRO, NOME_LIVRO = "nexus_setor_telas", "Nexus · telas de cada setor"
ABA = "fato_decisao_tela_setor"
CAB = ("decidida_em", "data_id", "setor_id", "tela", "liberada", "decidida_por_hmac", "origem")
TTL_S = 60
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_CACHE: dict = {}
# o que abre sem setor: entrar e sair, o tema, a saúde e os arquivos da página
# o `sso.voltar` (12/11/2026): a Gestão do SSO da zeladoria, que fica num site fora do Nexus, pega ali o passe com o
# login do Nexus; quem decide o que ela vê é o perfil do SSO (`nexus/sso/regras.py`), como no site, e não o setor
# o `casca.menu_busca` (14/11/2026): a pergunta e as telas de dentro para a busca do menu, só as que a pessoa já vê (sem
# setor, nada); não é tela, e o `pode` o barraria por não ser de torre nenhuma
# `casca.janela_entrou` (19/11/2026): onde termina o login que a Sala de controle abre numa janela à parte; não é tela de
# torre, e o `pode` a barraria para quem tem setor (a página só avisa a Sala e fecha)
LIVRES = frozenset({"auth.entrar", "auth.sair", "casca.tema", "casca.saude", "static", "sso.voltar", "casca.menu_busca",
                    "casca.janela_entrou", "casca.personalizacao", "casca.paleta"})
# Telas que mudaram de endereço: a decisão gravada com o nome antigo vale para o novo (a mais nova de cada setor × tela
# ganha, pela hora, como sempre). 13/10/2026: o Criador de relatório e o Relatório semanal saíram da Performance para
# Relatórios → Central de emissão (Levi: "Sai da parte de Performance!"); quem já os via continua vendo.
# 12/11/2026: a torre Contratos e clientes saiu do menu (Levi: "Essa parte de contrato e clientes aqui vai sumir, vai ser
# absorvido por outras seções"): as Contestações e a Prévia do contrato foram para o Comando, os Acessos dos clientes
# para a Base.
RENOMEADAS = {"performance/relatorio": "relatorios/relatorio",
              "performance/relatorio-semanal": "relatorios/relatorio-semanal",
              "contratos/contestacoes": "comando/contestacoes",
              "contratos/previa": "comando/contratos",
              # 18/11/2026: a Prévia: visão do contrato virou Contratos (nexus/torres/comando/contratos_tela.py)
              "comando/visao-do-contrato": "comando/contratos",
              "contratos/acessos": "base/acessos-clientes",
              # 16/11/2026: a Usinas saiu do Comando para a Usinas 360° (Levi: "Usinas sai de comando e vai para Usinas
              # 360 abaixo de Visão do responsável!"); o endereço antigo responde 308 (nexus/torres/comando, `bp_usinas`)
              "comando/usinas": "campo/usinas",
              # 22/12/2026: a Verificação de OS entrou na Aprovação e a Central de atenção na Visão do responsável (Levi:
              # "pode construir"); os endereços antigos levam para lá (nexus/torres/campo)
              "campo/verificacao-os": "campo/aprovacao",
              "campo/atencao": "campo/responsaveis",
              # 24/11/2026: as ETMs saíram da Engenharia para a Performance (Levi: "a parte de ETM agora vem para
              # performance"); o endereço antigo responde 308 (nexus/torres/engenharia, `etm_mudou`)
              "engenharia/etm": "performance/etm",
              # 24/11/2026: o Clima e risco foi para a Usinas 360° (Levi: "clima e risco vai para usinas 360"); o Mapa de
              # risco saiu sem tela nova (o mapa é o do Mapa de equipe, que tem os setores dele)
              "performance/clima": "campo/clima",
              # 25/11/2026: as Metas das usinas foram para a Base (Levi: "metas das usinas tem que estar na parte de
              # base"); o endereço antigo responde 308 (nexus/torres/performance, `metas_mudou`)
              "performance/metas": "base/metas",
              # 03/12/2026: as telas antigas da Performance foram para a Sala de controle e a Análise das usinas; o
              # endereço antigo responde 308 (nexus/torres/performance, `telas_que_mudaram`)
              "performance/tempo-real": "performance/sala-de-controle",
              "performance/strings-trackers": "performance/sala-de-controle",
              "performance/gemeo": "performance/sala-de-controle",
              "performance/noc": "performance/analise-das-usinas",
              "performance/diagnostico": "performance/analise-das-usinas",
              "performance/disponibilidade": "performance/analise-das-usinas",
              # 10/12/2026: na Zeladoria, Rodadas, Aprovação e o Histórico de Cotações viraram a tela Cotações, e os
              # Serviços em Andamento e o Histórico de Serviços, a tela Serviços, com sub-abas (Levi: "Juntar Rodadas,
              # Aprovação, Histórico de Cotações e Histórico de Serviços"); o endereço antigo responde 308
              # (nexus/torres/zeladoria, `tela_que_virou_subaba`). A "zeladoria/cotacoes" ficou com o mesmo id
              "zeladoria/rodadas": "zeladoria/cotacoes",
              "zeladoria/aprovacao": "zeladoria/cotacoes",
              "zeladoria/andamento": "zeladoria/servicos",
              "zeladoria/historico": "zeladoria/servicos"}
# A torre que saiu do menu e só guarda os endereços antigos (nexus/torres/contratos: cada um responde um
# redirecionamento para a tela nova). O portão deixa passar: sem isto, quem não é administrador recebia a recusa no
# endereço salvo, em vez de chegar à tela nova, que tem o portão dela.
TORRES_EXTINTAS = frozenset({"contratos"})


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê, para a tela mostrar."""


def estado(cfg) -> str:
    """"ligado"; "desligado" (NEXUS_ACESSO_POR_SETOR=0, ou teste que não pediu); "sem_chave" (falta a NEXUS_PESSOA_HMAC)."""
    v = cfg.get("NEXUS_ACESSO_POR_SETOR")
    pedido = (not cfg.get("TESTING")) if v is None else \
        str(v).strip().lower() not in ("", "0", "false", "nao", "não", "desligado")
    if not pedido:
        return "desligado"
    return "ligado" if cfg.get("NEXUS_PESSOA_HMAC") else "sem_chave"


def ligado(cfg) -> bool:
    return estado(cfg) == "ligado"


def chave(torre_id: str, tela_id: str) -> str:
    return f"{torre_id}/{tela_id}"


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _decisao(x: dict) -> dict | None:
    sid, tela = D._id(x.get("setor_id")), D._txt(x.get("tela"))
    if not sid or not tela:
        return None
    return {"decidida_em": D._txt(x.get("decidida_em")), "data_id": D._id(x.get("data_id")), "setor_id": sid,
            "tela": tela, "liberada": D._txt(x.get("liberada")).lower() == "sim",
            "decidida_por_hmac": D._txt(x.get("decidida_por_hmac")), "origem": D._txt(x.get("origem"))}


def _ler_banco(base: str, sessao) -> list[dict]:
    a = livros.abas(base, sessao, LIVRO)
    return [d for d in (_decisao(x) for x in livros._linhas(base, sessao, a[ABA])) if d] if ABA in a else []


def ler(base: str, sessao, forcar: bool = False) -> dict:
    """{"decisoes", "lido_em", "erro"}: o livro, guardado por 1 minuto. Leitura que falha devolve a última boa com o erro;
    sem nenhuma, vazio com o erro (a tela não deixa gravar sem saber o que há no banco)."""
    c = _CACHE.get("livro")
    if c and not forcar and time.time() - c["lido_em"] < TTL_S:
        return c
    try:
        decisoes = _ler_banco(base, sessao)
    except Exception as ex:      # noqa: BLE001 — banco fora, rede
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        if c:
            return dict(c, erro=erro, velha=True)
        return {"decisoes": [], "lido_em": None, "erro": erro}
    c = {"decisoes": decisoes, "lido_em": time.time(), "erro": ""}
    _CACHE["livro"] = c
    return c


# a tela do cliente que nasce aberta junto de outra (16/12/2026, Levi, no Modo cliente sem a aba nova: "Também não incluiu
# a parte de chamados. Tem que incluir"): os Chamados do cliente abrem com o Comando dele enquanto ninguém decidir a tela
# deles em Base › Acessos; desmarcar lá grava a decisão, e ela vale
# (e as Ocorrências, 22/12/2026, o "Pode seguir com as ocorrências" dele, pela mesma regra)
JUNTO_DE_NO_CLIENTE = {"campo/chamados": "campo/cliente", "cos/normalizacoes": "campo/cliente"}


def vigentes(decisoes: list[dict]) -> dict[int, set[str]]:
    """{setor_id: {telas liberadas}} pela última decisão de cada setor × tela (pela hora; empate fica na ordem do livro)."""
    ultima = {}
    for d in sorted(decisoes or [], key=lambda x: x["decidida_em"]):
        ultima[(d["setor_id"], RENOMEADAS.get(d["tela"], d["tela"]))] = d["liberada"]
    for tela, mae in JUNTO_DE_NO_CLIENTE.items():
        if (SID.CLIENTES, tela) not in ultima and ultima.get((SID.CLIENTES, mae)):
            ultima[(SID.CLIENTES, tela)] = True
    out: dict[int, set[str]] = {}
    for (sid, tela), lib in ultima.items():
        if lib:
            out.setdefault(sid, set()).add(tela)
    return out


def gravar(setor_id: int, marcadas, todas, cfg, base, sessao, quem_email: str = "") -> dict:
    """Grava o que mudou na matriz de um setor: para cada tela de `todas`, liberada se está em `marcadas`. Só a tela que
    mudou ganha linha (abrir e salvar sem mexer não grava nada). {"gravadas", "liberadas"}."""
    from ..cadastro.ligacao_campo import codigo_da_pessoa
    token = cfg.get("GRIDCO_SQL_TOKEN")
    if not token:
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN): nada foi gravado.")
    marcadas, todas = set(marcadas), set(todas)
    if not marcadas <= todas:
        raise Recusada("Tela desconhecida na matriz: nada foi gravado.")
    quem = codigo_da_pessoa(cfg.get("NEXUS_PESSOA_HMAC"), quem_email) or ""
    with _TRAVA:
        try:
            decisoes = _ler_banco(base, sessao)
        except Exception as ex:  # noqa: BLE001
            raise Recusada(f"Não consegui ler as telas dos setores no banco ({type(ex).__name__}): nada foi gravado, "
                           "para não apagar o que já está lá.") from ex
        tem = vigentes(decisoes).get(setor_id, set())
        agora = _agora()
        novas = [{"decidida_em": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")), "setor_id": setor_id, "tela": t,
                  "liberada": t in marcadas, "decidida_por_hmac": quem, "origem": "tela"}
                 for t in sorted(todas) if (t in marcadas) != (t in tem)]
        if novas:
            decisoes = decisoes + novas
            vazio = (lambda v: None if v in ("", None) else v)
            linhas = [[d["decidida_em"], d["data_id"], d["setor_id"], d["tela"], "sim" if d["liberada"] else "nao",
                       vazio(d["decidida_por_hmac"]), vazio(d["origem"])] for d in decisoes]
            livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), linhas)}, base=base, token=token, sessao=sessao)
        _CACHE["livro"] = {"decisoes": decisoes, "lido_em": time.time(), "erro": ""}
    log.info("Telas por setor: %s mudança(s) no setor %s, por %s.", len(novas), setor_id,
             quem_email or "senha de administrador")
    return {"gravadas": len(novas), "liberadas": len(marcadas)}


# ── a leitura no caminho de cada clique: nunca prende a pessoa no banco ─────────────────────────────────────────────
# O portão lê os setores e as telas a cada clique de toda sessão do Fracttal (e o `_admin_em_dia` também). Os livros
# esperam até 60 s por pedido, e a leitura que falha não renova a cópia: com o banco lento, TODO clique ficaria preso
# até minutos, inclusive o do administrador. Então: cópia fresca, ela; cópia vencida, ela na hora e a releitura em
# segundo plano (uma de cada vez); sem cópia, lê agora com prazo curto, e a falha faz os cliques dos próximos ESPERA_S
# responderem "não consegui ler" sem ir ao banco.
PRAZO_S = 8
ESPERA_S = 30
_FUNDO: dict = {}
_TRAVA_FUNDO = threading.Lock()


class _Curta:
    """A sessão do banco com prazo curto: o clique espera no máximo PRAZO_S por pedido."""

    def __init__(self, sessao):
        self._s = sessao

    def get(self, *a, **k):
        k["timeout"] = min(float(k.get("timeout") or PRAZO_S), PRAZO_S)
        return self._s.get(*a, **k)


def limpar() -> None:
    """Esquece as cópias e as falhas (os testes; nada no servidor chama)."""
    _CACHE.clear()
    with _TRAVA_FUNDO:
        _FUNDO.clear()


def _em_fundo(chave: str, ler_de_novo) -> None:
    with _TRAVA_FUNDO:
        f = _FUNDO.setdefault(chave, {"rodando": False, "tentou_em": 0.0, "falhou_em": 0.0})
        if f["rodando"] or time.time() - f["tentou_em"] < ESPERA_S:
            return
        f["rodando"], f["tentou_em"] = True, time.time()

    def rodar():
        try:
            ler_de_novo()
        except Exception as e:   # noqa: BLE001 — a cópia velha segue valendo
            log.warning("Telas por setor: a releitura de %s em segundo plano falhou (%s).", chave, type(e).__name__)
        finally:
            with _TRAVA_FUNDO:
                _FUNDO[chave]["rodando"] = False
    threading.Thread(target=rodar, name=f"nexus-setor-{chave}", daemon=True).start()


def _no_clique(chave: str, cache: dict, ttl: float, ler_agora, ler_de_novo) -> dict:
    c = cache.get("livro")
    if c and c.get("lido_em"):
        if time.time() - c["lido_em"] >= ttl:
            _em_fundo(chave, ler_de_novo)
        return c
    with _TRAVA_FUNDO:
        f = _FUNDO.setdefault(chave, {"rodando": False, "tentou_em": 0.0, "falhou_em": 0.0})
        if time.time() - f["falhou_em"] < ESPERA_S:
            return {"setores": [], "decisoes": [], "lido_em": None, "erro": "o banco não respondeu há pouco"}
    r = ler_agora()
    if r.get("erro") and not r.get("lido_em"):
        with _TRAVA_FUNDO:
            _FUNDO[chave]["falhou_em"] = time.time()
    return r


def _setores_no_clique(base: str, sessao) -> dict:
    return _no_clique("setores", S._CACHE, S.TTL_S, lambda: S.ler(base, _Curta(sessao), forcar=True),
                      lambda: S.ler(base, sessao, forcar=True))


def _telas_no_clique(base: str, sessao) -> dict:
    return _no_clique("telas", _CACHE, TTL_S, lambda: ler(base, _Curta(sessao), forcar=True),
                      lambda: ler(base, sessao, forcar=True))


def escolhas_de_dono() -> dict[str, int | None]:
    """{torre/tela: setor_id ou None} dos relatórios cujo setor dono o administrador escolheu na Central de emissão
    (14/10/2026, `dono_relatorio.py`); o que não está aqui segue o `Tela.do_setor` do código. No caminho do clique, com a
    mesma cópia de 1 minuto e releitura em segundo plano das telas por setor; banco fora = só o padrão do código."""
    from . import dono_relatorio as DR
    try:
        base, sessao = _banco()
        d = _no_clique("donos", DR._CACHE, DR.TTL_S, lambda: DR.ler(base, _Curta(sessao), forcar=True),
                       lambda: DR.ler(base, sessao, forcar=True))
    except Exception:            # noqa: BLE001 — sem o endereço do banco (os testes de cada tela), por exemplo
        return {}
    return DR.vigentes(d.get("decisoes") or [])


# ── a pessoa do login ───────────────────────────────────────────────────────────────────────────────────────────────
def setor_de_cada_codigo(decisoes: list[dict]) -> dict[str, int | None]:
    """{pessoa_hmac: setor_id ou None} pela última decisão de cada pessoa do Fracttal. O mesmo código em duas pessoas do
    Fracttal (o mesmo e-mail em dois cadastros) fica com a decisão mais nova."""
    ultima = {}
    for d in sorted(decisoes or [], key=lambda x: x["decidida_em"]):
        ultima[d["fracttal_id"]] = d
    out: dict[str, int | None] = {}
    for d in sorted(ultima.values(), key=lambda x: x["decidida_em"]):
        if d.get("pessoa_hmac"):
            out[d["pessoa_hmac"]] = d["setor_id"]
    return out


def setor_da_pessoa(cfg, email: str, base: str, sessao) -> dict | None:
    """{"id", "nome"} do setor de agora da pessoa do login, ou None: sem setor, setor excluído, ou sem a
    NEXUS_PESSOA_HMAC (sem ela não há como achar a pessoa nas decisões). O banco nunca lido levanta erro: "não consegui
    ler" não é "sem setor"."""
    from ..cadastro.ligacao_campo import codigo_da_pessoa
    codigo = codigo_da_pessoa(cfg.get("NEXUS_PESSOA_HMAC"), email)
    if not codigo:
        return None
    st = _setores_no_clique(base, sessao)
    if st.get("erro") and not st.get("lido_em"):
        raise RuntimeError(f"setores ilegíveis no banco: {st['erro']}")
    sid = setor_de_cada_codigo(st["decisoes"]).get(codigo)
    setor = next((s for s in S.ativos(st["setores"]) if s["setor_id"] == sid), None) if sid else None
    if not setor:
        return None
    return {"id": setor["setor_id"], "nome": setor["nome"]}


def acesso() -> dict:
    """O que a sessão de agora vê, uma vez por pedido: {"tudo": bool, "telas": set, "setor": dict | None, "erro": str}.
    Administrador (de qualquer jeito) e o portão desligado: tudo. Fica guardado no próprio pedido, não no `g`: o `g` é
    do contexto da aplicação, que um contexto já aberto (o de um teste, um job) empresta a vários pedidos, e o acesso de
    uma pessoa vazaria para o pedido da outra."""
    if not has_request_context():
        return {"tudo": True, "telas": set(), "setor": None, "erro": ""}
    guardado = getattr(request, "_nexus_acesso", None)
    if guardado is not None:
        return guardado
    cfg = current_app.config
    if session.get("via") == "cliente" or em_modo_cliente():
        # o cliente (07/11/2026, `auth/clientes.py`): SEMPRE restrito, com o portão por setor ligado ou não; vê as telas
        # marcadas para o setor Clientes que recortam pelas usinas dele (Tela.do_cliente), e nenhuma outra. O
        # administrador no Modo cliente vê exatamente o mesmo
        request._nexus_acesso = r = _acesso_do_cliente()
        return r
    if em_modo_tecnico():
        # o administrador vê todas as telas do técnico, marcadas ou não: é como ele as confere antes de liberar
        request._nexus_acesso = r = _acesso_do_tecnico(tecnico_da_sessao() or {}, telas_do_tecnico_possiveis())
        return r
    r = {"tudo": True, "telas": set(), "setor": None, "erro": ""}
    if ligado(cfg) and session.get("logado") and not session.get("admin"):
        try:
            base, sessao = _banco()
            setor = setor_da_pessoa(cfg, _email(), base, sessao)
            # o Profissional de campo (28/12/2026): só a visão do técnico, sem o que o Radar e a Visão do gestor somam abaixo
            if setor and setor["id"] == SID.PROFISSIONAL_CAMPO:
                request._nexus_acesso = r = _acesso_do_profissional(setor)
                return r
            # quem está aprovado no Radar entra na Zeladoria (11/11/2026, na troca; `nexus/zeladoria/acesso.py`): sem
            # setor no Nexus, vale como do setor Zeladoria; com outro setor, ganha as telas da Zeladoria além das dele
            from ..zeladoria import acesso as ZA
            do_radar = ZA.aprovado(current_app, _email())
            if not setor and do_radar:
                setor = next(({"id": x["setor_id"], "nome": x["nome"]} for x in S.ativos(_setores_no_clique(base, sessao)
                              .get("setores") or []) if x["setor_id"] == SID.ZELADORIA),
                             {"id": SID.ZELADORIA, "nome": "Zeladoria"})
            if setor:
                d = _telas_no_clique(base, sessao)
                # erro só quando nunca houve leitura boa: com a cópia velha, vale ela
                # as marcas do setor, as telas que são DELE (Tela.do_setor) e a de fora de cada uma
                telas = telas_do_setor(setor, d["decisoes"])
                if do_radar:
                    telas = telas | ZA.telas(current_app)
                r = {"tudo": False, "telas": com_as_de_fora(telas), "setor": setor,
                     "erro": d["erro"] if not d.get("lido_em") else ""}
            else:
                r = {"tudo": False, "telas": set(), "setor": None, "erro": ""}
                # sem setor e executa em alguma usina: a visão do técnico (25/12/2026), se alguma tela dela está liberada
                d = _telas_no_clique(base, sessao)
                if not d.get("lido_em"):
                    r["erro"] = d.get("erro") or "não lido"
                do_tecnico = vigentes(d["decisoes"]).get(SID.TECNICOS, set()) & telas_do_tecnico_possiveis()
                if do_tecnico:
                    from ..campo import tecnicos
                    # com o próprio try, como o gestor abaixo: a falha daqui diz "não consegui ler" sem tirar a tela dele
                    try:
                        tec = tecnicos.tecnico_do_login(current_app, _email())
                        if tec:
                            r = _acesso_do_tecnico(tec, do_tecnico)
                    except Exception as e:   # noqa: BLE001 — só o tipo no log
                        log.warning("visão do técnico: não li os técnicos (%s)", type(e).__name__)
                        r["erro"] = type(e).__name__
            # a Visão do gestor (30/11/2026; Levi: "só vai aparecer para administradores e gestores de contrato"): não há
            # setor de gestor de contrato, então a marca de setor NUNCA dá a tela (sai das do setor) e só o gestor do
            # cadastro a ganha, pelo e-mail exato da ficha, numa lista já pronta na memória (`campo/gestores.py`: o
            # portão não espera o banco nem decifra pessoas; fria, responde "não"). Não abre o resto ao gestor sem setor
            from ..campo import gestores
            telas_g = set(r["telas"]) - {"campo/gestor"}
            # revisão final, 01/12/2026: o gancho tem o próprio try; antes, uma falha dele caía no except de fora e a
            # pessoa perdia TODO o acesso do setor. Agora falhar = só "sem a tela do gestor"
            try:
                if gestores.gestor_do_login(current_app, _email()):
                    telas_g.add("campo/gestor")
            except Exception as e:   # noqa: BLE001 — só o tipo no log (o e-mail é dado pessoal)
                log.warning("Visão do gestor: o gancho dos gestores falhou (%s)", type(e).__name__)
            r = dict(r, telas=telas_g)
        except Exception as e:   # noqa: BLE001 — sem saber o setor, fecha (a mensagem diz que é leitura, não falta de setor)
            r = {"tudo": False, "telas": set(), "setor": None, "erro": type(e).__name__}
    elif session.get("logado") and session.get("admin"):
        try:
            if ligado(cfg) and _email():
                r["setor"] = setor_da_pessoa(cfg, _email(), *_banco())
        except Exception:        # noqa: BLE001 — só o nome no topo
            pass
    request._nexus_acesso = r
    return r


def _sem_acento(texto) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if unicodedata.category(c) != "Mn").strip().lower()


def donos_do_codigo(tela) -> tuple[int, ...]:
    """Os setor_id dos setores donos de uma tela no código (`Tela.do_setor`: um ID ou uma tupla deles; 16/10/2026, o
    Gerar e o Quadro do PCM são do PCM e dos Responsáveis UFV). Pelo ID desde 04/11/2026 (`cadastro/setor_ids.py`)."""
    d = tela.do_setor
    return tuple(x for x in (d if isinstance(d, (tuple, list)) else (d,)) if x)


def das_do_setor(setor) -> set[str]:
    """As telas que são DO setor: quem é dele as vê sem marcar (13/10/2026, Levi, sobre os relatórios da Central de
    emissão: "Potência ativa faz parte da performance!" e "Esses dois são do setor performance"). Setor de outro nome
    não ganha nada; a marca em Base → Acessos segue valendo para ele.
    O dono é o que o administrador escolheu na Central (14/10/2026, `escolhas_de_dono`) e, sem escolha, o `Tela.do_setor`
    do código; os dois pelo setor_id (desde 04/11/2026 também o do código: renomear o setor não tira tela de ninguém).
    `setor` é o dict {"id", "nome"} da pessoa ou só o setor_id."""
    sid = setor.get("id") if isinstance(setor, dict) else setor
    if sid is None:
        return set()
    if sid == SID.PROFISSIONAL_CAMPO:            # só a visão do técnico: nem as telas "de todos" (o Mapa de equipe, os Contratos)
        return telas_do_tecnico_possiveis()
    escolhas = escolhas_de_dono()
    out = set()
    for t in current_app.extensions.get("nexus_torres", []):
        for s in t.telas:
            k = chave(t.id, s.id)
            if s.de_todos:
                out.add(k)
            elif k in escolhas:
                if escolhas[k] is not None and escolhas[k] == sid:
                    out.add(k)
            elif sid in donos_do_codigo(s):
                out.add(k)
    return out


def telas_do_setor(setor: dict, decisoes: list[dict]) -> set[str]:
    """As telas de um setor agora: as marcadas em Base › Acessos, mais as que são dele. O Profissional de campo não tem
    marca: as 39 que ele tinha até 28/12/2026 (zeladoria, chamados, HSEQ) seguem no livro e não valem."""
    dele = das_do_setor(setor)
    return dele if setor["id"] == SID.PROFISSIONAL_CAMPO else vigentes(decisoes).get(setor["id"], set()) | dele


def dono_de(torre_id: str, tela, escolhas: dict, setores: list[dict]) -> dict:
    """O dono de agora de um relatório, para a Central: {"setor_id" (None = nenhum), "nome", "escolhido" (a escolha da
    Central) ou False (o padrão do código, pelo setor_id), "padrao_id" (o do código)}. `setores` = os ativos ({setor_id,
    nome})."""
    k = chave(torre_id, tela.id)
    if k in escolhas:
        sid = escolhas[k]
        nome = next((s["nome"] for s in setores if s["setor_id"] == sid), "setor excluído" if sid is not None else "")
        return {"setor_id": sid, "nome": nome, "escolhido": True, "padrao_id": None}
    primeiro = (donos_do_codigo(tela) or (None,))[0]        # a Central mostra um dono: o primeiro do código
    s = next((s for s in setores if primeiro is not None and s["setor_id"] == primeiro), None)
    return {"setor_id": s["setor_id"] if s else None, "nome": s["nome"] if s else "", "escolhido": False,
            "padrao_id": primeiro}


def com_as_de_fora(telas: set[str]) -> set[str]:
    """As telas liberadas mais a de fora de cada uma (`Tela.dentro_de`, 13/10/2026): quem tem um relatório liberado vê a
    Central de emissão, que é por onde ele se abre, sem precisar marcá-la."""
    torres = {t.id: t for t in current_app.extensions.get("nexus_torres", [])}
    out = set(telas)
    # até a de fora de todas (09/12/2026): o Recoleta é de dentro da Coletas, que é de dentro da Validação de dados
    falta = list(telas)
    while falta:
        torre_id, _, tela_id = falta.pop().partition("/")
        decl = torres[torre_id].tela(tela_id) if torre_id in torres else None
        if decl and decl.dentro_de and chave(torre_id, decl.dentro_de) not in out:
            out.add(chave(torre_id, decl.dentro_de))
            falta.append(chave(torre_id, decl.dentro_de))
    # a que acompanha outras (`Tela.acompanha`) não é marca de ninguém: a gravada antes de 27/12/2026 não vale sozinha
    return {k for k in out if not acompanha(k)}


def acompanha(k: str) -> tuple[str, ...]:
    """As telas que a tela `k` mostra noutro formato (`Tela.acompanha`, o Nexus Pocket); vazio nas outras."""
    torre_id, _, tela_id = k.partition("/")
    return next((s.acompanha for t in current_app.extensions.get("nexus_torres", []) if t.id == torre_id
                 for s in t.telas if s.id == tela_id), ())


def tem_alguma(telas: set[str], de: tuple[str, ...]) -> bool:
    """A pessoa tem uma das telas de `de` ("torre/tela", ou "torre/" para qualquer uma da torre)?"""
    return any(t == d or (d.endswith("/") and t.startswith(d)) for t in telas for d in de)


def telas_do_email(cfg, email: str) -> set[str]:
    """As telas que o setor da pessoa de `email` dá, sem a sessão: para o pedido que chega de um site de fora com o passe
    do Nexus (a Gestão do SSO da zeladoria, 17/12/2026). Portão desligado, sem e-mail ou sem setor: vazio (no SSO, sem o
    portão ninguém ganha a Gestão pelo setor). Banco ilegível levanta erro."""
    if not ligado(cfg) or not email:
        return set()
    base, sessao = _banco()
    setor = setor_da_pessoa(cfg, email, base, sessao)
    if not setor:
        return set()
    d = _telas_no_clique(base, sessao)
    return com_as_de_fora(telas_do_setor(setor, d["decisoes"]))


def liberadas_do_menu() -> set[str] | None:
    """O que o menu mostra: None = tudo; senão o conjunto de `torre/tela` liberadas."""
    a = acesso()
    return None if a["tudo"] else set(a["telas"])


def _tela_do_caminho(caminho: str):
    """(torre_id, chave da tela ou None) de um caminho `/t/<torre>/...`; (None, None) fora das torres. A tela é a de id
    mais longo que casa (o "coletas/recoleta" da Performance tem barra no id)."""
    if not caminho.startswith("/t/"):
        return None, None
    partes = caminho[3:].split("/", 1)
    torre_id = partes[0]
    resto = partes[1] if len(partes) > 1 else ""
    torre = next((t for t in current_app.extensions.get("nexus_torres", []) if t.id == torre_id), None)
    if torre is None:
        return torre_id, None
    achadas = [s.id for s in torre.telas if resto == s.id or resto.startswith(s.id + "/")]
    return torre_id, (chave(torre_id, max(achadas, key=len)) if achadas else None)


# A página da OS da Engenharia (09/11/2026, Levi: "gostaria que essas mudanças feitas para essa tela fossem também para
# chamados, performance etc"): o Quadro da Performance e a tela do chamado de Garantias a abrem, e quem tem uma dessas
# telas abre a página e as rotas dela (classificar), sem ganhar o resto da Engenharia (o Quadro, a OS de ETM).
PAGINA_DA_OS = re.compile(r"^/t/engenharia/equipe/os/\d+(/[a-z_]+)?$")
TELAS_DA_PAGINA_DA_OS = ("engenharia/equipe", "performance/equipe", "chamados/garantias", "performance/etm")


def pode(caminho: str, telas: set[str]) -> bool:
    """O caminho abre para quem tem estas telas? A tela segue a marca dela (a que acompanha outras, a marca delas); o resto da
    torre (dados, sub-rotas), quem tem ao menos uma tela da torre; o OS Creator em /os/ (fora as ações /os/_nexus/), quem tem
    uma tela da torre OS; o resto, sim."""
    if caminho.startswith("/os/") and not caminho.startswith("/os/_nexus/"):
        return any(t.startswith("os/") for t in telas)
    if PAGINA_DA_OS.match(caminho):
        return any(t in telas for t in TELAS_DA_PAGINA_DA_OS)
    torre_id, tela = _tela_do_caminho(caminho)
    if torre_id is None or torre_id in TORRES_EXTINTAS:
        return True
    if tela:
        de = acompanha(tela)
        return tem_alguma(telas, de) if de else tela in telas
    return any(t.startswith(torre_id + "/") for t in telas)


# ── o setor dos clientes (07/11/2026) ─────────────────────────────────────────────────────────────────────────────
SETOR_CLIENTES = {"id": SID.CLIENTES, "nome": "Clientes"}
# o que o cliente abre fora das telas: entrar e sair, trocar o tema, a saúde e os arquivos estáticos. O Início leva à
# 1ª tela dele (a casca); nada mais da casca, das torres, do OS Creator ou das APIs
LIVRES_CLIENTE = frozenset({"auth.entrar", "auth.sair", "casca.tema", "casca.saude", "static", "casca.cliente_mes"})


# o Modo cliente (07/11/2026, Levi: "Ao clicar no nome deles [...] ter um 'Modo Cliente' aí aparecer um card [...] pedindo
# para escolher o cliente"; "No menu lateral também tem que ter 'sair do modo cliente'"): o administrador vê o Nexus como
# o cliente escolhido veria. As rotas de entrar, trocar e sair do modo (casca) passam pelo portão do cliente só nele
MODO_CLIENTE_ROTAS = frozenset({"casca.modo_cliente_entrar", "casca.modo_cliente_sair", "casca.modo_cliente_clientes"})


# o Início do cliente e os números dele (23/12/2026)
INICIO_DO_CLIENTE = frozenset({"casca.inicio", "torre_campo.cliente_inicio"})


def em_modo_cliente() -> bool:
    """O administrador está vendo o Nexus como um cliente? Só administrador: quem perde o acesso sai do modo."""
    return bool(has_request_context() and session.get("admin") and isinstance(session.get("modo_cliente"), dict))


def cliente_da_sessao():
    """O cliente_id que as telas do cliente recortam: o da conta do cliente, ou o do Modo cliente do administrador. Nunca
    o do endereço."""
    if not has_request_context():
        return None
    if session.get("via") == "cliente":
        return session.get("cliente_id")
    return session["modo_cliente"].get("id") if em_modo_cliente() else None


def visao_de_cliente() -> bool:
    """A sessão vê o Nexus como cliente (a conta do cliente ou o Modo cliente do administrador)?"""
    return cliente_da_sessao() is not None


def usinas_do_cliente() -> set[int] | None:
    """Os usina_id do cliente da sessão (o `cliente_id` da usina no cadastro); None quando a sessão não é de cliente.
    Toda tela da versão do cliente recorta por aqui (08/11/2026, Levi: "conforme for o cliente aparecerá as usinas só
    daquele cliente"). Sem o cadastro, conjunto vazio: fecha, nunca abre tudo."""
    cid = cliente_da_sessao()
    if cid is None:
        return None
    try:
        from ..campo import visao
        b = visao._Base()
    except Exception:            # noqa: BLE001 — sem o cadastro, nenhuma usina
        return set()
    alvo = D._id(cid)
    return {uid for uid, u in b.por_id.items() if D._id(u.get("cliente_id")) == alvo}


# o mês das telas do cliente (08/11/2026, Levi: "Gostaria que tivesse um filtro de mês!"; no topo, vale para todas)
MESES_ESCOLHA = 12
_NOMES_MES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
              "novembro", "dezembro")


def _mes_atual():
    from ..campo import visao
    hoje = visao._agora().date()
    return hoje.replace(day=1)


def meses_do_cliente() -> list[tuple[str, str]]:
    """[(AAAA-MM, "novembro de 2026")] dos últimos 12 meses, o atual primeiro."""
    d, out = _mes_atual(), []
    for _ in range(MESES_ESCOLHA):
        out.append((f"{d:%Y-%m}", f"{_NOMES_MES[d.month - 1]} de {d.year}"))
        d = (d - timedelta(days=1)).replace(day=1)
    return out


def mes_do_cliente():
    """O 1º dia do mês escolhido no topo (o atual, se nada foi escolhido ou o escolhido saiu da janela)."""
    escolhido = str(session.get("cliente_mes") or "") if has_request_context() else ""
    if escolhido in {k for k, _ in meses_do_cliente()}:
        return datetime.strptime(escolhido + "-01", "%Y-%m-%d").date()
    return _mes_atual()


def nome_do_mes(d) -> str:
    return f"{_NOMES_MES[d.month - 1]} de {d.year}"


def telas_do_cliente_possiveis() -> set[str]:
    """As telas que o setor Clientes PODE ver: as que recortam pelas usinas do cliente da sessão (Tela.do_cliente)."""
    return {chave(t.id, s.id) for t in current_app.extensions.get("nexus_torres", []) for s in t.telas if s.do_cliente}


def _acesso_do_cliente() -> dict:
    try:
        d = _telas_no_clique(*_banco())
        marcadas = vigentes(d["decisoes"]).get(SID.CLIENTES, set())
        erro = d["erro"] if not d.get("lido_em") else ""
    except Exception as e:   # noqa: BLE001 — sem saber as telas, fecha
        marcadas, erro = set(), type(e).__name__
    return {"tudo": False, "telas": marcadas & telas_do_cliente_possiveis(), "setor": dict(SETOR_CLIENTES),
            "erro": erro}


# ── a visão do técnico (25/12/2026) ───────────────────────────────────────────────────────────────────────────────
# Levi: o técnico entra no Nexus pelo computador e vê só as usinas dele. Vale para quem NÃO tem setor e executa em alguma
# usina (`campo/tecnicos.py`) e, desde 28/12/2026, para quem é do setor Profissional de campo (sempre com todas as telas); quem
# tem outro setor segue com o dele. As de quem não tem setor se marcam em Base › Acessos, em Técnicos sem setor, como as dos
# Clientes: sem nenhuma marcada, o técnico segue no "Sem setor", e nada muda para ele.
SETOR_TECNICOS = {"id": SID.TECNICOS, "nome": "Técnicos de campo"}
TORRE_TECNICO = "tecnico"
LIVRES_TECNICO = frozenset({"auth.entrar", "auth.sair", "casca.tema", "casca.saude", "static", "casca.janela_entrou"})
MODO_TECNICO_ROTAS = frozenset({"casca.modo_tecnico_entrar", "casca.modo_tecnico_sair", "casca.modo_tecnico_lista"})


def em_modo_tecnico() -> bool:
    """O administrador está vendo o Nexus como um técnico? Só administrador: quem perde o acesso sai do modo."""
    return bool(has_request_context() and session.get("admin") and isinstance(session.get("modo_tecnico"), dict))


def telas_do_tecnico_possiveis() -> set[str]:
    return {chave(t.id, s.id) for t in current_app.extensions.get("nexus_torres", []) for s in t.telas if s.do_tecnico}


def tecnico_da_sessao() -> dict | None:
    """{"pessoa_id", "nome"} de quem as telas do técnico recortam: a pessoa do login, ou a do Modo técnico do
    administrador. Nunca a do endereço. None = a sessão não é de técnico."""
    if not has_request_context():
        return None
    if em_modo_tecnico():
        m = session["modo_tecnico"]
        return {"pessoa_id": m.get("id"), "nome": m.get("nome") or ""} if m.get("id") else None
    return acesso().get("tecnico")


def visao_de_tecnico() -> bool:
    """A sessão vê o Nexus como técnico (o login dele ou o Modo técnico do administrador)?"""
    return tecnico_da_sessao() is not None


def usinas_do_tecnico() -> set[int]:
    """Os usina_id em que o técnico da sessão executa hoje. Sem técnico ou sem a leitura, conjunto vazio: fecha, nunca
    abre tudo."""
    t = tecnico_da_sessao()
    if not t:
        return set()
    from ..campo import tecnicos
    try:
        return tecnicos.usinas(current_app, t["pessoa_id"])
    except Exception:            # noqa: BLE001
        return set()


def _acesso_do_tecnico(tecnico: dict | None, telas: set[str], erro: str = "") -> dict:
    return {"tudo": False, "telas": telas & telas_do_tecnico_possiveis(), "setor": dict(SETOR_TECNICOS), "erro": erro,
            "tecnico": tecnico}


def _acesso_do_profissional(setor: dict) -> dict:
    """O setor Profissional de campo: as telas todas do técnico, como no Modo técnico, e nada mais (`so_tecnico`). Quem ainda
    não executa em usina nenhuma, ou não foi lido, fica sem tela: nunca cai no portão dos setores, que deixa passar o que não
    é de torre."""
    from ..campo import tecnicos
    tec, erro = None, ""
    try:
        tec = tecnicos.tecnico_do_login(current_app, _email())
    except Exception as e:       # noqa: BLE001 — só o tipo no log
        log.warning("profissional de campo: não li os técnicos (%s)", type(e).__name__)
        erro = type(e).__name__
    return dict(_acesso_do_tecnico(tec, telas_do_tecnico_possiveis() if tec else set(), erro), setor=setor, so_tecnico=True)


def portao_tecnico():
    """O portão do técnico: a torre dele (cada rota confere a pessoa e a usina), pela marca de cada tela, e o Início, que é
    a 1ª tela dele. O resto do Nexus, 403, sem dizer o que há atrás."""
    if request.endpoint in LIVRES_TECNICO or (request.endpoint or "").endswith(".static"):
        return None
    if request.endpoint in MODO_TECNICO_ROTAS and em_modo_tecnico():
        return None
    a = acesso()
    telas = a["telas"]
    if request.endpoint == "casca.inicio" and request.method in ("GET", "HEAD"):
        primeira = next((s.id for t in current_app.extensions.get("nexus_torres", []) if t.id == TORRE_TECNICO
                         for s in t.telas if chave(t.id, s.id) in telas), None)
        if primeira:
            from flask import redirect
            from ..prefixo import na_raiz
            return redirect(na_raiz(f"/t/{TORRE_TECNICO}/{primeira}"))
    torre_id, tela = _tela_do_caminho(request.path)
    if torre_id == TORRE_TECNICO and tela in telas:
        return None
    if not _quer_pagina():
        return jsonify(ok=False, erro="Fora do seu acesso."), 403
    # sem tela nenhuma, o motivo é a leitura ou a falta de usina, e não a tela fechada
    leitura = not telas and bool(a["erro"])
    return render_template("sem_setor.html", bloqueada=bool(telas), leitura=leitura, sem_usina=not telas and not leitura,
                           setor=a["setor"], tecnico=True), 403


def tem_inicio_do_cliente() -> bool:
    """O cliente da sessão tem o Início dele (23/12/2026, `campo/inicio_cliente.py`)? O mapa de lá é o status das usinas, que
    é do Comando: vale com ele, e sem ele o Início leva à 1ª tela, como antes."""
    return visao_de_cliente() and "campo/cliente" in acesso()["telas"]


def primeira_do_cliente() -> str | None:
    """O endereço da 1ª tela do cliente que não tem o Comando, na ordem do menu (o `/` leva até ela)."""
    telas = acesso()["telas"]
    for t in sorted(current_app.extensions.get("nexus_torres", []), key=lambda x: x.ordem):
        for s in t.telas:
            if chave(t.id, s.id) in telas:
                return f"/t/{t.id}/{s.id}"
    return None


def portao_cliente():
    """O portão do cliente: só a tela exata (nada do "resto da torre" que vale para os setores), e o Início dele (sem o
    Comando, a 1ª tela). O resto, 403 (página) ou JSON (dados), sem dizer o que há atrás."""
    if request.endpoint in LIVRES_CLIENTE or (request.endpoint or "").endswith(".static"):
        return None
    if request.endpoint in MODO_CLIENTE_ROTAS and em_modo_cliente():
        return None
    a = acesso()
    if tem_inicio_do_cliente() and request.method in ("GET", "HEAD") and request.endpoint in INICIO_DO_CLIENTE:
        return None
    if request.endpoint == "casca.inicio" and request.method == "GET":
        from flask import redirect
        from ..prefixo import na_raiz
        primeira = primeira_do_cliente()
        if primeira:
            return redirect(na_raiz(primeira))
        return render_template("sem_setor.html", bloqueada=True, setor=a["setor"], cliente=True), 403
    _torre, tela = _tela_do_caminho(request.path)
    # só o endereço EXATO da tela (as sub-rotas dela, como /t/campo/rondas/usina/<id>, são da Grid), e o cartão da OS só
    # leitura, que mora debaixo da Visão do cliente (08/11/2026)
    exato = request.path.rstrip("/") == f"/t/{tela}" or (tela == "campo/cliente"
                                                          and request.path.startswith("/t/campo/cliente/os/"))
    if tela and exato and tela in a["telas"] and request.method in ("GET", "HEAD"):
        return None
    # a barra lateral da ronda e as fotos dela (22/12/2026) moram debaixo da Visão do cliente e valem com as Rondas; a rota
    # confere a usina (cliente_tela._ronda_do_cliente)
    if (request.path.startswith("/t/campo/cliente/ronda/") and "campo/rondas" in a["telas"]
            and request.method in ("GET", "HEAD")):
        return None
    if not _quer_pagina():
        return jsonify(ok=False, erro="Fora do seu acesso."), 403
    return render_template("sem_setor.html", bloqueada=True, setor=a["setor"], cliente=True), 403


def _quer_pagina() -> bool:
    from . import quer_pagina
    return quer_pagina()


ENDPOINTS_DO_GESTOR = frozenset({"torre_campo.gestor", "torre_campo.gestor_semana", "torre_campo.gestor_ofensor",
                                 "torre_campo.gestor_relatorio_pdf", "torre_campo.gestor_relatorio_xlsx"})


def portao():
    """O portão por setor, depois do login (`instalar_portao`): None = segue; senão a resposta."""
    cfg = current_app.config
    if not ligado(cfg) or not session.get("logado") or session.get("admin"):
        return None
    if request.endpoint in LIVRES_TECNICO or (request.endpoint or "").endswith(".static"):
        return None                              # livre para todos, sem ler o setor (os arquivos da página passam por aqui)
    a = acesso()
    if a["tudo"]:
        return None
    # o Profissional de campo antes de tudo (28/12/2026): nem as livres dos setores (a volta à Gestão do SSO dos
    # fornecedores, a busca do menu, a Personalização) nem a Visão do gestor
    if a.get("so_tecnico"):
        return portao_tecnico()
    if request.endpoint in LIVRES:
        return None if not a.get("tecnico") else portao_tecnico()
    # a Visão do gestor decide sozinha (30/11/2026): não é de setor nenhum, e quem leva 403 deve ler a regra dela ("é dos
    # administradores e dos gestores de contrato"), não "tela não liberada para o seu setor" nem "sem setor"
    # revisão final, 01/12/2026: valia só o endpoint da página; a gaveta, o ofensor e os dois relatórios do gestor sem setor
    # caíam em "Sem setor". Cada rota confere `quem_ve_o_gestor()` (403 com a regra), então abrir os cinco não alarga nada
    if request.endpoint in ENDPOINTS_DO_GESTOR:
        return None
    if a.get("tecnico"):
        return portao_tecnico()
    if not a["setor"]:
        if not _quer_pagina():
            return jsonify(ok=False, erro="Sem setor, fale com o responsável."), 403
        return render_template("sem_setor.html", leitura=bool(a["erro"])), 403
    # as telas do setor esquentam por trás (pre_carga.py: no 1º pedido depois do login e a cada 2 min de uso)
    from . import pre_carga
    pre_carga.lembrar(a["telas"])
    if pode(request.path, a["telas"]):
        return None
    # sem ler as telas do setor no banco (nunca leu), a mensagem é de leitura, não de tela fechada
    leitura = bool(a["erro"])
    if not _quer_pagina():
        return jsonify(ok=False, erro="Não consegui ler as telas do seu setor agora." if leitura
                       else "Esta tela não está liberada para o seu setor."), 403
    return render_template("sem_setor.html", bloqueada=not leitura, leitura=leitura, setor=a["setor"]), 403
