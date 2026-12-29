"""Torre Zeladoria: a plataforma de zeladoria (o antigo Radar de Fornecedores) dentro do Nexus.

Levi, 03/11/2026: "trazer toda a estrutura da plataforma de zeladoria com a mesma lógica e caminhos do BD, só que ao
invés de Supabase virá tudo para o Nexus, com design do Nexus". O app do Radar entra como CLONE
(`clone/radar.html`, ver `clone/ORIGEM.md`), num iframe da casca. Cada aba dele é uma tela no menu do Nexus, e a barra
lateral própria do clone some. No lugar do supabase-js, o clone recebe a ponte (`nexus/static/zeladoria/ponte.js`),
que pede o dado às rotas `/api/*` desta torre. Elas leem os três livros da zeladoria (`nexus/zeladoria/leitura.py`).

Até a troca a torre só lê: quem edita é o Radar, e a cópia do Supabase roda sob comando
(`ferramentas/copiar_zeladoria.py`). A gravação pelo Nexus (`nexus/zeladoria/gravacao.py`, etapa 4) só liga onde
`NEXUS_ZELADORIA_GRAVA=1`, o servidor no dia da troca. Leia o CLAUDE.md desta pasta antes de mexer; o desenho é
`docs/superpowers/specs/2026-11-03-zeladoria-no-nexus-design.md`.
"""
import gzip
import json
import logging
import re
from pathlib import Path
from urllib.parse import parse_qsl

from flask import (Response, abort, current_app, jsonify, redirect, render_template, request, send_file, session,
                   url_for)
from werkzeug.datastructures import MultiDict

from ...cadastro import setor_ids as SID
from ...casca import tema_do_pedido
from ...dados import textos_reservados as TR
from ...prefixo import na_raiz
from ...zeladoria import gravacao, leitura
from ...zeladoria.tabelas import TabelaDesconhecida
from ..modelo import Tela, Torre
from ...auth.origem import de_outro_site as _de_outro_site
from ...auth import setor_telas

FONTE = "Radar de Fornecedores (cópia do Supabase até a troca)"
# id da tela no Nexus -> id da aba no app do Radar (o `TABS` do clone). Cotações e Serviços (10/12/2026, Levi: "Juntar
# Rodadas, Aprovação, Histórico de Cotações e Histórico de Serviços") são FAMÍLIAS do clone, com sub-abas: o clone
# escolhe a aba do Radar pela sub-aba (`FAMILIAS` no radar.html), e o ?sub= do endereço diz qual abre
ABAS = {
    "visao-geral": "overview", "fornecedores": "fornecedores", "criticidade": "criticidade",
    "prioridades": "prioridades", "cotacoes": "fam-cotacoes", "servicos": "fam-servicos",
    "farol-contratual": "analiseServicos",
    "planejamento": "planejamento", "contratos": "contratos", "documentacao": "documentacao",
    "financeiro": "financeiro", "danos": "danos", "lixeira": "lixeira", "usuarios": "usuarios",
}

