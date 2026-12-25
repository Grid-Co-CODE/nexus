"""Chaves do Nexus pela tela (Base → Chaves do Nexus, 14/10/2026).

Levi, 14/10/2026, sobre pôr a chave das contestações no servidor pela T.I.: "Se precisa de TI então vou ter que mandar um
arquivo novo de deploy para a TI ué!". Escolheu a tela: o administrador cola a chave uma vez no Nexus do servidor, sem a
T.I. e sem reiniciar.

As regras:
- Só as chaves da lista CHAVES, cada uma com a conferência dela antes de gravar (a das contestações: uma chave privada
  X25519 válida e, havendo contestação no banco, que ela abra pelo menos uma). A tela nunca vira um editor do .env.
- Mora em `chaves.json`, na pasta de dados do Nexus (`acessos.pasta`, a mesma do acessos.json; fora do git, que é
  público), CIFRADA com AES-256-GCM numa chave derivada da NEXUS_SECRET_KEY (HKDF-SHA256, info própria) e presa ao nome
  da chave (dado associado): a cópia da pasta, sozinha, não abre nada. NEXUS_SECRET_KEY trocada = a gravada não abre: a
  tela diz isso e pede para colar de novo.
- A da tela vale na hora (o arquivo é relido a cada 30 s e logo depois de gravar) e VENCE a do .env; "Apagar" volta à do
  .env, se houver.
- A tela nunca mostra o valor, nem um pedaço dele: diz se está posta, de onde (tela ou .env), quando e por quem. O log
  diz quem gravou ou apagou qual chave, nunca o valor. Nada vai ao banco.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone

from flask import current_app, redirect, render_template, request, session

from . import acessos as A

log = logging.getLogger(__name__)

ARQUIVO = "chaves.json"
TTL_S = 30
TAMANHO_MAX = 4096
_INFO = b"nexus-chaves/v1"
_TRAVA = threading.Lock()
_CACHE: dict = {}
_CHAVE_CODIGO = "chaves_codigo"
_CHAVE_AVISO = "chaves_aviso"


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê (nunca com o valor colado)."""


def _b64d(s: str) -> bytes:
    s = str(s or "").strip()
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _conferir_contestacao(valor: str) -> str:
    """A privada das contestações: 32 bytes em base64 (o formato do par de 13/10/2026) que viram uma chave X25519 e, havendo
    contestação no banco, abrem pelo menos uma. Devolve a frase da conferência para o aviso."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

    from ..contratos import contestacoes as CT
    try:
        bruto = _b64d(valor)
        if len(bruto) != 32:
            raise ValueError
        X25519PrivateKey.from_private_bytes(bruto)
    except Exception:            # noqa: BLE001 — base64 quebrado, tamanho errado: a mensagem não repete o valor
        raise Recusada("Isto não é a chave privada das contestações: cole a linha inteira do arquivo "
                       "nexus_contestacao_privada.segredo.") from None
    try:
        from ..dados import conexao
        linhas = [l for l in CT.livros.ler(*conexao.banco(), CT.LIVRO, CT.ABA) if l.get("dados_cifrados")]
    except Exception as e:       # noqa: BLE001 — banco fora: grava, e diz que não deu para conferir
        return f"não consegui conferir com as contestações do banco ({type(e).__name__}); confira na tela Contestações"
    if not linhas:
        return "ainda não há contestação no banco para conferir"
    abertas = 0
    for l in linhas:
        try:
            CT.decifrar(l.get("dados_cifrados"), CT.contexto(l.get("id")), valor)
            abertas += 1
        except CT.CifraErro:
            pass
    if not abertas:
        raise Recusada(f"Esta chave não abre nenhuma das {len(linhas)} contestações gravadas no banco: é de outro par? "
                       "Nada foi gravado.")
    return f"ela abre {abertas} de {len(linhas)} contestações gravadas no banco"


def _conferir_acessos_publica(valor: str) -> str:
    """A PÚBLICA do Dashboard Thopen (login por pessoa, 14/10/2026): 32 bytes em base64 que viram uma chave X25519. Não
    há como conferir contra o painel (a privada só existe no servidor dele); a prova é a pessoa entrar."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    try:
        bruto = _b64d(valor)
        if len(bruto) != 32:
            raise ValueError
        X25519PublicKey.from_public_bytes(bruto)
    except Exception:            # noqa: BLE001
        raise Recusada("Isto não é a chave pública do Dashboard Thopen: cole a linha inteira do arquivo "
                       "thopen_acessos_publica.txt.") from None
    return "é uma chave pública válida; as contas criadas daqui em diante vão seladas para ela"


def _conferir_github_pcm(valor: str) -> str:
    """O token do GitHub do repositório do PCM (16/10/2026): o servidor não tinha nenhum, e o Publicar no App, o "Aplicar
    na semana em curso" do Quadro e o Fora_da_programacao.json do robô e do App paravam em "sem token do GitHub" (Levi,
    com o print da tela de publicar a W43). Confere só lendo: o GitHub aceita o token, ele enxerga o repositório e a conta
    pode gravar nele (o token clássico também precisa do escopo repo ou public_repo)."""
    from ..pcm import publicar as PB
    if not re.fullmatch(r"(ghp_|github_pat_)[A-Za-z0-9_]{20,250}", valor):
        raise Recusada("Isto não parece um token do GitHub (ele começa com ghp_ ou github_pat_): nada foi gravado.")
    repo, _ramo = PB.repositorio(current_app.config)
    try:
        r = PB._sessao(current_app.config).get(f"https://api.github.com/repos/{repo}", headers=PB._cab(valor), timeout=30)
    except Exception as e:       # noqa: BLE001 — rede, GitHub fora: não grava sem conferir
        raise Recusada(f"Não consegui falar com o GitHub ({type(e).__name__}): nada foi gravado; tente de novo.") from None
    if r.status_code == 401:
        raise Recusada("O GitHub recusou o token (vencido, apagado ou copiado pela metade): nada foi gravado.")
    if r.status_code in (403, 404):
        raise Recusada(f"Este token não enxerga o repositório {repo}: nada foi gravado.")
    if r.status_code != 200:
        raise Recusada(f"O GitHub respondeu {r.status_code}: nada foi gravado.")
    escopos = (getattr(r, "headers", None) or {}).get("X-OAuth-Scopes")
    if escopos is not None and not ({"repo", "public_repo"} & {e.strip() for e in escopos.split(",")}):
        raise Recusada("Este token não tem o escopo repo (marque \"repo\" ao criar o token clássico): nada foi gravado.")
    if not ((r.json() or {}).get("permissions") or {}).get("push"):
        raise Recusada(f"Este token só lê o repositório {repo}; o Nexus precisa gravar nele: nada foi gravado.")
    return f"o token abre o repositório {repo} e pode gravar nele"


