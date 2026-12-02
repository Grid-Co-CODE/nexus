"""O supervisor das telas do PCM é o Responsável O&M do cadastro do Nexus (02/12/2026).

O caso: o PCM pediu "ajustar a base dos responsáveis para a nova listagem de supervisores de campo, ainda está a relação
antiga de supervisores", no Quadro da semana, nos Relatórios e nas Tarefas e OS. O Levi: "A gente já tem essa lista na base
do Nexus [...] É só ficar lendo a lista correta." A coluna "Responsável" das programações sai do motor, que desde 09/10/2026
lia o Gestor de Contrato da AUXILIAR (o Responsável O&M tinha virado a região da vaga); o cadastro voltou a ter a pessoa em
cada usina (8 supervisores em 02/12, nenhuma vaga) e, em 39 usinas, ela não é o gestor. Agora o Nexus troca o responsável de
cada linha, na hora de ler, pelo Responsável O&M da usina no cadastro, como já fazia com o nome do cliente
(`nexus/pcm/clientes.py`). Nomes fictícios."""
from nexus.pcm import supervisores as R


class _Base:
    de_para = [{"usina_id": "1", "sistema": "Fracttal · Classificação 1", "chave_externa": "Cliente Alfa - Usina Um - SP"},
               {"usina_id": "2", "sistema": "Fracttal · Classificação 1", "chave_externa": "Cliente Alfa - Usina Dois - BA"},
               {"usina_id": "2", "sistema": "Fracttal · Classificação 1", "chave_externa": "Antigo - Usina Dois - BA"},
               {"usina_id": "3", "sistema": "Fracttal · Classificação 1", "chave_externa": "Cliente Beta - Usina Três - PI"},
               {"usina_id": "1", "sistema": "BD_Thopen · aba", "chave_externa": "Usina Um"}]
    nomes = {1: "Supervisora Nova", 2: "Supervisor Novo", 3: R.SEM}

    def responsavel_da_usina(self, uid):
        return self.nomes.get(uid, R.SEM)


def test_o_mapa_e_o_responsavel_om_pelo_nome_do_fracttal():
    m = R.montar(_Base())
    assert m[R.norm("Cliente Alfa - Usina Um - SP")] == "Supervisora Nova"
    assert m[R.norm("Antigo - Usina Dois - BA")] == "Supervisor Novo"           # as duas grafias do Fracttal
    assert R.norm("Cliente Beta - Usina Três - PI") not in m                    # sem responsável: fica o que veio
    assert R.norm("Usina Um") not in m                                          # só o de-para do Fracttal


def test_aplicar_troca_so_a_linha_da_usina_conhecida():
    m = R.montar(_Base())
    sem = {"rows": [{"usina": "Cliente Alfa - Usina Um - SP", "responsavel": "Gestor Antigo"},
                    {"usina": "cliente alfa - usina dois - ba ", "responsavel": "Gestor Antigo"},
                    {"usina": "Cliente Beta - Usina Três - PI", "responsavel": "Gestor Antigo"},
                    {"usina": "Desconhecida - X - SP", "responsavel": ""}],
           "pendentes": [{"usina": "Cliente Alfa - Usina Um - SP", "motivo": "sem folga"}]}
    assert R.aplicar(sem, m) == 2
    assert [r["responsavel"] for r in sem["rows"]] == ["Supervisora Nova", "Supervisor Novo", "Gestor Antigo", ""]
    assert "responsavel" not in sem["pendentes"][0]                             # a pendência não ganha o campo
    assert R.aplicar(sem, m) == 0                                               # idempotente
    assert R.aplicar(sem, {}) == 0


def test_a_fonte_aplica_os_dois_mapas(monkeypatch):
    """O `fonte` (o banco_dados.json do App, que alimenta o Quadro, as Tarefas e os Relatórios) troca o cliente e o
    responsável juntos, e de novo só quando um dos dois mapas muda."""
    from nexus.pcm import clientes, fonte
    m_r = R.montar(_Base())
    monkeypatch.setattr(R, "mapa", lambda: m_r)
    dados = {"semanas": [{"rows": [{"usina": "Cliente Alfa - Usina Um - SP", "responsavel": "Gestor Antigo",
                                    "cliente": "Cliente Alfa"}]}]}
    entrada = fonte._com_nomes_do_nexus("teste", (0.0, dados, None, None, None), {})
    assert dados["semanas"][0]["rows"][0]["responsavel"] == "Supervisora Nova"
    assert entrada[4] == fonte._versao_dos_nomes({})
    assert clientes.versao({}) == 0
