"""Torre COS: a conexão com o Andamento é reaproveitada entre as leituras (16/12/2026; nexus/cos/andamento.py, `_abrir`).

O caso: as conexões novas que saem do servidor do Nexus perdiam a resposta do aperto de mão em ~50% das vezes, e cada
leitura abria uma. Aqui um servidor HTTP/1.1 de verdade, nesta máquina, conta as conexões: várias leituras, uma conexão.
E o `_abrir` fala como o urlopen (HTTPError, URLError), que é o que o `_pedir` traduz para a tela."""
import gzip
import json
import socket
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nexus.cos import andamento as AND


class _Servidor:
    def __init__(self):
        self.conexoes = 0
        self.pedidos = []
        dono = self

        class Atende(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"               # mantém a conexão aberta entre as respostas

            def setup(self):
                dono.conexoes += 1
                super().setup()

            def do_GET(self):
                dono.pedidos.append((self.path, self.headers.get("X-Nexus-Chave")))
                if self.path.startswith("/nao-existe"):
                    corpo, status = b'{"erro": "nao"}', 404
                else:
                    corpo, status = json.dumps({"ok": self.path}).encode(), 200
                gz = status == 200 and "gzip" in (self.headers.get("Accept-Encoding") or "")
                if gz:
                    corpo = gzip.compress(corpo)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                if gz:
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *a):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Atende)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def fechar(self):
        self.http.shutdown()
        self.http.server_close()


@pytest.fixture
def servidor(monkeypatch):
    monkeypatch.setattr(AND, "_sessao", None)            # uma sessão nova por teste: as conexões contadas são as dele
    s = _Servidor()
    yield s
    s.fechar()


def test_varias_leituras_usam_uma_conexao_so(servidor):
    f = AND.Fonte(url=servidor.url, chave="chave-de-teste")
    for i in range(5):
        assert AND._pedir(f, f"/api/nexus/leitura-{i}") == {"ok": f"/api/nexus/leitura-{i}"}
    assert servidor.conexoes == 1                                    # cinco leituras, um aperto de mão
    assert [c for _, c in servidor.pedidos] == ["chave-de-teste"] * 5  # e a chave em todas


def test_o_gzip_do_andamento_e_aberto_uma_vez_so(servidor):
    # o `_pedir` pede gzip; quem abre é o requests, e o `_corpo` não abre de novo (abriria um JSON, e quebraria)
    assert AND._pedir(AND.Fonte(url=servidor.url, chave="k"), "/api/nexus/geracao") == {"ok": "/api/nexus/geracao"}


def test_a_resposta_de_erro_vira_a_frase_da_tela(servidor):
    with pytest.raises(AND.FonteErro, match="não tem este cliente") as ex:
        AND._pedir(AND.Fonte(url=servidor.url, chave="k"), "/nao-existe")
    assert ex.value.codigo == 404


def test_quem_nao_conecta_vira_urlerror(monkeypatch):
    monkeypatch.setattr(AND, "_sessao", None)
    monkeypatch.setattr(AND, "CONECTAR_S", 1)
    with socket.socket() as s:                                       # uma porta livre, sem ninguém escutando
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    req = urllib.request.Request(f"http://127.0.0.1:{porta}/api/nexus/geracao")
    with pytest.raises(urllib.error.URLError):
        AND._abrir(req, timeout=2)
    with pytest.raises(AND.FonteErro, match=r"não respondeu \(URLError\)"):
        AND._pedir(AND.Fonte(url=f"http://127.0.0.1:{porta}", chave="k"), "/api/nexus/geracao", timeout=2)