def _conferir_andamento(nome: str):
    """As duas chaves do Andamento da Ronda COS (torre COS, 22/10/2026): as telas Ronda padronizada e Parede de eventos
    leem o Andamento pelo servidor do Nexus. A conferência mora com a leitura, em nexus/cos/andamento.py: o endereço é
    conferido falando com ele, e a chave pedindo a lista de clientes com ela."""
    def conferir(valor: str) -> str:
        from ..cos import andamento as AND
        try:
            return AND.conferir_para_a_tela(nome, valor, current_app.config)
        except AND.FonteErro as e:
            m = str(e)
            raise Recusada(f"{m[:1].upper()}{m[1:]}: nada foi gravado.") from None
    return conferir


def _conferir_cronograma(valor: str) -> str:
    """A chave do link do cronograma da zeladoria (06/11/2026, `nexus/zeladoria/cronograma_api.py`): quem a tem lê o
    cronograma sem login, então ela é longa. Não há do que conferir contra: é a chave combinada com quem vai ler."""
    if len(valor) < 32 or any(c.isspace() for c in valor):
        raise Recusada("A chave do cronograma precisa de 32 caracteres ou mais, sem espaço: nada foi gravado.")
    return f"a chave tem {len(valor)} caracteres"


def _conferir_nomes_equipe(valor: str) -> str:
    """A chave dos nomes da equipe (15/12/2026, `nexus/dados/nomes_equipe.py`): 32 bytes em base64, a mesma que vai para
    quem lê o livro `nexus_nomes_equipe` por fora. Não há contra o que conferir: com a chave nova, a carga da hora seguinte
    recifra o livro inteiro com ela (a cifra muda, então o livro regrava)."""
    try:
        if len(_b64d(valor)) != 32:
            raise ValueError
    except Exception:            # noqa: BLE001 — base64 quebrado, tamanho errado: a mensagem não repete o valor
        raise Recusada("A chave dos nomes da equipe precisa de 32 bytes em base64 (gere uma com "
                       "nexus.cadastro.cifra.gerar_chave()): nada foi gravado.") from None
    return "a chave tem 32 bytes; o livro dos nomes da equipe é recifrado com ela na próxima carga de hora em hora"


def _conferir_relatos_chave(valor: str) -> str:
    """A chave dos relatos do App de Campo (21/11/2026, `nexus/casca/relatos_app.py`): a mesma do App Setting do servidor
    do App. Quem a tem lê os relatos dos técnicos e responde em nome da Grid, então ela é longa."""
    if len(valor) < 32 or any(c.isspace() for c in valor):
        raise Recusada("A chave dos relatos do App precisa de 32 caracteres ou mais, sem espaço: nada foi gravado.")
    return f"a chave tem {len(valor)} caracteres"


def _conferir_guid(rotulo: str):
    """Os dois IDs do Mapa de equipe (08/11/2026, `nexus/campo/equipe/token_ms.py`): GUIDs de 8-4-4-4-12 caracteres
    hexadecimais, como o Entra ID mostra. Sem um token de verdade não há contra o que conferir (a prova é o celular
    registrar); o formato pega o engano comum: o domínio no lugar do diretório nunca casaria com o `tid` do token, e o
    Nexus recusaria todo celular."""
    def conferir(valor: str) -> str:
        from . import microsoft
        if not microsoft._GUID.fullmatch(valor.lower()):
            raise Recusada(f"{rotulo}: isto não é um GUID do Entra ID (8-4-4-4-12 caracteres hexadecimais, como o portal "
                           "mostra; o domínio da empresa não serve): nada foi gravado.")
        return "é um GUID no formato do Entra ID"
    return conferir


def _conferir_email_segredo(valor: str) -> str:
    """O segredo do registro que envia (25/11/2026, `nexus/emails/envio.py`): pede o token ao Entra ID com o diretório e o
    ID já gravados, sem mandar e-mail. Recusado pelo Entra ID não grava; sem o diretório e o ID, não há contra o que
    conferir, e a tela pede para gravá-los antes."""
    if len(valor) < 20 or any(c.isspace() for c in valor):
        raise Recusada("O segredo do aplicativo é um texto longo, sem espaço: nada foi gravado.")
    from ..emails import envio
    tenant, cliente = valor_ou_vazio("NEXUS_EMAIL_TENANT_ID"), valor_ou_vazio("NEXUS_EMAIL_CLIENT_ID")
    if not (tenant and cliente):
        raise Recusada("Grave antes o diretório e o ID do aplicativo do e-mail do Nexus: sem eles não há como conferir "
                       "o segredo. Nada foi gravado.")
    try:
        envio.pedir_token(tenant, cliente, valor)
    except envio.EnvioErro as ex:
        raise Recusada(f"O Microsoft 365 recusou o segredo ({ex}): nada foi gravado.") from None
    return "o Microsoft 365 aceitou o segredo (o Nexus pode pedir licença de enviar)"


def _conferir_email_remetente(valor: str) -> str:
    """A caixa que envia: um e-mail da Grid (o Mail.Send de aplicativo deixaria mandar como qualquer caixa do diretório;
    fora da Grid o Graph recusaria, e a tela pega o engano antes)."""
    v = valor.strip().lower()
    if not re.fullmatch(r"[a-z0-9._%+-]+@gridco\.com(\.br)?", v):
        raise Recusada("A caixa que envia é um e-mail da Grid (@gridco.com.br), como o MAIL_FROM do App de Campo: nada "
                       "foi gravado.")
    return f"os e-mails do Nexus saem de {v}"


def _conferir_email_enviar(valor: str) -> str:
    if valor not in ("1", "0"):
        raise Recusada("E-mail do Nexus, enviar nesta máquina: use 1 (liga) ou 0 (desliga): nada foi gravado.")
    return "1: esta máquina envia os e-mails do Nexus" if valor == "1" else "0: esta máquina não envia"


def _conferir_pt_decisao(valor: str) -> str:
    """A entrega da decisão de PT ao App (08/12/2026, `nexus/campo/pt_entrega.py`): "1" liga, "0" desliga nesta máquina."""
    if valor not in ("1", "0"):
        raise Recusada("PT, entregar a decisão ao App: use 1 (liga) ou 0 (desliga): nada foi gravado.")
    return ("1: o Nexus entrega a decisão da PT ao App" if valor == "1"
            else "0: a decisão fica no banco, e o App só a aplica se conseguir ler")