TORRE = Torre(
    id="zeladoria",
    nome="Zeladoria",
    ordem=55,                 # logo abaixo de Chamados (Levi, 05/11/2026: "coloque Zeladoria abaixo de chamados")
    icone="plant",
    descricao="Fornecedores de zeladoria: cotação, aprovação, contratos, documentação, financeiro e criticidade.",
    telas=[
        Tela("visao-geral", "Visão Geral", "Como estão as cotações, os serviços e o orçamento de zeladoria?", FONTE),
        Tela("fornecedores", "Fornecedores", "Quem são os fornecedores e as equipes, e com que documentação?", FONTE),
        Tela("criticidade", "Criticidade", "Onde a vegetação e a sujidade estão críticas, pela última ronda?", FONTE),
        Tela("prioridades", "Prioridades", "Que usina e serviço precisam de cotação primeiro?", FONTE),
        Tela("cotacoes", "Cotações", "Que rodada de cotação está aberta, que cotação espera a aprovação do Analista ou a "
             "escolha do Head, e quanto cada fornecedor cotou?", FONTE),
        Tela("servicos", "Serviços", "Que serviço de zeladoria está em andamento, o que falta e está atrasado, o que já "
             "foi feito, e o ranking dos fornecedores?", FONTE),
        Tela("farol-contratual", "Farol Contratual", "Cada usina recebeu a zeladoria que o contrato pede?", FONTE),
        Tela("planejamento", "Planejamento", "O que foi planejado e o que foi feito no cronograma?", FONTE),
        Tela("contratos", "Contratos Anuais", "Como andam os contratos anuais e as OS de cada um?", FONTE),
        Tela("documentacao", "Documentação", "Que documento de fornecedor ou colaborador vence ou falta?", FONTE),
        Tela("financeiro", "Financeiro", "Quanto foi previsto, pago e simulado no orçamento de zeladoria?", FONTE),
        Tela("danos", "Controle de Danos", "Que módulos foram danificados, por quem, e com que pendência?", FONTE),
        Tela("lixeira", "Lixeira", "O que foi excluído e pode voltar?", FONTE),
        Tela("usuarios", "Usuários", "Quem usa o Radar, com que papel, e quem espera aprovação?", FONTE),
        # a OS pelo link do terceiro (06/12/2026; os_campo.py): telas do Nexus, fora do clone do Radar. Desde 09/12/2026
        # os serviços (e as contas, em /os-campo/contas) são abas de Fornecedores (Levi: "mova a tabela à parte de
        # Zeladoria > Fornecedores"): sem item no menu, o Fornecedores acende, e o endereço /t/zeladoria/os-campo ficou
        Tela("os-campo", "Serviços do App", "Que serviços e OS de zeladoria estão em campo, qual o link de cada um "
             "para o terceiro (APR, EPI, RDO), o prazo para terminar e a conta da empresa?",
             "Radar (ordens de serviço) e o livro da OS pelo link", do_setor=SID.ZELADORIA, dentro_de="fornecedores"),
        Tela("seguranca-os", "Segurança das OS", "Cada OS de zeladoria em campo teve APR e RDO em cada dia, ou a "
             "justificativa? O mural da Segurança, com a liberação de CPF e da APR de dia anterior",
             "O livro da OS pelo link e os livros do SSO (APR, EPI, diário)", do_setor=SID.ZELADORIA),
    ],
)

bp = TORRE.criar_blueprint(__name__)
log = logging.getLogger(__name__)


@bp.context_processor
def _abas_fornecedores():
    """As abas de Fornecedores (09/12/2026): Serviços do App e Contas do App só para quem abre a tela dos serviços (o setor
    Zeladoria e quem tem a marca); sem ela, a tela Fornecedores fica só com o cadastro, sem abas."""
    a = setor_telas.acesso()
    return {"ve_servicos_app": a["tudo"] or setor_telas.chave(TORRE.id, "os-campo") in a["telas"]}

CLONE = Path(__file__).resolve().parent / "clone" / "radar.html"
_CLONE = {"texto": None, "tokens": None, "fichas": [], "marca": None, "restaurado": None, "faltam": []}
# os textos reservados do clone (19/11/2026, Levi: "`radar.html`: o valor de contrato e as citações de clientes passam a
# vir do banco, por uma rota que exige login"): o arquivo versionado guarda fichas, e o texto de cada uma mora cifrado no
# livro `nexus_textos_reservados` (nexus/dados/textos_reservados.py). A página servida é a de antes, caractere por caractere
AREA_RESERVADA = "zeladoria_radar"
NEXUS_CSS = Path(__file__).resolve().parents[2] / "static" / "nexus.css"
# os seletores dos tokens no nexus.css e o que eles viram dentro do clone: o atributo do Radar (data-theme, que o
# <html> do clone sempre tem) dá a força para vencer o CSS do clone, e o data-tema="claro" do Nexus escolhe o claro
_SELETORES_TOKENS = {':root,:root[data-tema="claro"] .topo{': ":root[data-theme]{",
                     ':root[data-tema="claro"]{': ':root[data-theme][data-tema="claro"]{',
                     ":root{": ":root[data-theme]{"}


def tokens_do_nexus() -> str:
    """Os tokens do nexus.css (os blocos do escuro, do claro e das fontes), para o clone usar a paleta do Nexus (Levi,
    03/11/2026: "bote aquele azul nexus para ficar no padrão nexus de planilha e cards"). Tirados do próprio nexus.css,
    e não copiados: o token que muda lá muda na Zeladoria junto."""
    if _CLONE["tokens"] is None:
        css = NEXUS_CSS.read_text(encoding="utf-8")
        trecho = css[css.index("*/") + 2:css.index("*{box-sizing:border-box}")]
        for de, para in _SELETORES_TOKENS.items():
            if de not in trecho:
                raise RuntimeError(f"o nexus.css mudou: o bloco {de!r} não está mais antes do *{{box-sizing}}")
            trecho = trecho.replace(de, para)
        _CLONE["tokens"] = '<style id="nexus-tokens">' + trecho.strip() + "</style>\n"
    return _CLONE["tokens"]
