"""A visão do Nexus para o Campo · App (05/10/2026): Rondas, PT, Zeladoria, Central de atenção e a aprovação da
PT, pelos livros que o App grava no banco e pelo cadastro do Nexus. Banco falso (pg_falso), datas relativas a hoje."""
import base64
import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from pg_falso import ApiPGFalsa

from nexus.cadastro.cifra import Cofre, gerar_chave
from nexus.campo import decisao_pt, fracttal, pt_fracttal, visao
from nexus.cadastro.ligacao_campo import codigo_da_pessoa

BRT = timezone(timedelta(hours=-3))
CHAVE = "chave-de-teste"
HOJE = datetime.now(BRT).date()


def _dia(n):
    return (HOJE - timedelta(days=n)).isoformat()


def _iso_utc(horas_atras):
    return (datetime.now(timezone.utc) - timedelta(hours=horas_atras)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _aba(api, livro, aba, linhas):
    api.workbooks[livro] = {}
    cab = list(linhas[0]) if linhas else ["vazio"]
    api._id(livro, aba)["linhas"] = [{"headers": cab, "values": [l.get(c) for c in cab]} for l in linhas]


_MOB = "2025-10-01"
# Estrutura de O&M de 10/2026: as usinas têm o gestor de contrato (Supervisor PM: os "supervisores" de antes, 90 e 91);
# a SP Norte 01 é da região Sudeste 03 (Supervisor de Campo 92, coordenador 93) e a SC Oeste 01 da Sul 01, com a vaga de
# supervisor aberta (aprova o coordenador 93)
USINAS = [{"usina_id": 1, "nome": "Altair", "codigo": "THPN-ALT100", "status": "OPERAÇÃO", "equipe_id": 10,
           "data_mobilizacao": _MOB, "uf": "SP", "cidade": "Altair", "cliente_id": 1, "cluster": "SP Norte",
           "gestor_contrato_id": 90},
          {"usina_id": 2, "nome": "Brodowski 1", "codigo": "THPN-BWK100", "status": "OPERAÇÃO", "equipe_id": 10,
           "data_mobilizacao": _MOB, "uf": "SP", "cidade": "Brodowski", "cliente_id": 1, "cluster": "SP NORTE",
           "gestor_contrato_id": 90},
          {"usina_id": 3, "nome": "Coração 1", "codigo": "THPN-COR100", "status": "OPERAÇÃO", "equipe_id": 20,
           "data_mobilizacao": _MOB, "uf": "SC", "cidade": "Coração", "cliente_id": 2, "cluster": "SC oeste",
           "gestor_contrato_id": 91},
          {"usina_id": 4, "nome": "Nova", "codigo": "THPN-NOV100", "status": "A MOBILIZAR", "equipe_id": 20,
           "uf": "SC", "cidade": "Nova"},
          # em OPERAÇÃO no cadastro, mas sem data de mobilização: não é usina mobilizada (Levi, 05/10)
          {"usina_id": 5, "nome": "Sem Data", "codigo": "THPN-SDT100", "status": "OPERAÇÃO", "equipe_id": 20,
           "uf": "SC", "cidade": "Sem Data"}]
CLIENTES = [{"cliente_id": 1, "nome": "Thopen"}, {"cliente_id": 2, "nome": "Outro Cliente"}]
EQUIPES = [{"equipe_id": 10, "nome": "SP Norte 01", "codigo": "E-31", "regiao_campo_id": 1},
           {"equipe_id": 20, "nome": "SC Oeste 01", "codigo": "E-30", "regiao_campo_id": 2}]
REGIOES = [{"regiao_campo_id": 1, "nome": "Sudeste 03", "base": "São José do Rio Preto/SP", "supervisor_campo_id": 92,
            "supervisor_campo_vaga": "não", "coordenador_campo_id": 93, "coordenador_campo_vaga": "não", "ordem": 1,
            "excluido": "não"},
           {"regiao_campo_id": 2, "nome": "Sul 01", "base": "Maringá/PR", "supervisor_campo_id": None,
            "supervisor_campo_vaga": "sim", "coordenador_campo_id": 93, "coordenador_campo_vaga": "não", "ordem": 2,
            "excluido": "não"}]
DE_PARA = [{"usina_id": 1, "sistema": "Fracttal · Classificação 1", "chave_externa": "Thopen - Altair 1 - SP"}]
CHAVE_CADASTRO = gerar_chave()


def _pessoas():
    """Dois técnicos na SP Norte 01 (um Ativo, um sem status), um desligado (não conta), um na SC Oeste 01, os dois
    "supervisores" de antes (na estrutura de O&M de 10/2026, os gestores de contrato das usinas), a supervisora de campo
    da Sudeste 03 e o coordenador de campo, com o nome só cifrado, como no banco."""
    cofre = Cofre(CHAVE_CADASTRO)

    def p(pid, vinculo, cargo, equipe, status, sup, nome=None, email=None):
        return {"pessoa_id": pid, "vinculo": vinculo, "cargo": cargo, "equipe_id": equipe, "status": status,
                "supervisor_id": sup, "excluido": "não",
                "sensivel_cifrado": cofre.cifrar(json.dumps({"nome": nome, "nome_padrao": nome, "email": email}),
                                                 f"banco/pessoas/{pid}") if nome else None}
    return [p(1, "Colaborador de campo", "Técnico O&M", 10, "Ativo", 90),
            p(2, "Colaborador de campo", "Eletricista O&M", 10, None, 90),
            p(3, "Colaborador de campo", "Técnico O&M", 10, "Desligado", 90),
            p(4, "Colaborador de campo", "Técnico O&M", 20, "Ativo", 91),
            p(90, "Supervisor", None, None, None, None, "Beltrano Supervisor", "beltrano@exemplo.test"),
            p(91, "Supervisor", None, None, None, None, "Ciclano Chefe"),
            p(92, "Supervisor de Campo", None, None, "Ativo", None, "Supervisora Campo", "supervisora@exemplo.test"),
            p(93, "Coordenador de Campo", None, None, "Ativo", None, "Coordenador Campo", "coordenador@exemplo.test")]


def _png_de_teste() -> str:
    """Uma assinatura de teste (PNG de verdade, com ruído para passar do mínimo), como o quadro do card manda, sem PIL."""
    import base64
    import random
    import struct
    import zlib
    rnd = random.Random(7)
    largura, altura = 64, 32
    cru = b"".join(b"\x00" + bytes(rnd.randrange(256) for _ in range(largura)) for _ in range(altura))

    def pedaco(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n" + pedaco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 0, 0, 0, 0))
           + pedaco(b"IDAT", zlib.compress(cru)) + pedaco(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


# o De acordo pede a assinatura desenhada desde 26/11/2026 (campo/pt_desenho.py)
ASSINATURA_PNG = _png_de_teste()


def _ronda(dia, usina="Thopen - Altair 1 - SP", ativo="THPN-ALT100", **kw):
    d = {"Data": dia, "OS": "500", "Usina": usina, "Ativo da usina no Fracttal": ativo, "ID da OS no Fracttal": "5000",
         "Região": "SP Norte 01", "Técnico": "Fulano de Tal Souza", "Tipo": "curta", "Situação da OS": "Criada",
         "Nota da ronda": 90, "Falhas": None, "Trackers apontados": 0, "Trackers respondidos": 0,
         "Início": f"{dia}T10:00:00.000Z", "Fim": f"{dia}T11:00:00.000Z", "OS criada em": None}
    d.update(kw)
    return d


def _pt(numero, horas_atras, situacao="aguardando", decidida_horas_atras=None):
    return {"Criada em": _iso_utc(horas_atras), "Número": numero, "OS": "700", "Tarefa": "Troca de string",
            "Código do ativo": "THPN-ALT100-INVR1", "Usina": "Thopen - Altair 1 - SP", "Região": "SP Norte 01",
            "Ativo": "Inversor 1", "Solicitante (HMAC)": codigo_da_pessoa(CHAVE, "tec1@exemplo.test"),
            "Situação": situacao, "Decidida em": _iso_utc(decidida_horas_atras) if decidida_horas_atras else None,
            "Decidida por (HMAC)": None, "Papel de quem decidiu": "Admin" if decidida_horas_atras else None,
            "Motivo": None, "Efeito": None, "Respostas NÃO": 2, "Faltam": None,
            "Atividades": "Eletricidade: 3 sim, 2 não, 0 NA", "Forçada": None}


def _fech(horas_atras, nota, regiao="SP Norte 01", **kw):
    d = {"Registrado em": _iso_utc(horas_atras), "OS": "800", "ID da OS no Fracttal": "8000", "Tarefa": "Inspeção",
         "Código do ativo": "THPN-ALT100-INVR1", "Usina": "Thopen · Thopen - Altair 1 - SP", "Região": regiao,
         "Tipo da OS": "Preventiva", "Criticidade": "Alta",
         "Técnico (HMAC)": codigo_da_pessoa(CHAVE, "tec1@exemplo.test"), "Nota do painel": nota, "Pontual": "sim",
         "Devolvida": None, "Revisão": None}
    d.update(kw)
    return d


@pytest.fixture
def banco(app, tmp_path):
    api = ApiPGFalsa()
    _aba(api, "cadastro_nexus", "usinas", USINAS)
    _aba(api, "cadastro_nexus", "equipes", EQUIPES)
    _aba(api, "cadastro_nexus", "clientes", CLIENTES)
    _aba(api, "cadastro_nexus", "de_para", DE_PARA)
    _aba(api, "cadastro_nexus", "pessoas", _pessoas())
    _aba(api, "cadastro_nexus", "regioes_campo", REGIOES)
    _aba(api, "rondas_app_campo", "OS de ronda", [
        _ronda(_dia(1), Falhas="ronda longa pendente; item sem foto de evidência"),
        _ronda(_dia(3), Falhas="ronda longa pendente"),
        _ronda(_dia(2), usina="Thopen - Brodowski 1 - SP", ativo="THPN-BWK100", OS=None,
               **{"Situação da OS": "Não criada — Fracttal: Conecte"})])
    _aba(api, "pt_app_campo", "PT", [_pt("PT-1", 30), _pt("PT-2", 1), _pt("PT-3", 50, "de_acordo", 49)])
    _aba(api, "fechamentos_app_campo", "Fechamentos", [_fech(5, 90), _fech(6, 70), _fech(7, 100, regiao="Grid Co.")])
    _aba(api, "decisoes_app_campo", "Decisões", [{"Quando": _iso_utc(2), "Origem": "Central de atenção", "OS": "1",
                                                   "Ação": "resolvida", "Texto": "ok", "Tipo do ponto": "desvio",
                                                   "Usina": "Altair", "Prazo": None, "Decidido por (HMAC)": None}])
    _aba(api, "zeladoria_app_campo", "Zeladoria", [])
    ident = tmp_path / "identidades.json"
    ident.write_text(json.dumps({"porEmail": {"tec1@exemplo.test": {"nome": "Técnico Um da Silva"}}}), encoding="utf-8")
    app.config.update(GRIDCO_DB_API="http://pg.falso", NEXUS_PESSOA_HMAC=CHAVE, NEXUS_CAMPO_IDENTIDADES=str(ident),
                      GRIDCO_SQL_TOKEN="token-de-teste", NEXUS_CHAVE_CADASTRO=CHAVE_CADASTRO)
    app.extensions["nexus_dados_sessao"] = api
    visao.limpar()
    with app.app_context():
        yield api
    visao.limpar()
    app.extensions.pop("nexus_dados_sessao", None)


def test_so_usina_mobilizada_entra_e_com_estado_e_cidade(banco):
    d = visao.rondas().dados
    cob = {c["usina"]: c for c in d["cobertura"]}
    assert set(cob) == {"Altair", "Brodowski 1", "Coração 1"}      # a mobilizar e a sem data de mobilização ficam fora
    assert d["sem_mobilizacao"] == ["Sem Data"]
    assert (cob["Altair"]["uf"], cob["Altair"]["cidade"]) == ("SP", "Altair")
    assert cob["Altair"]["dias"] == 1 and cob["Brodowski 1"]["dias"] == 2 and cob["Coração 1"]["dias"] == 999
    assert d["cobertura"][0]["usina"] == "Coração 1"                    # a mais tempo sem ronda primeiro
    assert d["todas"][0]["tecnico"] == "Fulano Souza"                 # nome resumido: o "Nome padrão" do cadastro
    k = visao.painel_rondas(d["todas"], d["cobertura"], 14, d["hoje"])["kpi"]
    assert (k["rondas"], k["cobertas"], k["usinas"], k["sem_os"]) == (3, 2, 3, 1)


def test_painel_de_rondas_duracao_veredito_e_indicadores(banco):
    d = visao.rondas().dados
    r = d["todas"][0]
    assert r["dur_min"] == 60 and r["ini_hm"] == "07:00"              # 10:00Z = 07:00 em Brasília
    vered = {(x["usina"], x["data"]): x["veredito"] for x in d["todas"]}
    assert vered[("Altair", _dia(1))] == ("alerta", "Atenção")       # 90% com pendência
    p = visao.painel_rondas(d["todas"], d["cobertura"], 7, d["hoje"])
    k = p["kpi"]
    assert k["cobertura_pct"] == 67 and k["qualidade"] == 90 and k["dur_media"] == 60 and k["curtas"] == 0
    assert k["atrasada"]["usina"] == "Coração 1" and k["nunca"] == 1
    assert p["quem"][0]["tecnico"] == "Fulano Souza" and p["quem"][0]["rondas"] == 3


def test_tela_de_rondas_no_estilo_do_painel(banco, logado):
    html = logado.get("/t/campo/rondas").get_data(as_text=True)
    assert "Cobertura, duração e qualidade da ronda" in html and "Rondas finalizadas" in html
    # 12/11/2026 (a revisão de desenho): a "Usina mais atrasada" saiu da faixa; o pendente leva à Central de atenção
    assert 'class="rd-pend"' in html and "Rondas diárias" in html and 'class="cn-avatar">FS<' in html
    assert "1h00" in html and "Atenção" in html and "Exportar CSV" in html
    r = logado.get("/t/campo/rondas?csv=1")
    assert r.mimetype == "text/csv" and "Fulano Souza" in r.get_data(as_text=True)
    assert "Coração 1" in logado.get("/t/campo/rondas?aba=cobertura").get_data(as_text=True)
    # o Quem ronda saiu (Levi, 03/11/2026: "Menos é mais!"): o endereço cai nos Registros
    quem = logado.get("/t/campo/rondas?aba=quem").get_data(as_text=True)
    assert "Quem ronda" not in quem and "<h2>Rondas diárias</h2>" in quem and "Fulano Souza" in quem
    assert "Nenhuma ronda" in logado.get("/t/campo/rondas?dur=curta").get_data(as_text=True)


def test_pt_fila_da_mais_antiga_nome_resumido_e_local(banco):
    d = visao.pts().dados
    assert [p["numero"] for p in d["aguardando"]] == ["PT-1", "PT-2"]
    a = d["aguardando"][0]
    assert d["resumo"]["paradas"] == 1 and a["solicitante"] == "Técnico Silva" and a["parada"]
    assert (a["usina"], a["uf"], a["cidade"]) == ("Altair", "SP", "Altair")
    assert a["atividades"] == ["Eletricidade: 3 sim, 2 não, 0 NA"]
    assert d["historico"][0]["espera_min"] == 60


def test_a_pt_sem_usina_ligada_ganha_a_da_os_e_o_nome_sem_cliente(banco):
    """Caso de 23/11/2026: o App escreveu "Transformador 1" (o equipamento) no campo Usina de uma PT, e "Thopen · Thopen -
    Pharmas - PR" no de outra. A primeira ganha a usina da OS no Fracttal (`nexus_os · fato_tarefa_os`); a segunda, sem
    usina no cadastro, fica só com o nome da usina, sem o cliente e o estado (Levi: "tem que vir só o nome da usina")."""
    equipamento = dict(_pt("PT-7", 3), **{"OS": "701", "Código do ativo": "", "Usina": "Transformador 1", "Ativo": ""})
    sem_cadastro = dict(_pt("PT-8", 2), **{"OS": "702", "Código do ativo": "", "Usina": "Thopen · Thopen - Pharmas - PR",
                                           "Ativo": ""})
    _aba(banco, "pt_app_campo", "PT", [equipamento, sem_cadastro])
    _aba(banco, "nexus_os", "fato_tarefa_os", [{"fracttal_tarefa_id": 1, "os": "701", "usina_id": 1,
                                                "site_fracttal": "Thopen - Altair 1 - SP"}])
    visao.limpar()
    d = {p["numero"]: p for p in visao.pts().dados["aguardando"]}
    assert (d["PT-7"]["usina"], d["PT-7"]["usina_id"]) == ("Altair", 1)
    assert d["PT-8"]["usina"] == "Pharmas" and not d["PT-8"]["usina_id"]
    assert visao.nome_da_usina_crua("Greenyellow - Cedro 1 - CE") == "Cedro 1"
    assert visao.nome_da_usina_crua("Transformador 1") == "Transformador 1"     # fora do padrão, fica como está


def test_central_em_tres_visoes(banco):
    d = visao.atencao(14).dados
    pend = {p["usina"]: p for p in d["pendentes"]}
    assert set(pend) == {"Coração 1", "Altair"}                        # Brodowski: ronda há 2 dias, sem longa pendente
    assert pend["Coração 1"]["tipo"] == "nunca"
    assert pend["Altair"]["tipo"] == "longa_pendente"                  # duas rondas com o aviso, uma linha só
    assert d["pendentes"][0]["usina"] == "Coração 1"
    st = {(f["usina"], f["data"]): f["status"] for f in d["feitas"]}
    assert st[("Brodowski 1", _dia(2))] == "sem_os" and st[("Altair", _dia(1))] == "incompleta"
    assert st[("Altair", _dia(3))] == "ok"                             # só a longa pendente: não é evidência faltando
    inc = next(f for f in d["feitas"] if f["status"] == "incompleta")
    assert inc["obs"] == "item sem foto de evidência" and inc["feito_por"] == "Fulano Souza" and inc["os"] == "500"
    assert [p["numero"] for p in d["pts"]] == ["PT-1", "PT-2"]


def test_telas_mostram_o_dado_do_banco(banco, logado):
    assert "Coração 1" in logado.get("/t/campo/rondas").get_data(as_text=True)
    assert "PT-1" in logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)


def test_central_separa_ronda_de_pt_e_sem_hashtag_na_os(banco, logado):
    html = logado.get("/t/campo/atencao?modo=tabela").get_data(as_text=True)
    # só o que está pendente (Levi, 05/10): as rondas feitas foram para a tela Rondas
    assert "Rondas pendentes" in html and "Rondas feitas" not in html and "Permissões de trabalho" in html
    assert "Nunca teve ronda" in html and "Coração" in html
    assert "<th>Usina</th><th>Equipe</th><th>Estado</th><th>Região</th>" in html and "<th>Cidade</th>" not in html
    assert "<th>O quê</th>" not in html and "<th>Quem</th>" not in html
    html = logado.get("/t/campo/rondas?pend=sem_os").get_data(as_text=True)
    # a pendência se escolhe no cabeçalho "Pendências" (03/11/2026), marcado quando filtra
    assert '<summary class="rd-menu-ativo">Pendências' in html and "Não criada" in html and "Brodowski 1" in html and "#500" not in html
    html = logado.get("/t/campo/rondas?pend=incompleta").get_data(as_text=True)
    assert "item sem foto de evidência" in html and ">500<" in html
    html = logado.get("/t/campo/atencao?vista=pt&modo=tabela").get_data(as_text=True)
    # o Ver PT leva à linha (PT × equipamento: decisão 4, 11/10/2026)
    assert 'href="/t/campo/pt/PT-1?ativo=THPN-ALT100-INVR1">Ver PT</a>' in html and "Técnico Silva" in html
    assert "Ronda longa pendente" not in html                          # na visão de PT, só status de PT
    html = logado.get("/t/campo/atencao?vista=pt&modo=tabela&f=parada").get_data(as_text=True)
    assert "/t/campo/pt/PT-1" in html and "/t/campo/pt/PT-2" not in html


def test_regiao_do_brasil_pela_uf_e_cartoes_por_equipe(banco):
    d = visao.atencao(14).dados
    assert {p["usina"]: (p["equipe"], p["regiao_br"]) for p in d["pendentes"]} == {
        "Coração 1": ("SC Oeste 01", "Sul"), "Altair": ("SP Norte 01", "Sudeste")}
    c = {x["equipe"]: x for x in visao.por_equipe(d["usinas"], d["pendentes"], d["feitas"], d["pts"], d["times"])}
    sp, sc = c["SP Norte 01"], c["SC Oeste 01"]
    assert (sp["usinas"], sp["pendentes"], sp["feitas"], sp["pct_feitas"]) == (2, 1, 1, 50)   # Altair: longa pendente
    assert (sc["usinas"], sc["pendentes"], sc["feitas"], sc["pct_feitas"]) == (1, 1, 0, 0)
    assert sp["longa_pendente"] == 1 and sc["nunca"] == 1 and sp["regioes"] == ["Sudeste"] and sp["ufs"] == ["SP"]
    assert sp["rondas"] == 3 and sp["sem_os"] == 1 and sp["incompleta"] == 1 and sp["pts"] == 2 and sp["parada"] == 1
    # técnicos pelo cadastro: o desligado não conta; o sem status conta (ver visao._Base._time). A região de campo e o
    # Supervisor de Campo são os da equipe (estrutura de O&M de 10/2026); vaga = "vaga"
    assert (sp["tecnicos"], sp["ativos"], sp["regiao_campo"], sp["supervisor_campo"]) == (2, 1, "Sudeste 03",
                                                                                       "Supervisora Campo")
    assert sp["cargos"] == {"Técnico O&M": 1, "Eletricista O&M": 1} and sp["codigo"] == "E-31"
    assert (sc["tecnicos"], sc["regiao_campo"], sc["supervisor_campo"]) == (1, "Sul 01", "vaga")


def test_sem_a_chave_do_cadastro_a_pessoa_sai_pelo_numero(app, banco):
    app.config["NEXUS_CHAVE_CADASTRO"] = None
    visao.limpar()
    us = visao.atencao(14).dados["usinas"]
    assert {x["gestor"] for x in us} == {"Gestor 90", "Gestor 91"}
    assert {x["supervisor_campo"] for x in us} == {"Supervisor 92", "vaga"}


def test_central_abre_por_responsavel_e_a_equipe_e_filtro(banco, logado):
    # Levi, 19/10/2026: "Uma visão só por responsável serve!" e os filtros "responsável UFV, cliente, UFV, equipe e o
    # canto para escrever" (a região do Brasil saiu)
    html = logado.get("/t/campo/atencao").get_data(as_text=True)
    # uma linha por responsável desde 16/11/2026 (eram cartões; test_campo_central_tabela_16_11.py)
    assert 'class="cn-resp-tab"' in html and "<table>" not in html and 'aria-current="page">Por responsável</a>' in html
    assert ">" + visao.SEM_RESPONSAVEL.replace("&", "&amp;") + "</a>" in html and "feitas" in html   # sem a ficha: o "Sem"
    html = logado.get("/t/campo/atencao?modo=tabela&equipe=SP+Norte+01").get_data(as_text=True)
    corpo = html[html.index("<tbody>"):html.index("</tbody>")]
    assert "Altair" in corpo and "Coração 1" not in corpo and '<option value="SP Norte 01" selected>' in html
    assert 'id="cn-regiao"' not in html and 'id="cn-uf"' not in html
    html = logado.get("/t/campo/atencao?vista=pt").get_data(as_text=True)
    assert ">PT esperando</th>" in html
def test_a_tela_de_pt_e_so_a_tabela_com_os_filtros_de_cliente_usina_e_responsavel(banco, logado):
    """Levi, 23/11/2026: "tire a visão por responsável e deixe só a tabela"; 24/10/2026: "Tire o filtro de região e
    gestor de contrato e região do brasil. Quero filtro para cliente, usina e responsável com contador para cada!"."""
    import re as _re
    html = logado.get("/t/hseq/apr-pt").get_data(as_text=True)
    assert ">Por responsável</a>" not in html and ">Tabela</a>" not in html and 'class="cn-resp-tab"' not in html
    assert 'table class="cn-expande pt-enxuta"' in html and html.count('class="cn-link cn-os"') == 2
    for antigo in ('id="cn-regiao"', 'id="cn-regiao-campo"', 'id="cn-gestor"'):
        assert antigo not in html
    assert _re.findall(r'<select class="gc-campo" id="pt-(\w+)" name="(\w+)"', html) == [
        ("cliente", "cliente"), ("usina", "usina"), ("responsavel", "responsavel")]
    assert '<option value="Thopen">Thopen (2)</option>' in html and '<option value="Altair">Altair (2)</option>' in html
    # o endereço de antes (por região, por gestor, a equipe) cai na tabela e não filtra
    antigo = logado.get("/t/hseq/apr-pt?modo=regioes&regiao_campo=Sul+01&gestor=Ciclano+Chefe").get_data(as_text=True)
    assert antigo.count('class="cn-link cn-os"') == 2


def test_tela_de_pt_tabela_com_o_responsavel_e_historico(banco, logado):
    """Levi, 05/10: linha que abre o detalhe, equipamento no lugar do estado, espera no fim e só o número da OS, em
    verde; 24/10/2026: "Em tabela tire a coluna região e coloque a coluna responsável"."""
    import re as _re
    oss = lambda h: _re.findall(r'class="cn-link cn-os"[^>]*>([^<]+)<', h)
    # o mesmo pedaço da Central de atenção > Permissões de trabalho (Levi, 05/10): as mesmas PT
    assert oss(logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)) == oss(
        logado.get("/t/campo/atencao?vista=pt&modo=tabela").get_data(as_text=True))
    html = logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    assert html.count('class="cn-link cn-os"') == 2 and ">700<" in html                    # PT-1 e PT-2, pela OS
    # a tabela enxuta (23/11/2026, Levi: "a tabela dá para dar uma enxugada"): 7 colunas, o Assinar e o PDF da APR
    cab = "<th>Espera</th><th>OS</th><th>Usina</th><th>Responsável UFV</th><th>Técnico</th><th>APR</th>"
    assert cab in html and "<th>Estado</th>" not in html and "/t/campo/pt/PT-1/apr.pdf" in html
    # o Assinar leva a tela no `de`, para voltar a ela depois de assinar (30/11/2026)
    assert 'href="/t/campo/pt/PT-1/assinar?ativo=THPN-ALT100-INVR1&amp;de=/t/hseq/apr-pt?modo%3Dtabela">Assinar</a>' in html
    assert 'class="cn-detalhe" hidden' in html and "Atividades críticas" in html and "Eletricidade" in html
    assert "Inversor 1" in html and "THPN-ALT100-INVR1" in html
    # a Central segue com a região na tabela (o pedaço é o mesmo; só a APR e PT pede o responsável)
    assert "<th>Região</th>" in logado.get("/t/campo/atencao?vista=pt&modo=tabela").get_data(as_text=True)
    # sem os cartões de números: eles foram para o "!" (Levi: "esses KPIs aí são inúteis")
    assert 'class="cn-numeros"' not in html and "esperando o De acordo, 1 paradas há mais de 2 h" in html
    html = logado.get("/t/hseq/apr-pt?cliente=Outro+Cliente&modo=tabela").get_data(as_text=True)
    assert "Nenhuma PT esperando o De acordo com esses filtros" in html
    html = logado.get("/t/hseq/apr-pt?aba=historico").get_data(as_text=True)
    assert "<th>Situação</th>" in html and "De acordo" in html and "/t/campo/pt/PT-3" in html
    assert "/t/campo/pt/PT-3/pdf" in html and "<th>PT</th><th>APR</th>" in html and "/t/campo/pt/PT-3/apr.pdf" in html
    assert "<th>Usina</th><th>Responsável</th>" in html and 'name="dias"' not in html     # sem o período: tudo


def test_o_filtro_da_usina_filtra_a_tabela(banco, logado):
    """O endereço com o filtro (o link da Mesa da Segurança leva o responsável) filtra a tabela, a única visão desde
    23/11/2026."""
    html = logado.get("/t/hseq/apr-pt?usina=Altair").get_data(as_text=True)
    assert html.count('class="cn-link cn-os"') == 2 and '<option value="Altair" selected>' in html
    assert "Nenhuma PT esperando" in logado.get("/t/hseq/apr-pt?usina=Outra").get_data(as_text=True)


def test_os_filtros_da_pt_aceitam_varios_valores_como_o_historico_de_os(banco, logado):
    """Levi, 23/11/2026: "quero os filtros no estilo de filtro do histórico de OS do OS creator! mesma funcionalidade de
    lógica!": cada filtro é uma lista de marcar (o static/filtros-os.js), e dois valores somam as PT dos dois."""
    html = logado.get("/t/hseq/apr-pt?usina=Altair&usina=Outra").get_data(as_text=True)
    assert html.count('class="cn-link cn-os"') == 2
    assert '<option value="Altair" selected>' in html and '<option value="Outra" selected>Outra (0)</option>' in html
    assert "data-fo" in html and 'name="usina" multiple data-todos="Todos"' in html and "filtros-os.js" in html
    assert 'onchange="this.form.submit()"' not in html


class _FracttalPT:
    """O REST do Fracttal para uma OS de PT: a tarefa e os anexos (com o PDF que o App anexa no De acordo)."""

    def __init__(self, com_pdf=True):
        self.com_pdf = com_pdf

    def __call__(self, path):
        if path.startswith("work_orders_attachments"):
            dados = [{"description": "foto 1", "value": "https://s3.test/foto.jpg"}]
            if self.com_pdf:
                dados.append({"description": "Permissão de Trabalho PT-3", "value": "https://s3.test/PT-3.pdf"})
            return {"data": dados}
        if path.startswith("work_orders?wo_folio="):
            return {"data": [{"id_work_orders_tasks": 777, "tasks_description": "Troca de string"}]}
        raise AssertionError(path)


@pytest.fixture
def fracttal_pt():
    fx = _FracttalPT()
    fracttal.usar_fornecedor(fx)
    pt_fracttal.limpar()
    yield fx
    fracttal.usar_fornecedor(None)
    pt_fracttal.limpar()


def test_pdf_da_pt_vem_do_anexo_do_fracttal(banco, logado, fracttal_pt, monkeypatch):
    baixados = []
    monkeypatch.setattr(pt_fracttal, "_baixar", lambda url, lim: baixados.append(url) or b"%PDF-1.4 teste")
    r = logado.get("/t/campo/pt/PT-3/pdf")
    assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data.startswith(b"%PDF")
    assert 'filename="PT-3.pdf"' in r.headers["Content-Disposition"] and baixados == ["https://s3.test/PT-3.pdf"]
    fracttal_pt.com_pdf = False
    r = logado.get("/t/campo/pt/PT-3/pdf")
    assert r.status_code == 302 and "não está nos anexos" in logado.get("/t/campo/pt/PT-3").get_data(as_text=True)


def test_assinatura_do_tecnico_vem_da_apr_pelo_login_de_quem_olha(app, banco, logado, fracttal_pt, monkeypatch):
    from nexus.torres.campo import assinatura
    assert logado.get("/os/_nexus/pt/PT-1/assinatura-tecnico").get_json()["login"] is True
    _entrar_no_fracttal(app, logado, _jwt())
    pedidos = []

    def rpc_falso(jwt, email):
        def rpc(metodo, params):
            pedidos.append((metodo, params))
            if metodo == "tasks.work_order_offline_ptw_download":
                return {"data": {"pre": [{"values": {"filled_by_signature": "company_1/validations/ass.png"}}]}}
            if metodo == "companies.s3_object_get":
                return {"data": {"url": "https://s3.test/ass.png"}}
            raise AssertionError(metodo)
        return rpc
    monkeypatch.setattr(assinatura, "_rpc_de_quem_olha", rpc_falso)
    monkeypatch.setattr(pt_fracttal, "_baixar", lambda url, lim: b"\x89PNG\r\n\x1a\nimagem")
    j = logado.get("/os/_nexus/pt/PT-1/assinatura-tecnico").get_json()
    assert j["ok"] and j["img"].startswith("data:image/png;base64,")
    assert pedidos[0] == ("tasks.work_order_offline_ptw_download", {"id_work_order_task": 777})
    logado.get("/os/_nexus/pt/PT-1/assinatura-tecnico")
    assert len(pedidos) == 2                       # guardada 1 h: a segunda vez não pergunta ao Fracttal
    html = logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    assert 'id="cn-ass-tec"' in html and "/os/_nexus/pt/PT-1/assinatura-tecnico" in html


# ── aprovação da PT no Nexus ─────────────────────────────────────────────────────────────────────────────────────
def _jwt(exp_s=3600, email="sup@exemplo.test"):
    corpo = base64.urlsafe_b64encode(json.dumps({"email": email, "exp": time.time() + exp_s}).encode())
    return "x." + corpo.decode().rstrip("=") + ".y"


def _entrar_no_fracttal(app, cliente, jwt, email="sup@exemplo.test", nome="Supervisor Teste"):
    """Quem assina a PT: a pessoa da entrada do Nexus (desde 20/11/2026; a conta Microsoft), e o cookie do OS Creator,
    como o login do Fracttal dele grava (ele segue só para a assinatura do técnico na APR de antes do App)."""
    from nexus.torres.oscreator import ponte
    clone = ponte.clone(app)
    valor = clone.session_interface.get_signing_serializer(clone).dumps(
        {"jwt": jwt, "conta": {"email": email, "nome": nome}})
    cliente.set_cookie("os_sessao", valor, path="/os")
    with cliente.session_transaction() as s:
        s["usuario"] = {"email": email, "nome": nome, "perfil": ""}
    # o administrador de antes (a senha) segue administrador com o e-mail na sessão: os testes decidiam como ele
    if cliente is not None and email not in str(app.config.get("NEXUS_ADMINS") or ""):
        app.config["NEXUS_ADMINS"] = ",".join(x for x in (str(app.config.get("NEXUS_ADMINS") or ""), email) if x)


def test_tela_de_aprovar_mostra_a_pt_inteira(banco, logado):
    html = logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    assert ">PT-1 <" in html and "Troca de string" in html and "Técnico Silva" in html and "Eletricidade" in html
    assert 'action="/os/_nexus/pt/PT-1/decidir"' in html and "De acordo" in html and "Não autorizo" in html
    assert "O App ainda não lê esta decisão" in html
    # já decidida no App: sem botões
    html = logado.get("/t/campo/pt/PT-3").get_data(as_text=True)
    assert "/decidir" not in html and "De acordo" in html
    assert "não está no livro do App" in logado.get("/t/campo/pt/PT-9").get_data(as_text=True)


def test_quem_assina_e_a_entrada_do_nexus(app, banco, logado):
    """Desde 20/11/2026 (Levi: "assinar PT só com a entrada do Nexus"): quem assina é a pessoa da sessão do Nexus, a
    conta Microsoft, sem o login do Fracttal. A senha de administrador não diz quem é: não assina."""
    assert logado.get("/os/_nexus/quem").get_json()["email"] == ""
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"], s["admin"], s["via"], s["ms_ate"] = True, False, "microsoft", time.time() + 3600
        s["usuario"] = {"email": "supervisora@exemplo.test", "nome": "Supervisora Campo", "perfil": ""}
    assert c.get("/os/_nexus/quem").get_json() == {"email": "supervisora@exemplo.test", "nome": "Supervisora Campo"}


def test_sem_email_na_entrada_nao_assina_e_volta_para_a_pt(banco, logado):
    """A senha de administrador não tem e-mail: a decisão não vai ao login do Fracttal (saiu em 20/11/2026), volta à PT
    dizendo o que fazer, e nada é gravado."""
    r = logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG})
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/campo/pt/PT-1")
    assert "entre com a sua conta Microsoft" in logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    assert "nexus_pt_decisoes" not in banco.workbooks