def _conferir_pt_assinatura(valor: str) -> str:
    """O envio da assinatura desenhada do De acordo da PT ao App (26/11/2026, `nexus/campo/pt_desenho.py`): "1" quando a
    rota do App estiver no ar, "0" para desligar."""
    if valor not in ("1", "0"):
        raise Recusada("PT, mandar a assinatura ao App: use 1 (liga) ou 0 (desliga): nada foi gravado.")
    return ("1: o De acordo manda a assinatura desenhada ao App antes de gravar" if valor == "1"
            else "0: a assinatura fica só no Nexus")


def _conferir_intranet_ids(valor: str) -> str:
    """O `ids.json` do pacote da intranet (14/12/2026, `nexus/cadastro/intranet.py`): o site do SharePoint e o id de cada
    lista da Operação. Não é segredo, mas o repositório é público e identificador do SharePoint não mora nele. A conferência
    é só do formato e das listas que o Nexus lê; se o app tem a leitura, quem diz é o "Testar a leitura" do Registro mestre."""
    from ..cadastro import intranet
    try:
        ids = intranet.conferir_ids(valor)
    except ValueError as e:
        raise Recusada(f"Intranet, site e listas: {e}: nada foi gravado.") from None
    return f"o site e as {len(ids['listas'])} listas que o Nexus lê estão no arquivo"


def valor_ou_vazio(nome: str) -> str:
    try:
        return valor(nome) or ""
    except Exception:        # noqa: BLE001 — fora de um pedido (sem current_app): sem a chave
        return ""


def _conferir_grava(valor: str) -> str:
    """O NEXUS_EQUIPE_GRAVA (09/11/2026): só "1" (o Mapa de equipe grava nesta máquina) ou "0" (não grava). A tela não
    mostra o valor de nenhuma chave; o aviso de gravar diz qual ficou, e a tela do Mapa de equipe mostra ao administrador
    se a gravação está ligada nesta máquina."""
    if valor not in ("1", "0"):
        raise Recusada("Mapa de equipe, gravar nesta máquina: use 1 (liga) ou 0 (desliga): nada foi gravado.")
    return "1: o Mapa de equipe grava nesta máquina" if valor == "1" else "0: o Mapa de equipe não grava nesta máquina"


# nome da variável → o que é, para que serve, e a conferência antes de gravar
def _conferir_esri(valor: str) -> str:
    """A chave de API da Esri (ArcGIS Location Platform): um texto longo, sem espaço (as de hoje começam com AAPT)."""
    import re as _re
    if not _re.fullmatch(r"[A-Za-z0-9._\-]{40,600}", valor or ""):
        raise Recusada("A chave de API da Esri é um texto longo (40 caracteres ou mais), sem espaço: nada foi gravado.")
    return f"a chave tem {len(valor)} caracteres"


def _conferir_openmeteo(valor: str) -> str:
    """A chave da API comercial do Open-Meteo (o plano pago): um texto sem espaço. Sem ela, a consulta de satélite usa o
    endereço grátis, que é só para uso não comercial."""
    import re as _re
    if not _re.fullmatch(r"[A-Za-z0-9._\-]{8,200}", valor or ""):
        raise Recusada("A chave do Open-Meteo é um texto sem espaço (8 caracteres ou mais): nada foi gravado.")
    return f"a chave tem {len(valor)} caracteres"


def _conferir_openrouter(valor: str) -> str:
    """A chave do OpenRouter (14/11/2026, a Nexus IA pelo Nemotron 3 Ultra grátis): começa com sk-or-. Confere pela
    página da própria chave no OpenRouter (/api/v1/key), que não gasta pedido: recusada (401, 403) não grava."""
    import requests
    if not re.fullmatch(r"sk-or-[A-Za-z0-9_\-]{20,200}", valor or ""):
        raise Recusada("Isto não parece uma chave do OpenRouter (ela começa com sk-or-): nada foi gravado.")
    try:
        r = requests.get("https://openrouter.ai/api/v1/key", timeout=30, headers={"Authorization": f"Bearer {valor}"})
    except Exception as e:       # noqa: BLE001 — rede: não grava sem conferir
        raise Recusada(f"Não consegui falar com o OpenRouter ({type(e).__name__}): nada foi gravado; tente de novo.") from None
    if r.status_code in (401, 403):
        raise Recusada(f"O OpenRouter recusou a chave ({r.status_code}): vencida, apagada ou copiada pela metade. Nada foi "
                       "gravado.")
    if r.status_code != 200:
        raise Recusada(f"O OpenRouter respondeu {r.status_code}: nada foi gravado.")
    return "o OpenRouter reconheceu a chave"


# as 3 vagas do OpenRouter (14/11/2026, Levi: "troca as keys da nvidea pelo do openrouter mesmo! aí fica 3"): a aba IA
# das Chaves das fontes; a ordem é a do rodízio (nexus/comando/ia.py, `vagas`). A 1ª é a OPENROUTER_API_KEY de sempre
def _conferir_anthropic(valor: str) -> str:
    """A chave da Anthropic (18/11/2026, Levi: "consegui uma chave API do claude para brincar na parte de usinas"): começa
    com sk-ant-. Confere pela ficha dos dois modelos que a Nexus IA usa dela, o Claude Sonnet 5.6 (a pergunta) e o Haiku
    5.5 (o Insights), na API de modelos (`models.retrieve`), que não gasta crédito: recusada (401, 403) não grava, e a
    conta sem um dos dois também não."""
    if not re.fullmatch(r"sk-ant-[A-Za-z0-9_\-]{20,300}", valor or ""):
        raise Recusada("Isto não parece uma chave da Anthropic (ela começa com sk-ant-): nada foi gravado.")
    try:
        import anthropic
    except ImportError:
        raise Recusada("O SDK da Anthropic (pacote anthropic) não está instalado neste servidor: nada foi gravado.") from None
    try:
        cli = anthropic.Anthropic(api_key=valor, timeout=30, max_retries=0)
        for mid in ("claude-sonnet-5-6", "claude-haiku-5-5"):
            cli.models.retrieve(mid)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise Recusada(f"A Anthropic recusou a chave ({e.status_code}): vencida, apagada ou copiada pela metade. Nada foi "
                       "gravado.") from None
    except anthropic.NotFoundError:
        raise Recusada("A chave vale, mas esta conta da Anthropic não tem o Claude Sonnet 5.6 ou o Haiku 5.5: nada foi gravado.") from None
    except anthropic.APIStatusError as e:
        raise Recusada(f"A Anthropic respondeu {e.status_code}: nada foi gravado; tente de novo.") from None
    except anthropic.APIConnectionError as e:
        raise Recusada(f"Não consegui falar com a Anthropic ({type(e).__name__}): nada foi gravado; tente de novo.") from None
    return "a Anthropic reconheceu a chave, o Claude Sonnet 5.6 e o Haiku 5.5"


