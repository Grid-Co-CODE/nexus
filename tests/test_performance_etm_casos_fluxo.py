"""O estado do caso de ETM (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos), dobrado do livro
`nexus_etm_casos` e das cópias do Fracttal na ordem do relógio (`casos.montar`). Os passos automáticos (a OS nova, a 1ª
filha, a conclusão da última pai) não são gravados: saem das cópias a cada leitura, e por isso o mesmo livro e as mesmas
cópias têm de dar sempre os mesmos casos."""
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from etm_casos_apoio import BRT, VIRADA, ev, liga, os_
from nexus.performance.etm import casos as C
from nexus.performance.etm import livro


def _montar(eventos, oss=(), filhas=None, ligadas=None):
    return C.montar([VIRADA, *eventos], list(oss), filhas or {}, ligadas or {}, liga)


def _brt(dia, h, m=0):
    return datetime(2026, 12, dia, h, m, tzinfo=BRT)


def test_sem_virada_nao_ha_caso():
    casos, contas = C.montar([ev("apontado", "2026-12-05T08:00")], [os_("18480")], {}, {}, liga)
    assert casos == {} and contas["virada_em"] is None


def test_os_antes_da_virada_e_o_ciclo_0():
    velha = os_("18400", criada="2026-12-01T10:00", status="Concluída", fim="2026-12-01T15:00")
    casos, _ = _montar([], [velha])
    assert 1 not in casos
    casos, contas = _montar([ev("migracao", "2026-12-04T03:00:05Z", estado_para="res", data_id_conclusao=20261201)],
                            [velha])
    c = casos[1]
    assert [(p["tipo"], p["os"]) for p in c.antes] == [("os_criada", "18400"), ("os_concluida", "18400")]
    assert c.estado == "res" and len(c.ciclos) == 1 and c.atual.pais == []
    assert contas["virada_em"] == datetime(2026, 12, 4, 3, 0, tzinfo=timezone.utc)


def test_os_nova_abre_o_caso_em_aberto():
    casos, _ = _montar([], [os_("18480")])
    c = casos[1]
    assert c.estado == "abe" and c.atual.origem == "fracttal" and c.atual.pais == ["18480"]
    assert c.atual.n == 1 and c.voltou == 0 and c.atual.aberto_em == c.atual.mudou_em == _brt(5, 9)
    assert c.caso_id == livro.caso_id_da_usina(1) and c.usina_id == 1


def test_apontado_e_depois_os_nova():
    ap = ev("apontado", "2026-12-05T08:00")
    casos, _ = _montar([ap], [os_("18480")])
    c = casos[1]
    assert c.estado == "abe" and c.voltou == 0 and c.atual.origem == "pessoa"
    assert c.atual.apontado_id == ap["id"] and c.atual.pais == ["18480"] and c.atual.mudou_em == _brt(5, 9)


def test_primeira_filha_poe_em_tratamento():
    filhas = {"901": [os_("18490", criada="2026-12-05T14:00", titulo="Troca do cabo"),
                      os_("18491", criada="2026-12-05T15:00", titulo="Datalogger")]}
    casos, _ = _montar([], [os_("18480", wid=901)], filhas)
    c = casos[1]
    assert c.estado == "tra" and c.atual.filhas == {"18480": ["18490", "18491"]}
    assert c.atual.mudou_em == _brt(5, 14)      # a 2ª filha não mexe no estado


def test_diagnostico_poe_em_tratamento():
    casos, contas = _montar([ev("diagnostico", "2026-12-05T10:00", diagnostico_id=3),
                             ev("diagnostico", "2026-12-05T11:00", diagnostico_id="4.0")], [os_("18480")])
    c = casos[1]
    assert c.estado == "tra" and c.atual.diagnostico_id == 4 and c.atual.mudou_em == _brt(5, 10)
    assert contas["ignorados"] == 0


def test_diagnostico_no_sugerido_e_ignorado():
    casos, contas = _montar([ev("apontado", "2026-12-05T08:00"), ev("diagnostico", "2026-12-05T10:00",
                                                                    diagnostico_id=3)])
    assert casos[1].estado == "sug" and casos[1].atual.diagnostico_id is None and contas["ignorados"] == 1


