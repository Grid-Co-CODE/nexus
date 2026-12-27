"""A porta da Performance no Nexus Pocket (`nexus/static/pocket/plataforma.js`) e o pedido às rotas do Nexus (`NP.pedir`, no
base.js), no Node. O servidor de mentira responde o que o Nexus e a plataforma respondem de verdade: os corpos foram copiados
das duas portas em 27/12/2026 (nexus/torres/moldura.py; plataforma/app.py, `nexus_entrar` e `_portao_da_sessao_do_passe`)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

NEXUS = Path(__file__).resolve().parent.parent / "nexus"
POCKET = NEXUS / "static" / "pocket"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")


def _node(js: str):
    p = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


# ── a porta ────────────────────────────────────────────────────────────────────────────
PORTA = """
const M = require(%s), idas = [], ORIGEM = "https://nexus.exemplo";
const resp = (status, corpo, type) => ({status, type: type || "basic", text: () => Promise.resolve(typeof corpo === "string" ? corpo : JSON.stringify(corpo))});
const SALTO = resp(0, "", "opaqueredirect"), SEM = resp(401, {error: "não autenticado"}), DADO = resp(200, {ok: 1});
let vale = null;                                                      // o passe que abriu a sessão que está valendo
// a plataforma de mentira: aceita o passe com o salto e só responde a leitura com a sessão aberta
const aceita = (c, op) => { if (c === "/painel/nexus/entrar") { vale = String(op.body); return SALTO; } return vale ? DADO : SEM; };
const nega = (e) => (c) => c === "/painel/nexus/entrar" ? e : SEM;
function porta(servidor, nexus, rota) {
  let n = 0;
  return M.criar({tela: "sala-de-controle", origem: ORIGEM, rota: rota || ((c) => c),
    nexus: (c, op) => { idas.push([c, String(op.body)]); return nexus ? nexus() : Promise.resolve({ok: true, passe: "PASSE" + ++n}); },
    buscar: (u, op) => { if (!u.startsWith(ORIGEM + "/")) throw new Error("endereço pela metade: " + u);
      idas.push([u.slice(ORIGEM.length), op.body ? String(op.body) : ""]); return Promise.resolve().then(() => servidor(u.slice(ORIGEM.length), op)); }});
}
const volta = (p) => p.catch((e) => ({frase: e.message, tipo: e.tipo, status: e.status, motivo: e.motivo, demorou: e.demorou, semVolta: e.semVolta}));
(async () => { %s })().then((r) => console.log(JSON.stringify({r, idas})));
"""
PASSE, ENTRAR = "/t/performance/sala-de-controle/passe", "/painel/nexus/entrar"


def _porta(cena: str):
    d = _node(PORTA % (json.dumps(str(POCKET / "plataforma.js")), cena))
    return d.get("r"), d["idas"]


def _pagina(titulo: str, motivo: str = "") -> str:
    """A página que a plataforma devolve no 403 do passe (templates/nexus_aviso.html)."""
    return json.dumps(f"<h1>{titulo}</h1>\n<p>texto</p>" + (f'<div class="motivo"><b>Motivo:</b> {motivo}</div>' if motivo else ""))


def test_a_primeira_leitura_abre_a_sessao_e_duas_juntas_pedem_um_passe_so():
    r, idas = _porta('const p = porta(aceita); const a = await Promise.all([p("/api/a"), p("/api/b")]); return a.concat(await p("/api/c"));')
    assert r == [{"ok": 1}] * 3
    # o passe vai no corpo, nunca no endereço, e a leitura espera a sessão: a que já está no navegador pode ser de outra pessoa
    assert idas == [[PASSE, "p=%2Fpainel%2Fsala-de-controle"], [ENTRAR, "passe=PASSE1"], ["/api/a", ""], ["/api/b", ""], ["/api/c", ""]]


def test_a_sessao_que_vence_no_meio_abre_outra_e_repete_o_pedido_uma_vez():
    r, idas = _porta('const p = porta(aceita); await p("/api/a"); vale = null; return p("/api/b");')
    assert r == {"ok": 1}
    assert [c for c, _ in idas] == [PASSE, ENTRAR, "/api/a", "/api/b", PASSE, ENTRAR, "/api/b"]
    assert [b for c, b in idas if c == ENTRAR] == ["passe=PASSE1", "passe=PASSE2"]        # o passe vale uma vez: o 2º é outro


def test_a_sessao_que_nao_fica_nao_vira_laco():
    r, idas = _porta('return volta(porta(nega(SALTO))("/api/a"));')
    assert (r["frase"], r["tipo"], r["status"]) == ("A sessão da Performance não abriu. Tente de novo.", "sessao", 401)
    assert [c for c, _ in idas] == [PASSE, ENTRAR, "/api/a"] * 2


@pytest.mark.parametrize("status, texto, tipo, sai, sem_volta", [
    (403, "Não consegui ler as telas do seu setor agora.", "setor", 0, False),
    (404, "Performance ainda não ligada neste servidor.", "desligada", 0, True),
    (401, "A sua sessão do Fracttal venceu.", "nexus", 401, False),   # o pop-up já apareceu, e a pessoa disse "Agora não"
    (0, "A sua sessão terminou. Entre de novo para continuar.", "nexus", 401, False),
    (502, "O Nexus respondeu 502.", "fora", 0, False),
])
def test_o_passe_que_nao_vem_diz_a_frase_do_nexus_e_nao_leva_o_status(status, texto, tipo, sai, sem_volta):
    # a tela lê o 403 e o 404 como os da leitura ("não reconhece o código dela") e repete sozinha o que vem sem status: o da porta
    # não pode chegar lá, e a falta de sessão é sempre 401, senão o pop-up voltaria 1,5 s depois do "Agora não"
    r, idas = _porta(f'return volta(porta(aceita, () => Promise.reject(Object.assign(new Error({json.dumps(texto)}), {{status: {status}}})))("/api/a"));')
    assert (r["frase"], r["tipo"], r["status"], r["semVolta"]) == (texto, tipo, sai, sem_volta)
    assert [c for c, _ in idas] == [PASSE]


@pytest.mark.parametrize("resposta, tipo, motivo", [
    ("resp(403, %s)" % _pagina("Sem acesso à Performance"), "acesso", ""),
    ("resp(403, %s)" % _pagina("Abra de novo pelo Nexus", "o passe venceu (vale 60 s)"), "recusa", "o passe venceu (vale 60 s)"),
    ('resp(404, "<h1>Not Found</h1>")', "desligada", ""),
    ('resp(502, "")', "fora", ""),
])
def test_cada_recusa_do_entrar_tem_a_sua_frase(resposta, tipo, motivo):
    r, idas = _porta(f'const r = await volta(porta(nega({resposta}))("/api/a")); return [r, M.FRASES[r.tipo]];')
    assert (r[0]["tipo"], r[0]["motivo"], r[0]["status"], r[0]["frase"]) == (tipo, motivo, 0, r[1])
    assert r[0]["semVolta"] is (tipo in ("acesso", "desligada"))
    assert [c for c, _ in idas] == [PASSE, ENTRAR]


@pytest.mark.parametrize("resposta, tipo, status, frase", [
    ('resp(403, {error: "somente leitura (perfil gestor)"})', "leitura", 403, "O seu perfil na Performance não abre esta leitura. Fale com o administrador."),
    ('resp(403, {error: "só administradores do Nexus"})', "admin", 403, "Esta parte é só dos administradores do Nexus."),
    ('resp(403, {error: "sem acesso à Performance"})', "acesso", 403, "O seu acesso não abre a Performance. Fale com o administrador."),
    ('resp(400, {error: "mês inválido"})', "dado", 400, "Mês inválido."),
    ('resp(409, {error: "fora_da_fonte", motivo: "a API PV deixou de listar esta usina"})', "dado", 409, "A API PV deixou de listar esta usina."),
    ('resp(503, {erro: "sem leitura", usinas: []})', "fora", 503, "A Performance não respondeu agora."),
    ('resp(502, "")', "fora", 502, "A Performance não respondeu agora."),
    ('resp(200, "<!doctype html>")', "fora", 200, "A Performance não respondeu agora."),
])
def test_o_que_nao_e_dado_vira_frase_e_nunca_numero(resposta, tipo, status, frase):
    r, _ = _porta(f'return volta(porta((c, op) => c === "/api/a" ? {resposta} : aceita(c, op))("/api/a"));')
    assert (r["tipo"], r["status"], r["frase"]) == (tipo, status, frase)


def test_sem_internet_e_o_prazo_que_vale_ate_o_fim_do_corpo():
    r, _ = _porta('''const cai = (op) => new Promise((_, nao) => op.signal.addEventListener("abort", () => nao(new Error("abortado"))));
      const p = porta((c, op) => c === "/api/rede" ? Promise.reject(new TypeError("x")) : c === "/api/lenta" ? cai(op)
        : c === "/api/corpo" ? {status: 200, type: "basic", text: () => cai(op)} : aceita(c, op));
      return [await volta(p("/api/rede")), await volta(p("/api/lenta", {prazo: 30})), await volta(p("/api/corpo", {prazo: 30}))];''')
    assert [x["frase"] for x in r] == ["Sem internet agora.", "A leitura passou de 0.03 segundos.", "A leitura passou de 0.03 segundos."]
    assert [x["demorou"] for x in r] == [False, True, True] and {x["status"] for x in r} == {0}


def test_quem_entrou_de_novo_le_com_o_proprio_acesso():
    _, idas = _porta('const p = porta(aceita); await p("/api/a"); p.esquecer(); await p("/api/b");')
    assert [c for c, _ in idas] == [PASSE, ENTRAR, "/api/a", PASSE, ENTRAR, "/api/b"]


def test_o_prefixo_so_entra_no_caminho_do_nexus():
    _, idas = _porta('await porta(aceita, null, (c) => "/nexus" + c)("/api/a");')
    assert [c for c, _ in idas] == ["/nexus" + PASSE, ENTRAR, "/api/a"]


PAGINA = """
global.window = global; global.location = {origin: "https://nexus.exemplo"};
const idas = []; let entrou = false;
window.nexusRota = (c) => c;
window.nexusReentrar = () => Promise.resolve(entrou);
window.NP = {el: () => null, usinas: {fecharFolha() {}, prontas: () => true}, fecharFoto() {}, areaDe: (a) => a === "analise", pedir: (c) => { idas.push(c); return Promise.resolve({passe: "P"}); }};
window.fetch = (u) => { idas.push(u.replace(location.origin, "")); return Promise.resolve(u.endsWith("/entrar") ? {type: "opaqueredirect"} : {status: 200, type: "basic", text: () => Promise.resolve("{}")}); };
require(%s);
(async () => { await NP.perf("/api/a"); const nao = await window.nexusReentrar(); await NP.perf("/api/b");
  entrou = true; const sim = await window.nexusReentrar(); await NP.perf("/api/c"); console.log(JSON.stringify([nao, sim, idas])); })();
