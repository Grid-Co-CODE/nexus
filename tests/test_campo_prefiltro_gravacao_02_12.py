"""A cópia em disco do pré-filtro sem comer o processador (Desempenho, 02/12/2026).

O caso: no Raio-X de 02/12/2026 às 10:56 o processador do Nexus estava em 129%, e quem mais usava era a leitura rápida do
pré-filtro da Aprovação (`nexus-prefiltro-respostas`, 95% de um núcleo). O que ela guarda já era grande no servidor (os
fatos das fotos, 108 MB em 708 OS; a leitura rápida, 44 MB em 1.016 OS), e as duas voltas regravavam a cópia INTEIRA no
disco a cada 10 OS lidas. Medido com dados do mesmo tamanho: 1,6 s e 3,3 s de processador por gravação, 85% deles no jeito
de escrever (o `json.dump` entregava o texto ao compactador em milhares de pedacinhos, pelo `gzip.open` no nível 9).
Agora: o texto é montado de uma vez e compactado de uma vez (0,5 s e 0,9 s), e a cópia vai ao disco no máximo a cada
GRAVAR_A_CADA_S durante a volta, e sempre no fim dela. Um reinício perde no máximo esse intervalo de leitura, que a volta
seguinte refaz. Fracttal e S3 falsos."""
import gzip
import json

from test_campo_prefiltro_fundo import _anexo, _tarefa, _usar, fundo  # noqa: F401 (fixture)

from nexus.campo import prefiltro_fundo as PF


def test_a_copia_em_disco_volta_igual_e_menor_que_o_texto(fundo, monkeypatch):  # noqa: F811
    corpo = {"v": 1, "fatos": {str(i): {"chave": "x%d" % i, "anexos": [{"id": "á%d" % j, "desc": "Foto ç"} for j in range(50)]}
                               for i in range(40)}}
    with fundo["app"].app_context():
        PF._gravar("teste.json.gz", corpo)
    arq = fundo["dados"] / "campo" / "teste.json.gz"
    if not arq.exists():
        arq = next(fundo["dados"].rglob("teste.json.gz"))
    with gzip.open(arq, "rt", encoding="utf-8") as f:
        assert json.load(f) == corpo                                        # acento e tudo, como antes
    assert arq.stat().st_size < len(json.dumps(corpo, ensure_ascii=False).encode("utf-8")) / 4
    assert not list(arq.parent.glob("*.tmp"))                               # o rascunho saiu


def test_o_texto_vai_ao_compactador_de_uma_vez(fundo, monkeypatch):  # noqa: F811
    """Com o `json.dump` direto no arquivo compactado eram milhares de escritas pequenas (o custo medido)."""
    chamadas = []
    real = PF.gzip.compress
    monkeypatch.setattr(PF.gzip, "compress", lambda dados, **k: chamadas.append(len(dados)) or real(dados, **k))
    monkeypatch.setattr(PF.gzip, "open", lambda *a, **k: (_ for _ in ()).throw(AssertionError("escrita aos pedaços")))
    corpo = {"v": 1, "fatos": {str(i): {"anexos": list(range(200))} for i in range(30)}}
    with fundo["app"].app_context():
        PF._gravar("teste.json.gz", corpo)
    assert len(chamadas) == 1 and chamadas[0] > 10_000


def test_a_falha_ao_gravar_nao_derruba_a_volta_nem_deixa_rascunho(fundo, monkeypatch, caplog):  # noqa: F811
    def quebra(*a, **k):
        raise OSError("disco cheio (de mentira)")
    monkeypatch.setattr(PF.os, "replace", quebra)
    with fundo["app"].app_context():
        PF._gravar("teste.json.gz", {"v": 1})
    assert "não gravei" in caplog.text
    assert not list(fundo["dados"].rglob("*.tmp"))


def test_a_volta_das_fotos_grava_pelo_relogio_e_no_fim(fundo, monkeypatch):  # noqa: F811
    """Antes: uma gravação a cada 10 OS (3 numa volta de 25). Agora: no máximo uma a cada GRAVAR_A_CADA_S e uma no fim."""
    gravadas, relogio = [], [1000.0]
    monkeypatch.setattr(PF, "_gravar", lambda *a, **k: gravadas.append(len(PF._FATOS)))
    monkeypatch.setattr(PF, "_relogio", lambda: relogio[0])
    monkeypatch.setattr(PF, "_dormir", lambda s: relogio.__setitem__(0, relogio[0] + 10))   # cada OS leva 10 s
    _usar({str(15000 + i): [_anexo(str(15000 + i), i)] for i in range(25)})
    PF.conferir(fundo["app"], [_tarefa(15000 + i) for i in range(25)])
    # a OS n é guardada aos (n - 1) x 10 s: grava na 13ª (120 s) e na 25ª (240 s); a do fim não se repete
    assert gravadas == [13, 25], gravadas


def test_a_volta_sem_nada_lido_grava_no_fim_como_antes(fundo, monkeypatch):  # noqa: F811
    """A volta que só tirou da memória as OS que saíram da fila (nada lido) leva isso ao disco, como sempre."""
    gravadas = []
    monkeypatch.setattr(PF, "_gravar_meta", lambda: gravadas.append(len(PF._META)))
    PF._META["999"] = {"v": PF.META_V, "chave": "x", "lido_em": 0}
    _usar({})
    monkeypatch.setattr(PF.prefiltro, "fora_do_escopo", lambda ts, cos: "fora")     # nada a ler nesta volta
    assert PF.conferir_meta(fundo["app"], [_tarefa(15000)], None, None) == 0
    assert gravadas and "999" not in PF._META


def test_volta_curta_grava_so_no_fim(fundo, monkeypatch):  # noqa: F811
    gravadas = []
    monkeypatch.setattr(PF, "_gravar", lambda *a, **k: gravadas.append(len(PF._FATOS)))
    _usar({str(15000 + i): [_anexo(str(15000 + i), i)] for i in range(25)})
    PF.conferir(fundo["app"], [_tarefa(15000 + i) for i in range(25)])        # o relógio não anda: tudo no mesmo instante
    assert gravadas == [25]


def test_a_leitura_rapida_tambem_grava_pelo_relogio(fundo, monkeypatch):  # noqa: F811
    from nexus.campo import nota_fracttal
    gravadas, relogio = [], [1000.0]
    monkeypatch.setattr(PF, "_gravar_meta", lambda: gravadas.append(len(PF._META)))
    monkeypatch.setattr(PF, "_relogio", lambda: relogio[0])
    monkeypatch.setattr(PF, "_dormir", lambda s: relogio.__setitem__(0, relogio[0] + 30))   # cada OS leva 30 s
    monkeypatch.setattr(nota_fracttal, "subtarefas_da_os", lambda folio, ler=None: [])
    _usar({str(15000 + i): [_anexo(str(15000 + i), i)] for i in range(10)})
    PF.conferir_meta(fundo["app"], [_tarefa(15000 + i) for i in range(10)], None, None)
    # a OS n aos (n - 1) x 30 s: na 5ª (120 s), na 9ª (240 s) e no fim (a 10ª)
    assert gravadas == [5, 9, 10], gravadas
