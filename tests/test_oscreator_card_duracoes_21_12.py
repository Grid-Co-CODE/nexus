"""As duas durações do card da OS (Levi, 21/12/2026, no card do OS Creator: "eu queria 2 tipos de duração"; "Duração da
ocorrência e duração da atividade"; "um pouco a fonte desse data de criação. Pode deixar do mesmo tamanho ali do card da
esquerda"). A ocorrência vai da data do evento à data fim (a "Duração total" de antes); a atividade, do primeiro início ao
último fim do registro de execução das tarefas (o cronômetro do App, o Fazer OS do card). O card da direita virou linhas
como o da esquerda: as duas durações, a data de criação e a etiqueta. O Fracttal é de mentira (o dos testes do card);
nomes, códigos e usinas inventados."""
import re

from test_oscreator_card_tarefas import WID, Fracttal, _card, _item, _tarefa, api  # noqa: F401

from os_web import os_acoes_web as regra


def _t(inicio=None, fim=None):
    return {"id": 1, "titulo": "Tarefa", "inicio": inicio, "fim": fim}


def test_a_atividade_vai_do_primeiro_inicio_ao_ultimo_fim_das_tarefas():
    a = regra.duracao_atividade([_t("2026-12-21T13:00:00", "2026-12-21T16:20:00")])
    assert a == {"texto": "3h 20m", "situacao": ""}
    a = regra.duracao_atividade([_t("2026-12-21T14:00:00", "2026-12-21T15:00:00"),
                                 _t("2026-12-21T13:00:00.000Z", "2026-12-22T09:30:00")])
    assert a["texto"] == "20h 30m"


def test_a_atividade_sem_o_fim_de_todas_as_tarefas_diz_em_que_pe_esta():
    assert regra.duracao_atividade([_t()]) == {"texto": "", "situacao": "Não iniciada"}
    assert regra.duracao_atividade([_t("2026-12-21T13:00:00")]) == {"texto": "", "situacao": "Em execução"}
    assert regra.duracao_atividade([_t("2026-12-21T13:00:00", "2026-12-21T14:00:00"), _t()])["situacao"] == "Em execução"
    assert regra.duracao_atividade([]) == {"texto": "", "situacao": "Sem tarefas"}
    assert regra.duracao_atividade([_t("2026-12-21T13:00:00", "2026-12-21T12:00:00")])["situacao"] == "Datas sem intervalo válido"


class _ComCriacao(Fracttal):
    def rpc(self, metodo, params, timeout=45):
        if metodo == api.RPC_WO_DETAILS:
            return {"data": [{"id": WID, "labels": [], "created_by": "Pessoa Teste", "creation_date": "2026-12-21T16:37:00"}]}
        return super().rpc(metodo, params, timeout)


def _linhas_da_direita(html):
    caixa = html[html.index('class="det-card det-rows det-tempos"'):]
    caixa = caixa[:caixa.index('<div class="det-sec">TÍTULO</div>')]
    return [re.sub(r"<[^>]+>|\s+", " ", linha[linha.index(">") + 1:]).strip()
            for linha in caixa.split('<div class="det-row')[1:]]


def test_o_card_mostra_as_duas_duracoes_em_linhas_como_o_da_esquerda(monkeypatch):
    t = _tarefa(1, inicio="2026-12-21T13:00:00", fim="2026-12-21T16:20:00")
    t["event_date"], t["final_date"] = "2026-12-20T10:00:00", "2026-12-21T16:20:00"
    monkeypatch.setattr(api, "_rpc_call", _ComCriacao([t], [_item(1, 1)]).rpc)
    html = _card()
    assert "DURAÇÃO TOTAL" not in html and "det-dur-v" not in html          # o número grande saiu
    linhas = _linhas_da_direita(html)
    assert len(linhas) == 4
    assert linhas[0].startswith("Duração da ocorrência") and linhas[0].endswith("1d 6h 20m")
    assert linhas[1].startswith("Duração da atividade") and linhas[1].endswith("3h 20m")
    assert linhas[2].startswith("Data de criação") and linhas[2].endswith("21/12/2026 13:37")   # 16:37 UTC
    assert linhas[3].startswith("Etiqueta")
    caixa = html[html.index('class="det-card det-rows det-tempos"'):]
    assert 'title="Da data do evento até a data fim"' in caixa and "data-criada" in caixa


def test_sem_o_fim_as_duracoes_dizem_por_que(monkeypatch):
    t = _tarefa(1, inicio="2026-12-21T13:00:00")
    t["event_date"] = "2026-12-20T10:00:00"
    monkeypatch.setattr(api, "_rpc_call", _ComCriacao([t], [_item(1, 1)]).rpc)
    linhas = _linhas_da_direita(_card())
    assert linhas[0].endswith("Sem data fim") and linhas[1].endswith("Em execução")