SOMENTE_LEITURA = "Cópia só leitura até a troca."
_FOLIO = re.compile(r"^\d{1,12}$")


def _estado():
    try:
        return leitura.estado(current_app.config), None
    except leitura.CopiaAusente as e:
        return None, str(e)


def _tela(tela_id: str):
    def view():
        est, erro, banco_fora = None, None, False
        try:
            est = leitura.estado(current_app.config)
        except leitura.CopiaAusente as e:
            erro, banco_fora = str(e), isinstance(e, leitura.BancoFora)
        return render_template("zeladoria/tela.html", torre=TORRE, tela=TORRE.tela(tela_id), aba=ABAS[tela_id],
                               estado=est, erro=erro, banco_fora=banco_fora, grava=_grava())
    return view


for _t in TORRE.telas:
    if _t.id not in ABAS:          # as telas do Nexus (OS em campo) têm a view própria
        continue
    bp.add_url_rule(f"/{_t.id}", f"tela_{_t.id.replace('-', '_')}", _tela(_t.id))

# As telas que viraram sub-abas (10/12/2026): o endereço salvo leva à tela nova, na sub-aba dela (308, como as da
# Performance); a marca que o setor tinha em Base → Acessos vale para a nova (`setor_telas.RENOMEADAS`). A Aprovação vai
# sem sub-aba: o clone abre a do papel (o Head na dele, o Analista na fila dele). Rota fixa por endereço: o placeholder
# da torre (`/<tela_id>`) venceria um conversor.
TELAS_QUE_VIRARAM_SUBABA = {"rodadas": ("cotacoes", "abertas"), "aprovacao": ("cotacoes", None),
                            "andamento": ("servicos", "andamento"), "historico": ("servicos", "feitos"),
                            # 25/12/2026: a aba Usinas saiu (repetia o Registro mestre, `usinas_ficha.py`); a ficha de
                            # cada usina se vê no Farol Contratual
                            "usinas": ("farol-contratual", None)}
# as sub-abas que o ?sub= aceita (as mesmas do `FAMILIAS` do clone)
SUBABAS = {"fam-cotacoes": ("abertas", "analista", "head", "tabela"),
           "fam-servicos": ("andamento", "feitos", "ranking")}
# a sub-aba que saiu leva à que ficou no lugar: as Rodadas encerradas foram para Todas as cotações, o histórico
# (Levi, 11/12/2026); sem isto, o endereço salvo cairia na sub-aba do papel
SUBABAS_QUE_SAIRAM = {"fechadas": "tabela"}


def tela_que_virou_subaba(antiga):
    tela, sub = TELAS_QUE_VIRARAM_SUBABA[antiga]
    return redirect(na_raiz(f"/t/zeladoria/{tela}") + (f"?sub={sub}" if sub else ""), code=308)


for _antiga in TELAS_QUE_VIRARAM_SUBABA:
    bp.add_url_rule(f"/{_antiga}", endpoint="virou_subaba_" + _antiga, view_func=tela_que_virou_subaba,
                    defaults={"antiga": _antiga})


def _clone_restaurado() -> tuple:
    """(o clone com cada ficha trocada pelo texto reservado do banco, as fichas que ficaram sem texto). Refaz só quando
    os textos mudam (a leitura do banco tem cópia de 5 minutos). Sem leitura boa do banco, o clone sai com as fichas e a
    rota avisa no cabeçalho: a ficha à vista é melhor do que um texto inventado, e a página seguinte tenta de novo."""
    if _CLONE["texto"] is None:
        _CLONE["texto"] = CLONE.read_text(encoding="utf-8")
        _CLONE["fichas"] = TR.fichas_em(_CLONE["texto"])
    lido = TR.ler(AREA_RESERVADA)
    textos = lido["textos"]
    marca = hash(tuple(sorted(textos.items())))
    if _CLONE["marca"] != marca or _CLONE["restaurado"] is None:
        faltam = [f for f in _CLONE["fichas"] if f not in textos]
        if faltam:
            log.error("Zeladoria: %s ficha(s) do clone sem texto reservado no banco (%s)%s", len(faltam),
                      ", ".join(faltam[:6]), f"; leitura: {lido['erro']}" if lido.get("erro") else "")
        _CLONE["restaurado"], _CLONE["faltam"] = TR.restaurar(_CLONE["texto"], textos), faltam
        _CLONE["marca"] = marca
    return _CLONE["restaurado"], _CLONE["faltam"]