def test_decisao_gravada_no_banco_com_codigo_e_sem_nome(app, banco, logado):
    _entrar_no_fracttal(app, logado, _jwt())
    r = logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "negada", "motivo": "ok"})
    assert r.headers["Location"].endswith("/t/campo/pt/PT-1")          # "ok" não serve de motivo para negar
    assert "Escreva o motivo" in logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    r = logado.post("/os/_nexus/pt/PT-1/decidir",
                    data={"decisao": "negada", "motivo": "Sem bloqueio; ligar para fulano@exemplo.test ou 11 99999-0000"})
    assert r.headers["Location"].endswith("?gravada=1")
    # decisão 4 (11/10/2026): a aba é a fato_decisao_pt, com o código do ativo da linha no fim; a "decisoes" não existe
    linhas = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")
    assert len(linhas) == 1 and banco.linhas("nexus_pt_decisoes", "decisoes") == []
    d = linhas[0]
    # a assinatura entra depois do codigo_ativo (contrato com o App v257, 11/10/2026)
    assert list(d) == list(decisao_pt.CAB) and list(d)[-2:] == ["codigo_ativo", "assinatura"]
    assert d["pt"] == "PT-1" and d["decisao"] == "negada" and str(d["usina_id"]) == "1"
    assert d["codigo_ativo"] == "THPN-ALT100-INVR1"                    # o Código do ativo da linha no pt_app_campo
    assert d["decidida_por_hmac"] == codigo_da_pessoa(CHAVE, "sup@exemplo.test")
    assert "exemplo.test" not in json.dumps(d, default=str) and "99999" not in d["motivo"]
    html = logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    assert "no Nexus" in html and "/decidir" not in html               # decidida aqui: sem botões
    # o primeiro que decide vale
    logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG})
    assert "já tem decisão gravada pelo Nexus" in logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    assert len(banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")) == 1
    assert decisao_pt.da_pt("PT-1")["decisao"] == "negada"
    assert decisao_pt.da_pt("PT-1", "THPN-ALT100-INVR1")["decisao"] == "negada"


def _pt4_de_dois_equipamentos(banco):
    """A PT-4 com dois equipamentos esperando, cada um na sua linha (no banco real de 11/10/2026: 7 PT de mais de uma
    linha em 306, uma delas aguardando, com 2 linhas)."""
    inv2 = dict(_pt("PT-4", 2), **{"Código do ativo": "THPN-ALT100-INVR2", "Ativo": "Inversor 2"})
    _aba(banco, "pt_app_campo", "PT", [_pt("PT-1", 30), _pt("PT-2", 1), _pt("PT-3", 50, "de_acordo", 49),
                                       _pt("PT-4", 2), inv2])
    visao.limpar()


# o login do Fracttal pedido na linha do INVR2 da PT-4: a volta (`next`) leva a linha
ENTRAR_INVR2 = "/os/login?next=%2Fos%2F_nexus%2Fpt%2FPT-4%2Fvoltar%3Fativo%3DTHPN-ALT100-INVR2"


def test_pt_de_dois_equipamentos_tem_uma_decisao_por_linha(app, banco, logado):
    """Decisão 4 do Levi (11/10/2026): o App decide por linha (PT × ativo), e a decisão do Nexus também, com o
    codigo_ativo no banco. Sem dizer a linha, a PT de mais de um equipamento não se decide: pegar a 1ª seria chutar a
    qual equipamento a decisão vale (GR-4)."""
    _pt4_de_dois_equipamentos(banco)
    _entrar_no_fracttal(app, logado, _jwt())
    # a lista leva a linha no formulário e no link de cada uma
    html = logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    assert '<input type="hidden" name="codigo" value="THPN-ALT100-INVR2">' in html
    assert 'href="/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2"' in html
    # a tela da PT mostra a linha pedida, com as outras para trocar
    html = logado.get("/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2").get_data(as_text=True)
    assert "Esta PT tem 2 equipamentos, e cada um tem a sua decisão" in html and "<b>Inversor 2</b>" in html
    assert 'href="/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR1">Inversor 1</a>' in html
    assert '<input type="hidden" name="codigo" value="THPN-ALT100-INVR2">' in html
    # sem a linha (o formulário de antes): recusa e nada grava
    r = logado.post("/os/_nexus/pt/PT-4/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG})
    assert "PT-4 tem 2 equipamentos" in logado.get(r.headers["Location"]).get_data(as_text=True)
    assert "nexus_pt_decisoes" not in banco.workbooks
    # com a linha: grava aquela, com o codigo_ativo, e volta para ela
    r = logado.post("/os/_nexus/pt/PT-4/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "codigo": "THPN-ALT100-INVR2"})
    assert r.headers["Location"] == "/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2&gravada=1"
    linhas = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")
    assert [(d["pt"], d["codigo_ativo"], d["decisao"]) for d in linhas] == [("PT-4", "THPN-ALT100-INVR2", "de_acordo")]
    # a outra linha continua esperando a decisão dela; a mesma linha não se decide duas vezes
    html = logado.get("/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR1").get_data(as_text=True)
    assert 'action="/os/_nexus/pt/PT-4/decidir"' in html and "no Nexus" not in html
    logado.post("/os/_nexus/pt/PT-4/decidir",
                data={"decisao": "negada", "motivo": "falta o bloqueio", "codigo": "THPN-ALT100-INVR1"})
    logado.post("/os/_nexus/pt/PT-4/decidir", data={"decisao": "negada", "motivo": "de novo", "codigo": "THPN-ALT100-INVR2"})
    html = logado.get("/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2").get_data(as_text=True)
    assert "PT-4 (THPN-ALT100-INVR2) já tem decisão gravada pelo Nexus" in html
    linhas = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")
    assert [(d["codigo_ativo"], d["decisao"]) for d in linhas] == [("THPN-ALT100-INVR2", "de_acordo"),
                                                                   ("THPN-ALT100-INVR1", "negada")]
    assert decisao_pt.da_pt("PT-4", "THPN-ALT100-INVR1")["decisao"] == "negada"
    assert decisao_pt.da_pt("PT-4", "THPN-ALT100-INVR2")["decisao"] == "de_acordo"
    # equipamento que a PT não tem: recusa, nada grava
    logado.post("/os/_nexus/pt/PT-4/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "codigo": "THPN-OUTRO"})
    assert len(banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")) == 2


def test_a_volta_do_login_do_fracttal_traz_a_mesma_linha_da_pt(app, banco, logado):
    """Revisão adversarial de 11/10/2026: o `next` do login do Fracttal só levava o número da PT. Quem abria a linha do
    2º equipamento sem a sessão do Fracttal (token vencido, ou entrou no Nexus pela senha) e clicava De acordo voltava
    do login para a 1ª linha, com o código DELA no formulário: o clique seguinte decidia o outro equipamento, e o App
    aplicaria nele (num Não autorizo, pausaria a tarefa errada no Fracttal)."""
    import importlib
    from urllib.parse import parse_qs, urlsplit
    from nexus.torres.oscreator import ponte
    _pt4_de_dois_equipamentos(banco)
    # a tela da linha do INVR2: o link de entrar e o pedido da assinatura do técnico levam a linha
    html = logado.get("/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2").get_data(as_text=True)
    assert "/os/_nexus/pt/PT-4/assinatura-tecnico?ativo=THPN-ALT100-INVR2" in html
    assert logado.get("/os/_nexus/pt/PT-4/assinatura-tecnico?ativo=THPN-ALT100-INVR2").get_json()["entrar"] == ENTRAR_INVR2
    # a lista do HSEQ também pede a assinatura pela linha (o "entre com o seu login" de lá volta para ela)
    lista = logado.get("/t/hseq/apr-pt?modo=tabela").get_data(as_text=True)
    assert 'data-url="/os/_nexus/pt/PT-4/assinatura-tecnico?ativo=THPN-ALT100-INVR2"' in lista
    # sem e-mail na entrada (a senha de administrador), o De acordo da linha do INVR2 volta para a MESMA linha
    r = logado.post("/os/_nexus/pt/PT-4/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "codigo": "THPN-ALT100-INVR2"})
    assert r.status_code == 302 and r.headers["Location"] == "/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2"
    assert "nexus_pt_decisoes" not in banco.workbooks
    # o login do Fracttal da assinatura do técnico (a APR de antes do App) continua voltando à linha
    prox = parse_qs(urlsplit(ENTRAR_INVR2).query)["next"][0]
    assert prox == "/os/_nexus/pt/PT-4/voltar?ativo=THPN-ALT100-INVR2"
    # o formulário de login do OS Creator guarda o `next` inteiro, e o clone devolve a ele depois de entrar
    # (`_destino_local` aceita /os... com a consulta)
    assert f'name="next" value="{prox}"' in logado.get(ENTRAR_INVR2).get_data(as_text=True)
    clone = ponte.clone(app)
    with clone.test_request_context("/os/login"):
        assert importlib.import_module("os_web.rotas")._destino_local(prox) == prox
    # entrou: a volta abre a MESMA linha, com o código dela no formulário, e a decisão cai no INVR2
    _entrar_no_fracttal(app, logado, _jwt())
    r = logado.get(prox)
    assert r.headers["Location"] == "/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2"
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert '<input type="hidden" name="codigo" value="THPN-ALT100-INVR2">' in html
    assert '<input type="hidden" name="codigo" value="THPN-ALT100-INVR1">' not in html
    logado.post("/os/_nexus/pt/PT-4/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "codigo": "THPN-ALT100-INVR2"})
    linhas = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")
    assert [(d["pt"], d["codigo_ativo"], d["decisao"]) for d in linhas] == [("PT-4", "THPN-ALT100-INVR2", "de_acordo")]


def test_pt_de_mais_de_uma_linha_sem_a_linha_so_lista_os_equipamentos(app, banco, logado):
    """Revisão adversarial de 11/10/2026: sem `?ativo=`, ou com um código que a PT não tem, a tela abria calada a 1ª
    linha e o formulário mandava o código dela, por fora da recusa do `decidir` (sem a linha, a PT de mais de uma não se
    decide). Agora ela só lista os equipamentos para escolher; a PT de uma linha abre a dela."""
    _pt4_de_dois_equipamentos(banco)
    for url in ("/t/campo/pt/PT-4", "/t/campo/pt/PT-4?ativo=THPN-OUTRO", "/t/campo/pt/PT-4?ativo="):
        html = logado.get(url).get_data(as_text=True)
        assert "Escolha o equipamento" in html, url
        assert "/decidir" not in html and 'name="codigo"' not in html and "assinatura-tecnico" not in html, url
        assert 'href="/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR1">Inversor 1</a>' in html, url
        assert 'href="/t/campo/pt/PT-4?ativo=THPN-ALT100-INVR2">Inversor 2</a>' in html, url
    assert "esta PT não tem" in logado.get("/t/campo/pt/PT-4?ativo=THPN-OUTRO").get_data(as_text=True)
    # a volta do login sem a linha (o link de antes) cai na escolha, nunca na 1ª linha
    _entrar_no_fracttal(app, logado, _jwt())
    r = logado.get("/os/_nexus/pt/PT-4/voltar")
    assert r.headers["Location"] == "/t/campo/pt/PT-4"
    assert "/decidir" not in logado.get(r.headers["Location"]).get_data(as_text=True)
    # o aviso da recusa aparece na escolha (o formulário sem a linha volta para cá)
    r = logado.post("/os/_nexus/pt/PT-4/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG})
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert "PT-4 tem 2 equipamentos" in html and "Escolha o equipamento" in html
    assert "nexus_pt_decisoes" not in banco.workbooks
    # a PT de uma linha abre a dela, com ou sem a linha no endereço
    for url in ("/t/campo/pt/PT-1", "/t/campo/pt/PT-1?ativo=THPN-ALT100-INVR1"):
        html = logado.get(url).get_data(as_text=True)
        assert '<input type="hidden" name="codigo" value="THPN-ALT100-INVR1">' in html and "Escolha o equipamento" not in html


def test_quem_pediu_a_pt_nao_a_decide(app, banco, logado):
    """Revisão adversarial de 11/10/2026: o App (v257) não aplica a decisão de quem pediu a PT (regra do painel desde a
    1ª PT real, uma OS de 28/09 aprovada pelo próprio técnico, que também era administrador) e, como vale a 1ª decisão
    de cada linha, a de outra pessoa gravada depois também nunca seria aplicada. O Nexus gravava e dizia "salva": a linha
    ficava travada aqui e o técnico, esperando. Agora quem pediu não decide no Nexus, nem sendo administrador."""
    sup = codigo_da_pessoa(CHAVE, "supervisora@exemplo.test")
    # a Supervisora de Campo da região pediu a PT-5 no App com o próprio e-mail
    pedida = dict(_pt("PT-5", 2), **{"Solicitante (HMAC)": sup})
    _aba(banco, "pt_app_campo", "PT", [_pt("PT-1", 30), _pt("PT-2", 1), _pt("PT-3", 50, "de_acordo", 49), pedida])
    visao.limpar()
    p = visao.pt("PT-5")
    assert p["solicitante_hmac"] == sup                                  # o mesmo código que o App compara
    ok, porque = decisao_pt.pode_decidir(p, "supervisora@exemplo.test")
    assert ok is False and porque.startswith("Quem pediu a PT não a decide")
    assert decisao_pt.pode_decidir(p, "Supervisora@Exemplo.test", admin=True)[0] is False   # nem sendo administradora
    assert decisao_pt.pode_decidir(p, "beltrano@exemplo.test") == (True, "gestor de contrato")
    assert decisao_pt.pode_decidir(visao.pt("PT-1"), "supervisora@exemplo.test") == (True, "supervisor de campo")
    # pela tela (a sessão do Nexus é de administrador): recusa e nada grava
    _entrar_no_fracttal(app, logado, _jwt(email="supervisora@exemplo.test"), "supervisora@exemplo.test", "Supervisora")
    r = logado.post("/os/_nexus/pt/PT-5/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "codigo": "THPN-ALT100-INVR1"})
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert 'role="alert"><b>Quem pediu a PT não a decide' in html and 'action="/os/_nexus/pt/PT-5/decidir"' in html
    assert "nexus_pt_decisoes" not in banco.workbooks
    # o gestor de contrato decide a mesma linha depois: é a 1ª decisão dela, e o App a aplica
    _entrar_no_fracttal(app, logado, _jwt(email="beltrano@exemplo.test"), "beltrano@exemplo.test", "Gestor")
    logado.post("/os/_nexus/pt/PT-5/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "codigo": "THPN-ALT100-INVR1"})
    linhas = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")
    assert [(d["pt"], d["decidida_por_hmac"]) for d in linhas] == [("PT-5", codigo_da_pessoa(CHAVE, "beltrano@exemplo.test"))]


def test_a_aba_antiga_decisoes_nao_e_lida(app, banco, logado):
    """A aba `decisoes` de antes da decisão 4 nunca foi gravada (o livro não existe no banco, GET de 11/10/2026). Se uma
    linha aparecer nela (um Nexus velho decidindo antes do deploy), não vale: o radar a mostra como tabela nova."""
    _aba(banco, "nexus_pt_decisoes", "decisoes", [{"decidida_em": "2026-10-10T10:00:00Z", "pt": "PT-1",
                                                   "decisao": "negada", "motivo": "velha"}])
    visao.limpar()
    assert decisao_pt.decisoes() == [] and decisao_pt.da_pt("PT-1") is None
    html = logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    assert 'action="/os/_nexus/pt/PT-1/decidir"' in html and "no Nexus" not in html
    _entrar_no_fracttal(app, logado, _jwt())
    logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG, "codigo": "THPN-ALT100-INVR1"})
    assert [d["pt"] for d in banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")] == ["PT-1"]
    assert banco.linhas("nexus_pt_decisoes", "decisoes")[0]["motivo"] == "velha"    # ninguém a lê nem a regrava


def test_pt_ja_decidida_no_app_nao_recebe_decisao_e_outro_site_nao_decide(app, banco, logado):
    _entrar_no_fracttal(app, logado, _jwt())
    logado.post("/os/_nexus/pt/PT-3/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG})
    assert "já foi decidida no App" in logado.get("/t/campo/pt/PT-3").get_data(as_text=True)
    r = logado.post("/os/_nexus/pt/PT-2/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG},
                    headers={"Origin": "https://outro.site.test"})
    assert r.status_code == 403
    assert "nexus_pt_decisoes" not in banco.workbooks


def test_indicadores_da_ronda_filtram_a_tabela(banco, logado):
    """Levi, 05/10: "quero que esses botões sejam clicáveis e filtre a tabela"."""
    html = logado.get("/t/campo/rondas").get_data(as_text=True)
    # 08/10: o 7º indicador (nunca tiveram ronda) e a aba Sem ronda no lugar da Cobertura
    # juntos numa faixa desde 03/11/2026 ("no padrão de tudo junto"); a Sem ronda é o filtro cob
    faixa = html.split('class="cn-numeros cn-numeros--filtro rd-numeros">', 1)[1].split("</div>", 1)[0]
    # 12/11/2026 (a revisão de desenho): cinco, só do que foi feito; "nunca tiveram ronda" e "usina mais atrasada"
    # são pendência, e a pendência mora na Central de atenção
    assert faixa.count("<a href=") == 5
    assert 'href="?ind=qualidade"' in html and 'href="?cob=sem"' in html and 'href="?dur=curta"' in html
    # o filtro aplicado vira uma etiqueta com o × (03/11/2026, o modelo do Histórico do OS Creator Web)
    html = logado.get("/t/campo/rondas?ind=hoje").get_data(as_text=True)
    assert "Indicador: <b>só as de hoje</b>" in html and "Nenhuma ronda com esses filtros" in html   # nenhuma hoje
    html = logado.get("/t/campo/rondas?ind=qualidade").get_data(as_text=True)
    assert "Indicador: <b>qualidade abaixo de 85%</b>" in html and "Nenhuma ronda com esses filtros" in html   # todas com 90%
    html = logado.get("/t/campo/rondas?aba=cobertura&cob=sem").get_data(as_text=True)
    corpo = html.split('<section class="cn-painel">', 1)[1]           # sem a lista do Buscar por usina, que leva todas
    assert "Coração 1" in corpo and "Brodowski 1" not in corpo and "Mostrar: <b>Sem ronda nos últimos 30 dias</b>" in html
    html = logado.get("/t/campo/rondas?aba=cobertura&cob=atrasadas").get_data(as_text=True)
    assert "Coração 1" in html and "<td>Altair</td>" not in html
    html = logado.get("/t/campo/rondas?ind=duracao").get_data(as_text=True)
    assert "Indicador: <b>da mais longa para a mais curta</b>" in html


def test_motivo_de_ronda_sem_os_fala_do_tecnico():
    """Levi, 05/10: "não entendi essa observação, minha conta fracttal já está conectada"."""
    m = visao.motivo_sem_os("Não criada — Fracttal: Conecte sua conta Fracttal (Conectar conta Fracttal)")
    assert m == "OS não criada: o técnico não tinha conectado a conta Fracttal dele no App"
    assert "sessão vencida" in visao.motivo_sem_os("Não criada — Fracttal: Sessão Fracttal expirada — reconecte sua conta")
    assert "(Fulano de Tal)" in visao.motivo_sem_os("Não criada — responsável não resolvido no Fracttal para 'Fulano de Tal'")


def test_quem_ronda_por_cluster_com_pendentes_por_pessoa(banco):
    """Levi, 05/10: Quem ronda por cluster; clicando, as mesmas informações por pessoa, com as usinas pendentes de ronda.
    O cluster vem do cadastro com uma grafia só (SP Norte e SP NORTE são o mesmo)."""
    d = visao.rondas().dados
    cl = {c["cluster"]: c for c in visao.painel_rondas(d["todas"], d["cobertura"], 14, d["hoje"])["clusters"]}
    assert set(cl) == {"SP Norte", "SC Oeste"}
    sp, sc = cl["SP Norte"], cl["SC Oeste"]
    # Altair: ronda há 1 dia, mas a longa pendente; Brodowski: há 2 dias, em dia; Coração 1: nunca teve ronda
    assert (sp["usinas"], sp["pendentes"], sp["rondas"], sp["longas"], sp["usinas_rondadas"]) == (2, 1, 3, 0, 2)
    assert (sc["usinas"], sc["pendentes"], sc["rondas"], sc["tecnicos"]) == (1, 1, 0, 0)
    assert sp["equipes"] == ["SP Norte 01"] and sp["tecnicos"] == 1
    p = sp["pessoas"][0]
    assert (p["tecnico"], p["equipe"], p["rondas"], p["pendentes"]) == ("Fulano Souza", "SP Norte 01", 3, 1)
    assert visao.nome_cluster("rn  OESTE") == "RN Oeste" and visao.nome_cluster(None) == visao.SEM_CLUSTER


def test_filtro_por_cliente_conta_a_cobertura_pelas_usinas_do_cadastro(banco, logado):
    """Levi, 05/10: filtro por cliente e a cobertura das rondas das UFVs do cliente, com as mesmas usinas do registro
    mestre (o cadastro): Thopen tem Altair e Brodowski 1 mobilizadas, as duas com ronda."""
    cob = {c["usina"]: c["cliente"] for c in visao.rondas().dados["cobertura"]}
    assert cob == {"Altair": "Thopen", "Brodowski 1": "Thopen", "Coração 1": "Outro Cliente"}
    html = logado.get("/t/campo/rondas?cliente=Thopen").get_data(as_text=True)
    assert "cobertura das rondas: <b class=\"cn-t-ok\">100%</b>" in html
    assert "2 de 2 usinas mobilizadas do cliente" in html
    outro = logado.get("/t/campo/rondas?cliente=Outro+Cliente").get_data(as_text=True)
    assert "0 de 1 usinas mobilizadas do cliente" in outro


def test_historico_de_rondas_da_usina_com_sujidade_e_vegetacao(banco, logado):
    """Levi, 05/10: clicar no nome da usina abre o histórico de rondas com data, sujidade e vegetação."""
    d = visao.rondas().dados
    resp = {"500": {"sujidade": 4, "vegetacao": 2, "vala": "limpa", "sensores_sujos": ["piranômetro"]}}
    h = visao.historico_usina(d["todas"], resp, 1)
    assert [r["data"] for r in h] == [_dia(1), _dia(3)]                 # a mais recente primeiro
    assert (h[0]["sujidade"], h[0]["vegetacao"], h[0]["lida"]) == (4, 2, True)
    assert visao.historico_usina(d["todas"], {}, 3) == []               # Coração 1 nunca teve ronda
    html = logado.get("/t/campo/rondas").get_data(as_text=True)
    assert '/t/campo/rondas/usina/1"' in html                           # o nome da usina é o link do histórico
    pag = logado.get("/t/campo/rondas/usina/1").get_data(as_text=True)
    assert "Histórico de rondas" in pag and "Altair" in pag and "Thopen" in pag and "SP Norte" in pag
    assert pag.count('class="cn-pessoa"') == 2
    vazia = logado.get("/t/campo/rondas/usina/3").get_data(as_text=True)
    assert "Nenhuma ronda pelo App nos últimos 90 dias" in vazia and "Coração 1" in vazia


def test_grafico_do_historico_diz_os_quem_fez_e_quando(banco, logado, monkeypatch):
    """Levi, 06/10: no gráfico de evolução, passar o mouse no ponto mostra a OS, quem fez e o dia com a hora."""
    from nexus.campo import ronda_checklist
    monkeypatch.setattr(ronda_checklist, "respostas", lambda: {"500": {"sujidade": 4, "vegetacao": 2}})
    # a evolução dos últimos 30 dias (03/11/2026): as duas rondas da Altair (há 1 e 3 dias)
    pag = logado.get("/t/campo/rondas/usina/1").get_data(as_text=True)
    assert pag.count('class="cn-ponto"') == 2 and 'class="cn-dica"' in pag
    d1 = _dia(1)
    assert f'data-quando="{d1[8:10]}/{d1[5:7]}/{d1[:4]} às 07:00 (até 08:00)"' in pag
    assert 'data-os="500"' in pag and 'data-tec="Fulano Souza"' in pag and 'data-suj="4"' in pag


def test_ronda_sem_os_mostra_o_checklist_da_carga_unica(banco, logado):
    """06/10: a ronda sem OS (Brodowski, há 2 dias) tem as respostas no nexus_rondas_checklist; o histórico mostra."""
    _aba(banco, "nexus_rondas_checklist", "fato_checklist_ronda", [
        {"ronda_id": "x", "data_id": 1, "usina_id": 2, "inicio": f"{_dia(2)}T10:00:00.000Z", "sujidade": 3,
         "vegetacao": 5, "vala": "Obstruída", "ipoa_sujo": 1, "ghi_sujo": None, "albedo_sujo": 0}])
    visao.limpar()
    d = visao.rondas().dados
    h = visao.historico_usina(d["todas"], {}, 2)
    assert (h[0]["sujidade"], h[0]["vegetacao"], h[0]["vala"], h[0]["sensores_sujos"], h[0]["lida"]) ==         (3, 5, "Obstruída", ["IPOA"], True)
    assert visao.historico_usina(d["todas"], {}, 1)[0]["lida"] is False     # a com OS segue pelo texto da OS
    s = visao.sujidade_vegetacao(d["todas"], d["cobertura"], {}, 30, d["hoje"])
    assert [x["usina"] for x in s["linhas"]] == ["Brodowski 1"] and s["linhas"][0]["vegetacao"] == 5
    pag = logado.get("/t/campo/rondas/usina/2").get_data(as_text=True)
    assert 'cn-nivel-txt cn-nivel-txt--5">5<' in pag and "não lida" not in pag     # 08/10: só a cor da fonte


def test_eixo_de_datas_do_grafico_nao_encavala(banco, logado, monkeypatch):
    """06/10 (Crateús): com muitas rondas a data do eixo vai em meia fonte e, sem espaço, uma a cada tantos pontos;
    a última sempre aparece."""
    from nexus.campo import ronda_checklist
    base = visao.rondas().dados["todas"][0]
    # 80 rondas no mês de agora (a evolução vem por mês desde 03/11/2026), a mais recente primeiro, 3 por dia
    mes = visao._agora().strftime("%Y-%m")
    muitas = [dict(base, data=f"{mes}-{28 - i // 3:02d}", sujidade=3, vegetacao=2, lida=True, os=str(900 + i),
                   sensores_sujos=[], vala="") for i in range(80)]
    monkeypatch.setattr(visao, "historico_usina", lambda todas, resp, uid, validacoes=(): muitas)
    monkeypatch.setattr(ronda_checklist, "pedir_releitura", lambda app=None: None)
    pag = logado.get("/t/campo/rondas/usina/1").get_data(as_text=True)
    datas = pag.count('class="eixo data"')
    assert 20 <= datas <= 32 and pag.count('class="cn-ponto"') == 80      # 80 pontos, ~30 datas
    assert f'class="eixo data" text-anchor="middle">28/{mes[5:7]}<' in pag     # a mais recente


def test_fotos_da_ronda_separam_sujidade_e_vegetacao(banco, logado, monkeypatch):
    """Levi, 06/10: o botão Fotos do histórico traz os anexos da OS separando sujidade e vegetação; a miniatura abre a
    foto, que o Nexus baixa e entrega (o link assinado do Fracttal não vai para o navegador)."""
    from nexus.campo import nota_fracttal, ronda_fotos
    anexos = [{"description": "Ronda 2026-10-06 — Thopen - Altair 1 - SP · qualidade 100%", "value": "https://s3/a.jpg?x=1"},
              {"description": "Sujidade dos módulos — 4", "value": "https://s3/b.jpg?x=1"},
              {"description": "Altura da vegetação — 2", "value": "https://s3/c.jpeg?x=1"},
              {"description": "Sujidade da vala de drenagem — parcial", "value": "https://s3/d.png?x=1"},
              {"description": "Relatório", "value": "https://s3/e.pdf?x=1"}]
    pedidos = []
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: pedidos.append(os_) or anexos)
    monkeypatch.setattr(ronda_fotos, "_baixar", lambda url: b"IMG:" + url.encode())
    ronda_fotos.limpar()
    try:
        g = {x["chave"]: [f["resposta"] for f in x["fotos"]] for x in ronda_fotos.grupos(500)}
        assert g == {"sujidade": ["4"], "vegetacao": ["2"], "outras": ["", "parcial"]}     # o PDF fica fora
        tipos = {tp["chave"]: [f["rotulo"] for f in tp["fotos"]] for tp in ronda_fotos.grupos(500)[2]["tipos"] if tp["fotos"]}
        assert tipos == {"vala": ["Vala"], "capa": ["Capa"]}                    # as demais, por tipo, com o nome curto
        html = logado.get("/t/campo/rondas/os/500/fotos").get_data(as_text=True)
        assert "Sujidade dos módulos" in html and "Vegetação" in html and "s3/" not in html
        # as demais, por tipo e já abertas (05/11/2026, Levi: "Ao clicar na ronda tire esse 'demais fotos' quero tudo
        # expandido"): sem o recolhido, cada tipo com o título no mesmo nível de Sujidade e Vegetação
        assert "cn-fotos-demais" not in html and "Demais fotos" not in html and "<details" not in html
        assert '<h3>Vala de drenagem <span class="mudo">1</span></h3>' in html
        # a etiqueta da resposta fica dentro da foto, e a legenda embaixo dela, sem se cobrirem ("O texto não está
        # encaixando onde deveria encaixar, conserte!")
        vala = html.split("Vala de drenagem", 1)[1]
        cartao = vala[vala.index('<a class="cn-foto cn-foto--legenda"'):vala.index("</a>")]
        assert cartao.index('<span class="cn-foto-img"><img') < cartao.index('<span class="cn-foto-resp">parcial</span>')             < cartao.index("</span>", cartao.index("cn-foto-resp")) < cartao.index('<span class="cn-foto-rotulo">Vala</span>')
        r = logado.get("/t/campo/rondas/os/500/foto/1")
        assert r.mimetype == "image/jpeg" and r.data == b"IMG:https://s3/b.jpg?x=1"
        assert logado.get("/t/campo/rondas/os/500/foto/9").status_code == 404
        import io

        from PIL import Image
        png = io.BytesIO()
        Image.new("RGB", (1280, 1700), (90, 120, 60)).save(png, "PNG")
        monkeypatch.setattr(ronda_fotos, "_baixar", lambda url: png.getvalue())
        ronda_fotos.limpar()
        mini = logado.get("/t/campo/rondas/os/500/foto/3?mini=1")
        assert mini.mimetype == "image/jpeg" and max(Image.open(io.BytesIO(mini.data)).size) == 240
        assert not ronda_fotos._EM_CURSO                            # nada ficou esperando (06/10: 60 s preso)
        assert pedidos == ["500", "500"]                       # a lista fica guardada (o limpar acima zera)
        # as fotos vêm na barra lateral da ronda (03/11/2026), pelo pedaço do detalhe
        pag = logado.get("/t/campo/rondas/usina/1").get_data(as_text=True)
        assert 'data-detalhe="/t/campo/rondas/usina/1/ronda?os=500' in pag and 'class="cn-caixa-foto"' in pag
        det = logado.get(f"/t/campo/rondas/usina/1/ronda?os=500&data={_dia(1)}").get_data(as_text=True)
        assert 'data-fotos-url="/t/campo/rondas/os/500/fotos"' in det
    finally:
        ronda_fotos.limpar()


def _entra_fracttal(cliente, monkeypatch, email, nome):
    """O login do Fracttal sem o Fracttal: a conta que ele devolveria e o cookie do OS Creator."""
    from nexus.auth import fracttal
    monkeypatch.setattr(fracttal, "entrar", lambda app, e, s: {"email": email, "nome": nome, "perfil": "Supervisor",
                                                                  "cookie": ("os_sessao", "valor-assinado", 3600)})
    return cliente.post("/entrar", data={"email": email, "senha": "x"})


def test_supervisor_de_campo_que_entra_pelo_fracttal_ja_vem_na_regiao_dele(banco, cliente, monkeypatch):
    """Levi, 06/10: "Quando um supervisor logar, o filtro supervisor já fica para a pessoa automaticamente, mas ela pode
    mudar o filtro se quiser". Estrutura de O&M de 10/2026: o Supervisor de Campo entra na região dele (achado no
    cadastro pelo e-mail do Fracttal)."""
    r = _entra_fracttal(cliente, monkeypatch, "Supervisora@Exemplo.test".lower(), "Supervisora C.")
    assert r.status_code == 302
    with cliente.session_transaction() as s:
        assert s["supervisor_padrao"] == {"pessoa_id": 92, "nome": "Supervisora Campo", "papel": "supervisor_campo",
                                          "regioes": ["Sudeste 03"]}
        assert s["usuario"]["nome"] == "Supervisora C." and not s.get("admin")
    html = cliente.get("/t/campo/rondas?aba=sem&cob=nunca").get_data(as_text=True)
    tabela = html.split('<section class="cn-painel">', 1)[1]          # (a lista do Buscar por usina leva todas)
    assert '<option value="Sudeste 03" selected>' in html and "Coração 1" not in tabela     # Coração é da Sul 01
    todas = cliente.get("/t/campo/rondas?aba=sem&cob=nunca&regiao_campo=*").get_data(as_text=True)
    assert "Coração 1" in todas                                                             # pode trocar
    assert "Supervisora C." in html                                                         # quem entrou, no topo


def test_gestor_de_contrato_entra_nas_usinas_dele_e_coordenador_ve_tudo(banco, cliente, monkeypatch):
    # o "supervisor" de antes é, na prática, o gestor de contrato: entra filtrado nas usinas dele
    _entra_fracttal(cliente, monkeypatch, "beltrano@exemplo.test", "Beltrano S.")
    with cliente.session_transaction() as s:
        assert s["supervisor_padrao"] == {"pessoa_id": 90, "nome": "Beltrano Supervisor", "papel": "gestor",
                                          "gestor": "Beltrano Supervisor"}
    html = cliente.get("/t/campo/rondas?aba=sem&cob=nunca").get_data(as_text=True)
    assert '<option value="Beltrano Supervisor" selected>' in html
    assert "Coração 1" not in html.split('<section class="cn-painel">', 1)[1]
    # o coordenador vê todas as regiões (sem filtro)
    _entra_fracttal(cliente, monkeypatch, "coordenador@exemplo.test", "Coordenador C.")
    with cliente.session_transaction() as s:
        assert s["supervisor_padrao"]["papel"] == "coordenador" and s["supervisor_padrao"]["regioes"] == ["Sudeste 03", "Sul 01"]
    assert "Coração 1" in cliente.get("/t/campo/rondas?aba=sem&cob=nunca").get_data(as_text=True)


def test_quem_nao_tem_papel_entra_sem_filtro(banco, cliente, monkeypatch):
    _entra_fracttal(cliente, monkeypatch, "tecnico@exemplo.test", "Fulano de Tal")
    with cliente.session_transaction() as s:
        assert s["logado"] and "supervisor_padrao" not in s
    assert visao.pessoa_do_login("", "Ciclano Chefe") == 91                         # sem e-mail, pelo nome (único)
    assert visao.pessoa_do_login("ciclano.chefe@gridco.test", "C. Chefe") == 91      # pelo nome do e-mail
    assert visao.pessoa_do_login("outra.pessoa@gridco.test", "Outra Pessoa") is None
    assert visao.papel_no_campo("ciclano.chefe@gridco.test", "C. Chefe")["papel"] == "gestor"
    assert visao.papel_no_campo("outra.pessoa@gridco.test", "Outra Pessoa") == {}


def test_tela_do_campo_volta_na_hora_e_se_renova_sozinha(banco, logado, monkeypatch):
    """Levi, 06/10: "O carregamento das abas está sendo muito lento... O certo seria carregar e ficar carregado no
    cache!". A cópia vencida volta na hora e a conta se refaz por trás (nos testes, na mesma chamada)."""
    monkeypatch.setattr(visao, "LIVRO_S", 0)
    antes = visao.rondas()
    n = len(antes.dados["todas"])
    _aba(banco, "rondas_app_campo", "OS de ronda", [_ronda(_dia(1)), _ronda(_dia(2)), _ronda(_dia(3)), _ronda(_dia(4))])
    assert visao.rondas() is antes                                    # dentro dos 5 min: a mesma cópia
    antes.lido_em -= visao.TTL_S + 1                                  # venceu
    assert visao.rondas() is antes                                    # volta na hora a cópia que havia...
    depois = visao.rondas()
    assert depois is not antes and len(depois.dados["todas"]) == 4 != n   # ...e a nova já está pronta


# ── contrato com o App v257 (prova de 11/10/2026): a decisão assinada e a recusa do App ─────────────────────────────
def test_a_decisao_sai_assinada_com_a_mesma_conta_do_app(app, banco, logado):
    """Na prova, o App v257 leu as 2 decisões do Nexus e não aplicou nenhuma ("nao_assinadas"): o livro é lido por GET
    público, e só a chave da pessoa prova que a linha saiu do Nexus. A conta aqui é escrita à mão, como o App faz."""
    import hashlib, hmac
    _entrar_no_fracttal(app, logado, _jwt())
    logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "negada", "motivo": "falta   o bloqueio"})
    d = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")[0]
    assert "assinatura" in decisao_pt.CAB and decisao_pt.CAB[-1] == "assinatura"
    txt = "|".join(("decisao_pt", d["pt"], d["codigo_ativo"] or "", str(d["os"]), d["decisao"], d["decidida_em"],
                    d["decidida_por_hmac"], " ".join(str(d["motivo"]).split())))
    assert d["assinatura"] == hmac.new(CHAVE.encode(), txt.encode(), hashlib.sha256).hexdigest()
    assert decisao_pt.assinatura(d, "") == ""                  # sem chave nada confere


def test_a_recusa_do_app_aparece_e_libera_uma_nova_decisao(app, banco, logado):
    """v257: o App escreve no pt_app_campo "Decisão do Nexus" = recusada, a hora da decisão a que respondeu e o porquê.
    Antes a linha ficava travada aqui ("já tem decisão gravada pelo Nexus") e só o painel do App a decidia."""
    _entrar_no_fracttal(app, logado, _jwt())
    logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG})
    d1 = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")[0]
    recusa = {"Decisão do Nexus": "recusada", "Decisão do Nexus em": d1["decidida_em"],
              "Motivo da recusa": "decisão com mais de 7 dias"}
    _aba(banco, "pt_app_campo", "PT", [dict(_pt("PT-1", 30), **recusa), _pt("PT-2", 1)])
    visao.limpar()
    html = logado.get("/t/campo/pt/PT-1").get_data(as_text=True)
    assert "O App não aplicou a decisão anterior do Nexus" in html and "decisão com mais de 7 dias" in html
    assert 'action="/os/_nexus/pt/PT-1/decidir"' in html
    import time; time.sleep(1.1)                                # a nova decisão é mais nova que a recusada
    logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "negada", "motivo": "agora sem o bloqueio"})
    linhas = banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")
    assert [x["decisao"] for x in linhas] == ["de_acordo", "negada"]
    # a decisão nova é mais nova que a recusa: a linha volta a ficar decidida até o App responder de novo
    logado.post("/os/_nexus/pt/PT-1/decidir", data={"decisao": "de_acordo", "assinatura_png": ASSINATURA_PNG})
    assert len(banco.linhas("nexus_pt_decisoes", "fato_decisao_pt")) == 2


def test_quem_pediu_a_pt_nao_decide_nem_com_outro_email(app):
    """README da v257: o App só compara o HMAC do e-mail; quem tem um e-mail no Microsoft e outro no Fracttal passava."""
    class B:
        def pessoa_do_login(self, email, nome):
            return 42
    with app.test_request_context():
        pode, porque = decisao_pt.pode_decidir({"solicitante_hmac": "", "solicitante_pessoa_id": 42},
                                               "outro@exemplo.test", "Fulano", admin=True, b=B())
    assert pode is False and porque == decisao_pt.QUEM_PEDIU


def test_foto_de_os_que_nao_e_de_ronda_nao_vai_ao_fracttal(banco, logado, monkeypatch):
    """Achado 4 da auditoria de 08/11/2026: a rota aceitava qualquer número de OS e cada um novo gastava um pedido da
    cota do Fracttal da empresa. Só as OS que as rondas conhecem abrem os anexos; as listas guardadas são podadas."""
    from nexus.campo import nota_fracttal, ronda_fotos
    pedidos = []
    monkeypatch.setattr(nota_fracttal, "anexos_da_os", lambda os_, ler=None: pedidos.append(os_) or [])
    ronda_fotos.limpar()
    try:
        assert logado.get("/t/campo/rondas/os/999999/fotos").status_code == 404
        assert logado.get("/t/campo/rondas/os/999999/foto/0").status_code == 404
        assert pedidos == []
        assert logado.get("/t/campo/rondas/os/500/fotos").status_code == 200       # a ronda conhecida segue abrindo
        assert pedidos == ["500"]
        ronda_fotos._LISTAS["velha"] = (0.0, [])
        ronda_fotos._PREPARADAS["velha"] = 0.0
        ronda_fotos.anexos(501)
        ronda_fotos.preparar(501, lambda f: None)
        assert "velha" not in ronda_fotos._LISTAS and "velha" not in ronda_fotos._PREPARADAS
    finally:
        ronda_fotos.limpar()
