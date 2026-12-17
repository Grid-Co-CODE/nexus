"""Mapa de equipe: o expediente do técnico (17/12/2026, a LGPD v6 do Nexus Field).

O jurídico reprovou o termo da versão 5 e mandou a 6 (o pedido #978 do Jurídico na Intranet; o parecer não vem para o
repositório, que é público: aqui só o comportamento). O Levi decidiu, pela sessão Nexus Field: a coleta deixa de ser "da
primeira abertura do app até as 22h" e passa a ser **do Iniciar expediente ao Encerrar expediente**, com as 22h só como
trava; **fora do expediente o mapa não mostra posição**, o técnico aparece só como "Fora do expediente". Não há
encerramento automático por inatividade, nem intervalo, nem justificativa: o parado fora de usina com o expediente aberto
continua no mapa.

O contrato da casca 1.3.0 no `POST /t/campo/equipe/posicoes` (combinado com a sessão Nexus Field em 17/12/2026): todo lote
leva

    "expediente": {"n": <inteiro >= 1>, "inicio": <ms UTC>, "fim": <ms UTC ou null>, "por": "tecnico" | "trava" | "sair" | null}

- `fim` preenchido = o expediente acabou (o lote pode vir com `pontos: []`, e a casca o reenvia até o 200); `por` só vem
  junto com o `fim`;
- a 1.2.8 e as de antes não mandam o campo: valem pela regra antiga (a reserva abaixo);
- `"expediente": null` = a casca nova na conta que nunca iniciou um expediente (o aviso "sem permissão" antes do
  primeiro Iniciar): o lote vale como sem o campo, e o técnico está fora (a casca nova sem expediente não trabalha);
- depois de encerrado, os lotes seguintes levam o mesmo expediente com o `fim` (o aviso "sem" depois do Encerrar), e o
  encerramento com mais de 200 pontos na fila vem em vários lotes, todos com o mesmo `fim`;
- os encerramentos por enviar (até 10 na casca) chegam antes dos lotes do expediente novo, um lote por expediente, do
  mais antigo ao mais novo, cada um com o SEU expediente e só os seus pontos (no Sair, todos antes do revogar): o ponto
  confere contra o expediente do próprio lote, nunca contra o último guardado (o dia sem sinal com 7h-12h e 13h-18h
  chega à noite, e os da manhã não caem pelo da tarde). A repetição de um encerramento antigo (o 200 que se perdeu)
  depois do expediente novo não reabre nada, não volta o último ponto e não muda a permissão (`anotar` diz que o lote
  é atrasado);
- o `fim` igual ao `inicio` vale: a trava fecha assim o expediente que ficou aberto com a data errada (o relógio do
  celular adiantado e depois corrigido);
- o campo torto nunca vira 400 (o 400 apaga o lote na casca): vale como se não tivesse vindo (`ler` devolve None);
- o lote fora de ordem: por pessoa e aparelho vale o expediente de `n` maior (o número do aparelho, que sobe 1 a cada
  Iniciar e nunca volta); no mesmo `n`, o que tem `fim` vence o que não tem (o lote atrasado não reabre o expediente
  encerrado). Pelo `n` e não pelo `inicio` porque, depois de a rede acertar o relógio do celular, o expediente mais novo
  pode ter o `inicio` MENOR (a sessão Nexus Field, 17/12/2026: o A começou "às 14:00" com o relógio 4 h adiantado, a
  casca o fechou, e o C começou às 10:21; pelo `inicio`, o A encerrado ficaria valendo o dia todo e o técnico sumiria
  do mapa). Sem o `n` (ausente ou torto, que nunca vira 400), a regra pelo `inicio`; entre aparelhos da mesma pessoa,
  também pelo `inicio` (o `n` é de cada aparelho). O lote de `n` menor não mexe no estado, e os pontos dele valem;
- o `fim` pode passar um pouco das 22h (a casca não deixa o fim antes do último ponto); a régua das 6h às 22h segue
  sobre cada ponto;
- o ponto fora de [inicio, fim] cai sem erro, sem folga (as duas horas são do mesmo relógio do celular). A janela das 6h às
  22h na hora do técnico segue como trava nas duas pontas (`JANELA_H`).

**A reserva sem o lote de encerramento** (o celular sem sinal na hora de encerrar): passou das 22h na hora do técnico
(o `fuso` do último lote), está fora; o expediente que começou em outro dia também. Na casca antiga, sem o campo: dentro
só de quem mandou ponto hoje (a primeira abertura) até as 22h.

**Onde mora:** no disco da pasta de dados (`equipe/expedientes.json`, cifrado com a chave do cadastro, como o
`celulares.json`): é o estado do aparelho, não um fato, e o reinício (todo push) não o apaga. Grava só quando muda.
"""
import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nexus.campo.equipe import JANELA_H

