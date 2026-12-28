"""Ponte do Nexus para o clone do OS Creator Web (os_creator/os_web, nesta pasta).

Por que DENTRO do Nexus, e não um segundo serviço com proxy como a plataforma faz com o 5090: é um processo só
para subir e acompanhar, e o portão de login do Nexus vale sem esforço — a ponte é uma rota do Nexus, então o
`before_request` do portão roda antes dela. O clone continua sendo um app Flask à parte (sessão própria no cookie
`os_sessao`, Path=/os; templates e estáticos dele); a ponte só entrega a requisição a ele e devolve a resposta.

DENTRO da casca do Nexus, numa moldura, com o menu lateral à vista (Levi, 30/09: "quero que continue no espaço do
Nexus aparecendo a aba lateral"). Até então abria em tela cheia, porque o clone decide se é a casca olhando
`window.top`: numa moldura do Nexus, `window.top` é o Nexus, então a casca dele não ligava as abas (achava que era
uma aba dentro de outra casca) e o login dele fugia da moldura e tomava a janela. A ponte troca, na resposta,
`window.top` por `window.__osTopo()`: a janela mais alta que ainda é do OS Creator. Fora do Nexus ela é o próprio
`window.top`, então o comportamento no supervisório é o mesmo.

Os ajustes do Nexus são feitos aqui, na resposta, e não nos arquivos do clone: até 31/10/2026 o clone era mantido idêntico
ao do oem (o app de mesa, hoje congelado), e o desenho ficou como estava.
"""
import hashlib
import hmac
import logging
import os
import re
import sys
import threading
import time
from urllib.parse import urlsplit

from flask import Blueprint, current_app, render_template, request, session
from flask.sessions import SecureCookieSessionInterface

from ...cadastro import setor_ids as SID
from ...prefixo import ja_na_raiz, na_raiz, raiz, sem_raiz

AQUI = os.path.dirname(os.path.abspath(__file__))
# O serviço original roda com a pasta atual em os_creator (os_web.cmd): é de lá que ele importa `api`, `steps`...
RAIZ_CLONE = os.path.join(AQUI, "os_creator")

# Cada tela da torre abre o OS Creator na seção dela. Tela aberta sozinha vai para a casca do OS Creator com ela
# numa aba (base.html do clone).
DESTINOS = {
    "inicio": "/os/",
    "historico": "/os/historico",
    "ativos": "/os/ativos",
    # um item por setor (Levi, 04/10): o mesmo endereço do card do setor na tela inicial do OS Creator
    "performance": "/os/performance",
    "cos": "/os/cos",
    "pcm": "/os/setor/pcm",
    "chamados": "/os/chamados",
    "tradicional": "/os/tradicional",          # a OS do zero (12/11/2026)
    "solicitacao": "/os/solicitacao",
    "clonagem": "/os/clonar",
}

# O topo do OS Creator, dentro do Nexus (Levi, 04/10/2026):
# - sem o "← Plataforma" (no supervisório, "/" é a Plataforma de Performance): o menu lateral do Nexus já leva a
#   qualquer lugar, e o botão só abria um Nexus dentro do outro;
# - sem o símbolo e o "Grid Co." (o topo do Nexus já tem), só o "Sistema de Ordens de Serviço", centralizado.
_VOLTAR_DE = (b'<a class="os-topo-voltar" href="/" title="Voltar para a Plataforma de Performance">'
              b'&larr; Plataforma</a>')
# Tickets de performance saiu do Nexus (Levi, 12/10/2026: "pode excluir essa seção e o código dela!" e "Isso você não
# levará para o oem"): a tela foi apagada da cópia, e os links que os arquivos do clone ainda desenham para ela (o card
# "Tickets" da Performance e a pílula no card do setor, no Início) saem aqui, na resposta.
# Garantias sem o "← Chamados" no Nexus (Levi, 28/10/2026: "Em garantias tire esse botão de voltar para chamados"): o
# Nexus chega ao quadro pelo menu (Chamados > Garantias); no oem, sozinho, a volta ao card de Chamados fica. Só o voltar
# do quadro (para /os/chamados); o "← Acompanhamento" da tela de um chamado fica.
_SEM_VOLTAR_CHAMADOS = re.compile(rb'<a class="ac-volta" href="/os/chamados">[^<]*</a>')
_SEM_TICKETS = re.compile(rb'<a\b[^>]*\bhref="/os/tickets(?:[?#][^"]*)?"[^>]*>.*?</a>\s*', re.S)
_MARCA_DE = ('<img src="/os/assets/grid-icon.png" alt="" class="os-simbolo">\n'
             '    <div><div class="os-n1">Grid Co.</div><div class="os-n2">Sistema de Ordens de Serviço</div></div>').encode()
_MARCA_PARA = '<div class="os-n2 os-n2--nexus">Sistema de Ordens de Serviço</div>'.encode()
# Sem a faixa de abas dentro do Nexus (Levi, 12/10/2026: "tire a visão de abas da parte de cima pois como já temos as
# abas laterais, fica redundante, para um sistema separado, quero passar a impressão de unidade!"): some a faixa da casca
# e a fixa da tela aberta sozinha (as duas são .os-tabs). As telas abertas continuam vivas na casca (o "carregamento" que
# ele quer manter): o menu lateral acende a de cada item, já carregada. No 5090 do supervisório nada muda.
# O botão de recolher o topo morava na faixa: quem tinha recolhido (o osTopoRecolhido do navegador) ficaria sem o topo e
# sem como abri-lo; no Nexus o topo fica sempre à mostra (menos dentro de uma aba, onde a casca já o esconde).
# Sem o 2º cabeçalho DENTRO do Nexus (13/10/2026, Levi: "suma esse 2° cabeçalho tanto de OS Creator Web quanto de
# plataforma de performance! Dá a impressão que é uma tela dentro de uma tela!"): a tela logo abaixo do Nexus (a casca, o
# login, o card da OS) marca o <html> com os-no-nexus antes de pintar, e o topo dela some; quem entrou (o avatar, o nome e
# o perfil) e o Sair moram no topo do Nexus (base.html). Aberta sozinha no navegador, sem o Nexus em cima, a tela segue
# com o topo: é o único lugar com o nome e o sair. As telas dentro de uma aba já não tinham topo (os-embutido).
_MARCA_NO_NEXUS = (b'<script>try { if (window.parent !== window && '
                   b'window.parent.document.documentElement.hasAttribute("data-nexus")) '
                   b'document.documentElement.classList.add("os-no-nexus"); } catch (e) {}</script>')
_ESTILO_NEXUS = (b'<style>.os-n2--nexus{font-size:13px;line-height:1;align-self:center}'
                 b'.os-tabs{display:none!important}'
                 b'html:not(.os-embutido):not(.os-no-nexus) body.os-sem-topo .os-header{display:flex!important}'
                 b'html:not(.os-embutido):not(.os-no-nexus) body.os-sem-topo .os-sep{display:block!important}'
                 b'html.os-no-nexus .os-header,html.os-no-nexus .os-sep{display:none!important}</style>')

# A janela POR CIMA do Tempo real (13/10/2026, Levi: "Em performance > tempo real > criar OS ao invés de direcionar para o
# OS Creator aparece a tela de criação de OS sobrepondo toda a tela dando um blur de fundo, assim que a pessoa finaliza a
# OS só aparece a notificação de criação!"): a plataforma abre a tela de criação com ?janela=1 num iframe que cobre a tela.
# Aqui ela sai sem o topo (a marca os-no-nexus) e avisa a página de baixo quando o POST da criação responde ok
# (`{gc: "os-criada", mensagem, detalhes, falhas}`), para a janela fechar e a notificação aparecer. O código do OS Creator
# não muda: quem embrulha o fetch é esta resposta. Desde 13/11/2026 (o Criar OS do prontuário da usina, `criar_os`, mais
# abaixo) vale também a criação de dois níveis (`/os/api/solicitacao/<setor>/criar`), a mensagem da inspeção vem do
# `texto` dela, e `falhas` diz quantas não saíram na criação em lote (a janela com falha fica aberta).
_JANELA_OS = (rb'<script>document.documentElement.classList.add("os-no-nexus","os-janela");'
              rb'(function(){var f=window.fetch;if(!f)return;window.fetch=function(u,o){var p=f.apply(this,arguments);'
              rb'try{if(/\/os\/api\/[a-z_-]+(\/[a-z_-]+)?\/criar(\?|$)/.test(String(u))&&o&&String(o.method||"").toUpperCase()==="POST"){'
              rb'p.then(function(r){return r.clone().json().then(function(j){if(r.ok&&j&&j.ok&&window.parent!==window)'
              rb'window.parent.postMessage({gc:"os-criada",mensagem:j.mensagem||j.texto||"",detalhes:j.detalhes||[],'
              rb'falhas:j.falhas||0},location.origin);});}).catch(function(){});}}catch(e){}return p;};})();</script>')

# Sobe de moldura em moldura até a de baixo do Nexus (o <html data-nexus>). Sem Nexus em cima, chega ao topo e é o
# window.top de sempre. Moldura de outro domínio (o supervisório embutido na Engenharia) para a subida no try.
_TOPO_OS = (b'<script>window.__osTopo = function () { var w = window; try { while (w.parent !== w && '
            b'!w.parent.document.documentElement.hasAttribute("data-nexus")) w = w.parent; } catch (e) {} '
            b'return w; };</script>')
_TROCAS_HTML = [
    (b"window.top !== window.self", b"window.__osTopo() !== window.self"),
    (b"window.top.location.href", b"window.__osTopo().location.href"),
]
# O abas.js liga a casca só quando ela não tem pai; dentro do Nexus ela tem, e o pai é o Nexus.
# E a casca só ouve as molduras das próprias abas: o menu lateral do Nexus ganha uma porta própria, para abrir a tela
# como ABA NOVA na faixa do OS Creator, sem recarregar a casca e sem perder as abas abertas (Levi, 04/10/2026: "os
# botões laterais devem contribuir em adicionar novas abas também na tela acima").
_OUVIR_NEXUS = b"""    window.addEventListener('message', function (e) {
      if (e.origin !== location.origin || e.source !== window.parent) return;
      const d = e.data;
      if (!d || d.nexusOs !== 1 || !d.url) return;
      if (d.url === '/os/') ativar('inicio', {focar: true}); else abrir(d.url, d.rotulo);
    });
"""
_ANCORA_MENSAGEM = b"    window.addEventListener('message', function (e) {\n"
# Sem a faixa (12/10/2026), ninguém fecha aba pelo X: a casca do Nexus guarda no máximo _ABAS_MAX telas além do Início, e
# a que foi acesa há mais tempo sai quando abre uma a mais (a ativa nunca). 12 cabe os 9 itens do menu lateral da torre
# e mais três (uma OS aberta, uma clonagem): cada aba é uma moldura viva, e sem teto elas se acumulavam a sessão inteira.
_ABAS_MAX = 12
_USO_DE = b"    let abas = [], ativa = 'inicio', seq = 0;\n"
_USO_PARA = _USO_DE + b"    const uso = {}; let relogio = 0;                     // Nexus: quando cada aba foi acesa\n"
_ACENDER_DE = b"      ativa = id;\n"
_ACENDER_PARA = b"      ativa = id; uso[id] = ++relogio;\n"
_LIMITE_DE = b"      seq += 1;\n"
_LIMITE_PARA = (b"      if (abas.length >= %d) {                            // Nexus: sem a faixa, a mais antiga sai\n"
                b"        const velha = abas.filter(function (b) { return b.id !== ativa; })\n"
                b"          .sort(function (x, y) { return (uso[x.id] || 0) - (uso[y.id] || 0); })[0];\n"
                b"        if (velha) fechar(velha.id);\n"
                b"      }\n" % _ABAS_MAX) + _LIMITE_DE
_TROCAS_ABAS = [(b"if (window.parent === window) casca();", b"if (window.__osTopo() === window) casca();"),
                (_ANCORA_MENSAGEM, _OUVIR_NEXUS + _ANCORA_MENSAGEM),
                (_USO_DE, _USO_PARA), (_ACENDER_DE, _ACENDER_PARA), (_LIMITE_DE, _LIMITE_PARA)]

# Tema claro (Levi, 09/10/2026: "faltou o tema claro do OS Creator Web, não está sincronizando com o botão do Nexus"). O
# clone não lê o cookie do Nexus: quem decide é a ponte, pelo mesmo casca.tema_do_pedido das páginas do Nexus.
# - No claro, o <html> da página já sai com data-tema="claro": o servidor desenha, e a página nasce clara, sem piscar o navy.
#   As cores moram no próprio clone (o par :where(html[data-tema="claro"]) no fim de cada .css do os_web/static); sem o
#   atributo (a página aberta sozinha, como no oem) nada muda.
# - No escuro (o padrão, cookie ausente ou desconhecido) o atributo NÃO entra: o HTML do escuro é o de sempre.
# - Em toda página, o oscreator/_tema_os.html (o _tema_cabeca.html do Nexus) refaz a conta antes de pintar e ouve a troca
#   feita em outra aba. A troca na mesma aba chega pelo botão do Nexus (base.html), moldura por moldura.
_HTML_ABRE = re.compile(rb"<html(?=[\s>])", re.I)
_META_CHARSET = re.compile(rb"<meta charset=[^>]*>", re.I)

_METODOS = ["GET", "POST", "PUT", "PATCH", "DELETE"]
# O aviso do app de DESKTOP quando o JWT do Fracttal venceu e não renovou (api._rpc_headers). Na web ele aparecia na
# tela (Levi, 05/10/2026: "Em histórico de OS do OS Creator Web do Nexus, tem que voltar a logar no Fracttal"): aqui
# vira o que a web faz com sessão morta, voltar ao login, sem mexer no clone.
_JWT_VENCIDO = b"cole um novo em fracttal_login.txt"


def _trocar(corpo: bytes, de: bytes, para: bytes) -> bytes:
    """Troca com a quebra de linha que o arquivo tiver: num clone do Windows (git com core.autocrlf) o clone sai em
    CRLF, e a troca com LF não achava nada (05/10/2026, ensaio da T.I.: a porta do menu lateral não entrava no
    abas.js, sem erro nenhum)."""
    corpo = corpo.replace(de, para)
    if b"\n" in de:
        corpo = corpo.replace(de.replace(b"\n", b"\r\n"), para.replace(b"\n", b"\r\n"))
    return corpo


# ── o prefixo do Nexus no OS Creator embutido (09/10/2026, porta única) ───────────────────────────────────────────
# Levi: "a partir de segunda quero o Nexus como link principal". No servidor o Nexus mora em /nexus (NEXUS_PREFIXO), e o
# clone escreve /os/... na raiz em ~220 lugares (templates, .js e o JSON das rotas): seguidos ao pé da letra, eles levavam
# à PLATAFORMA (que tem o próprio /os/). O clone escreve /os na raiz (ele roda sozinho na raiz, no 5090 do oem); quem põe
# o prefixo é a ponte, na resposta, como já fazia com o resto:
# - HTML, JavaScript e JSON: "/os, '/os, `/os e (/os ganham o prefixo (um caminho do clone começa sempre logo depois de
#   aspas ou parêntese). Fica de fora o value="/os/...": é o `next` do formulário de login, que o clone só aceita sem o
#   prefixo (`_destino_local`). O `next=/os/...` dentro de um endereço também fica (vem depois de "=").
# - Location do redirecionamento que começa por /os ganha o prefixo (o url_for do clone já sai com ele: o clone recebe o
#   SCRIPT_NAME do Nexus).
# - O `next` que chega com o prefixo (o JavaScript do clone monta o next com o location.pathname) sai dele antes de ir ao
#   clone.
# - As EXPRESSÕES REGULARES do clone que testam o caminho (/^\/os\/[^/]/ no abas.js, /^\/os(\/|$)/ no carga.js) também
#   ganham o prefixo, escrito como na expressão (^\/nexus\/os). Revisão de 10/10/2026: só as aspas e o parêntese eram
#   cobertos; debaixo do /nexus o location.pathname é /nexus/os/..., as regras das abas davam "não é tela nossa", e todo
#   item da torre OS Creator abria o Início, os cartões não abriam aba e o "Clonar esta OS" caía no Início.
# Na raiz (o PC, a fase 4) nada disso roda: a resposta é a de sempre, byte a byte.
_DO_CLONE = re.compile(rb"(value=)?([\"'`(])/os(?=[/\"'`?#)])")
_REGEX_DO_CLONE = re.compile(rb"\^\\/os(?=\\/|[(?$])")
_MIMES_COM_CAMINHO = ("text/html", "text/javascript", "application/javascript", "application/json")


