"""A Personalização do Nexus e os números do menu lateral (23/12/2026).

Levi, vendo o esboço da barra de ícones: "Eu gostei, só que eu acho que nem é todo mundo que vai entender [...] Coloca isso
como opção [...] quando a pessoa clica no usuário [...] Embaixo do paleta Nexus pode ter assim, personalização. A pessoa
consegue personalizar a barra lateral, talvez mudar a paleta de cores também". A escolha é de cada pessoa e mora no cookie
do navegador, como o tema: é gosto, não é dado de negócio, e a página já nasce certa, sem piscar. Quem não escolheu nada vê
o Nexus de sempre. O cliente (e o Modo cliente) não tem: o que ele vê é a identidade da Grid.

Para todos, sem escolher nada: o número vermelho do que espera a pessoa ("na caixa de entrada tem alguma coisa, então em
comando já vai aparecer o número. Aí quando a pessoa expande o comando, aí o número vai ficar ali do lado da caixa de
entrada"). É a MESMA conta do sino (`casca._sino` e `casca._sino_demandas`), para os dois nunca discordarem, e só das
cópias: nenhuma página espera o banco por causa dele.
"""
from flask import request, session

from ..auth import setor_telas

COOKIE_BARRA = "nexus_barra"
COOKIE_PALETA = "nexus_paleta"

BARRAS = (
    ("lista", "Visual padrão", "Áreas em lista, com as telas abaixo de cada uma."),
    ("icones", "Visual alternativo", "Áreas em coluna, com ícone e legenda. As telas são exibidas ao lado, em grupos."),
)
# Os temas (27/12/2026). Nasceram em 23/12 como paletas, só a troca de cor, e o Levi viu: "parece que passaram um filtro. Um
# filtro de cor por cima da tela". Agora cada um tem a letra, a forma e o fundo dele: as cores em static/paletas.css, o resto
# em static/temas.css; o semáforo é o mesmo em todos. A chave do cookie segue `paleta`, para ninguém perder a escolha.
PALETAS = (
    ("grid", "Grid", "Azul-marinho e verde, com a célula do painel solar ao fundo. Estilo padrão."),
    ("fria", "Fria", "Vidro translúcido, cantos amplos e letra leve."),
    ("quente", "Quente", "Luz de fim de tarde, cartões sem borda e cantos macios."),
    ("dark", "Dark", "Preto, com linhas finas e destaque branco."),
    ("cyberpunk", "Cyberpunk", "Cantos chanfrados, malha ao fundo, ciano e magenta."),
    ("indie", "Indie", "Papel impresso, título com serifa e sombra deslocada."),
)
# A letra de cada tema no Google Fonts. Só os pesos daqui: o que uma tela pedir acima deles sai no mais forte que o tema tem.
FONTES = {
    "grid": ("Poppins:wght@400;500;600;700", "Raleway:wght@700;800"),
    "fria": ("Red+Hat+Text:wght@400;500;600;700", "Red+Hat+Display:wght@400;500"),
    "quente": ("Figtree:wght@400;500;600;700", "Bricolage+Grotesque:wght@600;700"),
    "dark": ("Geist:wght@400;500;600",),
    "cyberpunk": ("Chakra+Petch:wght@400;500;600;700",),
    "indie": ("Karla:wght@400;500;600;700", "Young+Serif"),
}
MONO = "IBM+Plex+Mono:wght@400;500"


def fontes(*temas: str) -> str:
    """O pedido das letras ao Google Fonts (o que vem depois do `css2?`): as do tema da pessoa e a de número fixo. A
    Personalização pede as dos seis."""
    familias = [f for t in temas or ("grid",) for f in FONTES[t]] + [MONO]
    return "family=" + "&family=".join(familias) + "&display=swap"


def tem() -> bool:
    """Quem personaliza: quem entrou e é da Grid. O cliente e o administrador no Modo cliente ficam com o de sempre."""
    return (bool(session.get("logado")) and session.get("via") != "cliente" and not setor_telas.em_modo_cliente()
            and not setor_telas.visao_de_tecnico())


def _do_cookie(nome: str, opcoes: tuple) -> str:
    v = request.cookies.get(nome, "")
    return v if any(v == o[0] for o in opcoes) else opcoes[0][0]


def barra() -> str:
    return _do_cookie(COOKIE_BARRA, BARRAS) if tem() else BARRAS[0][0]


def paleta() -> str:
    return _do_cookie(COOKIE_PALETA, PALETAS) if tem() else PALETAS[0][0]