def _contas_do_app() -> dict | None:
    """{id do fornecedor: situação da conta do App de zeladoria}, para a etiqueta do card no Cadastro de Fornecedores
    (09/12/2026, Levi: "mostrar os que tem conta e os que não tem, como uma tag sendo possível criar a conta"). None
    quando a pessoa não abre os Serviços do App ou o SSO não está legível agora: a etiqueta some, nada quebra."""
    a = setor_telas.acesso()
    if not (a["tudo"] or setor_telas.chave(TORRE.id, "os-campo") in a["telas"]):
        return None
    from ...sso import contas as SC, gravacao as SG
    try:
        g = SG.do_app(current_app.config)
    except SG.ForaDoAr:
        return None
    with g._trava:
        return {str(c.get("fornecedor_id")): SC.situacao(c) for c in SC.contas(g.estado["abas"])}


@bp.route("/app")
def app_radar():
    """O clone, com os textos reservados de volta, a configuração e a ponte nos dois marcadores (ver clone/ORIGEM.md)."""
    clone, faltam = _clone_restaurado()
    aba = request.args.get("aba")
    if aba not in ABAS.values():
        aba = "overview"
    sub = request.args.get("sub")
    sub = SUBABAS_QUE_SAIRAM.get(sub, sub)
    if sub not in SUBABAS.get(aba, ()):
        sub = None
    cfg = {"api": na_raiz("/t/zeladoria/api"), "somenteLeitura": not _grava(), "sair": na_raiz("/sair")}
    if _grava():
        # a coluna-chave das tabelas que não usam `id`: a ponte compara o que leu com o que o app manda, linha a linha
        est, _erro = _estado()
        cfg["chaves"] = {f"rf_{aba}": ch for aba, ch in ((est or {}).get("chaves") or {}).items() if ch != "id"}
    if aba == ABAS["fornecedores"]:
        contas = _contas_do_app()
        if contas is not None:
            cfg["contas"], cfg["contaLink"] = contas, url_for(".os_campo_contas_link")
    # o tema do Nexus (o escuro é o padrão; o claro, o cookie do botão do topo) vira o data-theme do clone, que a paleta
    # da Zeladoria usa; o botão do topo grava `nexus.tema` no navegador, e o clone muda junto, sem recarregar
    claro = tema_do_pedido() == "claro"
    tema = "light" if claro else "dark"
    config = (f"<script>window.ZELADORIA = {json.dumps(cfg)}; window.ZELADORIA_ABA = {json.dumps(aba)}; "
              f"window.ZELADORIA_SUB = {json.dumps(sub)}; "
              f"window.ZELADORIA_TEMA = {json.dumps(tema)};\n"
              "window.addEventListener('storage', function (e) { if (e.key !== 'nexus.tema' || !e.newValue) return; "
              "var h = document.documentElement, c = e.newValue === 'claro'; "
              "h.setAttribute('data-theme', c ? 'light' : 'dark'); "
              "if (c) h.setAttribute('data-tema', 'claro'); else h.removeAttribute('data-tema'); });"
              "</script>\n"
              # o menu é o do Nexus: a barra lateral do clone some (o #app dele é flex, o conteúdo ocupa a largura)
              "<style>.sidebar{display:none !important}</style>")
    ponte = (f'<script src="{url_for("static", filename="zeladoria/ponte.js")}"></script>\n'
             "<script>iniciarRadarApp();</script>\n"
             # os filtros no painel suspenso do Histórico de OS (06/11/2026): de fora do clone, pelo DOM
             # (nexus/static/zeladoria/filtros.js)
             f'<link rel="stylesheet" href="{url_for("static", filename="zeladoria/filtros.css")}">\n'
             f'<script src="{url_for("static", filename="zeladoria/filtros.js")}"></script>')
    atributos = f'data-theme="{tema}"' + (' data-tema="claro"' if claro else "")
    html = (clone.replace('<html lang="pt-BR">', f'<html lang="pt-BR" {atributos}>', 1)
            .replace('<style id="zeladoria-paleta">', tokens_do_nexus() + '<style id="zeladoria-paleta">', 1)
            .replace("<!--ZELADORIA:CONFIG-->", config).replace("<!--ZELADORIA:PONTE-->", ponte))
    cab = {"Cache-Control": "no-store"}
    if faltam:
        cab["X-Nexus-Textos-Reservados"] = f"faltam {len(faltam)}"
    return _compactada(Response(html, mimetype="text/html", headers=cab))


