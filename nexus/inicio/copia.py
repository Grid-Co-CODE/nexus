"""A cópia de um Início de setor: a página NUNCA espera (12/12/2026).

Cada setor tem as fontes dele (`{"nome": função(app) -> dict}`); cada fonte devolve `{"ok": True, ...}` ou
`{"ok": False, "motivo": "..."}`. `ler(app)` devolve o que há guardado na hora e, vencido (60 s; 30 s depois de falha),
relê por trás, numa thread só. A fonte que levanta vira `ok: False` com o motivo e as outras seguem; a que falha agora
NÃO apaga a leitura boa de antes (ela fica, com `atrasado` dizendo por quê). Nada vira zero por falta de leitura.

`renovando` (13/12/2026) diz à página que a cópia entregue estava vencida e a nova se lê por trás: o bloco se busca de
novo sozinho e troca os números (`data-espera`). `aquecer(app)` é a leitura na thread de quem chama: a ronda do
`quente.py`, ao subir e de 15 em 15 min, para ninguém mais abrir o Início em "Lendo...".

Nos testes (`TESTING`) nada é lido sozinho: o teste chama `atualizar(app, fontes)` com as fontes dele.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

_BRT = timezone(timedelta(hours=-3))


class Copia:
    def __init__(self, nome: str, fontes: dict, validade_s: int = 60, espera_falha_s: int = 30):
        self.nome, self.fontes = nome, fontes
        self.validade_s, self.espera_falha_s = validade_s, espera_falha_s
        self._trava = threading.Lock()
        self._em_curso = False
        self._c = {"t": 0.0, "lido": False, "partes": {}, "lido_em": "", "falhou": False}

    def limpar(self) -> None:
        """Os testes começam sem cópia."""
        with self._trava:
            self._c = {"t": 0.0, "lido": False, "partes": {}, "lido_em": "", "falhou": False}
            self._em_curso = False

    def atualizar(self, app, fontes: dict | None = None) -> None:
        """Relê todas as fontes agora (a thread por trás; os testes chamam direto, com as fontes de mentira)."""
        novas = {}
        try:
            with app.app_context():
                for nome, f in (self.fontes if fontes is None else fontes).items():
                    try:
                        r = f(app)
                        novas[nome] = r if isinstance(r, dict) else {"ok": False, "motivo": "A fonte não respondeu."}
                    except Exception as e:      # noqa: BLE001 — uma parte fora não derruba as outras
                        app.logger.warning("Início de %s: a parte %s não respondeu", self.nome, nome, exc_info=True)
                        novas[nome] = {"ok": False, "motivo": f"Não respondeu agora ({type(e).__name__})."}
        finally:
            with self._trava:
                for nome, r in novas.items():
                    antes = self._c["partes"].get(nome)
                    if not r.get("ok") and antes and antes.get("ok"):
                        # a leitura boa de antes fica na tela, dizendo que a de agora falhou
                        self._c["partes"][nome] = dict(antes, atrasado=r.get("motivo") or "A leitura de agora falhou.")
                    else:
                        self._c["partes"][nome] = r
                self._c.update(t=time.monotonic(), lido=True, lido_em=datetime.now(_BRT).strftime("%d/%m %H:%M"),
                               falhou=any(not r.get("ok") for r in novas.values()) or not novas)
                self._em_curso = False

    def aquecer(self, app) -> bool:
        """Relê agora, na thread de quem chama (a ronda do `quente.py`). Com outra releitura em curso, não começa uma
        segunda. True = releu."""
        with self._trava:
            if self._em_curso:
                return False
            self._em_curso = True
        self.atualizar(app)
        return True

    def ler(self, app, em_fundo: bool = True) -> dict:
        """{"lido", "partes", "lido_em", "renovando"} SEM esperar ninguém. `lido` False = nunca leu (logo depois de
        subir). `renovando` True = a cópia entregue venceu e a nova está sendo lida por trás."""
        agora = time.monotonic()
        with self._trava:
            prazo = self.espera_falha_s if (self._c["falhou"] or not self._c["lido"]) else self.validade_s
            dispara = (not self._c["lido"] or agora - self._c["t"] > prazo) and not self._em_curso
            dispara = dispara and em_fundo and not app.config.get("TESTING")
            if dispara:
                self._em_curso = True
            renovando = self._em_curso
        if dispara:
            threading.Thread(target=self.atualizar, args=(app,), name=f"nexus-inicio-{self.nome}", daemon=True).start()
        with self._trava:
            return {"lido": self._c["lido"], "partes": {k: dict(v) for k, v in self._c["partes"].items()},
                    "lido_em": self._c["lido_em"], "renovando": renovando}