log = logging.getLogger(__name__)

POR = ("tecnico", "trava", "sair")
_CTX = "equipe/expedientes"
_BRT = timezone(timedelta(hours=-3))
_FUSO_MAX_MIN = 14 * 60


def _ms(v) -> int | None:
    """O instante em milissegundos: inteiro (o JSON 1.0 também), positivo; o booleano não é número aqui."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v <= 0:
        return None
    if isinstance(v, float) and not v.is_integer():
        return None
    return int(v)


def _n(v) -> int | None:
    """O número do expediente no aparelho: inteiro >= 1 (o JSON 1.0 também); o torto vale como sem o número."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v < 1:
        return None
    if isinstance(v, float) and not v.is_integer():
        return None
    return int(v)


def ler(bruto) -> dict | None:
    """O `expediente` do lote conferido contra o contrato, ou None (sem o campo ou torto: vale a regra antiga). O `n`
    entra só quando vem certo; torto, o expediente vale sem ele."""
    exp = _ler(bruto)
    n = _n(bruto.get("n")) if exp is not None else None
    return exp if n is None else {"n": n, **exp}


def _ler(bruto) -> dict | None:
    if not isinstance(bruto, dict) or not {"inicio", "fim", "por"} <= set(bruto):
        return None
    inicio, por = _ms(bruto["inicio"]), bruto["por"]
    if inicio is None:
        return None
    if bruto["fim"] is None:
        return {"inicio": inicio, "fim": None, "por": None} if por is None else None
    fim = _ms(bruto["fim"])
    if fim is None or fim < inicio or por not in POR:
        return None
    return {"inicio": inicio, "fim": fim, "por": por}


def vence(atual: dict | None, novo: dict, por_n: bool = True) -> bool:
    """O `novo` toma o lugar do `atual`: o de `n` maior (os dois com o `n`, e `por_n`) ou, sem ele, o de `inicio`
    maior; no mesmo, o encerrado vence o aberto."""
    if atual is None:
        return True
    if por_n and atual.get("n") is not None and novo.get("n") is not None:
        if novo["n"] != atual["n"]:
            return novo["n"] > atual["n"]
    elif novo["inicio"] != atual["inicio"]:
        return novo["inicio"] > atual["inicio"]
    return atual.get("fim") is None and novo["fim"] is not None


def dentro(t_ms: int, exp: dict) -> bool:
    """O ponto no instante `t_ms` é do expediente `exp` ([inicio, fim], o fim aberto = até agora)."""
    return exp["inicio"] <= t_ms and (exp["fim"] is None or t_ms <= exp["fim"])


def _local(inst: datetime, fuso_min) -> datetime:
    return inst.astimezone(timezone.utc) + timedelta(minutes=fuso_min)


def fora(registro: dict | None, ponto_de_hoje: bool, agora_utc: datetime) -> bool:
    """O técnico está fora do expediente agora (o mapa não mostra a posição dele)? `registro` = o que se sabe do
    expediente dele (`Expedientes.de`: o expediente da casca nova, ou None, e o `fuso` do último lote); `ponto_de_hoje`
    = há ponto de hoje (o dia de Brasília), a regra da casca antiga."""
    reg = registro or {}
    fuso = reg.get("fuso")
    fuso = -180 if not isinstance(fuso, int) or abs(fuso) > _FUSO_MAX_MIN else fuso
    agora_local = _local(agora_utc, fuso)
    if not (JANELA_H[0] <= agora_local.hour < JANELA_H[1]):
        return True                                     # a trava das 22h (e antes das 6h) na hora do técnico
    exp = reg.get("expediente")
    if exp is None:
        if reg.get("nova"):
            return True                                 # a casca nova que nunca iniciou um expediente
        return not ponto_de_hoje                        # a casca antiga: da primeira abertura (o 1º ponto) até as 22h
    if exp.get("fim") is not None:
        return True
    inicio = datetime.fromtimestamp(exp["inicio"] / 1000, tz=timezone.utc)
    return _local(inicio, fuso).date() != agora_local.date()     # o expediente de outro dia que não se encerrou


