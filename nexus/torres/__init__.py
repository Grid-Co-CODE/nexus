"""Descoberta das torres: cada subpasta com TORRE e bp vira uma torre registrada.

Assim o programador do COS cria telas em nexus/torres/cos/ sem tocar em nenhum outro arquivo, e uma
torre nova não depende de alguém lembrar de registrá-la num lugar central.
"""
import importlib
import pkgutil

from .modelo import Tela, Torre

__all__ = ["Tela", "Torre", "descobrir_torres", "registrar_torres", "montar_menu", "telas_com_conteudo", "tela_no_inicio"]


def _modulos():
    for info in pkgutil.iter_modules(__path__):
        if info.ispkg:
            yield importlib.import_module(f"{__name__}.{info.name}")


def descobrir_torres() -> list[Torre]:
    torres = [m.TORRE for m in _modulos() if hasattr(m, "TORRE")]
    return sorted(torres, key=lambda t: t.ordem)


def registrar_torres(app) -> None:
    for modulo in _modulos():
        if hasattr(modulo, "bp"):
            app.register_blueprint(modulo.bp)
    app.extensions["nexus_torres"] = descobrir_torres()


def telas_com_conteudo(app) -> frozenset[str]:
    """Endereços das telas que já têm view própria, e não o placeholder genérico da torre.

    É o que pinta de verde o menu, para o Levi ir vendo o progresso (04/10/2026). Sai do mapa de rotas, e não de uma
    lista à mão: quem constrói uma tela não precisa lembrar de marcá-la, e uma marca esquecida não mente.

    As molduras da Performance (porta única) só contam com a porta ligada (`moldura.SO_COM_A_PORTA`): sem a chave elas
    abrem o aviso "ainda não ligada", e o verde mentiria (revisão de 10/10/2026). A configuração não muda depois do boot,
    então a conta continua sendo uma só.
    """
    from werkzeug.exceptions import HTTPException

    from .moldura import SO_COM_A_PORTA, estado_da_porta

    porta_ligada = estado_da_porta(app.config)["ligada"]
    rotas = app.url_map.bind("localhost")
    prontas = set()
    for torre in app.extensions["nexus_torres"]:
        for tela in torre.telas:
            url = f"/t/{torre.id}/{tela.id}"
            try:
                endpoint, _ = rotas.match(url, method="GET")
            except HTTPException:
                continue
            if endpoint == f"torre_{torre.id}.placeholder" or (endpoint in SO_COM_A_PORTA and not porta_ligada):
                continue
            prontas.add(url)
    return frozenset(prontas)


def descendentes_de(t: Torre, pai: str) -> list:
    """As telas de dentro de `pai`, e as de dentro delas (09/12/2026, a Validação de dados: o Recoleta é de dentro da
    Coletas, que é de dentro da Validação)."""
    filhas = [f for f in t.telas if f.dentro_de == pai]
    return filhas + [n for f in filhas for n in descendentes_de(t, f.id)]


def tela_no_inicio(torres: list[Torre], caminho: str) -> bool:
    """Se `caminho` é de uma tela que o administrador tem no Início dele (`Tela.no_inicio`; 14/12/2026, a Visão
    gerencial): a tela e as rotas de dentro dela. É o que a casca usa para acender o Início no lugar do item que
    saiu do menu."""
    if not caminho.startswith("/t/"):
        return False
    torre_id, _, resto = caminho[3:].partition("/")
    torre = next((t for t in torres if t.id == torre_id), None)
    return bool(torre) and any(s.no_inicio and (resto == s.id or resto.startswith(s.id + "/")) for s in torre.telas)


