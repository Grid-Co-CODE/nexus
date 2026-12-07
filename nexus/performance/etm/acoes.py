"""As ações das pessoas no caso de ETM (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos; "conseguir mover de
uma para outra [...] A ideia mesmo é ficar bem direto"). A tabela das transições é a da spec 4.2; quem pode, a da 8.1.

Cada ação decide sobre o estado FRESCO: o livro relido DENTRO da trava do `livro.gravar_com`, dobrado de novo pelo
`casos.montar` com as mesmas cópias do Fracttal do retrato. A cópia de 60 s do livro que a página viu pode estar velha
(outra pessoa moveu, a OS concluiu, a outra máquina do Nexus gravou): a ação que não vale mais recusa sem gravar nada, e o
arrastar que partiu de uma coluna que o caso já deixou é o `Conflito` (o 409 da página velha: "a página vai recarregar").
É isso que torna inofensivo o duplo clique: o 2º Reabrir acha o caso já em Aberto e recusa.

A OS a ligar é conferida no Fracttal ANTES da trava (`os_equipe.ler_os`, um pedido do clique): o pedido pode levar
segundos, e dentro da trava seguraria a gravação de todo mundo. A OS que já está numa das cópias não gasta pedido (ela
existe no Fracttal, e a cota de 200 por minuto é da empresa inteira). Depois de gravar, a OS ligada (no "Ligar outra OS"
e no Confirmar ligando) é relida por trás SÓ ela na cópia das filhas (`filhas.pedir_releitura(..., carimbar=False)`: o
status dela, se não é de ETM, e as filhas dela): a corretiva já concluída que alguém liga leva o caso a Em conferência e
mostra as filhas na hora, sem esperar a volta de 30 min. Sem carimbar a hora da cópia: carimbada por uma OS, a cópia
pareceria nova e a volta das outras OS pai ficaria 30 min mais longe. A rodada inteira segue com o `manter_quente`.

Sem Flask request aqui: a rota passa `usuario` (o da sessão) e `pode_agir` (`_quem_pode_etm`: o setor Performance e o
administrador). O administrador sem pessoa (a senha) age nos casos, mas não comenta nem aponta: não há a quem atribuir.
"""
import logging
import re
from datetime import datetime, timezone

from flask import current_app

from ...engenharia import acompanhamento as AC
from ...engenharia import os_equipe
from . import diagnosticos as DG
from . import filhas, livro, retrato
from . import onde as ON
from .casos import ANDAMENTO, MAO, _folio, _inteiro, montar
from .fluxo import ESTADOS, NOME, mover_para
from .retrato import _no_ciclo

ACOES = ("confirmar", "ligar_os", "desligar_os", "etm", "diagnostico", "comentar", "resolver", "reabrir", "mover",
         "problema", "onde")
MODOS = ("abrir", "ligar", "sem")
SO_O_SETOR = "Só o setor Performance mexe no caso."
LENDO = "A leitura do Fracttal ainda não terminou: tente em 1 minuto."
SEM_VIRADA = "Os casos começam na virada, que ainda não rodou."
SEM_ETM = "ETM sem cadastro no Fracttal"
NAO_SUG = "O caso não está em Sugerido"
NAO_ANDAMENTO = "O caso não está em andamento"
NAO_MAO = "O caso não está em Aberto, Em tratamento ou Em conferência"
NAO_RES = "O caso não está resolvido"
# Levi, 05/12/2026 (rodada 2 da gaveta): o Resolver pede um diagnóstico E um comentário, e o servidor confere (a janela
# vem preenchida com o diagnóstico do caso; sem nenhum, recusa com esta frase)
DIAG_RESOLVER = "Escolha o diagnóstico: o Resolver pede um diagnóstico e um comentário."
SEM_TEXTO_RESOLVER = "Escreva o que resolveu o caso: o Resolver pede um diagnóstico e um comentário."
# o problema escrito (Levi, 05/12/2026): uma linha, o tamanho de um título (cabe no cartão e na lista)
PROBLEMA_MAX = 120