class Expedientes:
    """{pessoa_id: {"fuso": minutos, "nova": o último lote veio da casca nova (com o campo), "por_aparelho":
    {aparelho: expediente}}} na memória e no disco (cifrado)."""

    def __init__(self, arquivo: Path | None, cofre):
        self._arquivo, self._cofre = arquivo, cofre
        self._trava = threading.Lock()
        self._por_pessoa: dict[int, dict] = {}
        if arquivo is not None and arquivo.exists():
            try:
                dados = json.loads(cofre.decifrar(arquivo.read_text(encoding="utf-8").strip(), _CTX))
                self._por_pessoa = {int(k): v for k, v in dados.items()}
            except Exception as e:      # noqa: BLE001 — o arquivo que não abre: começa vazio, e o próximo lote refaz
                log.warning("equipe: o arquivo dos expedientes não abriu (%s)", type(e).__name__)

    def de(self, pessoa_id) -> dict | None:
        """{"expediente": o de agora de cada aparelho e, entre os aparelhos da pessoa, o de `inicio` maior (o `n` é de
        cada aparelho; None: a casca antiga, ou a nova que nunca iniciou), "fuso", "nova"}, ou None (nunca veio lote)."""
        with self._trava:
            r = self._por_pessoa.get(pessoa_id)
            if not r:
                return None
            exps = [e for e in (r.get("por_aparelho") or {}).values() if e]
            melhor = None
            for e in exps:
                if vence(melhor, e, por_n=False):
                    melhor = e
            return {"expediente": dict(melhor) if melhor else None, "fuso": r.get("fuso"), "nova": bool(r.get("nova"))}

    def anotar(self, pessoa_id: int, aparelho: str, exp: dict | None, fuso, nova: bool = False) -> bool:
        """O que o lote disse: o expediente (já lido; None = sem o campo, ou nulo, que não apaga o que se sabia), o fuso e
        se veio da casca nova (`nova`: o campo veio, válido ou nulo). Devolve True quando o lote é de um expediente mais
        velho que o guardado do aparelho (o encerramento atrasado ou repetido: não muda o estado de agora). Grava só
        quando muda; o disco que falha vai ao log e não derruba o lote."""
        fuso = int(fuso) if isinstance(fuso, (int, float)) and not isinstance(fuso, bool) and abs(fuso) <= _FUSO_MAX_MIN \
            else None
        with self._trava:
            r = self._por_pessoa.setdefault(pessoa_id, {"fuso": None, "por_aparelho": {}})
            mudou = False
            guardado = (r["por_aparelho"] or {}).get(aparelho)
            atrasado = exp is not None and guardado is not None and vence(exp, guardado)
            if not atrasado and fuso is not None and r.get("fuso") != fuso:
                r["fuso"], mudou = fuso, True
            if not atrasado and bool(r.get("nova")) != bool(nova):
                r["nova"], mudou = bool(nova), True
            if exp is not None and vence((r["por_aparelho"] or {}).get(aparelho), exp):
                r["por_aparelho"][aparelho], mudou = dict(exp), True
            if not mudou or self._arquivo is None:
                return atrasado
            texto = json.dumps({str(k): v for k, v in self._por_pessoa.items()}, separators=(",", ":"))
            try:
                self._arquivo.parent.mkdir(parents=True, exist_ok=True)
                tmp = self._arquivo.with_suffix(".tmp")
                tmp.write_text(self._cofre.cifrar(texto, _CTX), encoding="utf-8")
                tmp.replace(self._arquivo)
            except OSError as e:
                log.warning("equipe: o arquivo dos expedientes não foi gravado (%s)", type(e).__name__)
            return atrasado
