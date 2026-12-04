"""A virada dos casos de ETM, o dia 1 do livro `nexus_etm_casos` (spec 9; Levi, 03/12/2026: "Toda usina com OS de ETM na
história ganha o seu caso, com um evento `migracao`, para nada sumir com a saída do Histórico").

Três peças, separadas de propósito:
- `planejar` é PURO (nada de Flask, banco ou Fracttal): a regra da spec 9 sobre a cópia das OS de ETM, as marcações por OS
  (`marcas.estado`, chaveado pelo `wid`: o `os_id` que o `marcas._evento` grava é o id do Fracttal, não o nº), a cópia
  das filhas (por `wid` da pai) e a ligação OS → usina (o `Ligador.usina` do retrato);
- `planilha` é o ensaio que vai ao Levi ANTES de gravar (spec 9: "a virada roda em modo ensaio e mostra quantos casos e
  em que estado, para o Levi ver"), com a razão de cada caso em português;
- `gravar` grava o plano: um `migracao` por usina (o estado da virada) e um `os_ligada` por OS do ciclo, num
  `livro.gravar_com` só, e só uma vez (o livro é para sempre, regra 10 do `nexus/dados/CLAUDE.md`); `conferir` diz,
  depois, onde o livro relido diverge do plano (a regra "conferir antes e depois de gravar").

Quem a roda é `ferramentas/etm_virada.py` (`--ensaio` e, só com o OK do Levi, `--gravar`).

As OS de cada ciclo: no Aberto e no Em tratamento, as abertas e, depois delas, as concluídas que seguem abertas para a
Performance (R15, revisão de 03/12/2026: fora do ciclo, o "Finalizado pela Performance" que a resolução grava nas OS do
ciclo, spec 6.1, nunca chegaria nelas, e o Finalizar em lote sai da tela, spec 6.2: ficariam pendentes para sempre); no Em
conferência, só essas concluídas; no Resolvido, nenhuma. A finalizada e a cancelada ficam no ciclo 0. O `casos.montar` dá
de volta o estado do plano em qualquer ordem da gravação porque o `os_ligada` da virada não roda a regra da conclusão (o
`estado_para` do `migracao` é que vale no instante da virada). A filha que também está na cópia de ETM (o "Criar OS
filha" feito na própria ETM) não é OS pai, a mesma regra do `casos._filhas_conhecidas`: vai ao caso pela pai.
"""
from datetime import datetime, timezone
from io import BytesIO
from typing import Callable

from ...engenharia import acompanhamento as AC
from . import livro
from .casos import BRT, CANCELADA, CONCLUIDA, _filhas_conhecidas, _folio, _hora, _inteiro, _quando_fim
from .fluxo import NOME
from .marcas import encerrada_em

ESTADOS_DA_VIRADA = ("abe", "tra", "con", "res")     # os que a virada dá (Sugerido e Descartado nascem do robô, entrega 2)
CAB_CASOS = ("Usina", "Estado", "OS no ciclo", "Data da conclusão", "Por quê", "usina_id")
CAB_SEM = ("OS", "Usina no Fracttal", "Código do ativo")
SEM_LIGACAO = "OS sem ligação (não viram caso)"
SEM_FOLIO = "OS sem número (não viram caso)"


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _lista(fs: list[str]) -> str:
    """"18428", "18428 e 18431", "18428, 18431 e 18440"."""
    return fs[0] if len(fs) == 1 else f"{', '.join(fs[:-1])} e {fs[-1]}"


def _no_plural(fs: list[str], um: str, varios: str) -> str:
    return f"OS {_lista(fs)} {um if len(fs) == 1 else varios}"


def _data_id(o: dict) -> int | None:
    """O dia de Brasília do fim da OS (regra 7), AAAAMMDD: o `fim_iso` e, sem ele, o mesmo recuo do `casos._quando_fim`
    (a atividade, a criação), para a data do caso ser a mesma do passo de conclusão que a dobra põe no ciclo 0."""
    q = _quando_fim(o)
    return int(q.astimezone(BRT).strftime("%Y%m%d")) if q else None


