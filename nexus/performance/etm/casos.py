"""O estado de cada caso de ETM (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos), dobrado do livro
`nexus_etm_casos` e das cópias do Fracttal (a das OS de ETM, a das filhas e a das OS ligadas à mão) na ordem do relógio.

Os passos automáticos (a OS nova, a 1ª filha, a conclusão da última OS pai) NÃO são gravados: saem daqui, a cada leitura,
das cópias do Fracttal. Gravá-los faria duas máquinas do Nexus duplicarem ou sobrescreverem o mesmo passo (spec, seção
7). Por isso a função é PURA (nada de Flask, banco ou disco): o mesmo livro e as mesmas cópias dão sempre os mesmos casos.
A tabela das regras é a da spec 4.2; o que não está nela não muda o estado e só vai à linha do tempo.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from .fluxo import ESTADOS, caso_id_da_usina
from .onde import da_linha as _canais_da_linha
from .onde import sem_colunas as _sem_colunas

BRT = timezone(timedelta(hours=-3))        # o mesmo do `leitura.BRT`: a hora do Fracttal sem fuso é de Brasília
ANDAMENTO = ("sug", "abe", "tra", "con")
MAO = ("abe", "tra", "con")                # entre estes três, o mover à mão vale sempre
REABRE = (None, "res", "des")              # sem caso, ou caso fechado: o próximo começo abre um ciclo novo
DO_FRACTTAL = ("os_criada", "os_concluida", "os_cancelada", "filha_criada")
CONCLUIDA, CANCELADA = "Concluída", "Cancelada"      # o `os_equipe.STATUS_OS` da cópia


@dataclass
class Ciclo:
    n: int
    aberto_em: datetime
    origem: str                            # "pessoa", "fracttal", "migracao"
    estado: str
    mudou_em: datetime
    pais: list[str] = field(default_factory=list)                   # folios, na ordem de entrada
    filhas: dict[str, list[str]] = field(default_factory=dict)      # folio pai → folios
    etms: list[str] = field(default_factory=list)
    diagnostico_id: int | None = None
    resolvido_em: datetime | None = None
    resolvido_por: str = ""                # "pessoa" / "migracao"
    posto_em_conferencia_em: datetime | None = None
    apontado_id: str = ""                  # o `id` do 1º `apontado` do ciclo (a frase do cartão)
    problema_id: str = ""                  # o `id` do último `problema` do ciclo (o escrito vence o apontado e a OS)
    # onde está o problema (Levi, 07/12/2026, rodada 5): os canais do último `problema_onde` do ciclo, na ordem dos
    # botões (`onde.CANAIS`); () = não apontado. É o que liga o caso aos Furos de coleta (`onde.janelas`)
    onde: tuple = ()
    passos: list[dict] = field(default_factory=list)


@dataclass
class Caso:
    caso_id: str
    usina_id: int
    ciclos: list[Ciclo] = field(default_factory=list)
    antes: list[dict] = field(default_factory=list)     # o ciclo 0: os passos de antes da virada

    @property
    def atual(self) -> Ciclo:
        return self.ciclos[-1]

    @property
    def estado(self) -> str:
        return self.atual.estado

    @property
    def voltou(self) -> int:
        return len(self.ciclos) - 1


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _inteiro(v) -> int | None:
    """O banco devolve número como int, texto ou float ("18480", "18480.0"): sai igual."""
    try:
        return int(float(v)) if _txt(v) else None
    except (TypeError, ValueError):
        return None


def _folio(v) -> str:
    n = _inteiro(v)
    return "" if n is None else str(n)


def _hora(v, fuso) -> datetime | None:
    """Sempre com fuso: o livro é UTC e o Fracttal é Brasília, e comparar uma hora sem fuso com outra com fuso quebra (ou,
    pior, compara errado)."""
    if isinstance(v, datetime):
        d = v
    elif isinstance(v, date):
        d = datetime(v.year, v.month, v.day)
    else:
        s = _txt(v)
        if not s:
            return None
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=fuso)


def _so_o_dia(v) -> bool:
    return (isinstance(v, date) and not isinstance(v, datetime)) or (isinstance(v, str) and len(v.strip()) == 10)


def _dia(v) -> datetime | None:
    """`data_id_conclusao` (AAAAMMDD) → 00:00 daquele dia em Brasília (regra 7: o dia é o de Brasília)."""
    n = _inteiro(v)
    try:
        return datetime.strptime(str(n), "%Y%m%d").replace(tzinfo=BRT) if n else None
    except ValueError:
        return None


def _quando_fim(o: dict) -> datetime | None:
    """A hora da conclusão (ou do cancelamento): o `fim_iso`, senão a `atividade_iso`, senão a `criada_iso`.

    O `fim_iso` do `os_equipe._cartao` é só o DIA de Brasília. Como 00:00, a conclusão das 15:30 passaria na frente de
    tudo o que as pessoas fizeram naquele dia (o `movido` da manhã seria recusado) e até da criação da OS no mesmo dia (o
    caso nunca iria a Em conferência). A `atividade_iso` do mesmo dia é o mesmo fato com a hora; e nenhuma conclusão vem
    antes da criação da própria OS."""
    criada, ativ = _hora(o.get("criada_iso"), BRT), _hora(o.get("atividade_iso"), BRT)
    fim = _hora(o.get("fim_iso"), BRT)
    if fim and ativ and _so_o_dia(o.get("fim_iso")) and ativ.astimezone(BRT).date() == fim.date():
        fim = ativ
    q = fim or ativ or criada
    return max(q, criada) if q and criada else q


def _filhas_conhecidas(filhas) -> set[str]:
    """Os folios que a cópia das filhas tem debaixo de alguma pai. O "Criar OS filha" feito na própria ETM cai também na
    cópia de ETM: é filha, não problema novo, e não abre caso, não entra como pai nem segura a conclusão."""
    return {_folio(x.get("os")) for lista in (filhas or {}).values() for x in lista or [] if _folio(x.get("os"))}


def _passos(eventos, oss, filhas, ligadas) -> tuple[list[dict], int]:
    """Os passos na ordem do relógio e quantos ficaram de fora sem hora legível (sem hora não há ordem: não se inventa).
    `ordem` desempata: os do Fracttal são numerados antes dos do livro, e o livro na ordem da gravação."""
    saida, sem_hora = [], 0

    def poe(quando, tipo, folio, linha, pai=""):
        nonlocal sem_hora
        if quando is None:
            sem_hora += 1
            return
        saida.append({"quando": quando, "ordem": len(saida), "tipo": tipo, "os": folio, "pai": pai, "linha": linha})

    def fim(o, f):
        st = _txt(o.get("status"))
        if st in (CONCLUIDA, CANCELADA):          # a OS aberta não tem passo de conclusão
            poe(_quando_fim(o), "os_concluida" if st == CONCLUIDA else "os_cancelada", f, o)

    vistos, pai_do_wid, sao_filhas = set(), {}, _filhas_conhecidas(filhas)
    for o in oss:
        f = _folio(o.get("os"))
        # a filha não entra em `vistos`: se alguém a ligou à mão como pai, a conclusão dela vem das ligadas
        if f and f not in vistos and f not in sao_filhas:
            vistos.add(f)
            poe(_hora(o.get("criada_iso"), BRT), "os_criada", f, o)
            fim(o, f)
    for chave, o in (ligadas or {}).items():
        f = _folio(o.get("os")) or _folio(chave)
        if f and f not in vistos:
            # a OS ligada à mão que não é de ETM (o corretivo do inversor ligado ao caso) só traz a conclusão: quem abre
            # caso é a OS de ETM da usina (spec 4.2 e 4.3)
            vistos.add(f)
            fim(o, f)
    for o in [*oss, *(ligadas or {}).values()]:
        if _folio(o.get("wid")) and _folio(o.get("os")):
            pai_do_wid.setdefault(_folio(o.get("wid")), _folio(o.get("os")))
    # a cópia das filhas é por `wid` da pai (`filhas.dados()`); o ciclo guarda a pai pelo número
    for wid, lista in (filhas or {}).items():
        pai = pai_do_wid.get(_folio(wid), "")
        for x in lista or []:
            if _folio(x.get("os")):
                poe(_hora(x.get("criada_iso"), BRT), "filha_criada", _folio(x.get("os")), x, pai)
    for e in eventos:
        poe(_hora(e.get("registrado_em"), timezone.utc), _txt(e.get("evento")), _folio(e.get("os_folio")), e)
    saida.sort(key=lambda p: (p["quando"], p["ordem"]))
    return saida, sem_hora


def passos(eventos: list[dict], oss: list[dict], filhas: dict[str, list[dict]], ligadas: dict[str, dict]) -> list[dict]:
    """Cada passo: `{"quando", "ordem", "tipo", "os", "pai", "linha"}`; `tipo` = o `evento` do livro, ou `os_criada`,
    `os_concluida`, `os_cancelada`, `filha_criada` do Fracttal; `pai` = o folio da pai na `filha_criada` (senão "")."""
    return _passos(eventos, oss, filhas, ligadas)[0]


class _Dobra:
    """O estado ao longo da dobra. As conclusões e as filhas valem a partir do PRÓPRIO passo, nunca pelo status de agora
    (spec 4.2: "o automático vale no evento"): o caso movido à mão para Aberto às 10:00 não volta a Em conferência às
    11:00 por uma OS que só concluiu às 12:00."""

    def __init__(self, virada: datetime, usina_de: dict[str, int], cartao: dict[str, dict]):
        self.virada, self.usina_de, self.cartao = virada, usina_de, cartao
        self.casos: dict[int, Caso] = {}
        self.antes: dict[int, list] = {}
        self.ignorados = 0
        self.concluidas, self.canceladas = set(), set()
        self.filhas_de: dict[str, list] = {}

    def passo(self, p: dict) -> None:
        t, f = p["tipo"], p["os"]
        if t == "os_concluida":
            self.concluidas.add(f)
        elif t == "os_cancelada":
            self.canceladas.add(f)
        elif t == "filha_criada" and p["pai"] and f not in self.filhas_de.setdefault(p["pai"], []):
            self.filhas_de[p["pai"]].append(f)
        if t in DO_FRACTTAL:
            alvos = self._alvos_da_os(t, p["pai"] if t == "filha_criada" else f)
        else:
            uid = _inteiro(p["linha"].get("usina_id"))
            if uid is None:
                self.ignorados += 1                # linha do livro sem usina: não há caso para ela
                return
            alvos = [uid]
        for uid in alvos:
            if p["quando"] < self.virada:
                self.antes.setdefault(uid, []).append(p)       # o ciclo 0: só a linha do tempo
                continue
            if t in DO_FRACTTAL:
                self._fracttal(uid, p)
            else:
                self._livro(uid, p)
            if uid in self.casos:
                self.casos[uid].atual.passos.append(p)

    def _alvos_da_os(self, tipo: str, folio: str) -> list[int]:
        """A usina da OS de ETM pela ligação e, para a conclusão e a filha, os casos que têm a OS como pai no ciclo atual
        (a OS ligada à mão pode ser de outra usina, ou de nenhuma)."""
        alvos = {self.usina_de[folio]} if folio in self.usina_de else set()
        if tipo != "os_criada":
            alvos |= {u for u, c in self.casos.items() if folio in c.atual.pais}
        return sorted(alvos)

    def _ciclo_novo(self, uid: int, quando: datetime, origem: str, estado: str) -> Ciclo:
        if uid not in self.casos:
            self.casos[uid] = Caso(caso_id_da_usina(uid), uid)
        c = self.casos[uid]
        c.ciclos.append(Ciclo(n=len(c.ciclos) + 1, aberto_em=quando, origem=origem, estado=estado, mudou_em=quando))
        return c.atual

    @staticmethod
    def _muda(cic: Ciclo, para: str, quando: datetime) -> None:
        if para != cic.estado:
            cic.estado, cic.mudou_em = para, quando
        if para != "con":
            cic.posto_em_conferencia_em = None      # tirado de Em conferência, a conferência para (spec 4.2)

    def _poe_pai(self, cic: Ciclo, folio: str) -> bool:
        """True se a OS entrou agora. Só a entrada é evento: a OS que já estava não roda de novo a regra da conclusão
        (senão o 2º `os_ligada` tiraria de Aberto o caso que alguém moveu à mão)."""
        if not folio or folio in cic.pais:
            return False
        cic.pais.append(folio)
        # as filhas que a pai já tem são do ciclo sem ninguém ligar (spec 4.3): a virada em Em tratamento chega com
        # elas. Não mudam o estado: a filha só move o caso no passo dela
        if self.filhas_de.get(folio):
            cic.filhas[folio] = list(self.filhas_de[folio])
        return True

    def _conclusao(self, cic: Ciclo, quando: datetime) -> None:
        """Ao menos uma pai Concluída e nenhuma aberta (a Cancelada não conta para nenhum lado): Em conferência."""
        if cic.estado in ("abe", "tra") and any(x in self.concluidas for x in cic.pais) and \
                all(x in self.concluidas or x in self.canceladas for x in cic.pais):
            self._muda(cic, "con", quando)

    def _fracttal(self, uid: int, p: dict) -> None:
        t, f, q = p["tipo"], p["os"], p["quando"]
        c = self.casos.get(uid)
        cic, est = (c.atual, c.estado) if c else (None, None)
        if t == "os_criada":
            if est in REABRE:
                cic = self._ciclo_novo(uid, q, "fracttal", "abe")
            elif est == "sug":
                self._muda(cic, "abe", q)
            self._poe_pai(cic, f)
        elif t in ("os_concluida", "os_cancelada"):
            if cic and f in cic.pais:
                self._conclusao(cic, q)
        elif t == "filha_criada" and cic and p["pai"] in cic.pais and est in ANDAMENTO:
            fs = cic.filhas.setdefault(p["pai"], [])
            if f not in fs:
                fs.append(f)
            if est == "abe":
                self._muda(cic, "tra", q)

    def _livro(self, uid: int, p: dict) -> None:
        """O passo de pessoa (ou da virada). O que não vale no estado soma `ignorados` e só vai à linha do tempo: é isso
        que torna inofensivo o evento repetido (o 2º reaberto, o confirmado sem OS num Aberto, o movido de um caso já
        resolvido).

        A página velha é barrada na ESCRITA (a ação decide sobre o livro relido dentro da trava: o 409), não aqui: a
        dobra é refeita a cada leitura, e um fato do Fracttal que chega à cópia depois do clique (a filha das 10:00 que
        só aparece na volta das 10:25) com hora de antes dele não pode desfazer o que a pessoa fez e o servidor aceitou
        (I2/R27 da revisão final, 04/12/2026; spec 4.2: "À mão vale sempre")."""
        t, f, q, e = p["tipo"], p["os"], p["quando"], p["linha"]
        c = self.casos.get(uid)
        cic, est = (c.atual, c.estado) if c else (None, None)
        vale = True
        if t == "migracao":
            para = _txt(e.get("estado_para"))
            vale = c is None and para in ESTADOS
            if vale:
                cic = self._ciclo_novo(uid, q, "migracao", para)
                if para == "res":
                    cic.resolvido_em, cic.resolvido_por = _dia(e.get("data_id_conclusao")), "migracao"
        elif t == "apontado":
            vale = est in REABRE
            if vale:
                self._ciclo_novo(uid, q, "pessoa", "sug").apontado_id = _txt(e.get("id"))
        elif t == "confirmado":
            ligar = _txt(e.get("modo")) == "ligar"
            if est == "sug":
                self._muda(cic, "abe", q)
                if ligar and self._poe_pai(cic, f):
                    self._conclusao(cic, q)        # ligar uma OS já concluída torna "todas as pai concluídas" verdade
            elif ligar and est in MAO:
                # o Confirmar foi aceito em Sugerido, mas a OS de ETM nova de antes dele chegou à cópia depois e a dobra
                # refeita já acha o caso em Aberto (I2/R27): a OS ligada entra como pai, como um `os_ligada`; se já era
                # pai, nada muda e soma `ignorados`
                vale = self._poe_pai(cic, f)
                if vale:
                    self._conclusao(cic, q)
            else:
                vale = False
        elif t == "os_ligada":
            # a OS que já é pai (o 2º clique, ou a que o `confirmado` com modo "ligar" já pôs, que o Confirmar grava
            # sozinho, sem `os_ligada` junto: R11) não muda nada: soma `ignorados`
            vale = est in ANDAMENTO and self._poe_pai(cic, f)
            if vale:
                da_virada = _txt(e.get("origem")) == "migracao"
                criada = _hora((self.cartao.get(f) or {}).get("criada_iso"), BRT)
                if da_virada and cic.origem == "migracao" and criada:
                    cic.aberto_em = min(cic.aberto_em, criada)     # o ciclo da virada começa na OS mais antiga dele
                # Na virada, quem diz o estado é o `estado_para` do `migracao`: o Aberto dela leva também as concluídas
                # que esperam a Performance (R15, 03/12/2026), e a regra rodada a cada `os_ligada` dependeria da ordem
                # da gravação (a concluída gravada primeiro levaria o caso a Em conferência). A conclusão de verdade da
                # aberta, depois da virada, move o caso pelo passo `os_concluida` dela.
                if not da_virada:
                    self._conclusao(cic, q)
        elif t == "os_desligada":
            vale = est in ANDAMENTO
            if vale and f in cic.pais:
                cic.pais.remove(f)
                cic.filhas.pop(f, None)
                self._conclusao(cic, q)
        elif t == "etm_escolhida":
            vale = est in ANDAMENTO
            etm = _txt(e.get("etm_codigo"))
            if vale and etm and etm not in cic.etms:
                cic.etms.append(etm)
        elif t == "diagnostico":
            vale = est in MAO
            if vale:
                cic.diagnostico_id = _inteiro(e.get("diagnostico_id"))
                if est == "abe":
                    self._muda(cic, "tra", q)
        elif t == "resolvido":
            vale = est in MAO
            if vale:
                self._muda(cic, "res", q)
                cic.resolvido_em, cic.resolvido_por = q, "pessoa"
        elif t == "reaberto":
            vale = est == "res"
            if vale:
                self._ciclo_novo(uid, q, "pessoa", "abe")
        elif t == "problema":
            # o problema escrito à mão (Levi, 05/12/2026: "O problema" mostrava o título da OS, que não é o problema):
            # o último do ciclo vale; não muda o estado
            vale = est in ANDAMENTO
            if vale:
                cic.problema_id = _txt(e.get("id"))
        elif t == "problema_onde":
            # onde está o problema (Levi, 07/12/2026): o último do ciclo vale, o limpar (os quatro em 0) inclusive; não
            # muda o estado. Fora do andamento (a aba que ficou aberta depois do Resolvido) não vale.
            # A linha sem as quatro colunas é ILEGÍVEL aqui (a instância antiga as derrubou e o espelho cifrado não abriu:
            # sem o Cofre): não mexe no apontado nem conta como limpar (revisão de 07/12/2026). O limpar de verdade tem
            # as quatro em 0, e 0 não é vazio
            vale = est in ANDAMENTO
            if vale and not _sem_colunas(e):
                cic.onde = _canais_da_linha(e)
        elif t == "movido":
            # à mão vale sempre entre os três do meio (I2/R27): o `estado_de` gravado é o que a página viu, e a escrita já
            # conferiu que era o do livro naquele instante; se a dobra de agora diz outro, foi um fato do Fracttal que
            # chegou atrasado à cópia, e o arrastar aceito segue valendo
            para = _txt(e.get("estado_para"))
            vale = est in MAO and para in MAO
            if vale:
                if para == "con" and est != "con":
                    cic.posto_em_conferencia_em = q
                self._muda(cic, para, q)
        # comentario e os passos das entregas futuras (sugerido, descartado, sinal, conferencia_reprovou): só a linha do
        # tempo, e não contam como ignorados
        if not vale:
            self.ignorados += 1


def montar(eventos: list[dict], oss: list[dict], filhas: dict[str, list[dict]], ligadas: dict[str, dict],
           usina_da_os: Callable[[dict], tuple[int | None, str | None]]) -> tuple[dict[int, Caso], dict]:
    """`({usina_id: Caso}, {"sem_ligacao", "ignorados", "virada_em", "sem_hora"})`.

    A virada é o menor `registrado_em` de um `migracao` no livro: sem ela não há caso, e os passos de antes dela vão para
    o ciclo 0 (`Caso.antes`) sem mudar nada. Só a OS de ETM ligada à usina (`usina_da_os`) conta; a que não liga soma
    `sem_ligacao` (o "!" da tela) e não vira caso. `sem_hora`: passos sem hora legível, que ficaram de fora da dobra."""
    lista, sem_hora = _passos(eventos, oss, filhas, ligadas)
    usina_de, sem_usina = {}, set()          # a ligação uma vez por OS (a cópia tem uma linha por número)
    sao_filhas = _filhas_conhecidas(filhas)  # a filha vai ao caso pela pai, não pela usina: não conta "sem ligação"
    for o in oss:
        f = _folio(o.get("os"))
        if f and f not in usina_de and f not in sem_usina and f not in sao_filhas:
            uid = _inteiro(usina_da_os(o)[0])
            if uid is None:
                sem_usina.add(f)
            else:
                usina_de[f] = uid
    viradas = [p["quando"] for p in lista if p["tipo"] == "migracao"]
    contas = {"sem_ligacao": len(sem_usina), "ignorados": 0, "virada_em": min(viradas) if viradas else None,
              "sem_hora": sem_hora}
    if not viradas:
        return {}, contas
    cartao = {_folio(o.get("os")): o for o in [*(ligadas or {}).values(), *oss] if _folio(o.get("os"))}
    d = _Dobra(contas["virada_em"], usina_de, cartao)
    for p in lista:
        d.passo(p)
    for uid, c in d.casos.items():
        c.antes = d.antes.get(uid, [])
    contas["ignorados"] = d.ignorados
    return d.casos, contas