class Conflito(AC.Recusada):
    """A página viu outro estado (o 409): ela recarrega. `janela` ("confirmar" ou "resolver"): o arrastar pediu a janela,
    e a página a abre em vez de mostrar o texto."""

    def __init__(self, texto: str, janela: str | None = None):
        super().__init__(texto)
        self.janela = janela


def _texto(v, obrigatorio: bool, vazio: str) -> str:
    """Uma linha só (os espaços e as quebras viram um espaço), até o teto das Contestações."""
    t = " ".join(str(v or "").split())
    if obrigatorio and not t:
        raise AC.Recusada(vazio)
    if len(t) > AC.TEXTO_MAX:
        raise AC.Recusada(f"Até {AC.TEXTO_MAX} caracteres: o texto tem {len(t)}.")
    return t


def _pessoa(usuario, exige: bool, para: str) -> dict | None:
    """Quem faz (`AC._quem`), ou None para o administrador sem pessoa quando a ação não a exige (spec 8.1)."""
    if not str((usuario or {}).get("email") or "").strip():
        if exige:
            raise AC.Recusada(f"Entre com o seu login (Microsoft ou Fracttal) para {para}: a senha de administrador não "
                              "diz quem é a pessoa.")
        if not current_app.config.get("GRIDCO_SQL_TOKEN"):
            raise AC.Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN)")
        return None
    return AC._quem(usuario, True, para, dono="do setor Performance")


def _folio_digitado(v) -> str:
    """"18431", "OS 18431", "#18431" → "18431"."""
    f = _folio(re.sub(r"^\s*OS\s*", "", str(v or ""), flags=re.I).strip().lstrip("#").strip())
    if not f or int(f) <= 0:
        raise AC.Recusada("Digite o número da OS (só os algarismos, como 18431).")
    return f


def _os_do_fracttal(r, folio: str) -> dict:
    o = r.oss.get(folio)
    if o is not None:
        return o
    try:
        o = os_equipe.ler_os(folio)
    except Exception as e:      # noqa: BLE001 — 429, rede: nada gravado, a pessoa tenta de novo
        raise AC.Recusada(f"O Fracttal não respondeu agora ({type(e).__name__}): tente em 1 minuto.") from e
    if o is None:
        raise AC.Recusada(f"A OS {folio} não existe no Fracttal.")
    return o


def _etm_da_usina(digitada: str, etms: list[str]) -> str:
    """O código como o Fracttal escreve (o campo é digitável: a caixa não importa)."""
    if not etms:
        raise AC.Recusada(f"{SEM_ETM}: esta usina não tem ETM para escolher.")
    etm = {e.upper(): e for e in etms}.get(digitada.upper())
    if not etm:
        raise AC.Recusada(f"A ETM {digitada} não é desta usina no Fracttal (as dela: {', '.join(etms)}).")
    return etm


def _retrato_pronto():
    r = retrato.retrato()
    if not r.lido:
        raise AC.Recusada(LENDO)
    if r.usina_da_os is None:
        raise AC.Recusada(f"{r.erro} Tente em 1 minuto.".strip())
    return r


def _dobra(r, eventos: list[dict]) -> dict:
    """Os casos do livro relido (dentro da trava) com as cópias do retrato. Sem a virada não há caso (R5)."""
    casos, contas = montar(eventos, r.copia["oss"], r.copia["filhas"], r.copia["ligadas"], r.usina_da_os)
    if contas["virada_em"] is None:
        raise AC.Recusada(SEM_VIRADA)
    return casos


def _so_em(caso, estados, texto: str) -> None:
    if caso.estado not in estados:
        raise AC.Recusada(f"{texto}: está em {NOME.get(caso.estado, caso.estado)}.")