def _do_setor() -> bool:
    """A pessoa tem a Zeladoria pelo acesso do Nexus (o portão por setor desligado vale tudo)."""
    from ...auth import setor_telas
    a = setor_telas.acesso()
    return bool(a["tudo"] or any(t.startswith("zeladoria/") for t in a["telas"]))


def _quem(est):
    return leitura.quem_sou(est, session.get("usuario"), bool(session.get("admin")), _do_setor())


def _grava() -> bool:
    return gravacao.ativo(current_app.config)


def _corpo() -> dict:
    corpo = request.get_json(silent=True)
    return corpo if isinstance(corpo, dict) else {}


# A partir deste tamanho a resposta sai compactada. O caso (29/12/2026): a página do clone (1,8 MB) e as tabelas (3,5 MB)
# saíam puras do Nexus, em pedaços, e com ele ocupado cada pedaço espera a vez no processador (medido no PC, com uma tarefa
# pesada junto: a página em 1,9 s pura e 0,4 s compactada).
GZIP_DE = 2048


def _compactada(resp):
    """`resp` em gzip para o navegador que aceita; o conteúdo é o mesmo."""
    resp.headers["Vary"] = "Accept-Encoding"
    corpo = resp.get_data()
    if len(corpo) >= GZIP_DE and request.accept_encodings.quality("gzip") > 0:
        resp.set_data(gzip.compress(corpo, compresslevel=5))
        resp.headers["Content-Encoding"] = "gzip"
    return resp


def _filtros(args):
    out = []
    for op in ("eq", "neq"):
        for item in args.getlist(op):
            col, _, bruto = item.partition(":")
            try:
                val = json.loads(bruto)
            except ValueError:
                val = bruto
            out.append((op, col, val))
    return out


def _ordem(args):
    o = args.get("order")
    if not o:
        return None
    col, _, sentido = o.partition(":")
    return col, sentido == "desc"


@bp.route("/api/rf/<view>")
def api_rf(view: str):
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro or "a cópia do Radar não está no banco"), 503
    try:
        return jsonify(leitura.linhas(est, view, _filtros(request.args), _ordem(request.args), _quem(est)))
    except TabelaDesconhecida:
        abort(404)


@bp.route("/api/rf-lote")
def api_rf_lote():
    """As leituras que a ponte juntou (o clone pede 38 tabelas ao abrir), num pedido só: cada `q` é o que iria sozinho a
    `/api/rf/`, e a resposta traz, na mesma ordem, {"status", "corpo"} de cada um. A tabela que não existe só derruba a dela."""
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro or "a cópia do Radar não está no banco"), 503
    quem, partes = _quem(est), []
    for q in request.args.getlist("q"):
        view, _, consulta = q.partition("?")
        args = MultiDict(parse_qsl(consulta, keep_blank_values=True))
        try:
            partes.append({"status": 200, "corpo": leitura.linhas(est, view, _filtros(args), _ordem(args), quem)})
        except TabelaDesconhecida:
            partes.append({"status": 404, "corpo": {"erro": f"A tabela {view} não existe."}})
    return _compactada(jsonify(partes))


@bp.route("/api/eu")
def api_eu():
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro), 503
    q = _quem(est)
    if not _grava():
        return jsonify(user={"id": q["id"], "email": q["email"]}, grava=False)
    g = gravacao.do_app(current_app.config)
    # a pessoa nova ganha a linha "pendente" no `perfis`, para o HEAD aprovar em Usuários (no Supabase era uma regra do
    # banco ao criar a conta)
    if q.get("status") == "pendente" and q.get("email") and q["id"] != leitura.ADMIN_ID:
        g.garantir_perfil(q)
    return jsonify(user={"id": q["id"], "email": q["email"]}, grava=True, versao=g.estado["versao"],
                   situacao=g.situacao())