def _no_prefixo(corpo: bytes, base: str) -> bytes:
    prefixo = base.encode()
    corpo = _DO_CLONE.sub(lambda m: m.group(0) if m.group(1) else m.group(2) + prefixo + b"/os", corpo)
    # na expressão regular a barra vai escapada e o ponto também (o prefixo só tem letra, número, ponto, hífen e _)
    na_regex = prefixo.replace(b".", b"\\.").replace(b"/", b"\\/")
    return _REGEX_DO_CLONE.sub(lambda m: b"^" + na_regex + b"\\/os", corpo)


def _next_sem_prefixo(environ: dict, base: str) -> None:
    """O `next` da consulta com o prefixo (/nexus/os/x) vira o do clone (/os/x): o login dele só devolve para /os/...;
    com o prefixo, mandava a pessoa ao Início do OS Creator em vez da tela de onde ela veio."""
    from urllib.parse import parse_qsl, urlencode
    consulta = environ.get("QUERY_STRING") or ""
    if "next=" not in consulta:
        return
    pares = parse_qsl(consulta, keep_blank_values=True)
    novos = [(k, sem_raiz(v) if k == "next" and ja_na_raiz(v, base) else v) for k, v in pares]
    if novos != pares:
        environ["QUERY_STRING"] = urlencode(novos)


_trava = threading.Lock()

# Sem prefixo de propósito: o OS Creator gera links /os/... absolutos, e o cookie dele vale só em /os.
bp_raiz = Blueprint("os_web_ponte", __name__)


def _segredo(app) -> str:
    """Chave do cookie do clone, derivada da do Nexus: não é a do supervisório (que mora no %APPDATA%) nem a do
    Nexus. Trocar a NEXUS_SECRET_KEY encerra as duas sessões juntas — e não há segredo novo para guardar."""
    return hmac.new(str(app.config["SECRET_KEY"]).encode(), b"nexus/os_web", hashlib.sha256).hexdigest()


def token_do_banco_para_o_clone(config, ambiente=None) -> bool:
    """Põe no ambiente do processo o GRIDCO_SQL_TOKEN que o Nexus leu do .env dele. True se pôs.

    O Nexus lê o .env para o `app.config` e não mexe no ambiente (`nexus.config.ler_ambiente`); o clone procura o token
    no ambiente (`tickets_escrita._token`: ambiente → cofre do Windows → pasta do usuário → tokens.txt). No servidor não
    há cofre nem pasta do usuário, e o .env do clone só traz a credencial do Fracttal: as observações do Acompanhamento
    de chamados, os modelos do Controle de fornecedores e os temas abriam só para ler (Levi, 19/10/2026, em Garantias:
    "também não está sendo possível digitar observações"). O que já estiver no ambiente vale mais, como sempre."""
    ambiente = os.environ if ambiente is None else ambiente
    tk = str(config.get("GRIDCO_SQL_TOKEN") or "").strip()
    if not tk or str(ambiente.get("GRIDCO_SQL_TOKEN") or "").strip():
        return False
    ambiente["GRIDCO_SQL_TOKEN"] = tk
    return True


def ligar_catalogo_de_ativos(app) -> None:
    """Diz ao catálogo de ativos central (`os_creator/ativos_central.py`, 31/10/2026, etapa 2 do canto central) onde mora a
    cópia dele em disco e de onde ler a foto do banco. O catálogo é UM por processo, para todas as telas; ele nasce, sem
    perguntar ao Fracttal, da cópia em disco (`<pasta de dados do clone>/oscreator/ativos.json.gz`), do `assets_cache.json`
    antigo (migrado uma vez, ao lado da cópia nova) ou da foto dos ativos no banco, nesta ordem (`ativos_banco`).

    Nos testes o disco não: a pasta de dados do clone é a do usuário da máquina (%APPDATA%), e um teste não lê nem grava
    nela (o catálogo vive só na memória)."""
    if RAIZ_CLONE not in sys.path:
        sys.path.append(RAIZ_CLONE)
    import api
    import ativos_central
    from . import ativos_banco
    if not app.config.get("TESTING"):
        ativos_central.configurar(os.path.join(api._data_dir(), "oscreator"), legado=api.ASSETS_CACHE_LEGADO)
    ativos_central.ligar_fonte_do_banco(ativos_banco.leitor(app))


def ligar_lista_de_os(app) -> None:
    """Diz à lista central de OS (`os_creator/os_central.py`, 31/10/2026, etapa 3 do canto central) onde mora a cópia dela em
    disco (`<pasta de dados do clone>/oscreator/os_central.json.gz`, ao lado da dos ativos). A lista é UMA por processo e nasce
    da cópia, sem perguntar ao Fracttal. Nas duas máquinas: no PC ela guarda o que as ações do OS Creator mudaram; o leitor em
    faixas só liga no servidor. Nos testes o disco não (a pasta é a do usuário da máquina): a lista vive só na memória."""
    if RAIZ_CLONE not in sys.path:
        sys.path.append(RAIZ_CLONE)
    import api
    import os_central
    if not app.config.get("TESTING"):
        os_central.configurar(os.path.join(api._data_dir(), "oscreator"))


def chave_dos_catalogos(app) -> bytes:
    """A chave do HMAC do e-mail no catálogo de pessoas do OS Creator (`os_creator/catalogos.py`), derivada da do Nexus como
    a do cookie do clone (`_segredo`), mas para outro uso: o pessoal vai ao disco sem o e-mail, e a pessoa logada é achada pelo
    HMAC dele. Trocar a NEXUS_SECRET_KEY só faz a cópia de antes ser ignorada e o pessoal ser relido uma vez."""
    return hmac.new(str(app.config["SECRET_KEY"]).encode(), b"nexus/oscreator/catalogos/email", hashlib.sha256).digest()


def ligar_catalogos(app) -> None:
    """Diz aos catálogos pequenos do OS Creator (`os_creator/catalogos.py`, 31/10/2026, etapa 4 do canto central: as pessoas,
    as etiquetas, os tipos, as falhas, os status, os motivos e os planos da Performance) onde mora a cópia em disco deles
    (`<pasta de dados do clone>/oscreator/catalogos/`) e a chave do e-mail, e os aquece por trás (só o disco, nunca o
    Fracttal). Nas duas máquinas; o laço das pessoas pelo REST só o `servir.py` liga (`catalogos_leitor.ligar`). Nos testes o disco
    não (a pasta é a do usuário da máquina): os catálogos vivem só na memória."""
    if RAIZ_CLONE not in sys.path:
        sys.path.append(RAIZ_CLONE)
    import api
    import catalogos
    if not app.config.get("TESTING"):
        catalogos.configurar(os.path.join(api._data_dir(), "oscreator", "catalogos"), chave=chave_dos_catalogos(app))
        catalogos.aquecer()


def ligar_garantias(app) -> None:
    """Diz ao Garantias (o Acompanhamento de chamados, `os_web/rotas_acomp.py`) onde mora a cópia em disco do quadro
    dividido e dos tickets das concluídas (`<pasta de dados do clone>/oscreator/garantias/`, 03/11/2026), para o reinício
    do servidor não esvaziar a tela. Nos testes o disco não (a pasta é a do usuário da máquina): só a memória."""
    if RAIZ_CLONE not in sys.path:
        sys.path.append(RAIZ_CLONE)
    import api
    from os_web import rotas_acomp
    if not app.config.get("TESTING"):
        rotas_acomp.configurar_disco(os.path.join(api._data_dir(), "oscreator", "garantias"))
        # as administrativas das Inspeções realizadas (08/11/2026): as pendentes e as criadas, ao lado da cópia do quadro
        from os_web import acomp_cadeia
        acomp_cadeia.configurar_pasta(os.path.join(api._data_dir(), "oscreator", "garantias"))
        # a equipe de chamados escolhida pela tela (16/11/2026): no mesmo lugar
        from os_web import acomp_equipe
        acomp_equipe.configurar_pasta(os.path.join(api._data_dir(), "oscreator", "garantias"))


def modulo_do_clone(nome: str):
    """Um módulo do OS Creator pelo nome com que o clone o importa (`api`, `ativos_central`, `ativos_leitor`, `os_leitor`,
    `catalogos`, `catalogos_leitor`), com a pasta do clone no `sys.path`. É o MESMO módulo que as telas usam: importado por outro caminho (como
    pacote do Nexus) ele seria uma segunda cópia, com um segundo catálogo (ou uma segunda lista de OS) na memória. Quem usa é o
    `servir.py`, para ligar os leitores do canto central ao subir."""
    if RAIZ_CLONE not in sys.path:
        sys.path.append(RAIZ_CLONE)
    import importlib
    return importlib.import_module(nome)


# Os leitores do canto central que o servidor liga ao subir (`servir.py`): os ativos, a lista de OS e os catálogos pequenos.
LEITORES_DO_CLONE = ("ativos_leitor", "os_leitor", "catalogos_leitor")
FALHOS = "nexus_leitores_do_clone_falhos"      # app.extensions: {nome do leitor: o erro curto}, para o Raio-X dizer que não ligou


def ligar_leitor_do_clone(app, nome: str) -> bool:
    """Liga o leitor `nome` do OS Creator (um de `LEITORES_DO_CLONE`) neste app. Quem chama é o `servir.py`, ao subir.

    Importar o leitor é importar o clone (o `ativos_central`, a `os_central`, o `catalogos`, o `api`...), e isso agora acontece NA
    SUBIDA do Nexus: antes (até a revisão final de 31/10/2026) o clone só carregava no 1º pedido ao /os/, dentro de um `try`
    (`clone`), e um clone quebrado deixava o Nexus no ar, com o OS Creator fora. Um erro de import ou do `ligar` aqui derrubaria o
    Nexus inteiro, e o `Restart=always` o deixaria caindo em laço. Por isso o erro vai ao log com a pilha, o Nexus sobe sem o
    leitor (as telas leem ao vivo), e o Raio-X diz que ele não ligou (`FALHOS`). O portão do deploy (`deploy/conferir_boot.py`)
    importa os mesmos módulos antes do restart e pega o clone quebrado de antemão. True se ligou."""
    try:
        modulo_do_clone(nome).ligar(app)
        app.extensions.get(FALHOS, {}).pop(nome, None)
        return True
    except Exception as e:                  # noqa: BLE001 — SyntaxError, ImportError, o que o ligar levantar: o Nexus sobe
        logging.exception("OS Creator: o leitor %s não ligou; o Nexus sobe sem ele e as telas leem ao vivo", nome)
        app.extensions.setdefault(FALHOS, {})[nome] = "%s: %s" % (type(e).__name__, str(e)[:200])
        return False


def membros_do_setor(app):
    """O gancho `solic_eng_web.MEMBROS_DO_SETOR`: (setor da Nova solicitação) → os ids do Fracttal de quem está hoje no
    setor do Nexus com esse papel (a última decisão de cada pessoa no livro `nexus_setores`, guardado 1 min), em texto; None
    quando o setor não é dos do Nexus ou não deu para ler o livro (a tela diz). O id do Fracttal da pessoa é o
    `id_personnel` que o OS Creator usa no responsável."""
    from ...cadastro import setor_ids
    por_setor = {"performance": setor_ids.PERFORMANCE}

    def membros(setor):
        sid = por_setor.get(str(setor or ""))
        if sid is None:
            return None
        try:
            with app.app_context():
                from ...cadastro import setores as S
                from ...dados import conexao
                st = S.ler(*conexao.banco())
        except Exception:        # noqa: BLE001 — sem banco: a tela diz que não leu os setores
            logging.exception("OS Creator: os setores do Nexus não foram lidos para a Nova solicitação")
            return None
        if st.get("erro") and not st.get("decisoes"):
            return None
        return {str(fid) for fid, s in S.vigentes(st.get("decisoes") or []).items() if s == sid}
    return membros


def _criar_clone(app):
    # append, não insert: o que já está instalado continua vencendo; os nomes do clone (api, steps, tickets_*...)
    # não existem no Nexus nem na biblioteca padrão
    if RAIZ_CLONE not in sys.path:
        sys.path.append(RAIZ_CLONE)
    # nos testes, não: o ambiente é do processo inteiro, e o token falso de um teste ficaria para os seguintes
    if not app.config.get("TESTING"):
        token_do_banco_para_o_clone(app.config)
    from os_web import criar_app

    clone = criar_app(segredo=_segredo(app))
    try:
        ligar_catalogo_de_ativos(app)
    except Exception:            # noqa: BLE001 — sem ligar, o catálogo vive só na memória e nasce do Fracttal, como antes
        logging.exception("OS Creator: o catálogo de ativos não foi ligado à pasta de dados nem ao banco")
    try:
        ligar_lista_de_os(app)
    except Exception:            # noqa: BLE001 — sem ligar, a lista de OS vive só na memória (as telas vão ao vivo)
        logging.exception("OS Creator: a lista central de OS não foi ligada à pasta de dados")
    try:
        ligar_catalogos(app)
    except Exception:            # noqa: BLE001 — sem ligar, os catálogos vivem só na memória (o reinício relê do Fracttal)
        logging.exception("OS Creator: os catálogos pequenos não foram ligados à pasta de dados")
    try:
        ligar_garantias(app)
    except Exception:            # noqa: BLE001 — sem ligar, o Garantias vive só na memória (o reinício relê do Fracttal)
        logging.exception("OS Creator: o Garantias não foi ligado à pasta de dados")
    # o aviso "Sua solicitação gerou uma OS" no sino, gravado quando o PCM aprova (04/11/2026; nexus/comando/avisos.py)
    from os_web import rotas_solic

    from ...comando import avisos
    rotas_solic.AO_APROVAR = avisos.ao_aprovar(app)
    # o Responsável UFV dos chamados de Garantias, pelo cadastro do Nexus (28/10/2026; nexus/torres/chamados/ufv.py)
    from os_web import rotas_acomp

    from ..chamados import ufv
    rotas_acomp.RESPONSAVEL_UFV = ufv.ligar(app)
    # as subtarefas padrão de cada atividade da Performance, no livro do Nexus (05/11/2026; subtarefas_padrao.py)
    from os_web import perf_web

    from . import subtarefas_padrao
    perf_web.SUBTAREFAS_PADRAO = subtarefas_padrao.ligar(app)
    # a equipe da Performance na Nova solicitação (06/11/2026, Levi: "Já tem no setor da performance em base > acessos"):
    # quem está no setor Performance em Base → Acessos → Pessoas e setores, no contexto do Nexus
    from os_web import solic_eng_web
    solic_eng_web.MEMBROS_DO_SETOR = membros_do_setor(app)
    # o Solicitante de cada OS no Histórico (12/11/2026, o filtro Solicitante): as solicitações do Fracttal lidas por trás
    from os_web import rotas as rotas_do_clone

    from ...comando import solicitacoes_fracttal as SF
    rotas_do_clone.SOLICITANTE_DA_OS = SF.ligar_historico(app)
    # o Pedir com IA pelo Claude Sonnet 5.5 (16/12/2026, Levi: "não quero que use a chave do Open Router [...] Use a chave
    # do Claude"; era a chave 4 do OpenRouter desde 15/11): a chave da Anthropic da tela Base › Chaves das fontes › IA,
    # relida a cada pedido (a tela a troca sem reiniciar), e o gasto no registro e no teto do mês da Nexus IA
    from os_web import solic_ia

    from ...comando import ia as nexus_ia
    solic_ia.CHAVE = lambda: nexus_ia.chave(app.config, "anthropic")
    solic_ia.LIBERADO = lambda: nexus_ia.pago_liberado(app.config)
    solic_ia.REGISTRAR = lambda res, setor, quem: registrar_pedir_com_ia(app, res, setor, quem)
    # os POPs que montam as subtarefas do Pedir com IA sem tema (30/11/2026): o Markdown de cada POP, cifrado no banco do
    # Nexus (área pops_om do livro de textos reservados), porque o conteúdo é da empresa e o repositório é público
    from os_web import solic_pops

    from . import pops_reservados
    solic_pops.FONTE = pops_reservados.ligar(app)
    # o canal de abertura dos fabricantes que traz e-mail (19/11/2026): saiu do código, que é público, e vem cifrado do
    # banco do Nexus (canais_reservados.py); conferido antes de cada rota do clone, para o "Como abrir", o Raio X e o
    # Controle de fornecedores mostrarem o canal inteiro
    import chamado_modelos_store as modelos_do_clone

    from . import canais_reservados
    modelos_do_clone.CANAIS_RESERVADOS = canais_reservados.ligar(app)
    clone.before_request(modelos_do_clone.canais_em_dia)
    # o original fala http com a plataforma na mesma máquina; aqui o cookie segue o do Nexus (Secure no servidor)
    clone.config["SESSION_COOKIE_SECURE"] = bool(app.config.get("SESSION_COOKIE_SECURE"))
    # e mora no /os do Nexus, debaixo do prefixo em que ele roda (o clone fixa "/os", que debaixo de /nexus não ia ao
    # /nexus/os/... e ia ao /os/ da PLATAFORMA; spec da porta única, 5.1). Na raiz, "/os" como sempre.
    clone.session_interface = _SessaoDoClone()
    return clone