class _Vez:
    """O que a regra de cada ação recebe dentro da trava: o caso fresco, os eventos e o catálogo dos diagnósticos relidos
    e as linhas novas (os eventos e, no diagnóstico novo, a linha do catálogo)."""

    def __init__(self, r, caso, eventos, cofre, quem, diags=None):
        self.r, self.caso, self.eventos, self.cofre, self.quem = r, caso, eventos, cofre, quem
        self.diags, self.novos_diag = list(diags or []), []
        self.depois = None              # o que roda depois de gravar (fora da trava): a releitura da OS ligada
        # uma hora só para as linhas desta vez: o `diagnostico` e o `resolvido` do Resolver ficam no mesmo segundo, na
        # ordem da gravação
        self.agora = datetime.now(timezone.utc)

    def linha(self, evento: str, ciclo: int | None = None, texto: str = "", **campos) -> dict:
        # `ciclo`: o do caso agora; o evento que abre um ciclo (o reaberto) leva o número do novo. A usina vem do caso
        # (`usina_ligada_por` = "caso", como os eventos seguintes das Ocorrências levam "ocorrencia")
        return livro.novo_evento(self.cofre, usina_id=self.caso.usina_id, usina_ligada_por="caso",
                                 ciclo=self.caso.atual.n if ciclo is None else ciclo, evento=evento, origem="pessoa",
                                 quem=self.quem, texto=texto, quando=self.agora, **campos)

    def diagnostico(self, escolha: tuple) -> tuple[int, str]:
        """(id, nome) do diagnóstico escolhido, pelo catálogo RELIDO (o criado por outra pessoa há segundos conta). O
        nome que não existe só entra com o "Adicionar «nome» como diagnóstico" (`novo`): o erro de digitação não vira
        diagnóstico para sempre (a dimensão só cresce). O nome repetido, sem diferença de maiúscula, acento ou espaço,
        é o existente."""
        did, nome, novo = escolha
        cat = DG.catalogo(self.diags + self.novos_diag)
        if did is not None:
            if did not in cat:
                raise AC.Recusada("Escolha o diagnóstico da lista: " + ", ".join(cat.values()) + ".")
            return did, cat[did]
        achado = DG.achar(cat, nome)
        if achado is not None:
            return achado, cat[achado]
        motivo = DG.recusa(nome)        # o de chave vazia e o "sem nome" (revisão da rodada 2, 05/12/2026)
        if motivo:
            raise AC.Recusada(motivo)
        if not novo:
            raise AC.Recusada(f"O diagnóstico «{nome}» não está na lista: escolha um dela ou use \"Adicionar «{nome}» "
                              "como diagnóstico\".")
        nova = DG.nova(self.diags + self.novos_diag, nome, self.quem, self.agora)
        self.novos_diag.append(nova)
        return nova["id"], nova["nome"]

    def usina(self) -> str:
        return self.r.usina(self.caso.usina_id)["usina"]

    def _texto_do(self, eid: str) -> str:
        e = next((x for x in self.eventos if str(x.get("id")) == eid), None) if eid else None
        return (livro.abrir(self.cofre, e).get("texto") or "") if e else ""

    def frase(self) -> str:
        """O problema do ciclo (a observação do Criar OS): o escrito (`problema`, 05/12/2026), senão o texto do
        apontado."""
        return self._texto_do(self.caso.atual.problema_id) or self._texto_do(self.caso.atual.apontado_id)


def _reler_a_ligada(r, folio: str, os_: dict) -> None:
    """A OS que acabou de ser ligada, relida por trás só ela, sem carimbar a hora da cópia das filhas (ver o topo): as
    filhas dela (pelo `wid`) e, se não está na cópia de ETM, ela mesma (o status, a conclusão)."""
    wid = _inteiro(os_.get("wid"))
    pais = [{"wid": wid, "os": folio, "status": os_.get("status") or ""}] if wid else []
    ligadas = [] if folio in {_folio(o.get("os")) for o in r.copia["oss"]} else [folio]
    if not pais and not ligadas:
        return
    try:
        filhas.pedir_releitura(current_app._get_current_object(), pais, ligadas, carimbar=False)
    except Exception as e:              # noqa: BLE001 — a ligação já foi gravada; a volta de 30 min relê
        logging.warning("Casos de ETM: a releitura da OS %s ligada não saiu (%s)", folio, str(e)[:160])