def _gravar(fazer):
    """O caminho comum do POST que grava: só com a gravação ligada, só da própria página, a recusa da regra como 403."""
    if not _grava():
        return jsonify(erro=SOMENTE_LEITURA), 405
    if _de_outro_site():
        return jsonify(erro="Pedido de outro site."), 403
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro), 503
    g = gravacao.do_app(current_app.config)
    try:
        r = fazer(g, _quem(est), _corpo())
    except gravacao.Recusa as e:
        return jsonify(erro=str(e)), 403
    except OSError:
        # o diário não gravou: a mudança NÃO entrou (o "Salvo" do app não acende)
        current_app.logger.exception("zeladoria: o diário da gravação não gravou")
        return jsonify(erro="O Nexus não conseguiu guardar agora. Tente de novo em instantes."), 503
    return jsonify({**r, "situacao": g.situacao()})


@bp.route("/api/gravar", methods=["POST"])
def api_gravar():
    """Um salvamento do app: {"ops": [...], "versao": a versão da página aberta}. Ver `gravacao.Gravador.aplicar`."""
    def fazer(g, quem, corpo):
        ops = corpo.get("ops")
        if not isinstance(ops, list) or not all(isinstance(o, dict) for o in ops):
            raise gravacao.Recusa("pedido de gravação inválido")
        return g.aplicar(ops, quem, corpo.get("versao") or 0)
    return _gravar(fazer)


@bp.route("/api/situacao")
def api_situacao():
    if not _grava():
        return jsonify(grava=False)
    return jsonify(grava=True, **gravacao.do_app(current_app.config).situacao())


@bp.route("/api/funcao/<nome>", methods=["POST"])
def api_funcao(nome: str):
    if nome.startswith("fin_"):
        return _gravar(lambda g, quem, corpo: g.chamar(nome, corpo.get("args") or {}, quem, corpo.get("versao") or 0))
    if nome == "fracttal-os":
        return _fracttal_os()
    if nome == "fracttal-sync":
        return _fracttal_sync()
    if nome != "fracttal-fotos":
        return jsonify(erro=SOMENTE_LEITURA), 405
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro), 503
    if _quem(est).get("status") != "aprovado":
        return jsonify(erro="Sem permissão."), 403
    folio = str((request.get_json(silent=True) or {}).get("folio") or "").strip()
    if not _FOLIO.match(folio):
        return jsonify(erro="Nº de OS inválido."), 400
    if folio not in leitura.folios(est):
        return jsonify(erro="Essa OS não é ronda da zeladoria."), 404
    from ...campo import nota_fracttal, ronda_fotos
    try:
        anexos = ronda_fotos.anexos(folio)
        sub = nota_fracttal.subtarefas_da_os(folio)
    except Exception:            # noqa: BLE001 — a cota de 200/min é da empresa: o Fracttal recusa e a tela avisa
        current_app.logger.warning("zeladoria: as fotos da OS %s não vieram do Fracttal", folio, exc_info=True)
        return jsonify(erro="O Fracttal não respondeu agora (pode ser o limite de consultas da empresa). "
                            "Tente de novo em 1 minuto."), 502
    fotos = [{"descricao": a.get("desc") or "", "url": url_for(".foto", folio=folio, i=a["i"]), "tipo": a.get("mime")}
             for a in anexos]
    checklist = [{"item": s.get("description") or "", "valor": s.get("value") or ""} for s in sub]
    return jsonify(folio=folio, fotos=fotos, checklist=checklist, validade_horas=24)


def _fracttal_sync():
    """O botão "Sincronizar com Fracttal" do app: relê as rondas na hora (`nexus/zeladoria/rondas_fracttal.py`). Até a
    troca, as rondas vêm da cópia do Radar, e o botão diz isso."""
    if not _grava():
        return jsonify(ok=False, gravadas=0, erro="Até a troca, as rondas vêm da cópia do Radar; o Nexus passa a ler o "
                                                  "Fracttal quando a gravação ligar.")
    if _de_outro_site():
        return jsonify(erro="Pedido de outro site."), 403
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro), 503
    if _quem(est).get("status") != "aprovado":
        return jsonify(erro="Sem permissão."), 403
    from ...zeladoria import rondas_fracttal
    return jsonify(rondas_fracttal.sincronizar(gravacao.do_app(current_app.config), forcar=_corpo().get("forcar") is True))


