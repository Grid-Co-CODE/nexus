"""O cartão dos pedidos presos diz o que é urgência e o que já passou (03/12/2026).

O caso: o Raio-X da madrugada de 03/12/2026 mostrava em vermelho, e o alto da página dizia "Gargalo agora", por causa de
"Travou 1 vez em 24 h": um pedido das 18:53 da véspera, que durou 1 min 29 s e já tinha acabado havia horas. O Levi:
"como é que pode ter um pedido preso desde 6 horas da noite?" e "pra gente saber o que é urgência e o que não é". Agora o
cartão tem três graus, com a palavra e a cor:
- Urgente (vermelho): há pedido preso, ou a fila travada, AGORA;
- Atenção (amarelo): travou (a fila encheu) na última hora, ou 3 ou mais pedidos presos na última hora;
- Já passou (azul, informativo): o resto das 24 h; não muda o alto do Raio-X."""
import time

import pytest

from nexus.casca import presos, raio_x


def _ep(fim_ha_s, fila_cheia=False, duracao_s=90):
    fim = time.time() - fim_ha_s
    pedido = {"metodo": "GET", "caminho": "/os/os/<n>/anexos", "terminou": True, "espera_s": duracao_s,
              "quem": "OS Creator", "como": "esperando outra thread", "onde": "os_web/rotas.py:240 os_anexos_contagem"}
    return {"inicio": fim - duracao_s, "fim": fim, "fim_visto": fim, "max_presos": 1, "max_ocupadas": 3, "threads": 32,
            "fila_cheia": fila_cheia, "pedidos": [pedido]}


@pytest.fixture
def estado(app):
    e = presos._Estado(32, None)
    app.extensions[presos.CHAVE] = e
    yield e
    app.extensions.pop(presos.CHAVE, None)


def _c(app):
    with app.app_context():
        return presos.cartao(app)


def test_o_travamento_de_ontem_ja_passou(app, estado):
    estado.historico.append(_ep(fim_ha_s=8 * 3600, fila_cheia=True))
    c = _c(app)
    assert c["urgencia"] == "passou" and c["palavra"] == "Já passou" and c["classe"] == "info"
    assert "Travou 1 vez em 24 h" in c["rotulo"]


def test_o_pedido_preso_isolado_ja_passou_mesmo_recente(app, estado):
    """Um pedido preso sem a fila cheia só a pessoa dele sentiu: informativo, mesmo de 10 min atrás."""
    estado.historico.append(_ep(fim_ha_s=600))
    assert _c(app)["urgencia"] == "passou"


def test_travou_na_ultima_hora_e_atencao(app, estado):
    estado.historico.append(_ep(fim_ha_s=20 * 60, fila_cheia=True))
    c = _c(app)
    assert c["urgencia"] == "atencao" and c["palavra"] == "Atenção" and c["classe"] == "alerta"


def test_tres_presos_na_ultima_hora_e_atencao(app, estado):
    estado.historico.extend([_ep(fim_ha_s=50 * 60), _ep(fim_ha_s=30 * 60), _ep(fim_ha_s=5 * 60)])
    c = _c(app)
    assert c["urgencia"] == "atencao" and "3 pedidos presos na última hora" in c["rotulo"]


def test_dois_presos_na_hora_ainda_ja_passou(app, estado):
    estado.historico.extend([_ep(fim_ha_s=50 * 60), _ep(fim_ha_s=5 * 60), _ep(fim_ha_s=2 * 3600)])
    assert _c(app)["urgencia"] == "passou"


def test_o_travamento_de_mais_de_uma_hora_nao_e_atencao(app, estado):
    estado.historico.append(_ep(fim_ha_s=61 * 60, fila_cheia=True))
    assert _c(app)["urgencia"] == "passou"


def test_preso_agora_e_urgente(app, estado):
    seq = estado.entrar({"REQUEST_METHOD": "GET", "PATH_INFO": "/os/os/1/anexos"})
    estado.em_curso[seq].update(inicio=time.monotonic() - 45, inicio_epoca=time.time() - 45)
    estado.olhar()
    c = _c(app)
    estado.sair(seq)
    assert c["urgencia"] == "urgente" and c["palavra"] == "Urgente" and c["classe"] == "critico"
    assert "agora" in c["rotulo"]


def test_nenhum_e_nada(app, estado):
    c = _c(app)
    assert c["urgencia"] == "nada" and c["palavra"] == "" and c["classe"] == "ok"


def test_ja_passou_nao_muda_o_alto_do_raio_x(app, estado):
    estado.historico.append(_ep(fim_ha_s=8 * 3600, fila_cheia=True))
    p = raio_x.parecer([], 32, None, None, _c(app), ())
    assert p["tom"] == "ok" and p["titulo"] == "Tudo respondendo"


def test_atencao_e_urgente_mudam_o_alto(app, estado):
    estado.historico.append(_ep(fim_ha_s=10 * 60, fila_cheia=True))
    p = raio_x.parecer([], 32, None, None, _c(app), ())
    assert p["tom"] == "alerta" and any("Atenção" in t for _tom, t in p["itens"])


def test_a_pagina_mostra_a_palavra_e_a_cor(app, logado, estado):
    estado.historico.append(_ep(fim_ha_s=8 * 3600, fila_cheia=True))
    html = logado.get("/t/base/raio-x").get_data(as_text=True)
    assert "cad-aviso--info" in html and "<strong>Já passou.</strong>" in html