# ── cada ação: prepara fora da trava (o texto, o modo, a OS no Fracttal) e devolve a regra, que roda dentro dela ──────
def _confirmar(r, dados):
    modo = str(dados.get("modo") or "").strip()
    if modo not in MODOS:
        raise AC.Recusada("Escolha como confirmar: abrir a OS pai, ligar uma OS que existe ou sem OS agora.")
    digitada = " ".join(str(dados.get("etm") or "").split())
    folio, os_ = "", None
    if modo == "ligar":
        folio = _folio_digitado(dados.get("os_folio"))
        os_ = _os_do_fracttal(r, folio)

    def regra(v):
        _so_em(v.caso, ("sug",), NAO_SUG)
        etms = r.etms_da_usina.get(v.caso.usina_id, [])
        if not etms and modo != "sem":
            # spec 4.1: a usina sem ETM no Fracttal segue com o aviso e sem abrir OS
            raise AC.Recusada(f"{SEM_ETM}: confirme sem OS (não há ETM para abrir ou ligar a OS).")
        if len(etms) >= 2 and not digitada:
            raise AC.Recusada(f"A usina tem {len(etms)} ETMs no Fracttal ({', '.join(etms)}): escolha qual.")
        etm = _etm_da_usina(digitada, etms) if digitada else ""
        # R11: só o `confirmado`; com o modo "ligar" ele já põe a OS como pai na dobra
        campos = {"modo": modo}
        if modo == "ligar":
            campos.update(os_folio=int(folio), os_id=_inteiro(os_.get("wid")))
        novas = [v.linha("confirmado", **campos)]
        if modo == "ligar":
            v.depois = lambda: _reler_a_ligada(r, folio, os_)
        if etm:
            novas.append(v.linha("etm_escolhida", etm_codigo=etm))
        if modo == "abrir":
            frase = v.frase()
            obs = f"Caso de ETM · {v.usina()}" + (f": {frase}" if frase else "")
            return novas, ("Caso confirmado: abra a OS pai no Criar OS (ela entra no caso na próxima leitura do "
                           "Fracttal)."), {"etm": etm or etms[0], "observacao": obs}
        if modo == "ligar":
            return novas, f"Caso confirmado com a OS {folio}.", None
        aviso = f" {SEM_ETM}: o caso segue sem abrir OS." if not etms else ""
        return novas, "Caso confirmado sem OS." + aviso, None
    return regra


def _ligar_os(r, dados):
    folio = _folio_digitado(dados.get("os_folio"))
    os_ = _os_do_fracttal(r, folio)

    def regra(v):
        _so_em(v.caso, ANDAMENTO, NAO_ANDAMENTO)
        if _no_ciclo(v.caso.atual, folio):
            raise AC.Recusada(f"A OS {folio} já está no caso.")
        v.depois = lambda: _reler_a_ligada(r, folio, os_)
        return ([v.linha("os_ligada", os_folio=int(folio), os_id=_inteiro(os_.get("wid")))],
                f"OS {folio} ligada ao caso.", None)
    return regra


def _desligar_os(r, dados):
    folio = _folio_digitado(dados.get("os_folio"))

    def regra(v):
        _so_em(v.caso, ANDAMENTO, NAO_ANDAMENTO)
        if folio not in v.caso.atual.pais:
            if _no_ciclo(v.caso.atual, folio):
                raise AC.Recusada(f"A OS {folio} não está no caso como OS pai: a filha vem do Fracttal (pela OS pai "
                                  "dela) e não se desliga.")
            raise AC.Recusada(f"A OS {folio} não está no caso.")
        wid = _inteiro((r.oss.get(folio) or {}).get("wid")) or next(
            (_inteiro(e.get("os_id")) for e in reversed(v.eventos)
             if _folio(e.get("os_folio")) == folio and _inteiro(e.get("os_id"))), None)
        return [v.linha("os_desligada", os_folio=int(folio), os_id=wid)], f"OS {folio} desligada do caso.", None
    return regra


