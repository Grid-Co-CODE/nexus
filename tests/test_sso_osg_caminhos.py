"""Os caminhos que o link da OS monta para as fotos cabem na regra do arquivo do SSO (`arquivos.caminho_ok`).

A prova de 06/12/2026 na cópia de prova: a foto do RDO voltava "caminho de arquivo inválido". O caminho tinha cinco
partes (`osg/<OS>/<dia>/<id>/<arquivo>`) e a regra aceita quatro; os testes de antes gravavam a linha do RDO direto, sem
passar pelo caminho que o osg.js monta. Aqui o próprio osg.js monta os caminhos (no node), com um nome de foto de
celular, e o Python confere."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.sso import arquivos

JS = Path(__file__).resolve().parent.parent / "nexus" / "static" / "sso" / "osg.js"


def _caminhos() -> list[str]:
    node = shutil.which("node")
    if not node:
        pytest.skip("sem node nesta máquina")
    fonte = JS.read_text(encoding="utf-8")
    slug = re.search(r"function slug\(n\) \{.*?\n  \}", fonte, re.S).group(0)
    exprs = re.findall(r'enviarArquivo\("[a-z-]+", (.+?), arqs\[i\], arqs\[i\]\.name\)', fonte)
    assert len(exprs) == 2, "a foto de desvio da APR e a do RDO"
    prog = (slug + "\nvar NUMERO = '19803', data = '2026-12-06', prefixo = 'foto', i = 0,"
            " arqs = [{name: 'IMG 20261206 Usina Ação (1).jpeg'}],"
            " r = {id: '0f8e2c1a-1b2c-4d5e-8f90-123456789abc', desvios: []};\n"
            "console.log(JSON.stringify([" + ", ".join(exprs) + "]));")
    return json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)


def test_os_caminhos_do_link_cabem_na_regra_do_arquivo():
    caminhos = _caminhos()
    assert len(caminhos) == 2
    for c in caminhos:
        assert arquivos.caminho_ok(c), c
        assert c.startswith("osg/19803/"), c


def test_rascunho_nao_volta_depois_do_envio():
    """A prova de 06/12/2026: com o nome digitado ainda em foco no toque de Enviar (o iPhone não tira o foco do campo),
    o envio dava certo, o aviso de "enviado" tirava o foco do campo e o "change" atrasado regravava o rascunho: a página
    dizia "1 formulário guardado, ainda não enviado" e convidava a mandar o EPI de novo. O formulário enviado fica
    marcado e não guarda mais rascunho. (Sem DOM nos testes do osg.js: a regra fica no fonte; o efeito se provou no
    navegador, com um espião no localStorage.)"""
    fonte = JS.read_text(encoding="utf-8")
    salvares = re.findall(r"function salvar\(\) \{\n\s*(.+)", fonte)
    assert len(salvares) == 4, "a APR, o EPI, o RDO e a justificativa"
    for primeira in salvares:
        assert primeira.startswith("if (form.dataset.enviado) return;"), primeira
    sucessos = re.findall(r"if \(resp\.ok\) \{ (.+?);", fonte)
    assert len(sucessos) == 4 and all(x == 'form.dataset.enviado = "1"' for x in sucessos), sucessos
