"""O Nexus reiniciando não vira "o Fracttal recusou" na Aprovação de OS (08/12/2026, OS 9040).

O push de outro chat reiniciou o Nexus no meio de um lote; o proxy devolveu por 1 a 2 min uma página 502/504 que não é
JSON, e a tela parou dizendo que o Fracttal recusou. Aqui: a página traz o desfecho novo, as frases e a espera do lote, e
o caminho genérico (RECUSA) só vale para 429/5xx em JSON sem `erro`. O comportamento no navegador foi provado na bancada
(Edge sem janela, `fetch` dublado)."""
import re

from test_campo_aprovacao_responsavel import fila_resp, quadro  # noqa: F401  (fixtures)
from test_campo_aprovacao_supervisor import fila  # noqa: F401  (fixtures)


def _pagina(logado):
    return logado.get("/t/campo/aprovacao?responsavel=*").get_data(as_text=True)


def test_a_pagina_traz_o_nexus_fora_e_a_espera(quadro, logado):
    html = _pagina(logado)
    assert "return 'nexus_fora'" in html
    assert "var STATUS_NEXUS_FORA = {0: 1, 502: 1, 503: 1, 504: 1, 520: 1, 521: 1, 522: 1, 523: 1, 524: 1}" in html
    assert "O Nexus não respondeu agora (estava se atualizando ou ocupado). Confira a OS antes de tentar de novo: a aprovação pode ter sido gravada." in html
    assert "O Nexus não respondeu de novo: confira a OS no Fracttal antes de tentar de novo." in html
    assert "O Nexus está se atualizando: retomo na OS " in html
    assert "OS ' + folio + ' aprovada (conferido depois da atualização do Nexus)." in html
    assert "data-apq-espera-ms" in html and "ESPERA_NEXUS_MS = 60000" in html


def test_o_502_sem_json_sai_antes_do_caminho_generico(quadro, logado):
    """A checagem do Nexus fora vem ANTES do `status >= 500 -> RECUSA`; a sessão (redirecionada) segue a primeira."""
    js = _pagina(logado)
    fn = js[js.index("function aprovar(c)"):js.index("// o card da OS do OS Creator")]
    ordem = [fn.index("if (r.redirected)"), fn.index("STATUS_NEXUS_FORA[r.status] && !r.json"),
             fn.index("r.status === 503 && r.j.ocupado"), fn.index("r.status >= 500")]
    assert ordem == sorted(ordem)
    # a recusa genérica só aparece no caminho dos 429/5xx, depois do Nexus fora
    assert fn.count("RECUSA") == 1 and re.search(r"r\.j\.erro \|\| \(r\.status === 403", fn)


def test_o_lote_confere_antes_de_aprovar_de_novo(quadro, logado):
    js = _pagina(logado)
    lote = js[js.index("function retomar(c, depois)"):js.index("function proxima()")]
    assert lote.index("conferirP(wo)") < lote.index("aprovar(c)") and lote.count("aprovar(c)") == 1
    assert "r === 'nexus_fora'" in js and "retomar(c, seguir)" in js