def _etm(r, dados):
    digitada = " ".join(str(dados.get("etm") or "").split())
    if not digitada:
        raise AC.Recusada("Escolha a ETM.")

    def regra(v):
        _so_em(v.caso, ANDAMENTO, NAO_ANDAMENTO)
        etm = _etm_da_usina(digitada, r.etms_da_usina.get(v.caso.usina_id, []))
        if etm in v.caso.atual.etms:
            raise AC.Recusada(f"A ETM {etm} já está no caso.")
        return [v.linha("etm_escolhida", etm_codigo=etm)], f"ETM {etm} no caso.", None
    return regra


def _escolha_do_diagnostico(dados) -> tuple | None:
    """(id, nome, novo) do diagnóstico que veio no pedido, ou None sem nenhum. Pelo id (escolhido da lista) ou pelo nome
    digitado; `novo` = a pessoa escolheu "Adicionar «nome» como diagnóstico" (05/12/2026)."""
    did = AC._int(dados.get("diagnostico_id"))
    nome = " ".join(str(dados.get("nome") or "").split())
    novo = dados.get("novo") is True or str(dados.get("novo") or "").strip().lower() in ("1", "true", "sim")
    if did is None and not nome:
        return None
    if did is None and len(nome) > DG.NOME_MAX:
        raise AC.Recusada(f"Até {DG.NOME_MAX} caracteres no nome do diagnóstico: o nome tem {len(nome)}.")
    return did, nome, novo


def _diagnostico(r, dados):
    escolha = _escolha_do_diagnostico(dados)
    if escolha is None:
        raise AC.Recusada("Escolha o diagnóstico da lista: " + ", ".join(r.diagnosticos.values()) + ".")

    def regra(v):
        _so_em(v.caso, MAO, NAO_MAO)
        did, nome = v.diagnostico(escolha)
        if v.caso.atual.diagnostico_id == did:
            raise AC.Recusada(f"O diagnóstico do caso já é {nome}.")
        extra = " O caso foi para Em tratamento." if v.caso.estado == "abe" else ""
        return [v.linha("diagnostico", diagnostico_id=did)], f"Diagnóstico: {nome}.{extra}", None
    return regra


def _comentar(r, dados):
    texto = _texto(dados.get("texto"), True, "Escreva o comentário antes de salvar.")

    def regra(v):
        return [v.linha("comentario", texto=texto)], "Comentário salvo no caso.", None
    return regra


def _resolver(r, dados):
    """Levi, 05/12/2026: o Resolver exige diagnóstico E comentário. O diagnóstico vem da janela (preenchida com o do caso)
    ou, sem ele no pedido, é o que o caso já tem; nenhum dos dois recusa (`DIAG_RESOLVER`). O diagnóstico novo ou
    trocado na janela vai como evento `diagnostico` junto do `resolvido`, na mesma gravação (e, se novo, a linha do
    catálogo também). O diagnóstico é conferido ANTES do texto, na ordem da janela (revisão da rodada 2, 05/12/2026):
    sem nenhum, a recusa é a `DIAG_RESOLVER` mesmo sem o texto; o texto só depois, já dentro da trava."""
    escolha = _escolha_do_diagnostico(dados)

    def regra(v):
        _so_em(v.caso, MAO, NAO_MAO)
        atual, novas = v.caso.atual.diagnostico_id, []
        if escolha is not None:
            did, _nome = v.diagnostico(escolha)
            if did != atual:
                novas.append(v.linha("diagnostico", diagnostico_id=did))
        elif atual is None:
            raise AC.Recusada(DIAG_RESOLVER)
        texto = _texto(dados.get("texto"), True, SEM_TEXTO_RESOLVER)
        novas.append(v.linha("resolvido", texto=texto))
        return novas, "Caso resolvido.", None
    return regra