_VAGA_OPENROUTER = {
    "para": "a Nexus IA (o Pergunte à Nexus IA e o diagnóstico do dia no prontuário) responder pelo Nemotron 3 Ultra "
            "grátis do OpenRouter (50 pedidos por dia por conta grátis; 1.000 com US$ 10 de crédito). Quando esta chave "
            "é barrada (a cota do dia, o limite) ou recusada, a pergunta vai à próxima",
    "arquivo": "",
    "dica": "a chave criada em openrouter.ai/keys (começa com sk-or-)",
    "grupo": "ia",
}


CHAVES = {
    "NEXUS_CONTESTACAO_CHAVE_PRIVADA": {
        "nome": "Contestações dos clientes (chave privada)",
        "para": "abrir o nome, o contato e a mensagem do cliente em Comando → Contestações",
        "arquivo": "nexus_contestacao_privada.segredo",
        "conferir": _conferir_contestacao,
    },
    # o login por pessoa do Dashboard Thopen (14/10/2026): o nome e o e-mail de cada conta vão ao banco selados para o
    # painel (nexus/contratos/acessos_clientes.py). Trocar o par = as contas de antes não abrem lá: gere o link de novo
    "NEXUS_ACESSOS_5080_PUBLICA": {
        "nome": "Acessos dos clientes ao Dashboard Thopen (chave pública do painel)",
        "para": "criar as contas em Base → Acessos dos clientes (o painel abre o nome e o e-mail com a "
                "privada dele)",
        "arquivo": "thopen_acessos_publica.txt",
        "conferir": _conferir_acessos_publica,
    },
    # o GitHub do repositório do PCM (16/10/2026): o servidor do Nexus não tinha token (nexus/pcm/publicar.token)
    "NEXUS_PCM_GITHUB_TOKEN": {
        "nome": "GitHub do PCM (token do repositório gridco-pcm-data)",
        "para": "publicar a semana no App, gravar a reprogramação da semana em curso e mandar o arquivo Fora da "
                "programação ao robô do PCM e ao App",
        "arquivo": "",
        "dica": "o token que o GitHub mostra uma vez só, ao criar (começa com ghp_ ou github_pat_)",
        "conferir": _conferir_github_pcm,
    },
    # a torre COS (22/10/2026): o endereço não é segredo, mas fica fora do repositório (público), como a chave
    "NEXUS_COS_ANDAMENTO_URL": {
        "nome": "Andamento da Ronda COS (endereço)",
        "para": "as telas Ronda padronizada e Parede de eventos da torre COS",
        "arquivo": "",
        "dica": "o endereço da porta 3002 do servidor da Ronda COS, como http://servidor:3002",
        "conferir": _conferir_andamento("NEXUS_COS_ANDAMENTO_URL"),
    },
    "NEXUS_COS_ANDAMENTO_CHAVE": {
        "nome": "Andamento da Ronda COS (chave de leitura)",
        "para": "as telas Ronda padronizada e Parede de eventos da torre COS (grave o endereço antes)",
        "arquivo": "",
        "dica": "a ANDAMENTO_NEXUS_CHAVE do .env do servidor da Ronda COS",
        "conferir": _conferir_andamento("NEXUS_COS_ANDAMENTO_CHAVE"),
    },
    # a torre Zeladoria (06/11/2026): o link do cronograma que o Radar dava ao app central (a CRONOGRAMA_API_KEY de lá)
    "NEXUS_ZELADORIA_CRONOGRAMA_CHAVE": {
        "nome": "Zeladoria: link do cronograma (chave de leitura)",
        "para": "o app central lê o cronograma de zeladoria em /t/zeladoria/api/cronograma, com esta chave no header "
                "x-api-key",
        "arquivo": "",
        "dica": "uma chave longa (32 caracteres ou mais), a mesma que vai para quem lê o cronograma",
        "conferir": _conferir_cronograma,
    },
    # os nomes da equipe para quem lê o banco sem a chave do cadastro (15/12/2026, nexus/dados/nomes_equipe.py): a
    # ferramenta de acompanhamento do PCM lê o livro nexus_nomes_equipe com esta chave, que só abre o nome
    "NEXUS_CHAVE_NOMES_EQUIPE": {
        "nome": "Nomes da equipe (a chave que só abre o nome)",
        "para": "cifrar o nome operacional de cada pessoa no livro nexus_nomes_equipe: quem lê o banco por fora, com esta "
                "chave, liga o pessoa_id dos fatos ao nome sem a chave geral do cadastro (CPF, telefone e endereço seguem "
                "fechados)",
        "arquivo": "",
        "dica": "32 bytes em base64, a mesma que vai para quem lê o livro",
        "conferir": _conferir_nomes_equipe,
    },
    # os relatos do App de Campo nas Sugestões do Início (21/11/2026, nexus/casca/relatos_app.py): o Nexus lê e responde
    # pelo servidor do App, com esta chave no cabeçalho X-Nexus-Chave (a mesma do App Setting de lá)
    "NEXUS_APP_RELATOS_CHAVE": {
        "nome": "Relatos do App de Campo (chave do Nexus)",
        "para": "ler os relatos dos técnicos (\"Reportar problema ou melhoria\") nas Sugestões do Início e responder a eles "
                "pelo Nexus; o técnico lê a resposta em Meus relatos, no App",
        "arquivo": "",
        "dica": "a mesma chave longa (32 caracteres ou mais) que está no App Setting do servidor do App de Campo",
        "conferir": _conferir_relatos_chave,
    },
    # o endereço da rota (NEXUS_APP_RELATOS_URL) saiu daqui em 22/11/2026 (Levi: "se o 'Relatos do App de Campo
    # (endereço)' não é para usar então tira da tela!"): vale o padrão do código ou o .env
    # o Mapa de equipe (08/11/2026): a página do App de Campo, dentro do Nexus Field, manda o ID token da Microsoft ao
    # registrar o celular, e o Nexus confere a assinatura, o público (o registro SPA do App) e o diretório (o da Grid).
    # Os dois IDs não são segredo (estão no JavaScript do App), mas ficam fora do repositório público, como o endereço
    # do COS; pela tela, mudam sem a T.I.
    "NEXUS_EQUIPE_MS_CLIENT_ID": {
        "nome": "Mapa de equipe: ID do aplicativo do App de Campo (Entra ID)",
        "para": "conferir o login Microsoft que a página do App de Campo manda ao registrar o celular do técnico no "
                "Nexus Field (Mapa de equipe): o token tem de ser do registro SPA do App de Campo, não de outro aplicativo",
        "arquivo": "",
        "dica": "o ID do aplicativo (client id) do registro do App de Campo no Entra ID, um GUID de 8-4-4-4-12 "
                "caracteres (o clientId do msalConfig do campo.html)",
        "conferir": _conferir_guid("ID do aplicativo do App de Campo"),
    },
    "NEXUS_EQUIPE_MS_TENANT_ID": {
        "nome": "Mapa de equipe: diretório da Grid Co. no Entra ID",
        "para": "conferir que o login Microsoft que a página do App de Campo manda ao registrar o celular do técnico no "
                "Nexus Field (Mapa de equipe) é de uma conta da Grid Co., e não de outro diretório",
        "arquivo": "",
        "dica": "o ID do diretório (tenant id) da Grid Co. no Entra ID, um GUID de 8-4-4-4-12 caracteres (o da "
                "authority do msalConfig do campo.html), não o domínio",
        "conferir": _conferir_guid("ID do diretório da Grid Co."),
    },
    # o satélite do Mapa de equipe (12/11/2026, Levi: "Quero a visão de mapa e satélite", e a escolha dele: a Esri). A
    # chave vai ao navegador de quem abre o mapa (é como a Esri funciona: restrinja-a ao endereço do Nexus na conta)
    "NEXUS_ESRI_CHAVE": {
        "nome": "Mapa de equipe: satélite (chave de API da Esri)",
        "para": "o botão Satélite do Mapa de equipe (a imagem World Imagery da Esri, a que mostra os painéis das usinas); "
                "sem ela, o botão não aparece",
        "arquivo": "",
        "dica": "a chave de API criada em developers.arcgis.com (ArcGIS Location Platform), com o acesso a Basemaps; "
                "restrinja-a ao endereço app.gridco.com.br na conta",
        "conferir": _conferir_esri,
    },
    # o satélite das ETMs (02/12/2026, Levi: o servidor busca na hora, "insere as chaves em base > chaves de acesso"): o
    # SARAH-3 vem do Open-Meteo; com esta chave, pelo plano comercial (customer-satellite-api); sem ela, pelo endereço
    # grátis, só para uso não comercial. O INPE não tem chave (o binário é público)
    "NEXUS_SATELITE_OPENMETEO_CHAVE": {
        "nome": "ETMs: satélite SARAH-3 (chave da API comercial do Open-Meteo)",
        "para": "a consulta de satélite por usina e período em Performance › Validação de dados › Satélite pelo plano comercial do "
                "Open-Meteo; sem ela, a consulta vai pelo endereço grátis (uso não comercial). O INPE não precisa de chave",
        "arquivo": "",
        "dica": "a chave (API key) do plano comercial em open-meteo.com; o servidor precisa de saída para "
                "customer-satellite-api.open-meteo.com",
        "conferir": _conferir_openmeteo,
    },
    # a gravação do Mapa de equipe (09/11/2026, pedido da sessão Nexus Field: a variável só existia no .env do servidor,
    # que o Levi não alcança). O chaves.json é da MÁQUINA (a pasta de dados): gravada na tela do servidor, vale só lá, e
    # a regra "uma máquina por vez" continua. Vale sem reiniciar (`gravador.ativo` a lê a cada pedido e a cada rodada)
    "NEXUS_EQUIPE_GRAVA": {
        "nome": "Mapa de equipe: gravar nesta máquina",
        "para": "ligar (1) ou desligar (0) o Mapa de equipe NESTA máquina: as rotas do celular recebem e o gravador põe "
                "no banco os pontos, os deslocamentos, as chaves dos aparelhos e o registro de quem viu. Uma máquina só "
                "(o servidor): o PC e o servidor nunca gravam juntos. A guarda de 7 dias no banco é a limpeza da "
                "T.I. (docs/mapa-equipe-pedido-ti.md)",
        "arquivo": "",
        "dica": "1 para ligar, 0 para desligar; Apagar volta ao .env do servidor (sem ele, desligado)",
        "conferir": _conferir_grava,
        # não é segredo: uma escolha, e a tela diz como está (09/11/2026, a 1ª tentativa no servidor: o campo de senha
        # recebeu o que o navegador preencheu sozinho, e a tela recusou "use 1 (liga) ou 0 (desliga)")
        "escolha": (("1", "1 · liga o Mapa de equipe nesta máquina"), ("0", "0 · desliga")),
    },
    # a Anthropic (18/11/2026, Levi: "adapte o nexus para receber essa chave e dar prioridade a ela na aba usinas [...]
    # quero usar só o haiku 5.5 na qualidade alta"; no mesmo dia, pela demora, "bote no potência média"): com ela, a Nexus
    # IA das usinas responde pelo Claude Haiku 5.5 no esforço médio, e as grátis do OpenRouter ficam de reserva
    # (nexus/comando/ia.py: `PREFERIDOS`, `ESFORCO`, `perguntar`). 25/12/2026: a pergunta passou ao Sonnet 5.6, e o Haiku
    # ficou com o Insights da madrugada
    "ANTHROPIC_API_KEY": {
        "nome": "Anthropic: Claude Sonnet 5.6 e Haiku 5.5 (vêm antes das grátis)",
        "para": "a Nexus IA das usinas: o Pergunte à Nexus IA, no prontuário e no alto da lista de usinas, responde pelo "
                "Claude Sonnet 5.6, e o Insights de cada usina, feito de madrugada, pelo Claude Haiku 5.5. As grátis do "
                "OpenRouter ficam de reserva: se o Claude não responder (sem crédito, limite, chave recusada), a pergunta vai "
                "a elas. Desde 16/12/2026 é também a do Pedir com IA do OS Creator, pelo Claude Sonnet 5.5. É paga pelo "
                "uso, e o teto do mês da Nexus IA vale",
        "arquivo": "",
        "dica": "a chave criada em platform.claude.com, em API Keys (começa com sk-ant-)",
        "grupo": "ia",
        "conferir": _conferir_anthropic,
    },
    # o envio de e-mail pelo próprio Nexus (25/11/2026, nexus/emails/envio.py; Levi: "a informação do app de campo tem
    # que chegar para o Nexus e o Nexus passa essa informação para os e-mails"; "É só a gente usar a mesma credencial"):
    # as mesmas do registro do App de Campo no Entra ID (Mail.Send de aplicativo, consentido em 25/08), coladas aqui
    # pelo administrador. O segredo trocado no App tem de ser trocado aqui também: a tela de e-mails avisa a recusa
    "NEXUS_EMAIL_TENANT_ID": {
        "nome": "E-mail do Nexus: diretório da Grid Co. no Entra ID",
        "para": "o Nexus mandar e-mail pelo Microsoft 365 (o mesmo diretório do registro do App de Campo)",
        "arquivo": "",
        "dica": "o TENANT das variáveis de ambiente do App de Campo (gridco-campo-mw), um GUID de 8-4-4-4-12 caracteres",
        "conferir": _conferir_guid("Diretório da Grid Co."),
    },
    "NEXUS_EMAIL_CLIENT_ID": {
        "nome": "E-mail do Nexus: ID do aplicativo que envia",
        "para": "o Nexus mandar e-mail pelo Microsoft 365, com a permissão Mail.Send do registro do App de Campo",
        "arquivo": "",
        "dica": "o CLIENT das variáveis de ambiente do App de Campo (gridco-campo-mw), um GUID",
        "conferir": _conferir_guid("ID do aplicativo"),
    },
    "NEXUS_EMAIL_CLIENT_SECRET": {
        "nome": "E-mail do Nexus: segredo do aplicativo",
        "para": "o Nexus pedir ao Microsoft 365 a licença de enviar. Ao gravar, o Nexus confere com o diretório e o ID "
                "acima se o segredo abre, sem mandar e-mail nenhum",
        "arquivo": "",
        "dica": "o GRAPH_CLIENT_SECRET das variáveis de ambiente do App de Campo (grave antes o diretório e o ID)",
        "conferir": _conferir_email_segredo,
    },
    "NEXUS_EMAIL_REMETENTE": {
        "nome": "E-mail do Nexus: caixa que envia",
        "para": "a caixa de onde os e-mails do Nexus saem (a mesma do App de Campo)",
        "arquivo": "",
        "dica": "o MAIL_FROM das variáveis de ambiente do App de Campo (a naoresponda@)",
        "conferir": _conferir_email_remetente,
    },
    # uma máquina só manda (25/11/2026): o Nexus do PC do Levi e o do servidor rodam o mesmo código, e os dois mandariam
    # cada e-mail duas vezes. Ligado só no servidor, como a gravação do Mapa de equipe
    "NEXUS_EMAIL_ENVIAR": {
        "nome": "E-mail do Nexus: enviar nesta máquina",
        "para": "ligar (1) ou desligar (0) o envio dos e-mails do Nexus NESTA máquina. Uma máquina só (o servidor): o PC e "
                "o servidor nunca enviam juntos, senão cada e-mail sai duas vezes",
        "arquivo": "",
        "dica": "1 para ligar, 0 para desligar; Apagar volta ao .env (sem ele, desligado)",
        "conferir": _conferir_email_enviar,
        "escolha": (("1", "1 · esta máquina envia os e-mails do Nexus"), ("0", "0 · não envia")),
    },
    # a assinatura desenhada do De acordo da PT (26/11/2026, nexus/campo/pt_desenho.py; Levi: "Em vez de precisar mudar o
    # .env, joga lá no chaves do Nexus da base, que eu coloco 1 e salvo"): liga o envio ao App quando a rota de lá existir
    "NEXUS_PT_ASSINATURA_APP": {
        "nome": "PT: mandar a assinatura do De acordo ao App",
        "para": "o De acordo da PT mandar a assinatura desenhada no card ao App de Campo antes de gravar a decisão, para o "
                "PDF da PT levar a assinatura de quem aprovou ao lado da do técnico. Ligue (1) só quando o App tiver a "
                "rota no ar: ligado e sem a rota, o De acordo é recusado. Desligado (0), a assinatura é exigida e fica só "
                "no Nexus",
        "arquivo": "",
        "dica": "1 para ligar, 0 para desligar; Apagar volta ao .env (sem ele, desligado)",
        "conferir": _conferir_pt_assinatura,
        "escolha": (("1", "1 · manda a assinatura ao App"), ("0", "0 · fica só no Nexus")),
    },
    # a decisão de PT entregue ao App pelo Nexus (08/12/2026, nexus/campo/pt_entrega.py): desde 04/12 o App não lê o banco
    # (403 por IP) e o De acordo daqui não chegava ao técnico. Ausente vale ligada; o 0 desliga nesta máquina
    "NEXUS_PT_DECISAO_APP": {
        "nome": "PT: entregar a decisão ao App",
        "para": "o Nexus mandar ao App de Campo a decisão da PT (De acordo e Não autorizo) logo depois de gravá-la e, de "
                "10 em 10 min, enquanto a PT ainda espera lá. Sem a entrega, o App só aplica o que conseguir ler no banco. "
                "Ausente vale ligada; 0 desliga nesta máquina",
        "arquivo": "",
        "dica": "1 para ligar, 0 para desligar; Apagar volta ao .env (sem ele, ligada)",
        "conferir": _conferir_pt_decisao,
        "escolha": (("1", "1 · entrega a decisão ao App"), ("0", "0 · não entrega")),
    },
    # o Registro mestre direto da intranet (14/12/2026, nexus/cadastro/intranet.py): as listas da Operação no SharePoint,
    # lidas pelo Graph com a credencial do login Microsoft (NEXUS_MS_*, no .env do servidor). Aqui vai só ONDE ler
    "NEXUS_INTRANET_IDS": {
        "nome": "Intranet: site e listas da Operação (o ids.json do pacote)",
        "para": "o Registro mestre ler as usinas, as equipes e as pessoas direto das listas da intranet (Base → Registro "
                "mestre → Atualizar), no lugar do CSV exportado à mão. Só leitura: o Nexus não grava na intranet",
        "arquivo": "",
        "dica": "o conteúdo inteiro do ids.json do pacote da intranet (abra no Bloco de Notas, copie tudo e cole)",
        "conferir": _conferir_intranet_ids,
    },
    # o OpenRouter (14/11/2026): 3 vagas, na ordem do rodízio; a da tela vence a do .env (nexus/comando/ia.py, `vagas`)
    "OPENROUTER_API_KEY": dict(_VAGA_OPENROUTER, nome="OpenRouter: chave 1 (a primeira a ser usada)",
                               conferir=_conferir_openrouter),
    "OPENROUTER_API_KEY_2": dict(_VAGA_OPENROUTER, nome="OpenRouter: chave 2 (quando a 1 é barrada)",
                                 conferir=_conferir_openrouter),
    "OPENROUTER_API_KEY_3": dict(_VAGA_OPENROUTER, nome="OpenRouter: chave 3 (quando a 1 e a 2 são barradas)",
                                 conferir=_conferir_openrouter),
    # a 4ª, só do OS Creator (15/11/2026, Levi: "esse 4° slot terá o objetivo de servir demandas do OS Creator"): fora do
    # rodízio da Nexus IA; o OS Creator a lê por `nexus.comando.ia.chave_os_creator`
    "OPENROUTER_API_KEY_OS_CREATOR": dict(
        _VAGA_OPENROUTER, nome="OpenRouter: chave 4 (só para o OS Creator)", conferir=_conferir_openrouter,
        para="nada, desde 16/12/2026: o Pedir com IA do OS Creator, que a usava, passou para a chave da Anthropic "
             "(Claude Sonnet 5.5). Fica fora do rodízio da Nexus IA"),
}


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _caminho(config):
    p = A.pasta(config)
    return (p / ARQUIVO) if p else None


