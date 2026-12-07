"""As regras puras do checklist do serviço de zeladoria (07/12/2026; desenho em
`docs/superpowers/specs/2026-12-07-checklist-servico-zeladoria-design.md`): a cópia do tema, os dois momentos, o tipo de
cada resposta e a foto só com avaria."""
import pytest

from nexus.sso import checklist as K

# o formato do `solic_spec.subtarefas` do OS Creator (o que a Nova solicitação manda ao Fracttal)
TEMA = [
    {"description": "Informe a data e a hora de início da inspeção inicial", "id_task_form_item_type": 1,
     "is_required": True, "attachments_required": False},
    {"description": "Os módulos da área foram inspecionados antes do início?", "id_task_form_item_type": 2,
     "is_required": True, "attachments_required": True},
    {"description": "Quantos módulos já apresentavam danos? Identifique", "id_task_form_item_type": 1,
     "is_required": True, "attachments_required": True},
    {"description": "Quantos outros ativos com danos?", "id_task_form_item_type": 3, "is_required": True,
     "attachments_required": True},
    {"description": "Verifique o estado dos módulos", "id_task_form_item_type": 4, "is_required": True,
     "attachments_required": True},
    {"description": "Estado da cerca", "id_task_form_item_type": 7, "is_required": False, "attachments_required": False,
     "dropdown_options": [{"description": "Inteira"}, {"description": "Rompida"}]},
    {"description": "Descreva a atividade realizada", "id_task_form_item_type": 1, "is_required": True,
     "attachments_required": False},
    {"description": "Registro fotográfico da atividade", "id_task_form_item_type": 1, "is_required": True,
     "attachments_required": True},
    {"description": "Ficou alguma pendência? Se sim, descreva", "id_task_form_item_type": 1, "is_required": False,
     "attachments_required": False},
]
BASE = ["Descreva a atividade realizada", "Registro fotográfico da atividade", "Ficou alguma pendência? Se sim, descreva"]
FOTO = {"name": "a.jpg", "url": "https://x.test/storage/v1/object/public/diario-midia/osg/S1/checklist/a.jpg",
        "path": "osg/S1/checklist/a.jpg"}


def _ck():
    return K.do_tema("modulos_pre", "Módulos — inspeção inicial (pré-lavagem)", TEMA, BASE)


def test_a_copia_do_tema_separa_a_inspecao_inicial_do_fechamento():
    ck = _ck()
    assert ck["tema"] == "modulos_pre" and ck["nome"].startswith("Módulos")
    assert [i["momento"] for i in ck["itens"]] == ["inicial"] * 6 + ["final"] * 3
    assert [i["tipo"] for i in ck["itens"][:6]] == ["texto", "simnao", "texto", "num", "verif", "lista"]
    assert ck["itens"][5]["opcoes"] == ["Inteira", "Rompida"] and ck["itens"][2]["foto"] is True
    assert ck["itens"][8]["obrig"] is False and ck["respostas"] == {} and ck["inicial_em"] is None


def test_tema_sem_item_nao_vira_checklist():
    assert K.do_tema("x", "X", [], BASE) is None


@pytest.mark.parametrize("valor, quer", [("Sem danos", False), ("sem dano nenhum", False), ("Nenhum", False),
                                         ("0", False), ("Não", False), ("N/A", False),
                                         ("3 módulos trincados no tracker 12", True), ("", False)])
def test_texto_sem_avaria(valor, quer):
    item = {"tipo": "texto", "foto": True}
    assert K.foto_obrigatoria(item, valor) is quer


def test_foto_obrigatoria_por_tipo():
    assert K.foto_obrigatoria({"tipo": "num", "foto": True}, "2") is True
    assert K.foto_obrigatoria({"tipo": "num", "foto": True}, "0") is False
    assert K.foto_obrigatoria({"tipo": "verif", "foto": True}, "3") is True       # Falhou
    assert K.foto_obrigatoria({"tipo": "verif", "foto": True}, "1") is False      # Aprovado
    assert K.foto_obrigatoria({"tipo": "simnao", "foto": True}, "2") is False     # Sim/Não: a foto é opcional
    assert K.foto_obrigatoria({"tipo": "num", "foto": False}, "9") is False       # o item sem foto no tema


def _respostas(**mais):
    r = {"0": {"valor": "07/12/2026 07:30"}, "1": {"valor": "1"}, "2": {"valor": "Sem danos"},
         "3": {"valor": "2", "fotos": [FOTO]}, "4": {"valor": "1"}, "5": {"valor": ""}}
    r.update(mais)
    return r


def test_valida_a_inspecao_inicial():
    ok = K.validar(_ck(), "inicial", _respostas())
    assert sorted(ok) == ["0", "1", "2", "3", "4", "5"] and ok["3"]["fotos"] == [FOTO] and ok["5"]["valor"] == ""


