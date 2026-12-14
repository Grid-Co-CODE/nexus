"""O fato do chamado de garantia (12/10/2026): `nexus_chamados · fato_chamado`, as OS de acompanhamento de chamado do
Fracttal com os IDs do Nexus. Puro: quem lê o Fracttal e grava é `nexus/campo/chamados_acompanhamento.py`.

Levi, 12/10/2026, sobre a Visão do responsável contar chamados pela planilha de tickets: "Não quero informações da
planilha de tickets e sim do acompanhamento de chamados (...) O nexus é um ambiente centralizado e precisamos ter os
dados se conversando!". A planilha tinha mais de 1.000 ocorrências "abertas" (sem fim desde junho); o quadro de chamados,
18 abertas de verdade.

O que é a OS de acompanhamento (a "OS 3" do chamado de garantia; ver `nexus/torres/oscreator/os_creator/os_web/
acomp_web.py`): quando o técnico fecha a inspeção do chamado no App de Campo, o servidor do App cria sozinho a OS
"[Ativo] - Acompanhamento de chamado <marca>", tipo Administrativa, etiqueta CHAMADOS, com a marca
"[CHAMADO] Acompanhamento — <fabricante> · <componente>" na nota e UMA subtarefa: o nº do ticket aberto no fabricante.
O quadro Acompanhamento de chamados do OS Creator mostra Chegaram, Ticket aberto e Finalizados (90 dias) e continua
lendo o Fracttal ao vivo (é nele que a analista de chamados escreve o ticket e finaliza).

Grão: 1 linha = 1 OS de acompanhamento: em processo (`aberto`), em verificação (`verificacao`) e concluída nos últimos
90 dias (`concluido`), as colunas do quadro; cancelada fica fora, como lá. Foto acumulada: a linha muda até a OS fechar.

Limite medido em 12/10/2026: a API REST do Fracttal (a credencial do Nexus) NÃO traz a subtarefa do ticket (os
endpoints de subtarefa dão 400 e o `completed_percentage` fica 0 nas 17 abertas). Então "aguardando ticket" × "com o
fabricante" não está no fato: só no quadro, que lê com a sessão de quem entrou.

Sem pessoa e sem texto livre (a API do banco tem leitura aberta): o fabricante e o componente saem da marca da nota
(categorias, como "STI · Estrutura Trackers"); a nota, o técnico e a analista não vão. A usina liga pelo de-para do
Fracttal (o site da OS) ou pelo código do ativo; o equipamento, pelo código na dimensão de equipamento. Não liga = vazio
(regra 4), com o site e o código para consertar no cadastro.

A OS RETROATIVA (20/10/2026): a analista de chamados cria à mão a OS de acompanhamento de um chamado que já existia na
planilha de gestão de chamados, com a "Data da ocorrência / abertura do chamado" na nota. Levi, no mesmo dia: no banco, o
chamado abre nessa data ("A abertura do chamado"), e não no dia em que a OS entrou no Fracttal; a 1ª, de 21/08, contaria
0 dias. A data da nota vale quando é uma data de verdade e não depois da criação da OS; a duração conta dela (o dia, 00:00
em Brasília: a nota não traz a hora). `abertura_por` diz de onde veio (regra 5, linhagem): `nota` ou `os` (a criação).
A mesma leitura da tela está em `acomp_web.ler_nota` e `acomp_web.abertura_valida` (a camada de dados não importa o
clone do OS Creator, que a ponte carrega à parte, na 1ª visita a /os).
O STATUS DO CHAMADO (28/10/2026): Levi, no Painel do responsável: "Seria bom mostrar o status do chamado". É o da tela de
Garantias (`acomp_web.status_atual`): a última troca pela tela (`os_creator · chamados_obs`, tipo "status") ou, sem
troca, o "Status atual" da nota da retroativa. Só os valores da lista da analista (`dominios.STATUS_CHAMADO`; fora dela =
vazio e conta); `status_por` diz de onde veio (`tela` ou `nota`). A OS concluída (05/12/2026) vale por cima das duas:
"Concluído", `status_por` = `os` (a sugestão de 17/11 da equipe de chamados: 65 chamados com a OS fechada e o status parado
numa etapa, contados em 05/12, apareciam abertos nos relatórios).
O LOCAL DA FALHA (10/12/2026): Levi, "tem que ter a opção de escolher onde foi a falha". O que a pessoa escolhe na tela de
Garantias (`os_creator · chamados_obs`, tipo "local", a lista em `extra.locais`; vale a última), um ou mais da lista
fechada (`dominios.LOCAL_FALHA`), juntos por " + ". `local_falha_por` = "tela" (uma pessoa) ou "levantamento" (a carga
de 10/12/2026 com a sugestão pela nota dos chamados de tracker abertos, `extra.por`); sem escolha, os dois vazios. A
sugestão que a tela mostra sem gravar NÃO entra: só vira dado quando alguém confirma. O texto do "Outro" fica na aba das
observações (texto livre não vai ao fato, regra 8): aqui, só "Outro".
"""
import json
import re
from datetime import datetime, timedelta, timezone