class _SessaoDoClone(SecureCookieSessionInterface):
    def get_cookie_path(self, app):
        return raiz() + "/os"


def clone(app):
    """O app do clone, criado na primeira vez que alguém abre /os/ (e não na subida do Nexus): quem não usa o
    OS Creator não paga o app dele, e um clone quebrado não impede o Nexus de subir. Os MÓDULOS do clone o `servir.py` já
    importa na subida, ao ligar os leitores do canto central, cada um num try (`ligar_leitor_do_clone`).

    Os ganchos guardam o app do Nexus, e nunca o `current_app`: a tela da Zeladoria abria o clone com ele, e dentro do clone
    ele é o próprio clone, sem as chaves do Nexus. O Pedir com IA sumia de todos até o reinício seguinte (25/12/2026)."""
    app = getattr(app, "_get_current_object", lambda: app)()
    ext = app.extensions
    if "os_web_clone" not in ext:
        with _trava:
            if "os_web_clone" not in ext:
                ext["os_web_clone"] = _criar_clone(app)
    return ext["os_web_clone"]


def sessao_do_os(app) -> dict:
    """A sessão do OS Creator deste pedido (o cookie `os_sessao`, que o navegador só manda para /os), ou {}."""
    alvo = clone(app)
    return dict(alvo.session_interface.open_session(alvo, request) or {})


def _sessao_os_na_resposta(alvo, resp) -> dict | None:
    """A sessão do OS Creator que a resposta do clone grava (o Set-Cookie do `os_sessao`): {} quando ela apaga o cookie,
    None quando não mexe nele (ou o valor não confere com a chave do clone)."""
    nome = alvo.config["SESSION_COOKIE_NAME"]
    for linha in resp.headers.getlist("Set-Cookie"):
        chave, _, valor = linha.split(";", 1)[0].partition("=")
        if chave.strip() != nome:
            continue
        valor = valor.strip().strip('"')
        if not valor:
            return {}
        try:
            return dict(alvo.session_interface.get_signing_serializer(alvo).loads(valor))
        except Exception:        # noqa: BLE001 — valor estranho: como se não mexesse
            return None
    return None


def _fim_na_resposta(alvo, resp) -> str | None:
    """O que a resposta do clone diz da sessão do Fracttal, para o Nexus acabar junto (Levi, 09/10/2026: "quando
    deslogar do Fracttal deslogue do Nexus"): "venceu" (o token venceu e não renovou), "caiu" (o Fracttal recusou o
    token: o clone tirou o JWT do cookie, mandou ao login dele ou respondeu 401 pedindo login) ou None. O token que o
    clone renovou estica o prazo da sessão do Nexus junto."""
    if resp.mimetype in ("text/html", "application/json") and _JWT_VENCIDO in resp.get_data():
        return "venceu"
    nova = _sessao_os_na_resposta(alvo, resp)
    if nova is not None:
        jwt = str(nova.get("jwt") or "")
        if not jwt:
            return "caiu"
        from ...auth.fracttal import exp_do_jwt
        exp = exp_do_jwt(jwt)
        if exp > float(session.get("fracttal_exp") or 0):
            session["fracttal_exp"] = exp
    # sem_raiz: debaixo do /nexus o url_for do clone já sai com o prefixo (ele recebe o SCRIPT_NAME do Nexus), e o login
    # dele chega como /nexus/os/login; comparado cru, a sessão que o Fracttal derrubou não derrubava a do Nexus
    if (resp.status_code in (301, 302, 303, 307, 308)
            and sem_raiz(urlsplit(resp.headers.get("Location", "")).path) == "/os/login"):
        return "caiu"
    if resp.status_code == 401 and resp.mimetype == "application/json" and (resp.get_json(silent=True) or {}).get("login"):
        return "caiu"
    return None


# ── a Área PCM do OS Creator: só o setor PCM ou administrador (Levi, 13/10/2026) ───────────────────────────────────
# "Só o setor PCM ou administrador! Quem não é nenhum dos dois recebe a notificação!". A Área PCM é a da `SolicPcmTab`
# do app (a Fila do PCM, que aprova e cria a OS, e os Temas, que gravam no banco com a chave do servidor); no app ela
# pede a senha do PCM. Aqui quem decide é o Nexus, e a decisão vai ao clone no pedido (`request.environ`), onde o
# `rotas_solic` mostra o aviso no lugar da tela e recusa as gravações. O Painel, o Histórico e a Nova solicitação seguem
# abertos (são a Área do Solicitante do app). O setor é o de Base → Acessos → Pessoas e setores, pelo setor_id (desde 04/11/2026; era
# o nome); sem saber o setor (banco fora, Nexus sem a NEXUS_PESSOA_HMAC), fecha: só o administrador passa.
AREA_PCM = "os_web.area_pcm"
SETOR_PCM = SID.PCM


