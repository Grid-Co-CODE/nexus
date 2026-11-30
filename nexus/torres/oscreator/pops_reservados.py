"""Os POPs da Grid Co. em Markdown, lidos do banco do Nexus para o Pedir com IA do OS Creator (30/11/2026).

Levi, 30/11/2026: "criasse um arquivo em Markdown com os procedimentos [...] se não tiver no tema, ele vai procurar nos
POPs". O Markdown de cada POP mora cifrado no livro `nexus_textos_reservados`, área `pops_om` (a chave é o código do POP),
porque o procedimento é da empresa e o repositório é público. Quem publica é `ferramentas/pops.py`; quem lê as
subtarefas é o `os_web/solic_pops.py`, pelo gancho `FONTE` que a ponte liga aqui.
"""
from ...dados import textos_reservados as TR

AREA = "pops_om"


def ligar(app):
    """() -> {código do POP: markdown}, no contexto do Nexus. A leitura tem cópia de 5 minutos e fica com a última boa
    quando o banco falha (`textos_reservados.ler`); sem nenhuma, vem vazio e o Pedir com IA segue sem POP."""
    def pops() -> dict:
        with app.app_context():
            return dict(TR.ler(AREA)["textos"])
    return pops
