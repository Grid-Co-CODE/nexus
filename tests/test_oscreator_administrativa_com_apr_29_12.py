"""A OS administrativa em que o Fracttal pede a APR (29/12/2026, a OS de acompanhamento de chamado aberta em 03/09).

As OS criadas até 13/10/2026 (quando a regra saiu do Fracttal) seguem pedindo a APR para lançar o início e o fim. A tarefa
administrativa é feita na mesa e não tem APR: o "Fazer a tarefa" era recusado (MUST_COMPLETE_SECURITY_VALIDATIONS) e a trava
de 07/12/2026 não deixava concluir sem o registro. Agora só ela, e só com a APR confirmada no Fracttal, fecha sem o registro.
O Fracttal é de mentira; nada vai à rede."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest
from test_oscreator_acomp_30min_20_10 import _memoria_limpa, fila, fracttal  # noqa: F401
from test_oscreator_card_tarefas import JWT, T0, WID, Fracttal, _card, _item, _tarefa  # noqa: F401
from test_oscreator_garantias_atividade_15_11 import cron  # noqa: F401
from test_oscreator_garantias_finalizar_27_11 import ERRO_SEG, _comentado, _finalizar  # noqa: F401

from os_web import criar_app  # noqa: E402

import api  # noqa: E402 — o api.py do clone (o import acima pôs o clone no caminho)
import os_estado  # noqa: E402
import os_execucao  # noqa: E402

INI, FIM = "2026-12-01T09:00:00", "2026-12-01T10:30:00"
APR = {"id_form": 1, "required": True, "json_schema": {"required": ["ok"]}, "values": {}}
STATIC = pathlib.Path(api.__file__).parent / "os_web" / "static"


class ComApr(Fracttal):
    """O Fracttal do card, mais a APR da tarefa e a recusa do registro."""

    def __init__(self, tarefas, itens=(), apr=(APR,), cai=False):
        super().__init__(tarefas, list(itens))
        self.apr, self.cai, self.leu, self.registros, self.salvos = apr, cai, 0, 0, 0

    def rpc(self, metodo, params, timeout=45):
        if metodo == os_execucao.RPC_APR_DA_TAREFA:
            self.leu += 1
            if self.cai:
                raise api.FracttalError("fora")
            return {"success": True, "data": {"pre": list(self.apr), "post": []} if self.apr else None}
        if metodo == os_execucao.RPC_WO_SEC_VALIDATE:
            return {"success": True}
        if metodo == os_execucao.RPC_WO_EXEC_INSERT:
            self.registros += 1
            return {"success": False, "message": "MUST_COMPLETE_SECURITY_VALIDATIONS"}
        return super().rpc(metodo, params, timeout)


def _campo(k, **muda):
    return dict(_tarefa(k), **muda)


def _monta(monkeypatch, f):
    monkeypatch.setattr(api, "_rpc_call", f.rpc)
    fechou = []
    monkeypatch.setattr(api, "concluir_os", lambda wid: fechou.append(wid) or {"ok": True})
    monkeypatch.setattr(api, "current_user_name", lambda: "Pessoa Teste")
    monkeypatch.setattr(api, "salvar_subtarefas", lambda wid, tid, v: setattr(f, "salvos", len(v)) or {"ok": True, "n": len(v)})
    return fechou


def _cliente():
    c = criar_app(segredo="teste", testing=True).test_client()
    with c.session_transaction() as s:
        s["jwt"] = JWT
        s["conta"] = {"nome": "Pessoa Teste", "email": "teste@exemplo.invalid", "perfil": ""}
    return c


# ── a conclusão ────────────────────────────────────────────────────────────────────────────────────
def test_a_administrativa_com_apr_pendente_conclui_sem_o_registro(monkeypatch):
    f = ComApr([_tarefa(1)])
    fechou = _monta(monkeypatch, f)
    r = api.concluir_os_checado(WID)
    assert r["ok"] is True and r["sem_apr"] is True and fechou == [WID] and f.leu == 1


@pytest.mark.parametrize("f", [
    ComApr([_tarefa(1)], apr=()),                                                      # não pede a APR: registre e conclua
    ComApr([_tarefa(1)], apr=(dict(APR, values={"ok": True}),)),                       # a APR já foi feita: o registro entra
    ComApr([_tarefa(1)], apr=(dict(APR, required=False),)),                            # formulário opcional
    ComApr([_tarefa(1)], cai=True),                                                    # não consegui ler: a trava fica
    ComApr([_campo(1, tasks_types_main_description="Corretiva")]),                     # serviço de campo: a APR é de verdade
    ComApr([_tarefa(1), _campo(2, tasks_types_main_description="Preventiva")]),        # uma só de campo já segura a OS
    ComApr([_tarefa(1, INI, None)]),                                                   # já começou: falta encerrar
], ids=["sem-apr", "apr-feita", "opcional", "sem-leitura", "corretiva", "misturada", "iniciada"])
def test_o_resto_segue_travado(monkeypatch, f):
    fechou = _monta(monkeypatch, f)
    r = api.concluir_os_checado(WID)
    assert r["ok"] is False and r["sem_registro"] and fechou == [] and "sem o registro de execução" in r["msg"]


def test_a_de_campo_nem_pergunta_pela_apr(monkeypatch):
    f = ComApr([_campo(1, tasks_types_main_description="Corretiva")])
    _monta(monkeypatch, f)
    api.concluir_os_checado(WID)
    assert f.leu == 0


def test_o_recado_da_conclusao_diz_por_que_ficou_sem_o_registro(monkeypatch):
    fechou = _monta(monkeypatch, ComApr([_tarefa(1)]))
    j = _cliente().post("/os/api/os/%d/concluir" % WID, json={"folio": 15900}).get_json()
    assert j["ok"] is True and fechou == [WID] and "APR" in j["mensagem"] and "cronômetro" not in j["mensagem"]


# ── o "Fazer a tarefa" ─────────────────────────────────────────────────────────────────────────────
def _fazer(c):
    return c.post("/os/api/os/%d/tarefa/%d/executar" % (WID, T0 + 1), json={
        "valores": {str(800000 + 11): "28220"}, "inicio": "2026-12-01T09:00", "fim": "2026-12-01T10:00", "nota": ""})


def test_fazer_a_tarefa_salva_as_subtarefas_e_manda_concluir(monkeypatch):
    f = ComApr([_tarefa(1)], [_item(1, 1)])
    _monta(monkeypatch, f)
    r = _fazer(_cliente())
    j = r.get_json()
    assert r.status_code == 200 and j["ok"] is True and j["aviso"] is True and j["confirmado"] is False
    assert f.salvos == 1 and f.registros == 1
    assert "1 subtarefa salva. O início, o fim e a nota não foram gravados" in j["mensagem"] and "APR" in j["mensagem"] and "Concluir OS" in j["mensagem"]


def test_a_tarefa_de_campo_diz_que_falta_a_apr(monkeypatch):
    f = ComApr([_campo(1, tasks_types_main_description="Corretiva")], [_item(1, 1)])
    _monta(monkeypatch, f)
    r = _fazer(_cliente())
    erro = r.get_json()["erro"]
    assert r.status_code >= 400 and "APR" in erro and "SECURITY" not in erro and "App de Campo" in erro


@pytest.mark.parametrize("tipo, diz", [("Administrativa", "use Concluir OS"), ("Corretiva", "App de Campo")])
def test_o_fazer_os_e_o_cronometro_dizem_o_que_fazer(monkeypatch, tipo, diz):
    _monta(monkeypatch, ComApr([_campo(1, tasks_types_main_description=tipo)], [_item(1, 1)]))
    monkeypatch.setattr(api, "status_da_os", lambda wid: 1)
    monkeypatch.setattr(api, "_ids_tarefas_da_os", lambda wid: [T0 + 1])
    monkeypatch.setattr(api, "execucao_atual", lambda tid: {"estado": "parada"})
    monkeypatch.setattr(api, "historico_execucao", lambda tid: [])
    monkeypatch.setattr(api, "iniciar_execucao", lambda tid: {"ok": False, "erro": "MUST_COMPLETE_SECURITY_VALIDATIONS"})
    mudou = []
    monkeypatch.setattr(api, "mudar_status_os", lambda *a: mudou.append(a) or {"ok": True})
    c = _cliente()
    for url, corpo in (("/os/api/os/%d/fazer" % WID, {"inicio": "2026-12-01T09:00", "fim": "2026-12-01T10:00"}),
                       ("/os/api/os/%d/tarefa/%d/cronometro" % (WID, T0 + 1), {"acao": "iniciar"})):
        r = c.post(url, json=corpo)
        erro = r.get_json()["erro"]
        assert r.status_code >= 400 and diz in erro and "SECURITY" not in erro
    assert mudou == []


# ── o diálogo do Concluir ──────────────────────────────────────────────────────────────────────────
def test_o_dialogo_so_confere_a_apr_na_administrativa(monkeypatch):
    for tipo, marca in (("Administrativa", True), ("Corretiva", False)):
        f = ComApr([_campo(1, tasks_types_main_description=tipo)], [_item(1, 1)])
        monkeypatch.setattr(api, "_rpc_call", f.rpc)
        dlg = _card().split('<template data-dlg="concluir">', 1)[1].split("</template>", 1)[0]
        assert f.leu == 0                                                              # abrir o card não pergunta pela APR
        assert ("data-confere-apr" in dlg) is marca and re.search(r'data-conf="concluir" disabled', dlg)


@pytest.mark.parametrize("apr, dispensa", [((APR,), True), ((), False)])
def test_a_rota_que_o_dialogo_consulta(monkeypatch, apr, dispensa):
    fechou = _monta(monkeypatch, ComApr([_tarefa(1)], apr=apr))
    j = _cliente().get("/os/api/os/%d/registro-dispensado" % WID).get_json()
    assert j == {"ok": True, "dispensa": dispensa} and fechou == []


@pytest.mark.skipif(not shutil.which("node"), reason="sem node")
@pytest.mark.parametrize("pendente", [True, False])
@pytest.mark.parametrize("resposta, livre", [("{dispensa: true}", True), ("{dispensa: false}", False), (None, False)])
def test_o_dialogo_libera_o_botao_so_com_a_confirmacao(resposta, livre, pendente):
    js = (STATIC / "os_acoes.js").read_text(encoding="utf-8")
    fn = re.search(r"  async function conferirApr\(.*?\n  }\n", js, re.S).group(0)
    prog = """