def _sem_acento(t: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().strip().lower()


# O Pedir com IA da Nova solicitação: de 15/11 a 02/12/2026 ficou em teste, só com o administrador do Nexus (Levi: "uma
# janela de teste no Nexus pra gente testar"); desde 02/12/2026 é de todos (Levi: "esse botão de pedir à IA tem que estar
# livre para todos usarem"). NEXUS_PEDIR_COM_IA=0 volta ao teste (só o administrador), se o gasto da IA não der conta.
IA_LIBERADA = "os_web.ia_liberada"


IA_QUEM = "os_web.ia_quem"


def registrar_pedir_com_ia(app, res: dict, setor: str, quem: str) -> None:
    """Uma linha no registro do mês da Nexus IA por pedido do Pedir com IA (`modo` "pedir-com-ia"): o custo conta no teto.
    Sem o texto do pedido nem da resposta: o registro é do gasto (o pedido pode ter nome de pessoa)."""
    from os_web import solic_ia

    from ...comando import ia as nexus_ia
    tk = res.get("tokens") or {}
    nexus_ia.registrar(app.config, None, "Pedir com IA · %s" % setor,
                       [{"id": solic_ia.MODELO, "ok": not res.get("erro"), "texto": "", "erro": res.get("erro") or "",
                         "ms": int((res.get("segundos") or 0) * 1000), "entrada": tk.get("entrada"),
                         "saida": tk.get("saida"), "cache_lido": tk.get("cache"), "custo_usd": res.get("custo_usd") or 0,
                         "modo": "pedir-com-ia"}], quem, 0)


def ia_liberada() -> bool:
    so_admin = current_app.config.get("NEXUS_PEDIR_COM_IA") or os.environ.get("NEXUS_PEDIR_COM_IA") or ""
    if str(so_admin).strip().lower() in ("0", "nao", "não"):
        return bool(session.get("admin"))
    return True


def area_pcm() -> dict:
    """{"pode": bool, "aviso": str} da sessão do Nexus de agora."""
    return _do_setor_ou_admin(SETOR_PCM, "PCM", "A Fila do PCM e os Temas são do setor PCM e dos administradores do Nexus.",
                              "a Área PCM")


# Editar e excluir as observações de Garantias (29/10/2026, Levi: "qualquer um que é ADM ou do setor de chamados"): a
# mesma regra da Área PCM; vai no pedido das telas do Acompanhamento de chamados (`rotas_acomp.OBS_CHAMADOS`). Desde
# 05/11/2026 é o setor Performance: o Levi excluiu o setor Chamados e pôs as pessoas dele na Performance, e a regra pelo
# setor_id do Chamados deixou só o administrador ("Sim, passa", para o setor Performance inteiro).
OBS_CHAMADOS = "os_web.obs_chamados"
SETOR_OBS_GARANTIAS = SID.PERFORMANCE
# a equipe de chamados pela tela do Garantias (16/11/2026): só o administrador do Nexus troca (`rotas_acomp.ADMIN_NEXUS`)
ADMIN_NEXUS = "os_web.admin_nexus"
# as demandas do chamado (24/11/2026): {nº da OS: {"texto", "tom"}} para o selo do cartão do quadro de Garantias
# (`rotas_acomp.DEMANDAS`), da cópia das demandas do sininho (sem esperar o banco); sem ela, nada aparece
DEMANDAS_CHAMADOS = "os_web.demandas_chamados"


def demandas_chamados() -> dict:
    try:
        from ...comando import demandas as D
        out = {}
        for os_n, c in D.por_os().items():
            if c["abertas"]:
                n = c["abertas"]
                texto = ("Demanda aberta" if n == 1 else f"{n} demandas abertas") + (
                    " · vencida" if c["vencidas"] else (f" · vence {c['prazo'].strftime('%d/%m')}" if c["prazo"] else ""))
                out[str(os_n)] = {"texto": texto, "tom": "am" if not c["vencidas"] else "rd"}
            elif c["respondidas"]:
                out[str(os_n)] = {"texto": "Demanda respondida", "tom": "ok"}
        return out
    except Exception:                                   # noqa: BLE001 — o quadro abre sem o selo
        logging.warning("Garantias: as demandas dos chamados não vieram", exc_info=True)
        return {}
_ROTA_OBS = re.compile(r"chamados/acompanhamento/\d+|api/acomp/\d+/obs/[^/]+/(?:editar|excluir)")
# o "Retornar para responsável" do card (10/11/2026): só esta rota lê o cadastro, e só quando alguém pergunta ou aperta
_ROTA_RETORNAR = re.compile(r"api/os/\d+/retornar")


# A OS na tela do chamado de Garantias abre a página da OS da Engenharia (09/11/2026, Levi, pelo chat do scrum master:
# "em chamados a parte de anexos está toda bugada", e o mesmo desenho da página da OS da Engenharia; no quiz, "Abrir a OS
# leva a ela": a tela do chamado continua, e o "Abrir a OS" e os números da cadeia levam à página, que tem os anexos, as
# tarefas e as subtarefas). Vai ao clone no pedido da tela do chamado: o endereço da página, já com o prefixo, e a volta
# para o chamado dentro da moldura de Garantias (a página confere o `de`). Sem a chave (o OS Creator sozinho), a OS
# segue abrindo o card do OS Creator.
PAGINA_DA_OS = "os_web.pagina_da_os"


def pagina_da_os() -> dict:
    return {"os": na_raiz("/t/engenharia/equipe/os/"), "volta": "/t/chamados/garantias?abrir=/os/chamados/acompanhamento/"}


def obs_chamados() -> dict:
    """{"pode": bool, "aviso": str}: quem edita e exclui as observações de Garantias."""
    return _do_setor_ou_admin(SETOR_OBS_GARANTIAS, "Performance", "Editar e excluir observações em Garantias é do setor "
                              "Performance e dos administradores do Nexus.", "as observações de Garantias")


def _do_setor_ou_admin(setor_alvo: int, nome: str, regra: str, onde_log: str) -> dict:
    """O administrador, ou quem é do setor `setor_alvo` (o setor_id) no Nexus. O `nome` é só para o aviso."""
    if session.get("admin"):
        return {"pode": True, "aviso": ""}
    if not current_app.config.get("NEXUS_PESSOA_HMAC"):
        return {"pode": False, "aviso": regra + " Este Nexus ainda não sabe o setor de cada pessoa (falta a "
                                                "NEXUS_PESSOA_HMAC no servidor): por enquanto só o administrador entra."}
    from ...auth import setor_telas
    u = session.get("usuario")
    email = str(u.get("email") or "").strip().lower() if isinstance(u, dict) else ""
    try:
        setor = setor_telas.setor_da_pessoa(current_app.config, email, *setor_telas._banco())
    except Exception as ex:      # noqa: BLE001 — sem saber o setor, fecha (e diz que é leitura, não falta de setor)
        logging.warning("OS Creator: não consegui ler o setor para %s (%s)", onde_log, type(ex).__name__)
        return {"pode": False, "aviso": regra + " Não consegui ler o seu setor agora; tente de novo em instantes."}
    if setor and setor.get("id") == setor_alvo:
        return {"pode": True, "aviso": ""}
    onde = ("Você está no setor %s." % setor["nome"]) if setor else "Você está sem setor no Nexus."
    return {"pode": False, "aviso": regra + " " + onde + " Quem põe você no setor %s é o administrador "
                                                         "(Base → Acessos → Pessoas e setores)." % nome}


# ── a lista central de OS só para quem o Levi liberou (Ruling BX, rodada 4 da 3.3) ─────────────────────────────────────
# As telas do OS Creator que leem da lista central de OS do servidor (o Histórico e as visões dele, o Garantias, o Investigar
# ativo, a marcação verde dos Ativos, a 1ª pintura do card e o nº → id: `os_web/lista_central.py`) só a leem para quem foi
# LIBERADO: o administrador do Nexus, sempre, e quem é de um setor desta lista (o nome do setor de Base → Acessos → Pessoas e
# setores, sem acento nem caixa). Os outros seguem pelo caminho de hoje, com a sessão deles no Fracttal. Por quê: a lista é
# lida pela credencial da empresa e vê TODAS as OS, e provar por contagem que a pessoa vê o mesmo que ela teve buracos raros a
# cada rodada de sonda (as rodadas 1 a 3 da 3.3); a contagem fica como 2ª barreira, e a 1ª é uma decisão de governança.
# A lista muda por COMMIT (a trilha fica no git), e não por Base → Acessos: lá cada item é uma tela do menu (abre uma página,
# conta no "vê N de M telas", entra no "Marcar tudo" e no "Copiar de", e a tela "por dentro" libera a de fora), e uma
# liberação que não é tela não cabe nele de forma limpa. Nasceu vazia (só os administradores) e, em 03/11/2026, o Levi liberou
# todos ("Todos os setores veem todas as OSs" no Fracttal): `TODOS_OS_SETORES` vale para quem tem QUALQUER setor no Nexus. A
# pessoa sem setor, o setor que não deu para ler e o Nexus sem a NEXUS_PESSOA_HMAC seguem fechados: sem saber quem é, não libera.
# Para voltar a liberar só alguns, troque o "*" pelos setor_id deles (`cadastro/setor_ids.py`; pelo ID desde 04/11/2026).
LISTA_CENTRAL = "os_web.lista_central"
TODOS_OS_SETORES = "*"
SETORES_COM_LISTA_CENTRAL: frozenset = frozenset({TODOS_OS_SETORES})          # o "*" ou setor_id


def lista_central() -> bool:
    """A pessoa do pedido pode ler a lista central de OS (ver acima): o administrador do Nexus, sem ler o setor; quem é de um
    setor de `SETORES_COM_LISTA_CENTRAL` (com o `TODOS_OS_SETORES`, qualquer setor). Sem saber o setor (o Nexus sem a
    NEXUS_PESSOA_HMAC, o banco que não respondeu, a pessoa sem setor): não. É a marca que vai no pedido ao clone
    (`encaminhar`); sem ela, o clone fecha."""
    if session.get("admin"):
        return True
    if not SETORES_COM_LISTA_CENTRAL or not current_app.config.get("NEXUS_PESSOA_HMAC"):
        return False
    from ...auth import setor_telas
    u = session.get("usuario")
    email = str(u.get("email") or "").strip().lower() if isinstance(u, dict) else ""
    try:
        setor = setor_telas.setor_da_pessoa(current_app.config, email, *setor_telas._banco())
    except Exception as ex:      # noqa: BLE001 — sem saber o setor, fecha: a pessoa segue pelo caminho de hoje
        logging.warning("OS Creator: não consegui ler o setor para a lista central de OS (%s)", type(ex).__name__)
        return False
    if not setor:
        return False
    if TODOS_OS_SETORES in SETORES_COM_LISTA_CENTRAL:
        return True
    return setor.get("id") in SETORES_COM_LISTA_CENTRAL


@bp_raiz.route("/os/", defaults={"resto": ""}, methods=_METODOS)
@bp_raiz.route("/os/<path:resto>", methods=_METODOS)
def encaminhar(resto: str):
    app = current_app._get_current_object()
    try:
        alvo = clone(app)
    except Exception as ex:      # noqa: BLE001 — qualquer falha do clone vira aviso, nunca derruba o Nexus
        logging.exception("OS Creator: o clone não subiu")
        return render_template("oscreator/fora.html", motivo=f"{type(ex).__name__}: {ex}"[:300]), 503
    # cópia do environ: o clone monta o request dele sem mexer no do Nexus. O SCRIPT_NAME vai junto: debaixo do prefixo,
    # o url_for do clone já sai com ele, e o cookie dele fica no /os do Nexus (_SessaoDoClone)
    environ = dict(request.environ)
    if not resto.startswith("static/"):         # o arquivo estático não lê a lista (e a marca lê o setor no banco, por pedido)
        environ[LISTA_CENTRAL] = lista_central()    # quem lê a lista central de OS (ver `lista_central`): sem a marca, fecha
    if resto.startswith(("solicitacao", "api/solic")):
        environ[AREA_PCM] = area_pcm()          # a Área PCM é do setor PCM ou do administrador (ver `area_pcm`)
        environ[IA_LIBERADA] = ia_liberada()    # o Pedir com IA, em teste só com o administrador (ver `ia_liberada`)
        environ[IA_QUEM] = str(session.get("usuario") or "")     # quem pede, no registro do gasto do mês da Nexus IA
    if _ROTA_OBS.fullmatch(resto):              # só a tela de um chamado e o editar/excluir: o quadro não lê o setor
        environ[OBS_CHAMADOS] = obs_chamados()  # editar e excluir as observações (ver `obs_chamados`)
        environ[PAGINA_DA_OS] = pagina_da_os()  # a OS abre a página da OS da Engenharia (ver `pagina_da_os`)
    if resto == "chamados/acompanhamento":      # o quadro de Garantias abre o Raio X da OS (11/11/2026)
        environ[PAGINA_DA_OS] = pagina_da_os()
    if resto == "chamados/acompanhamento":
        environ[DEMANDAS_CHAMADOS] = demandas_chamados()     # o selo da demanda nos cartões (24/11/2026)
    if resto in ("chamados/acompanhamento", "api/acomp/equipe"):
        environ[ADMIN_NEXUS] = bool(session.get("admin"))     # a equipe de chamados pela tela (`rotas_acomp.api_equipe`)
    if _ROTA_RETORNAR.fullmatch(resto):         # quem retorna a OS em verificação para o responsável (retornar_os.py)
        from . import retornar_os
        environ[retornar_os.CHAVE] = retornar_os.no_pedido(app)
    base = raiz()
    ajusta_js = resto == "static/abas.js"
    # debaixo do prefixo todo .js do clone sai reescrito, e a pergunta "mudou?" vale para a versão reescrita (abaixo)
    reescreve_js = bool(base) and resto.startswith("static/") and resto.endswith(".js")
    if base:
        _next_sem_prefixo(environ, base)
    if ajusta_js or reescreve_js:
        # O clone só conhece o arquivo ORIGINAL: perguntado "mudou?", ele diria 304 e o navegador seguiria com o
        # original em cache. A pergunta é respondida aqui, sobre a versão ajustada (30/09: todo botão voltava ao
        # Início do OS Creator, porque a casca rodava o abas.js antigo).
        environ.pop("HTTP_IF_NONE_MATCH", None)
        environ.pop("HTTP_IF_MODIFIED_SINCE", None)
    resp = app.response_class.from_app(alvo, environ)
    from ...auth import encerrar, via_fracttal
    if via_fracttal():
        # entrou no Nexus pelo Fracttal: a sessão do Fracttal que acabou no meio do pedido leva a do Nexus junto
        fim = _fim_na_resposta(alvo, resp)
        if fim:
            destino = "/os/" + resto + (("?" + request.query_string.decode()) if request.query_string else "")
            return encerrar(fim, destino, json=True if resp.mimetype == "application/json" else None)
    if resp.mimetype in ("text/html", "application/json") and _JWT_VENCIDO in resp.get_data():
        return _de_volta_ao_login(app, resto, resp.mimetype == "application/json")
    if base:
        destino = resp.headers.get("Location", "")
        if destino.startswith("/os") and not ja_na_raiz(destino, base):
            resp.headers["Location"] = base + destino
    if resp.mimetype == "text/html":
        corpo = _SEM_TICKETS.sub(b"", _trocar(resp.get_data().replace(_VOLTAR_DE, b""), _MARCA_DE, _MARCA_PARA))
        corpo = _SEM_VOLTAR_CHAMADOS.sub(b"", corpo)
        if b"<head>" in corpo:
            # a função entra antes de qualquer script da página, que já a usa no <head>
            janela = _JANELA_OS if request.args.get("janela") == "1" else b""
            corpo = corpo.replace(b"<head>", b"<head>\n" + _TOPO_OS + _MARCA_NO_NEXUS + janela + _ESTILO_NEXUS, 1)
            for de, para in _TROCAS_HTML:
                corpo = corpo.replace(de, para)
            corpo = _com_o_tema(app, corpo)
        if base:
            corpo = _no_prefixo(corpo, base)
        resp.set_data(corpo)
    elif (ajusta_js or reescreve_js) and resp.status_code == 200:
        corpo = resp.get_data()
        if ajusta_js:
            for de, para in _TROCAS_ABAS:
                corpo = _trocar(corpo, de, para)
        if base:
            corpo = _no_prefixo(corpo, base)
        resp.set_data(corpo)
        # Marca de versão própria (a do original + "-nexus-" + o hash do que sai) e sem data: a data é a do arquivo
        # original, e um navegador que comparasse só a data acharia que nada mudou. O hash muda quando o ajuste muda
        # (04/10: a porta do menu lateral entrou num abas.js que já tinha marca "-nexus").
        etag, _fraca = resp.get_etag()
        resp.set_etag(f"{etag or 'abas'}-nexus-{hashlib.sha256(corpo).hexdigest()[:10]}")
        resp.headers.pop("Last-Modified", None)
        resp.make_conditional(request)
    elif base and resp.mimetype in _MIMES_COM_CAMINHO and resp.status_code == 200:
        resp.set_data(_no_prefixo(resp.get_data(), base))
    return resp


def _script_do_tema(app) -> bytes:
    """O <script> do tema (oscreator/_tema_os.html), montado uma vez por app: é só JavaScript, igual em todo pedido."""
    js = app.extensions.get("os_tema_js")
    if js is None:
        texto = app.jinja_env.get_template("oscreator/_tema_os.html").render()
        js = app.extensions["os_tema_js"] = "\n".join(l.strip() for l in texto.splitlines() if l.strip()).encode()
    return js


def _com_o_tema(app, corpo: bytes) -> bytes:
    """A página do clone no tema do Nexus: o <html> com data-tema="claro" quando o Nexus está no claro (no escuro, sem o
    atributo, como sempre), e o script do tema logo depois do <meta charset> (antes de pintar, e sem empurrar o charset para
    além dos primeiros 1.024 bytes, o trecho que o navegador lê para achar a codificação)."""
    from ...casca import tema_do_pedido
    if tema_do_pedido() == "claro":
        corpo = _HTML_ABRE.sub(b'<html data-tema="claro"', corpo, count=1)
    m = _META_CHARSET.search(corpo)
    if m:
        return corpo[:m.end()] + b"\n" + _script_do_tema(app) + corpo[m.end():]
    return corpo.replace(b"<head>\n", b"<head>\n" + _script_do_tema(app), 1)


def _de_volta_ao_login(app, resto: str, json: bool):
    """Sessão do Fracttal vencida: limpa o cookie do OS Creator e manda ao login dele, voltando depois para a mesma
    tela (o login do OS Creator só devolve para /os/...). Pedido de dados (JSON) recebe o 401 que a tela do OS
    Creator já entende ({"login": true})."""
    from urllib.parse import quote
    from flask import jsonify, redirect
    from ...auth import os_cookie_path
    destino = "/os/" + resto + (("?" + request.query_string.decode()) if request.query_string else "")
    if json:
        resp = jsonify({"erro": "Sua sessão do Fracttal venceu. Entre de novo.", "login": True})
        resp.status_code = 401
    else:
        # o login no endereço do navegador (com o prefixo); o `next`, no do clone (sem ele: o clone só aceita /os/...)
        resp = redirect(na_raiz("/os/login") + "?next=" + quote(destino, safe=""))
    resp.delete_cookie(clone(app).config["SESSION_COOKIE_NAME"], path=os_cookie_path())
    return resp


# ── a conferência da página: a sessão do Fracttal ainda vale? (Levi, 09/10/2026) ─────────────────────────────────────
# O portão já encerra quem chega a /os sem o JWT ou com ele vencido; o que só o Fracttal sabe é se o token foi derrubado
# por fora (sair no app do Fracttal, por exemplo). A página do Nexus pergunta ao abrir e a cada 5 minutos à vista
# (base.html), e o servidor pergunta ao Fracttal no máximo uma vez a cada 5 minutos por token: a cota é de 200 pedidos
# por minuto para a EMPRESA inteira, App de Campo e robôs incluídos.
_VIVO_S = 5 * 60
_INCERTO_S = 60          # Fracttal fora ou recusando por cota: pergunta de novo em 1 minuto, sem derrubar ninguém
_trava_vivo = threading.Lock()


def vivo_no_fracttal(app, jwt: str, email: str = "") -> bool | None:
    """True/False pelo Fracttal (1 pedido barato, o mesmo do `api.is_logged_in` do clone), guardado por 5 minutos; None
    quando não dá para saber (rede, 429 da cota, token a 2 minutos de vencer, quando o prazo resolve e a pergunta faria o
    clone tentar renovar o token). None nunca derruba ninguém: só o Fracttal dizendo que a sessão morreu derruba."""
    if not jwt:
        return False
    from ...auth.fracttal import exp_do_jwt
    exp = exp_do_jwt(jwt)
    if exp and exp - time.time() < 120:
        return None
    chave = hashlib.sha256(jwt.encode()).hexdigest()
    guardado = app.extensions.setdefault("os_fracttal_vivo", {})
    agora = time.monotonic()
    with _trava_vivo:
        visto = guardado.get(chave)
        if visto and agora < visto[0]:
            return visto[1]
    clone(app)                                   # põe o `api` do clone no sys.path
    import api as os_api                         # noqa: E402
    from os_web import sessao as os_sessao       # noqa: E402
    with os_sessao.contexto(jwt, email):
        try:
            os_api._rpc_call(os_api.RPC_LABELS_LIST, {"sort": [], "page": 1, "limit": 1, "start": 0, "is_tree": False,
                                                      "node": None, "id_work_order": 0, "only_enabled": True}, timeout=10)
            vivo = True
        except os_api.SessionExpired:
            vivo = False
        except Exception:                        # noqa: BLE001 — 429, rede, Fracttal fora: não sei
            vivo = None
    with _trava_vivo:
        for k in [k for k, (ate, _v) in guardado.items() if ate <= agora]:
            del guardado[k]
        guardado[chave] = (agora + (_VIVO_S if vivo is not None else _INCERTO_S), vivo)
    return vivo


@bp_raiz.route("/os/_nexus/sessao")
def sessao_viva():
    """{"ok": true} enquanto a sessão do Fracttal de quem entrou por ele vale; a que o Fracttal diz que morreu encerra o
    Nexus (401, {"sessao_encerrada": true, "entrar": ...}). Quem entrou com a senha de administrador não depende dela."""
    from flask import jsonify

    from ...auth import encerrar, via_fracttal
    if not via_fracttal():
        return jsonify({"ok": True})
    app = current_app._get_current_object()
    s = sessao_do_os(app)
    if vivo_no_fracttal(app, str(s.get("jwt") or ""), str((s.get("conta") or {}).get("email") or "")) is False:
        return encerrar("caiu", json=True)
    return jsonify({"ok": True})


def _endereco_do_os(url) -> str:
    """Só endereço do próprio OS Creator (/os/...): nada de mandar a moldura ou a janela para fora. Sai sem o prefixo
    (o que chega com ele, como o link de um card já reescrito pela ponte, perde): quem desenha põe o do pedido."""
    url = sem_raiz(str(url or ""))
    return url if url.startswith("/os/") and not url.startswith("//") and "\\" not in url else ""


def tela_do_endereco(url: str) -> str:
    """A tela da torre de um endereço do OS Creator: a de destino mais comprido que é começo dele (/os/clonar?folio=1 →
    clonagem); o resto é o Início."""
    caminho = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    achadas = [(len(d), t) for t, d in DESTINOS.items() if d != "/os/" and (caminho == d or caminho.startswith(d + "/"))]
    return max(achadas)[1] if achadas else "inicio"


def abrir(torre, tela_id: str):
    """A view de uma tela da torre: a página do Nexus que leva ao OS Creator na seção da tela.

    `?abrir=/os/...` abre a moldura nesse endereço, e a casca do OS Creator o põe numa aba (base.html do clone). É por
    onde o card da OS, aberto em outra torre, leva ao "Clonar esta OS" e ao "Abrir chamado" sem sair do Nexus."""
    def view():
        # o mapa "item do menu → tela do OS Creator": com ele, o clique no menu abre uma aba na casca já aberta
        # chaves e endereços como o navegador os vê (com o prefixo): o href do menu e o que a casca do clone abre
        menu_os = {na_raiz(f"/t/{torre.id}/{t.id}"): {"url": na_raiz(DESTINOS[t.id]), "nome": t.nome}
                   for t in torre.telas if t.id in DESTINOS}
        return render_template("oscreator/abrir.html", torre=torre, tela=torre.tela(tela_id),
                               destino=_endereco_do_os(request.args.get("abrir")) or DESTINOS[tela_id], menu_os=menu_os)
    view.__name__ = f"abrir_{tela_id}"
    return view


# Telas do OS Creator com o atalho em OUTRA torre (Levi, 08/10/2026): "Controle de fornecedores do OS Creator Web tem
# que estar no NEXUS > CHAMADOS > FABRICANTE"; "o mesmo com Acompanhamento de chamados, tem que estar em GARANTIAS";
# "não que vão sair da visão do OS Creator Web, porém, quando for abrir essa janela o atalho deve ficar para a parte de
# CHAMADOS". A tela continua no OS Creator (mesmo endereço, mesma casca); o item do menu do Nexus é que mora na torre.
ATALHOS = {
    "chamados": {"fabricantes": "/os/chamados/fornecedores", "garantias": "/os/chamados/acompanhamento"},
}


def abrir_em(torre, tela_id: str):
    """Como `abrir`, para uma tela de outra torre que abre uma tela do OS Creator (ATALHOS): a moldura do OS Creator
    com o menu lateral da torre dona do atalho (o item dela fica marcado), e o clique entre os atalhos da torre abre
    aba nova na casca já aberta, como na torre OS Creator."""
    destinos = ATALHOS[torre.id]

    def view():
        menu_os = {na_raiz(f"/t/{torre.id}/{t}"): {"url": na_raiz(d), "nome": torre.tela(t).nome}
                   for t, d in destinos.items()}
        return render_template("oscreator/abrir.html", torre=torre, tela=torre.tela(tela_id),
                               destino=_endereco_do_os(request.args.get("abrir")) or destinos[tela_id], menu_os=menu_os)
    view.__name__ = f"abrir_{torre.id}_{tela_id}"
    return view


# ── o card da OS em qualquer torre do Nexus (08/10/2026) ───────────────────────────────────────────────────────────
# Levi: "NEXUS > ENGENHARIA > QUADRO DE EQUIPE — Ao clicar na OS quero que abra o mesmo card que aparece quando clicamos
# em uma OS no histórico do OS Creator Web. Como fazem parte do mesmo ambiente compartilhado (Nexus) precisamos fazer os
# setores se conversarem." O card é o do clone, inteiro e sem cópia: o fragmento /os/os/<id>?parcial=1, o os_acoes.js
# (as ações), o os.css e o os_acoes.css. Ele vem numa moldura própria (`oscreator/card_os.html`), por cima da tela que
# o abriu (`oscreator/card_os_abrir.html`, o NexusOsCard): a moldura separa o CSS do OS Creator do CSS do Nexus, e mora
# em /os/_nexus porque o cookie do Fracttal (os_sessao) só vai para /os.
def _tem_login_fracttal(alvo) -> bool:
    """A sessão do OS Creator tem o JWT do Fracttal? Sem pedido ao Fracttal: se ele venceu, quem diz é o próprio card,
    ao buscar a OS (a ponte manda para o login, e a moldura avisa)."""
    s = alvo.session_interface.open_session(alvo, request) or {}
    return bool(s.get("jwt"))


_ACOES_DO_CARD = ("anexos-os", "anexos-sub", "concluir", "cancelar", "verificacao")


def _card(caminho: str, wid=None):
    """A moldura do card (`card_os.html`) para uma página do clone (`/os/os/<id>` ou `/os/os/folio/<nº>`): o fragmento
    dela (?parcial=1) vai para dentro da moldura, com o status que a tela mandou."""
    from urllib.parse import quote, urlencode

    from ...auth import next_seguro
    status = " ".join(str(request.args.get("status") or "").split())[:40]
    de = next_seguro(request.args.get("de"))
    # a ação que a tela de baixo pediu (06/11/2026: a página da OS da Engenharia abre o card já no diálogo de Concluir,
    # Cancelar ou dos anexos); só as do card, e o clique é o do botão dele (a mesma regra e a mesma confirmação)
    acao = request.args.get("acao") if request.args.get("acao") in _ACOES_DO_CARD else ""
    try:
        estado = "ok" if _tem_login_fracttal(clone(current_app._get_current_object())) else "sem"
    except Exception:            # noqa: BLE001 — clone que não sobe: a moldura diz, e a tela de baixo segue
        logging.exception("OS Creator: o clone não subiu (card da OS)")
        estado = "fora"
    q = urlencode({"status": status}) if status else ""
    # sem o login do Fracttal, o do PRÓPRIO OS Creator (/os/login), e a volta à tela de onde a pessoa saiu pelo
    # /os/_nexus/card/voltar (o clone só devolve para /os/...). Até 18/10/2026 era o /entrar do Nexus, que com a conta
    # Microsoft ligada é a porta DELA: o Levi clicava em "Entrar com o Fracttal" e caía na Microsoft
    volta = "/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/")
    return render_template("oscreator/card_os.html", wid=wid, estado=estado, acao=acao,
                           fragmento=f"{caminho}?" + urlencode({"parcial": 1, "status": status}),
                           pagina=caminho + ("?" + q if q else ""),
                           entrar=na_raiz("/os/login") + "?next=" + quote(volta, safe=""))


