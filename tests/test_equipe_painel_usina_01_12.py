"""O painel da usina no Mapa de equipe › Usinas (01/12/2026; a 2ª parte do redesenho de 26/11/2026).

O clique na usina abre, no lugar da lista, o Agora do COS, as ocorrências abertas, o aviso do INMET, a chuva agora e os
técnicos mais perto. As decisões do Levi (01/12/2026, por pergunta): só a posição de HOJE e os 5 mais perto; a chuva pelo
maior valor do radar a até 5 km, na régua padrão em dBZ; o registro da LGPD grava ao abrir o painel.

Tudo inventado: as pessoas, as usinas e os blocos do radar (feitos aqui com o Pillow); nada vai à rede."""
import io
import json
import math
import re
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image
from test_equipe_tela import (AGORA, ANDANDO, DIGITOS, EMAIL, FORA, NA_USINA, NOME, OUTRO, PCM,  # noqa: F401
                              SEM_PERMISSAO, SEM_POSICAO, SEM_SINAL, USINA_A, USINA_B, _acessos, _entrar, _receber,
                              banco, clima_das_usinas, pontos, relogio, setor)

from nexus.campo.equipe import chuva as CH
from nexus.torres.campo import equipe_tela as ET

# ── a chuva no ponto (o radar lido pela tabela cor → dBZ) ─────────────────────────────────────────────────────────────
PONTO = (-16.6, -49.19)                 # em Goiás: ~1,17 km por pixel no zoom 7


def _cor(dbz: int) -> tuple:
    """A cor da chuva da tabela para um dBZ (a mesma que o radar pinta)."""
    return next(c for c, d in CH.DBZ_DA_COR.items() if d == dbz and c[3] == 255 and c[:3] != (255, 255, 255))