const el = (h) => ({hidden: !!h, disabled: false, textContent: '', removeAttribute(){}});
const bt = {textContent: 'Registrar execução'}, faz = el(); faz.querySelectorAll = () => [bt];
const partes = {'[data-trava-concluir]': el(), '[data-trava-fazer]': faz, '.acoes-pend': %s, '[data-apr-livre]': el(true), '[data-hint]': el()};
const q = (_c, s) => partes[s]; const hint = (d, t) => { partes['[data-hint]'].textContent = t; };
const pedir = async () => { %s };
%s
const ok = el(); ok.disabled = true;
conferirApr({dataset: {wid: '1'}}, {caixa: {}}, ok).then(() => console.log(JSON.stringify(
  {ok: !ok.disabled, trava: !partes['[data-trava-concluir]'].hidden, livre: !partes['[data-apr-livre]'].hidden,
   fazer: faz.hidden ? '' : bt.textContent, hint: partes['[data-hint]'].textContent})));
""" % ("{}" if pendente else "null", "return " + resposta + ";" if resposta else "throw new Error('fora');", fn)
    r = json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert r["ok"] is livre and r["livre"] is livre and r["trava"] is (not livre)
    assert r["hint"] == "" and r["fazer"] == ("Registrar execução" if not livre else "Fazer a tarefa" if pendente else "")


# ── o Finalizar de Garantias passa pela mesma trava ────────────────────────────────────────────────
def test_o_finalizar_do_chamado_conclui_pela_trava_de_verdade(cron, fila, monkeypatch):
    """27/11/2026: o Finalizar já concluía sem o registro nas OS que pedem a APR; a trava de 07/12 passou a barrá-lo, e o teste
    de lá não viu porque troca o `concluir_os_checado`. Aqui a trava é a de verdade."""
    _comentado(cron)
    monkeypatch.setattr(api, "iniciar_execucao", lambda tid, inicio=None: dict(ERRO_SEG))
    monkeypatch.setattr(api, "concluir_os_checado", os_estado.concluir_os_checado)
    fechou = _monta(monkeypatch, ComApr([_tarefa(1)]))
    j = _finalizar().get_json()
    assert j["ok"] is True and fechou and "foi concluída no Fracttal" in j["mensagem"] and "sem o registro da atividade" in j["aviso"]