def test_conclusao_de_todas_as_pai_poe_em_conferencia():
    def estado(b_status, b_fim, a_status="Concluída"):
        a = os_("18480", status=a_status, fim="2026-12-05T12:00")
        b = os_("18481", criada="2026-12-05T09:30", status=b_status, fim=b_fim)
        return _montar([], [a, b])[0][1]

    assert estado("Em Processo", "").estado == "abe"
    c = estado("Concluída", "2026-12-05T13:00")
    assert c.estado == "con" and c.atual.mudou_em == _brt(5, 13) and c.atual.posto_em_conferencia_em is None
    assert estado("Cancelada", "2026-12-05T13:00").estado == "con"
    assert estado("Cancelada", "2026-12-05T13:00", a_status="Cancelada").estado == "abe"
    so_cancelada = _montar([], [os_("18480", status="Cancelada", fim="2026-12-05T12:00")])[0][1]
    assert so_cancelada.estado == "abe"


def test_resolver_e_reabrir_abrem_ciclo_novo():
    casos, _ = _montar([ev("resolvido", "2026-12-05T10:00")], [os_("18480")])
    c = casos[1]
    assert c.estado == "res" and c.atual.resolvido_em == _brt(5, 10) and c.atual.resolvido_por == "pessoa"
    casos, _ = _montar([ev("resolvido", "2026-12-05T10:00"), ev("reaberto", "2026-12-05T11:00")], [os_("18480")])
    c = casos[1]
    assert c.estado == "abe" and len(c.ciclos) == 2 and c.voltou == 1
    assert c.atual.n == 2 and c.atual.origem == "pessoa" and c.atual.pais == [] and c.ciclos[0].pais == ["18480"]
    casos, _ = _montar([ev("resolvido", "2026-12-05T10:00")],
                       [os_("18480"), os_("18485", criada="2026-12-05T12:00")])
    c = casos[1]
    assert c.estado == "abe" and c.voltou == 1 and c.atual.origem == "fracttal" and c.atual.pais == ["18485"]


def test_movido_a_mao_nao_e_desfeito_pelo_automatico():
    filhas = {"901": [os_("18490", criada="2026-12-05T09:45")]}
    movido = ev("movido", "2026-12-05T10:00", estado_de="tra", estado_para="abe")
    a = os_("18480", wid=901, status="Concluída", fim="2026-12-05T11:00")

    casos, _ = _montar([movido], [a, os_("18481", criada="2026-12-05T09:30")], filhas)
    c = casos[1]
    assert c.estado == "abe" and c.atual.mudou_em == _brt(5, 10)

    # as duas concluídas AGORA na cópia: a das 11:00 ainda não vê a das 12:00 (vale o passo, não o status de hoje)
    b = os_("18481", criada="2026-12-05T09:30", status="Concluída", fim="2026-12-05T12:00")
    casos, _ = _montar([movido], [a, b], filhas)
    assert casos[1].estado == "con" and casos[1].atual.mudou_em == _brt(5, 12)


def test_movido_com_estado_de_velho_vale_porque_a_mao_vale_sempre():
    """I2/R27 (revisão final, 04/12/2026; spec 4.2: "À mão vale sempre"): o `movido` vale sempre que o estado da dobra e
    o `para` estão os dois entre Aberto, Em tratamento e Em conferência. Quem barra a página velha é a ação, na escrita
    (o 409 sobre o livro relido dentro da trava); na dobra, o `estado_de` diferente só pode ser um fato do Fracttal que
    chegou à cópia depois do clique, e ele não desfaz o que a pessoa fez."""
    casos, contas = _montar([ev("diagnostico", "2026-12-05T10:00", diagnostico_id=3),
                             ev("movido", "2026-12-05T11:00", estado_de="abe", estado_para="con")], [os_("18480")])
    c = casos[1]
    assert c.estado == "con" and contas["ignorados"] == 0 and c.atual.posto_em_conferencia_em == _brt(5, 11)
    assert [p["tipo"] for p in c.atual.passos] == ["os_criada", "diagnostico", "movido"]   # e vai à linha do tempo


def test_filha_que_chega_tarde_nao_desfaz_o_movido():
    """O caso da revisão (I2): o arrastar Aberto → Em conferência das 10:10 foi aceito; a filha criada às 10:00 só
    chega na cópia das filhas na volta das 10:25. A dobra refeita leva o caso a Em tratamento às 10:00 e o `movido` das
    10:10 (de Aberto) ainda vale: o caso segue Em conferência, sem nada ignorado."""
    movido = ev("movido", "2026-12-05T10:10", estado_de="abe", estado_para="con")
    pai = os_("18480", wid=901, criada="2026-12-05T09:00")
    c, contas = _montar([movido], [pai])
    assert c[1].estado == "con" and contas["ignorados"] == 0
    c, contas = _montar([movido], [pai], {"901": [os_("18490", criada="2026-12-05T10:00")]})
    assert c[1].estado == "con" and c[1].atual.mudou_em == _brt(5, 10, 10) and contas["ignorados"] == 0
    assert c[1].atual.filhas == {"18480": ["18490"]}