def _dia_txt(data_id: int | None) -> str:
    return datetime.strptime(str(data_id), "%Y%m%d").strftime("%d/%m/%Y") if data_id else ""


def _pendente(m: dict) -> str:
    """Por que a OS concluída no Fracttal segue aberta para a Performance (spec 9), ou "" se já foi encerrada."""
    if encerrada_em(m) is None:
        return "sem diagnóstico nem finalizado"
    if m.get("acompanhamento") and not m.get("finalizado"):
        return "em acompanhamento sem o finalizado"
    return ""


def _caso(uid: int, lista: list[dict], marcas: dict, filhas: dict, ligada_por: str) -> dict:
    """O caso de uma usina pela regra da spec 9. A Cancelada não é aberta nem concluída à espera: não segura nada."""
    def folios(os_):
        return [_folio(o.get("os")) for o in os_]
    abertas = [o for o in lista if _txt(o.get("status")) not in (CONCLUIDA, CANCELADA)]
    concluidas = [o for o in lista if _txt(o.get("status")) == CONCLUIDA]
    pend = [(o, _pendente(marcas.get(_folio(o.get("wid"))) or {})) for o in concluidas]
    a_conferir = [o for o, motivo in pend if motivo]
    data = None
    if abertas:
        ciclo = abertas + a_conferir          # as abertas primeiro (R15)
        com_filha = [o for o in abertas if filhas.get(_folio(o.get("wid")))]
        estado = "tra" if com_filha else "abe"
        por = _no_plural(folios(abertas), "aberta no Fracttal", "abertas no Fracttal")
        if com_filha:
            por += f"; com OS filha na {_lista(folios(com_filha))}"
        if a_conferir:
            n = len(a_conferir)
            por += f"; e {n} {'concluída' if n == 1 else 'concluídas'} a conferir (OS {', '.join(folios(a_conferir))})"
    else:
        ciclo = a_conferir
        if ciclo:
            estado = "con"
            por = f"Tudo concluído no Fracttal; {'aberta' if len(ciclo) == 1 else 'abertas'} para a Performance: " + \
                  ", ".join(f"OS {_folio(o.get('os'))} ({motivo})" for o, motivo in pend if motivo)
        else:
            # a data da última conclusão (spec 9); a usina só com canceladas (nenhuma conclusão) fica com a do último
            # cancelamento, para o Resolvido ter data e sair da coluna dos 30 dias como os outros
            estado = "res"
            datas = [d for d in map(_data_id, concluidas or lista) if d]
            data = max(datas) if datas else None
            quando = f"em {_dia_txt(data)}" if data else "sem data no Fracttal"
            por = (f"Tudo concluído e encerrado pela Performance; a última conclusão {quando}" if concluidas else
                   f"Só OS {'cancelada' if len(lista) == 1 else 'canceladas'} no Fracttal; a última {quando}")
    return {"usina_id": uid, "estado": estado, "oss": folios(ciclo), "data_id_conclusao": data, "por": por,
            "ligada_por": ligada_por, "wids": {_folio(o.get("os")): _inteiro(o.get("wid")) for o in ciclo}}