@bp_raiz.route("/os/_nexus/card/voltar")
def card_voltar():
    """A volta do login do Fracttal do OS Creator (o "Entrar com o Fracttal" do card da OS): à tela do Nexus `de`, e só
    a uma do próprio site (`destino_seguro`). O /os/_nexus/voltar é o da assinatura da PT (só telas do Campo)."""
    from flask import redirect

    from ...auth import destino_seguro
    return redirect(destino_seguro(request.args.get("de")))


@bp_raiz.route("/os/_nexus/card/<int:wid>")
def card_os(wid: int):
    return _card(f"/os/os/{wid}", wid)


@bp_raiz.route("/os/_nexus/card/folio/<int:folio>")
def card_os_folio(folio: int):
    """O mesmo card pelo NÚMERO da OS, para a tela que não tem o id do Fracttal (16/10/2026: o nº citado na observação
    do painel Fora da programação do PCM). Quem acha o id é o clone (`/os/os/folio/<nº>`, o "Buscar OS pelo nº" do
    Histórico): um pedido a mais ao Fracttal, e "Não achei nenhuma OS com o nº" dentro da moldura quando não existe."""
    return _card(f"/os/os/folio/{folio}")


# ── a tela do chamado de Garantias por cima de uma tela do Nexus (28/10/2026) ─────────────────────────────────────────
# Levi, no Painel do responsável: "Ao clicar no chamado deve aparecer a tela que aparece quando clicamos na OS de chamados
# na parte de garantias. Não deve direcionar, apenas sobrepor a tela como uma meio que janela dando um blur de fundo".
@bp_raiz.route("/os/_nexus/chamado/<int:folio>")
def chamado_os(folio: int):
    """A moldura do meio (`oscreator/chamado_os.html`) entre a tela do Nexus e a tela do chamado do clone
    (/os/chamados/acompanhamento/<nº>, a MESMA, sem cópia): com ela no meio, a tela do chamado se vê embutida (o
    `window.__osTopo()` dela para aqui, que não é uma página do Nexus) e sai sem o cabeçalho e as abas do OS Creator. Mora
    em /os/_nexus pelo motivo do card: o cookie do Fracttal (os_sessao) só vai para /os, e sem o login do Fracttal a
    moldura diz como entrar (e volta à tela `de`), em vez de o login do clone tomar a janela."""
    from urllib.parse import quote, urlencode

    from ...auth import next_seguro
    de = next_seguro(request.args.get("de"))
    try:
        estado = "ok" if _tem_login_fracttal(clone(current_app._get_current_object())) else "sem"
    except Exception:            # noqa: BLE001 — clone que não sobe: a moldura diz, e a tela de baixo segue
        logging.exception("OS Creator: o clone não subiu (tela do chamado)")
        estado = "fora"
    volta = "/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/")
    return render_template("oscreator/chamado_os.html", folio=folio, estado=estado,
                           pagina=f"/os/chamados/acompanhamento/{folio}",
                           entrar=na_raiz("/os/login") + "?next=" + quote(volta, safe=""))


# ── o Criar OS do prontuário da usina por cima da tela (13/11/2026) ─────────────────────────────────────────────────
# Levi: "está jogando para uma aba nova do OS Creator, que não dá a opção de voltar para o prontuário da usina. O melhor é
# fazer [...] que nem o Nexus Performance faz [...] no tempo real [...] Abre o cardzão da OS, dando um blur de fundo, e aí
# quando a pessoa cria a OS, ela só pode fechar o card e já era". As telas de criação que a janela abre (as do Criar OS do
# prontuário, `torres/comando/prontuario_dados.CRIAR_OS`; o teste confere que as duas listas andam juntas)
CRIAR_POR_CIMA = frozenset({"/os/tradicional", "/os/solicitacao", "/os/solicitacao/performance",
                            "/os/solicitacao/engenharia", "/os/chamados/inspecao"})


@bp_raiz.route("/os/_nexus/criar")
def criar_os():
    """A moldura do meio (`oscreator/criar_os.html`) entre a tela do Nexus e uma tela de criação do clone (`url`: só as
    de `CRIAR_POR_CIMA`, com o `ativo` da usina quando vem), a mesma, sem cópia, com ?janela=1: a tela se vê embutida (o
    `window.__osTopo()` dela para aqui), sai sem o topo e avisa quando a criação deu certo, e esta moldura passa o aviso à
    tela do Nexus. Mora em /os/_nexus pelo motivo do card e do chamado: o cookie do Fracttal (os_sessao) só vai para /os, e
    sem o login do Fracttal a moldura diz como entrar (e volta à tela `de`), em vez de o login do clone ficar na janela."""
    from urllib.parse import parse_qsl, quote, urlencode, urlsplit

    from flask import abort

    from ...auth import next_seguro
    alvo = urlsplit(str(request.args.get("url") or ""))
    if alvo.scheme or alvo.netloc or alvo.path not in CRIAR_POR_CIMA:
        abort(404)
    # o ativo da usina (o código do cadastro, que é o do ativo dela no Fracttal): só o que tem cara de código
    ativo = dict(parse_qsl(alvo.query)).get("ativo", "").strip()
    q = {"ativo": ativo} if re.fullmatch(r"[\w.-]{1,80}", ativo) else {}
    de = next_seguro(request.args.get("de"))
    try:
        estado = "ok" if _tem_login_fracttal(clone(current_app._get_current_object())) else "sem"
    except Exception:            # noqa: BLE001 — clone que não sobe: a moldura diz, e a tela de baixo segue
        logging.exception("OS Creator: o clone não subiu (Criar OS por cima)")
        estado = "fora"
    volta = "/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/")
    return render_template("oscreator/criar_os.html", estado=estado,
                           pagina=alvo.path + "?" + urlencode(dict(q, janela="1")),
                           sozinha=alvo.path + ("?" + urlencode(q) if q else ""),
                           entrar=na_raiz("/os/login") + "?next=" + quote(volta, safe=""))


@bp_raiz.route("/os/_nexus/ir")
def ir():
    """Um link do card da OS para outra tela do OS Creator (Clonar esta OS, Abrir chamado): a torre OS Creator do Nexus,
    com a tela numa aba da casca dele, e não o OS Creator solto, sem o menu do Nexus."""
    from urllib.parse import urlencode

    from flask import redirect
    url = _endereco_do_os(request.args.get("url")) or "/os/"
    return redirect(na_raiz(f"/t/os/{tela_do_endereco(url)}") + "?" + urlencode({"abrir": url}))


# ── o comentário da Engenharia na nota da OS (24/10/2026) ──────────────────────────────────────────────────────────
# Levi: "Todo comentário que a engenharia fizer vai para a nota da OS com data e hora do comentário." A página da OS do
# Quadro da equipe (/t/engenharia/equipe/os/<nº>) manda aqui, em /os/_nexus, porque o cookie do Fracttal (os_sessao) só
# vai para /os: a nota é escrita pelo `api.editar_nota_os` do clone na sessão do Fracttal da PESSOA, o mesmo caminho do
# card da OS. OS concluída ou cancelada não deixa editar a nota (o Fracttal recusa). A OS de várias tarefas, sim
# (06/11/2026, Levi, pela OS 16289: "o certo é comentar e já incluir na nota da OS"): a prova no Fracttal (OS 18754 de
# TESTE - PA, duas tarefas) mediu que o `work_orders_update` grava a `note` da OS, igual em todas as tarefas, e que a
# observação de cada tarefa (`task_note`) fica como estava. O que é só do Nexus fica aqui, nunca na cópia.
# Uma trava por OS (pelo nº da OS, que todo lugar tem; a PCM só tem o nº), como a `_trava_do_ativo`: dois comentários
# juntos na MESMA OS não se apagam na nota, e OS diferentes não esperam uma pela outra. Antes era uma trava só para todas,
# segurada durante as chamadas ao Fracttal (até 45 s cada): com o Fracttal lento, comentar em OS diferentes enchia o
# teto de threads do OS Creator (achado da auditoria de 08/11/2026).
_TRAVAS_NOTA: dict = {}
_trava_das_travas_nota = threading.Lock()


def _trava_da_os(folio) -> threading.Lock:
    with _trava_das_travas_nota:
        return _TRAVAS_NOTA.setdefault(str(folio or "").strip().split(".")[0], threading.Lock())


# a página da OS de onde veio o comentário (a do Quadro da equipe ou a da tela ETMs): o login do Fracttal volta para ela
_PAGINA_DA_OS = re.compile(r"^/t/(engenharia/equipe|engenharia/etm|performance/etm)/os/\d+$|^/t/performance/etm$")


class _NotaIncompleta(RuntimeError):
    """O Fracttal devolveu a OS sem as tarefas (a leitura que falha "mole"): gravar trocaria a nota inteira."""


class _NotaNaoGravou(RuntimeError):
    """O Fracttal não gravou a nota (a mensagem dele vai junto)."""


def _base_da_nota(d: dict) -> str:
    """O texto que o `editar_nota_os` regrava: a `note` da OS (onde o Nexus escreve) ou, na 1ª vez, a nota com que a OS
    nasceu (`task_note`). Nunca a junção das duas que o card mostra (`notas`): regravar a junção punha a nota de entrada de
    novo a cada comentário (prova no Fracttal de 05/11/2026, OS 18591 de TESTE - PA: depois de um comentário e uma edição,
    a nota de entrada estava três vezes). O detalhe sem os campos crus (de antes desta regra): a junção, como antes."""
    if "nota_gravada" in d or "nota_da_tarefa" in d:
        return str(d.get("nota_gravada") or d.get("nota_da_tarefa") or "").strip()
    return str(d.get("notas") or "").strip()


def _acrescentar_na_nota(os_api, regra, o: dict, linhas: list[str]) -> str:
    """As linhas no fim da nota da OS no Fracttal (o comentário da Engenharia e, uma vez, o histórico do app de ETM).
    OS concluída ou cancelada não deixa editar a nota; a de várias tarefas, sim (a nota é da OS, igual em todas as
    tarefas, e a observação de cada uma não muda: a prova de 06/11/2026). A nota que a página mostra tem de estar no
    que vai ser regravado (o
    Fracttal tem a nota da OS e a da tarefa, e a OS 12191 tinha as duas diferentes). A linha que já está na nota não
    volta: trazer o histórico de novo não a repete. Devolve "sim" ou o motivo de o comentário ficar só no Nexus."""
    d = os_api.get_os_detalhes(o["wid"]) or {}
    if not d.get("tarefas"):
        # a leitura que falha "mole" volta sem tarefas e com a nota vazia: gravar trocaria a nota inteira pela linha nova
        # (revisão final de 24/10/2026)
        raise _NotaIncompleta()
    # uma tarefa na conta: a recusa por várias tarefas é do "Editar observação" do card, que regrava a observação
    # inteira; aqui só entra uma linha no fim da nota da OS (a prova de 06/11/2026, no comentário acima)
    pode_nota, motivo = regra.nota_pode_editar(regra.status_id_de(o.get("status"), d), 1)
    if not pode_nota:
        return motivo
    atual = _base_da_nota(d)
    na_pagina = " ".join(str(o.get("nota") or "").split())
    # a conferência é com o que o card mostra (a junção): a página lê a `task_note` primeiro (os_equipe._nota_da_os)
    if na_pagina and na_pagina not in " ".join(str(d.get("notas") or "").split()):
        return ("a nota da OS no Fracttal não bateu com a leitura da página; para não sobrescrever, o comentário ficou "
                "só no Nexus")
    # a linha inteira, não um trecho (revisão final de 26/10/2026: "Trocar o chip" se achava dentro de "Trocar o chip
    # amanhã" do mesmo minuto, e o comentário não ia)
    def _n(s):
        return "\n".join(x.rstrip() for x in str(s).replace("\r\n", "\n").split("\n"))
    corpo = "\n" + _n(atual) + "\n"
    novas = [x for x in linhas if "\n" + _n(x).strip() + "\n" not in corpo]
    if not novas:
        return "sim"
    r = os_api.editar_nota_os(o["wid"], "\n".join(([atual] if atual else []) + novas))
    if not (isinstance(r, dict) and r.get("ok")):
        raise _NotaNaoGravou((r or {}).get("erro") or "sem resposta")
    return "sim"