from . import dominios
from .calendario import data_id
from .fatos import _id, _int, _txt, ligar_equipamento
from ..texto import sem_acento as _norm

LIVRO, ABA = "nexus_chamados", "fato_chamado"
NOME_LIVRO = "Nexus · chamados de garantia (OS de acompanhamento de chamado do Fracttal)"
# CÓPIA no PerformancePainel (`plataforma/diag_tratamento.py`, 27/10/2026): o Diagnóstico da usina lê este livro para dizer
# "aguardando fabricante há N dias". A leitura de lá é por NOME de coluna: coluna nova aqui não quebra, renomear quebra.
# O `status` e o `status_por` (28/10/2026) e o `local_falha` e o `local_falha_por` (10/12/2026) entram no FIM, pelo mesmo motivo.
CAB_CHAMADO = ["os", "data_id_abertura", "data_id_fim", "usina_id", "usina_ligada_por", "site_fracttal",
               "equipamento_id", "equipamento_ligado_por", "codigo_ativo", "situacao", "fabricante", "componente",
               "duracao_min", "abertura_por", "status", "status_por", "local_falha", "local_falha_por"]
TIPO = "snapshot_acumulado"
GRAO = ("1 linha = 1 OS de acompanhamento de chamado do Fracttal (em processo, em verificação ou concluída nos "
        "últimos 90 dias)")
CHAVE = ("os",)
MEDIDAS = (("duracao_min", "min", "aditiva"),)
FONTES = (("Fracttal (API REST)", "work_orders da tarefa Administrativa"),)
JANELA_ORIGEM = "o Fracttal guarda tudo; o fato leva as abertas, as em verificação e as concluídas dos últimos 90 dias"
SITUACAO = {1: "aberto", 2: "verificacao", 3: "concluido"}       # o status da OS no Fracttal (4 = cancelada: fora)
TIPO_TAREFA = "Administrativa"
MARCA = "[CHAMADO] Acompanhamento"
ETIQUETA = "CHAMADOS"           # a do quadro (`chamado_garantia.regras.ETIQUETA_ACOMPANHAMENTO`)
DIAS_CONCLUIDOS = 90                                             # os Finalizados do quadro
_BRT = timezone(timedelta(hours=-3))
_RX_MARCA = re.compile(r"\[CHAMADO\] Acompanhamento\s*[—-]\s*([^·\n]+?)\s*·\s*([^\n]+)")
_RX_ABERTURA = re.compile(r"^\s*(?:Data da ocorrência(?:\s*/\s*abertura do chamado)?|Abertura do chamado)\s*:\s*"
                          r"(\d{2}/\d{2}/\d{4})", re.IGNORECASE | re.MULTILINE)


def eh_os3(w: dict, equipe=None) -> bool:
    """A OS de acompanhamento, e não as antigas com a etiqueta CHAMADOS (a mesma regra do quadro, `acomp_web.eh_os3`,
    nos campos do REST): a marca na nota é o sinal forte; o título + o tipo Administrativa cobrem a nota vazia. E, desde
    14/12/2026, a OS com a etiqueta CHAMADOS no nome da equipe de chamados (`equipe` = (id, nome), a do quadro; sem ela,
    esta porta fica fechada): as nove OS subidas à mão para a equipe, sem o título nem a marca, que o quadro não mostrava."""
    if MARCA in str(w.get("task_note") or "") or MARCA in str(w.get("note") or ""):
        return True
    if ("acompanhamento de chamado" in _norm(w.get("description"))
            and _norm(TIPO_TAREFA) in _norm(w.get("tasks_log_task_type_main"))):
        return True
    return _da_equipe(w, equipe) and _tem_etiqueta(w, ETIQUETA)