def _problema(r, dados):
    """O problema do caso escrito por quem age (Levi, 05/12/2026: "O problema" mostrava o título da OS, "Teste dos
    sensores...", que não é o problema). Uma linha, até `PROBLEMA_MAX`; o mesmo texto de agora não grava de novo."""
    t = " ".join(str(dados.get("texto") or "").split())
    if not t:
        raise AC.Recusada("Escreva o problema antes de salvar.")
    if len(t) > PROBLEMA_MAX:
        raise AC.Recusada(f"Até {PROBLEMA_MAX} caracteres no problema: o texto tem {len(t)}.")

    def regra(v):
        _so_em(v.caso, ANDAMENTO, NAO_ANDAMENTO)
        if t == v.frase():
            raise AC.Recusada("O problema do caso já é esse.")
        return [v.linha("problema", texto=t)], "Problema salvo.", None
    return regra


def _onde(r, dados):
    """Onde está o problema (Levi, 07/12/2026, rodada 5: "na parte de problema, vai ter o título do problema e onde está
    o problema [...] Justamente para linkar com a parte de coleta de dados"): os canais marcados nos botões da gaveta
    (IPOA, GHI, Temperatura, Chuva; mais de um pode, nenhum = limpar). Pode quem escreve o problema, no caso em
    andamento; a mesma escolha de agora não grava de novo (o livro só cresce, e cada Salvar é um evento)."""
    lista = dados.get("canais")
    if not isinstance(lista, list):
        raise AC.Recusada("Escolha os canais de onde está o problema: IPOA, GHI, Temperatura ou Chuva.")
    for c in lista:
        if str(c or "").strip() not in ON.CANAIS:
            raise AC.Recusada(f"Canal desconhecido: {str(c or '').strip() or '(vazio)'}.")
    escolhidos = ON.canais(lista)

    def regra(v):
        _so_em(v.caso, ANDAMENTO, NAO_ANDAMENTO)
        if escolhidos == tuple(v.caso.atual.onde):
            raise AC.Recusada("O apontado do caso já é esse.")
        texto = ON.curto(escolhidos) or "não apontado"
        return [v.linha("problema_onde", canais=escolhidos)], f"Onde está o problema: {texto}.", None
    return regra


def _reabrir(r, dados):
    texto = _texto(dados.get("texto"), False, "")

    def regra(v):
        _so_em(v.caso, ("res",), NAO_RES)
        n = v.caso.atual.n + 1
        return [v.linha("reaberto", ciclo=n, texto=texto)], f"Caso reaberto: ciclo {n}, em Aberto.", None
    return regra


def _mover(r, dados):
    de, para = str(dados.get("de") or "").strip(), str(dados.get("para") or "").strip()
    for x in (de, para):
        if x not in ESTADOS:            # o `mover_para` leva o estado desconhecido ao "mover": a trava é aqui
            raise AC.Recusada(f"Coluna desconhecida: {x or '(vazia)'}.")

    def regra(v):
        fresco = v.caso.estado
        if de != fresco:
            raise Conflito(f"O caso já está em {NOME[fresco]}: a página vai recarregar.")
        m = mover_para(fresco, para)
        if m["acao"] == "confirmar":
            raise Conflito("Confirme na janela: abrir a OS pai, ligar uma que existe ou sem OS agora.",
                           janela="confirmar")
        if m["acao"] == "resolver":
            raise Conflito("O Resolver pede um diagnóstico e um comentário: escreva na janela.", janela="resolver")
        if m["acao"] == "reabrir":
            n = v.caso.atual.n + 1
            return [v.linha("reaberto", ciclo=n)], f"{v.usina()}: {NOME[de]} → {NOME[para]} (ciclo {n})", None
        if m["acao"] == "mover":
            return ([v.linha("movido", estado_de=de, estado_para=para)], f"{v.usina()}: {NOME[de]} → {NOME[para]}",
                    None)
        if m["aviso"]:
            raise AC.Recusada(m["aviso"])
        return [], f"O caso já está em {NOME[fresco]}.", None      # soltou na mesma coluna: nada a gravar
    return regra


