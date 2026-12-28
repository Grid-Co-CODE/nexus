"""Torre OS Creator: o criador de OS da Grid dentro do Nexus.

As telas seguem as seções do OS Creator web: Início (consulta, setores e solicitações), Histórico de OS, Setores,
Solicitação e Clonagem de OS. Ele nasceu no repo Grid-Co-CODE/oem (os_creator/os_web, servido em /os/* pela plataforma, no
5090) e mora nesta pasta desde 30/09/2026 (README.md), servido pelo próprio Nexus em /os/* depois do portão de login
(ponte.py). Desde 31/10/2026 o Nexus é a casa dele: o oem está congelado. O login no Fracttal continua por pessoa, na tela
do próprio OS Creator.
"""
from flask import jsonify, redirect, render_template

from ... import pocket as P
from ...campo import chamados_do_cliente, visao
from ...pocket import usinas as pocket_usinas
from ...prefixo import na_raiz
from ..modelo import Tela, Torre
from .ponte import abrir, bp_raiz

TORRE = Torre(
    id="os",
    nome="OS Creator",
    ordem=120,
    icone="clipboard-text",
    descricao="Criar, consultar e clonar OS no Fracttal, por setor.",
    telas=[
        Tela("inicio", "Início",
             "Que OS eu crio ou consulto agora?",
             "OS Creator web (tela inicial: consulta, setores e solicitações) + Fracttal",
             # o clique em "OS Creator" no menu abre o Início, que saiu da lista (Levi, 23/12/2026)
             capa=True),
        Tela("historico", "Histórico de OS",
             "Que OS eu criei ou foram atribuídas a mim, e em que situação estão?",
             "Fracttal, pelas visões de histórico do OS Creator web (criadas, atribuídas, período)"),
        Tela("ativos", "Ativos Fracttal",
             "Que ativos o Fracttal tem em cada usina?",
             "Fracttal, pela tela de Ativos do OS Creator web"),
        # Os setores saíram de um item só ("Setores") para um item cada (Levi, 04/10/2026).
        Tela("performance", "Performance", "Que OS a Performance abre?", "Setor Performance do OS Creator web"),
        Tela("cos", "COS", "Que OS o COS abre: desligamento, religamento e inspeção?", "Setor COS do OS Creator web"),
        Tela("pcm", "PCM", "O que o PCM planeja, recebe na fila e já atendeu?", "Setor PCM do OS Creator web"),
        Tela("chamados", "Chamados", "Que chamados de garantia estão abertos e com quem?", "Setor Chamados do OS Creator web"),
        # a Engenharia saiu daqui e do Início (Levi, 23/12/2026: "A parte de engenharia, pode tirar do início e pode tirar
        # dessas abinhas, tá? Não vai ser necessária"): o endereço antigo leva ao Início, e a /os/engenharia segue de pé
        # o Criar OS do zero no menu (12/11/2026, sugestão de uma colega da Performance: "Adicionar opção de OS Tradicional no
        # Nexus e uma OS com várias tarefas"): existia só pelo cartão do Início do OS Creator, sem tela para liberar ao
        # setor em Base → Acessos. Várias tarefas numa OS é o "Agrupar em 1 OS" de lá, com mais de um ativo marcado
        # "OS do zero" desde 23/12/2026 (Levi: "Em tradicional, troca para OS do zero"); o id e o endereço ficaram
        Tela("tradicional", "OS do zero",
             "Como crio uma OS do zero, com um ou vários ativos (uma tarefa por ativo)?",
             "OS do zero do OS Creator web + Fracttal"),
        Tela("solicitacao", "Solicitação",
             "Como peço uma OS ao PCM e acompanho o pedido?",
             "Solicitações do OS Creator web + Fila do PCM"),
        Tela("clonagem", "Clonagem de OS",
             "Como reaproveito uma OS existente para abrir outra igual?",
             "Fracttal, pela clonagem do OS Creator web"),
        # a versão de celular do Nexus (27/12/2026; `nexus/pocket`): nasceu em 23/12 como a do OS Creator, e o endereço ficou.
        # No menu ela é um item à parte, embaixo do Início e só no celular (`base.html`); a faixa do alto do OS Creator também
        # leva a ela (`abrir.html`)
        Tela("pocket", "Nexus Pocket",
             "Como vejo as ocorrências, as rondas e as usinas, e crio OS, pelo celular?",
             "As telas de cada área do Nexus, em versão de celular", acompanha=tuple(tela for _area, tela in P.AREAS)),
    ],
)

bp = TORRE.criar_blueprint(__name__)

# Uma view por tela: a rota fixa vence o placeholder genérico /<tela_id>.
for _tela in TORRE.telas:
    if _tela.id == "pocket":
        continue
    bp.add_url_rule(f"/{_tela.id}", endpoint=f"abrir_{_tela.id}", view_func=abrir(TORRE, _tela.id))


@bp.route("/engenharia")
def engenharia_saiu():
    """O endereço salvo da tela que saiu do menu (23/12/2026) leva ao Início do OS Creator."""
    return redirect(na_raiz("/t/os/inicio"), 302)


@bp.route("/pocket")
def pocket():
    """O Nexus Pocket (27/12/2026): a versão de celular do Nexus. Nasceu aqui, só com o OS Creator, e o endereço ficou."""
    return render_template("oscreator/pocket.html", torre=TORRE, tela=TORRE.tela("pocket"), areas=P.areas())


@bp.route("/pocket/dados/usinas")
def pocket_dados_usinas():
    """As usinas da barra, da busca e do Falar. Só esta leitura do Pocket mora aqui, porque serve a quem tem QUALQUER das cinco
    opções; as de cada opção moram no endereço da tela dona, onde o portão confere a marca certa."""
    def ler():
        catalogo = chamados_do_cliente._catalogo()                     # o da memória, sem rede; None logo depois de subir
        return {"usinas": pocket_usinas.lista(visao._Base(), catalogo), "sem_os": catalogo is None}
    r = visao._ler("pocket_usinas", ler)
    resposta = jsonify({"ok": False, "erro": P.frase(r.erro)} if r.erro else {"ok": True, **r.dados})
    resposta.status_code = 503 if r.erro else 200
    resposta.headers["Cache-Control"] = "private, no-store"
    return resposta


# A ponte /os/* fica FORA do /t/os (o OS Creator gera links /os/... absolutos). Entra no app junto com a torre, para
# a descoberta por pasta continuar sendo o único registro — tirar a pasta tira a ponte.
bp.record_once(lambda estado: estado.app.register_blueprint(bp_raiz))
