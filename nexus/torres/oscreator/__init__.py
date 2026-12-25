"""Torre OS Creator: o criador de OS da Grid dentro do Nexus.

As telas seguem as seções do OS Creator web: Início (consulta, setores e solicitações), Histórico de OS, Setores,
Solicitação e Clonagem de OS. Ele nasceu no repo Grid-Co-CODE/oem (os_creator/os_web, servido em /os/* pela plataforma, no
5090) e mora nesta pasta desde 30/09/2026 (README.md), servido pelo próprio Nexus em /os/* depois do portão de login
(ponte.py). Desde 31/10/2026 o Nexus é a casa dele: o oem está congelado. O login no Fracttal continua por pessoa, na tela
do próprio OS Creator.
"""
from flask import redirect, render_template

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
        # a versão de celular (23/12/2026): a página é do Nexus, sem a moldura, e quem tem qualquer tela do OS Creator a vê.
        # Só no menu do celular (25/12/2026, `so_celular`); lá quem mais leva a ela é a faixa do alto (`abrir.html`)
        Tela("pocket", "OS Creator Pocket",
             "Como peço, crio e consulto uma OS pelo celular, falando ou escrevendo?",
             "As mesmas rotas do OS Creator web + a Nexus IA + Fracttal", com_a_torre=True, so_celular=True),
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
    """O OS Creator Pocket: página do Nexus, que chama as rotas do OS Creator em /os/api (o login do Fracttal é o dele)."""
    return render_template("oscreator/pocket.html", torre=TORRE, tela=TORRE.tela("pocket"))


# A ponte /os/* fica FORA do /t/os (o OS Creator gera links /os/... absolutos). Entra no app junto com a torre, para
# a descoberta por pasta continuar sendo o único registro — tirar a pasta tira a ponte.
bp.record_once(lambda estado: estado.app.register_blueprint(bp_raiz))