def planejar(oss: list[dict], marcas_por_os: dict[str, dict], filhas: dict[str, list[dict]],
             usina_da_os: Callable[[dict], tuple[int | None, str | None]]) -> dict:
    """`{"casos": [{"usina_id", "estado", "oss" (folios do ciclo, em ordem), "data_id_conclusao", "por", "ligada_por",
    "wids" ({folio: wid})}], "sem_ligacao": [folio], "sem_ligacao_onde": {folio: {"usina", "codigo"}}, "contas":
    {estado: casos, "sem_folio": OS sem nº}}`.

    `marcas_por_os` é o `marcas.estado(...)` (chave: o `wid` como texto); `filhas`, a cópia das filhas (chave: o `wid` da
    pai). A OS que não liga não vira caso e vai ao "Sem ligação" (regra 4: não liga = vazio + conta). A mesma cópia em
    qualquer ordem dá o mesmo plano: as OS são lidas pelo nº."""
    filhas = {_folio(k): v for k, v in (filhas or {}).items()}
    sao_filhas = _filhas_conhecidas(filhas)
    por_usina: dict[int, list[dict]] = {}
    ligada_por: dict[int, str] = {}
    sem, onde, vistos, sem_folio = [], {}, set(), 0
    for o in sorted(oss, key=lambda x: _inteiro(x.get("os")) or 0):
        f = _folio(o.get("os"))
        if not f:
            sem_folio += 1                    # regra 4: não liga = vazio + conta (a dobra também a deixa de fora)
            continue
        if f in vistos or f in sao_filhas:
            continue
        vistos.add(f)
        uid, por = usina_da_os(o)
        uid = _inteiro(uid)
        if uid is None:
            sem.append(f)
            onde[f] = {"usina": _txt(o.get("usina")), "codigo": _txt(o.get("codigo"))}
            continue
        por_usina.setdefault(uid, []).append(o)
        ligada_por.setdefault(uid, _txt(por))
    casos = [_caso(uid, por_usina[uid], marcas_por_os or {}, filhas, ligada_por[uid]) for uid in sorted(por_usina)]
    return {"casos": casos, "sem_ligacao": sem, "sem_ligacao_onde": onde,
            "contas": {**{e: sum(c["estado"] == e for c in casos) for e in ESTADOS_DA_VIRADA}, "sem_folio": sem_folio}}