def _fracttal_os():
    """A consulta da OS pelo número (`nexus/zeladoria/fracttal_os.py`): só leitura no Fracttal, para quem está aprovado,
    até 10 números por pedido."""
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro), 503
    if _quem(est).get("status") != "aprovado":
        return jsonify(erro="Sem permissão."), 403
    from ...zeladoria import fracttal_os
    pedidos = _corpo().get("folios")
    if not isinstance(pedidos, list) or not pedidos or len(pedidos) > fracttal_os.LOTE:
        return jsonify(erro=f"Mande de 1 a {fracttal_os.LOTE} números de OS."), 400
    folios = [str(f).strip() for f in pedidos]
    if not all(fracttal_os.FOLIO.match(f) for f in folios):
        return jsonify(erro="Nº de OS inválido."), 400
    return jsonify(fracttal_os.consultar(list(dict.fromkeys(folios))))


def _contratos(est):
    from ...zeladoria import contratos_pdf
    return contratos_pdf, contratos_pdf.caminhos(est)


@bp.route("/api/contrato-pdf")
def api_contrato_pdf():
    """O "link assinado" do PDF do contrato (o `createSignedUrl` do arquivo `contratos-zeladoria` do Radar): o endereço do
    PDF no Nexus, se o arquivo já foi trazido (`nexus/zeladoria/contratos_pdf.py`)."""
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro), 503
    if _quem(est).get("status") != "aprovado":
        return jsonify(erro="Sem permissão."), 403
    cp, conhecidos = _contratos(est)
    caminho = (request.args.get("caminho") or "").strip()
    if caminho not in conhecidos:
        return jsonify(erro="Esse PDF não é de um contrato da zeladoria."), 404
    if not cp.existe(current_app.config, caminho):
        return jsonify(erro="O PDF deste contrato ainda não foi trazido do Supabase para o Nexus."), 404
    return jsonify(signedUrl=url_for(".contrato_pdf", caminho=caminho))


@bp.route("/contrato/<path:caminho>")
def contrato_pdf(caminho: str):
    est, _erro = _estado()
    if est is None:
        abort(503)
    if _quem(est).get("status") != "aprovado":
        abort(403)
    cp, conhecidos = _contratos(est)
    if caminho not in conhecidos or not cp.existe(current_app.config, caminho):
        abort(404)
    resp = send_file(cp.arquivo(current_app.config, caminho), mimetype="application/pdf", conditional=True,
                     download_name=caminho.rsplit("/", 1)[-1])
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


@bp.route("/contratos-pdf")
def contratos_pdf_pagina():
    """O envio dos PDFs dos contratos para o servidor do Nexus: só o administrador."""
    if not session.get("admin"):
        abort(403)
    est, erro = _estado()
    if est is None:
        return render_template("zeladoria/contratos_pdf.html", torre=TORRE, itens=[], erro=erro)
    cp, _c = _contratos(est)
    return render_template("zeladoria/contratos_pdf.html", torre=TORRE, itens=cp.situacao(current_app.config, est),
                           erro=None, max_mb=cp.MAX_MB)


@bp.route("/troca", methods=["GET", "POST"])
def troca():
    """O dia da troca (11/11/2026): o administrador liga a gravação pelo Nexus nesta máquina, sem a T.I.
    (`gravacao.ligar`; a regra no CLAUDE.md da torre, "A troca")."""
    if not session.get("admin"):
        abort(403)
    cfg = current_app.config
    erro = None
    if request.method == "POST":
        if _de_outro_site():
            abort(403)
        quer = request.form.get("ligar") == "1"
        quem = str((session.get("usuario") or {}).get("email") or "administrador")
        if gravacao.forcada(cfg):
            erro = "Nesta máquina quem decide é a variável NEXUS_ZELADORIA_GRAVA do .env; o botão não muda nada aqui."
        elif quer:
            est, erro = _estado()                 # liga só com a cópia inteira e legível no banco
            if est is not None:
                gravacao.ligar(cfg, True, quem)
                try:
                    gravacao.do_app(cfg)          # sobe o gravador agora (e as rondas do Fracttal), não no 1º clique
                except Exception as e:            # noqa: BLE001 — fica ligada; a tela mostra o motivo
                    erro = f"Ligada, mas o gravador não subiu agora: {e}"
        else:
            gravacao.ligar(cfg, False, quem)
        if not erro:
            return redirect(url_for(".troca"))
    est, erro_copia = _estado()
    g = gravacao._DO_APP.get("g") if _grava() else None
    return render_template("zeladoria/troca.html", torre=TORRE, grava=_grava(), forcada=gravacao.forcada(cfg),
                           chave=gravacao.interruptor(cfg), estado=est, erro=erro or erro_copia,
                           situacao=g.situacao() if g else None, maquina=request.host)