@bp_raiz.route("/os/_nexus/engenharia/os/<int:wid>/comentar", methods=["POST"])
def engenharia_comentar(wid: int):
    import logging
    from datetime import datetime, timedelta, timezone
    from urllib.parse import quote, urlencode

    from flask import current_app, jsonify, session

    from ...engenharia import os_acompanhamento as O
    from ...engenharia import os_equipe
    from ..engenharia import _os_para_gravar, _quem_pode_na_os as _quem_pode
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada foi gravado."}), 403
    c = request.get_json(silent=True) or {}
    pode, _meu = _quem_pode()
    try:
        texto = O.texto_do_comentario(c.get("texto"))
        quem = O.quem_comenta(session.get("usuario"), pode)       # quem o Nexus recusaria não chega ao Fracttal
    except O.Recusada as e:
        return jsonify({"erro": str(e)}), 400
    folio = str(c.get("folio") or "").strip()
    # a volta do login do Fracttal, como no card da OS: o /os/login do clone e o /os/_nexus/card/voltar até a página
    # (a do Quadro da equipe ou, desde 26/10/2026, a da tela ETMs)
    de = str(c.get("de") or "")
    if not _PAGINA_DA_OS.match(de):
        de = f"/t/engenharia/equipe/os/{folio}" if folio.isdigit() else "/t/engenharia/equipe"
    login = na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/"), safe="")
    app = current_app._get_current_object()
    s = sessao_do_os(app)
    jwt = str(s.get("jwt") or "")
    if not jwt:
        return jsonify({"erro": "Para ir à nota da OS, entre pelo Fracttal.", "login": login}), 401
    o = os_equipe.ler_os(folio) if folio.isdigit() else None
    if not o or str(o.get("wid")) != str(wid):
        return jsonify({"erro": "Não achei esta OS no Fracttal: recarregue a página."}), 404
    linha = O.linha_da_nota(texto, quem["nome"], datetime.now(timezone(timedelta(hours=-3))))
    clone(app)                                   # põe o `api` do clone no sys.path
    import api as os_api                         # noqa: E402
    from os_web import os_acoes_web as regra     # noqa: E402
    from os_web import sessao as os_sessao       # noqa: E402
    with _trava_da_os(folio), os_sessao.contexto(jwt, str((s.get("conta") or {}).get("email") or "")):
        try:
            nota = _acrescentar_na_nota(os_api, regra, o, [linha])
        except _NotaIncompleta:
            return jsonify({"erro": "O Fracttal não devolveu a OS inteira agora. Nada foi gravado; tente de novo."}), 502
        except _NotaNaoGravou as e:
            return jsonify({"erro": "O Fracttal não gravou a nota (%s). Nada foi gravado; tente de novo." % e}), 502
        except os_api.SessionExpired:
            # o token cassado antes do exp: quem entrou pelo Fracttal sai do Nexus junto (o /os/login, com o JWT morto
            # no cookie, voltava direto para a página); quem entrou pela Microsoft perde só o cookie do OS Creator, e o
            # login dele mostra o formulário (revisão final de 24/10/2026)
            from ...auth import encerrar, os_cookie_path, via_fracttal
            if via_fracttal():
                return encerrar("caiu", json=True)
            resp = jsonify({"erro": "A sessão do Fracttal venceu: entre de novo.", "login": login})
            resp.status_code = 401
            resp.delete_cookie("os_sessao", path=os_cookie_path())
            return resp
        except Exception as e:                   # noqa: BLE001 — Fracttal fora, cota: nada foi gravado
            logging.warning("comentário da OS %s: o Fracttal não respondeu (%s: %s)", wid, type(e).__name__,
                            str(e)[:160])
            return jsonify({"erro": "O Fracttal não respondeu (%s). Nada foi gravado; tente de novo."
                                    % type(e).__name__}), 502
    try:
        O.registrar_comentario(_os_para_gravar(o), texto, session.get("usuario"), pode, nota,
                               linha_nota=linha if nota == "sim" else "")
    except Exception as e:                       # noqa: BLE001 — a nota já foi: dizer, sem pedir para repetir
        logging.exception("comentário da OS %s: foi à nota, mas não ao livro do Nexus", wid)
        if nota == "sim":
            return jsonify({"ok": True, "mensagem": "Foi para a nota da OS %s, mas não entrou nos comentários do Nexus "
                                                    "(%s). Não repita." % (o["os"], type(e).__name__)})
        return jsonify({"erro": "Não consegui gravar no banco (%s). Nada mudou; tente de novo." % type(e).__name__}), 502
    if nota == "sim":
        return jsonify({"ok": True, "mensagem": "Comentário salvo na nota da OS %s, com a data e a hora." % o["os"]})
    return jsonify({"ok": True, "mensagem": "Comentário salvo só no Nexus: %s" % nota})


# ── o histórico do app de ETM, trazido uma vez (26/10/2026) ──────────────────────────────────────────────────────────
# Levi: "Traz 1 vez, para as OSs em aberto bota esses comentários na nota da OS." Mora aqui, em /os/_nexus, porque a nota
# das OS em aberto vai na sessão do Fracttal de quem importa (o cookie os_sessao só vai para /os). A leitura do GitHub e
# a importação rodam por trás (`etm_historico`); a tela ETMs do administrador acompanha pelo GET.
# ── levar para a nota os comentários que ficaram só no Nexus (06/11/2026) ─────────────────────────────────────────
# Levi: "Sim, leva" (os comentários da OS 16289, de seis inversores, que ficaram só no Nexus antes de o comentário da OS
# de várias tarefas ir para a nota, d594d31). Só o administrador; na sessão do Fracttal dele. Cada comentário vai com o
# autor e a hora DELE (a linha de sempre), do mais antigo ao mais novo; a linha que já está na nota não volta
# (`_acrescentar_na_nota`). No livro, um `comentario_na_nota` para cada um que foi.
@bp_raiz.route("/os/_nexus/engenharia/os/<int:wid>/levar-para-a-nota", methods=["POST"])
def engenharia_levar_para_a_nota(wid: int):
    import logging
    from urllib.parse import quote, urlencode

    from flask import jsonify

    from ...engenharia import os_acompanhamento as O
    from ...engenharia import os_equipe
    from ..engenharia import _os_para_gravar, _quem_pode_na_os as _quem_pode
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada foi gravado."}), 403
    if not session.get("admin"):
        return jsonify({"erro": "Só o administrador leva os comentários para a nota da OS."}), 403
    pode, _meu = _quem_pode()
    folio = str((request.get_json(silent=True) or {}).get("folio") or "").strip()
    de = f"/t/engenharia/equipe/os/{folio}" if folio.isdigit() else "/t/engenharia/equipe"
    login = na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/"), safe="")
    app = current_app._get_current_object()
    s = sessao_do_os(app)
    jwt = str(s.get("jwt") or "")
    if not jwt:
        return jsonify({"erro": "Para ir à nota da OS, entre pelo Fracttal.", "login": login}), 401
    presos = O.comentarios_so_no_nexus(wid)
    if not presos:
        return jsonify({"ok": True, "mensagem": "Nenhum comentário desta OS ficou só no Nexus."})
    o = os_equipe.ler_os(folio) if folio.isdigit() else None
    if not o or str(o.get("wid")) != str(wid):
        return jsonify({"erro": "Não achei esta OS no Fracttal: recarregue a página."}), 404
    linhas = [O.linha_da_nota(c["texto"], c["nome"] or "alguém", c["quando"]) for c in presos]
    clone(app)                                   # põe o `api` do clone no sys.path
    import api as os_api                         # noqa: E402
    from os_web import os_acoes_web as regra     # noqa: E402
    from os_web import sessao as os_sessao       # noqa: E402
    with _trava_da_os(folio), os_sessao.contexto(jwt, str((s.get("conta") or {}).get("email") or "")):
        try:
            nota = _acrescentar_na_nota(os_api, regra, o, linhas)
        except _NotaIncompleta:
            return jsonify({"erro": "O Fracttal não devolveu a OS inteira agora. Nada foi gravado; tente de novo."}), 502
        except _NotaNaoGravou as e:
            return jsonify({"erro": "O Fracttal não gravou a nota (%s). Nada foi gravado; tente de novo." % e}), 502
        except os_api.SessionExpired:
            return jsonify({"erro": "A sessão do Fracttal venceu: entre de novo.", "login": login}), 401
        except Exception as e:                   # noqa: BLE001 — Fracttal fora, cota: nada foi gravado
            logging.warning("levar para a nota da OS %s: o Fracttal não respondeu (%s: %s)", wid, type(e).__name__,
                            str(e)[:160])
            return jsonify({"erro": "O Fracttal não respondeu (%s). Nada foi gravado; tente de novo."
                                    % type(e).__name__}), 502
    if nota != "sim":
        return jsonify({"ok": False, "erro": "Ficaram só no Nexus: %s" % nota}), 409
    try:
        n = O.marcar_na_nota(_os_para_gravar(o), [(c["id"], l) for c, l in zip(presos, linhas)],
                             session.get("usuario"), pode or bool(session.get("admin")))
    except Exception as e:                       # noqa: BLE001 — a nota já foi: dizer, sem pedir para repetir
        logging.exception("levar para a nota da OS %s: foi à nota, mas não ao livro do Nexus", wid)
        return jsonify({"ok": True, "mensagem": "Foi para a nota da OS %s, mas o Nexus não marcou (%s). Não repita: a "
                                                "linha que já está na nota não volta." % (o["os"], type(e).__name__)})
    return jsonify({"ok": True, "mensagem": "%d %s para a nota da OS %s, com o autor e a hora de cada um." % (
        n, "comentário levado" if n == 1 else "comentários levados", o["os"])})


@bp_raiz.route("/os/_nexus/engenharia/etm/historico", methods=["GET", "POST"])
def engenharia_etm_historico():
    from urllib.parse import quote, urlencode

    from flask import jsonify

    from ...performance.etm import historico as H
    from ...auth.origem import de_outro_site as _de_outro_site
    if not session.get("admin"):
        return jsonify({"erro": "Só o administrador traz o histórico do app de ETM."}), 403
    if request.method == "GET":
        return jsonify(H.estado_do_job())
    if _de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada foi feito."}), 403
    app = current_app._get_current_object()
    acao = (request.get_json(silent=True) or {}).get("acao")
    if acao == "ler":
        token = str(app.config.get("NEXUS_ETM_GITHUB_TOKEN") or "").strip()
        repo = str(app.config.get("NEXUS_ETM_GITHUB_REPO") or "").strip()
        if not token or not repo:
            return jsonify({"erro": "Falta no .env do Nexus: NEXUS_ETM_GITHUB_TOKEN (um token que leia as Issues do "
                                    "repositório do app de ETM) e NEXUS_ETM_GITHUB_REPO (dono/nome)."}), 400
        return jsonify(H.iniciar_leitura(app, token, repo)), 202
    if acao == "importar":
        s = sessao_do_os(app)
        jwt = str(s.get("jwt") or "")
        if not jwt:
            login = na_raiz("/os/login") + "?next=" + quote(
                "/os/_nexus/card/voltar?" + urlencode({"de": "/t/performance/etm"}, safe="/"), safe="")
            return jsonify({"erro": "Para a nota das OS em aberto, entre pelo Fracttal.", "login": login}), 401
        email = str((s.get("conta") or {}).get("email") or "")
        return jsonify(H.iniciar_importacao(app, lambda o, linhas: _nota_do_historico(app, jwt, email, o, linhas))), 202
    return jsonify({"erro": "Ação desconhecida."}), 400


def _nota_do_historico(app, jwt: str, email: str, o: dict, linhas: list[str]) -> str:
    """As linhas do histórico na nota de uma OS aberta, na sessão do Fracttal de quem importa (por trás, fora do pedido)."""
    from ...performance.etm import historico as H
    clone(app)                                   # põe o `api` do clone no sys.path
    import api as os_api                         # noqa: E402
    from os_web import os_acoes_web as regra     # noqa: E402
    from os_web import sessao as os_sessao       # noqa: E402
    with _trava_da_os(o.get("os") or o.get("folio")), os_sessao.contexto(jwt, email):
        try:
            return _acrescentar_na_nota(os_api, regra, o, linhas)
        except os_api.SessionExpired as e:
            raise H.SessaoVencida(str(e)) from e
        except os_api.FracttalError as e:
            # o token vencido que não renova chega como FracttalError: com a sessão morta, a importação para e pede o
            # login, em vez de adiar todas as OS que faltam (revisão final de 26/10/2026)
            if os_sessao.morta():
                raise H.SessaoVencida(str(e)) from e
            raise


# ── a nota da OS do PCM ao escolher o motivo (20/10/2026; aqui desde 26/10/2026) ────────────────────────────────────
# A marca grava em /t/pcm (não precisa do Fracttal) e devolve o pedido assinado da nota (`nota_os.pedido`); a tela o
# manda aqui, em /os/_nexus, porque o cookie do Fracttal (os_sessao) só vai para /os. Até 26/10 a nota era escrita no
# pedido da marca, em /t/pcm, que nunca via o login: nenhuma nota do Quadro nem do painel chegou ao Fracttal.
_TELAS_DO_PCM = {"quadro": "/t/pcm/quadro", "fora": "/t/pcm/fora-da-programacao"}     # a volta do login do Fracttal


@bp_raiz.route("/os/_nexus/pcm/nota", methods=["POST"])
def pcm_nota():
    from urllib.parse import quote, urlencode

    from flask import jsonify

    from ...pcm import nota_os as NO
    from ...pcm.telas import pode_marcar
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada foi gravado."}), 403
    if not pode_marcar():
        return jsonify({"erro": "Quem marca o motivo é o PCM, os Responsáveis UFV e o administrador."}), 403
    c = request.get_json(silent=True) or {}
    app = current_app._get_current_object()
    p = NO.abrir_pedido(app, c.get("pedido"), session.get("usuario"))
    if not p:
        r = {"ok": False, "erro": "o pedido venceu ou é de outro login (a marca vale)"}
        return jsonify({"nota": r, "nota_txt": NO.frase(r)}), 400
    if not str(sessao_do_os(app).get("jwt") or ""):
        # sem o login do Fracttal (a senha de administrador, a conta Microsoft): o do OS Creator, de volta à tela
        de = _TELAS_DO_PCM.get(str(c.get("tela") or ""), _TELAS_DO_PCM["quadro"])
        login = na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/"),
                                                         safe="")
        r = {"ok": False, "erro": "entre pelo Fracttal para o Nexus escrever na nota"}
        return jsonify({"nota": r, "nota_txt": NO.frase(r), "login": login}), 401
    with _trava_da_os(p["os"]):                  # duas marcas juntas na mesma OS: uma não apaga a outra na nota
        r = NO.escrever(app, p["os"], p["texto"])
    return jsonify({"nota": r, "nota_txt": NO.frase(r)})


# ── a OS do acompanhamento da Confiabilidade (29/10/2026) ───────────────────────────────────────────────────────────
# Levi: "quando eu clico em pegar para acompanhar criar uma OS para a pessoa que pegou a atividade"; "Ao encaminhar gera
# uma OS no nome daquela pessoa da engenharia"; o diagnóstico e o fim da análise respondem a subtarefa e fecham a
# atividade; e os comentários vão para a nota da OS, como no Quadro da equipe. As ações da gaveta do ativo (a
# Confiabilidade e a Mesa do engenheiro) moram aqui, em /os/_nexus, pelo motivo do comentário da OS: o cookie do Fracttal
# (os_sessao) só vai para /os. O Fracttal vem ANTES do livro (o que ele recusa não entra no Nexus); as regras de lá estão
# em nexus/engenharia/os_analise.py, as do livro em acompanhamento.py, e a resposta é a gaveta do ativo (o `_acao` da
# torre). O acompanhamento aberto antes disto, sem OS, segue só no Nexus (o quiz do Levi: "Ficam sem OS").
# Da revisão de 29/10/2026: nada vai ao Fracttal sem o livro lido; um ativo por vez (`_trava_do_ativo`: o servidor é um
# processo só); a OS criada que o livro não gravou fica em `_OS_SEM_LIVRO`, e a tentativa seguinte usa a MESMA (não cria
# outra); a OS concluída ou cancelada no Fracttal não recebe nada, e o Nexus segue sozinho.
_TRAVAS_ATIVO: dict = {}
_trava_das_travas = threading.Lock()
_OS_SEM_LIVRO: dict = {}            # código canônico -> a OS criada no Fracttal que o livro ainda não gravou


