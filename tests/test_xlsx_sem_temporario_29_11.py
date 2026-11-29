"""O temporário do openpyxl que ficava no disco do servidor (29/11/2026).

O caso: a cota de disco do usuário do serviço estourou com uns 6 GB de arquivos `openpyxl.*` esquecidos no /tmp (a
geração da semana do PCM parou em "Disk quota exceeded"). O openpyxl grava cada aba num arquivo temporário antes de pôr
na planilha e só o apaga se o salvar terminar; erro no meio, processo morto (reinício do deploy, a vigia da memória, o
tempo do motor) e o arquivo fica para sempre. A T.I. limpou e cobrou: corrigir o código, não a pasta.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import openpyxl
import pytest

import nexus  # noqa: F401 — liga o salvar em memória
from nexus import xlsx_sem_temporario as X
from nexus.pcm import geracao as G


def _openpyxl_em(pasta: Path) -> list:
    return sorted(p.name for p in pasta.iterdir() if p.name.startswith("openpyxl."))


@pytest.fixture
def tmp_isolado(tmp_path, monkeypatch):
    pasta = tmp_path / "tmp"
    pasta.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(pasta))
    return pasta


def test_esta_ligado_ao_importar_o_nexus():
    assert X.ligado()


def test_salvar_nao_cria_temporario_no_disco(tmp_isolado, tmp_path, monkeypatch):
    from openpyxl.worksheet import _writer

    def proibido(*a, **k):
        raise AssertionError("o salvar criou arquivo temporário")
    monkeypatch.setattr(_writer, "create_temporary_file", proibido)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Programação"
    for i in range(2000):
        ws.append([i, f"linha {i}", i * 1.5])
    wb.create_sheet("Outra").append(["ok"])
    wb.save(tmp_path / "a.xlsx")
    assert _openpyxl_em(tmp_isolado) == []
    lido = openpyxl.load_workbook(tmp_path / "a.xlsx")
    assert lido.sheetnames == ["Programação", "Outra"]
    assert lido["Programação"].cell(2000, 2).value == "linha 1999"
    assert lido["Outra"]["A1"].value == "ok"


def test_erro_no_meio_do_salvar_nao_deixa_temporario(tmp_isolado, tmp_path, monkeypatch):
    from openpyxl.worksheet import _writer

    def quebra(*a, **k):
        raise RuntimeError("erro no meio da aba")
    monkeypatch.setattr(_writer, "write_cell", quebra)
    wb = openpyxl.Workbook()
    wb.active.append([1, 2, 3])
    with pytest.raises(RuntimeError):
        wb.save(tmp_path / "b.xlsx")
    assert _openpyxl_em(tmp_isolado) == []


def test_write_only_segue_o_caminho_do_openpyxl(tmp_isolado, tmp_path):
    wb = openpyxl.Workbook(write_only=True)
    ws = wb.create_sheet("x")
    ws.append([1, "a"])
    wb.save(tmp_path / "c.xlsx")
    assert openpyxl.load_workbook(tmp_path / "c.xlsx")["x"]["B1"].value == "a"


def test_motor_morto_pelo_tempo_nao_deixa_temporario(tmp_path, monkeypatch):
    """O motor e a pré-leitura da FAMA rodam noutro processo (`rodar_vigiado`): o temporário dele vai a uma pasta
    própria, que sai quando ele acaba, mesmo morto pelo tempo ou pela vigia da memória."""
    monkeypatch.setattr(G, "VIGIA_S", 0.2)
    monkeypatch.setattr(G, "_memoria", lambda: None)
    rodada = tmp_path / "rodada"
    rodada.mkdir()
    marca = tmp_path / "onde.txt"
    script = ("import tempfile, time, sys; f = tempfile.NamedTemporaryFile(prefix='openpyxl.', delete=False); "
              f"open(r'{marca}', 'w').write(f.name); time.sleep(60)")
    with open(rodada / "log.txt", "wb") as log:
        with pytest.raises(subprocess.TimeoutExpired):
            G.rodar_vigiado([sys.executable, "-c", script], str(rodada), dict(os.environ), log, timeout=3)
    criado = Path(marca.read_text())
    assert rodada in criado.parents          # foi à pasta da rodada, não ao /tmp
    assert not criado.exists()
    assert not criado.parent.exists()


def test_motor_que_termina_tambem_limpa(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "_memoria", lambda: None)
    rodada = tmp_path / "rodada"
    rodada.mkdir()
    marca = tmp_path / "onde.txt"
    script = ("import tempfile; f = tempfile.NamedTemporaryFile(prefix='openpyxl.', delete=False); "
              f"open(r'{marca}', 'w').write(f.name)")
    with open(rodada / "log.txt", "wb") as log:
        assert G.rodar_vigiado([sys.executable, "-c", script], str(rodada), dict(os.environ), log, timeout=30) == 0
    assert not Path(marca.read_text()).exists()
    assert not (rodada / G.TMP_DA_RODADA).exists()


def test_a_faxina_das_rodadas_tira_o_temporario_do_motor_que_o_reinicio_matou(tmp_path):
    """O reinício mata o Nexus antes do `finally` do `rodar_vigiado`: a pasta fica, e a limpeza das rodadas a tira."""
    cfg = {"NEXUS_PCM_TRABALHO": str(tmp_path), "TESTING": True}
    base = G.pasta_trabalho(cfg) / "geracoes"
    rid = "20261128-100000-2026-W49"
    sobra = base / rid / G.TMP_DA_RODADA
    sobra.mkdir(parents=True)
    (sobra / "openpyxl.abc").write_bytes(b"x" * 100)
    (base / rid / "status.json").write_text('{"estado": "falhou"}', encoding="utf-8")
    G.limpar_rodadas(cfg)
    assert not sobra.exists()
    assert (base / rid / "status.json").exists()
