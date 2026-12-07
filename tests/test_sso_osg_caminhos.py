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
    assert len(exprs) == 3, "a foto de desvio da APR, a do RDO e a do checklist"
    prog = (slug + "\nvar NUMERO = '19803', data = '2026-12-06', prefixo = 'foto', i = 0,"
            " arqs = [{name: 'IMG 20261206 Usina Ação (1).jpeg'}],"
            " r = {id: '0f8e2c1a-1b2c-4d5e-8f90-123456789abc', desvios: []};\n"
            "console.log(JSON.stringify([" + ", ".join(exprs) + "]));")
    return json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)


def test_os_caminhos_do_link_cabem_na_regra_do_arquivo():
    caminhos = _caminhos()
    assert len(caminhos) == 3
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
    assert len(salvares) == 5, "a APR, o EPI, o RDO, a justificativa e o checklist"
    for primeira in salvares:
        assert primeira.startswith("if (form.dataset.enviado) return;"), primeira
    sucessos = re.findall(r"if \(resp\.ok\) \{ (.+?);", fonte)
    assert len(sucessos) == 6 and all(x == 'form.dataset.enviado = "1"' for x in sucessos), sucessos   # e o Finalizar


def _vivo(casos: list) -> list:
    """Roda a `rascunhoVivo` do osg.js no node para cada (tipo, data, rascunho, dia, hoje do aparelho, agora ISO)."""
    node = shutil.which("node")
    if not node:
        pytest.skip("sem node nesta máquina")
    fonte = JS.read_text(encoding="utf-8")
    m = re.search(r"function rascunhoVivo\(.*?\n  \}", fonte, re.S)
    assert m, "a regra do rascunho vivo é uma função só"
    prog = (m.group(0) + "\nvar casos = " + json.dumps(casos) + ";\nconsole.log(JSON.stringify(casos.map(function (c) {"
            " return rascunhoVivo(c[0], c[1], c[2], c[3], c[4], Date.parse(c[5])); })));")
    return json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)


def test_rascunho_vivo_so_o_que_ainda_se_manda():
    """A revisão final de 06/12/2026: a APR aberta 07/12 às 23:50 sem sinal ficava guardada, mas depois de recarregar a
    página não havia onde tocar para continuar (a janela de 36 h inútil), e o rascunho de dia já feito ou fora da janela
    deixava a faixa "formulário guardado" para sempre. O rascunho vivo ganha um Continuar; o morto sai."""
    dia = {"hoje": "2026-12-08", "os": {"aberta": True}, "liberadas": ["2026-12-03"], "rdo_abertos": ["2026-12-05"],
           "apr_hoje": False, "rdo_hoje": False, "justificado_hoje": False,
           "dias": [{"data": "2026-12-07", "apr": 0, "motivo": None, "util": True},
                    {"data": "2026-12-05", "apr": 1, "motivo": None, "util": True},
                    {"data": "2026-12-04", "apr": 0, "motivo": "chuva", "util": True},
                    {"data": "2026-12-03", "apr": 0, "motivo": None, "util": True},
                    {"data": "2026-12-02", "apr": 0, "motivo": None, "util": True}]}
    aberta = {"aberta_em": "2026-12-08T02:50:00Z"}                       # 07/12 às 23:50 em Brasília
    agora = "2026-12-08T12:00:00Z"                                       # 08/12 às 09:00
    casos = [
        ["apr", "2026-12-07", aberta, dia, "2026-12-08", agora],         # dentro das 36 h: vivo
        ["apr", "2026-12-07", aberta, dia, "2026-12-08", "2026-12-09T15:00:00Z"],   # passou das 36 h: morto
        ["apr", "2026-12-03", {"aberta_em": "2026-12-08T11:00:00Z"}, dia, "2026-12-08", agora],  # liberada: vivo
        ["apr", "2026-12-05", aberta, dia, "2026-12-08", agora],         # o dia já tem APR (o colega mandou): morto
        ["apr", "2026-12-08", aberta, dia, "2026-12-08", agora],         # hoje: vivo
        ["epi", "2026-12-07", {}, dia, "2026-12-08", agora],             # EPI de ontem: morto
        ["epi", "2026-12-08", {}, dia, "2026-12-08", agora],             # EPI de hoje: vivo
        ["rdo", "2026-12-05", {}, dia, "2026-12-08", agora],             # RDO que o servidor ainda aceita: vivo
        ["rdo", "2026-12-02", {}, dia, "2026-12-08", agora],             # sem APR no dia: morto
        ["just", "2026-12-02", {}, dia, "2026-12-08", agora],            # dia útil vazio dentro de 7 dias: vivo
        ["just", "2026-12-04", {}, dia, "2026-12-08", agora],            # já justificado: morto
        ["just", "2026-11-28", {}, dia, "2026-12-08", agora],            # fora dos 7 dias: morto
    ]
    assert _vivo(casos) == [True, False, True, False, True, False, True, True, False, True, False, False]
    fechada = dict(dia, os={"aberta": False})
    assert _vivo([["apr", "2026-12-08", aberta, fechada, "2026-12-08", agora]]) == [False]   # OS fechada: morto


