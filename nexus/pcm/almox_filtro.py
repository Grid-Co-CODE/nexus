"""O filtro de Cliente e Usina do Almoxarifado, um só para todas as partes dele (22/12/2026; o PCM, no mockup de 18/12: "Filtro
de cliente fixo: escolhe uma vez e vale para todas as abas"), e o nome com que um almoxarifado aparece na tela.

As contagens, a curadoria, a auditoria e o Nº de série só trazem o almoxarifado (o ID do Fracttal) e, às vezes, a usina: o
cliente vem da MESMA conta do Andamento (`andamento.lido`, cópia de 5 min), que já liga cada almoxarifado à usina e ao cliente
do cadastro. Sem ela (o inventário que não se leu), a barra fica só com o que as linhas trazem."""
import re

from ..dados import almoxarifado as A
from ..dados.dominios import norm as _norm

MAX = 120                                                     # o valor do endereço que volta para a tela
_SO_NUMERO = re.compile(r"almoxarifado\s+\d+$", re.I)
_ROMANO = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}


def _igual(nome) -> str:
    """O nome para comparar: "Rodrigues II" (o cadastro) e "Rodrigues 2" (o Fracttal) são a mesma usina."""
    return " ".join(_ROMANO.get(p, p) for p in _norm(nome).split())


def nome_de_tela(almox, usina="") -> dict:
    """`{"nome", "det"}`: o almoxarifado como o PCM o reconhece. O que o Fracttal ainda não nomeou ("Almoxarifado 139516", o novo
    sem saldo) aparece pela usina, com o número embaixo; o que já traz a usina no nome ("Athon - Timon 200") não a repete."""
    almox, usina = A._txt(almox), A._txt(usina)
    if not almox:
        return {"nome": usina or "sem almoxarifado", "det": ""}
    if usina and _SO_NUMERO.match(almox):
        return {"nome": usina, "det": almox}
    return {"nome": almox, "det": "" if not usina or _igual(usina) in _igual(almox) else usina}


def donos(cfg) -> tuple[dict, dict]:
    """({id do almoxarifado: {"usina", "cliente"}}, {usina: cliente}) da conta do Andamento; vazios se ela não se leu."""
    from .inventario import andamento as AN
    d, _erro = AN.lido(cfg)
    por_almox, por_usina = {}, {}
    for u in (d or {}).get("linhas") or []:
        por_usina[u["nome"]] = u["cliente"]
        for a in u["almoxarifados"]:
            por_almox.setdefault(str(a["id"]), {"usina": u["nome"], "cliente": u["cliente"]})
    return por_almox, por_usina


def marcar(cfg, *listas) -> None:
    """Põe `f_usina` e `f_cliente` em cada linha das `listas` (dicionários da tela, com `id_almox` e/ou `usina`)."""
    listas = [ls for ls in listas if ls]
    if not listas:
        return
    por_almox, por_usina = donos(cfg)
    for x in (x for ls in listas for x in ls):
        dono = por_almox.get(A._id(x.get("id_almox"))) or {}
        x["f_usina"] = A._txt(x.get("usina")) or dono.get("usina", "")
        x["f_cliente"] = por_usina.get(x["f_usina"]) or dono.get("cliente", "")


def barra(args, *listas, clientes=None, usinas=None) -> dict:
    """O que a barra mostra: os clientes e as usinas das `listas` (já marcadas) ou os dados, e o escolhido no endereço. O
    escolhido que a parte não tem entra na lista mesmo assim: o filtro que veio da outra aba não some calado, e a tela diz que
    não há nada com ele."""
    def nomes(chave, dados):
        vistos = set(dados or ()) | {x.get(chave) for ls in listas for x in ls or ()}
        escolhido = str(args.get(chave[2:]) or "").strip()[:MAX]
        return sorted((vistos | {escolhido}) - {"", None}, key=_norm), escolhido
    cs, c = nomes("f_cliente", clientes)
    us, u = nomes("f_usina", usinas)
    return {"clientes": cs, "usinas": us, "cliente": c, "usina": u}


def passa(x: dict, f: dict) -> bool:
    """A linha marcada passa no cliente e na usina da barra (para a página já chegar filtrada)."""
    return (not f["cliente"] or x.get("f_cliente") == f["cliente"]) and (not f["usina"] or x.get("f_usina") == f["usina"])


def a_revisar() -> int | None:
    """Quantas contagens esperam o PCM, para a navegação das partes que não leem o inventário (Usinas, Transferir…): só o que
    já está na memória, sem ir ao banco por um número ao lado da aba."""
    from ..campo import visao
    g = visao._CACHE.get(("pcm_inventario_resumo",))
    return (g.dados or {}).get("n") if g and not g.erro else None


def registrar(bp) -> None:
    bp.add_app_template_global(a_revisar, "almox_a_revisar")
    bp.add_app_template_global(nome_de_tela, "almox_nome")
