"""A voz do OS Creator Pocket (`nexus/static/oscreator-pocket-voz.js`), com um reconhecedor de MENTIRA no Node: nenhum teste
abre microfone. Cada caso é um navegador: o Chrome do Android (para a cada pausa, repete o começo do resultado anterior) e
o Safari do iPhone (parte a frase; às vezes liga e não devolve nada). A prova com voz de verdade é no celular."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

VOZ = Path(__file__).resolve().parent.parent / "nexus" / "static" / "oscreator-pocket-voz.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")

BANCADA = """
const V = require(%s);
let t = 0, fila = [], recs = [];
class Rec { constructor() { recs.push(this); } start() { this.ligado = 1; } stop() { this.pediuParar = 1; } abort() { this.abortado = 1; } }
const log = [], textos = [];
const v = V.criar({Rec, aoTexto: (x) => textos.push(x), aoEstado: (e, m) => log.push([e, m]), agora: () => t,
  depois: (f, ms) => { const x = {f, em: t + ms}; fila.push(x); return x; }, solta: (x) => { fila = fila.filter((y) => y !== x); }});
const passar = (ms) => { t += ms; const j = fila.filter((x) => x.em <= t); fila = fila.filter((x) => x.em > t); j.forEach((x) => x.f()); };
const res = (...ts) => ({results: ts.map((x) => [{transcript: x}])});
const r = () => recs[recs.length - 1];
%s
console.log(JSON.stringify({log, textos, recs: recs.length, ultimo: textos[textos.length - 1] || "", extra: globalThis.extra}));
"""


def _rodar(cena: str) -> dict:
    p = subprocess.run(["node", "-e", BANCADA % (json.dumps(str(VOZ)), cena)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_o_android_repete_o_comeco_e_a_frase_sai_uma_vez():
    d = _rodar("""v.ligar(""); r().onresult(res("inversor")); r().onresult(res("inversor", "inversor 2.1"));
      r().onresult(res("inversor", "inversor 2.1", "Inversor 2.1 desligado"));""")
    assert d["textos"] == ["inversor", "inversor 2.1", "Inversor 2.1 desligado"]


def test_a_pausa_nao_encerra_e_a_frase_seguinte_se_soma():
    d = _rodar("""v.ligar("Inspeção"); r().onresult(res("no inversor 2.1")); r().onend();
      r().onresult(res("da usina CPP 100")); r().onend();""")
    assert d["ultimo"] == "Inspeção no inversor 2.1 da usina CPP 100"        # o que já estava na caixa fica
    assert d["recs"] == 3 and d["log"] == [["ouvindo", ""]]


def test_o_safari_parte_a_frase_em_pedacos():
    d = _rodar("""v.ligar(""); r().onresult(res("trocar o fusível", "da string três"));""")
    assert d["ultimo"] == "trocar o fusível da string três"


def test_duas_pausas_sem_fala_param_a_escuta():
    d = _rodar("""v.ligar(""); r().onresult(res("tracker parado")); r().onend(); r().onend(); r().onend();""")
    assert d["log"] == [["ouvindo", ""], ["parado", ""]] and d["ultimo"] == "tracker parado"


def test_parar_espera_o_texto_final():
    d = _rodar("""v.ligar(""); r().onresult(res("inversor dois")); const x = r(); v.parar(); globalThis.extra = [x.pediuParar, v.ouvindo()];
      x.onresult(res("inversor 2.1")); x.onend(); passar(5000);""")
    assert d["extra"] == [1, False] and d["ultimo"] == "inversor 2.1" and d["log"] == [["ouvindo", ""], ["parado", ""]]
    d = _rodar("""v.ligar(""); r().onresult(res("inversor")); v.parar(); passar(1600);""")      # o navegador que não avisa o fim
    assert d["log"][-1] == ["parado", ""]


def test_cortar_desliga_na_hora_e_nada_mais_entra():
    d = _rodar("""v.ligar(""); r().onresult(res("inversor")); const x = r(); v.parar(); const antes = v.ativa(); v.cortar();
      globalThis.extra = [antes, v.ativa(), x.abortado]; x.onresult(res("inversor 2.1")); x.onend(); passar(5000);""")
    assert d["extra"] == [True, False, 1] and d["textos"] == ["inversor"] and d["log"] == [["ouvindo", ""], ["parado", ""]]


def test_o_safari_mudo_manda_usar_o_teclado():
    d = _rodar("""v.ligar(""); passar(8001);""")
    assert d["log"][-1][0] == "erro" and "microfone do teclado" in d["log"][-1][1]
    d = _rodar("""v.ligar(""); const x = r(); passar(8001); x.onresult(res("atrasado")); x.onend();""")
    assert d["textos"] == [] and d["recs"] == 1                                 # o que chega depois do fim não entra


def test_microfone_negado_diz_o_que_fazer():
    d = _rodar("""v.ligar(""); r().onerror({error: "not-allowed"}); r().onend && 0;""")
    assert d["log"][-1][0] == "erro" and "permissões" in d["log"][-1][1]
    d = _rodar("""v.ligar(""); r().onerror({error: "no-speech"}); r().onend();""")            # a pausa não é erro
    assert d["log"] == [["ouvindo", ""]] and d["recs"] == 2


def test_no_app_da_tela_inicial_do_iphone_nao_ha_reconhecedor():
    d = _rodar("""globalThis.extra = [V.doNavegador({navigator: {standalone: true}, webkitSpeechRecognition: Rec}),
      V.doNavegador({navigator: {}, webkitSpeechRecognition: Rec}) === Rec, V.doNavegador({navigator: {}})];""")
    assert d["extra"] == [None, True, None]