def montar_menu(torres: list[Torre], torre_atual: str | None, prontas: frozenset[str] = frozenset(),
                liberadas: set[str] | None = None, cliente: bool = False, tecnico: bool = False) -> list[dict]:
    """As torres na ordem do catálogo, só com as telas que o setor da pessoa vê (`liberadas`, chaves `torre/tela`; None =
    tudo, o administrador). Torre sem nenhuma tela liberada some. A tela só do cliente (`Tela.so_do_cliente`) entra só
    no menu do cliente e do Modo cliente (`cliente`). A cadeira (a torre dela subia para o topo) saiu em
    12/10/2026: os setores a substituíram (Base → Acessos).
    A tela que o administrador já tem no Início dele (`Tela.no_inicio`, 14/12/2026, a Visão gerencial) não é item de
    quem vê tudo; o setor que a tem marcada segue com o item (o Início dele é outro).

    O Início não entra aqui: é um botão da casca, fixo no topo do menu. Antes era uma torre cujo
    primeiro sub-item era o próprio Início, o que não fazia sentido para quem usa (Levi, 29/09).
    """
    menu = []

    def ve(t, s):
        # a tela do técnico (`Tela.do_tecnico`, 25/12/2026) só no menu dele (`tecnico`); no dele, só as `liberadas`: elas e,
        # para quem também é gestor de contrato, a Visão do gestor
        return ((liberadas is not None if tecnico else not s.do_tecnico) and (cliente or not s.so_do_cliente)
                and (liberadas is None or f"{t.id}/{s.id}" in liberadas))

    def ve_o_item(t, s):
        # o item com telas por dentro aparece para quem tem uma delas (09/12/2026, a Validação de dados: quem tem só as
        # ETMs vê o item), a mesma regra do setor_telas.com_as_de_fora, sem depender de quem chama ter aplicado ela
        return ve(t, s) or (liberadas is not None and (cliente or not s.so_do_cliente)
                            and any(f"{t.id}/{f.id}" in liberadas for f in descendentes_de(t, s.id)))

    for t in sorted(torres, key=lambda t: t.ordem):
        # a tela que abre por dentro de outra (`Tela.dentro_de`, os relatórios da Central de emissão, 13/10/2026) não é
        # item: entra nas `filhas` da outra, que acende quando ela está aberta. A `pergunta` e as de `dentro` (só as que a
        # pessoa abre, a mesma regra do `setor_telas.pode`) são da busca do menu (14/11/2026, Levi: "um campo de busca
        # para a pessoa digitar palavras-chave e aí já aparece tudo"): o "Relatório semanal" se acha pelo nome, debaixo
        # da Central de emissão, sem virar item do menu
        def descendentes(pai):
            return descendentes_de(t, pai)

        telas = [{"id": s.id, "nome": s.nome, "url": f"/t/{t.id}/{s.id}", "pronta": f"/t/{t.id}/{s.id}" in prontas,
                  "pergunta": s.pergunta, "so_celular": s.so_celular,
                  "filhas": [f"/t/{t.id}/{f.id}" for f in descendentes(s.id)],
                  # o item acende também nas sub-rotas dele e das telas por dentro (09/12/2026: o Satélite, em
                  # /t/performance/etm/satelite, acende a Validação de dados; desde 22/12/2026 vale para todo item: as
                  # partes do Almoxarifado, em /t/pcm/pecas/…, deixavam o menu sem nada aceso)
                  "prefixos": tuple(f"/t/{t.id}/{x}/" for x in [s.id] + [f.id for f in descendentes(s.id)]),
                  "dentro": [{"nome": f.nome, "url": f"/t/{t.id}/{f.id}", "pergunta": f.pergunta,
                              "pronta": f"/t/{t.id}/{f.id}" in prontas}
                             for f in descendentes(s.id) if ve(t, f)]}
                 for s in t.telas if not s.dentro_de and not s.capa and ve_o_item(t, s)
                 and not (s.no_inicio and liberadas is None)]
        # a tela que o clique no nome da torre abre (`Tela.capa`, 23/12/2026, o Início do OS Creator): não é item. Quem só
        # tem ela liberada segue vendo a torre
        capa = next(({"nome": s.nome, "url": f"/t/{t.id}/{s.id}", "pergunta": s.pergunta}
                     for s in t.telas if s.capa and ve(t, s)), None)
        if not telas and not capa:
            continue
        menu.append({
            "id": t.id,
            "nome": t.nome,
            "icone": t.icone,
            "aberta": t.id == torre_atual,
            "capa": capa,
            "telas": telas,
            "prontas": sum(s["pronta"] for s in telas) + (capa is not None and capa["url"] in prontas),
        })
    return menu