# ── a barra de ícones: as telas de cada área em grupos ──
# A torre que não está aqui é uma lista só. A tela nova que ninguém pôs num grupo vai para o fim, em "Outras": não some.
GRUPOS = {
    "campo": [("Visões", ("usinas", "responsaveis", "gestor")),
              ("Rotina", ("aprovacao", "almoxarifado", "equipe", "rondas")),
              ("Consulta", ("ranking", "clima", "guia-app"))],
    "cos": [("Agora", ("console", "monitoramento", "mesa", "eventos")),
            ("Turno", ("turno", "ronda", "religamentos", "acionamentos")),
            ("Conferir", ("normalizacoes", "fechamento", "conferencia-os", "validacao")),
            ("Resultado", ("acompanhamento", "desempenho", "ocorrencias"))],
    "pcm": [("Semana", ("quadro", "fora-da-programacao", "tecnicos-por-usina", "gerar")),
            ("Acompanhar", ("insights", "tarefas", "acompanhamento", "os-fora-do-app", "gestao", "52-semanas",
                            "torre-de-controle")),
            ("Material", ("pecas",))],
    "performance": [("Agora", ("sala-de-controle",)),
                    ("Analisar", ("analise-das-usinas", "analise-de-inversores", "gerencial")),
                    ("Conferir", ("validacao", "limitacoes", "monitor-ronda", "comentarios")),
                    ("Equipe", ("equipe",))],
    "zeladoria": [("Acompanhar", ("visao-geral", "criticidade", "prioridades", "farol-contratual")),
                  ("Serviço", ("cotacoes", "servicos", "planejamento", "seguranca-os", "danos")),
                  ("Fornecedores", ("fornecedores", "contratos", "documentacao", "financeiro")),
                  ("Ajustes", ("usuarios", "lixeira"))],
    "hseq": [("Agora", ("mesa", "apr-pt", "incidentes")),
             ("Em dia", ("emergencia", "extintores", "epi", "colaboradores", "riscos", "dss"))],
    "base": [("Cadastro", ("registro-mestre", "clientes", "equipes", "equipamentos")),
             ("Dados", ("governanca", "qualidade", "chaves-fontes")),
             ("Acesso e avisos", ("acessos", "emails-automaticos", "notificacoes", "como-usar"))],
    "os": [("Consultar", ("historico", "ativos")),
           ("Abrir OS", ("performance", "cos", "pcm", "chamados", "tradicional", "solicitacao", "clonagem"))],
}


def agrupar(menu: list[dict]) -> None:
    """Põe as telas de cada área na ordem dos grupos, com o nome do grupo na primeira de cada um. As mesmas telas, nenhuma a
    mais nem a menos: só a ordem muda, e o clique no símbolo segue levando à primeira da lista de sempre (`primeira`)."""
    for t in menu:
        grupos = GRUPOS.get(t["id"])
        if not grupos:
            continue
        por_id = {s["id"]: s for s in t["telas"]}
        telas = []
        for nome, ids in grupos:
            deste = [por_id.pop(i) for i in ids if i in por_id]
            if deste:
                deste[0]["grupo"] = nome
                telas += deste
        if por_id:
            resto = list(por_id.values())
            resto[0]["grupo"] = "Outras"
            telas += resto
        t["telas"] = telas


def amostra(menu: list[dict]) -> dict | None:
    """A miniatura de cada barra lateral na Personalização, com as áreas da própria pessoa: as seis primeiras e, aberta, a
    primeira delas que tem grupos e três telas ou mais. 25/12/2026, Levi: "não vi a personalização de barra lateral com o
    visual alternativo, tem que ter!". Ela estava no alto da página, num desenho de tracinhos chamado "Ícones"."""
    areas = menu[:6]
    if not areas:
        return None
    aberta = next((t for t in areas if t["id"] in GRUPOS and t["id"] != "campo" and len(t["telas"]) >= 3), areas[0])
    nomes = {s["id"]: s["nome"] for s in aberta["telas"]}
    grupos = [(g, [nomes[i] for i in ids if i in nomes][:3]) for g, ids in GRUPOS.get(aberta["id"], ())]
    return {"areas": areas, "aberta": aberta["id"], "nome": aberta["nome"], "telas": [s["nome"] for s in aberta["telas"][:3]],
            "grupos": [g for g in grupos if g[1]][:2]}


# ── os números do menu ──
def contar(menu: list[dict], sino: dict | None, demandas: dict | None, do_tecnico: int = 0) -> None:
    """O que espera a pessoa, ao lado da tela (`conta`) e somado na área (`conta`). A Caixa de entrada soma o que o sino
    manda para ela: as demandas, os pedidos ao setor e as menções. Os insights não entram, como não entram no sino (eram
    mais de mil e escondiam o resto)."""
    sino, demandas = sino or {}, demandas or {}
    contas = {
        "comando/caixa-de-entrada": (demandas.get("n_demandas") or 0) + (sino.get("n_pedidos") or 0)
                                    + (sino.get("n_mencoes") or 0),
        "comando/contestacoes": demandas.get("n_contestacoes") or 0,
        "tecnico/caixa": do_tecnico,             # o técnico não tem sino: o número dele vem à parte (25/12/2026)
    }
    for t in menu:
        t["conta"] = 0
        for s in t["telas"]:
            s["conta"] = contas.get(f"{t['id']}/{s['id']}", 0)
            t["conta"] += s["conta"]
