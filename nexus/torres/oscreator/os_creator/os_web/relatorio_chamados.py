# os_creator/os_web/relatorio_chamados.py
"""O relatório dos chamados de garantia para mandar ao cliente: a PÁGINA da analista de chamados (16/12/2026).

A analista montou à mão, fora do Nexus, uma página HTML por cliente ("Chamados em Garantia - <cliente>": abas Em
andamento e Concluídos, os números de com quem está, a barra por fornecedor, filtros, a tabela com o histórico na linha e
o Exportar PDF e Excel). Levi, 16/12/2026: "gerar relatórios exatamente nesse estilo aí, tá? Com as mesmas
funcionalidades [...] Dá para escolher qualquer cliente [...] Coloca o logo também. Tá? O resto mantém". O PDF de
28/10/2026 (reportlab) saiu: o PDF agora sai da própria página.

`dados()` é o conteúdo (os testes conferem nele); o desenho é o template `relatorio_chamados.html`, que leva tudo
embutido (dados, CSS, JS e o logo) para abrir sem o Nexus, por e-mail. Cada campo é o do cartão do quadro
(`acomp_web.cartao`): nada de conta nova."""
from __future__ import annotations

import base64
import datetime as dt
import os
import re

from . import acomp_web as aw

LOGO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "grid-logo.png")
VALOR_TODOS = "__todos__"                       # o "Todos os clientes" do diálogo (uma página só, com a coluna Cliente)
TODOS = "Todos os clientes"
SEM_STATUS = "Sem status (novo)"
SEM_FORNECEDOR = "Sem fornecedor"
CONCLUIDO = "Concluído"
ABERTURA = "Abertura do chamado."
COM_QUEM = ("Fabricante", "Grid", "Cliente", "Standby")      # o status geral do quadro; fora dele, "Sem status"


def _dia(iso) -> str:
    """A data de uma observação (ISO com fuso) em Brasília, 'dd/mm/aaaa'."""
    d = aw.brt_iso(iso)
    return d.strftime("%d/%m/%Y") if d else ""


def historico(c: dict, obs_da_os: list, nota: str, ajustes: dict) -> list:
    """O histórico do chamado no relatório, do mais novo ao mais antigo: as observações escritas na tela (as que a equipe
    escreve pensando no cliente; o status, o ticket e o local, automáticos, não) e o histórico da nota da OS retroativa
    (sem a linha excluída, com o texto da edição), juntos pela data; a linha da nota sem data depois delas; a abertura no
    fim. [{"d": "dd/mm/aaaa", "t": texto}]."""
    itens = []                                  # (datetime ou None, {"d", "t"})
    for x in obs_da_os:
        texto = str(x.get("texto") or "").strip()
        if x.get("tipo") == "obs" and texto:
            d = aw.brt_iso(x.get("quando"))
            itens.append((d, {"d": d.strftime("%d/%m/%Y") if d else "", "t": texto}))
    if c.get("retroativa"):
        for h in aw.ler_nota(nota)["historico"]:
            aj = ajustes.get(aw.chave_do_historico(h)) or {}
            if aj.get("tipo") == "exclusao":
                continue
            itens.append((aw._data_br(h.get("data")), {"d": str(h.get("data") or "")[:10],
                          "t": (aj.get("texto") if aj.get("tipo") == "edicao" else "") or h["texto"]}))
    # a observação tem hora e a linha da nota não: no mesmo dia, a observação vem antes (é a mais nova)
    com_data = sorted((i for i in itens if i[0]), key=lambda i: i[0], reverse=True)
    return [i[1] for i in com_data] + [i[1] for i in itens if not i[0]] + \
        [{"d": str(c.get("chegou") or "")[:10], "t": ABERTURA}]


def dados(cards, cliente, hoje: dt.datetime, obs: list, notas: dict, lido_em: str) -> dict:
    """Os dados da página: os chamados em andamento (Chegaram e Ticket aberto) e os concluídos (a coluna Finalizados, 90
    dias) de UM cliente, ou de todos com `cliente` None. `cards` = os cartões do quadro (`acomp_web.cartao`); `obs` =
    TODAS as observações do banco, com as edições e as exclusões (`chamados_obs_store.listar`); `notas` = {nº: a nota da
    OS} (o histórico da retroativa); `lido_em` = quando o quadro foi lido do Fracttal."""
    import chamados_obs_store as obs_store
    vig: dict[str, list] = {}
    for x in obs_store.vigentes(obs or []):
        vig.setdefault(str(x.get("os") or ""), []).append(x)
    ab, con = [], []
    for c in sorted(cards, key=lambda c: (len(c.get("folio") or ""), c.get("folio") or "")):
        if c.get("col") not in ("chegou", "ticket", "fim") or (cliente is not None and c.get("cliente") != cliente):
            continue
        hist = historico(c, vig.get(c["folio"], []), (notas or {}).get(c["folio"], ""),
                         obs_store.ajustes_do_historico(obs or [], c["folio"]) if c.get("retroativa") else {})
        ult = hist[0] if len(hist) > 1 else {"d": "", "t": ""}       # o último é sempre a abertura
        dia = aw._data_br(ult["d"])
        fim = c.get("col") == "fim"
        x = {"os": c["folio"], "cliente": c.get("cliente") or "", "usina": c.get("usina") or "",
             "ativo": c.get("ativo_nome") or c.get("code") or "", "tipo": c.get("tipo") or "",
             "forn": c.get("marca") or SEM_FORNECEDOR, "ticket": c.get("ticket") or "",
             "st": CONCLUIDO if fim else (c.get("status_ch") or SEM_STATUS),
             "com": c.get("geral") if c.get("geral") in COM_QUEM else "Sem status",
             "dias": c.get("dias"), "cd": ult["d"], "cm": ult["t"], "hist": hist,
             "cdi": dia.strftime("%Y-%m-%d") if dia else "",            # a ordem pela última atualização
             # a cadeia do chamado (13/11/2026, pedido da área de chamados): no histórico aberto e no Excel da página
             "osc": str(c.get("os_campo") or "").strip(), "insp": str(c.get("inspecao") or "").strip()}
        if fim:
            x["fechado"] = c.get("fim_iso") or ""
            con.append(x)
        else:
            ab.append(x)
    return {"cliente": cliente if cliente is not None else TODOS, "todos": cliente is None, "lidoEm": lido_em or "",
            "hoje": hoje.strftime("%Y-%m-%d"), "abertos": ab, "concluidos": con}


def nome_de_arquivo(texto: str) -> str:
    """O nome do cliente num nome de arquivo (sem / \\ : * ? " < > |)."""
    return re.sub(r'[\\/:*?"<>|]+', "-", " ".join(str(texto or "").split())).strip(" .-") or "cliente"


def logo_base64() -> str:
    """O logo da Grid (o ícone e o nome, verde e branco para o fundo navy) para o `data:` da página; '' sem o arquivo."""
    try:
        with open(LOGO, "rb") as f:
            return base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return ""