def test_movido_fora_dos_tres_do_meio_segue_ignorado():
    """O caso resolvido não volta pelo `movido` de uma página velha: fora de Aberto, Em tratamento e Em conferência ele
    não vale (o resolvido volta pelo Reabrir), soma `ignorados` e só vai à linha do tempo."""
    casos, contas = _montar([ev("resolvido", "2026-12-05T10:00"),
                             ev("movido", "2026-12-05T11:00", estado_de="abe", estado_para="tra")], [os_("18480")])
    assert casos[1].estado == "res" and contas["ignorados"] == 1
    casos, contas = _montar([ev("movido", "2026-12-05T11:00", estado_de="abe", estado_para="res")], [os_("18480")])
    assert casos[1].estado == "abe" and contas["ignorados"] == 1


def test_confirmado_ligando_que_chega_depois_da_os_nova_poe_a_os_no_caso():
    """I2/R27: o Confirmar ligando a 18700 (09:30) foi aceito com o caso em Sugerido; a OS de ETM nova das 09:00 só chega
    na cópia depois, e a dobra refeita já acha o caso em Aberto. O `confirmado` com o modo "ligar" acrescenta a OS como
    pai, como um `os_ligada` (antes ela sumia do ciclo); sem o modo "ligar", segue ignorado."""
    ligada = {"18700": os_("18700", criada="2026-12-03T10:00", titulo="Corretiva · inversor")}
    eventos = [ev("apontado", "2026-12-05T08:00"),
               ev("confirmado", "2026-12-05T09:30", modo="ligar", os_folio=18700)]
    c, contas = _montar(eventos, [os_("18480", criada="2026-12-05T09:00")], ligadas=ligada)
    assert c[1].estado == "abe" and c[1].atual.pais == ["18480", "18700"] and contas["ignorados"] == 0
    # a OS nova cancelada às 09:10 e a ligada já concluída: a entrada da ligada torna "todas as pai concluídas" verdade
    # (a regra do `os_ligada`), Em conferência na hora do Confirmar
    ligada_fim = {"18700": os_("18700", criada="2026-12-03T10:00", status="Concluída", fim="2026-12-04T10:00")}
    nova_cancelada = os_("18480", criada="2026-12-05T09:00", status="Cancelada", fim="2026-12-05",
                         atividade="2026-12-05T09:10")
    c, _ = _montar(eventos, [nova_cancelada], ligadas=ligada_fim)
    assert c[1].estado == "con" and c[1].atual.mudou_em == _brt(5, 9, 30)
    # ligar a OS que já é pai do ciclo não acrescenta nada: ignorado
    mesma = [ev("apontado", "2026-12-05T08:00"), ev("confirmado", "2026-12-05T09:30", modo="ligar", os_folio=18480)]
    c, contas = _montar(mesma, [os_("18480", criada="2026-12-05T09:00")])
    assert c[1].atual.pais == ["18480"] and contas["ignorados"] == 1
    sem = [ev("apontado", "2026-12-05T08:00"), ev("confirmado", "2026-12-05T09:30", modo="sem")]
    c, contas = _montar(sem, [os_("18480", criada="2026-12-05T09:00")])
    assert c[1].estado == "abe" and contas["ignorados"] == 1


def test_movido_para_conferencia_marca_a_hora_e_tirar_limpa():
    casos, _ = _montar([ev("movido", "2026-12-05T10:00", estado_de="abe", estado_para="con")], [os_("18480")])
    assert casos[1].estado == "con" and casos[1].atual.posto_em_conferencia_em == _brt(5, 10)
    casos, _ = _montar([ev("movido", "2026-12-05T10:00", estado_de="abe", estado_para="con"),
                        ev("movido", "2026-12-05T11:00", estado_de="con", estado_para="tra")], [os_("18480")])
    assert casos[1].estado == "tra" and casos[1].atual.posto_em_conferencia_em is None