def planilha(plano: dict, nome_da_usina: Callable[[int], str]) -> bytes:
    """O ensaio em `.xlsx`: "Casos" (um por usina), "Sem ligação" (as OS que não viram caso: o que falta no de-para do
    cadastro) e "Contas". Só a usina pelo nome do cadastro, os números das OS e as razões: nenhum nome de pessoa."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    def aba(ws, cab, larguras):
        ws.append(cab)
        for i, largura in enumerate(larguras, start=1):
            ws.cell(row=1, column=i).font = Font(bold=True)
            ws.column_dimensions[get_column_letter(i)].width = largura
        ws.freeze_panes = "A2"

    wb = Workbook()
    ws = wb.active
    ws.title = "Casos"
    aba(ws, CAB_CASOS, (34, 16, 22, 18, 90, 10))
    for c in plano["casos"]:
        dia = datetime.strptime(str(c["data_id_conclusao"]), "%Y%m%d") if c["data_id_conclusao"] else None
        ws.append([nome_da_usina(c["usina_id"]) or f"Usina {c['usina_id']}", NOME[c["estado"]],
                   ", ".join(c["oss"]) or None, dia, c["por"], c["usina_id"]])
        if dia:
            ws.cell(row=ws.max_row, column=4).number_format = "DD/MM/YYYY"
    ws = wb.create_sheet("Sem ligação")
    aba(ws, CAB_SEM, (10, 50, 24))
    onde = plano.get("sem_ligacao_onde") or {}
    for f in plano["sem_ligacao"]:
        o = onde.get(f) or {}
        ws.append([int(f), o.get("usina") or None, o.get("codigo") or None])
    ws = wb.create_sheet("Contas")
    aba(ws, ("Estado", "Casos"), (34, 10))
    for e in ESTADOS_DA_VIRADA:
        ws.append([NOME[e], plano["contas"].get(e, 0)])
    ws.append(["Total de casos", len(plano["casos"])])
    ws.append([SEM_LIGACAO, len(plano["sem_ligacao"])])
    ws.append([SEM_FOLIO, plano["contas"].get("sem_folio", 0)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def ja_rodou(eventos: list[dict]) -> str:
    """"A virada já rodou em DD/MM" (o 1º `migracao` do livro, dia de Brasília), ou "" se não rodou. A mesma frase na
    recusa do `gravar` e no aviso do ensaio."""
    feitas = [e for e in eventos if _txt(e.get("evento")) == "migracao"]
    if not feitas:
        return ""
    horas = [h for h in (_hora(e.get("registrado_em"), timezone.utc) for e in feitas) if h]
    return "A virada já rodou" + (f" em {min(horas).astimezone(BRT):%d/%m}" if horas else "")


def conferir(plano: dict, casos: dict, nome_da_usina: Callable[[int], str] | None = None) -> list[str]:
    """Onde o livro relido, dobrado pelo `casos.montar`, diverge do plano: o estado e as OS do ciclo de cada usina, e o
    caso que o plano não tem. Vazia = o que ficou gravado é o que o Levi aprovou no ensaio."""
    nome = nome_da_usina or (lambda uid: f"Usina {uid}")

    def com(oss):
        return f"com {', '.join(oss)}" if oss else "sem OS"
    out, planejadas = [], {c["usina_id"]: c for c in plano["casos"]}
    for uid, c in planejadas.items():
        caso = casos.get(uid)
        quem, plano_diz = f"{nome(uid)} ({uid})", f"o plano dá {NOME[c['estado']]} {com(c['oss'])}"
        if caso is None:
            out.append(f"{quem}: {plano_diz}; o livro não tem o caso")
        elif (caso.estado, list(caso.atual.pais)) != (c["estado"], c["oss"]):
            out.append(f"{quem}: {plano_diz}; o livro dá {NOME.get(caso.estado, caso.estado)} {com(caso.atual.pais)}")
    for uid in sorted(set(casos) - set(planejadas)):
        out.append(f"{nome(uid)} ({uid}): o livro tem o caso em {NOME.get(casos[uid].estado, casos[uid].estado)} e o "
                   "plano não")
    return out


def gravar(plano: dict, quando: datetime | None = None) -> int:
    """Grava o plano num `livro.gravar_com` só e devolve quantos casos nasceram. Recusa (`AC.Recusada`, nada gravado) se o
    livro relido dentro da trava já tem um `migracao`: a 2ª virada não abriria caso nenhum (a dobra ignora o `migracao`
    da usina que já tem caso), só deixaria ruído para sempre no livro.

    A virada é do sistema: sem pessoa (`quem=None`) e sem texto, logo nada a cifrar (o Cofre não é pedido). Todos os
    eventos levam a mesma hora e saem na ordem do plano: o `migracao` de cada usina antes das OS dela, a ordem que a dobra
    usa no empate.

    `quando` é a hora da FOTO do Fracttal de que o plano saiu (o `t0` do `preparar` da ferramenta, tomado antes de reler),
    e não a da escrita (I1/R26 da revisão final, 04/12/2026): com a hora da escrita, a OS criada entre a foto e a escrita
    caía antes da virada (ciclo 0) e nunca virava caso, e a que concluiu no intervalo deixava o caso preso em Aberto; com
    a hora da foto, esses passos dobram depois da migração. Sem `quando`, agora (os testes). Precisa do fuso: sem ele a
    hora seria lida como a local da máquina."""
    if quando is not None and quando.tzinfo is None:
        raise ValueError("a hora da virada precisa do fuso (a do Fracttal sem fuso é de Brasília, a do livro é UTC)")
    agora = (quando or datetime.now(timezone.utc)).astimezone(timezone.utc)

    def faz(eventos: list[dict]) -> list[dict]:
        ja = ja_rodou(eventos)
        if ja:
            raise AC.Recusada(ja)
        novas = []
        for c in plano["casos"]:
            base = {"usina_id": c["usina_id"], "usina_ligada_por": c.get("ligada_por") or "", "ciclo": 1,
                    "origem": "migracao", "quem": None, "quando": agora}
            novas.append(livro.novo_evento(None, evento="migracao", estado_para=c["estado"],
                                           data_id_conclusao=c["data_id_conclusao"], **base))
            for f in c["oss"]:
                novas.append(livro.novo_evento(None, evento="os_ligada", os_folio=int(f),
                                               os_id=(c.get("wids") or {}).get(f), **base))
        return novas
    return sum(e["evento"] == "migracao" for e in livro.gravar_com(faz))