def test_o_link_continua_o_rascunho_e_nao_fica_velho():
    """O resto da revisão final, no fonte (sem DOM nos testes do osg.js; o efeito se prova no navegador): o rascunho
    vivo ganha um Continuar e o morto é apagado; o dia justificado ainda oferece a APR (a chuva parou e a equipe
    trabalhou: o servidor aceita); a página parada há mais de 10 min relê o dia antes de abrir um formulário (a aba
    aberta que virou a meia-noite mandava a APR com a data de ontem); e o Sair deste celular apaga os rascunhos (nomes
    e assinaturas num celular dividido)."""
    fonte = JS.read_text(encoding="utf-8")
    assert "rascunhoVivo(" in fonte.split("function desenharDia")[1].split("function passo")[0]
    assert 'data-acao="continuar"' in fonte
    assert "Houve trabalho afinal?" in fonte
    assert "visibilitychange" in fonte and "VELHA_MS" in fonte
    sair = fonte[fonte.index('a === "sair"'):][:300]
    assert "rascunhos().forEach" in sair


def test_rascunho_vivo_do_checklist():
    """O checklist do serviço (07/12/2026): o rascunho da inspeção inicial vive até ela ser enviada; o do fechamento,
    até o serviço ser finalizado; o serviço sem checklist não guarda nenhum."""
    def dia(ck):
        return {"hoje": "2026-12-08", "os": {"aberta": True, "checklist": ck}, "dias": []}
    agora = "2026-12-08T12:00:00Z"
    falta = {"precisa_inicial": True, "final_em": None}
    feita = {"precisa_inicial": False, "final_em": None}
    assert _vivo([["ck", "inicial", {}, dia(falta), "2026-12-08", agora],
                  ["ck", "inicial", {}, dia(feita), "2026-12-08", agora],
                  ["ck", "final", {}, dia(feita), "2026-12-08", agora],
                  ["ck", "final", {}, dia(None), "2026-12-08", agora]]) == [True, False, True, False]


def test_a_foto_obrigatoria_do_link_e_a_do_servidor():
    """O aviso do celular antes de enviar segue a mesma regra do servidor (`checklist.foto_obrigatoria`)."""
    from nexus.sso import checklist as K
    node = shutil.which("node")
    if not node:
        pytest.skip("sem node nesta máquina")
    fonte = JS.read_text(encoding="utf-8")
    partes = [re.search(r"  var SEM_AVARIA = .*?\];\n  var SEM_AVARIA_INICIO = .*?\];", fonte, re.S).group(0),
              re.search(r"function semAvaria\(v\) \{.*?\n  \}", fonte, re.S).group(0),
              re.search(r"function fotoObrigatoria\(it, v\) \{.*?\n  \}", fonte, re.S).group(0)]
    casos = [({"tipo": t, "foto": f, "momento": m}, v)
             for t in ("texto", "num", "verif", "simnao", "lista") for f in (True, False) for m in ("inicial", "final")
             for v in ("", "0", "2", "3", "Sem danos", "sem avaria nenhuma", "Nenhum.", "Não há", "1 módulo trincado",
                       "N/A", "1,5")]
    prog = ("\n".join(partes) + "\nvar casos = " + json.dumps(casos) + ";\nconsole.log(JSON.stringify(casos.map("
            "function (c) { return fotoObrigatoria(c[0], c[1]); })));")
    js = json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)
    assert js == [K.foto_obrigatoria(it, v) for it, v in casos]