def test_evento_repetido_nao_muda_nada():
    ligada = {"18700": os_("18700", criada="2026-12-03T10:00", titulo="Corretiva · inversor")}

    def retrato(dobrar: bool):
        eventos = [ev("apontado", "2026-12-05T08:00"), ev("confirmado", "2026-12-05T08:30"),
                   ev("os_ligada", "2026-12-05T08:40", os_folio=18700), ev("resolvido", "2026-12-05T09:00"),
                   ev("reaberto", "2026-12-05T09:30")]
        if dobrar:
            eventos += [ev("apontado", "2026-12-05T08:05"), ev("confirmado", "2026-12-05T08:31"),
                        ev("os_ligada", "2026-12-05T08:41", os_folio="18700.0"), ev("reaberto", "2026-12-05T09:31")]
        eventos.sort(key=lambda e: e["registrado_em"])
        casos, contas = _montar(eventos, ligadas=ligada)
        c = casos[1]
        return [(x.n, x.estado, x.pais, x.origem) for x in c.ciclos], c.voltou, contas["ignorados"]

    uma, duas = retrato(False), retrato(True)
    assert uma[:2] == duas[:2] == ([(1, "res", ["18700"], "pessoa"), (2, "abe", [], "pessoa")], 1)
    assert uma[2] == 0 and duas[2] == 4      # o 2º apontado, o 2º confirmado, o 2º os_ligada e o 2º reaberto


def test_os_ligada_repetida_nao_desfaz_o_movido():
    """O 2º `os_ligada` da mesma OS não acrescenta nada e por isso não é evento: não pode rodar de novo a regra da
    conclusão e tirar de Aberto o caso que alguém moveu à mão (spec 4.2: fica lá até o próximo evento)."""
    ligada = {"18700": os_("18700", criada="2026-12-05T07:00", status="Concluída", fim="2026-12-05T11:00")}
    eventos = [ev("apontado", "2026-12-05T08:00"), ev("confirmado", "2026-12-05T09:00"),
               ev("os_ligada", "2026-12-05T09:10", os_folio=18700),
               ev("movido", "2026-12-05T12:00", estado_de="con", estado_para="abe")]
    c, contas = _montar(eventos, ligadas=ligada)
    assert c[1].estado == "abe" and c[1].atual.mudou_em == _brt(5, 12) and contas["ignorados"] == 0
    c, contas = _montar([*eventos, ev("os_ligada", "2026-12-05T12:05", os_folio=18700)], ligadas=ligada)
    assert c[1].estado == "abe" and c[1].atual.mudou_em == _brt(5, 12) and contas["ignorados"] == 1


def test_os_desligada_sai_e_pode_concluir():
    a = os_("18480", status="Concluída", fim="2026-12-05T11:00")
    casos, _ = _montar([ev("os_desligada", "2026-12-05T12:00", os_folio=18481)],
                       [a, os_("18481", criada="2026-12-05T09:30")])
    c = casos[1]
    assert c.estado == "con" and c.atual.pais == ["18480"] and c.atual.mudou_em == _brt(5, 12)


def test_os_sem_ligacao_conta_e_nao_vira_caso():
    casos, contas = _montar([], [os_("18499", usina="Cliente X - Usina Gama - SP")])
    assert contas["sem_ligacao"] == 1 and set(casos) == {9}


def test_virada_em_resolvido_com_data_da_conclusao():
    mig = ev("migracao", "2026-12-04T03:00:01Z", estado_para="res", data_id_conclusao="20261115.0")
    casos, _ = _montar([mig])
    c = casos[1]
    assert c.estado == "res" and c.atual.origem == "migracao" and c.atual.resolvido_por == "migracao"
    assert c.atual.resolvido_em == datetime(2026, 11, 15, tzinfo=BRT) and c.atual.pais == []
    assert c.atual.aberto_em == datetime(2026, 12, 4, 3, 0, 1, tzinfo=timezone.utc)      # sem OS: o registrado_em


def test_virada_com_os_ligadas_da_migracao():
    oss = [os_("18300", criada="2026-11-10T08:00"), os_("18310", criada="2026-11-02T08:00")]
    eventos = [ev("migracao", "2026-12-04T03:00:01Z", estado_para="abe"),
               ev("os_ligada", "2026-12-04T03:00:01Z", origem="migracao", os_folio=18300),
               ev("os_ligada", "2026-12-04T03:00:01Z", origem="migracao", os_folio=18310)]
    casos, _ = _montar(eventos, oss)
    c = casos[1]
    assert c.estado == "abe" and c.atual.origem == "migracao" and c.atual.pais == ["18300", "18310"]
    assert c.atual.aberto_em == datetime(2026, 11, 2, 8, 0, tzinfo=BRT)
    assert [p["tipo"] for p in c.antes] == ["os_criada", "os_criada"]

    # as OS da virada concluem depois dela: o caso vai a Em conferência na conclusão da última
    oss = [os_("18300", criada="2026-11-10T08:00", status="Concluída", fim="2026-12-05T10:00"),
           os_("18310", criada="2026-11-02T08:00", status="Concluída", fim="2026-12-06T10:00")]
    c = _montar(eventos, oss)[0][1]
    assert c.estado == "con" and c.atual.mudou_em == _brt(6, 10)