_PREPARA = {"confirmar": _confirmar, "ligar_os": _ligar_os, "desligar_os": _desligar_os, "etm": _etm,
            "diagnostico": _diagnostico, "comentar": _comentar, "resolver": _resolver, "reabrir": _reabrir,
            "mover": _mover, "problema": _problema, "onde": _onde}


def executar(caso_id: str, acao: str, dados: dict, usuario, pode_agir: bool) -> dict:
    """`{"ok": True, "mensagem", "ir"}` (`ir` = `{"etm", "observacao"}` no Confirmar abrindo a OS: a rota monta o
    endereço do Criar OS). Levanta `AC.Recusada` (o texto para a pessoa; nada gravado) e `Conflito` (a página velha)."""
    if acao not in ACOES:
        raise AC.Recusada(f"Ação desconhecida: {acao}.")
    if acao != "comentar" and not pode_agir:
        raise AC.Recusada(SO_O_SETOR)
    quem = _pessoa(usuario, acao == "comentar", "comentar no caso")
    r = _retrato_pronto()
    regra = _PREPARA[acao](r, dict(dados or {}))
    cofre = AC._cofre()
    saida: dict = {}

    def faz(eventos, diags):
        caso = next((c for c in _dobra(r, eventos).values() if c.caso_id == caso_id), None)
        if caso is None:
            raise AC.Recusada("Caso não encontrado: recarregue a página.")
        vez = _Vez(r, caso, eventos, cofre, quem, diags)
        novas, saida["mensagem"], saida["ir"] = regra(vez)
        saida["depois"] = vez.depois
        return novas, vez.novos_diag
    novos, diags = livro.gravar_com_catalogo(faz)
    if (novos or diags) and saida.get("depois"):
        saida["depois"]()
    return {"ok": True, "mensagem": saida["mensagem"], "ir": saida["ir"]}


def apontar(usina_id: int, texto: str, usuario) -> dict:
    """Apontar problema (todos com a tela; exige a pessoa). Sem caso em andamento, abre o Sugerido (ciclo novo); com caso
    em andamento, o `apontado` vai à linha do tempo dele e não muda o estado. `caso_id` volta para a página abrir a
    gaveta."""
    quem = _pessoa(usuario, True, "apontar um problema")
    texto = _texto(texto, True, "Escreva o que você viu na ETM.")
    uid = AC._int(usina_id)
    r = _retrato_pronto()
    if uid is None or uid not in r.cadastro:
        raise AC.Recusada("Escolha a usina na lista do cadastro.")
    cofre = AC._cofre()
    saida: dict = {}

    def faz(eventos):
        caso = _dobra(r, eventos).get(uid)
        if caso is not None and caso.estado in ANDAMENTO:
            ciclo = caso.atual.n
            saida["mensagem"] = (f"A usina já tem um caso em {NOME[caso.estado]}: o apontamento foi para a linha do "
                                 "tempo dele.")
        else:
            ciclo = caso.atual.n + 1 if caso else 1
            saida["mensagem"] = "Problema apontado: o caso entrou em Sugerido e espera o analista."
        # a usina foi escolhida na tela (`usina_ligada_por` = "tela", o das Ocorrências e das Anotações)
        return [livro.novo_evento(cofre, usina_id=uid, usina_ligada_por="tela", ciclo=ciclo, evento="apontado",
                                  origem="pessoa", quem=quem, texto=texto)]
    livro.gravar_com(faz)
    return {"ok": True, "mensagem": saida["mensagem"], "ir": None, "caso_id": livro.caso_id_da_usina(uid)}
