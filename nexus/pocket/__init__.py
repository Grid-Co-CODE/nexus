"""O Nexus Pocket (27/12/2026): o Nexus de celular, com cinco opções (Ocorrências, Rondas, Analisar usinas, Tempo real e o OS
Creator) e a usina que vale para todas. Aqui ficam as opções de cada pessoa e os dados que só ele lê; a página é a tela
`pocket` da torre OS Creator, onde ele nasceu, e o que aparece no celular é o `static/pocket` (ver o CLAUDE.md desta pasta).
"""
import re

from ..auth import setor_telas as ST

# cada opção é uma tela que já existe, em versão de celular: quem a abre no computador a vê aqui, sem marca nova em Base →
# Acessos (`Tela.acompanha`). Com a barra no fim, qualquer tela da torre serve
AREAS = (("ocorrencias", "cos/normalizacoes"), ("rondas", "campo/rondas"), ("analise", "performance/analise-das-usinas"),
         ("tempo", "performance/sala-de-controle"), ("os", "os/"))


def areas_de(telas: set[str] | None) -> list[str]:
    """As opções de quem tem estas `telas` (None = todas, o administrador), na ordem da página."""
    return [a for a, tela in AREAS if telas is None or ST.tem_alguma(telas, (tela,))]


def areas() -> list[str]:
    """As opções da sessão de agora. O cliente e o técnico de campo, nenhuma: o cliente pode ter as Rondas e as Ocorrências
    marcadas, mas na versão que recorta pelas usinas dele, e o Pocket não recorta."""
    if ST.visao_de_cliente() or ST.visao_de_tecnico():
        return []
    a = ST.acesso()
    return areas_de(None if a["tudo"] else a["telas"])


def frase(motivo: str) -> str:
    """O motivo de uma leitura que falhou, na letra do Pocket: sem o nome do erro do Python que a tela do computador traz entre
    parênteses ("o Andamento não respondeu (URLError)"), sem o código HTTP, sem a primeira pessoa e com a fonte pelo nome que as
    pessoas conhecem: "Em andamento" é também uma aba da tela, e o Andamento, o sistema do COS."""
    t = re.sub(r" \([A-Z]\w+\)(?=$|;)", "", motivo.strip().rstrip("."))
    t = re.sub(r"\brespondeu (\d{3}\b|algo que não é JSON)", "não respondeu", t)
    t = t.replace("o Andamento", "o COS").replace("Não consegui", "Não foi possível")
    return t[:1].upper() + t[1:] + "."
