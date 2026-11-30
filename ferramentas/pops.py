"""Os POPs da Grid Co. em Markdown: conferir e publicar no banco do Nexus (30/11/2026).

Levi, 30/11/2026 (reunião do PCM): "criasse um arquivo em Markdown com os procedimentos [...] se não tiver no tema, ele
vai procurar nos POPs". Um arquivo por POP (`POP_ANU_08.md`), tirado do Word e dos POP FLASH da pasta "16. Procedimentos
Operacionais" do O&M. O formato é o que o `os_web/solic_pops.py` lê: o cabeçalho `---` com `codigo`, `titulo`, `grupo`,
`situacao`, `fontes`, `palavras`; os blocos `## Procedimento: <nome>` com `tipos:` (os tipos de ativo do cadastro),
`palavras:`, `flash:`, `### Passos` e `### Subtarefas` (`- [verif|num|simnao|texto|foto] ...`).

O procedimento é da empresa e o repositório é público: os arquivos ficam FORA dele (a pasta de dados, `dados/pops/`), e o
servidor lê do banco, cifrado, no livro `nexus_textos_reservados`, área `pops_om` (a chave é o código do POP).

    python -I ferramentas/pops.py conferir dados/pops
        lê cada arquivo como o Nexus lê e diz os blocos, os tipos e as subtarefas; para no que não abre ou traz
        e-mail, telefone ou link
    python -I ferramentas/pops.py publicar dados/pops
        confere, grava no banco (só o que mudou) e lê de volta
    python -I ferramentas/pops.py listar
        os POPs que estão no banco e o tamanho de cada um
"""
import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "nexus" / "torres" / "oscreator" / "os_creator"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

AREA = "pops_om"
# o que nunca vai para o banco por aqui: o POP é procedimento, não cadastro (o nome de quem revisou fica no Word)
PROIBIDO = (("e-mail", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
            ("telefone", re.compile(r"\(?\b\d{2}\)?\s?9?\d{4}[-\s]\d{4}\b")),
            ("link", re.compile(r"https?://|sharepoint|www\.", re.I)))


def ler_pasta(pasta: str) -> dict:
    """{código: markdown} dos `*.md` da pasta; o nome do arquivo tem de ser o código de dentro."""
    from os_web import solic_pops as P
    out, erros = {}, []
    for arq in sorted(Path(pasta).glob("*.md")):
        texto = arq.read_text(encoding="utf-8").replace("\r\n", "\n")
        pop = P.ler(texto)
        if not pop:
            erros.append(f"{arq.name}: não abre como POP (sem o cabeçalho com o código, ou sem bloco com subtarefa)")
            continue
        if pop["codigo"] != arq.stem:
            erros.append(f"{arq.name}: o código de dentro é {pop['codigo']}")
        for nome, rx in PROIBIDO:
            if rx.search(texto):
                erros.append(f"{arq.name}: traz {nome} (linha {texto[:rx.search(texto).start()].count(chr(10)) + 1})")
        sem_tipo = [b["nome"] for b in pop["blocos"] if not b["tipos"]]
        if sem_tipo:
            erros.append(f"{arq.name}: bloco sem `tipos:` ({'; '.join(sem_tipo)})")
        out[pop["codigo"]] = texto
    if erros:
        raise SystemExit("NÃO CONFERE:\n  " + "\n  ".join(erros))
    return out


def conferir(args) -> int:
    from os_web import solic_pops as P
    textos = ler_pasta(args.pasta)
    blocos = P.blocos(textos)
    print(f"{len(textos)} POPs, {len(blocos)} blocos, {sum(len(b['subtarefas']) for b in blocos)} subtarefas")
    for b in blocos:
        print(f"  {b['chave']:14} {len(b['subtarefas']):2} subtarefas  {', '.join(b['tipos'])}  ·  {P.rotulo(b)}")
    return 0


def publicar(args) -> int:
    import textos_reservados as FERRAMENTA        # ferramentas/textos_reservados.py: a conexão do .env
    from nexus.dados import livros
    from nexus.dados import textos_reservados as TR
    from os_web import solic_pops as P
    inteiros = ler_pasta(args.pasta)
    # o POP grande em partes: a célula do banco guarda até 32.767 caracteres (a cifra da Inspeção Geral Anual voltou
    # cortada na 1ª publicação, 30/11/2026)
    textos = {}
    for cod, md in inteiros.items():
        textos.update(P.partir(cod, md))
    base, sessao, token, cofre = FERRAMENTA._banco(args)
    if not token:
        raise SystemExit("sem GRIDCO_SQL_TOKEN no .env: não há como gravar")
    r = TR.publicar(AREA, textos, base=base, sessao=sessao, token=token, cofre=cofre)
    depois = TR.abrir(livros.ler(base, sessao, TR.LIVRO, TR.ABA), cofre, AREA)
    iguais = sum(1 for c, v in textos.items() if depois.get(c) == v)
    # a prova que vale: o que o Nexus vai ler do banco monta os mesmos blocos que a pasta
    mesmos = [b["chave"] for b in P.blocos(depois)] == [b["chave"] for b in P.blocos(inteiros)]
    print(f"{len(inteiros)} POPs em {len(textos)} linhas; novas {len(r['novos'])}, mudadas {len(r['mudados'])}, "
          f"já iguais {len(r['iguais'])}; leitura de volta: {iguais} de {len(textos)} iguais; "
          f"os blocos lidos do banco são os da pasta: {mesmos} ({len(P.blocos(depois))} blocos)")
    return 0 if iguais == len(textos) and mesmos else 1


def listar(args) -> int:
    import textos_reservados as FERRAMENTA
    from nexus.dados import livros
    from nexus.dados import textos_reservados as TR
    base, sessao, _token, cofre = FERRAMENTA._banco(args)
    banco = TR.abrir(livros.ler(base, sessao, TR.LIVRO, TR.ABA), cofre, AREA)
    print(f"{len(banco)} POP(s) na área {AREA}")
    for cod in sorted(banco):
        print(f"  {cod:14} {len(banco[cod])} caracteres")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nome, com_pasta in (("conferir", True), ("publicar", True), ("listar", False)):
        p = sub.add_parser(nome)
        if com_pasta:
            p.add_argument("pasta")
        p.add_argument("--env", help="o .env do Nexus (padrão: o da raiz)")
    args = ap.parse_args(argv)
    return {"conferir": conferir, "publicar": publicar, "listar": listar}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
