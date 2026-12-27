"""As usinas do Nexus Pocket (27/12/2026): uma lista só, do Registro mestre, para a barra do alto, a busca e o Falar. Cada usina
leva os outros nomes por que atende (as abas dos BDs, o nome no Fracttal, a sigla): é por eles que a fala a encontra, e o
`usina_id` é o que as cinco opções trocam entre si.

Entra a usina em operação e a que ainda não está, mas já tem leitura (em dez/2026, 14 delas: as que entram em operação e as que
saíram, com histórico na Análise). A que só tem cadastro fica de fora: não há o que mostrar dela, e na voz seria mais um nome
parecido."""
import re
from collections import Counter, defaultdict

from ..cadastro import ligacoes as LG
from ..cadastro.ligacao_campo import SISTEMA_FRACTTAL
from ..campo.responsaveis import SISTEMAS_NOME, norm_nome
from ..campo.visao import STATUS_OPERACAO
from ..dados import equipamento as EQ
from ..dados import fatos as D

COM_LEITURA = (LG.SISTEMA_PLANT, "BD_Thopen · aba", "BD_Performance · aba")


def _limpo(v) -> str:
    return " ".join(str(v or "").split())


def _natural(nome: str) -> list:
    return [int(p) if p.isdigit() else norm_nome(p) for p in re.split(r"(\d+)", nome)]


def _sem_prefixo(codigo: str) -> str:
    """"CLNT-ABC100" → "ABC100": é a sigla que a equipe fala. Só o código da usina; nome com hífen fica como está."""
    return codigo.rsplit("-", 1)[-1] if re.fullmatch(r"[A-Z0-9]+-[A-Z]{3}\d{3}", codigo) else codigo


def _no_os_creator(b, catalogo) -> dict[int, list[tuple]]:
    """{usina_id: [(o nome da usina no OS Creator, o código dos ativos dela)]}. Liga pelo de-para do Fracttal e, sem ele, pelo código."""
    de = defaultdict(list)
    for (_cliente, nome), ativos in catalogo.por_cliente_usina.items():
        usados = Counter(filter(None, (EQ.codigo_do_equipamento(EQ.canon(a.get("code"))) for a in ativos)))
        codigo = usados.most_common(1)[0][0] if usados else ""                 # o mais comum: há usina com o item de outra no meio
        uid = nome and (b.lig.usina_do_fracttal(nome) or b.lig.usina("", codigo)[0])
        if uid:
            de[uid].append((nome, codigo))
    return de


def lista(b, catalogo=None) -> list[dict]:
    """`b`: o `visao._Base` (as usinas, os clientes e o de-para do Registro mestre). `catalogo`: os ativos do OS Creator. Dele sai o
    `os`, o nome da usina letra por letra como as rotas /os/api pedem (o Fracttal tem usina com espaço duplo no nome), e a
    sigla da usina que está sem código no cadastro."""
    no_os = _no_os_creator(b, catalogo) if catalogo else {}
    de = defaultdict(lambda: defaultdict(list))
    for d in b.de_para:
        de[D._id(d.get("usina_id"))][str(d.get("sistema") or "").strip()].append(_limpo(d.get("chave_externa")))
    out = []
    for uid, u in b.por_id.items():
        links = de[uid]
        if _limpo(u.get("excluido")).lower() == "sim" or not (
                _limpo(u.get("status")).upper() == STATUS_OPERACAO or any(links[s] for s in COM_LEITURA)):
            continue
        nome, frac = _limpo(u.get("nome")) or f"Usina {uid}", [x for x in links[SISTEMA_FRACTTAL] if not x.startswith("(sem ")]
        outros, vistos = [], {norm_nome(nome)}
        for x in [u.get("codigo"), *(x for s in SISTEMAS_NOME for x in links[s]),
                  *(LG.usina_do_caminho(x)[1] if LG.usina_do_caminho(x) else x for x in frac), *(c for _, c in no_os.get(uid, ()))]:
            x = _sem_prefixo(_limpo(x))
            if x and norm_nome(x) not in vistos:
                vistos.add(norm_nome(x))
                outros.append(x)
        out.append({"id": str(uid), "nome": nome, "cliente": _limpo(b.nome_cliente.get(D._id(u.get("cliente_id")))),
                    "outros": outros, "os": [n for n, _ in no_os.get(uid, ())]})
    return sorted(out, key=lambda x: (_natural(x["nome"]), x["cliente"]))