def test_virada_em_aberto_com_concluida_a_conferir_nao_depende_da_ordem():
    """R15 (03/12/2026): o Aberto da virada leva também a OS concluída que espera a Performance, para o "Finalizado pela
    Performance" da resolução chegar nela (spec 6.1). O `migracao` decide o estado no instante da virada: a regra da
    conclusão não roda nos `os_ligada` dele, senão a concluída gravada primeiro levaria o caso a Em conferência."""
    aberta = os_("18428", criada="2026-11-10T08:00")
    concluida = os_("18300", criada="2026-11-02T08:00", status="Concluída", fim="2026-11-20")

    def eventos(ordem):
        return [ev("migracao", "2026-12-04T03:00:01Z", estado_para="abe"),
                *(ev("os_ligada", "2026-12-04T03:00:01Z", origem="migracao", os_folio=f) for f in ordem)]
    for ordem in ([18428, 18300], [18300, 18428]):
        casos, contas = _montar(eventos(ordem), [aberta, concluida])
        c = casos[1]
        assert (c.estado, c.atual.pais, contas["ignorados"]) == ("abe", [str(f) for f in ordem], 0), ordem
    # a aberta conclui depois da virada: todas as pai concluídas, Em conferência, com as duas no ciclo
    concluiu = os_("18428", criada="2026-11-10T08:00", status="Concluída", fim="2026-12-05",
                   atividade="2026-12-05T10:00")
    c = _montar(eventos([18428, 18300]), [concluiu, concluida])[0][1]
    assert (c.estado, c.atual.pais, c.atual.mudou_em) == ("con", ["18428", "18300"], _brt(5, 10))


def test_virada_em_tratamento_traz_as_filhas_de_antes():
    filhas = {"930": [os_("18320", criada="2026-11-20T08:00")]}
    eventos = [ev("migracao", "2026-12-04T03:00:01Z", estado_para="tra"),
               ev("os_ligada", "2026-12-04T03:00:01Z", origem="migracao", os_folio=18300)]
    c = _montar(eventos, [os_("18300", wid=930, criada="2026-11-10T08:00")], filhas)[0][1]
    assert c.estado == "tra" and c.atual.filhas == {"18300": ["18320"]}
    assert [p["tipo"] for p in c.antes] == ["os_criada", "filha_criada"]


def test_empate_de_horario_fracttal_primeiro():
    a = os_("18480", status="Concluída", fim="2026-12-05T11:00")
    casos, contas = _montar([ev("movido", "2026-12-05T11:00", estado_de="con", estado_para="tra")], [a])
    assert casos[1].estado == "tra" and contas["ignorados"] == 0


def test_os_ligada_que_nao_e_de_etm_nao_abre_caso():
    """A OS ligada à mão que não está na cópia de ETM (o corretivo do inversor) só traz a conclusão: nunca abre caso."""
    ligada = {"18700": os_("18700", criada="2026-12-05T07:00", status="Concluída", fim="2026-12-05T08:00")}
    assert [p["tipo"] for p in C.passos([], [], {}, ligada)] == ["os_concluida"]
    casos, contas = _montar([], ligadas=ligada)
    assert set(casos) == {9} and contas["sem_ligacao"] == 0


def test_ligar_os_ja_concluida_poe_em_conferencia():
    """Ligar uma OS que já concluiu é o evento que torna "todas as pai concluídas" verdade (spec 4.2: o automático vale
    no evento)."""
    ligada = {"18700": os_("18700", criada="2026-12-05T07:00", status="Concluída", fim="2026-12-05T08:00")}
    casos, _ = _montar([ev("apontado", "2026-12-05T09:00"),
                        ev("confirmado", "2026-12-05T10:00", modo="ligar", os_folio=18700),
                        ev("os_ligada", "2026-12-05T10:00", os_folio=18700)], ligadas=ligada)
    c = casos[1]
    assert c.estado == "con" and c.atual.pais == ["18700"] and c.atual.mudou_em == _brt(5, 10)
    casos, _ = _montar([ev("os_ligada", "2026-12-05T10:00", os_folio=18700)], [os_("18480")], ligadas=ligada)
    assert casos[1].estado == "abe" and casos[1].atual.pais == ["18480", "18700"]       # a 18480 segue aberta


