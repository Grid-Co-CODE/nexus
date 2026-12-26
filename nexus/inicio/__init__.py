"""O Início por setor: quem vê qual bloco (12/12/2026).

Levi, 12/12/2026: "o início vai ser baseado no setor da pessoa [...] vamos começar pela performance"; e, com a
Performance aprovada: "já começa a montar o de chamados e o de segurança [...] e o de PCM [...] eu quero que siga esse
mesmo padrão visual [...] as bases que você usou, todo o background construído, eu quero que seja passado para os demais".

Este pacote é essa base: o registro dos Inícios (`INICIOS`), a cópia que nunca faz a página esperar (`copia.Copia`) e as
contas de desenho que todos usam (`kit`). O padrão inteiro (o desenho, as regras do Levi, as peças e o caminho de um setor
novo) está no `CLAUDE.md` desta pasta. Aqui em cima só há biblioteca padrão: o `kit` é importado por módulos puros.

O módulo de um setor entrega três coisas: `NOME` (o do seletor), `TEMPLATE` (o bloco, um `<section class="ip" id="ip">`)
e `bloco(app)` (o que o template desenha, sem esperar ninguém); e, se precisar, `CSS` (um arquivo de `static/` só dele).
"""
from __future__ import annotations

import importlib
import logging

# (a parte na URL, o setor em `cadastro/setor_ids`, o módulo, liberado ao setor?)
# `liberado` False = só o administrador vê (pelo seletor): é como nasce o Início de um setor que o Levi ainda não viu.
# Segurança, Chamados e PCM nasceram assim em 12/12/2026 ("monta tudo, deixa pronto. E aí, se eu quiser mudar alguma
# coisa, eu mudo") e foram liberados aos times no mesmo dia, depois de ele ver os três ("Boa, pode montar e subir
# todos"; perguntado se isso liberava cada um para o time do setor: "Liberar para os times").
# O 1º é o do ADMINISTRADOR (12/12/2026, Levi: "para quem não tem setor nenhum, admin sem setor, que seria a parte de
# comando, visão gerencial teste. Aí a gente vai colocar ali no início"): não é de setor nenhum (None) e só o
# administrador o vê. Vem na frente porque é o que abre para o administrador cujo setor não tem Início.
# O da Zeladoria nasceu em 26/12/2026 só para o administrador (Levi, com o esboço na tela: "Pode implementar"): vai ao
# time quando ele olhar no ar e mandar liberar.
INICIOS = (
    ("comando", None, "nexus.inicio.comando", False),
    ("performance", "PERFORMANCE", "nexus.performance.inicio", True),
    ("seguranca", "SEGURANCA", "nexus.inicio.seguranca", True),
    ("chamados", "CHAMADOS", "nexus.inicio.chamados", True),
    ("pcm", "PCM", "nexus.inicio.pcm", True),
    ("zeladoria", "ZELADORIA", "nexus.inicio.zeladoria", False),
)
_log = logging.getLogger(__name__)


def _modulo(caminho: str):
    """O módulo do setor, ou None se ainda não existe ou não carrega: o Início de um setor nunca derruba o dos outros."""
    try:
        return importlib.import_module(caminho)
    except ModuleNotFoundError as e:
        if e.name != caminho:
            _log.exception("Início por setor: o módulo %s não carregou", caminho)
        return None
    except Exception:       # noqa: BLE001
        _log.exception("Início por setor: o módulo %s não carregou", caminho)
        return None


def disponiveis(admin: bool, setor_id, registro=None) -> list[dict]:
    """Os Inícios que esta pessoa pode abrir: o do setor dela (se liberado) e, para o administrador, todos os prontos
    (o dele, que não é de setor nenhum, e o de cada setor: é por eles que ele vê como cada setor enxerga)."""
    from ..cadastro import setor_ids as SID
    out = []
    for parte, nome_sid, caminho, liberado in (INICIOS if registro is None else registro):
        do_setor = nome_sid is not None and setor_id is not None and str(getattr(SID, nome_sid)) == str(setor_id)
        if not (admin or (liberado and do_setor)):
            continue
        m = _modulo(caminho)
        if m is not None:
            out.append({"parte": parte, "nome": m.NOME, "modulo": m, "do_setor": do_setor})
    return out


def do_pedido(app, admin: bool, setor_id, quer: str | None = None, registro=None) -> dict | None:
    """O Início de quem pede: {"parte", "nome", "template", "css", "v", "setores"} ou None (segue o Início de antes).
    `quer` é a parte pedida (o seletor do administrador ou o bloco sozinho); sem ela, o do setor da pessoa e, para o
    administrador sem setor com Início, o primeiro do registro (o do administrador: o portfólio). `v` None = o bloco deste setor não montou agora (o
    seletor continua na página). `setores` só vem quando há mais de um para escolher."""
    disp = disponiveis(admin, setor_id, registro)
    if not disp:
        return None
    esc = next((d for d in disp if d["parte"] == quer), None) or next((d for d in disp if d["do_setor"]), disp[0])
    m = esc["modulo"]
    try:
        v = m.bloco(app)
    except Exception:       # noqa: BLE001 — o bloco de um setor fora não leva o Início junto
        _log.exception("Início por setor: o bloco de %s não montou", esc["parte"])
        v = None
    return {"parte": esc["parte"], "nome": esc["nome"], "template": m.TEMPLATE, "css": getattr(m, "CSS", "") or "",
            "v": v, "setores": [{"parte": d["parte"], "nome": d["nome"], "atual": d is esc} for d in disp]
            if len(disp) > 1 else []}
