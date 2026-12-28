"""As demandas entre setores (12/11/2026, Levi: "os setores consigam conversar entre si sem ter que especificamente criar
um OS"): a gravação e a leitura do livro `nexus_demandas`. A regra (prazo, situação, avisos) mora em `demandas_regras.py`;
o desenho aprovado, em docs/superpowers/specs/2026-11-12-demandas-entre-setores-design.md.

O Nexus é a FONTE. Quatro abas, todas só acrescentam (registradas no catálogo antes da 1ª gravação, regra 10):
- `dim_tema`: 1 versão de 1 tema de 1 setor (vale a última por `tema_id`): o setor, o prazo em dias úteis, se está em uso;
- `fato_demanda`: 1 demanda aberta: quem pediu e quem recebe por código, o setor de cada um, o tema, o prazo do tema na
  hora e a OS (o número);
- `fato_demanda_usina`: 1 usina de 1 demanda;
- `fato_evento_demanda`: 1 passo de 1 demanda (em análise, pediu informação, informou, respondeu, devolveu, concluiu);
  desde 13/11/2026 com a OS atrelada naquela mensagem (`os`, a coluna no fim; vazia no passo sem OS).

O banco tem leitura aberta: em claro só IDs, códigos e números; o nome do tema, o título, a descrição, os nomes das
pessoas, os textos dos passos e os nomes dos anexos vão cifrados (o Cofre, a chave do cadastro), cada um amarrado à
linha dele. Os anexos ficam no disco do servidor (a pasta de dados do Nexus, `demandas/<id>/`), com nome neutro, pela
regra das Sugestões. As abas vão juntas a cada gravação, sobre o livro relido do banco, uma gravação por vez.
"""
import json
import re
import shutil
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from flask import current_app

from ..cadastro import setor_ids as SID
from ..dados import livros
from ..dados.conexao import banco as _banco
from . import demandas_regras as R
from . import temas_padrao as TP

LIVRO, NOME_LIVRO = "nexus_demandas", "Nexus · demandas entre setores"
ABA_TEMA, ABA_DEMANDA, ABA_USINA, ABA_EVENTO = "dim_tema", "fato_demanda", "fato_demanda_usina", "fato_evento_demanda"
CAB_TEMA = ("id", "tema_id", "registrado_em", "data_id", "setor_id", "prazo_dias_uteis", "ativo", "pessoa_id",
            "pessoa_hmac", "dados_cifrados")
CAB_DEMANDA = ("demanda_id", "registrado_em", "data_id_criacao", "de_hmac", "de_pessoa_id", "de_setor_id", "para_hmac",
               "para_pessoa_id", "para_setor_id", "tema_id", "prazo_dias_uteis", "os", "dados_cifrados")
CAB_USINA = ("id", "demanda_id", "usina_id")
# a `os` no fim (13/11/2026, Levi: "no meio das mensagens as pessoas podem atrelar OSs"): o número da OS atrelada naquele
# passo; os passos de antes ficam com ela vazia
CAB_EVENTO = ("id", "demanda_id", "evento", "registrado_em", "data_id", "pessoa_id", "pessoa_hmac", "dados_cifrados",
              "os")
ABAS = ((ABA_TEMA, CAB_TEMA), (ABA_DEMANDA, CAB_DEMANDA), (ABA_USINA, CAB_USINA), (ABA_EVENTO, CAB_EVENTO))
# os ids: a letra do que é e 11 hexadecimais (a API do banco infere o tipo da coluna: só algarismos voltaria número)
ID_DEMANDA = re.compile(r"d[0-9a-f]{11}")
ID_EVENTO = re.compile(r"e[0-9a-f]{11}")
ID_TEMA = re.compile(r"m[0-9a-f]{11}")
ID_VERSAO = re.compile(r"v[0-9a-f]{11}")
TEMA_MAX, TITULO_MAX, TEXTO_MAX, PASSO_MAX = 60, 120, 4000, 2000
PRAZO_MIN, PRAZO_MAX = 1, 30
TTL_S = 60
CHAVES = ("NEXUS_CHAVE_CADASTRO", "NEXUS_PESSOA_HMAC", "GRIDCO_SQL_TOKEN")
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_CACHE: dict = {}
# quem faz cada passo, e em que situação ele vale (o resto é recusado com o texto da tela)
PASSOS = {
    "em_analise": ("recebe", ("nova", "devolvida")),
    "pediu_informacao": ("recebe", ("nova", "em_analise", "devolvida")),
    "respondeu": ("recebe", ("nova", "em_analise", "devolvida")),
    "informou": ("pediu", ("aguardando",)),
    "concluiu": ("pediu", ("finalizada",)),
    "devolveu": ("pediu", ("finalizada",)),
}
COM_TEXTO = ("pediu_informacao", "respondeu", "informou", "devolveu")
ROTULO_PASSO = {"em_analise": "colocou em análise", "pediu_informacao": "pediu uma informação",
                "informou": "respondeu ao pedido de informação", "respondeu": "respondeu e finalizou",
                "devolveu": "devolveu", "concluiu": "concluiu"}
# O desligamento programado (05/12/2026, a sugestão se43a2e7f3b1 de 10/11: "Fluxo de solicitação de abertura de chamados
# para desligamentos programados, vindo do PCM para o COS, e a devolutiva do COS com a confirmação de data e numero da
# solicitação junto a concessionaria"): o tema com este nome (o padrão do COS, `temas_padrao`, ou um que o setor criou com
# o mesmo nome) pede, na abertura, a usina e a data e a hora desejadas e, no "Responder e finalizar", a data e a hora
# confirmadas e o protocolo da concessionária. Os três vão no cifrado (o da demanda e o do passo), sem coluna nova: a API
# do banco infere o tipo da coluna, e o protocolo só de algarismos viraria número e perderia o zero da frente
TEMA_DESLIGAMENTO = "desligamento programado"
PROTOCOLO_MAX = 40


