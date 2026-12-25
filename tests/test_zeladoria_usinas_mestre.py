"""O ID do Registro mestre na usina das tabelas da Zeladoria (24/12/2026, `nexus/zeladoria/usinas_mestre.py`). Estado
montado à mão, com o gravador de verdade; nomes fictícios."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.dados import conferencia
from nexus.zeladoria import gravacao, usinas_mestre
from nexus.torres import zeladoria as Z
from nexus.zeladoria import tabelas as T

CLIENTES = [{"cliente_id": 1, "nome": "Sol Norte"}, {"cliente_id": 2, "nome": "VentoSul"}]


def _cad(uid, nome, cliente=1, codigo=None, cidade="Pinhal", uf="SP", mwp=3.0, excluido="não"):
    return {"usina_id": uid, "nome": nome, "cliente_id": cliente, "codigo": codigo, "cidade": cidade, "uf": uf,
            "potencia_contratual": mwp, "excluido": excluido}


CADASTRO = [_cad(10, "Quimera 1", codigo="SOL-QUI100"), _cad(11, "Quimera 2", codigo="SOL-QUI200"),
            _cad(12, "Jatobá 1 e 2", cidade="Jatobá"), _cad(13, "Aroeira", cliente=2, codigo="VEN-ARO100", cidade="Aroeira"),
            _cad(14, "Cedro", cidade="Cedro"), _cad(15, "Cedro", cliente=2, cidade="Cedro")]


def _u(uid, usina, cliente="Sol Norte", codigo=None, cidade="Pinhal", uf="SP", mwp=3.0, **k):
    return {"id": uid, "usina": usina, "cliente": cliente, "codigo": codigo, "cidade": cidade, "uf": uf,
            "capacidade_mwp": mwp, "excluido": False, **k}


BASE = {"id": "text", "usina_id": "text", "usina": "text", "ufv": "text"}
TIPOS = {"usinas": {"id": "text", "usina": "text", "cliente": "text", "codigo": "text", "cidade": "text", "uf": "text",
                    "capacidade_mwp": "numeric", "excluido": "boolean"},
         **{a: dict(BASE) for a in usinas_mestre.LIGACOES},
         "cronograma_alteracoes": {"id": "text", "usina_id": "text"},
         "log": {"id": "bigint", "em": "date", "quem": "text", "acao": "text", "alvo": "text", "obs": "text"}}
for _a, _cols in T.COLUNAS_NOVAS.items():
    if _a in TIPOS:
        TIPOS[_a].update({c: t for c, t in _cols if c in (T.COLUNA_USINA_MESTRE, T.COLUNA_CLIENTE_ANTERIOR, T.COLUNA_NOME_ANTERIOR)})


def _gravador(tmp_path, **abas):
    g = gravacao.Gravador(base="http://pg.falso", token="t", sessao=None, cofre=Cofre(gerar_chave()),
                          diario=tmp_path / "diario.jsonl")
    g.carregar({"abas": {a: list(abas.get(a) or []) for a in TIPOS}, "tipos": TIPOS, "chaves": {a: "id" for a in TIPOS},
                "versao": 0, "versoes": {}})
    return g


def _ids(g, aba):
    return {l["id"]: l.get("usina_mestre_id") for l in g.estado["abas"][aba]}


def _volta(g, cadastro=CADASTRO):
    return usinas_mestre.sincronizar(g, cadastro, CLIENTES)


@pytest.mark.parametrize("usina, esperado", [
    (_u("A", "Quimera I"), 10),                                          # o motor do cadastro (romano)
    (_u("A", "Jatobá 1 e 2", cidade="Jatobá"), 12),                      # escrito igual, e o motor não casa
    (_u("A", "Aroeira", codigo="ven-aro100", cidade="Aroeira"), 13),     # o código, mesmo com o cliente diferente
    (_u("A", "Aroeira", cidade="Aroeira"), None),                        # nome igual em outro cliente, sem código
    (_u("A", "Aroeira", codigo="ARO100", cidade="Aroeira"), 13),         # o nome e o código sem a sigla do cliente
    (_u("A", "Aroeira Nova", codigo="ARO100", cidade="Aroeira"), None),  # só o código sem a sigla não basta
    (_u("A", "Quimera 1", codigo="SOL-QUI200"), None),                   # o código diz uma, o nome diz outra
    (_u("A", "Ipê Amarelo", cidade="Outra"), None),
])
def test_como_a_usina_casa(usina, esperado):
    r = usinas_mestre.Cadastro(CADASTRO, CLIENTES).casar(usina)
    assert (r[0] if r else None) == esperado


def test_a_excluida_do_cadastro_nao_recebe_ninguem():
    assert usinas_mestre.Cadastro([_cad(10, "Quimera 1", excluido="sim")], CLIENTES).casar(_u("A", "Quimera 1")) is None


def test_a_volta_grava_o_id_na_usina_e_nas_tabelas_sem_mexer_no_codigo_antigo(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1"), _u("USN-2", "Quimera 2")],
                  ordens_servico=[{"id": "o1", "usina_id": "USN-2"}, {"id": "o2", "usina_id": None}],
                  cotacoes=[{"id": "c1", "usina": "QUIMERA 1 - SOL NORTE"}, {"id": "c2", "usina": "Quimera 2"},
                            {"id": "c3", "usina": "Outra - Sol Norte"}],
                  financeiro_parcelas=[{"id": "p1", "ufv": "Sol Norte - Quimera 1"}, {"id": "p2", "ufv": "Quimera 1 + Quimera 2"},
                                       {"id": "p3", "ufv": None}],
                  criticidade_rondas=[{"id": "k1", "usina_id": None, "usina": "Sol Norte - Quimera 2 - SP"}],
                  cronograma_alteracoes=[{"id": "h1", "usina_id": "USN-1"}])
    r = _volta(g)
    assert _ids(g, "usinas") == {"USN-1": 10, "USN-2": 11}
    assert _ids(g, "ordens_servico") == {"o1": 11, "o2": None}
    assert _ids(g, "cotacoes") == {"c1": 10, "c2": 11, "c3": None}
    assert _ids(g, "financeiro_parcelas") == {"p1": 10, "p2": None, "p3": None}
    assert _ids(g, "criticidade_rondas") == {"k1": 11}
    assert g.estado["abas"]["ordens_servico"][0]["usina_id"] == "USN-2"
    assert "usina_mestre_id" not in g.estado["abas"]["cronograma_alteracoes"][0]      # o histórico não se reescreve
    assert r["linhas"] == 7 and (r["usinas"], r["ligadas"], r["sem_par"], r["repetidas"]) == (2, 2, [], [])


def test_a_segunda_volta_nao_grava_nada(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1")], cotacoes=[{"id": "c1", "usina": "Quimera 1"}])
    _volta(g)
    assert g.estado["versao"] == 1
    assert _volta(g)["linhas"] == 0 and g.estado["versao"] == 1


def test_o_nome_de_duas_usinas_so_liga_com_o_cliente(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Cedro", cidade="Cedro"), _u("USN-2", "Cedro", "VentoSul", cidade="Cedro")],
                  periodos=[{"id": "p1", "usina": "Cedro"}, {"id": "p2", "usina": "CEDRO - VENTOSUL"}])
    _volta(g)
    assert _ids(g, "periodos") == {"p1": None, "p2": 15}


def test_a_usina_que_mudou_de_cliente_segue_o_registro_mestre_e_nao_solta_o_texto_antigo(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Aroeira", codigo="VEN-ARO100", cidade="Aroeira"), _u("USN-2", "Quimera 1", "SOL NORTE")],
                  cotacoes=[{"id": "c1", "usina": "AROEIRA - SOL NORTE"}, {"id": "c2", "usina": "Aroeira - VentoSul"}],
                  criticidade_rondas=[{"id": "k1", "usina_id": None, "usina": "Sol Norte - Aroeira - SP"}])
    r = _volta(g)
    a, b = g.estado["abas"]["usinas"]
    assert (a["cliente"], a["cliente_anterior"], a["usina_mestre_id"]) == ("VentoSul", "Sol Norte", 13)
    assert b["cliente"] == "SOL NORTE" and not b.get("cliente_anterior")       # a grafia é da volta dos clientes
    assert [x["obs"] for x in g.estado["abas"]["log"]] == ["Aroeira: Sol Norte → VentoSul"] and len(r["clientes"]) == 1
    r = _volta(g)                                                            # a 2ª volta: nada solta, nada se grava
    assert r["linhas"] == 0 and not r["clientes"] and g.estado["versao"] == 1
    assert _ids(g, "cotacoes") == {"c1": 13, "c2": 13} and _ids(g, "criticidade_rondas") == {"k1": 13}
    assert g.estado["abas"]["cotacoes"][0]["usina"] == "AROEIRA - SOL NORTE"  # o texto de quem escreveu não muda


def test_o_app_acha_a_usina_pelo_cliente_de_antes():
    node = shutil.which("node")
    if not node:
        pytest.skip("sem node nesta máquina")
    html = (Path(__file__).resolve().parents[1] / "nexus/torres/zeladoria/clone/radar.html").read_text(encoding="utf-8")
    ini = html.index("var _cacheRender = null;")
    js = html[ini:html.index("\n}\n", html.index("function usinaPorRotulo(", ini)) + 3]
    js = re.sub(r"var CLIENTE_ALIAS = \{[^}]*\}", "var CLIENTE_ALIAS = {}", js) + '''
var US = [{id:"1", usina:"Aroeira 4", cliente:"VentoSul", clienteAnterior:"Sol Norte"}, {id:"2", usina:"Aroeira 3", cliente:"VentoSul", clienteAnterior:"Sol Norte"},
          {id:"3", usina:"Cedro", cliente:"Sol Norte"}, {id:"4", usina:"Cedro", cliente:"VentoSul"}, {id:"5", usina:"Ipê", cliente:"VentoSul", clienteAnterior:"Sol Norte"},
          {id:"6", usina:"Lagoa 1 e 2", cliente:"Sol Norte", nomeAnterior:"Brejo Grande"}];
function usinasAtivas(){ return US; } function usinaById(id){ return US.find(function(u){ return u.id === id; }); }
var i = function(u){ return u ? u.id : null; };
console.log(JSON.stringify([i(usinaPorNome("AROEIRA 4 - SOL NORTE")), i(usinaPorNome("Aroeira 3 - VentoSul")), i(usinaPorNome("CEDRO - SOL NORTE")),
  i(usinaPorNome("Cedro")), i(usinaDaCriticidade({usina:"Sol Norte - Ipê 1- SP"})), i(usinaDaCriticidade({usina:"Sol Norte - Aroeira 4 - SP"})),
  i(usinaDaCriticidade({usina:"Outro - Ipê - SP"})), i(usinaPorNome("Brejo Grande - Sol Norte")),
  i(usinaDaCriticidade({usina:"Sol Norte - Brejo Grande - SP"})), i(usinaPorNome("Lagoa 1 e 2"))]));'''
    r = subprocess.run([node, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    assert json.loads(r.stdout) == ["1", "2", "3", None, "5", "1", None, "6", "6", "6"]


def _com_ficha(tmp_path, usinas, **abas):
    """Um gravador com as colunas da ficha, e o cadastro com o pacote cifrado das usinas e das pessoas."""
    g = _gravador(tmp_path, usinas=usinas, **abas)
    g.estado["tipos"] = {**g.estado["tipos"], "usinas": {
        **g.estado["tipos"]["usinas"], "status": "text", "data_mobilizacao": "date", "numero_modulos": "integer",
        "receita_mensal": "numeric", "maps_link": "text", "contato_tecnico": "text", "responsavel_om": "text",
        "tecnico_om": "text", "responsabilidade_cliente": "boolean"}}
    cifra = lambda aba, i, d: g.cofre.cifrar(json.dumps(d), f"banco/{aba}/{i}")      # noqa: E731
    cadastro = [{**u, "status": "OPERAÇÃO", "potencia_real": 3.0} for u in CADASTRO[:2]]
    cadastro[0].update(data_mobilizacao="2026-09-01", n_modulos=5000.0, responsavel_om_id=7, tecnico_om_id=None,
                       sensivel_cifrado=cifra("usinas", 10, {"receita_mensal": 10.5, "maps": "https://mapa.exemplo.test/a"}))
    pessoas = [{"pessoa_id": 7, "sensivel_cifrado": cifra("pessoas", 7, {"nome": "Fulana Teste de Souza"})}]
    return g, cadastro, pessoas


def test_a_ficha_da_usina_vem_do_registro_mestre(tmp_path):
    g, cadastro, pessoas = _com_ficha(tmp_path, [_u(
        "USN-7", "Quimera 1", status="A MOBILIZAR", responsavel_om="Antigo", tecnico_om="Saiu", contato_tecnico="0",
        responsabilidade_cliente=True), _u("USN-8", "Quimera 2", status="OPERAÇÃO", cidade="Pinhal", numero_modulos=10)])
    r = usinas_mestre.sincronizar(g, cadastro, CLIENTES, pessoas)
    a, b = g.estado["abas"]["usinas"]
    assert (a["status"], a["data_mobilizacao"], a["numero_modulos"], a["receita_mensal"]) == ("OPERAÇÃO", "2026-09-01", 5000, 10.5)
    assert (a["responsavel_om"], a["tecnico_om"], a["contato_tecnico"]) == ("Fulana Souza", None, None)   # sem técnico hoje
    assert a["responsabilidade_cliente"] is True and a["maps_link"].endswith("/a")
    assert b["numero_modulos"] == 10                                          # vazio lá não apaga o dado daqui
    assert r["novas"] == [] and "Fulana" not in str(g.estado["abas"]["log"])   # o registro não leva nome de pessoa
    assert usinas_mestre.sincronizar(g, cadastro, CLIENTES, pessoas)["linhas"] == 0


def test_a_pessoa_que_nao_abre_nao_vira_sem_supervisor(tmp_path):
    g, cadastro, _p = _com_ficha(tmp_path, [_u("USN-7", "Quimera 1", responsavel_om="Fulana Souza")])
    usinas_mestre.sincronizar(g, cadastro, CLIENTES, [{"pessoa_id": 7, "sensivel_cifrado": "estragado"}])
    assert g.estado["abas"]["usinas"][0]["responsavel_om"] == "Fulana Souza"


def test_a_usina_nova_do_registro_mestre_nasce_e_a_que_pode_ser_copia_nao(tmp_path):
    g, cadastro, pessoas = _com_ficha(tmp_path, [_u("USN-7", "Quimera 1"), _u("USN-041", "Velha", excluido=True)],
                                      periodos=[{"id": "p1", "usina": "Quimera 2 - Sol Norte"}])
    r = usinas_mestre.sincronizar(g, cadastro, CLIENTES, pessoas)
    nova = g.estado["abas"]["usinas"][-1]
    assert r["novas"] == [("USN-042", "Quimera 2")] and (nova["cliente"], nova["excluido"], nova["status"]) == ("Sol Norte", False, "OPERAÇÃO")
    assert _ids(g, "periodos") == {"p1": 11} and usinas_mestre.sincronizar(g, cadastro, CLIENTES, pessoas)["linhas"] == 0
    g, cadastro, pessoas = _com_ficha(tmp_path / "b", [_u("USN-7", "Quimera 1"), _u("USN-8", "Quimera 2", "VentoSul", cidade="Outra")])
    assert usinas_mestre.sincronizar(g, cadastro, CLIENTES, pessoas)["novas"] == []


def test_a_usina_que_mudou_de_nome_guarda_o_de_antes(tmp_path):
    g, cadastro, pessoas = _com_ficha(tmp_path, [_u("USN-7", "Brejo", codigo="SOL-QUI100"), _u("USN-8", "Quimera 2")],
                                      cotacoes=[{"id": "c1", "usina": "BREJO - SOL NORTE"}])
    usinas_mestre.sincronizar(g, cadastro, CLIENTES, pessoas)
    a = g.estado["abas"]["usinas"][0]
    assert (a["usina"], a["nome_anterior"]) == ("Quimera 1", "Brejo") and _ids(g, "cotacoes") == {"c1": 10}
    assert usinas_mestre.sincronizar(g, cadastro, CLIENTES, pessoas)["linhas"] == 0


def test_sem_as_pessoas_lidas_a_ficha_fica_como_esta(tmp_path):
    g, cadastro, _p = _com_ficha(tmp_path, [_u("USN-7", "Quimera 1", status="A MOBILIZAR")])
    usinas_mestre.sincronizar(g, cadastro, CLIENTES, [])
    assert g.estado["abas"]["usinas"][0]["status"] == "A MOBILIZAR" and _ids(g, "usinas") == {"USN-7": 10}


def test_a_aba_usinas_saiu_e_o_endereco_antigo_leva_ao_farol():
    assert "usinas" not in [t.id for t in Z.TORRE.telas] and Z.TELAS_QUE_VIRARAM_SUBABA["usinas"] == ("farol-contratual", None)
    html = (Path(__file__).resolve().parents[1] / "nexus/torres/zeladoria/clone/radar.html").read_text(encoding="utf-8")
    assert "{id:'usinas'" not in html and "btn-importar-usinas" not in html


def test_a_linha_que_trocou_de_usina_troca_de_id(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1"), _u("USN-2", "Quimera 2")],
                  ordens_servico=[{"id": "o1", "usina_id": "USN-1"}], cotacoes=[{"id": "c1", "usina": "Quimera 1"}])
    _volta(g)
    g.aplicar([{"op": "upsert", "view": "rf_ordens_servico", "linhas": [{"id": "o1", "usina_id": "USN-2"}]},
               {"op": "upsert", "view": "rf_cotacoes", "linhas": [{"id": "c1", "usina": "texto solto"}]}],
              {"status": "aprovado", "papel": "HEAD", "email": "x@x"}, g.estado["versao"])
    assert _ids(g, "ordens_servico") == {"o1": 10}          # o salvamento do app não apaga a coluna do Nexus
    _volta(g)
    assert _ids(g, "ordens_servico") == {"o1": 11} and _ids(g, "cotacoes") == {"c1": None}


def test_a_usina_ligada_que_mudou_de_nome_nao_perde_o_id(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Nome Novo Qualquer", cidade="Outra", usina_mestre_id=10)])
    assert _volta(g)["linhas"] == 0 and _ids(g, "usinas") == {"USN-1": 10}
    _volta(g, [u for u in CADASTRO if u["usina_id"] != 10])  # saiu do cadastro: o ID apontaria para o nada
    assert _ids(g, "usinas") == {"USN-1": None}


def test_a_usina_excluida_da_zeladoria_nao_liga(tmp_path):
    g = _gravador(tmp_path, usinas=[_u("UFV-1", "Quimera 1", excluido=True), _u("USN-1", "Quimera 1")],
                  periodos=[{"id": "p1", "usina": "Quimera 1"}])
    r = _volta(g)
    assert _ids(g, "usinas") == {"UFV-1": None, "USN-1": 10} and _ids(g, "periodos") == {"p1": 10} and r["repetidas"] == []


def test_a_volta_do_servidor_le_o_registro_mestre_e_com_ele_vazio_nao_grava(tmp_path, monkeypatch):
    g = _gravador(tmp_path, usinas=[_u("USN-1", "Quimera 1")])
    banco = {"usinas": [], "clientes": CLIENTES, "pessoas": []}
    monkeypatch.setattr(gravacao.livros, "ler", lambda base, s, livro, aba=None: banco[aba])
    assert gravacao.uma_volta_das_usinas(g) == {"linhas": 0, "sem_cadastro": True} and g.estado["versao"] == 0
    banco["usinas"] = CADASTRO
    assert gravacao.uma_volta_das_usinas(g)["linhas"] == 1 and _ids(g, "usinas") == {"USN-1": 10}


def test_as_tabelas_ligadas_sao_as_que_tem_a_coluna_e_ela_vai_em_claro():
    com = {a for a, cols in T.COLUNAS_NOVAS.items() if any(c == T.COLUNA_USINA_MESTRE for c, _t in cols)}
    assert com == {"usinas", *usinas_mestre.LIGACOES} and not com & set(T.HISTORICO)
    assert not T.coluna_cifrada("cotacoes", T.COLUNA_USINA_MESTRE, "bigint")


def test_a_conferencia_diaria_so_olha_a_coluna_do_registro_mestre():
    abas = {(T.LIVRO_APP, "rota_equipe"): {}, (T.LIVRO_APP, "config"): {}}
    assert conferencia.tabelas_a_conferir(abas) == [(T.LIVRO_APP, "rota_equipe", None)]
    linhas = [{"id": 1, "usina_id": "USN-1", "equipe_id": "E9", "usina_mestre_id": 10},
              {"id": 2, "usina_id": "USN-2", "equipe_id": "E9", "usina_mestre_id": 99}]
    t = conferencia.conferir_tabela([linhas], {"usina": {10}, "equipe": {1}}, (), None, T.COLUNA_USINA_MESTRE)
    assert t["colunas"] == {"usina_mestre_id": {"alvo": "usina", "preenchido": 2, "orfaos": 1, "distintos": 1}}