def _blocos(ecos: dict, centro=PONTO) -> dict:
    """{(x, y) do bloco: o PNG} com os pixels globais pedidos pintados: `ecos` = {(gx, gy): dBZ}. Os blocos do raio do
    `centro` existem todos, mesmo vazios (o radar manda o bloco transparente onde não chove)."""
    imgs = {b: Image.new("RGBA", (256, 256), (0, 0, 0, 0)) for b in CH.blocos_do_raio(*centro)}
    for (gx, gy), dbz in ecos.items():
        b = (gx // 256, gy // 256)
        imgs.setdefault(b, Image.new("RGBA", (256, 256), (0, 0, 0, 0))).putpixel((gx % 256, gy % 256), _cor(dbz))
    out = {}
    for b, im in imgs.items():
        buf = io.BytesIO()
        im.save(buf, "PNG")
        out[b] = buf.getvalue()
    return out


def _pixel(lat, lon):
    gx, gy = CH.pixel_global(lat, lon)
    return int(gx), int(gy)


def test_a_cor_do_radar_vira_dbz_pela_tabela():
    """A API pública da RainViewer devolve sempre o esquema Universal Blue (medido em 01/12/2026: o esquema pedido é
    ignorado), e todo pixel de um bloco com chuva casou com a tabela pública dela. As cores da escala do mapa."""
    assert CH.DBZ_DA_COR[(0, 163, 224, 255)] == 20          # azul: fraca
    assert CH.DBZ_DA_COR[(255, 238, 0, 255)] == 35          # amarelo: moderada
    assert CH.DBZ_DA_COR[(255, 68, 0, 255)] == 45           # laranja: forte
    assert CH.DBZ_DA_COR[(193, 0, 0, 255)] == 50            # vermelho: muito forte
    assert (0, 0, 0, 0) not in CH.DBZ_DA_COR                 # o transparente não é chuva


def test_a_regua_da_chuva():
    """A régua escolhida pelo Levi (01/12/2026, "Padrão, raio 5 km")."""
    assert CH.regua(None) == {"texto": "Sem chuva", "tom": "ok", "dbz": None}
    assert CH.regua(19)["texto"] == "Sem chuva"
    assert (CH.regua(20)["texto"], CH.regua(20)["tom"]) == ("Fraca", "info")
    assert CH.regua(29)["texto"] == "Fraca" and CH.regua(30)["texto"] == "Moderada" and CH.regua(39)["texto"] == "Moderada"
    assert (CH.regua(40)["texto"], CH.regua(40)["tom"]) == ("Forte", "alerta")
    assert (CH.regua(50)["texto"], CH.regua(50)["tom"]) == ("Muito forte", "critico") and CH.regua(65)["dbz"] == 65


def test_o_maior_valor_no_raio_de_5_km():
    """O maior eco a até 5 km conta; o de 9 km, não (o raio é o dos focos de queimada)."""
    gx, gy = _pixel(*PONTO)
    perto, longe = (gx + 2, gy), (gx + 8, gy)                # ~2,3 km e ~9,4 km
    assert CH.maior_dbz(_blocos({perto: 45, longe: 55}), *PONTO) == 45
    assert CH.maior_dbz(_blocos({longe: 55}), *PONTO) is None


def test_o_raio_na_borda_le_o_bloco_vizinho():
    """A usina perto da borda do bloco: o eco do bloco ao lado, a 2 pixels, conta."""
    gx, gy = CH.pixel_global(*PONTO)
    n = 256 * 2 ** 7
    borda_x = (int(gx) // 256) * 256 + 255.5                 # o último pixel do bloco
    lon = borda_x / n * 360 - 180
    lat = PONTO[0]
    eco = (int(borda_x) + 2, int(gy))                       # já no bloco seguinte
    assert eco[0] // 256 == int(borda_x) // 256 + 1
    assert (eco[0] // 256, eco[1] // 256) in CH.blocos_do_raio(lat, lon)
    assert CH.maior_dbz(_blocos({eco: 30}, centro=(lat, lon)), lat, lon) == 30


def test_bloco_sem_eco_da_none_e_bloco_que_falta_e_erro():
    assert CH.maior_dbz(_blocos({}), *PONTO) is None
    with pytest.raises(KeyError):
        CH.maior_dbz({}, *PONTO)


def test_cor_fora_da_tabela_nao_vira_sem_chuva():
    """Sem dado não se inventa: se o radar mudar de cores, o painel diz que não leu, e não "Sem chuva"."""
    gx, gy = _pixel(*PONTO)
    blocos = _blocos({})
    b = (gx // 256, gy // 256)
    im = Image.open(io.BytesIO(blocos[b])).convert("RGBA")
    im.putpixel((gx % 256, gy % 256), (12, 34, 56, 255))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    blocos[b] = buf.getvalue()
    with pytest.raises(ValueError):
        CH.maior_dbz(blocos, *PONTO)


def test_os_blocos_do_raio_cobrem_o_circulo():
    """5 km no zoom 7 são ~4 pixels: no meio do bloco, um bloco só; perto da borda, ele e o vizinho."""
    n = 256 * 2 ** 7
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (69 * 256 + 128) / n))))
    lon = (46 * 256 + 128) / n * 360 - 180                   # o meio do bloco (46, 69)
    assert CH.blocos_do_raio(lat, lon) == [(46, 69)]
    assert CH.blocos_do_raio(*PONTO) == [(46, 69), (46, 70)]         # o PONTO fica a 2 pixels da borda de baixo
    assert math.isclose(CH.km_do_pixel(PONTO[0]), 1.17, abs_tol=0.02)


# ── as ocorrências abertas de uma usina (a fotografia do COS do vídeo wall) ──────────────────────────────────────────
def test_as_ocorrencias_da_usina_da_mais_nova_a_mais_velha_com_a_etapa():
    from test_equipe_parede import AGORA as AGORA_PA, COM, PARADA, _oc

    from nexus.campo.equipe import parede as PA
    cos = {"ocs": {7: [_oc(600, **COM),
                       _oc(132, **PARADA, falha="Queda total", os="18858", etapa="Aguardando peça",
                           ultima_nota={"quando": (AGORA_PA - timedelta(minutes=12)).isoformat(), "texto": "A caminho"})],
                   8: [_oc(5, **COM)]},
           "lidas": [7, 8, 9]}
    r = PA.da_usina(cos, "7", AGORA_PA)
    assert r["lida"] is True and [i["os"] for i in r["itens"]] == ["OS 18858", "OS 18858"]
    nova = r["itens"][0]
    assert nova["texto"] == "Usina parada: Queda total" and nova["ha"] == "2 h 12" and nova["tom"] == "critico"
    assert (nova["etapa"], nova["etapa_tom"]) == ("Aguardando peça", "alerta") and nova["nota"].endswith("A caminho")
    assert r["itens"][1]["texto"].startswith("Sem comunicação")
    assert PA.da_usina(cos, "9", AGORA_PA) == {"lida": True, "itens": []}           # lida e sem ocorrência