def _aead(config):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    segredo = str(config.get("NEXUS_SECRET_KEY") or config.get("SECRET_KEY") or "").encode("utf-8")
    if not segredo:
        raise Recusada("Este Nexus está sem a NEXUS_SECRET_KEY: não há como guardar a chave cifrada.")
    return AESGCM(HKDF(algorithm=hashes.SHA256(), length=32, salt=hashlib.sha256(_INFO).digest(),
                       info=_INFO).derive(segredo))


def _cifrar(config, nome: str, valor: str) -> str:
    nonce = os.urandom(12)
    return base64.urlsafe_b64encode(nonce + _aead(config).encrypt(nonce, valor.encode("utf-8"),
                                                                  nome.encode("utf-8"))).decode("ascii")


def _decifrar(config, nome: str, cifra: str) -> str:
    bruto = base64.urlsafe_b64decode(str(cifra))
    return _aead(config).decrypt(bruto[:12], bruto[12:], nome.encode("utf-8")).decode("utf-8")


def _ler(config) -> dict:
    """{nome: {cifra, quando, por}} do arquivo, com cópia de TTL_S. Sem pasta ou sem arquivo: vazio."""
    caminho = _caminho(config)
    if caminho is None:
        return {}
    c = _CACHE.get(str(caminho))
    if c and time.time() - c[0] < TTL_S:
        return c[1]
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}
    except Exception as e:       # noqa: BLE001 — arquivo estragado: nenhuma chave da tela, e o log diz
        log.error("Chaves do Nexus: não consegui ler %s (%s); vale o .env.", caminho, type(e).__name__)
        dados = {}
    dados = {k: v for k, v in dados.items() if k in CHAVES and isinstance(v, dict) and v.get("cifra")}
    _CACHE[str(caminho)] = (time.time(), dados)
    return dados


