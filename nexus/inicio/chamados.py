"""O Início do setor Chamados: de onde vêm os números (12/12/2026).

Levi, 12/12/2026: "já começa a montar o de chamados e o de segurança [...] e o de PCM [...] eu quero que siga esse
mesmo padrão visual"; e, antes de descansar: "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma
coisa, eu mudo". O padrão é o do `nexus/inicio/CLAUDE.md`; o desenho e as contas, `chamados_vista.py`.

A tela dona de tudo é Chamados › Garantias (o quadro Acompanhamento de chamados do OS Creator), e o Início não calcula
nada de novo: remonta o MESMO quadro que a tela mostra, pela função dela (`acomp_web.montar_quadro`), e conta os cartões.
- `quadro`: a cópia do quadro que o OS Creator já guarda para todos (`rotas_acomp`, a cópia "TODOS": a memória e o disco
  do servidor) + as observações da equipe (`chamados_obs_store`, que guarda 60 s e relê por trás). NADA vai ao Fracttal:
  quem relê a lista é a própria tela, com a sessão de quem a abre. Por isso o bloco diz de quando é a leitura do quadro,
  e sem cópia nenhuma (ninguém abriu a tela neste servidor) diz "sem leitura agora", nunca zero. "Sem atualização há 5
  dias ou mais" é o aviso laranja do cartão (`acomp_web.parada`), não uma conta refeita: sem as observações lidas o
  quadro não acende o aviso de ninguém, e o painel diz que não leu.
- `demandas`: as demandas para o setor (a aba "Do meu setor" da Caixa de entrada, `demandas.contas_do_setor`).

De fora, de propósito: Solicitações de clientes (a tela ainda está vazia no Nexus), Fabricantes (cadastro de
formulário, sem número que peça ação) e as inspeções que o campo ainda não fez (moram no livro dos chamados em aberto
para o App, que o Início não lê para não pesar). Nome de pessoa nunca: o cartão guardado é o enxuto (`vista.enxuto`).

A página nunca espera: lê a `Copia` (5 min de validade: o quadro só muda quando alguém o relê ou escreve nele).
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

from . import chamados_vista as vista_ch
from .copia import Copia

NOME = "Chamados"
TEMPLATE = "_inicio_chamados.html"
CSS = "inicio-chamados.css"
VALIDADE_S = 300
# a régua do próprio quadro (`rotas_acomp.VELHA_MAX`): mais velha que isto, a tela relê ao abrir. O Início não relê
# (não tem a sessão de ninguém no Fracttal): mostra a cópia e avisa que ela é antiga.
QUADRO_VELHO_S = 2 * 3600
_BRT = timezone(timedelta(hours=-3))
_MODULO_DO_QUADRO = "os_web.rotas_acomp"


def _clone(app):
    """(rotas_acomp, acomp_web, acomp_local, chamados_obs_store): os MESMOS módulos das telas do OS Creator
    (`ponte.modulo_do_clone`). Na 1ª vez depois de o Nexus subir, antes de alguém abrir o /os, é o `ponte.ligar_garantias`
    que os importa e aponta a cópia em disco do quadro (o que a 1ª visita ao /os faria): sem isso o Início ficaria vazio
    a cada reinício do servidor, até alguém abrir a tela."""
    from ..torres.oscreator import ponte
    if _MODULO_DO_QUADRO not in sys.modules:
        ponte.ligar_garantias(app)
    return tuple(ponte.modulo_do_clone(n) for n in (_MODULO_DO_QUADRO, "os_web.acomp_web", "os_web.acomp_local",
                                                    "chamados_obs_store"))


def _observacoes(app, obs_store) -> tuple:
    """(lista, {nº: última atualização}, {nº: finalizada em}, {nº: status trocado}, erro), como o `rotas_acomp._ultimas`
    lê: sem o banco o quadro sai, sem o aviso de parada e sem o status trocado na tela."""
    try:
        from ..dados import conexao
        with app.app_context():
            conexao.sessao()            # no teste sem banco levanta `SemBanco`: teste nunca vai à rede
        return (obs_store.listar(), obs_store.ultima_por_os(), obs_store.finalizado_por_os(), obs_store.status_por_os(), "")
    except Exception as e:              # noqa: BLE001
        return [], {}, {}, {}, f"As observações dos chamados não vieram do banco agora ({type(e).__name__})."


def _quadro(app) -> dict:
    """O quadro de Garantias como a tela o mostra agora, sem pedir nada ao Fracttal."""
    ra, aw, al, obs_store = _clone(app)
    idade, d = ra._guardado_com_idade(("acomp", "TODOS"))
    if not isinstance(d, dict) or idade is None:
        return {"ok": False, "motivo": "O quadro de Garantias ainda não foi lido neste servidor. Ele aparece aqui depois "
                                       "que alguém abre Chamados › Garantias."}
    lista, ultimas, fins, status, erro_obs = _observacoes(app, obs_store)
    # o ticket que o Nexus guardou nas observações, como a tela (17/12 e 18/12/2026): o mesmo cartão nos dois lugares
    tk_obs, tk_reg = ({}, {}) if erro_obs else (obs_store.ticket_por_os(), obs_store.ticket_registrado_por_os())
    q = aw.montar_quadro(d.get("linhas") or [], d.get("tickets") or {}, ultimas, aw.agora_brt(), fins,
                         obs_lidas=not erro_obs, status=status, tickets_obs=tk_obs, tickets_reg=tk_reg)
    # o local da falha escolhido na tela, pela função dela (`acomp_local.escolhido`, a última escolha de cada OS)
    por_os: dict[str, list] = {}
    for x in lista:
        por_os.setdefault(str(x.get("os") or ""), []).append(x)
    cartoes = []
    for col in ("chegou", "ticket", "fim"):
        for c in q["colunas"][col]:
            esc = al.escolhido(por_os.get(c["folio"])) if not erro_obs else None
            cartoes.append(vista_ch.enxuto(c, al.grupo(c), bool(esc and esc["locais"])))
    return {"ok": True, "cartoes": cartoes, "n": dict(q["n"]), "mais_7": q["mais_7"], "obs_lidas": not erro_obs,
            "locais_lidos": not erro_obs, "erro_obs": erro_obs, "quando": str(d.get("quando") or ""),
            "idade_min": int(idade // 60), "velho": idade >= QUADRO_VELHO_S}


def _demandas(app) -> dict:
    """As demandas para o setor Chamados (a aba "Do meu setor" da Caixa de entrada)."""
    from ..cadastro import setor_ids as SID
    from ..comando import demandas as DM
    c = DM.contas_do_setor(SID.CHAMADOS)
    if c is None:
        return {"ok": False, "motivo": "As demandas ainda estão sendo lidas."}
    return dict(c, ok=True)


FONTES = {"quadro": _quadro, "demandas": _demandas}
_C = Copia("chamados", FONTES, validade_s=VALIDADE_S)


def limpar() -> None:
    """Os testes começam sem cópia."""
    _C.limpar()


def atualizar(app, fontes=None) -> None:
    """Relê as fontes agora (a thread da `Copia`; os testes chamam direto, com as fontes deles)."""
    _C.atualizar(app, fontes)


def aquecer(app) -> None:
    """A leitura feita agora, por trás (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min)."""
    _C.aquecer(app)


def bloco(app) -> dict:
    """O que o `_inicio_chamados.html` desenha, sem esperar ninguém."""
    return vista_ch.vista(_C.ler(app), datetime.now(_BRT).date())
