"""As pendências do App de Campo, para o Raio-X (15/12/2026). `montar` é pura; `ler` lê o livro e o cadastro do App.

O App publica, desde a v404, o livro `pendencias_app_campo · Pendencias`: o que está travado no App e ninguém vê. Sobe de
hora em hora, não sobe vazio, traz os últimos 60 dias e as resolvidas também. Colunas lidas pelo NOME (a nova entra no
fim): ID, Tipo, Desde, Última vez, Usina, OS, Tarefa, Código, Pessoa (HMAC), Detalhe, Resolvido em ("Resolvido em" vazio,
ou "None", = aberta). Os tipos: `fila_parada` (registro que o técnico tocou há mais de 24 h e o servidor recusou; o
Detalhe traz o porquê), `exec_alheia` (execução de outra pessoa aberta segurando um fechamento), `registro_apr`
(registro esperando a APR do dia) e `almoxarifado_sem_par` (a usina pediu o inventário, não achou almoxarifado e há um
local de nome parecido no Fracttal: o caso da Fazenda Limão). Levi, 15/12/2026: "monta, deixa lá no raio-x [...] Quando
eu quiser ver, eu vejo lá". Só mostra; quem resolve é o App (a linha fecha sozinha quando a causa some).
"""
from datetime import datetime, timedelta

from ..cadastro.calculos import nome_padrao
from .pausas_app import quando

LIVRO, ABA = "pendencias_app_campo", "Pendencias"
TIPOS = {"fila_parada": "Fila parada", "exec_alheia": "Execução de outra pessoa",
         "registro_apr": "Esperando a APR do dia", "almoxarifado_sem_par": "Almoxarifado sem par"}


def _txt(v) -> str:
    s = "" if v is None else str(v).strip()
    return "" if s.lower() == "none" else s


def _nome(quem: dict, codigo) -> str:
    c = _txt(codigo).split(";")[0].strip()
    nome = " ".join(str((quem.get(c) or ("", ""))[1] or "").split()) if c else ""
    if not nome:
        return "—"
    return str(nome_padrao(nome)) if " " in nome else nome


def _sem_repetir(detalhe: str, rotulo: str) -> str:
    """O detalhe sem repetir o tipo que já vem em cima ("esperando a APR do dia de 28/10" vira "de 28/10")."""
    if rotulo and detalhe.lower().startswith(rotulo.lower()):
        return detalhe[len(rotulo):].strip()
    return detalhe


def montar(linhas, quem: dict, agora: datetime) -> dict:
    """{"abertas": [linha pronta], "por_tipo": [(rótulo, abertas)], "resolvidas_7d", "total"}; a mais antiga primeiro."""
    abertas, resolvidas = [], 0
    semana = agora - timedelta(days=7)
    for r in linhas or []:
        fim = quando(_txt(r.get("Resolvido em")))
        if fim is not None:
            resolvidas += fim >= semana
            continue
        desde = quando(r.get("Desde"))
        tipo = _txt(r.get("Tipo"))
        abertas.append({
            "id": _txt(r.get("ID")), "tipo": TIPOS.get(tipo, tipo or "—"), "desde": desde,
            "dias": (agora - desde).days if desde else None, "ultima": quando(r.get("Última vez")),
            "usina": _txt(r.get("Usina")), "os": _txt(r.get("OS")), "tarefa": _txt(r.get("Tarefa")),
            "codigo": _txt(r.get("Código")), "pessoa": _nome(quem, r.get("Pessoa (HMAC)")),
            "detalhe": _sem_repetir(_txt(r.get("Detalhe")), TIPOS.get(tipo, ""))})
    abertas.sort(key=lambda i: (i["desde"] is None, i["desde"] or agora))
    conta: dict = {}
    for i in abertas:
        conta[i["tipo"]] = conta.get(i["tipo"], 0) + 1
    return {"abertas": abertas, "por_tipo": sorted(conta.items()), "resolvidas_7d": resolvidas,
            "total": len(linhas or [])}


def ler() -> dict:
    """O livro (a cópia de 2 min das telas do Campo) e os nomes pelo cadastro do App. Falha vira {"erro": ...}."""
    from . import visao
    try:
        linhas = visao._livro(LIVRO, ABA)
    except Exception as e:      # noqa: BLE001 — a aba diz que não leu; o Raio-X não cai
        return {"erro": f"não consegui ler o livro do App ({type(e).__name__})"}
    return montar(linhas, visao._quem(), visao._agora())