@pytest.mark.parametrize("mexe, frase", [
    ({"1": {"valor": ""}}, "Responda"),                                      # obrigatório vazio
    ({"1": {"valor": "talvez"}}, "Sim, Não ou N/A"),                         # fora da lista
    ({"3": {"valor": "dois"}}, "número"),                                    # número que não é número
    ({"3": {"valor": "2"}}, "foto"),                                         # 2 danos sem foto
    ({"4": {"valor": "2"}}, "foto"),                                         # Alerta sem foto
    ({"2": {"valor": "1 módulo trincado"}}, "foto"),                         # texto com dano sem foto
    ({"5": {"valor": "Torta"}}, "da lista"),                                 # lista fora das opções
    ({"3": {"valor": "2", "fotos": [FOTO] * 11}}, "10 fotos"),               # foto demais
])
def test_recusas_da_inspecao(mexe, frase):
    with pytest.raises(K.Invalido) as e:
        K.validar(_ck(), "inicial", _respostas(**mexe))
    assert frase in e.value.frase


def test_foto_de_outro_lugar_nao_entra():
    fora = {"name": "x.jpg", "url": "https://malicioso.test/x.jpg", "path": "x.jpg"}
    with pytest.raises(K.Invalido):
        K.validar(_ck(), "inicial", _respostas(**{"3": {"valor": "2", "fotos": [fora]}}), aceita=lambda u: False)


def test_o_fechamento_e_o_texto_final():
    ok = K.validar(_ck(), "final", {"6": {"valor": "Lavagem de toda a usina"}, "7": {"valor": "Ver fotos",
                                                                                     "fotos": [FOTO]}})
    assert sorted(ok) == ["6", "7", "8"] and ok["8"]["valor"] == ""
    ck = _ck()
    ck["respostas"].update(ok)
    assert K.texto_final(ck) == "Lavagem de toda a usina"
    with pytest.raises(K.Invalido):                                          # o registro fotográfico pede foto
        K.validar(_ck(), "final", {"6": {"valor": "ok"}, "7": {"valor": "Ver fotos"}})


def test_respostas_para_o_fracttal():
    ck = _ck()
    ck["respostas"].update(K.validar(ck, "inicial", _respostas()))
    ck["respostas"].update(K.validar(ck, "final", {"6": {"valor": "Feito"}, "7": {"valor": "Fotos", "fotos": [FOTO]}}))
    subs, resp = K.para_o_fracttal(ck)
    assert [s["id_task_form_item_type"] for s in subs] == [1, 2, 1, 3, 4, 7, 1, 1, 1]
    assert all(s["attachments_required"] is False and s["is_required"] is False for s in subs)
    assert subs[5]["dropdown_options"] == [{"description": "Inteira"}, {"description": "Rompida"}]
    assert resp == ["07/12/2026 07:30", "1", "Sem danos", "2", "1", "", "Feito", "Fotos", ""]
    assert K.rotulo(ck["itens"][1], "1") == "Sim" and K.rotulo(ck["itens"][4], "3") == "Falhou"


def test_as_fotos_que_faltam_levar():
    ck = _ck()
    ck["respostas"].update(K.validar(ck, "inicial", _respostas()))
    assert K.fotos_pendentes(ck) == [(3, 0, FOTO)]
    ck["respostas"]["3"]["fotos"][0]["na_os"] = True
    assert K.fotos_pendentes(ck) == []


def test_o_nome_da_foto_na_os_diz_o_item():
    """A OS concluída não aceita foto na subtarefa: a foto vai aos anexos da OS com o item no nome (o nome é sempre o
    mesmo, para o 2º envio reconhecer a que já foi)."""
    item = {"i": 2, "desc": "Quantos módulos já apresentavam danos? Identifique"}
    assert K.nome_na_os(item, 0, {"name": "IMG 1.JPEG", "path": "osg/S1/checklist/x.JPEG"}) ==         "item-03-quantos-modulos-ja-apresentavam-danos-foto-1.jpeg"
    assert K.nome_na_os({"i": 0, "desc": "?!"}, 4, {"path": "osg/S1/checklist/x"}) == "item-01-foto-5.jpg"
    assert K.nome_na_os({"i": 9, "desc": "Registro"}, 0, {"path": "x.exe"}).endswith("-foto-1.jpg")


@pytest.mark.parametrize("servico, nome", [("rocagem", "Vegetação — inspeção inicial (pré-roçagem)"),
                                           ("poda_quimica", "Poda química — inspeção inicial (pré-aplicação)"),
                                           ("limpeza_modulos", "Módulos — inspeção inicial (pré-lavagem)"),
                                           ("outro", None)])
def test_o_tema_automatico_pela_atividade(servico, nome):
    temas = [{"chave": "vegetacao", "nome": "Vegetação — roçagem e supressão"},
             {"chave": "veg_pre", "nome": "Vegetação — inspeção inicial (pré-roçagem)"},
             {"chave": "poda_pre", "nome": "Poda química — inspeção inicial (pré-aplicação)"},
             {"chave": "mod_pre", "nome": "Módulos — inspeção inicial (pré-lavagem)"},
             {"chave": "inversor", "nome": "Inversor — inspeção"}]
    t = K.tema_da_atividade(temas, servico)
    assert (t["nome"] if t else None) == nome