def test_os_de_etm_que_e_filha_nao_vira_pai():
    """O "Criar OS filha" feito na própria ETM cai também na cópia de ETM: é filha, não problema novo. Não entra como pai,
    não segura a conclusão e não conta como "sem ligação" (o grupo dela no Fracttal pode ser outro)."""
    filha = os_("18481", criada="2026-12-05T10:00")             # na mesma usina: ligaria
    pai = os_("18480", wid=901, status="Concluída", fim="2026-12-05T12:00")
    casos, contas = _montar([], [pai, filha], {"901": [filha]})
    c = casos[1]
    assert c.atual.pais == ["18480"] and c.atual.filhas == {"18480": ["18481"]}
    assert c.estado == "con" and c.atual.mudou_em == _brt(5, 12)        # a 18481 aberta não segura a conclusão
    assert [p["tipo"] for p in C.passos([], [pai, filha], {"901": [filha]}, {}) if p["os"] == "18481"] == ["filha_criada"]
    fora = os_("18481", criada="2026-12-05T10:00", usina="Cliente X - Usina Gama - SP")
    assert _montar([], [pai, fora], {"901": [fora]})[1]["sem_ligacao"] == 0


def test_etm_escolhida_entra_sem_repetir():
    casos, _ = _montar([ev("etm_escolhida", "2026-12-05T10:00", etm_codigo="ETM 01"),
                        ev("etm_escolhida", "2026-12-05T10:05", etm_codigo="ETM 01"),
                        ev("etm_escolhida", "2026-12-05T10:10", etm_codigo="ETM 02")], [os_("18480")])
    assert casos[1].atual.etms == ["ETM 01", "ETM 02"]


def test_fim_so_com_o_dia_usa_a_hora_da_atividade():
    """O `fim_iso` do `_cartao` é só o dia de Brasília: tomado como 00:00, a conclusão das 15:30 passaria na frente do
    que as pessoas fizeram de manhã (o `movido` das 14:00 seria recusado e o caso iria a Em conferência às 09:00)."""
    real = os_("18480", criada="2026-12-05T12:00:00+00:00", status="Concluída", fim="2026-12-05",
               atividade="2026-12-05T18:30:00+00:00")
    casos, contas = _montar([ev("diagnostico", "2026-12-05T10:00", diagnostico_id=3),
                             ev("movido", "2026-12-05T14:00", estado_de="tra", estado_para="abe")], [real])
    c = casos[1]
    assert c.estado == "con" and c.atual.mudou_em == _brt(5, 15, 30) and contas["ignorados"] == 0


def test_conclusao_nunca_vem_antes_da_criacao():
    """Sem a atividade, o dia da conclusão (00:00) cairia antes da criação no mesmo dia, e o caso ficaria em Aberto."""
    real = os_("18480", criada="2026-12-05T12:00:00+00:00", status="Concluída", fim="2026-12-05")
    c = _montar([], [real])[0][1]
    assert c.estado == "con" and c.atual.mudou_em == _brt(5, 9)


def test_passos_na_ordem_do_relogio_com_fuso():
    """O livro é UTC e a cópia do Fracttal é Brasília: 11:30Z (08:30 em Brasília) vem antes da OS das 09:00."""
    p = C.passos([ev("comentario", "2026-12-05T11:30:00Z")], [os_("18480")], {}, {})
    assert [x["tipo"] for x in p] == ["comentario", "os_criada"]
    assert {"quando", "ordem", "tipo", "os", "linha"} <= set(p[0])
    assert p[1]["quando"] == _brt(5, 9) and p[1]["os"] == "18480"


def test_casos_nao_carrega_o_livro():
    """O `casos` é puro (só `datetime`, `dataclasses` e o `fluxo`): importá-lo não traz o livro, o banco nem o Cofre. O
    pacote `nexus` já traz o Flask, então a prova é pelos módulos que só o `livro` carregaria."""
    pesados = ("nexus.performance.etm.livro", "nexus.dados.livros", "nexus.engenharia.acompanhamento")
    r = subprocess.run([sys.executable, "-c", f"import sys, nexus.performance.etm.casos; "
                        f"print([m for m in {pesados!r} if m in sys.modules])"],
                       capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1], timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "[]"