def _gravar_arquivo(config, dados: dict) -> None:
    caminho = _caminho(config)
    if caminho is None:
        raise Recusada("Este Nexus está sem pasta de dados (NEXUS_DADOS): nada foi gravado.")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(caminho.name + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)     # no servidor (Linux), só o dono lê; no Windows não muda nada
    except OSError:
        pass
    os.replace(tmp, caminho)
    _CACHE.pop(str(caminho), None)


def valor(nome: str, config=None) -> str | None:
    """A chave em uso: a da tela (decifrada) e, sem ela, a do .env. A da tela que não abre (NEXUS_SECRET_KEY trocada)
    não vale: fica a do .env, e a tela diz."""
    cfg = current_app.config if config is None else config
    item = _ler(cfg).get(nome)
    if item:
        try:
            return _decifrar(cfg, nome, item["cifra"])
        except Exception:        # noqa: BLE001 — chave de cifra trocada ou arquivo mexido
            log.error("Chaves do Nexus: a %s gravada pela tela não abre (a NEXUS_SECRET_KEY mudou?); vale a do .env.",
                      nome)
    return str(cfg.get(nome) or "").strip() or None


def estado(config) -> list[dict]:
    """Cada chave da lista: {id, nome, para, arquivo, origem ("tela" | "env" | None), quando, por, nao_abre, env_tambem}."""
    dados = _ler(config)
    out = []
    for nome, d in CHAVES.items():
        item, nao_abre = dados.get(nome), False
        if item:
            try:
                _decifrar(config, nome, item["cifra"])
            except Exception:    # noqa: BLE001
                nao_abre = True
        env = bool(str(config.get(nome) or "").strip())
        origem = "tela" if item and not nao_abre else ("env" if env else None)
        # a chave de escolha (a gravação do Mapa de equipe) não é segredo: a tela diz como está agora
        agora = ""
        if d.get("escolha"):
            atual = str(valor(nome, config) or "").strip()
            agora = "ligada" if atual == "1" else "desligada"
        # a vaga da NVIDIA em descanso (barrada ou recusada): a tela diz até quando (nunca a chave)
        descanso = {}
        if d.get("grupo") == "ia":
            try:
                from ..comando import ia as IA
                k = str(valor(nome, config) or "").strip()
                descanso = IA.descansos(config).get(IA.impressao(k), {}) if k else {}
            except Exception:    # noqa: BLE001
                descanso = {}
        out.append({"id": nome, "nome": d["nome"], "para": d["para"], "arquivo": d["arquivo"], "dica": d.get("dica", ""),
                    "grupo": d.get("grupo", ""), "descanso": descanso.get("motivo", ""),
                    "descanso_ate": A.hora_br(datetime.fromtimestamp(descanso["ate"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
                    if descanso.get("ate") else "",
                    "escolha": d.get("escolha") or (), "agora": agora, "origem": origem,
                    "quando": A.hora_br(item.get("quando")) if item else "", "por": (item or {}).get("por", ""),
                    "nao_abre": nao_abre, "env_tambem": env and bool(item)})
    return out


def gravar(config, nome: str, texto: str, quem: str) -> str:
    """Confere e grava a chave colada; devolve o aviso. Recusada = nada mudou."""
    if nome not in CHAVES:
        raise Recusada("Chave desconhecida: nada foi gravado.")
    v = "".join(str(texto or "").split())             # a linha do arquivo, sem espaço nem quebra colados junto
    if not v:
        raise Recusada("Cole a chave antes de gravar.")
    if len(v) > TAMANHO_MAX:
        raise Recusada("O texto colado é grande demais para ser esta chave: nada foi gravado.")
    conferencia = CHAVES[nome]["conferir"](v)
    with _TRAVA:
        _CACHE.pop(str(_caminho(config)), None)
        dados = dict(_ler(config))                     # relida do disco, nunca a cópia de 30 s
        dados[nome] = {"cifra": _cifrar(config, nome, v), "quando": _agora().strftime("%Y-%m-%dT%H:%M:%SZ"),
                       "por": quem}
        _gravar_arquivo(config, dados)
    log.info("Chaves do Nexus: %s gravada pela tela por %s.", nome, quem)
    return f"{CHAVES[nome]['nome']}: gravada e já em uso ({conferencia})."


def apagar(config, nome: str, quem: str) -> str:
    if nome not in CHAVES:
        raise Recusada("Chave desconhecida: nada foi apagado.")
    with _TRAVA:
        _CACHE.pop(str(_caminho(config)), None)
        dados = dict(_ler(config))
        if nome not in dados:
            raise Recusada("Esta chave não está gravada pela tela: nada foi apagado.")
        dados.pop(nome)
        _gravar_arquivo(config, dados)
    log.info("Chaves do Nexus: %s apagada da tela por %s.", nome, quem)
    resto = "vale a do .env do servidor" if str(config.get(nome) or "").strip() else "o Nexus fica sem ela"
    return f"{CHAVES[nome]['nome']}: apagada da tela; {resto}."


# ── a tela ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _codigo() -> str:
    if not session.get(_CHAVE_CODIGO):
        session[_CHAVE_CODIGO] = secrets.token_urlsafe(24)
    return session[_CHAVE_CODIGO]


def _quem() -> str:
    u = session.get("usuario")
    e = str(u.get("email") or "").strip().lower() if isinstance(u, dict) else ""
    return e or A.SENHA_DE_ADMIN


# o endereço da página: a aba "Nexus" de Base → Chaves das fontes (14/10/2026, Levi: "bote essa informação na seção
# Chave das fontes!"); o /t/base/chaves-nexus de antes só recebe o formulário e leva para cá
ENDERECO = "/t/base/chaves-fontes?aba=nexus"
ENDERECO_IA = "/t/base/chaves-fontes?aba=ia"


def _pagina(erro: str | None = None, status: int = 200, abas=None, grupo: str = "", aberta: str = ""):
    """A aba "Nexus" (as chaves sem grupo) ou a aba "IA" (`grupo="ia"`: as 3 vagas da NVIDIA). `aberta`: a linha da chave
    recusada, que volta aberta com o erro dentro dela (a tela em lista, 15/12/2026)."""
    from ..torres.base import TORRE
    from ..torres.moldura import abas_da_tela
    from ..performance import porta
    if abas is None:
        t = next(x for x in porta.da_torre("base") if x.tela == "chaves-fontes")
        abas = abas_da_tela(t, "Fontes da Performance", [("nexus", "Nexus", None), ("ia", "IA", None),
                                                          ("mapa-base", "Mapa base", None)], grupo or "nexus")
    lista = [c for c in estado(current_app.config) if (c.get("grupo") or "") == grupo]
    resp = current_app.make_response((render_template(
        "acessos/chaves.html", torre=TORRE, tela=TORRE.tela("chaves-fontes"), abas=abas, chaves=lista, grupo=grupo,
        sem_pasta=_caminho(current_app.config) is None, codigo=_codigo(), erro=erro, aberta=aberta,
        acao="/t/base/chaves-nexus",
        aviso=session.pop(_CHAVE_AVISO, None)), status))
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _sem_permissao():
    from .telas_acessos import _meu_email
    return render_template("cadastro/sem_permissao.html", titulo="Chaves das fontes", eyebrow="Base · Chaves das fontes",
                           area="As chaves", email=_meu_email()), 403


def aba_nexus(abas):
    """A aba "Nexus" de Base → Chaves das fontes (`registrar_molduras(..., abas=...)`): só administrador."""
    if not session.get("admin"):
        return _sem_permissao()
    return _pagina(abas=abas)


def aba_ia(abas):
    """A aba "IA" de Base → Chaves das fontes (14/11/2026, Levi: "Cria um campo no nexus chamado de IA QUE VAI TER A CHAVE
    DA NVIDIA"): as 3 vagas da NVIDIA. Só administrador."""
    if not session.get("admin"):
        return _sem_permissao()
    return _pagina(abas=abas, grupo="ia")


def _post():
    from .telas_acessos import _de_outro_site
    if _de_outro_site():
        return _pagina(erro="Pedido de outro site: nada foi gravado.", status=403)
    certo, enviado = session.get(_CHAVE_CODIGO) or "", request.form.get("codigo") or ""
    if not certo or not hmac.compare_digest(enviado.encode(), certo.encode()):
        return _pagina(erro="O formulário venceu (a sessão mudou desde que a tela abriu): abra a tela de novo. Nada foi "
                            "gravado.", status=403)
    nome, acao = request.form.get("chave") or "", request.form.get("acao")
    try:
        if acao == "gravar":
            aviso = gravar(current_app.config, nome, request.form.get("valor"), _quem())
        elif acao == "apagar":
            aviso = apagar(current_app.config, nome, _quem())
        else:
            raise Recusada("Ação desconhecida: nada mudou.")
    except Recusada as ex:
        return _pagina(erro=str(ex), status=400, grupo=(CHAVES.get(nome) or {}).get("grupo", ""),
                       aberta=nome if nome in CHAVES else "")
    session[_CHAVE_AVISO] = aviso
    from ..prefixo import na_raiz
    return redirect(na_raiz(ENDERECO_IA if (CHAVES.get(nome) or {}).get("grupo") == "ia" else ENDERECO), code=303)


def registrar_chaves(bp) -> None:
    """O formulário das chaves (`/t/base/chaves-nexus`, só POST de administrador). A página é a aba "Nexus" das Chaves das
    fontes (`aba_nexus`); o GET daqui leva para lá (o endereço da 1ª versão, 14/10/2026, não vira 404)."""
    @bp.route("/chaves-nexus", methods=["GET", "POST"])
    def chaves_nexus():
        if not session.get("admin"):
            return _sem_permissao()
        if request.method == "POST":
            return _post()
        from ..prefixo import na_raiz
        return redirect(na_raiz(ENDERECO))