def _trava_do_ativo(cod: str) -> threading.Lock:
    from ...dados.equipamento import canon
    with _trava_das_travas:
        return _TRAVAS_ATIVO.setdefault(canon(cod), threading.Lock())


def _de_volta() -> str:
    """A tela de onde veio a ação (a Mesa ou a Confiabilidade), sem o prefixo: o login do Fracttal volta para ela."""
    return "/t/engenharia/mesa" if "/t/engenharia/mesa" in (request.referrer or "") else "/t/engenharia/confiabilidade"


def _sem_fracttal(msg: str, de: str):
    """A recusa com o "Entrar pelo Fracttal" (o login do OS Creator, que volta para a tela `de`): a gaveta mostra o link."""
    from urllib.parse import quote, urlencode

    from ...engenharia import acompanhamento as AC
    e = AC.Recusada(msg)
    e.entrar = "/os/login?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/"), safe="")
    return e


def _no_fracttal(fazer, de: str):
    """`fazer(api, regra, curto)` na sessão do Fracttal da pessoa (o api do clone, como o comentário da OS). Sem a
    sessão, ou com ela vencida: a recusa com o Entrar pelo Fracttal. O Fracttal que recusa ou não responde: a recusa com
    o porquê, e nada se grava no Nexus."""
    from flask import g

    from ...engenharia import acompanhamento as AC
    from ...engenharia import os_analise as OA
    app = current_app._get_current_object()
    s = sessao_do_os(app)
    jwt = str(s.get("jwt") or "")
    if not jwt:
        raise _sem_fracttal("Para criar e mexer na OS da análise, entre pelo Fracttal: a OS sai na sua sessão de lá.", de)
    clone(app)                                   # põe o `api` do clone no sys.path
    import api as os_api                         # noqa: E402
    from os_web import ativo_curto               # noqa: E402
    from os_web import os_acoes_web as regra     # noqa: E402
    from os_web import sessao as os_sessao       # noqa: E402
    with os_sessao.contexto(jwt, str((s.get("conta") or {}).get("email") or "")):
        try:
            return fazer(os_api, regra, ativo_curto.curto)
        except OA.Falhou as e:
            raise AC.Recusada(str(e)) from None
        except AC.Recusada:
            raise
        except os_api.SessionExpired:
            g.fracttal_venceu = True
            raise _sem_fracttal("A sessão do Fracttal venceu: entre de novo pelo Fracttal.", de) from None
        except os_api.FracttalError as e:
            raise AC.Recusada(f"O Fracttal recusou: {str(e)[:200]}. Nada foi gravado no Nexus.") from None
        except Exception as e:                   # noqa: BLE001 — Fracttal fora, cota
            logging.warning("acompanhamento: o Fracttal não respondeu (%s: %s)", type(e).__name__, str(e)[:160])
            raise AC.Recusada(f"O Fracttal não respondeu ({type(e).__name__}). Nada foi gravado; tente de novo.") \
                from None


def _depois_do_fracttal(gravar, folio: str, de_novo: str):
    """Grava no livro o que o Fracttal já fez. Se o livro falha, a OS existe lá: dizer o número e o que fazer
    (`de_novo`: o Pegar repetido usa a mesma OS; o encerrar repetido acha a OS concluída; o comentário repetido iria
    duas vezes à nota)."""
    from ...engenharia import acompanhamento as AC
    try:
        return gravar()
    except Exception as e:                       # noqa: BLE001
        logging.exception("acompanhamento: o Fracttal fez (OS %s), o livro do Nexus não gravou", folio)
        motivo = str(e) if isinstance(e, AC.Recusada) else type(e).__name__
        raise AC.Recusada(f"A OS {folio} já está no Fracttal, mas o Nexus não gravou ({motivo}). {de_novo}") from None


def _resposta_da_gaveta(r):
    """A gaveta da ação; com a sessão do Fracttal vencida no meio, quem entrou pelo Fracttal sai do Nexus junto e quem
    entrou pela Microsoft perde só o cookie do OS Creator (a regra do comentário da OS, revisão final de 24/10/2026)."""
    from flask import g, make_response
    resp = make_response(r)
    if g.get("fracttal_venceu"):
        from ...auth import encerrar, os_cookie_path, via_fracttal
        if via_fracttal():
            return encerrar("caiu", json=True)
        resp.delete_cookie("os_sessao", path=os_cookie_path())
    return resp


def _agora_brt():
    from datetime import datetime, timedelta, timezone
    return datetime.now(timezone(timedelta(hours=-3)))


def _livro_lido(lido: dict, o_que: str) -> None:
    """Nada vai ao Fracttal sem o livro lido agora: com a leitura que falhou (ou a cópia velha), a conferência de quem
    está com o ativo não vale, e a OS criada ficaria sem dono no Nexus (revisão de 29/10/2026)."""
    from ...engenharia import acompanhamento as AC
    if not lido.get("lido_em") or lido.get("velha"):
        raise AC.Recusada(f"Não consegui ler os acompanhamentos agora: nada foi {o_que} no Fracttal; tente de novo em "
                          "instantes")


def _os_para(api, cod: str, ativo: dict, para: dict, quem: str, agora, falhas: list, curto, desde=None) -> dict:
    """A OS de análise do ativo livre no nome de `para`: a que o livro não gravou na tentativa anterior (passada para
    `para`, se era de outra pessoa) ou uma nova. Fica em `_OS_SEM_LIVRO` até o livro gravar."""
    from ...dados.equipamento import canon
    from ...engenharia import os_analise as OA
    c = canon(cod)
    velha = _OS_SEM_LIVRO.get(c)
    if velha:
        if str(velha.get("fid") or "") != str(para.get("fid") or ""):
            OA.trocar_responsavel(api, velha["id"], para.get("fid"))
            velha = dict(velha, fid=para.get("fid"))
            _OS_SEM_LIVRO[c] = velha
        return dict(velha, aviso="")
    os_ = OA.criar(api, ativo, para, quem, agora, falhas, curto, desde=desde)
    _OS_SEM_LIVRO[c] = dict(os_, fid=para.get("fid"))
    return os_


def _sem_trava(cod: str):
    from ...engenharia import acompanhamento as AC
    return AC.Recusada("Outra pessoa está pegando ou encaminhando este ativo agora mesmo: recarregue a página em "
                       "instantes")


@bp_raiz.route("/os/_nexus/engenharia/acompanhamento/pegar", methods=["POST"])
def engenharia_acomp_pegar():
    from flask import session

    from ...dados.equipamento import canon
    from ...engenharia import acompanhamento as AC
    from .. import engenharia as T
    cod, de = request.form.get("cod", ""), _de_volta()

    def fazer():
        pode, _ = T._quem_pode()
        usuario = session.get("usuario")
        if not pode:                  # a recusa de quem não pode vale antes de todas (e não vai ao Fracttal)
            AC.pegar({"cod": cod}, usuario, pode)
        quem = AC._quem(usuario, pode, "pega um ativo para acompanhar")
        trava = _trava_do_ativo(cod)
        if not trava.acquire(blocking=False):
            raise _sem_trava(cod)
        try:
            d, lido, acomps, sep = T._agora_do_livro()
            _livro_lido(lido, "criado")
            ab = AC.aberto_de(acomps, cod, d.get("codigoHoje"))
            if ab:
                raise AC.Recusada(f"Este ativo já está com {ab['responsavel']['nome'] or 'outra pessoa'}: recarregue a "
                                  "página")
            s = next((x for x in sep["sinal"] if canon(x["cod"]) == canon(cod)), None)
            if not s:
                raise AC.Recusada("Este ativo não está em Ativos com sinal agora: recarregue a página")
            # a OS sai no nome da pessoa do login, pelo id dela no Fracttal (a lista do setor Engenharia)
            eu = next((p for p in T._pessoas(pode) if p.get("hmac") == quem["hmac"]), None) or {}
            para = {"fid": eu.get("fid"), "nome": quem["nome"]}
            falhas = (d.get("falhasEm") or {}).get(canon(cod), [])
            agora = _agora_brt()
            os_ = _no_fracttal(lambda api, regra, curto: _os_para(api, cod, s, para, quem["nome"], agora, falhas,
                                                                  curto), de)
            _depois_do_fracttal(lambda: AC.pegar(T._para_gravar(s), usuario, pode, os=os_, hoje=d.get("codigoHoje")),
                                os_["folio"],
                                f"Tente de novo: o Nexus usa a mesma OS {os_['folio']}, sem criar outra "
                                "(se o Nexus reiniciar antes, cancele a OS repetida no Fracttal).")
            _OS_SEM_LIVRO.pop(canon(cod), None)
        finally:
            trava.release()
        return (f"Agora este ativo está com você, com a OS {os_['folio']} no Fracttal: ele saiu de Ativos com sinal e foi "
                "para Em acompanhamento." + (f" {os_['aviso']}" if os_.get("aviso") else ""))
    return _resposta_da_gaveta(T._acao(cod, fazer, form="pegar"))


@bp_raiz.route("/os/_nexus/engenharia/acompanhamento/encaminhar", methods=["POST"])
def engenharia_acomp_encaminhar():
    from flask import session

    from ...dados.equipamento import canon
    from ...engenharia import acompanhamento as AC
    from ...engenharia import os_analise as OA
    from .. import engenharia as T
    cod, para_hmac, de = request.form.get("cod", ""), request.form.get("para", ""), _de_volta()
    viu_livre = request.form.get("livre") == "1"

    def fazer():
        pode, _ = T._quem_pode()
        usuario = session.get("usuario")
        pessoas = T._pessoas(pode)
        if not pode:
            AC.encaminhar({"cod": cod}, para_hmac, usuario, pode, pessoas)
        quem = AC._quem(usuario, pode, "encaminha um ativo")
        trava = _trava_do_ativo(cod)
        if not trava.acquire(blocking=False):
            raise _sem_trava(cod)
        try:
            d, lido, _a, sep = T._agora_do_livro()
            _livro_lido(lido, "mudado")
            s = next((x for x in sep["sinal"] if canon(x["cod"]) == canon(cod)), None)
            ab = next((x["acomp"] for x in sep["aberto"] if canon(x["acomp"]["cod"]) == canon(cod)), None)
            if viu_livre and ab:      # a gaveta viu o ativo livre e alguém o pegou depois (revisão final)
                raise AC.Recusada(f"Este ativo já está com {ab['responsavel']['nome'] or 'outra pessoa'}: recarregue a "
                                  "página para encaminhar")
            if not s and not ab:
                raise AC.Recusada("Este ativo não está em Ativos com sinal nem em acompanhamento: recarregue a página")
            para = next((p for p in pessoas if p.get("hmac") and p["hmac"] == para_hmac), None)
            if not para:
                raise AC.Recusada("Escolha uma pessoa da Engenharia para encaminhar")
            if ab and ab["responsavel"]["hmac"] == para["hmac"]:
                raise AC.Recusada(f"Este ativo já está com {ab['responsavel']['nome'] or para['nome']}")
            agora, os_, extra = _agora_brt(), None, ""
            if not ab:                # o ativo livre ganha a OS no nome de quem recebe
                falhas = (d.get("falhasEm") or {}).get(canon(cod), [])
                os_ = _no_fracttal(lambda api, regra, curto: _os_para(api, cod, s, para, quem["nome"], agora, falhas,
                                                                      curto), de)
                extra = f", com a OS {os_['folio']} no Fracttal no nome de quem recebe" + (
                    f". {os_['aviso']}" if os_.get("aviso") else "")
            elif ab.get("os_id"):     # o acompanhamento com OS: ela passa para quem recebe, com a linha na nota

                def trocar(api, regra, curto):
                    sit = OA.situacao(api, ab["os_id"])
                    if sit:
                        return f"a OS {ab['os_folio']} está {'concluída' if sit == 'concluida' else 'cancelada'} no " \
                               "Fracttal: o encaminhar ficou só no Nexus"
                    OA.trocar_responsavel(api, ab["os_id"], para.get("fid"))
                    try:
                        nota = _acrescentar_na_nota(api, regra, {"wid": ab["os_id"], "status": None, "nota": ""},
                                                    [OA.linha_encaminhou(quem["nome"], para["nome"], agora)])
                    except (_NotaIncompleta, _NotaNaoGravou) as e:
                        nota = f"a linha do encaminhar não foi à nota ({type(e).__name__})"
                    return f"a OS {ab['os_folio']} passou para {para['nome']} no Fracttal" + (
                        "" if nota == "sim" else f" ({nota})")
                with _trava_da_os(ab["os_folio"]):     # a linha da nota, como o comentário: um não apaga o outro
                    extra = "; " + _no_fracttal(trocar, de)
            gravar = (lambda: AC.encaminhar(T._para_gravar(s) if s and not ab else {"cod": cod}, para["hmac"], usuario,
                                            pode, pessoas, os=os_, hoje=d.get("codigoHoje")))
            if os_:
                _depois_do_fracttal(gravar, os_["folio"],
                                    f"Tente de novo: o Nexus usa a mesma OS {os_['folio']}, sem criar outra "
                                    "(se o Nexus reiniciar antes, cancele a OS repetida no Fracttal).")
                _OS_SEM_LIVRO.pop(canon(cod), None)
            elif ab and ab.get("os_id") and "passou para" in extra:
                _depois_do_fracttal(gravar, ab["os_folio"], "Encaminhe de novo: a OS já está com quem recebe.")
            else:
                gravar()
        finally:
            trava.release()
        return f"Encaminhado para {para['nome']}{extra}."
    return _resposta_da_gaveta(T._acao(cod, fazer, form="encaminhar"))


@bp_raiz.route("/os/_nexus/engenharia/acompanhamento/<aid>/salvar", methods=["POST"])
def engenharia_acomp_salvar(aid):
    from flask import abort, session

    from ...engenharia import acompanhamento as AC
    from ...engenharia import os_analise as OA
    from .. import engenharia as T
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():              # antes de qualquer leitura do banco
        abort(403)
    cod, de = request.form.get("cod") or T._cod_do(aid), _de_volta()
    f = request.form

    def fazer():
        pode, _ = T._quem_pode()
        usuario = session.get("usuario")
        if not f.get("fim"):          # sem o fim, só o início e o diagnóstico mudam: nada vai ao Fracttal
            return T._salvar_acompanhamento(aid, cod)
        lido = AC.ler(forcar=True)
        _livro_lido(lido, "encerrado")
        a = AC.estado(lido["eventos"]).get(aid)
        if not (a and a["aberto"] and a.get("os_id")):
            return T._salvar_acompanhamento(aid, cod)
        # o encerrar com OS: as regras do Nexus primeiro (concluir no Fracttal não volta), depois o Fracttal
        c = AC.conferir_encerrar(aid, f.get("inicio", ""), f.get("fim", ""), f.get("diagnostico", ""), usuario, pode)
        feito = _no_fracttal(lambda api, regra, curto: OA.encerrar(
            api, a["os_id"], c["diagnostico"], c["inicio"], c["fim"], a["responsavel"]["nome"] or ""), de)
        n = a["os_folio"]
        if "ja_cancelada" in feito:
            extra = f" A OS {n} está cancelada no Fracttal: o encerrar ficou só no Nexus."
        elif "ja_concluida" in feito:
            extra = f" A OS {n} já estava concluída no Fracttal."
        else:
            extra = (f" A OS {n} foi concluída no Fracttal: "
                     + ("o diagnóstico respondeu a subtarefa" if "subtarefa" in feito
                        else "a subtarefa já tinha o diagnóstico")
                     + (" e o fim da análise virou o fim da atividade." if "execucao" in feito
                        else "; a atividade já tinha a execução lançada."))
        return _depois_do_fracttal(lambda: T._salvar_acompanhamento(aid, cod, extra), n,
                                   "Salve de novo: a OS concluída não se conclui duas vezes.")
    return _resposta_da_gaveta(T._acao(cod, fazer, form="salvar"))