def _tem_etiqueta(w: dict, nome: str) -> bool:
    alvo = _norm(nome)
    for e in w.get("labels") or ():
        txt = (e.get("description") or e.get("name")) if isinstance(e, dict) else e
        if _norm(txt) == alvo:
            return True
    return False


def _da_equipe(w: dict, equipe) -> bool:
    """A OS no nome da equipe de chamados: pelo id quando o REST traz (`id_personnel`, `id_assigned_user`), senão pelo
    nome (`user_assigned`, `personnel_description`). Sem a equipe, não."""
    rid, nome = equipe or (0, "")
    if not rid and not nome:
        return False
    for k in ("id_personnel", "id_assigned_user"):
        if w.get(k) not in (None, "") and rid:
            return _int(w.get(k)) == int(rid)
    return bool(nome) and _norm(nome) in {_norm(w.get("user_assigned")), _norm(w.get("personnel_description"))}


def marca(nota) -> tuple[str, str]:
    """("STI", "Estrutura Trackers") da marca "[CHAMADO] Acompanhamento — STI · Estrutura Trackers"; ("", "") sem ela."""
    m = _RX_MARCA.search(str(nota or ""))
    return (m.group(1).strip()[:40], m.group(2).strip()[:40]) if m else ("", "")


def abertura_da_nota(nota, criada: datetime | None) -> datetime | None:
    """A abertura do chamado escrita na nota da retroativa ("Data da ocorrência / abertura do chamado: 21/08/2026"),
    à 00:00 de Brasília. None sem ela, com data que não existe ou com data depois da criação da OS (erro de digitação):
    aí vale a criação, como sempre."""
    m = _RX_ABERTURA.search(str(nota or ""))
    if not m:
        return None
    try:
        a = datetime.strptime(m.group(1), "%d/%m/%Y").replace(tzinfo=_BRT)
    except ValueError:
        return None
    if criada is not None and a.date() > criada.astimezone(_BRT).date():
        return None
    return a


def status_da_nota(nota) -> str | None:
    """O "Status atual" escrito na nota da OS retroativa, como a tela de Garantias o lê (`acomp_web.ler_nota` e
    `status_atual`: as linhas "rótulo: valor" do cabeçalho, antes do Histórico e dos campos do formulário, partidas no
    '·'; vale a 1ª). O texto como está (quem o põe na lista é `dominios.status_chamado`); None sem a linha."""
    txt = str(nota or "")
    i = txt.find(MARCA)
    if i < 0:
        return None
    for linha in txt[i:].split("\n")[1:]:
        s = linha.strip()
        if s.startswith(("Histórico", "Campos do formulário", "Demais respostas")):
            break
        for parte in s.split("·"):
            k, _, v = parte.partition(":")
            if _norm(k) == "status atual":
                return v.strip()
    return None


def status_da_tela(obs) -> dict:
    """{nº da OS: o status da última troca pela tela de Garantias}, das linhas de `os_creator · chamados_obs` (tipo
    "status", o status em `extra`; "" = trocado para "Sem status"). A regra do `chamados_obs_store.status_por_os`: vale a
    última troca, pela hora gravada (`quando`). Desta aba só o status sai: o texto, a pessoa e o e-mail ficam lá."""
    out = {}
    for x in sorted(obs or (), key=lambda x: str(x.get("quando") or "")):
        if str(x.get("tipo") or "").strip() != "status" or not str(x.get("os") or "").strip():
            continue
        e = x.get("extra")
        if isinstance(e, str):
            try:
                e = json.loads(e) if e.strip() else {}
            except ValueError:
                e = {}
        st = e.get("status") if isinstance(e, dict) else None
        out[str(x.get("os")).strip()] = str(st if st is not None else "").strip()
    return out


def local_da_tela(obs) -> dict:
    """{nº da OS: ([locais], de onde veio)} da última escolha do local da falha (`os_creator · chamados_obs`, tipo
    "local", a lista em `extra.locais`; [] = retirado na tela; de onde veio em `extra.por`, "tela" sem a marca). Vale a
    última, pela hora gravada. Desta aba só a lista e a marca saem: o texto do "Outro", a pessoa e o e-mail ficam lá."""
    out = {}
    for x in sorted(obs or (), key=lambda x: str(x.get("quando") or "")):
        if str(x.get("tipo") or "").strip() != "local" or not str(x.get("os") or "").strip():
            continue
        e = x.get("extra")
        if isinstance(e, str):
            try:
                e = json.loads(e) if e.strip() else {}
            except ValueError:
                e = {}
        e = e if isinstance(e, dict) else {}
        lista, por = e.get("locais"), str(e.get("por") or "").strip()
        out[str(x.get("os")).strip()] = ([str(v) for v in lista] if isinstance(lista, list) else [],
                                         por if por in dominios.LOCAL_FALHA_POR else "tela")
    return out