@bp.route("/api/contratos/enviar", methods=["POST"])
def api_contratos_enviar():
    if not session.get("admin"):
        return jsonify(erro="Só o administrador envia os PDFs."), 403
    if _de_outro_site():
        return jsonify(erro="Pedido de outro site."), 403
    # o limite geral do Nexus é 25 MB por pedido; dois contratos têm 27,5 MB (06/11/2026: voltaram 413). Só esta rota,
    # só do administrador, aceita o teto dos PDFs, e antes de o corpo ser lido
    from ...zeladoria import contratos_pdf
    request.max_content_length = (contratos_pdf.MAX_MB + 1) * contratos_pdf.MB
    est, erro = _estado()
    if est is None:
        return jsonify(erro=erro), 503
    cp, conhecidos = _contratos(est)
    caminho = (request.form.get("caminho") or "").strip()
    arq = request.files.get("arquivo")
    if caminho not in conhecidos:
        return jsonify(erro="Esse caminho não é de um PDF da cópia."), 400
    if arq is None:
        return jsonify(erro="Faltou o arquivo."), 400
    try:
        tamanho = cp.guardar(current_app.config, caminho, arq.stream.read(cp.MAX_MB * cp.MB + 1))
    except cp.Recusado as e:
        return jsonify(erro=str(e)), 400
    return jsonify(caminho=caminho, mb=round(tamanho / cp.MB, 1))


@bp.route("/foto/<folio>/<int:i>")
def foto(folio: str, i: int):
    """A foto da ronda pelo Nexus (o link assinado do Fracttal fica no servidor), como na tela de Rondas do Campo."""
    if not _FOLIO.match(folio):
        abort(404)
    est, _erro = _estado()
    if est is None:
        abort(503)
    if _quem(est).get("status") != "aprovado":
        abort(403)
    if folio not in leitura.folios(est):
        abort(404)
    from ...campo import ronda_fotos
    fazer = ronda_fotos.miniatura if request.args.get("mini") else ronda_fotos.tela
    try:
        corpo, mime = fazer(folio, i)
    except Exception:            # noqa: BLE001 — foto que sumiu do Fracttal ou cota da empresa
        abort(404)
    return Response(corpo, mimetype=mime, headers={"Cache-Control": "private, max-age=3600"})


@bp.route("/api/cronograma", methods=["GET", "OPTIONS"])
def cronograma_api():
    """O link do cronograma para o app central (o `cronograma-api` do Radar; `nexus/zeladoria/cronograma_api.py`). Rota
    pública (`auth.ROTAS_PUBLICAS`): vale a chave no header `x-api-key`, nunca a sessão."""
    from ...auth import chaves
    from ...zeladoria import cronograma_api as CA

    def resp(corpo, status=200):
        r = jsonify(corpo)
        r.status_code = status
        r.headers.update({**CA.CORS, "Cache-Control": "no-store"})
        return r
    if request.method == "OPTIONS":
        return resp("ok")
    esperada = chaves.valor(CA.CHAVE)
    if not esperada:
        return resp({"erro": "API ainda não configurada (falta a chave no Nexus)."}, 503)
    if not CA.chave_confere(esperada, request.headers.get("x-api-key")):
        return resp({"erro": "Chave inválida."}, 401)
    try:
        est = leitura.estado(current_app.config)
    except leitura.BancoFora:
        return resp({"erro": "Falha ao ler o cronograma."}, 502)
    except leitura.CopiaAusente:
        return resp({"erro": "Cronograma ainda não publicado. Abra a Zeladoria no Nexus uma vez para publicar."}, 503)
    status, corpo = CA.responder(est, request.args)
    return resp(corpo, status)


from . import os_campo, seguranca_os  # noqa: E402,F401 — a OS pelo link do terceiro: as rotas no mesmo bp
from . import contas_terceiros  # noqa: E402,F401 — as contas das empresas terceiras (07/12/2026)
from . import osg_nota  # noqa: E402 — o Levar à nota, em /os/_nexus/osg (o cookie do Fracttal só chega em /os)
osg_nota.registrar(bp)
from . import servicos_tela  # noqa: E402,F401 — o serviço de zeladoria: criar, revisar, devolver, cancelar (07/12/2026)
from . import servico_os  # noqa: E402 — a OS do Fracttal do serviço, em /os/_nexus/servico (o cookie do Fracttal)
servico_os.registrar(bp)