def test_sem_a_fotografia_nao_le():
    from nexus.campo.equipe import parede as PA
    agora = datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc)
    assert PA.da_usina(None, "7", agora) == {"lida": False, "itens": []}
    assert PA.da_usina({"ocs": {}, "lidas": [8]}, "7", agora) == {"lida": False, "itens": []}


# ── o painel na tela (`?ver=usinas&usina=<id>`) ──────────────────────────────────────────────────────────────────────
URL = "/t/campo/equipe"
PAINEL = {"ver": "usinas", "usina": str(USINA_A)}
QUADRO = {"time": int(AGORA.timestamp()) - 8 * 60, "path": "/v2/radar/abcdef123456"}


@pytest.fixture(autouse=True)
def radar(monkeypatch):
    """O radar sem a rede: o último quadro e os blocos vazios (sem chuva); `radar["eco"]` = {(gx, gy): dBZ} pinta."""
    estado = {"eco": {}, "fora": False}

    def buscar(url):
        if estado["fora"]:
            raise ConnectionError("radar fora")
        if url.endswith(".json"):
            return 200, {"radar": {"past": [QUADRO]}}
        x, y = (int(v) for v in url.split("/256/7/", 1)[1].split("/")[:2])
        im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        for (gx, gy), dbz in estado["eco"].items():
            if (gx // 256, gy // 256) == (x, y):
                im.putpixel((gx % 256, gy % 256), _cor(dbz))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return 200, buf.getvalue()
    monkeypatch.setattr(ET, "_buscar_radar", buscar)
    ET._RADAR.update(lista=None, lista_em=0.0)
    ET._RADAR["blocos"].clear()
    yield estado
    ET._RADAR.update(lista=None, lista_em=0.0)
    ET._RADAR["blocos"].clear()


def _painel(html):
    assert '<section class="eq-det eq-pu"' in html, "o painel da usina não abriu"
    return html.split('<section class="eq-det eq-pu"', 1)[1].split("</aside>", 1)[0]


def _get(cliente, **q):
    r = cliente.get(URL, query_string=q)
    return r.status_code, r.get_data(as_text=True)


def test_o_painel_grava_abriu_mapa_com_a_usina_antes_de_ler_posicao(cliente, pontos, setor, clima_das_usinas,
                                                                      monkeypatch):
    """Levi, 01/12/2026 ("Ao abrir o painel"): os técnicos aparecem direto, e cada abertura grava "abriu_mapa" com a
    usina, ANTES de qualquer posição ser lida. A lista do Usinas segue sem gravar nada."""
    ordem = []
    original_reg, original_est = pontos.registro.acrescentar, pontos.estado_de

    def reg(*a, **k):
        ordem.append("registro")
        return original_reg(*a, **k)

    def est(*a, **k):
        ordem.append("posicao")
        return original_est(*a, **k)
    monkeypatch.setattr(pontos.registro, "acrescentar", reg)
    monkeypatch.setattr(pontos, "estado_de", est)
    _entrar(cliente, EMAIL[PCM])
    assert _get(cliente, ver="usinas")[0] == 200 and _acessos(pontos) == [] and ordem == []
    st, html = _get(cliente, **PAINEL)
    assert st == 200 and "Usina Alfa Teste" in _painel(html)
    assert ordem and ordem[0] == "registro" and "posicao" in ordem
    linha, = _acessos(pontos)
    assert (linha["acao"], str(linha["usina_id"]), linha["alvo_pessoa_id"]) == ("abriu_mapa", str(USINA_A), None)


def test_os_mais_perto_sao_os_de_hoje_sem_permissao_e_ponto_velho_fora(cliente, pontos, setor, clima_das_usinas):
    """Levi, 01/12/2026 ("Hoje, os 5 mais perto"): só a posição de hoje; o sem permissão e o ponto de outro dia ficam
    fora (a regra do Abrir rota). A distância é em linha reta e a coordenada não vai à página."""
    # o sem permissão tinha um ponto de hoje, colado na Alfa, antes de negar; o sem posição, um de ontem, também colado
    # (o ponto chega antes do aviso "sem": o lote com ponto depois do "sem" diz que a permissão voltou)
    _receber(pontos, SEM_PERMISSAO, [((-16.613101, -49.188012), 20, False)], agora=AGORA - timedelta(minutes=100))
    pontos.receber(SEM_PERMISSAO, {"fuso": -180, "permissao": "sem", "pontos": []}, AGORA - timedelta(minutes=30))
    _receber(pontos, SEM_POSICAO, [((-16.611907, -49.186523), 16 * 60, False)])
    pontos.registro.novos()
    est = pontos.estado_de(SEM_PERMISSAO, AGORA)
    assert est.get("permissao") == "sem" and est.get("ultimo")         # sem permissão, com o ponto de hoje
    _entrar(cliente, EMAIL[PCM])
    _st, html = _get(cliente, **PAINEL)
    p = _painel(html)
    perto = p.split('eq-pu-perto"', 1)[1]
    nomes = [n for n in re.findall(r"<b>([^<]+)</b>", perto) if n in NOME.values()]
    assert nomes == [NOME[NA_USINA], NOME[FORA], NOME[ANDANDO], NOME[SEM_SINAL]]
    assert NOME[SEM_PERMISSAO] not in p and NOME[SEM_POSICAO] not in p
    assert "0,8 km" in perto and f"tecnico={NA_USINA}" in perto                # o clique abre o percurso dele
    assert not [d for d in DIGITOS + ("613101", "188012", "611907", "186523") if d in html]


def test_no_maximo_cinco_e_a_pessoa_de_teste_fora():
    linhas, pontos_ = [], []
    for i in range(8):
        linhas.append({"pid": i, "nome": f"Pessoa {i}", "equipe": "", "teste": i == 0, "hora": "hoje às 11:00",
                       "s": {"chave": "na_usina", "no_mapa": True, "velho": False, "rotulo": "Na usina", "tom": "ok"}})
        pontos_.append((i, -16.0 - i * 0.01, -49.0, "ok", False))
    r = ET.mais_perto(linhas, pontos_, -16.0, -49.0)
    assert [x["pid"] for x in r] == [1, 2, 3, 4, 5]                    # a 0 é a pessoa de teste
    assert r[0]["km"] == "1,1 km"


def test_sem_o_registro_o_painel_abre_sem_os_tecnicos(cliente, pontos, setor, clima_das_usinas, monkeypatch):
    def falha(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(pontos.registro, "acrescentar", falha)
    _entrar(cliente, EMAIL[PCM])
    st, html = _get(cliente, **PAINEL)
    p = _painel(html)
    assert st == 200 and "Usina Alfa Teste" in p and "registro" in p
    assert not [n for n in NOME.values() if n in html]


def test_a_usina_que_nao_existe_e_a_lista_de_sempre_sem_gravar(cliente, pontos, setor, clima_das_usinas):
    _entrar(cliente, EMAIL[PCM])
    for pedida in ("999", "abc", ""):
        st, html = _get(cliente, ver="usinas", usina=pedida)
        assert st == 200 and '<section class="eq-det eq-pu"' not in html and "Usinas no mapa" in html
    assert _acessos(pontos) == []


def test_o_aviso_do_inmet_da_usina(cliente, pontos, setor, clima_das_usinas):
    """O Vendaval em Grande Perigo cobre a Alfa; a Bravo não tem aviso."""
    _entrar(cliente, EMAIL[PCM])
    p = _painel(_get(cliente, **PAINEL)[1])
    assert "Vendaval" in p and "Grande Perigo" in p
    p = _painel(_get(cliente, ver="usinas", usina=str(USINA_B))[1])
    assert "Vendaval" not in p and "Nenhum" in p


def test_a_chuva_no_painel_e_o_radar_fora(cliente, pontos, setor, clima_das_usinas, radar):
    _entrar(cliente, EMAIL[PCM])
    p = _painel(_get(cliente, **PAINEL)[1])
    assert "Sem chuva" in p and "11:52" in p                         # o quadro de 8 min atrás (12:00 em Brasília)
    gx, gy = CH.pixel_global(-16.612345, -49.187654)
    radar["eco"] = {(int(gx) + 2, int(gy)): 45}
    ET._RADAR["blocos"].clear()
    p = _painel(_get(cliente, **PAINEL)[1])
    assert "Forte" in p
    radar["fora"] = True
    ET._RADAR.update(lista=None, lista_em=0.0)
    ET._RADAR["blocos"].clear()
    p = _painel(_get(cliente, **PAINEL)[1])
    assert "O radar da chuva não respondeu agora" in p and "Usina Alfa Teste" in p


def test_as_ocorrencias_e_a_lista_pelo_agora(cliente, pontos, setor, clima_das_usinas, monkeypatch):
    """A lista do Usinas agrupada pelo Agora de Comando > Usinas (crítico primeiro), e o painel com as ocorrências da
    MESMA fotografia do COS."""
    from test_equipe_parede import PARADA, _oc
    oc = _oc(30, **PARADA, falha="Queda total", os="18858")
    cos = {"ocs": {USINA_A: [oc]}, "lidas": [USINA_A, USINA_B], "leitura": "11:58"}
    monkeypatch.setattr(ET, "_cos_por_usina", lambda b: cos)
    _entrar(cliente, EMAIL[PCM])
    _st, html = _get(cliente, ver="usinas")
    lado = html.split('class="eq-lado', 1)[1]
    assert lado.index("Crítico") < lado.index("Usina Alfa Teste") < lado.index("Normal") < lado.index("Usina Bravo Teste")
    assert f"usina={USINA_A}" in lado
    p = _painel(_get(cliente, **PAINEL)[1])
    assert "Crítico" in p and "OS 18858" in p and "Queda total" in p
    p = _painel(_get(cliente, ver="usinas", usina=str(USINA_B))[1])
    assert "Nenhuma ocorrência aberta" in p


def test_sem_o_cos_o_painel_diz_que_nao_leu(cliente, pontos, setor, clima_das_usinas):
    _entrar(cliente, EMAIL[PCM])
    p = _painel(_get(cliente, **PAINEL)[1])
    assert "não trouxe" in p and "Nenhuma ocorrência aberta" not in p


def test_o_painel_e_so_de_quem_ve(cliente, pontos, setor, clima_das_usinas):
    setor.pop(OUTRO)
    _entrar(cliente, OUTRO)
    st, html = _get(cliente, **PAINEL)
    assert st == 403 and "Usina Alfa" not in html and _acessos(pontos) == []


# ── a troca no lugar e o clique na usina (`campo-mapa.js`) ────────────────────────────────────────────────────────────
def test_a_usina_troca_no_lugar_e_o_clique_abre_o_painel():
    """No Usinas, o clique na usina (no mapa ou na lista) e o "Ver todas as usinas" trocam o painel sem recarregar,
    como o percurso (27/11/2026): `usina` é livre no `trocaNoLugar`; outro `ver` ou o clima seguem pelo link de sempre."""
    from test_equipe_tv_e_percurso_27_11 import _funcao, _js, _node
    base = "https://app.exemplo/t/campo/equipe"
    casos = [
        (f"{base}?ver=usinas&usina=7", f"{base}?ver=usinas", True),
        (f"{base}?ver=usinas", f"{base}?ver=usinas&usina=7", True),
        (f"{base}?ver=usinas&usina=8&clima=1", f"{base}?ver=usinas&usina=7&clima=1", True),
        (f"{base}?ver=usinas&usina=7", f"{base}?usina=7", False),
        (f"{base}?ver=usinas&usina=7&clima=1", f"{base}?ver=usinas&usina=7", False),
    ]
    codigo = ("const m=require(process.argv[1]);const c=" + json.dumps([[a, b] for a, b, _ in casos]) +
              ";console.log(JSON.stringify(c.map(x=>m.trocaNoLugar(x[0],x[1]))))")
    assert _node(codigo) == [esperado for _a, _b, esperado in casos]
    js = _js("campo-mapa.js")
    assert 'if (D.modo === "usinas")' in js and 'alvo.searchParams.set("usina"' in js
    abrir = _funcao(js, "abrirNoLugar")
    assert "D.usina_sel = N.usina_sel || null;" in abrir and "irAUsina(D.usina_sel)" in abrir
    assert 'filter: ["get", "sel"]' in js and 'id: "usinas-sel"' in js


def test_o_mapa_do_usinas_leva_a_usina_escolhida(cliente, pontos, setor, clima_das_usinas, monkeypatch):
    """O JSON do mapa diz qual usina está escolhida (o anel), e nenhum técnico vai a ele no Usinas."""
    monkeypatch.setattr(ET, "_usa_mapa_base", lambda: True)
    _entrar(cliente, EMAIL[PCM])
    _st, html = _get(cliente, **PAINEL)
    dados = json.loads(html.split('id="eq-dados"', 1)[1].split(">", 1)[1].split("</script>", 1)[0])
    assert dados["modo"] == "usinas" and dados["usina_sel"] == str(USINA_A) and dados["tecnicos"] == []
    _st, html = _get(cliente, ver="usinas")
    dados = json.loads(html.split('id="eq-dados"', 1)[1].split(">", 1)[1].split("</script>", 1)[0])
    assert dados["usina_sel"] is None