def passos_validos(demanda: dict, eventos: list[dict]) -> list[dict]:
    """Os passos que valem: o evento conhecido, de quem tem o papel dele (quem recebeu ou quem pediu). Uma linha posta no
    banco por fora, com outro código, não muda a situação (revisão de 12/11/2026)."""
    dono = {"recebe": _txt(demanda.get("para_hmac")).lower(), "pediu": _txt(demanda.get("de_hmac")).lower()}
    return [e for e in eventos if _txt(e.get("evento")) in PASSOS
            and _txt(e.get("pessoa_hmac")).lower() == dono[PASSOS[_txt(e.get("evento"))][0]]]


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê, para a tela mostrar."""


_GERACAO = [0]


def limpar() -> None:
    """Esquece a cópia. A geração sobe: a leitura que começou antes (por trás, ou noutra thread) não guarda o livro de
    antes da gravação (revisão de 12/11/2026: quem acabou de abrir a demanda não a via e reenviava)."""
    _GERACAO[0] += 1
    _CACHE.clear()


def novo_id(letra: str = "d") -> str:
    return letra + uuid.uuid4().hex[:11]


def faltam_chaves() -> list[str]:
    return [k for k in CHAVES if not current_app.config.get(k)]


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _int(v) -> int | None:
    try:
        return int(float(str(v).strip()))
    except (TypeError, ValueError):
        return None


def _agora_iso() -> tuple[str, int]:
    agora = datetime.now(timezone.utc)
    return (agora.strftime("%Y-%m-%dT%H:%M:%S.") + f"{agora.microsecond // 1000:03d}Z",
            int(agora.astimezone(_BRT).strftime("%Y%m%d")))


def _cofre():
    chave = current_app.config.get("NEXUS_CHAVE_CADASTRO")
    if not chave:
        raise Recusada("Este Nexus não tem a chave do cadastro (NEXUS_CHAVE_CADASTRO): sem ela o texto não vai cifrado")
    from ..cadastro.cifra import Cofre
    return Cofre(chave)


def _ctx(aba: str, l: dict) -> str:
    """A cifra amarra o texto à linha: mudar a linha no banco perde o texto, em vez de levá-lo para outra."""
    if aba == ABA_TEMA:
        return f"banco/demandas/tema/{_txt(l.get('id'))}/{_txt(l.get('tema_id'))}/{_txt(l.get('setor_id'))}"
    if aba == ABA_DEMANDA:
        return (f"banco/demandas/{_txt(l.get('demanda_id'))}/{_txt(l.get('de_hmac'))}/{_txt(l.get('para_hmac'))}/"
                f"{_txt(l.get('para_setor_id'))}")
    return f"banco/demandas/evento/{_txt(l.get('id'))}/{_txt(l.get('demanda_id'))}/{_txt(l.get('evento'))}"


def _decifrar(cofre, aba: str, l: dict) -> dict:
    if not cofre or not l.get("dados_cifrados"):
        return {}
    try:
        return json.loads(cofre.decifrar(l["dados_cifrados"], _ctx(aba, l)))
    except Exception:            # noqa: BLE001 — linha mexida no banco ou chave trocada: fica sem o texto
        return {}


def _quem(usuario) -> dict:
    """Quem está fazendo: o código do e-mail do login (a senha de administrador não diz quem é a pessoa)."""
    email = str((usuario or {}).get("email") or "").strip().lower()
    if not email:
        raise Recusada("Entre com o seu login (Microsoft ou Fracttal): a senha de administrador não diz quem é a pessoa")
    from ..cadastro.ligacao_campo import codigo_da_pessoa
    cfg = current_app.config
    codigo = codigo_da_pessoa(cfg.get("NEXUS_PESSOA_HMAC"), email)
    if not codigo:
        raise Recusada("Este Nexus não tem a chave do código da pessoa (NEXUS_PESSOA_HMAC)")
    if not cfg.get("GRIDCO_SQL_TOKEN"):
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN)")
    nome = " ".join(str((usuario or {}).get("nome") or "").split()) or email
    pid = None
    try:
        from ..campo import visao
        pid = visao.pessoa_do_login(email, nome)
    except Exception:            # noqa: BLE001 — sem cadastro: fica o código do e-mail (regra 4: não liga = vazio)
        pid = None
    return {"email": email, "nome": nome, "hmac": codigo.lower(), "pessoa_id": pid}


# ── o livro ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _ler_abas() -> dict:
    """As quatro abas. Conferidas com o /api/workbooks (achado 6 da revisão de 05/11/2026): a listagem que omite o livro
    por um instante levanta `LeituraIncompleta`, e a tela diz que não leu, em vez de mostrar "nenhuma demanda"."""
    base, sessao = _banco()
    a = livros.abas_conferidas(base, sessao, LIVRO, ())
    return {aba: (livros._linhas(base, sessao, a[aba]) if a.get(aba) else []) for aba, _cab in ABAS}


def _publicar(tabelas: dict) -> None:
    """As abas juntas (livro que só cresce não grava sem uma aba que o banco tem). A aba ainda vazia só entra depois da
    1ª linha dela."""
    base, sessao = _banco()
    saida = {aba: (list(cab), [[l.get(c) for c in cab] for l in tabelas.get(aba) or []])
             for aba, cab in ABAS if tabelas.get(aba)}
    try:
        livros.publicar(LIVRO, NOME_LIVRO, saida, base=base, token=current_app.config["GRIDCO_SQL_TOKEN"],
                        sessao=sessao)
    finally:
        limpar()


def ler(forcar: bool = False) -> dict:
    """{"temas", "demandas", "usinas", "eventos", "lido_em", "erro"}, guardado por 1 minuto. Leitura que falha devolve a
    última boa com o erro."""
    agora = time.time()
    g = _CACHE.get("livro")
    if g and not forcar and agora - g["lido_em"] < TTL_S:
        return g
    geracao = _GERACAO[0]
    try:
        t = _ler_abas()
    except Exception as ex:      # noqa: BLE001 — banco fora, rede: a tela diz e segue
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        return dict(g, erro=erro) if g else {"temas": [], "demandas": [], "usinas": [], "eventos": [], "lido_em": None,
                                             "erro": erro}
    lido = {"temas": t[ABA_TEMA], "demandas": t[ABA_DEMANDA], "usinas": t[ABA_USINA], "eventos": t[ABA_EVENTO],
            "lido_em": agora, "erro": ""}
    if geracao == _GERACAO[0]:
        _CACHE["livro"] = lido
    return lido


def copia() -> dict | None:
    """Só a cópia guardada, sem esperar o banco (o sininho de toda página): velha, relê por trás; sem cópia (o Nexus
    acabou de subir), começa a leitura por trás e devolve None, e a página abre sem o número. Nos testes, lê na hora."""
    if current_app.config.get("TESTING"):
        return ler()
    g = _CACHE.get("livro")
    if not g or time.time() - g["lido_em"] >= TTL_S:
        from ..auth import setor_telas as ST
        app = current_app._get_current_object()

        def reler():
            with app.app_context():
                ler(forcar=True)
        ST._em_fundo("demandas", reler)
    return g


def contas_do_setor(setor_id: int, hoje: date | None = None) -> dict | None:
    """Quantas demandas PARA o setor estão abertas, vencem até amanhã e estão vencidas, pela cópia e só pelos campos em
    claro (nada é decifrado): o número do Início do setor (Performance, 12/12/2026, Levi: "demandas para performance ali
    na caixa de entrada"). As contas são as da faixa de filtros da aba "Do meu setor" (`_passa`). None sem a cópia (o
    Nexus acabou de subir): quem chama diz que ainda está lendo, não mostra zero."""
    lido = copia()
    if not lido:
        return None
    hoje = hoje or datetime.now(_BRT).date()
    eventos: dict[str, list[dict]] = {}
    for e in lido["eventos"]:
        eventos.setdefault(_txt(e.get("demanda_id")), []).append(e)
    lst = []
    for l in lido["demandas"]:
        did = _txt(l.get("demanda_id"))
        if not ID_DEMANDA.fullmatch(did) or _int(l.get("para_setor_id")) != int(setor_id):
            continue
        lst.append({"estado": R.estado(l, passos_validos(l, eventos.get(did, [])), _int(l.get("prazo_dias_uteis")) or 0,
                                       hoje)})
    return {k: sum(1 for d in lst if _passa(d, k)) for k in ("abertas", "vencem", "vencidas")}


def avisos_do_sino(meu_hmac: str, meu_setor: int | None, hoje: date | None = None) -> list[dict]:
    """Os avisos do sininho (demandas_regras.avisos) pela cópia: a situação de cada demanda sai dos ids e dos passos, em
    claro; só as que viram aviso são decifradas (o título e quem pediu)."""
    lido = copia()
    if not lido or not (meu_hmac or meu_setor is not None):
        return []
    hoje = hoje or datetime.now(_BRT).date()
    eventos: dict[str, list[dict]] = {}
    for e in lido["eventos"]:
        eventos.setdefault(_txt(e.get("demanda_id")), []).append(e)
    base, por = [], {}
    for l in lido["demandas"]:
        did = _txt(l.get("demanda_id"))
        if not ID_DEMANDA.fullmatch(did):
            continue
        d = {"demanda_id": did, "para_hmac": _txt(l.get("para_hmac")).lower(), "de_hmac": _txt(l.get("de_hmac")).lower(),
             "para_setor_id": _int(l.get("para_setor_id")),
             "estado": R.estado(l, passos_validos(l, eventos.get(did, [])), _int(l.get("prazo_dias_uteis")) or 0,
                                hoje)}
        base.append(d)
        por[did] = l
    av = R.avisos(base, (meu_hmac or "").lower(), meu_setor, hoje)
    try:
        cofre = _cofre()
    except Recusada:
        cofre = None
    for a in av:
        dados = _decifrar(cofre, ABA_DEMANDA, por[a["demanda_id"]])
        a.update(titulo_curto=_txt(dados.get("titulo")), de_nome=_txt(dados.get("de_nome")),
                 para_nome=_txt(dados.get("para_nome")))
    return av


def por_os(hoje: date | None = None) -> dict:
    """{nº da OS: {"abertas", "vencidas", "respondidas", "prazo"}} das demandas que citam a OS na abertura, pela cópia
    (sem esperar o banco; sem cópia, {}). É o selo do cartão do quadro de Garantias (24/11/2026): a situação e o prazo
    da demanda do chamado, sem decifrar nada."""
    lido = copia()
    if not lido:
        return {}
    hoje = hoje or datetime.now(_BRT).date()
    eventos: dict[str, list[dict]] = {}
    for e in lido["eventos"]:
        eventos.setdefault(_txt(e.get("demanda_id")), []).append(e)
    out: dict[int, dict] = {}
    for l in lido["demandas"]:
        did, os_n = _txt(l.get("demanda_id")), _int(l.get("os"))
        if not os_n or not ID_DEMANDA.fullmatch(did):
            continue
        e = R.estado(l, passos_validos(l, eventos.get(did, [])), _int(l.get("prazo_dias_uteis")) or 0, hoje)
        c = out.setdefault(os_n, {"abertas": 0, "vencidas": 0, "respondidas": 0, "prazo": None})
        if e["aberta"]:
            c["abertas"] += 1
            c["vencidas"] += 1 if e["vencida"] else 0
            if e["prazo"] and (c["prazo"] is None or e["prazo"] < c["prazo"]):
                c["prazo"] = e["prazo"]
        elif e["situacao"] in ("finalizada", "concluida"):
            c["respondidas"] += 1
    return out


# ── os temas do setor ────────────────────────────────────────────────────────────────────────────────────────────────
def _temas_de(linhas: list[dict], cofre) -> dict[str, dict]:
    """{tema_id: a última versão}, com o nome decifrado."""
    out = {}
    for l in linhas:
        tid = _txt(l.get("tema_id"))
        if not ID_TEMA.fullmatch(tid):
            continue
        out[tid] = {"tema_id": tid, "setor_id": _int(l.get("setor_id")), "prazo_dias_uteis": _int(l.get("prazo_dias_uteis")),
                    "ativo": _txt(l.get("ativo")).lower() in ("1", "sim", "true")}
        dd = _decifrar(cofre, ABA_TEMA, l)
        # a área do setor (14/11/2026: "Chamados", dentro da Performance), no cifrado junto do nome: sem coluna nova
        out[tid].update(nome=_txt(dd.get("nome")), area=_txt(dd.get("area")))
        out[tid]["desligamento"] = eh_desligamento(out[tid]["nome"])
    return out


def temas(setor_id: int | None = None, so_ativos: bool = True, lido: dict | None = None) -> list[dict]:
    """Os temas (os ativos, por padrão), de um setor ou de todos. `lido`: a leitura do livro que quem chama já tem (a
    janela da usina, pela cópia: 01/12/2026)."""
    try:
        cofre = _cofre()
    except Recusada:
        cofre = None
    ts = [t for t in _temas_de((lido or ler())["temas"], cofre).values()
          if (setor_id is None or t["setor_id"] == setor_id) and (t["ativo"] or not so_ativos)]
    return sorted(ts, key=lambda t: (t["setor_id"] or 0, t["nome"].lower()))


def salvar_tema(setor_id: int, nome: str, prazo_dias_uteis, usuario: dict, tema_id: str | None = None,
                ativo: bool = True, novo: str | None = None, area: str | None = None) -> dict:
    """Uma versão nova do tema (o novo, a troca do nome ou do prazo, desativar). O nome tem de 1 a 60 caracteres e o
    prazo, de 1 a 30 dias úteis."""
    nome = " ".join(str(nome or "").split())
    if not nome or len(nome) > TEMA_MAX:
        raise Recusada(f"O tema precisa de um nome, até {TEMA_MAX} caracteres")
    prazo = _int(prazo_dias_uteis)
    if prazo is None or not PRAZO_MIN <= prazo <= PRAZO_MAX:
        raise Recusada(f"O prazo é de {PRAZO_MIN} a {PRAZO_MAX} dias úteis")
    if _int(setor_id) is None:
        raise Recusada("Escolha o setor do tema")
    quem = _quem(usuario)
    cofre = _cofre()
    tid = _txt(tema_id)
    with _TRAVA:
        t = _ler_abas()
        if tid and not any(_txt(l.get("tema_id")) == tid for l in t[ABA_TEMA]):
            raise Recusada("Não achei esse tema: recarregue a página")
        if tid:
            atual = _temas_de(t[ABA_TEMA], cofre).get(tid) or {}
            if atual.get("setor_id") != _int(setor_id):
                raise Recusada("Esse tema é de outro setor")
            if area is None:
                area = atual.get("area") or ""          # a troca do nome ou do prazo não tira o tema da área
        if not tid and ID_TEMA.fullmatch(_txt(novo)):
            # o `novo_id` do formulário do tema novo: o 2º envio (o duplo clique) acha o tema e não grava outro
            ja = _temas_de(t[ABA_TEMA], cofre).get(_txt(novo))
            if ja:
                return {k: ja[k] for k in ("tema_id", "nome", "prazo_dias_uteis", "ativo", "setor_id")}
            tid = _txt(novo)
        tid = tid or novo_id("m")
        registrado, data_id = _agora_iso()
        linha = {"id": novo_id("v"), "tema_id": tid, "registrado_em": registrado, "data_id": data_id,
                 "setor_id": _int(setor_id), "prazo_dias_uteis": prazo, "ativo": "sim" if ativo else "não",
                 "pessoa_id": quem["pessoa_id"], "pessoa_hmac": quem["hmac"]}
        area = " ".join(str(area or "").split())[:TEMA_MAX]
        linha["dados_cifrados"] = cofre.cifrar(json.dumps({"nome": nome, "quem": quem["nome"], "area": area},
                                                          ensure_ascii=False), _ctx(ABA_TEMA, linha))
        t[ABA_TEMA] = t[ABA_TEMA] + [linha]
        _publicar(t)
    return {"tema_id": tid, "nome": nome, "prazo_dias_uteis": prazo, "ativo": ativo, "setor_id": _int(setor_id),
            "area": area}


def criar_temas_padrao(setores: list[dict], usuario: dict) -> list[dict]:
    """Os temas padrão que faltam (`temas_padrao.para_criar`), numa gravação só: o livro relido uma vez e publicado uma
    vez (um tema por vez seriam dezenas de gravações). O código de cada um é fixo: rodar de novo não duplica."""
    from . import temas_padrao as TP
    quem = _quem(usuario)
    cofre = _cofre()
    with _TRAVA:
        t = _ler_abas()
        faltam = TP.para_criar(setores, list(_temas_de(t[ABA_TEMA], cofre).values()))
        if not faltam:
            return []
        registrado, data_id = _agora_iso()
        novas = []
        for x in faltam:
            linha = {"id": novo_id("v"), "tema_id": x["tema_id"], "registrado_em": registrado, "data_id": data_id,
                     "setor_id": x["setor_id"], "prazo_dias_uteis": x["prazo_dias_uteis"], "ativo": "sim",
                     "pessoa_id": quem["pessoa_id"], "pessoa_hmac": quem["hmac"]}
            linha["dados_cifrados"] = cofre.cifrar(json.dumps({"nome": x["nome"], "quem": quem["nome"], "area": x["area"]},
                                                              ensure_ascii=False), _ctx(ABA_TEMA, linha))
            novas.append(linha)
        t[ABA_TEMA] = t[ABA_TEMA] + novas
        _publicar(t)
    return faltam


# ── quem é quem e as OS da usina ─────────────────────────────────────────────────────────────────────────────────────
def pessoas_com_setor() -> list[dict]:
    """[{hmac, nome, setor_id, setor_nome}]: as pessoas do Nexus com setor ativo (as decisões de Base → Acessos → Pessoas
    e setores), com o nome do pessoal do Fracttal. Sem o nome, a pessoa não entra (não há como escolhê-la). O Profissional de
    campo fica fora: ele recebe como técnico (`tecnicos_que_recebem`), que é onde ele lê."""
    from ..auth import setor_telas as ST
    from ..cadastro import fracttal_pessoal as FP
    from ..cadastro import setores as S
    st = ST._setores_no_clique(*_banco())
    ativos = {s["setor_id"]: s["nome"] for s in S.ativos(st.get("setores") or [])}
    nomes = {p["id"]: p["nome"] for p in (FP.ler_pessoal().get("pessoas") or []) if p.get("id") is not None}
    ultima = {}
    for d in sorted(st.get("decisoes") or [], key=lambda x: x["decidida_em"]):
        ultima[d["fracttal_id"]] = d
    out, vistos = [], set()
    for fid, d in ultima.items():
        h, sid = _txt(d.get("pessoa_hmac")).lower(), d.get("setor_id")
        if not h or sid not in ativos or sid == SID.PROFISSIONAL_CAMPO or h in vistos or not nomes.get(fid):
            continue
        vistos.add(h)
        out.append({"hmac": h, "nome": nomes[fid], "setor_id": sid, "setor_nome": ativos[sid]})
    return sorted(out, key=lambda p: p["nome"].lower())


def tecnicos_que_recebem() -> list[dict]:
    """Os técnicos de campo que podem receber demanda (25/12/2026; Levi: "o técnico conseguir receber caixa de entrada
    vindo do supervisor dele"), no formato de `pessoas_com_setor`: quem executa em alguma usina e tem e-mail na ficha, do setor
    Profissional de campo ou sem setor (com outro setor, a pessoa já está na outra lista). O sem setor só entra com a Caixa
    de entrada marcada para ele em Base › Acessos: antes disso a demanda iria a quem não tem onde ler."""
    from ..auth import setor_telas as ST
    from ..cadastro import setores as S
    from ..campo import tecnicos as TC
    st = ST._setores_no_clique(*_banco())
    do_campo = {c.lower() for c, sid in ST.setor_de_cada_codigo(st.get("decisoes") or []).items()
                if sid == SID.PROFISSIONAL_CAMPO and any(s["setor_id"] == sid for s in S.ativos(st.get("setores") or []))}
    sem_setor = "tecnico/caixa" in ST.vigentes(ST._telas_no_clique(*_banco()).get("decisoes") or []).get(SID.TECNICOS, set())
    if not do_campo and not sem_setor:
        return []
    com_setor = {p["hmac"] for p in pessoas_com_setor()}
    out = []
    for t in TC.lista(current_app):
        h = TC.codigo(current_app, t["id"]).lower()
        if h in do_campo or (h and sem_setor and h not in com_setor):
            out.append({"hmac": h, "nome": t["nome"], "setor_id": SID.TECNICOS, "setor_nome": ST.SETOR_TECNICOS["nome"]})
    return out


def temas_para_tecnico(meu_setor: int | None) -> list[dict]:
    """Os temas da demanda a um técnico: os do setor de quem manda. Setor sem tema próprio (ou o administrador sem setor)
    usa os da Supervisão Campo, que já são o que se pede ao campo. O desligamento programado é pedido ao COS e fica fora."""
    todos = [t for t in temas() if not t.get("area") and not t.get("desligamento")]
    return ([t for t in todos if t["setor_id"] == meu_setor and meu_setor is not None]
            or [t for t in todos if t["setor_id"] == SID.SUPERVISAO_CAMPO])


def esperam(meu_hmac: str, hoje: date | None = None) -> int:
    """Quantas demandas esperam a pessoa (a vez é de quem recebeu), pela cópia e sem decifrar nada: o número da Caixa de
    entrada no menu do técnico. Sem a cópia, 0: nenhuma página espera o banco."""
    lido, cod = copia(), (meu_hmac or "").lower()
    if not lido or not cod:
        return 0
    hoje = hoje or datetime.now(_BRT).date()
    eventos: dict[str, list[dict]] = {}
    for e in lido["eventos"]:
        eventos.setdefault(_txt(e.get("demanda_id")), []).append(e)
    return sum(1 for l in lido["demandas"] if _txt(l.get("para_hmac")).lower() == cod
               and R.estado(l, passos_validos(l, eventos.get(_txt(l.get("demanda_id")), [])),
                            _int(l.get("prazo_dias_uteis")) or 0, hoje)["situacao"] in R.ABERTAS)


def os_das_usinas(usina_ids) -> list[dict]:
    """As OS do retrato do Fracttal no banco (`nexus_os · fato_tarefa_os`: as abertas e em verificação) das usinas, uma
    por OS: [{os, usina_id, tipo, status}], a mais nova primeiro."""
    from ..campo import visao
    from ..dados import fato_tarefa_os as FT
    alvo = {int(u) for u in usina_ids or [] if _int(u) is not None}
    if not alvo:
        return []
    por = {}
    for t in visao._livro(FT.LIVRO, FT.ABA):
        uid, n = _int(t.get("usina_id")), _int(t.get("os"))
        if uid in alvo and n and n not in por:
            por[n] = {"os": n, "usina_id": uid, "tipo": _txt(t.get("tipo_tarefa")).replace("_", " "),
                      "status": _txt(t.get("status_os"))}
    return sorted(por.values(), key=lambda o: -o["os"])


def usina_da_os(os_n) -> int | None:
    """A usina de uma OS pelo retrato do Fracttal no banco (`nexus_os · fato_tarefa_os`), ou None (a OS fora do retrato:
    concluída, cancelada ou ainda não lida). É a usina que a Nova demanda do chamado de Garantias leva (24/11/2026)."""
    from ..campo import visao
    from ..dados import fato_tarefa_os as FT
    alvo = _int(os_n)
    if not alvo:
        return None
    for t in visao._livro(FT.LIVRO, FT.ABA):
        if _int(t.get("os")) == alvo and _int(t.get("usina_id")):
            return _int(t.get("usina_id"))
    return None


# ── os anexos (a regra das Sugestões) ────────────────────────────────────────────────────────────────────────────────
def _pasta(did: str) -> Path:
    from ..cadastro.ligacoes import pasta_dados
    if not ID_DEMANDA.fullmatch(did):
        raise Recusada("Demanda inválida")
    return pasta_dados(current_app.config) / "demandas" / did


def _gravar_anexos(did: str, lista: list[dict]) -> list[dict]:
    if not lista:
        return []
    pasta = _pasta(did)
    pasta.mkdir(parents=True, exist_ok=True)
    feitos = []
    for i, a in enumerate(lista, 1):
        destino = pasta / f"{i}{a['ext']}"
        tmp = destino.with_name(destino.name + ".parcial")        # arquivo pela metade nunca aparece na lista
        tmp.write_bytes(a["dados"])
        tmp.replace(destino)
        feitos.append({"n": i, "nome": a["nome"], "arquivo": destino.name, "tamanho": len(a["dados"])})
    return feitos


def arquivo(did: str, n) -> tuple[Path, dict] | None:
    """O anexo `n` da demanda (caminho e o registro decifrado), ou None."""
    d = next((x for x in lista() if x["demanda_id"] == did), None)
    a = next((a for a in (d or {}).get("anexos") or [] if str(a.get("n")) == str(n)), None)
    if not a:
        return None
    caminho = _pasta(did) / _txt(a.get("arquivo"))
    return (caminho, a) if caminho.is_file() else None


# ── abrir e cada passo ───────────────────────────────────────────────────────────────────────────────────────────────
def eh_desligamento(nome) -> bool:
    """O tema é o do desligamento programado (pelo nome, sem acento nem caixa: o padrão do COS ou o criado à mão)."""
    return TP.chave(nome) == TEMA_DESLIGAMENTO


def _data_hora(v, falta: str) -> datetime:
    """A data e a hora de um campo `datetime-local` ("2026-12-10T08:00"), no horário de Brasília."""
    t = _txt(v)
    if not t:
        raise Recusada(falta)
    try:
        d = datetime.fromisoformat(t)
    except ValueError:
        raise Recusada(f"{falta}: a data veio num formato que não conheço") from None
    return (d.replace(tzinfo=_BRT) if d.tzinfo is None else d.astimezone(_BRT)).replace(second=0, microsecond=0)


def _desligamento_pedido(tema: dict, form: dict, usinas: list) -> dict | None:
    """O que a abertura do desligamento programado guarda ({"desejado": "AAAA-MM-DDTHH:MM"}); None em outro tema. Recusa
    sem a usina, sem a data ou com a data que já passou. O formulário que não tem o campo (a gaveta dos Contratos, a
    resposta da IA) é mandado à Nova demanda, que tem."""
    if not eh_desligamento(tema.get("nome")):
        return None
    if form.get("desligamento_em") is None:
        raise Recusada("O desligamento programado se pede pela Nova demanda da Caixa de entrada, que tem a data e a hora "
                       "desejadas")
    if not usinas:
        raise Recusada("Escolha a usina do desligamento")
    quando = _data_hora(form.get("desligamento_em"), "Informe a data e a hora desejadas para o desligamento")
    if quando <= datetime.now(_BRT):
        raise Recusada("A data e a hora desejadas já passaram: escolha uma data futura")
    return {"desejado": quando.strftime("%Y-%m-%dT%H:%M")}


def _desligamento_confirmado(extra: dict) -> dict:
    """O que o "Responder e finalizar" do desligamento programado guarda: a data e a hora confirmadas pela concessionária e
    o protocolo dela. Os dois são obrigatórios: sem a confirmação ainda, o COS pede informação ou põe em análise."""
    conf = _data_hora(extra.get("confirmado"), "Informe a data e a hora confirmadas pela concessionária")
    prot = " ".join(str(extra.get("protocolo") or "").split())
    if not prot:
        raise Recusada("Informe o número do protocolo da concessionária")
    if len(prot) > PROTOCOLO_MAX:
        raise Recusada(f"O protocolo passou de {PROTOCOLO_MAX} caracteres")
    return {"confirmado": conf.strftime("%Y-%m-%dT%H:%M"), "protocolo": prot}


def _dh_txt(v) -> str:
    """ "2026-12-10T08:00" -> "10/12/2026 08:00"; vazio sem data."""
    try:
        return datetime.fromisoformat(_txt(v)).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return ""


def _deslig_da(tema: dict, dados: dict, passos: list[dict]) -> dict | None:
    """O bloco do desligamento programado na lista: a data pedida e, da última resposta com protocolo, a confirmada e o
    protocolo (a devolutiva do COS). None em outro tema."""
    pedido = dados.get("desligamento") or {}
    if not (tema.get("desligamento") or pedido):
        return None
    resp = next((p for p in reversed(passos) if p["evento"] == "respondeu" and p.get("protocolo")), None)
    return {"desejado": _txt(pedido.get("desejado")), "desejado_txt": _dh_txt(pedido.get("desejado")),
            "confirmado_txt": resp["confirmado_txt"] if resp else "", "protocolo": resp["protocolo"] if resp else ""}


def _texto(v, maximo: int, falta: str, nome: str) -> str:
    t = str(v or "").replace("\r\n", "\n").strip()
    if not t:
        raise Recusada(falta)
    if len(t) > maximo:
        raise Recusada(f"{nome} passou de {maximo} caracteres")
    return t


def abrir(form: dict, arquivos, usuario: dict) -> dict:
    """Uma demanda nova (ver o desenho). O `novo_id` do formulário vira o id: o 2º envio (o duplo clique, o F5) acha a
    demanda no livro e não grava outra. Recusa sem gravar nada: sem pessoa no login, a pessoa sem esse setor, o tema de
    outro setor ou desativado, a OS fora das usinas, o anexo fora do limite."""
    from ..casca import sugestoes as SUG
    quem = _quem(usuario)
    cofre = _cofre()
    para_hmac = _txt(form.get("para_hmac")).lower()
    # o setor pode vir com a área ("2:Chamados", 14/11/2026: "escolher o setor chamados, mas no back-end entender que é
    # um setor de performance"): a demanda é do setor; o tema tem de ser da área
    setor_txt, _, area = _txt(form.get("para_setor_id")).partition(":")
    para_setor = _int(setor_txt)
    pessoas = {p["hmac"]: p for p in pessoas_com_setor()}
    para, ao_tecnico = pessoas.get(para_hmac), para_setor == SID.TECNICOS
    if ao_tecnico:
        try:
            para = next((p for p in tecnicos_que_recebem() if p["hmac"] == para_hmac), None)
        except Exception as e:   # noqa: BLE001 — o banco fora: a recusa devolve o formulário com o texto, o 500 o perderia
            raise Recusada("Não consegui ler os técnicos de campo agora. Tente de novo em instantes") from e
        if not para:
            raise Recusada("Escolha o técnico da lista: essa pessoa não recebe demanda como técnico de campo")
    if not para:
        raise Recusada("Escolha a pessoa da lista: essa pessoa não tem setor no Nexus")
    if para["setor_id"] != para_setor:
        raise Recusada(f"{para['nome']} não é do setor escolhido: {para['nome']} é de {para['setor_nome']}")
    # a área com gente marcada recebe só nela (15/11/2026: Chamados, com as pessoas da garantia)
    if area.strip():
        from . import areas as AR
        da_area = AR.pessoas(current_app.config, para_setor, area.strip())
        if da_area and para_hmac not in da_area:
            raise Recusada(f"{para['nome']} não recebe em {area.strip()}: escolha uma das pessoas da área")
    if para_hmac == quem["hmac"]:
        raise Recusada("A demanda é para outra pessoa: escolha quem vai receber")
    meu = pessoas.get(quem["hmac"])
    tema = next((t for t in (temas_para_tecnico(meu["setor_id"] if meu else None) if ao_tecnico else temas(para_setor))
                 if t["tema_id"] == _txt(form.get("tema_id"))
                 and (t.get("area") or "").lower() == area.strip().lower()), None)
    if not tema:
        raise Recusada("Escolha um dos temas do seu setor" if ao_tecnico
                       else f"Escolha um dos temas de {area.strip() or para['setor_nome']}")
    titulo = " ".join(_texto(form.get("titulo"), TITULO_MAX, "Escreva um título", "O título").split())
    descricao = _texto(form.get("descricao"), TEXTO_MAX, "Escreva a descrição", "A descrição")
    usinas = sorted({u for u in (_int(x) for x in (form.get("usinas") or [])) if u})
    os_n = _int(form.get("os"))
    if os_n and os_n not in {o["os"] for o in os_das_usinas(usinas)}:
        raise Recusada(f"A OS {os_n} não é de nenhuma das usinas escolhidas: escolha uma OS da lista")
    deslig = _desligamento_pedido(tema, form, usinas)
    try:
        lista_anexos = SUG.anexos(arquivos or [])
    except SUG.Recusada as ex:
        raise Recusada(str(ex)) from None
    did = _txt(form.get("novo_id"))
    did = did if ID_DEMANDA.fullmatch(did) else novo_id("d")
    with _TRAVA:
        t = _ler_abas()
        ja = next((l for l in t[ABA_DEMANDA] if _txt(l.get("demanda_id")) == did), None)
        if ja:
            return ja
        registrado, data_id = _agora_iso()
        linha = {"demanda_id": did, "registrado_em": registrado, "data_id_criacao": data_id, "de_hmac": quem["hmac"],
                 "de_pessoa_id": quem["pessoa_id"], "de_setor_id": meu["setor_id"] if meu else None,
                 "para_hmac": para_hmac, "para_pessoa_id": None, "para_setor_id": para_setor,
                 "tema_id": tema["tema_id"], "prazo_dias_uteis": tema["prazo_dias_uteis"], "os": os_n}
        feitos = _gravar_anexos(did, lista_anexos)
        dados = {"titulo": titulo, "descricao": descricao, "de_nome": quem["nome"], "para_nome": para["nome"],
                 "anexos": feitos}
        if deslig:
            dados["desligamento"] = deslig
        linha["dados_cifrados"] = cofre.cifrar(json.dumps(dados, ensure_ascii=False), _ctx(ABA_DEMANDA, linha))
        t[ABA_DEMANDA] = t[ABA_DEMANDA] + [linha]
        t[ABA_USINA] = t[ABA_USINA] + [{"id": f"{did}-{u}", "demanda_id": did, "usina_id": u} for u in usinas]
        try:
            _publicar(t)
        except Exception:
            # a resposta falhou, mas a gravação pode ter entrado (o tempo esgotado, a conferência depois): relido o
            # livro, a demanda que está lá vale, com os anexos; só a que não entrou leva os anexos embora (revisão de
            # 12/11/2026: o rmtree deixava a demanda gravada sem anexo, e o reenvio a duplicava)
            try:
                entrou = any(_txt(l.get("demanda_id")) == did for l in _ler_abas()[ABA_DEMANDA])
            except Exception:    # noqa: BLE001 — sem saber, os anexos ficam (um anexo a mais no disco não perde nada)
                entrou = True
            if entrou:
                return linha
            if feitos:
                shutil.rmtree(_pasta(did), ignore_errors=True)
            raise
    return linha


def registrar(demanda_id: str, evento: str, texto: str, usuario: dict, novo_id_: str | None = None, os=None,
              extra: dict | None = None) -> dict:
    """Um passo da demanda, no papel e na vez certos (`PASSOS`); o texto é obrigatório no pedir informação, no informar,
    no responder e no devolver (a justificativa). O `novo_id` do formulário torna o 2º envio inofensivo.
    `os`: a OS atrelada junto com a mensagem (13/11/2026), pela regra da abertura: uma OS do retrato (as abertas e em
    verificação) das usinas da demanda; a demanda sem usina não atrela.
    `extra`: no "respondeu" do desligamento programado (05/12/2026), {"confirmado", "protocolo"}, obrigatórios; ali o texto
    é opcional."""
    did, evento = _txt(demanda_id), _txt(evento)
    os_n = _int(os)
    if os_n and evento not in COM_TEXTO:
        raise Recusada("A OS se atrela junto com uma mensagem")
    if not ID_DEMANDA.fullmatch(did):
        raise Recusada("Não achei esta demanda: recarregue a página")
    if evento not in PASSOS:
        raise Recusada("Esse passo não existe")
    quem = _quem(usuario)
    cofre = _cofre()
    papel, vale_em = PASSOS[evento]
    # o texto é conferido dentro da trava, depois do papel e da vez: o "Responder e finalizar" do desligamento
    # programado (05/12/2026) leva a data e o protocolo, e ali o texto é opcional
    bruto, texto = texto, ""
    eid = _txt(novo_id_)
    eid = eid if ID_EVENTO.fullmatch(eid) else novo_id("e")
    with _TRAVA:
        t = _ler_abas()
        d = next((l for l in t[ABA_DEMANDA] if _txt(l.get("demanda_id")) == did), None)
        if not d:
            raise Recusada("Não achei esta demanda: recarregue a página")
        if any(_txt(l.get("id")) == eid for l in t[ABA_EVENTO]):
            return {}
        if os_n:
            usinas = sorted({u for u in (_int(x.get("usina_id")) for x in t[ABA_USINA]
                                         if _txt(x.get("demanda_id")) == did) if u})
            if not usinas:
                raise Recusada("Esta demanda não tem usina: não há OS para atrelar")
            if os_n not in {o["os"] for o in os_das_usinas(usinas)}:
                raise Recusada(f"A OS {os_n} não é de nenhuma das usinas da demanda: escolha uma OS da lista")
        if os_n:
            usinas = sorted({u for u in (_int(x.get("usina_id")) for x in t[ABA_USINA]
                                         if _txt(x.get("demanda_id")) == did) if u})
            if not usinas:
                raise Recusada("Esta demanda não tem usina: não há OS para atrelar")
            if os_n not in {o["os"] for o in os_das_usinas(usinas)}:
                raise Recusada(f"A OS {os_n} não é de nenhuma das usinas da demanda: escolha uma OS da lista")
        dono = _txt(d.get("para_hmac")) if papel == "recebe" else _txt(d.get("de_hmac"))
        if dono.lower() != quem["hmac"]:
            raise Recusada("Esse passo é de quem recebeu a demanda" if papel == "recebe"
                           else "Esse passo é de quem pediu a demanda")
        evs = passos_validos(d, [e for e in t[ABA_EVENTO] if _txt(e.get("demanda_id")) == did])
        sit = R.estado(d, evs, _int(d.get("prazo_dias_uteis")) or 0, datetime.now(_BRT).date())["situacao"]
        if sit not in vale_em:
            raise Recusada(f"A demanda está {R.SITUACOES[sit][0].lower()}: esse passo não vale agora")
        deslig = {}
        if evento == "respondeu" and eh_desligamento((_temas_de(t[ABA_TEMA], cofre).get(_txt(d.get("tema_id"))) or {})
                                                     .get("nome")):
            deslig = _desligamento_confirmado(extra or {})
        if evento in COM_TEXTO and not (deslig and not str(bruto or "").strip()):
            texto = _texto(bruto, PASSO_MAX, "Escreva a justificativa" if evento == "devolveu" else "Escreva o texto",
                           "O texto")
        registrado, data_id = _agora_iso()
        linha = {"id": eid, "demanda_id": did, "evento": evento, "registrado_em": registrado, "data_id": data_id,
                 "pessoa_id": quem["pessoa_id"], "pessoa_hmac": quem["hmac"], "os": os_n}
        linha["dados_cifrados"] = cofre.cifrar(json.dumps({"texto": texto, "nome": quem["nome"], **deslig},
                                                          ensure_ascii=False), _ctx(ABA_EVENTO, linha))
        t[ABA_EVENTO] = t[ABA_EVENTO] + [linha]
        _publicar(t)
    return linha


# ── a lista para a Caixa ─────────────────────────────────────────────────────────────────────────────────────────────
def _quando(iso) -> datetime | None:
    try:
        t = datetime.fromisoformat(_txt(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(_BRT)


def _inicio(texto: str, n: int = 6) -> str:
    p = texto.split()
    return " ".join(p[:n]) + ("…" if len(p) > n else "")


def lista(hoje: date | None = None, lido: dict | None = None) -> list[dict]:
    """As demandas decifradas, com o estado de agora e o selo do prazo. As abertas pelo prazo mais perto primeiro; depois
    as fechadas, da mais nova para a mais velha."""
    hoje = hoje or datetime.now(_BRT).date()
    try:
        cofre = _cofre()
    except Recusada:
        cofre = None
    lido = lido or ler()         # `lido`: a cópia que quem chama já tem (o prontuário da usina não espera o banco)
    temas_ = _temas_de(lido["temas"], cofre)
    try:
        from ..auth import setor_telas as ST
        st = ST._setores_no_clique(*_banco())
        nome_setor = {**{s["setor_id"]: s["nome"] for s in st.get("setores") or []}, SID.TECNICOS: ST.SETOR_TECNICOS["nome"]}
    except Exception:            # noqa: BLE001 — sem os setores, a linha sai sem o nome do setor
        nome_setor = {}
    usinas_de: dict[str, list[int]] = {}
    for u in lido["usinas"]:
        uid = _int(u.get("usina_id"))
        if uid:
            usinas_de.setdefault(_txt(u.get("demanda_id")), []).append(uid)
    try:
        from ..campo import visao
        nomes_usina = {uid: f.get("nome") or "" for uid, f in visao._Base().por_id.items()}
    except Exception:            # noqa: BLE001
        nomes_usina = {}
    eventos: dict[str, list[dict]] = {}
    for e in lido["eventos"]:
        eventos.setdefault(_txt(e.get("demanda_id")), []).append(e)
    out = []
    for l in lido["demandas"]:
        did = _txt(l.get("demanda_id"))
        if not ID_DEMANDA.fullmatch(did):
            continue
        dados = _decifrar(cofre, ABA_DEMANDA, l)
        evs = passos_validos(l, eventos.get(did, []))
        tema = temas_.get(_txt(l.get("tema_id"))) or {}
        e = R.estado(l, evs, _int(l.get("prazo_dias_uteis")) or 0, hoje)
        passos = []
        for ev in evs:
            dd = _decifrar(cofre, ABA_EVENTO, ev)
            q = _quando(ev.get("registrado_em"))
            passos.append({"evento": _txt(ev.get("evento")), "rotulo": ROTULO_PASSO.get(_txt(ev.get("evento")), ""),
                           "quando_txt": q.strftime("%d/%m %H:%M") if q else "", "nome": _txt(dd.get("nome")),
                           "texto": _txt(dd.get("texto")), "os": _int(ev.get("os")),
                           "confirmado_txt": _dh_txt(dd.get("confirmado")), "protocolo": _txt(dd.get("protocolo"))})
        q = _quando(l.get("registrado_em"))
        descricao = _txt(dados.get("descricao"))
        out.append({
            "demanda_id": did, "de_hmac": _txt(l.get("de_hmac")).lower(), "de_nome": _txt(dados.get("de_nome")),
            "de_setor_id": _int(l.get("de_setor_id")), "de_setor_nome": nome_setor.get(_int(l.get("de_setor_id")), ""),
            "para_hmac": _txt(l.get("para_hmac")).lower(), "para_nome": _txt(dados.get("para_nome")),
            "para_setor_id": _int(l.get("para_setor_id")),
            "para_setor_nome": nome_setor.get(_int(l.get("para_setor_id")), ""),
            "tema_id": _txt(l.get("tema_id")), "tema_nome": tema.get("nome") or "",
            "titulo": _txt(dados.get("titulo")), "descricao": descricao, "inicio": _inicio(descricao),
            "usinas": [(u, nomes_usina.get(u, f"usina {u}")) for u in sorted(usinas_de.get(did, []))],
            "os": _int(l.get("os")), "anexos": dados.get("anexos") or [], "legivel": bool(dados),
            # as OS atreladas: a da abertura e as das mensagens, sem repetir, na ordem em que entraram
            "oss": list(dict.fromkeys(n for n in [_int(l.get("os"))] + [p["os"] for p in passos] if n)),
            # as OS atreladas: a da abertura e as das mensagens, sem repetir, na ordem em que entraram
            "oss": list(dict.fromkeys(n for n in [_int(l.get("os"))] + [p["os"] for p in passos] if n)),
            "desligamento": _deslig_da(tema, dados, passos),
            "aberta_txt": q.strftime("%d/%m %H:%M") if q else "", "registrado_em": _txt(l.get("registrado_em")),
            "passos": passos, "estado": e, "selo": R.selo_do_prazo(e)})
    abertas = sorted((d for d in out if d["estado"]["aberta"]),
                     key=lambda d: (d["estado"]["prazo"] or date.max, d["registrado_em"]))
    fechadas = sorted((d for d in out if not d["estado"]["aberta"]), key=lambda d: d["registrado_em"], reverse=True)
    return abertas + fechadas


def da_aba(lst: list[dict], aba: str, meu_hmac: str, meu_setor: int | None) -> list[dict]:
    meu_hmac = (meu_hmac or "").lower()
    if aba == "pedi":
        return [d for d in lst if meu_hmac and d["de_hmac"] == meu_hmac]
    if aba == "setor":
        return [d for d in lst if meu_setor is not None and d["para_setor_id"] == meu_setor]
    return [d for d in lst if meu_hmac and d["para_hmac"] == meu_hmac]


FILTROS = (("abertas", "Abertas"), ("vencem", "Vencem até amanhã"), ("vencidas", "Vencidas"),
           ("finalizadas", "Finalizadas"), ("concluidas", "Concluídas"))


def _passa(d: dict, filtro: str) -> bool:
    e = d["estado"]
    if filtro == "vencem":
        return (e["aberta"] and not e["pausada"] and e["dias_restantes"] is not None and 0 <= e["dias_restantes"] <= 1
                and not e["vencida"])
    if filtro == "vencidas":
        return e["vencida"]
    if filtro == "finalizadas":
        return e["situacao"] == "finalizada"
    if filtro == "concluidas":
        return e["situacao"] == "concluida"
    return e["aberta"]


def filtrar(lst: list[dict], filtro: str, pessoa: str = "", tema: str = "") -> list[dict]:
    filtro = filtro if filtro in dict(FILTROS) else "abertas"
    return [d for d in lst if _passa(d, filtro) and (not pessoa or d["para_hmac"] == pessoa.lower())
            and (not tema or d["tema_id"] == tema)]


def contas(lst: list[dict]) -> dict:
    return {k: sum(1 for d in lst if _passa(d, k)) for k, _ in FILTROS}


def filtros_da(d: dict) -> list[str]:
    """Os filtros da faixa em que a demanda aparece (a tela esconde e mostra a linha sem recarregar)."""
    return [k for k, _ in FILTROS if _passa(d, k)]
