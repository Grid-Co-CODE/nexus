"""O recorte do Histórico: os filtros da tabela (Cliente, Usina, Tipo de ativo, Tipo de tarefa, Responsável, Solicitante e a
busca por texto) valendo ANTES do teto da lista (23/12/2026).

Levi, 23/12/2026: "Muitas vezes a pessoa quer ver as OS de uma usina específica. [...] Lê-se 3.000 OS de usinas, de todas as
usinas possíveis, e aí filtra a usina que a pessoa quer. E aí diz que não conseguiu pegar tudo [...] dentro desses 3.000 aí,
tinha só tipo 200 daquela usina". Era assim: o servidor ficava com as 2.000 OS mais novas do período, de todas as usinas, e o
filtro da usina era do navegador, sobre essas 2.000; as mais antigas da usina nunca chegavam.

A regra: o período que CABE no teto vai inteiro para a tela, e ali o filtro é do navegador, na hora, sem pedido (como sempre
foi). O que PASSA do teto é recortado aqui, no servidor, e só depois cortado. As contas são as mesmas do `aplica()` da página
(templates/historico.html): mudou uma, muda a outra.

As opções das listas (`Opcoes`) também saem do período inteiro quando ele passa do teto: com a lista já recortada numa usina,
o Responsável só ofereceria quem trabalhou nela.
"""

CAMPOS = ("cliente", "usina", "tipo", "tarefa", "resp", "solicitante")
_TEXTO = ("folio", "cliente", "usina", "ativo", "descricao", "status")


def tarefas_da(linha) -> list:
    return [t for t in str(linha.get("tipo_tarefa") or "").split(" / ") if t]


def texto_da(linha) -> str:
    """O texto em que a busca procura: o `data-texto` da linha mais o tipo de tarefa, como na página."""
    etiquetas = ", ".join(e.get("nome") or "" for e in (linha.get("etiquetas") or []) if isinstance(e, dict))
    return (" ".join(str(linha.get(k) or "") for k in _TEXTO) + " " + etiquetas + " "
            + str(linha.get("tipo_tarefa") or "")).lower()


class Recorte:
    """O que a pessoa escolheu nos filtros da tabela. `campos`: {campo: [valores]}; `solicitante`: a função que diz quem
    pediu a solicitação de cada OS (`rotas.SOLICITANTE_DA_OS`), ou None. Vazio é falso: não recorta nada."""

    def __init__(self, campos=None, busca="", solicitante=None):
        self.campos = {c: frozenset(v for v in ((campos or {}).get(c) or ()) if v) for c in CAMPOS}
        self.busca = str(busca or "").strip().lower()
        self.solicitante = solicitante

    def __bool__(self):
        return bool(self.busca) or any(self.campos.values())

    @property
    def chave(self) -> tuple:
        """O que distingue este recorte de outro na memória das listas. O mapa de quem pediu muda durante o dia: a versão
        dele entra quando o filtro é por ele."""
        versao = self.solicitante.versao() if self.solicitante and self.campos["solicitante"] else None
        return tuple(tuple(sorted(self.campos[c])) for c in CAMPOS) + (self.busca, versao)

    def sem_tarefa(self) -> "Recorte":
        """O recorte que se sabe só pela listagem do Fracttal: o tipo de tarefa vem de outra leitura, em lotes de 130 OS, e
        lê-lo do período inteiro para depois cortar gastaria a cota da empresa."""
        return Recorte({c: v for c, v in self.campos.items() if c != "tarefa"}, self.busca, self.solicitante)

    def quem_pediu(self, linha) -> str:
        return (self.solicitante(linha.get("id")) if self.solicitante else "") or ""

    def serve(self, linha) -> bool:
        f = self.campos
        return ((not f["cliente"] or linha.get("cliente") in f["cliente"])
                and (not f["usina"] or linha.get("usina") in f["usina"])
                and (not f["tipo"] or linha.get("tipo") in f["tipo"])
                and (not f["resp"] or (linha.get("atribuido_a") or "") in f["resp"])
                and (not f["tarefa"] or any(t in f["tarefa"] for t in tarefas_da(linha)))
                and (not f["solicitante"] or self.quem_pediu(linha) in f["solicitante"])
                and (not self.busca or self.busca in texto_da(linha)))


class Opcoes:
    """Os valores que o período inteiro tem em cada lista de filtro que sai das próprias OS (o Cliente e a Usina vêm do
    catálogo)."""

    def __init__(self, recorte):
        self._recorte = recorte
        self.tipo, self.tarefa, self.resp, self.solicitante = set(), set(), set(), set()

    def soma(self, linha) -> None:
        self.tipo.add(linha.get("tipo") or "")
        self.tarefa.update(tarefas_da(linha))
        self.resp.add(str(linha.get("atribuido_a") or "").strip())
        self.solicitante.add(self._recorte.quem_pediu(linha))

    def prontas(self) -> dict:
        return {k: getattr(self, k) - {"", "—"} for k in ("tipo", "tarefa", "resp", "solicitante")}


def recortar(itens, recorte, linha=None) -> tuple:
    """(os que servem, as opções do período inteiro) de um período que passa do teto. `linha(item)`: a linha da tela de cada
    item, quando ele ainda não é uma (o registro da lista central): uma por vez, sem guardar as do período todo."""
    opcoes, ficam = Opcoes(recorte), []
    for item in itens:
        l = linha(item) if linha else item
        opcoes.soma(l)
        if recorte.serve(l):
            ficam.append(item)
    return ficam, opcoes.prontas()
