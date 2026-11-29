"""O salvar da planilha sem arquivo temporário no disco (29/11/2026).

O caso: a cota de disco do usuário do serviço estourou com uns 6 GB de `openpyxl.*` esquecidos no /tmp, e a geração da
semana do PCM parou em "Disk quota exceeded". O openpyxl 3.1 escreve cada aba num arquivo temporário
(`worksheet._writer.create_temporary_file`) e só o apaga se o salvar chegar ao fim; um erro no meio ou o processo morto
(o reinício do deploy manda SIGTERM, e aí nem o `atexit` dele roda) deixa o arquivo para sempre. A T.I. limpou e cobrou,
com razão: corrigir o código, não a pasta.

A regra: no Nexus, a aba vai para a memória (`BytesIO`) e dali direto para o zip, o mesmo caminho que o próprio openpyxl
usa para as abas de gráfico (`_write_chartsheets`). Sem arquivo, não há o que esquecer. A planilha `write_only` (que
existe para não caber na memória) segue o caminho do openpyxl; o Nexus não usa nenhuma hoje. Os processos que o Nexus
abre (o motor do PCM e a pré-leitura da FAMA) não passam por aqui: o temporário deles vai a uma pasta da rodada que sai
quando o processo acaba (`pcm.geracao.rodar_vigiado`).

Só liga na versão do openpyxl que foi conferida (a do `requirements.txt`): a troca é de um método interno dele, e outra
versão pode ter mudado por dentro. Versão nova = o teste `tests/test_xlsx_sem_temporario_29_11.py` diz se ainda vale.
"""
from __future__ import annotations

import logging
from io import BytesIO

log = logging.getLogger(__name__)
VERSOES = ("3.1.",)
_ESTADO = {"ligado": False}


def _salvar_aba_em_memoria(original):
    from openpyxl.drawing.spreadsheet_drawing import SpreadsheetDrawing
    from openpyxl.worksheet._writer import WorksheetWriter

    def write_worksheet(self, ws):
        if self.workbook.write_only:
            return original(self, ws)
        # o mesmo que o `ExcelWriter.write_worksheet` do openpyxl 3.1, com a aba num BytesIO em vez do arquivo
        ws._drawing = SpreadsheetDrawing()
        ws._drawing.charts = ws._charts
        ws._drawing.images = ws._images
        writer = WorksheetWriter(ws, out=BytesIO())
        try:
            writer.write()
        except BaseException:
            try:                 # o gerador da aba fechado agora, não pelo coletor com o BytesIO já fechado
                writer.close()
            except Exception:    # noqa: BLE001 — o erro que vale é o do salvar, logo abaixo
                pass
            raise
        ws._rels = writer._rels
        self._archive.writestr(ws.path[1:], writer.read())
        self.manifest.append(ws)
    write_worksheet.__wrapped__ = original
    return write_worksheet


def ligar() -> bool:
    """Troca o salvar da aba do openpyxl pelo em memória. Idempotente; devolve se ficou ligado."""
    if _ESTADO["ligado"]:
        return True
    try:
        import openpyxl
        from openpyxl.writer.excel import ExcelWriter
    except ImportError:
        return False
    if not openpyxl.__version__.startswith(VERSOES):
        log.warning("openpyxl %s não conferido: a aba volta a passar por arquivo temporário", openpyxl.__version__)
        return False
    ExcelWriter.write_worksheet = _salvar_aba_em_memoria(ExcelWriter.write_worksheet)
    _ESTADO["ligado"] = True
    return True


def ligado() -> bool:
    return _ESTADO["ligado"]