"""


def test_quem_entra_pelo_pop_up_da_casca_abre_a_propria_sessao_e_o_passe_sai_pela_tela_que_a_pessoa_tem():
    nao, sim, idas = _node(PAGINA % json.dumps(str(POCKET / "plataforma.js")))
    passe = "/t/performance/analise-das-usinas/passe"                 # a pessoa só tem a Análise
    assert (nao, sim) == (False, True)
    assert idas == [passe, ENTRAR, "/api/a", "/api/b", passe, ENTRAR, "/api/c"]


# ── o pedido às rotas do Nexus ─────────────────────────────────────────────────────────────
PEDIR = """
global.window = global; global.document = {addEventListener() {}, getElementById: () => ({textContent: '{"areas": []}'})};
window.nexusRota = (c) => c;
const idas = []; let entrou = false, aceita = %s;
window.nexusReentrar = () => { idas.push("pop-up"); entrou = aceita; return Promise.resolve(aceita); };
window.nexusEntrarDeNovo = () => {};
window.fetch = (c, op) => { idas.push(c + " " + op.redirect); return Promise.resolve(entrou ? {ok: true, status: 200, json: () => Promise.resolve({ok: 1})} : %s); };
%s
require(%s);
window.NP.pedir("/t/exemplo").catch((e) => e.message).then((r) => console.log(JSON.stringify([r, idas])));
"""
SALTO = '{ok: false, status: 0, type: "opaqueredirect", json: () => Promise.reject(new Error("sem corpo"))}'
ENCERROU = '{ok: false, status: 401, json: () => Promise.resolve({ok: false, login: true, sessao_encerrada: true, erro: "A sua sessão do Fracttal venceu."})}'


def _pedir(aceita: str, resposta: str):
    pedir_js = re.sub(r"\{#.*?#\}", "", (NEXUS / "templates" / "_pedir_js.html").read_text(encoding="utf-8"), flags=re.S)
    return _node(PEDIR % (aceita, resposta, pedir_js, json.dumps(str(POCKET / "base.js"))))


@pytest.mark.parametrize("resposta", [SALTO, ENCERROU])
def test_a_sessao_do_nexus_que_acabou_abre_o_pop_up_e_a_leitura_segue(resposta):
    # o SALTO é o 302 do portão para quem já está sem sessão (auth._portao): seguido, ele virava "A resposta chegou vazia."
    r, idas = _pedir("true", resposta)
    assert r == {"ok": 1}
    assert idas == ["/t/exemplo manual", "pop-up", "/t/exemplo manual"]


@pytest.mark.parametrize("resposta, frase", [(SALTO, "A sua sessão terminou. Entre de novo para continuar."), (ENCERROU, "A sua sessão do Fracttal venceu.")])
def test_quem_diz_agora_nao_le_por_que_a_leitura_parou(resposta, frase):
    r, idas = _pedir("false", resposta)
    assert (r, idas) == (frase, ["/t/exemplo manual", "pop-up"])
