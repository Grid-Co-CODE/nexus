"""Início › Usinas: a equipe como na intranet, a fonte da tabela e a busca nos acessos (21/12/2026).

Levi, com o cartão de equipe da intranet: "Queria uma visão parecida com essa, mostrando se o cara foi desligado ou não.
O cara que tá ligado àquela usina". O Nexus escondia o desligado (a regra do `_time`): quem seguia na equipe depois de
sair sumia sem aviso (medido em 21/12: 1 desligado em equipe, 2 usinas). Depois: "aumenta um pouquinho mais a fonte [...]
pode reduzir [...] a parte do fractal. Megawatt pico, inversores e cliente pode deixar no tamanho pequeno mesmo e equipe";
e, nos acessos, "ao passar o mouse em cima, destacasse a linha [...] e que tenha na mesma linha do título [...] uma barra
para pesquisar".

O que estes testes seguram: a equipe traz todas as pessoas de campo, o desligado marcado e por último, os dois celulares
formatados, a base (a da usina; sem ela, a da região) e o desligado entre o gestor e o supervisor; a ficha desenha o
cartão (Ver a equipe, Mesma equipe, o selo sem corporativo); a fonte da tabela; o destaque de linha e a busca dos acessos
fora do summary, sem senha nem nota no texto buscado. Nomes e telefones inventados."""
import json
from pathlib import Path

from test_campo_visao import CHAVE_CADASTRO, _aba, banco  # noqa: F401  (fixture)
from test_inicio_usinas_14_12 import _cliente, _dados_da_pagina, URL, dados  # noqa: F401  (fixture)

from nexus.cadastro.cifra import Cofre
from nexus.campo import visao
from nexus.inicio import usinas as U

STATIC = Path(__file__).resolve().parents[1] / "nexus" / "static"


def _pessoas(gestor_desligado=False):
    """A SP Norte 01 (equipe 10) com três pessoas de campo, uma delas desligada; o gestor 90 e a supervisora 92."""
    cofre = Cofre(CHAVE_CADASTRO)

    def p(pid, vinculo, cargo, equipe, status, nome, **tel):
        s = dict({"nome": nome, "nome_padrao": nome}, **tel)
        return {"pessoa_id": pid, "vinculo": vinculo, "cargo": cargo, "equipe_id": equipe, "status": status,
                "supervisor_id": None, "excluido": "não",
                "sensivel_cifrado": cofre.cifrar(json.dumps(s), f"banco/pessoas/{pid}")}
    return [p(1, "Colaborador de campo", "Técnico O&M", 10, "Ativo", "Bruno Teste", telefone_pessoal="11987654321"),
            p(2, "Colaborador de campo", "Eletricista O&M", 10, None, "Ana Teste",
              telefone_corporativo="11912345678", telefone_pessoal="1133334444"),
            p(3, "Colaborador de campo", "Técnico O&M", 10, "Desligado", "Caio Teste", telefone_pessoal="+55 11 9999-0000"),
            p(4, "Colaborador de campo", "Técnico O&M", 20, "Ativo", "Davi Teste", telefone_pessoal="ramal 204"),
            p(90, "Supervisor", None, None, "Desligado" if gestor_desligado else None, "Beltrano Supervisor"),
            p(91, "Supervisor", None, None, None, "Ciclano Chefe"),
            p(92, "Supervisor de Campo", None, None, "Ativo", "Supervisora Campo")]


def _usinas(app, banco, **kw):
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas(**kw))
    visao.limpar()
    U._C.atualizar(app)
    html = _cliente(app).get(URL).get_data(as_text=True)
    return {u["n"]: u for u in _dados_da_pagina(html)["usinas"]}, html


# ── Task 1: os dados da equipe ──────────────────────────────────────────────────────────────────────────────────────
def test_a_equipe_traz_o_desligado_por_ultimo_e_os_celulares(app, banco, dados):
    por, _html = _usinas(app, banco)
    alt = por["Altair"]
    assert [(t["n"], t["c"], t["d"]) for t in alt["tn"]] == [
        ("Ana Teste", "Eletricista O&M", False), ("Bruno Teste", "Técnico O&M", False), ("Caio Teste", "Técnico O&M", True)]
    ana, bruno, caio = alt["tn"]
    assert (ana["tc"], ana["tp"]) == ("(11) 91234-5678", "(11) 3333-4444")
    assert (bruno["tc"], bruno["tp"]) == ("", "(11) 98765-4321")
    assert caio["tp"] == "(11) 9999-0000"                     # com o 55 e a pontuação: formatado pelos dígitos
    assert por["Coração 1"]["tn"][0]["tp"] == "ramal 204"     # o que não é número de telefone: como veio
    assert (alt["ei"], alt["eb"], alt["gd"], alt["rd"]) == (10, "São José do Rio Preto/SP", False, False)
    assert por["Coração 1"]["ei"] == 20 and por["Coração 1"]["eb"] == "Maringá/PR"


def test_a_base_da_usina_vale_antes_da_base_da_regiao(app, banco, dados):
    from test_campo_visao import USINAS
    _aba(banco, "cadastro_nexus", "usinas", [dict(u, base_equipe="Ribeirão Preto/SP") if u["usina_id"] == 1 else u
                                             for u in USINAS])
    por, _html = _usinas(app, banco)
    assert por["Altair"]["eb"] == "Ribeirão Preto/SP" and por["Brodowski 1"]["eb"] == "São José do Rio Preto/SP"


def test_o_gestor_desligado_vem_marcado(app, banco, dados):
    por, _html = _usinas(app, banco, gestor_desligado=True)
    assert por["Altair"]["gd"] is True and por["Coração 1"]["gd"] is False


def test_sem_a_chave_do_cadastro_o_nome_e_o_papel_e_nao_ha_celular(app, banco, dados):
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas())
    app.config["NEXUS_CHAVE_CADASTRO"] = None
    visao.limpar()
    U._C.atualizar(app)
    alt = {u["n"]: u for u in _dados_da_pagina(_cliente(app).get(URL).get_data(as_text=True))["usinas"]}["Altair"]
    assert [(t["n"], t["tc"], t["tp"]) for t in alt["tn"][:2]] == [("Técnico 1", "", ""), ("Técnico 2", "", "")]
    assert alt["tn"][-1]["d"] is True