@bp_raiz.route("/os/_nexus/engenharia/acompanhamento/<aid>/comentar", methods=["POST"])
def engenharia_acomp_comentar(aid):
    from flask import abort, session

    from ...engenharia import acompanhamento as AC
    from ...engenharia import os_acompanhamento as O
    from ...engenharia import os_analise as OA
    from .. import engenharia as T
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    cod, de = request.form.get("cod") or T._cod_do(aid), _de_volta()
    texto = request.form.get("texto", "")

    def fazer():
        pode, _ = T._quem_pode()
        usuario = session.get("usuario")
        a = AC.estado(AC.ler(forcar=True)["eventos"]).get(aid)
        if not (a and a["aberto"]):
            AC.comentar(aid, texto, usuario, pode)          # as recusas de sempre (não achado, encerrado, sem poder)
        quem = AC._quem(usuario, pode, "comenta um acompanhamento")
        if not a.get("os_id"):
            # o comentário vai para a nota da OS (Levi, 30/10/2026: "só pode comentar com OS criada!"): sem ela, a
            # gaveta oferece o Gerar OS
            raise AC.Recusada("Este acompanhamento não tem OS: gere a OS da análise para comentar (o comentário vai "
                              "para a nota dela)")
        linha = O.linha_da_nota(O.texto_do_comentario(texto), quem["nome"], _agora_brt())

        def escrever(api, regra, curto):
            sit = OA.situacao(api, a["os_id"])
            if sit:
                return f"a OS {a['os_folio']} está {'concluída' if sit == 'concluida' else 'cancelada'} no Fracttal"
            try:
                return _acrescentar_na_nota(api, regra, {"wid": a["os_id"], "status": None, "nota": ""}, [linha])
            except _NotaIncompleta:
                raise AC.Recusada("O Fracttal não devolveu a OS inteira agora. Nada foi gravado; tente de novo.") \
                    from None
            except _NotaNaoGravou as e:
                raise AC.Recusada(f"O Fracttal não gravou a nota ({e}). Nada foi gravado; tente de novo.") from None
        with _trava_da_os(a["os_folio"]):
            nota = _no_fracttal(escrever, de)
        if nota == "sim":
            _depois_do_fracttal(lambda: AC.comentar(aid, texto, usuario, pode, linha_nota=linha), a["os_folio"],
                                "O comentário já foi para a nota da OS: não repita, para não ir duas vezes.")
            return f"Comentário salvo, também na nota da OS {a['os_folio']}, com a data e a hora."
        AC.comentar(aid, texto, usuario, pode)
        return f"Comentário salvo só no Nexus: {nota}."
    return _resposta_da_gaveta(T._acao(cod, fazer, form="comentar"))


# ── os comentários: só com OS, o Gerar OS, editar e apagar (30/10/2026) ──────────────────────────────────────────────
# Levi: "só pode comentar com OS criada! Para as que foram acompanhadas e não tem OS quando a pessoa for comentar deve
# aparecer 'gerar OS'. Outro ponto, tem que ter como apagar ou editar esse comentário! tanto aí quanto no quadro da
# equipe!". O comentário que foi para a nota da OS sai dela (ou muda nela) junto: a linha é achada pelo que o livro
# guardou dela (`linha_nota`) ou, no comentário de antes, pela data, o nome e o texto. A linha que alguém mudou no
# Fracttal fica como está, e a tela diz isso. Quem muda: quem escreveu, ou o administrador.
def _candidatas(c: dict) -> list[str]:
    """As linhas da nota que podem ser a deste comentário: a guardada, ou a do formato do comentário (a hora pode ter
    virado o minuto entre a nota e o livro)."""
    from datetime import timedelta

    from ...engenharia import os_acompanhamento as O
    if c.get("linha_nota"):
        return [c["linha_nota"]]
    q = c.get("quando")
    if not q:
        return []
    return [O.linha_da_nota(c.get("texto") or "", c.get("nome") or "", q - timedelta(minutes=m)) for m in (0, 1)]


def _mudar_linha_na_nota(api, regra, wid, candidatas: list[str], nova: str | None) -> str:
    """Troca (ou tira, com `nova` None) a linha do comentário na nota da OS. → "sim" ou o motivo de a nota ficar como
    está (a OS fechada, de várias tarefas, ou a linha que não está mais lá)."""
    from ...engenharia import os_analise as OA
    sit = OA.situacao(api, wid)
    if sit:
        return f"a OS está {'concluída' if sit == 'concluida' else 'cancelada'} no Fracttal"
    d = api.get_os_detalhes(wid) or {}
    if not d.get("tarefas"):
        raise _NotaIncompleta()
    pode_nota, motivo = regra.nota_pode_editar(regra.status_id_de(None, d), len(d.get("tarefas") or []))
    if not pode_nota:
        return motivo
    linhas = _base_da_nota(d).replace("\r\n", "\n").split("\n")

    def _n(x):
        return " ".join(str(x).split())
    # o comentário de várias linhas é um bloco de linhas seguidas na nota: casa o bloco inteiro
    for cand in (x for x in candidatas if x):
        bloco = [_n(x) for x in str(cand).replace("\r\n", "\n").split("\n")]
        k = len(bloco)
        i = next((j for j in range(len(linhas) - k + 1) if [_n(x) for x in linhas[j:j + k]] == bloco), None)
        if i is None:
            continue
        linhas[i:i + k] = str(nova).split("\n") if nova else []
        r = api.editar_nota_os(wid, "\n".join(linhas).strip("\n"))
        if not (isinstance(r, dict) and r.get("ok")):
            raise _NotaNaoGravou((r or {}).get("erro") or "sem resposta")
        return "sim"
    return "a linha do comentário não está mais na nota da OS (mudou no Fracttal)"


def _na_nota(fazer, de: str, folio):
    """`_no_fracttal` sob a trava da nota da OS `folio`, com as falhas da nota ditas em português."""
    from ...engenharia import acompanhamento as AC
    with _trava_da_os(folio):
        try:
            return _no_fracttal(fazer, de)
        except _NotaIncompleta:
            raise AC.Recusada("O Fracttal não devolveu a OS inteira agora. Nada mudou; tente de novo.") from None
        except _NotaNaoGravou as e:
            raise AC.Recusada(f"O Fracttal não gravou a nota ({e}). Nada mudou; tente de novo.") from None


def _linha_editada(c: dict, texto: str) -> str:
    from ...engenharia import os_acompanhamento as O
    return O.linha_da_nota(texto, c.get("nome") or "", c["quando"]) + " (editado)" if c.get("quando") else ""


@bp_raiz.route("/os/_nexus/engenharia/acompanhamento/<aid>/gerar-os", methods=["POST"])
def engenharia_acomp_gerar_os(aid):
    """A OS de análise do acompanhamento aberto antes dela, no nome de quem acompanha."""
    from flask import abort, session

    from ...dados.equipamento import canon
    from ...engenharia import acompanhamento as AC
    from .. import engenharia as T
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    cod, de = request.form.get("cod") or T._cod_do(aid), _de_volta()

    def fazer():
        pode, _ = T._quem_pode()
        usuario = session.get("usuario")
        quem = AC._quem(usuario, pode, "gera a OS de um acompanhamento")
        trava = _trava_do_ativo(cod)
        if not trava.acquire(blocking=False):
            raise _sem_trava(cod)
        try:
            lido = AC.ler(forcar=True)
            _livro_lido(lido, "criado")
            d = T._dados()["dados"]
            a = AC.estado(lido["eventos"], d.get("codigoHoje")).get(aid)
            if not (a and a["aberto"]):
                raise AC.Recusada("Este acompanhamento não está aberto: recarregue a página")
            if a.get("os_id"):
                raise AC.Recusada(f"Este acompanhamento já tem a OS {a['os_folio']}: recarregue a página")
            resp = next((p for p in T._pessoas(pode) if p.get("hmac") == a["responsavel"]["hmac"]), None) or {}
            para = {"fid": resp.get("fid"), "nome": a["responsavel"]["nome"] or resp.get("nome") or ""}
            ativo = T._ativo_da_conf(a["cod"]) or {"cod": a["cod"], "nome": a["cod"]}
            falhas = (d.get("falhasEm") or {}).get(canon(a["cod"]), [])
            agora = _agora_brt()
            os_ = _no_fracttal(lambda api, regra, curto: _os_para(api, a["cod"], ativo, para, quem["nome"], agora,
                                                                  falhas, curto, desde=a.get("desde")), de)
            _depois_do_fracttal(lambda: AC.gerar_os(aid, os_, usuario, pode), os_["folio"],
                                f"Tente de novo: o Nexus usa a mesma OS {os_['folio']}, sem criar outra "
                                "(se o Nexus reiniciar antes, cancele a OS repetida no Fracttal).")
            _OS_SEM_LIVRO.pop(canon(a["cod"]), None)
        finally:
            trava.release()
        return (f"A OS {os_['folio']} foi criada no Fracttal no nome de {para['nome'] or 'quem acompanha'}: agora os "
                "comentários vão para a nota dela." + (f" {os_['aviso']}" if os_.get("aviso") else ""))
    return _resposta_da_gaveta(T._acao(cod, fazer, form="gerar-os"))


def _mudar_comentario_do_acomp(aid, cid, editar: bool):
    from flask import abort, session

    from ...engenharia import acompanhamento as AC
    from .. import engenharia as T
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        abort(403)
    cod, de = request.form.get("cod") or T._cod_do(aid), _de_volta()

    def fazer():
        pode, _ = T._quem_pode()
        usuario, admin = session.get("usuario"), bool(session.get("admin"))
        c = AC.comentario_para_mudar(aid, cid, usuario, pode, admin)
        texto = AC.texto_do_comentario(request.form.get("texto", "")) if editar else ""
        a = AC.estado(AC.ler(forcar=True)["eventos"]).get(aid) or {}
        nova, extra = "", ""
        candidatas = _candidatas(c)
        if a.get("os_id") and candidatas:
            linha = _linha_editada(c, texto) if editar else None
            nota = _na_nota(lambda api, regra, curto: _mudar_linha_na_nota(api, regra, a["os_id"], candidatas, linha),
                            de, a.get("os_folio"))
            if nota == "sim":
                nova = linha or ""
                extra = f" A nota da OS {a['os_folio']} mudou junto."
            else:
                extra = f" A nota da OS ficou como estava: {nota}."
        if editar:
            gravar = (lambda: AC.editar_comentario(aid, cid, texto, usuario, pode, admin, linha_nota=nova))
        else:
            gravar = (lambda: AC.apagar_comentario(aid, cid, usuario, pode, admin))
        if "mudou junto" in extra:     # a nota já mudou: se o livro falhar agora, dizer, e não pedir para repetir às cegas
            _depois_do_fracttal(gravar, a.get("os_folio") or "", "A nota já mudou: recarregue a página antes de repetir.")
        else:
            gravar()
        return ("Comentário editado." if editar else "Comentário apagado.") + extra
    return _resposta_da_gaveta(T._acao(cod, fazer, form="comentar"))


@bp_raiz.route("/os/_nexus/engenharia/acompanhamento/<aid>/comentario/<cid>/editar", methods=["POST"])
def engenharia_acomp_coment_editar(aid, cid):
    return _mudar_comentario_do_acomp(aid, cid, editar=True)


@bp_raiz.route("/os/_nexus/engenharia/acompanhamento/<aid>/comentario/<cid>/apagar", methods=["POST"])
def engenharia_acomp_coment_apagar(aid, cid):
    return _mudar_comentario_do_acomp(aid, cid, editar=False)


def _mudar_comentario_da_os(wid: int, cid: str, editar: bool):
    """Editar ou apagar o comentário da página da OS do Quadro da equipe (JSON, como o comentar dela)."""
    from urllib.parse import quote, urlencode

    from flask import jsonify, session

    from ...engenharia import acompanhamento as AC
    from ...engenharia import os_acompanhamento as O
    from ...engenharia import os_equipe
    from ..engenharia import _os_para_gravar, _quem_pode_na_os as _quem_pode
    from ...auth.origem import de_outro_site as _de_outro_site
    if _de_outro_site():
        return jsonify({"erro": "Pedido de outro site: nada mudou."}), 403
    c_ = request.get_json(silent=True) or {}
    pode, _meu = _quem_pode()
    usuario, admin = session.get("usuario"), bool(session.get("admin"))
    folio = str(c_.get("folio") or "").strip()
    de = str(c_.get("de") or "")
    if not _PAGINA_DA_OS.match(de):
        de = f"/t/engenharia/equipe/os/{folio}" if folio.isdigit() else "/t/engenharia/equipe"
    o = os_equipe.ler_os(folio) if folio.isdigit() else None
    if not o or str(o.get("wid")) != str(wid):
        return jsonify({"erro": "Não achei esta OS no Fracttal: recarregue a página."}), 404
    os_ = _os_para_gravar(o)
    try:
        c = O.comentario_para_mudar(os_, cid, usuario, pode, admin)
        texto = O.texto_do_comentario(c_.get("texto")) if editar else ""
    except O.Recusada as e:
        return jsonify({"erro": str(e)}), 400
    nova, nota = "", None
    candidatas = _candidatas(c) if (c.get("nota") == "sim" or c.get("linha_nota")) else []
    if candidatas:
        s = sessao_do_os(current_app._get_current_object())
        if not s.get("jwt"):
            login = na_raiz("/os/login") + "?next=" + quote("/os/_nexus/card/voltar?" + urlencode({"de": de}, safe="/"),
                                                         safe="")
            return jsonify({"erro": "Para mudar a nota da OS, entre pelo Fracttal.", "login": login}), 401
        linha = _linha_editada(c, texto) if editar else None
        try:
            nota = _na_nota(lambda api, regra, curto: _mudar_linha_na_nota(api, regra, wid, candidatas, linha), de,
                         folio)
        except AC.Recusada as e:
            return jsonify({"erro": str(e), "login": getattr(e, "entrar", "") and na_raiz(e.entrar)}), 502
        nova = (linha or "") if nota == "sim" else ""
    try:
        if editar:
            O.editar_comentario(os_, cid, texto, usuario, pode, admin, nota=nota, linha_nota=nova)
        else:
            O.apagar_comentario(os_, cid, usuario, pode, admin, nota=nota)
    except O.Recusada as e:
        return jsonify({"erro": str(e)}), 400
    except Exception as e:                       # noqa: BLE001
        logging.exception("comentário da OS %s: a nota mudou, o livro do Nexus não", wid)
        return jsonify({"erro": "A nota da OS mudou, mas o Nexus não gravou (%s). Recarregue antes de repetir."
                                % type(e).__name__}), 502
    feito = "Comentário editado." if editar else "Comentário apagado."
    if nota == "sim":
        feito += f" A nota da OS {o['os']} mudou junto."
    elif nota:
        feito += f" A nota da OS ficou como estava: {nota}."
    return jsonify({"ok": True, "mensagem": feito})


@bp_raiz.route("/os/_nexus/engenharia/os/<int:wid>/comentario/<cid>/editar", methods=["POST"])
def engenharia_os_coment_editar(wid: int, cid: str):
    return _mudar_comentario_da_os(wid, cid, editar=True)


@bp_raiz.route("/os/_nexus/engenharia/os/<int:wid>/comentario/<cid>/apagar", methods=["POST"])
def engenharia_os_coment_apagar(wid: int, cid: str):
    return _mudar_comentario_da_os(wid, cid, editar=False)


# concluir a OS de ETM no Fracttal antes de finalizar pela Performance (25/11/2026): as rotas em etm_concluir.py, no mesmo
# blueprint, porque rodam na sessão do Fracttal de quem conclui (como o comentário que vai à nota da OS, acima)
from . import etm_concluir  # noqa: E402,F401
# abrir a OS que o robô das ETMs preparou (28/12/2026), pelo mesmo motivo
from . import etm_robo  # noqa: E402,F401