def status_do_chamado(os_, nota, tela: dict) -> tuple[str | None, str | None, bool]:
    """(status, de onde veio, fora da lista): a última troca pela tela de Garantias vale; sem troca, o "Status atual" da
    nota (`acomp_web.status_atual`, a mesma ordem). Fora da lista (`dominios.status_chamado`) = vazio e conta (regra 4);
    trocado na tela para "Sem status" = vazio, pela tela."""
    k = str(os_ or "").strip()
    bruto, por = (tela[k], "tela") if k in (tela or {}) else (status_da_nota(nota), "nota")
    if bruto is None:
        return None, None, False
    st = dominios.status_chamado(bruto)
    return st, por, bool(str(bruto).strip()) and st is None


def _dt(v) -> datetime | None:
    s = _txt(v).replace("Z", "+00:00")
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _dia(d: datetime | None) -> int | None:
    """O dia de Brasília (regra 7: o Fracttal grava em UTC; 02:30Z é o dia anterior)."""
    return data_id(d.astimezone(_BRT).date()) if d else None


def linhas(rows, lig, equip=None, hoje=None, tela=None, conta=None, locais=None, equipe=None) -> list[list]:
    """As linhas do fato, na ordem de `CAB_CHAMADO`, pela OS. `rows` = as linhas do REST (uma por tarefa: a OS 3 tem uma
    só; repetida, vale a de criação mais antiga); `lig` = o `Ligador` do cadastro; `equip` = {código: equipamento_id}
    da dimensão de equipamento; `hoje` = o dia de Brasília (a concluída há mais de 90 dias sai, como no quadro); `tela` =
    as trocas de status pela tela de Garantias (`status_da_tela`); `conta` (um Counter, opcional) recebe quantos status
    ficaram fora da lista (`status_fora_da_lista`) e quantos locais da falha (`local_fora_da_lista`); `locais` = as
    escolhas do local da falha pela tela (`local_da_tela`); `equipe` = (id, nome) da equipe de chamados (`eh_os3`)."""
    por_os = {}
    for w in rows or ():
        st = _int(w.get("id_status_work_order"))
        os_ = _id(w.get("wo_folio"))
        if st not in SITUACAO or not os_ or not eh_os3(w, equipe):
            continue
        atual = por_os.get(os_)
        if atual is None or _txt(w.get("creation_date")) < _txt(atual.get("creation_date")):
            por_os[os_] = w
    out = []
    for os_, w in por_os.items():
        st = _int(w.get("id_status_work_order"))
        cri = _dt(w.get("creation_date"))
        fim = _dt(w.get("wo_final_date") or w.get("final_date")) if st in (2, 3) else None
        if st == 3 and fim and hoje and (hoje - fim.astimezone(_BRT).date()).days > DIAS_CONCLUIDOS:
            continue
        site, codigo = _txt(w.get("groups_1_description")), _txt(w.get("code"))
        uid, como = lig.usina(site, codigo)
        eid, ecomo = ligar_equipamento(equip, codigo)
        nota = w.get("task_note") or w.get("note")
        fab, comp = marca(nota)
        aberta = abertura_da_nota(nota, cri)
        ini = aberta or cri
        dur = round((fim - ini).total_seconds() / 60) if fim and ini and fim >= ini else None
        # a OS concluída leva o chamado junto (05/12/2026; `dominios.STATUS_CONCLUIDO`): a etapa que ficou na tela não vale
        status, status_por, fora = ((dominios.STATUS_CONCLUIDO, "os", False) if st == 3
                                    else status_do_chamado(os_, nota, tela))
        if conta is not None and fora:
            conta["status_fora_da_lista"] += 1
        k = str(os_)
        lista, local_por = (locais or {}).get(k) or ([], None)
        local, local_fora = dominios.local_falha(lista)
        if conta is not None and local_fora:
            conta["local_fora_da_lista"] += 1
        out.append([os_, _dia(ini), _dia(fim), uid, como, site or None, eid, ecomo, codigo or None, SITUACAO[st],
                    fab or None, comp or None, dur, "nota" if aberta else ("os" if cri else None), status, status_por,
                    local, local_por])
    out.sort(key=lambda r: r[0])
    return out
