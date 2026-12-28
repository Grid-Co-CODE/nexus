"""Portão de login do Nexus.

Desde 06/10/2026 a pessoa entra com o login do Fracttal (Levi: "Ao invés de uma senha difícil, no início faça a pessoa
logar com fractall"; `fracttal.py`). A senha de admin ficou como reserva ("Entrar com a senha de administrador"): é
ela que abre o Cadastro (admin), além de quem estiver em NEXUS_ADMINS ou na lista da tela Base → Acessos (11/10/2026,
`acessos.py`; a sessão do Fracttal acompanha a lista a cada pedido, `_admin_em_dia`). As torres só enxergam a sessão:
`logado`, `admin`, `usuario` {email, nome, perfil} e, para quem tem papel no campo, `supervisor_padrao` (o filtro que já
vem marcado no Campo · App e quem pode aprovar OS; o papel da estrutura de O&M de 10/2026).

A sessão que nasceu do login do Fracttal vale enquanto a do Fracttal valer (Levi, 09/10/2026: "quando deslogar do
Fracttal deslogue do Nexus, tem que pedir para logar de novo"). O portão encerra as duas juntas (`encerrar`) quando:
- a pessoa sai pelo OS Creator (o "sair" dele, "Sair do Fracttal nesta área": sair, de qualquer lugar, sai de tudo);
- o token do Fracttal vence (`fracttal_exp`, o `exp` do JWT guardado no login);
- num pedido de /os (o único caminho que recebe o cookie do OS Creator), o JWT sumiu ou venceu.
A ponte do OS Creator (`torres/oscreator/ponte.py`) encerra quando o Fracttal recusa o token no meio de um pedido, e a
página confere a cada 5 minutos (`/os/_nexus/sessao`) se ele não foi derrubado por fora. A senha de administrador não
depende do Fracttal: só o "sair" a encerra.

Desde 14/10/2026 a porta pode ser a conta Microsoft da Grid Co. (Levi, 13/10: "Conseguimos fazer o login do Nexus ser
via microsoft só aceitando quem é da grid?"; `microsoft.py`). Desligada sem as quatro variáveis NEXUS_MS_*. Ligada, o
Fracttal sai da porta (o POST dele é recusado) e fica só no OS Creator, que o pede na primeira vez; a sessão que nasceu
da Microsoft (`via` = "microsoft") não cai com a do Fracttal, dura 12 h a partir do login (`ms_ate`) e passa pelo
mesmo portão de setor e de administrador. O "sair", de qualquer lugar, segue saindo de tudo.
"""
import hmac
import logging
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlsplit

from flask import (Blueprint, current_app, g, jsonify, make_response, redirect, render_template, request, session,
                   url_for)
from itsdangerous import URLSafeTimedSerializer

from . import acessos, clientes, fracttal, microsoft
from . import setor_telas
from ..prefixo import na_raiz, raiz

bp = Blueprint("auth", __name__)
log = logging.getLogger(__name__)

# a foto do extintor que o App envia (Segurança · HSEQ, 09/10/2026), o texto da informação adicional da conferência
# (26/10/2026), a marca de motivo do técnico pelo App (PCM, 16/10/2026) e as fotos do inventário do almoxarifado (a da
# peça achada e as do fabricante, do modelo e do número de série; PCM, 30/10/2026) não têm sessão: cada rota confere a
# assinatura HMAC antes de gravar qualquer coisa (`nexus/hseq/fotos.receber`, `nexus/hseq/info_extintor.receber`,
# `nexus/pcm/motivos_app.conferir`, `nexus/pcm/inventario/fotos_app.receber`); só elas passam sem login, e só por POST.
# O Mapa de equipe (08/11/2026, `nexus/torres/campo/equipe_tela.py`): o registro do aparelho vale o ID token da Microsoft
# conferido pela assinatura; as posições e a revogação, a chave do aparelho.
# O evento do App de Campo para os e-mails do Nexus (25/11/2026, `nexus/emails/evento_app.py`): vale a assinatura do
# App, como a marca do técnico.
# O SSO da zeladoria (12/11/2026, `nexus/sso/api.py`): o site dele fica fora do Nexus e fala com a API pelo passe da
# Gestão (tirado do login do Nexus no `sso.voltar`, que não é público) ou, sem passe, como o fornecedor, que só envia
# (a regra do anônimo do RLS do Supabase, com limite por IP); os arquivos abrem só com o link assinado. As rotas dos
# terceiros moram na lista do próprio SSO desde 21/12/2026 (`nexus/sso/publicas.py`; Levi: quem programa a Zeladoria
# mexe no acesso dos terceiros, nunca no do Nexus): daqui, só se aceita dela rota `sso.*` fora da Gestão.
_GESTAO_DO_SSO = frozenset({"sso.voltar", "sso.admin"})


def _publicas_do_sso(pedidas) -> set:
    """O que a lista do SSO pode abrir sem login: só rota do SSO, e nunca as da Gestão, que nascem do login do Nexus.
    Nome de outra área fica fechado (e o `tests/test_sso_publicas.py` reprova), nunca derruba o servidor ao subir."""
    return {r for r in pedidas if str(r).startswith("sso.") and len(str(r)) > 4 and r not in _GESTAO_DO_SSO}


def _rotas_dos_terceiros() -> set:
    from ..sso.publicas import ROTAS
    return _publicas_do_sso(ROTAS)


ROTAS_PUBLICAS = {"auth.entrar", "casca.saude", "static", "torre_hseq.extintores_foto_receber",
                  "torre_hseq.extintores_info_receber", "torre_pcm.motivo_do_app", "torre_pcm.inventario_foto_receber",
                  # o aplicativo "Nexus PCM" (Gerar no PC, 27/11/2026): a chave do computador ligado protege cada uma
                  "torre_pcm.pc_ola", "torre_pcm.pc_rodada", "torre_pcm.pc_pacote", "torre_pcm.pc_credencial",
                  "torre_pcm.pc_andamento", "torre_pcm.pc_entregar",
                  "torre_zeladoria.cronograma_api", "torre_campo.equipe_aparelho", "torre_campo.equipe_posicoes",
                  "torre_campo.equipe_revogar", "torre_base.emails_evento_app",
                  # a Performance no App de Campo (11/12/2026): o ID token da Microsoft conferido, como no registro do aparelho
                  "torre_campo.perf_usinas", "torre_campo.perf_usina", "torre_campo.perf_conferir",
                  } | _rotas_dos_terceiros()

# Limite de tentativas do Entrar (auditoria A2 da porta única e revisão adversarial, 10/10/2026). Até a A2 era por IP: 5
# erros de QUALQUER pessoa no mesmo IP trancavam o Entrar de todos por 15 min, inclusive a senha de administrador, e até o
# 429 do Fracttal contava como erro. Na segunda-feira em que o Nexus vira a porta principal todos entram de novo (o
# cookie é novo), muitos atrás do mesmo IP público do escritório: um colega errando a senha cinco vezes deixava a sala
# inteira de fora. A A2 passou a contar por e-mail, e a revisão adversarial achou o avesso: só por e-mail, e com a tranca
# ANTES de o Fracttal conferir a senha, quem soubesse o e-mail de um supervisor (nome.sobrenome é previsível) mandava 5
# senhas erradas de qualquer rede e o dono ficava 15 min de fora mesmo com a senha certa; repetindo, o dia todo. Agora:
# - por E-MAIL E REDE: 5 senhas erradas do mesmo e-mail a partir do mesmo IP em 15 min trancam só esse par, e a 6ª nem
#   vai ao Fracttal (que tem o próprio bloqueio da conta, de ~30 min, e cada tentativa a mais o prolonga). O dono, de
#   outra rede, entra;
# - por E-MAIL, um TETO de 20 em 15 min, de qualquer rede, contra as tentativas espalhadas por várias máquinas;
# - o NAVEGADOR CONHECIDO (o cookie assinado `nexus_dispositivo`, gravado em todo login certo pelo Fracttal, com um
#   resumo do e-mail feito com a chave do Nexus) não é barrado pelas duas travas do e-mail: tem um contador só dele (5).
#   O atacante não tem esse cookie para o e-mail de outro, e o dono que já entrou naquele navegador não fica de fora
#   (é o "device cookie" da OWASP). O Sair não o apaga: ele não abre sessão, só diz que ali já se entrou com a senha;
# - por IP, um TETO alto (50 em 15 min) contra força bruta de muitos e-mails a partir de uma máquina, para todos, com
#   cookie ou sem; o IP é o do visitante, que o waitress lê do X-Forwarded-For do proxy confiável (`servir.py`);
# - a senha de administrador tem o PRÓPRIO contador (por IP): os colegas errando o Fracttal não a trancam, e quem a erra
#   não tranca o Fracttal de ninguém;
# - recusa em que a senha NÃO foi conferida (429/limite do Fracttal, rede fora: `fracttal.FracttalOcupado`; a sessão que
#   não veio: `fracttal.SessaoNaoVeio`) não conta, e o motivo vai para a tela e para o journal.
# Em memória: zera no restart. Fica em app.extensions, não em variável global, para cada app (e cada teste) ter a sua.
MAX_ERROS_POR_EMAIL = 5          # por e-mail E rede (e por navegador conhecido)
TETO_POR_EMAIL = 20              # por e-mail, de qualquer rede
MAX_ERROS_ADMIN = 5
# a senha de administrador, somando TODAS as redes (achado da auditoria de 08/11/2026): o Nexus está em endereço público,
# e quem tem muitos endereços tentava 5 senhas por endereço sem limite total. Passou disto, a reserva fecha por 15 min
# para todos; o Fracttal e a Microsoft seguem como portas.
TETO_ADMIN_GLOBAL = 30
TETO_POR_IP = 50
JANELA_S = 15 * 60
# o navegador conhecido: 90 dias desde o último login certo nele; até 8 contas por navegador (o PC da sala do NOC)
COOKIE_DISPOSITIVO = "nexus_dispositivo"
DISPOSITIVO_S = 90 * 24 * 3600
_DISPOSITIVO_MAX_CONTAS = 8
# O "Continuar como" (14/11/2026, Levi, depois de ver o do App de Campo, a v350: "quando o cara já conectou no Microsoft,
# para ele não precisar ficar logando de novo no Microsoft, só tem um botão lá de continuar como pessoa tal [...] Porque
# às vezes desconecta sozinho"). Desde 14/10 toda entrada pela Microsoft pede a senha (`microsoft.endereco_de_entrada`:
# no PC da sala do NOC, B entraria como A), e a sessão do Nexus vence 12 h depois da entrada: todo dia a senha de novo.
# Escolha do Levi, entre três (sem senha em qualquer PC, como o App; sem senha só no PC marcado; um botão que ainda pede
# a senha): "Sem senha no PC marcado". Na entrada pela Microsoft a pessoa marca "Este computador é só meu"; com a marca,
# o cookie assinado `nexus_lembrar` guarda o e-mail e o nome dela por 30 dias (desde a última entrada nele), e o Entrar
# mostra "Continuar como Fulano", que vai à Microsoft sem tela (`prompt=none` + `login_hint`): a sessão da Microsoft
# viva no navegador e a conta ativa no diretório bastam (quem saiu da empresa não volta: a Microsoft recusa). O cookie
# só diz QUEM mostrar no botão; quem entra é quem a Microsoft devolver, conferido como sempre (`microsoft.conferir`) e
# igual ao e-mail do botão. A entrada completa sem a marca desmarca (o PC passa a ser de quem entrou por último, sem
# marcar); o Sair também (o do Nexus e o do OS Creator); a sessão que vence, não (é para isso que ele existe).
COOKIE_LEMBRAR = "nexus_lembrar"
LEMBRAR_S = 30 * 24 * 3600
TEXTO_OUTRA_CONTA = ("A Microsoft devolveu outra conta, não a do botão Continuar. Entre com a sua conta (a marca deste "
                     "computador foi desfeita).")
# o e-mail é texto livre de quem tenta: acima disto, as chaves vencidas saem da memória
_MAX_CHAVES = 5000
# o waitress atende em 8 threads: duas tentativas ao mesmo tempo não podem limpar a mesma fila nem podar o dicionário
# enquanto o outro o percorre
_TRAVA_DOS_ERROS = threading.Lock()

TEXTO_EMAIL_TRANCADO = ("Muitas tentativas erradas com este e-mail a partir desta rede. Aguarde 15 minutos e tente de "
                        "novo.")
TEXTO_EMAIL_TETO = ("Muitas tentativas erradas com este e-mail, vindas de várias redes. Aguarde 15 minutos e tente de "
                    "novo. Se não foram suas, avise a T.I.")
TEXTO_DISPOSITIVO_TRANCADO = ("Muitas tentativas erradas com este e-mail neste navegador. Aguarde 15 minutos e tente de "
                              "novo.")
TEXTO_IP_TRANCADO = "Muitas tentativas erradas a partir desta rede. Aguarde 15 minutos."
TEXTO_ADMIN_TRANCADO = "Muitas tentativas erradas com a senha de administrador. Aguarde 15 minutos."
TEXTO_NAO_CONFERIDA = "A senha não chegou a ser conferida, e esta tentativa não conta como erro."

# Por que a pessoa voltou ao login (o aviso no alto da tela de entrada). Só estes textos aparecem: o motivo que chega
# pelo endereço é uma CHAVE daqui, nunca texto livre.
MOTIVOS = {
    "saiu": "Você saiu do Fracttal, e o Nexus saiu junto. Entre de novo para continuar.",
    "caiu": "A sua sessão do Fracttal terminou, e o Nexus saiu junto. Entre de novo para continuar.",
    "venceu": "A sua sessão do Fracttal venceu (ela dura cerca de 12 horas), e o Nexus saiu junto. Entre de novo para "
              "continuar.",
    # a sessão que nasceu da Microsoft (14/10/2026): 12 h a partir do login, como a do Fracttal
    "expirou": "A sua sessão do Nexus venceu (ela dura 12 horas a partir do login). Entre de novo para continuar.",
    # a Microsoft ligou com a pessoa dentro pelo Fracttal (14/10/2026): a porta só aceita quem é da Grid
    "porta_microsoft": "O Nexus agora entra com a conta Microsoft da Grid Co. Entre de novo, com ela, para continuar.",
    # o cliente (07/11/2026): as 12 h do login passaram, ou a Grid removeu o acesso
    "cliente_fim": "O seu acesso terminou (ele dura 12 horas a partir do login). Entre de novo para continuar.",
}
TEXTO_CLIENTE_ERRADO = "E-mail ou senha incorretos."
TEXTO_CLIENTE_TRANCADO = "Muitas tentativas erradas com este e-mail. Aguarde 15 minutos e tente de novo."
# A sessão que nasceu da Microsoft dura 12 h a partir do LOGIN (não do último clique): é o prazo que a do Fracttal já
# tinha, e é o que tira do Nexus, em até 12 h, quem saiu da empresa (a conta desligada no Entra não entra de novo)
SESSAO_MS_S = 12 * 3600
TEXTO_FRACTTAL_FORA = ("O Nexus agora entra com a conta Microsoft da Grid Co. O login do Fracttal fica para o OS "
                       "Creator, que o pede quando você o abrir.")
# Pedidos de DADOS de /os quando o navegador não diz o destino (Sec-Fetch-Dest): a resposta vira 401 em JSON, não a
# página de login
_DADOS_DO_OS = ("/os/api/", "/os/_nexus/quem", "/os/_nexus/sessao")


def _erros() -> dict[tuple, deque]:
    return current_app.extensions["nexus_erros_login"]


def _ip() -> str:
    return request.remote_addr or "?"


def _email_normal(email: str) -> str:
    """O e-mail como o Fracttal o trata (sem espaço nas pontas, sem diferença de maiúscula): "A@x" e " a@x" são a mesma
    conta e contam juntos."""
    return email.strip().lower()[:254]


def _serializador_do_dispositivo():
    return URLSafeTimedSerializer(current_app.secret_key, salt="nexus-dispositivo")


def _resumo_do_email(email: str) -> str:
    """O e-mail no cookie do navegador conhecido: um HMAC com a chave do Nexus, e não o e-mail (o cookie é assinado, não
    cifrado: quem o lê não descobre quem entrou naquele PC)."""
    chave = str(current_app.secret_key or "").encode()
    return hmac.new(chave, b"dispositivo:" + email.encode(), "sha256").hexdigest()[:24]


def _dispositivo() -> dict | None:
    """O cookie do navegador conhecido deste pedido, conferido (assinatura e prazo), ou None."""
    bruto = request.cookies.get(COOKIE_DISPOSITIVO)
    if not bruto:
        return None
    try:
        dado = _serializador_do_dispositivo().loads(bruto, max_age=DISPOSITIVO_S)
    except Exception:            # noqa: BLE001 — assinatura errada, vencido ou lixo: navegador desconhecido
        return None
    if not isinstance(dado, dict) or not isinstance(dado.get("d"), str) or not isinstance(dado.get("e"), list):
        return None
    return dado


def _dispositivo_conhecido(email_n: str) -> str | None:
    """O id deste navegador quando já se entrou nele com este e-mail pelo Fracttal; senão, None."""
    dado = _dispositivo()
    return dado["d"] if dado and _resumo_do_email(email_n) in dado["e"] else None


def _gravar_dispositivo(resp, email_n: str):
    """No login certo: este navegador passa a ser conhecido para este e-mail (o mais recente na frente), por 90 dias."""
    dado = _dispositivo() or {}
    resumo = _resumo_do_email(email_n)
    contas = [resumo] + [r for r in dado.get("e", []) if r != resumo]
    valor = _serializador_do_dispositivo().dumps({"d": dado.get("d") or secrets.token_urlsafe(12),
                                                  "e": contas[:_DISPOSITIVO_MAX_CONTAS]})
    resp.set_cookie(COOKIE_DISPOSITIVO, valor, max_age=DISPOSITIVO_S, path=raiz() or "/", httponly=True,
                    samesite="Lax", secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
    return resp


def _serializador_do_lembrar():
    return URLSafeTimedSerializer(current_app.secret_key, salt="nexus-lembrar")


def lembrado() -> dict | None:
    """Quem marcou este computador como dele ({"email", "nome", "curto"}), pelo cookie `nexus_lembrar` conferido
    (assinatura, prazo e e-mail da Grid), ou None. Com a Microsoft desligada, ninguém (o botão não teria para onde ir)."""
    cfg = current_app.config
    bruto = request.cookies.get(COOKIE_LEMBRAR)
    if not bruto or not microsoft.ligado(cfg):
        return None
    try:
        dado = _serializador_do_lembrar().loads(bruto, max_age=LEMBRAR_S)
    except Exception:            # noqa: BLE001 — assinatura errada, vencido ou lixo: ninguém
        return None
    email = microsoft.email_da_grid(cfg, (dado or {}).get("email") if isinstance(dado, dict) else "")
    if not email:
        return None
    nome = " ".join(str(dado.get("nome") or "").split())[:120] or email.split("@")[0]
    partes = nome.split()
    # o botão com o primeiro e o último nome, como o do App ("Continuar como Levi Maia"); o e-mail inteiro vai embaixo
    return {"email": email, "nome": nome, "curto": f"{partes[0]} {partes[-1]}" if len(partes) > 1 else nome}


def _lembrar(resp, conta: dict):
    resp.set_cookie(COOKIE_LEMBRAR, _serializador_do_lembrar().dumps({"email": conta["email"], "nome": conta["nome"]}),
                    max_age=LEMBRAR_S, path=raiz() or "/", httponly=True, samesite="Lax",
                    secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
    return resp


def _esquecer(resp):
    """Desmarca o computador (o Sair, a entrada sem a marca, a conta trocada). Só quando o pedido trouxe o cookie."""
    if COOKIE_LEMBRAR in request.cookies:
        resp.delete_cookie(COOKIE_LEMBRAR, path=raiz() or "/", httponly=True, samesite="Lax",
                           secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
    return resp


def _erros_na_janela(chave: tuple) -> int:
    """Quantos erros desta chave caem na janela de 15 min. Só lê: conferir um e-mail novo não o põe na memória."""
    with _TRAVA_DOS_ERROS:
        fila = _erros().get(chave)
        if not fila:
            return 0
        agora = time.monotonic()
        while fila and agora - fila[0] > JANELA_S:
            fila.popleft()
        return len(fila)


def _contar_erro(*chaves: tuple) -> None:
    with _TRAVA_DOS_ERROS:
        erros = _erros()
        agora = time.monotonic()
        for chave in chaves:
            erros[chave].append(agora)
        if len(erros) > _MAX_CHAVES:
            for chave in [c for c, fila in list(erros.items()) if not fila or agora - fila[-1] > JANELA_S]:
                erros.pop(chave, None)


def _zerar_erros(chave: tuple) -> None:
    with _TRAVA_DOS_ERROS:
        _erros().pop(chave, None)


# Caractere de controle (0x00-0x20, 0x7f) ou barra invertida em QUALQUER posição do `next` (revisão adversarial de
# 10/10/2026). Só se recusava `//` e `/\` no começo, e um next `/` + TAB + `/outro.site/x` passava: o Werkzeug monta o
# Location pelo `urlsplit` do Python, que tira TAB, LF e CR (a regra de URL dos navegadores, que também os tiram), e o
# cabeçalho saía `//outro.site/x`. Na RAIZ (o Nexus como porta principal), a pessoa digitava a senha do Fracttal no
# endereço da empresa e caía num site de fora; debaixo do /nexus o prefixo na frente escondia o problema. LF e CR davam
# 500. É a mesma régua do `nexus_sair` (`performance/porta.py`) e do `_entrar_pelo_nexus_href` da plataforma. Um `%09`
# ainda codificado no caminho é texto comum (o navegador não o decodifica), e o `?p=` da moldura vem assim.
_NEXT_PROIBIDO = re.compile(r"[\x00-\x20\x7f\\]")


def next_seguro(valor: str | None) -> str:
    """Só aceita caminho do próprio site: começa com uma barra só, sem caractere de controle nem barra invertida em
    lugar nenhum, e sem esquema nem servidor. Qualquer outro volta ao Início."""
    if not valor or not valor.startswith("/") or valor.startswith("//") or _NEXT_PROIBIDO.search(valor):
        return "/"
    partes = urlsplit(valor)
    if partes.scheme or partes.netloc:
        return "/"
    return valor


def destino_seguro(valor: str | None) -> str:
    """O `next_seguro` como o navegador o pede: debaixo do prefixo, `/t/x` vira `/nexus/t/x` (e o que já vem com ele,
    como o `next` que a camada da T.I. reescreve, fica como está). Para todo redirecionamento a um `next`/`voltar`."""
    return na_raiz(next_seguro(valor))


def os_cookie_path() -> str:
    """O caminho do cookie do OS Creator embutido (`os_sessao`): o /os do Nexus, debaixo do prefixo em que ele roda.
    Com `/os` fixo, debaixo de `/nexus` ele não ia ao `/nexus/os/...` e ia ao `/os/` da PLATAFORMA (spec 5.1)."""
    return raiz() + "/os"


def admins_do_servidor() -> set[str]:
    """Os administradores fixos: a NEXUS_ADMINS do .env do servidor. Só a T.I. muda, e a tela não os tira."""
    return {e.strip().lower() for e in str(current_app.config.get("NEXUS_ADMINS") or "").split(",") if e.strip()}


def _admins() -> set[str]:
    """Quem é administrador agora: os do servidor e os dados pela tela Base → Acessos (11/10/2026; `acessos.py`)."""
    return admins_do_servidor() | acessos.admins_da_tela(current_app.config)


def _admin_em_dia() -> None:
    """Para a sessão de uma pessoa (Fracttal ou Microsoft): o `admin` da sessão segue a lista de AGORA, a cada pedido.

    O `admin` é gravado no login, e a sessão vale até 12 h: sem isto, quem perdesse o acesso na tela Base → Acessos
    seguiria administrador até sair, e quem ganhasse precisaria sair e entrar. A lista é relida só quando o arquivo
    muda (um stat por pedido). Arquivo que não abre FECHA (só os do servidor valem). A senha de administrador não tem
    e-mail nem passa por aqui: vale sempre, até o Sair."""
    u = session.get("usuario")
    email = str(u.get("email") or "").strip().lower() if isinstance(u, dict) else ""
    if not email:
        return
    agora = email in _admins()
    if bool(session.get("admin")) != agora:
        session["admin"] = agora


def com_pessoa() -> bool:
    """A sessão é de uma pessoa (Fracttal ou Microsoft)? A senha de administrador não põe `usuario`."""
    return bool(session.get("logado") and session.get("usuario"))


def via_fracttal() -> bool:
    """A sessão do Nexus nasceu do login do Fracttal? É a que acaba junto com a dele. A sessão de antes da Microsoft
    (14/10/2026) não tem `via` e era do Fracttal."""
    return com_pessoa() and session.get("via", "fracttal") == "fracttal"


def via_microsoft() -> bool:
    """A sessão do Nexus nasceu da conta Microsoft da Grid (`microsoft.py`)? Ela não cai com a do Fracttal."""
    return com_pessoa() and session.get("via") == "microsoft"


def prazo_da_sessao() -> float:
    """Quando a sessão de quem entrou acaba (epoch, s): o `exp` do token do Fracttal ou as 12 h do login pela Microsoft.
    0 = sem prazo conhecido (a senha de administrador e a sessão de antes do `fracttal_exp`)."""
    if not session.get("usuario"):
        return 0.0
    try:
        return float(session.get("ms_ate" if session.get("via") == "microsoft" else "fracttal_exp") or 0)
    except (TypeError, ValueError):
        return 0.0


def quer_pagina() -> bool:
    """O pedido é uma página (a janela ou uma moldura navegando) ou dados (fetch)? Pelo Sec-Fetch-Dest que o navegador
    manda; sem ele, só os caminhos de dados do OS Creator contam como dados."""
    destino = request.headers.get("Sec-Fetch-Dest")
    if destino:
        return destino in ("document", "iframe", "frame", "embed", "object")
    return not (request.is_json or request.path.startswith(_DADOS_DO_OS) or request.path.endswith("/assinatura-tecnico"))


def _destino_do_pedido() -> str:
    """Para onde voltar depois do login: a página pedida; num POST (a decisão da PT), a tela de onde ele saiu."""
    if request.method == "GET":
        return request.full_path.rstrip("?")
    volta = request.form.get("volta") or ""
    if next_seguro(volta) != "/":
        return volta
    ref = urlsplit(request.referrer or "")
    return ref.path + (f"?{ref.query}" if ref.query else "") if ref.netloc == request.host and ref.path else "/"


def encerrar(motivo: str | None = None, destino: str | None = None, json: bool | None = None):
    """Encerra a sessão do Nexus e a do OS Creator juntas e manda ao login dizendo por quê (MOTIVOS). O motivo também
    fica na sessão (sem login), para chegar à tela de entrada mesmo quando quem leva até ela é o portão. Pedido de dados
    recebe 401 em JSON, com o "login": true que as telas do OS Creator já entendem e o endereço do login; a página que
    fez o pedido é quem diz para onde voltar."""
    if json is None:
        json = not quer_pagina()
    session.clear()
    if motivo:
        session["motivo_entrar"] = motivo
    q = {}
    if destino and not json and next_seguro(destino) != "/":
        # o `next` como o navegador o vê (com o prefixo), como o do portão; o Entrar aceita com ou sem ele
        q["next"] = destino_seguro(destino)
    if motivo:
        q["motivo"] = motivo
    url = url_for("auth.entrar", **q)
    if json:
        resp = jsonify({"ok": False, "login": True, "sessao_encerrada": True, "entrar": url,
                        "erro": MOTIVOS.get(motivo, "A sua sessão terminou. Entre de novo para continuar.")})
        resp.status_code = 401
    else:
        resp = redirect(url)
    # o OS Creator sai junto: o cookie dele mora no /os do Nexus, debaixo do prefixo (porta única, spec 5.1); com "/os"
    # fixo, debaixo de /nexus o delete não casava com o cookie e a sessão do OS Creator ficava
    resp.delete_cookie("os_sessao", path=os_cookie_path())
    # e o nexus_sessao velho de Path=/ (entre publicar o código e pôr a NEXUS_PREFIXO), como no Sair
    return _sem_a_sessao_velha_da_raiz(resp)


def _fim_do_fracttal() -> tuple[str | None, object]:
    """Para a sessão que nasceu do login do Fracttal: (motivo de ela ter acabado, None) ou (None, resposta) quando o
    pedido tem outro destino, ou (None, None) quando ela vale e o pedido segue."""
    exp = session.get("fracttal_exp")
    if exp and time.time() >= float(exp):
        return "venceu", None
    caminho = request.path
    if not caminho.startswith("/os/") or caminho.startswith(("/os/static/", "/os/assets/")):
        return None, None
    # só os pedidos de /os trazem o cookie do OS Creator, onde mora o JWT do Fracttal
    try:
        from ..torres.oscreator import ponte
        jwt = str(ponte.sessao_do_os(current_app._get_current_object()).get("jwt") or "")
    except Exception:            # noqa: BLE001 — clone que não sobe: a ponte mostra o aviso dela; a sessão não cai por isso
        return None, None
    if not jwt:
        return "caiu", None
    exp = fracttal.exp_do_jwt(jwt)
    if exp and time.time() >= exp:
        return "venceu", None
    if caminho == "/os/login" and request.method == "GET":
        # o login do OS Creator é o do Nexus, e a pessoa já entrou nos dois: segue para onde ia (o "entre com o seu login
        # do Fracttal" das telas leva para cá com a volta no next)
        # (o `next` do clone vem sem o prefixo; o redirecionamento sai com ele, como o navegador pede)
        return None, redirect(destino_seguro(request.args.get("next")) if request.args.get("next") else na_raiz("/os/"))
    return None, None


def _fim_da_microsoft() -> str | None:
    """Para a sessão que nasceu da Microsoft: "expirou" passadas as 12 h do login; senão None. Sem um `ms_ate` que se
    leia, acaba também (a sessão é assinada; isto só não deixa um formato estranho valer para sempre)."""
    try:
        ate = float(session.get("ms_ate") or 0)
    except (TypeError, ValueError):
        ate = 0.0
    return "expirou" if time.time() >= ate else None


def _supervisor_padrao(email: str, nome: str) -> dict:
    """O papel de quem entrou na estrutura de O&M de 10/2026 (Levi, 06/10: "Quando um supervisor logar, o filtro
    supervisor já fica para a pessoa automaticamente"): {"pessoa_id", "nome", "papel" (supervisor_campo, coordenador ou
    gestor), "regioes" ou "gestor"}. O Supervisor de Campo entra filtrado na região dele, o Gestor de contrato nas usinas
    dele e o Coordenador vê tudo (`nexus/campo/visao.py`, `papel_da_pessoa`). Falha aqui não impede a entrada."""
    try:
        from ..campo import visao
        return visao.papel_no_campo(email, nome)
    except Exception:       # noqa: BLE001 — sem cadastro ou banco fora: entra sem o filtro
        return {}


def _texto_nao_conferida(e: "fracttal.FracttalOcupado") -> str:
    """A tela quando a senha não chegou a ser conferida: o motivo curto, para a pessoa (e quem ela chamar) saber se é o
    limite do Fracttal, que passa sozinho, ou a saída do servidor, que não passa (revisão adversarial de 10/10/2026)."""
    if e.limite:
        return f"Fracttal ocupado ({e.motivo}), tente em instantes. {TEXTO_NAO_CONFERIDA}"
    return f"Sem resposta do Fracttal: {e.motivo}. {TEXTO_NAO_CONFERIDA} Tente em instantes; se continuar, avise a T.I."


def _entrar_fracttal(destino):
    email = (request.form.get("email") or "").strip()
    senha = request.form.get("senha") or ""
    if not email or not senha:
        # nada foi ao Fracttal: não é uma senha tentada, não conta
        return _tela_entrar(erro="Informe o e-mail e a senha do Fracttal.", email=email, destino=destino), 400
    email_n, ip = _email_normal(email), _ip()
    disp = _dispositivo_conhecido(email_n)
    if disp:
        # o navegador em que a pessoa já entrou: as travas do e-mail não valem para ele, só o contador dele
        travas = [(("disp", disp, email_n), MAX_ERROS_POR_EMAIL, TEXTO_DISPOSITIVO_TRANCADO)]
    else:
        travas = [(("email_ip", email_n, ip), MAX_ERROS_POR_EMAIL, TEXTO_EMAIL_TRANCADO),
                  (("email", email_n), TETO_POR_EMAIL, TEXTO_EMAIL_TETO)]
    for chave, limite, texto in travas:
        if _erros_na_janela(chave) >= limite:
            return _tela_entrar(erro=texto, email=email, destino=destino), 429
    try:
        conta = fracttal.entrar(current_app._get_current_object(), email, senha)
    except fracttal.FracttalOcupado as e:
        # o Fracttal não conferiu a senha (429 do limite da empresa, rede, DNS, certificado): não conta. O erro de verdade
        # vai para o journal (classe e mensagem, sem e-mail nem senha): antes ele era descartado e a tela só dizia
        # "ocupado", e uma saída do servidor para o Fracttal quebrada passaria o dia como "tente em instantes"
        log.warning("Entrar: o Fracttal não conferiu a senha (%s). Erro: %s", e.motivo, e.detalhe)
        return _tela_entrar(erro=_texto_nao_conferida(e), email=email, destino=destino), 503
    except fracttal.SessaoNaoVeio as e:
        # a senha passou e a sessão do clone não veio: defeito do Nexus (a costura com o clone), não de quem digitou
        log.error("Entrar: o Fracttal aceitou a senha e a sessão não chegou ao Nexus. %s", e.detalhe)
        return _tela_entrar(erro=f"{e} {TEXTO_NAO_CONFERIDA} Tente de novo; se continuar, avise a T.I. (o erro ficou "
                                 "registrado no servidor).", email=email, destino=destino), 500
    except fracttal.LoginRecusado as e:
        _contar_erro(*[chave for chave, _, _ in travas], ("ip", ip))
        return _tela_entrar(erro=str(e), email=email, destino=destino), 401
    # acertou: os contadores DESTE e-mail zeram; o do IP fica (um login certo no meio não apaga a força bruta de outro)
    for chave in (("email_ip", email_n, ip), ("email", email_n)) + ((("disp", disp, email_n),) if disp else ()):
        _zerar_erros(chave)
    session.clear()
    session.permanent = True
    session["logado"] = True
    session["usuario"] = {k: conta[k] for k in ("email", "nome", "perfil")}
    session["admin"] = conta["email"] in _admins()
    if conta.get("exp"):
        session["fracttal_exp"] = conta["exp"]       # o Nexus vale enquanto o token do Fracttal valer
    sup = _supervisor_padrao(conta["email"], conta["nome"])
    if sup:
        session["supervisor_padrao"] = sup
    # quem entrou nos últimos 30 dias (Base → Acessos): só o e-mail e a hora; falha aqui não impede a entrada
    acessos.registrar_login(current_app.config, conta["email"])
    resp = redirect(na_raiz(destino))
    nome, valor, idade = conta["cookie"]
    # a sessão do OS Creator (o JWT do Fracttal) nasce junto: o /os/ e a aprovação de PT abrem sem pedir de novo
    resp.set_cookie(nome, valor, max_age=idade, path=os_cookie_path(), httponly=True, samesite="Lax",
                    secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")))
    # o navegador passa a ser conhecido para o e-mail digitado (o mesmo das travas)
    _gravar_dispositivo(resp, email_n)
    return _sem_a_sessao_velha_da_raiz(resp)


def _sem_a_sessao_velha_da_raiz(resp):
    """Debaixo do prefixo, apaga também o `nexus_sessao` de Path=/ (revisão de 10/10/2026).

    Entre publicar o código e pôr a NEXUS_PREFIXO (DEPLOY 5a), quem entrou recebeu o cookie em Path=/ (atrás do Caddy
    que corta o /nexus, a raiz é ''). Depois, o Nexus grava em Path=/nexus, mas o velho continua indo a /nexus/* e
    continua válido (mesma NEXUS_SECRET_KEY, até 12 h): o Sair apagava só o novo, e a pessoa seguia logada, talvez
    como admin; num PC de campo, o próximo entrava com a sessão do anterior. Na raiz (o PC, a fase 4) o cookie de Path=/
    É o da sessão: nada a fazer. O nome é o do Nexus; o `session` da plataforma não é tocado. Só quando o pedido trouxe
    o cookie (o navegador não diz o caminho dele): quem chega sem nenhum não ganha um Set-Cookie a mais."""
    cfg = current_app.config
    if raiz() and cfg["SESSION_COOKIE_NAME"] in request.cookies:
        resp.delete_cookie(cfg["SESSION_COOKIE_NAME"], path="/", secure=bool(cfg.get("SESSION_COOKIE_SECURE")),
                           httponly=True, samesite=cfg.get("SESSION_COOKIE_SAMESITE"))
    return resp


def _ida_para_a_microsoft(destino: str):
    """`/entrar?ms=1`: guarda a ida na sessão e leva o navegador à Microsoft. Desligada, volta ao Entrar de sempre."""
    cfg = current_app.config
    if not microsoft.ligado(cfg):
        return redirect(url_for("auth.entrar", **({"next": destino} if destino != "/" else {})))
    pedido = microsoft.novo_pedido(destino)
    quem = lembrado() if request.args.get("continuar") == "1" else None
    if quem:
        # o "Continuar como": o e-mail é o do cookie, nunca o do endereço (COOKIE_LEMBRAR)
        pedido.update(continuar=quem["email"], lembrar=True)
    elif request.args.get("lembrar") == "1":
        pedido["lembrar"] = True
    return _levar_a_microsoft(cfg, pedido)


def _levar_a_microsoft(cfg, pedido: dict):
    session["ms_pedidos"] = microsoft.guardar(session.get("ms_pedidos"), pedido)
    resp = redirect(microsoft.endereco_de_entrada(cfg, pedido))
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _volta_da_microsoft():
    """A volta da Microsoft no próprio `/entrar` (`?code=&state=` ou `?error=`): confere tudo (`microsoft.concluir`) e
    abre a sessão da pessoa. O pedido sai da sessão aqui, dê certo ou não: cada ida vale uma volta só."""
    cfg = current_app.config
    pedidos = dict(session.get("ms_pedidos") or {})
    state = str(request.args.get("state") or "")
    pedido = pedidos.pop(state, None) if state else None
    if pedidos:
        session["ms_pedidos"] = pedidos
    else:
        session.pop("ms_pedidos", None)
    destino = next_seguro(pedido.get("next") if isinstance(pedido, dict) else None)
    if not isinstance(pedido, dict) and request.args.get("error") is None:
        # a volta sem ida neste navegador (16/12/2026): o duplo clique no "Continuar como", o recarregar quando a troca
        # demora, o `/entrar?code=` do histórico. Quem já está dentro segue para o Nexus; quem não está ganha UMA ida nova
        # (a "r."), e só a volta perdida dela mostra o TEXTO_SEM_PEDIDO. Nenhum código é trocado aqui: o código colado
        # num link por outra pessoa (login CSRF) continua sem efeito
        if com_pessoa():
            return redirect(na_raiz("/"))
        if not state.startswith(microsoft.PREFIXO_REFEITA):
            novo = microsoft.novo_pedido("/", refeita=True)
            quem = lembrado()
            if quem:
                novo.update(continuar=quem["email"], lembrar=True)
            return _levar_a_microsoft(cfg, novo)
    if (isinstance(pedido, dict) and pedido.get("continuar")
            and str(request.args.get("error") or "") in microsoft.SEM_SESSAO_NA_MICROSOFT
            and time.time() - float(pedido.get("t") or 0) <= microsoft.PEDIDO_S):
        # o "Continuar" sem tela, e a sessão da Microsoft neste navegador também tinha caído: a ida de sempre, com a
        # senha, e o e-mail já preenchido. Não é recusa de ninguém: não conta no teto da rede
        novo = microsoft.novo_pedido(destino)
        novo.update(dica=pedido["continuar"], lembrar=True)
        return _levar_a_microsoft(cfg, novo)
    # o teto por rede da volta é só dela: as recusas da Microsoft não trancam a senha de administrador, a reserva para
    # quando a Microsoft é que está com defeito
    chave = ("ms", _ip())
    if _erros_na_janela(chave) >= TETO_POR_IP:
        return _tela_entrar(erro=TEXTO_IP_TRANCADO, destino=destino), 429
    try:
        conta = microsoft.concluir(cfg, request.args, pedido)
    except microsoft.SemResposta as e:
        log.warning("Entrar com a Microsoft: sem resposta (%s)", e.detalhe)
        return _tela_entrar(erro=str(e), destino=destino), 503
    except microsoft.Recusado as e:
        # no journal, o motivo sem e-mail nem nome (o código AADSTS e o domínio, sim)
        log.warning("Entrar com a Microsoft recusado: %s", e.detalhe)
        if e.contar:
            _contar_erro(chave)
        return _tela_entrar(erro=str(e), destino=destino), 403
    esperado = str(pedido.get("continuar") or pedido.get("dica") or "")
    if pedido.get("continuar") and conta["email"] != esperado:
        # sem tela, a Microsoft devolveu outra conta (não deveria, com o login_hint): ninguém entra no lugar de quem está
        # no botão, e a marca sai
        log.warning("Continuar como: a Microsoft devolveu outra conta; a marca do computador saiu")
        return _esquecer(make_response(_tela_entrar(erro=TEXTO_OUTRA_CONTA, destino=destino), 403))
    session.clear()
    session.permanent = True
    session["logado"] = True
    session["via"] = "microsoft"
    session["usuario"] = {"email": conta["email"], "nome": conta["nome"], "perfil": ""}
    session["admin"] = conta["email"] in _admins()
    session["ms_ate"] = time.time() + SESSAO_MS_S
    sup = _supervisor_padrao(conta["email"], conta["nome"])
    if sup:
        session["supervisor_padrao"] = sup
    acessos.registrar_login(cfg, conta["email"])
    resp = redirect(na_raiz(destino))
    # o OS Creator de quem usou este navegador antes não passa para quem entrou agora (o PC da sala do NOC): o
    # `os_sessao` é a sessão do Fracttal de outra pessoa, e a OS nasceria no nome dela
    resp.delete_cookie("os_sessao", path=os_cookie_path())
    # a marca do computador (COOKIE_LEMBRAR): com ela, renova os 30 dias; sem ela, desmarca. Na ida com o e-mail
    # preenchido a pessoa pode trocar de conta na Microsoft (com a senha dela): aí a marca do outro sai
    if pedido.get("lembrar") and (not esperado or conta["email"] == esperado):
        _lembrar(resp, conta)
    else:
        _esquecer(resp)
    return _sem_a_sessao_velha_da_raiz(resp)


@bp.route("/entrar", methods=["GET", "POST"])
def entrar():
    destino = next_seguro(request.args.get("next"))
    admin = request.args.get("admin") == "1"
    # HEAD é o GET sem corpo (o Werkzeug o põe em toda rota GET). Antes ele caía no ramo da senha de administrador: 5
    # HEAD de uma rede (um `curl -I`, a prévia de link de um chat) trancavam a reserva por 15 min (revisão de 14/10/2026)
    leitura = request.method in ("GET", "HEAD")
    if leitura and microsoft.ligado(current_app.config) and (
            request.args.get("code") is not None or request.args.get("error") is not None):
        return _volta_da_microsoft()
    if leitura and request.args.get("ms") == "1":
        return _ida_para_a_microsoft(destino)
    if leitura and request.args.get("convite"):
        # o link de convite do cliente (07/11/2026, `clientes.py`): a tela de criar a senha, se ele ainda vale
        conta = clientes.conta_do_convite(current_app.config, request.args.get("convite"))
        return _tela_entrar(modo="convite", convite=request.args.get("convite") if conta else "",
                            convite_email=(conta or {}).get("email", ""), destino="/")
    if leitura and request.args.get("cliente") == "1":
        return _tela_entrar(modo="cliente", destino=destino, aviso=MOTIVOS.get(session.pop("motivo_entrar", None)))
    if leitura:
        guardado = session.pop("motivo_entrar", None)
        motivo = request.args.get("motivo")
        motivo = motivo if motivo in MOTIVOS else (guardado if guardado in MOTIVOS else None)
        return _tela_entrar(erro=None, destino=destino, admin=admin, motivo=motivo, aviso=MOTIVOS.get(motivo))

    ip = _ip()
    if request.form.get("convite") is not None:
        return _criar_senha_do_cliente()
    if request.form.get("cliente_email") is not None:
        return _entrar_cliente(destino, ip)
    pelo_fracttal = request.form.get("email") is not None
    if _erros_na_janela(("ip", ip)) >= TETO_POR_IP:
        r = _tela_entrar(erro=TEXTO_IP_TRANCADO, email=(request.form.get("email") or "").strip(),
                         destino=destino, admin=not pelo_fracttal), 429
        return _em_json(r) if pelo_fracttal and _pede_json() else r

    if pelo_fracttal:
        if microsoft.ligado(current_app.config):
            # a porta é a Microsoft ("só aceitando quem é da grid"): recusa também o POST feito sem a tela, porque o
            # Fracttal tem conta de gente de fora da Grid. Nada vai ao Fracttal, e não conta como senha errada
            r = _tela_entrar(erro=TEXTO_FRACTTAL_FORA, destino=destino), 403
        else:
            r = _entrar_fracttal(destino)
        return _em_json(r) if _pede_json() else r

    # a senha de administrador: contador próprio, por IP
    chave = ("admin", ip)
    if _erros_na_janela(chave) >= MAX_ERROS_ADMIN or _erros_na_janela(("admin", "*")) >= TETO_ADMIN_GLOBAL:
        return _tela_entrar(erro=TEXTO_ADMIN_TRANCADO, destino=destino, admin=True), 429
    senha = request.form.get("senha", "")
    certa = current_app.config["NEXUS_SENHA_ADMIN"]
    if not hmac.compare_digest(senha.encode(), certa.encode()):
        _contar_erro(chave, ("ip", ip), ("admin", "*"))
        return _tela_entrar(erro="Senha incorreta.", destino=destino, admin=True), 401

    _zerar_erros(chave)
    session.clear()
    session.permanent = True
    session["logado"] = True
    session["admin"] = True
    acessos.registrar_login(current_app.config, acessos.SENHA_DE_ADMIN)
    resp = redirect(na_raiz(destino))
    # como no login da Microsoft: o `os_sessao` de quem usou este navegador antes é o Fracttal de OUTRA pessoa, e o OS Creator e
    # a ponte do inventário falariam com o Fracttal no login dela (a revisão final do inventário, 27/10/2026). Quem entrou pela
    # senha e precisa do Fracttal entra nele pelo /os/login, com a conta dele
    resp.delete_cookie("os_sessao", path=os_cookie_path())
    return _sem_a_sessao_velha_da_raiz(resp)


def _criar_senha_do_cliente():
    """O POST do link de convite: a senha que o próprio cliente escolhe. O link vale uma vez."""
    token = request.form.get("convite") or ""
    conta = clientes.conta_do_convite(current_app.config, token)
    if not conta:
        return _tela_entrar(modo="convite", convite="", convite_email="", destino="/"), 400
    try:
        email = clientes.definir_senha(current_app.config, token, request.form.get("senha"), request.form.get("senha2"))
    except clientes.Recusado as ex:
        return _tela_entrar(modo="convite", convite=token, convite_email=conta["email"], erro=str(ex), destino="/"), 400
    except (clientes.Ilegivel, OSError) as ex:
        log.error("Clientes: a senha não gravou (%s).", type(ex).__name__)
        return _tela_entrar(modo="convite", convite=token, convite_email=conta["email"], destino="/",
                            erro="Não consegui gravar agora. Tente de novo em instantes; se continuar, fale com a Grid Co."), 500
    log.info("Clientes: %s definiu a senha pelo convite.", email)
    return _tela_entrar(modo="cliente", email=email, destino="/", aviso="Senha criada. Entre com o seu e-mail e ela.")


def _entrar_cliente(destino: str, ip: str):
    """O login do cliente (e-mail e senha do convite): as mesmas travas do Fracttal, com contadores próprios."""
    email = (request.form.get("cliente_email") or "").strip().lower()[:254]
    par, teto = ("cliente", email, ip), ("cliente_teto", email)
    if _erros_na_janela(par) >= MAX_ERROS_POR_EMAIL or _erros_na_janela(teto) >= TETO_POR_EMAIL:
        return _tela_entrar(modo="cliente", erro=TEXTO_CLIENTE_TRANCADO, email=email, destino=destino), 429
    conta = clientes.conferir(current_app.config, email, request.form.get("cliente_senha") or "")
    if not conta:
        _contar_erro(par, teto, ("ip", ip))
        return _tela_entrar(modo="cliente", erro=TEXTO_CLIENTE_ERRADO, email=email, destino=destino), 401
    _zerar_erros(par)
    session.clear()
    session.permanent = True
    session.update(logado=True, admin=False, via="cliente", cliente_id=conta["cliente_id"],
                   cliente_ate=time.time() + clientes.SESSAO_S,
                   usuario={"email": conta["email"], "nome": conta.get("cliente") or conta["email"], "perfil": "Cliente"})
    acessos.registrar_login(current_app.config, conta["email"])
    log.info("Clientes: %s entrou (cliente %s).", conta["email"], conta["cliente_id"])
    resp = redirect(na_raiz(destino))
    resp.delete_cookie("os_sessao", path=os_cookie_path())
    return _sem_a_sessao_velha_da_raiz(resp)


def _pede_json() -> bool:
    """O pop-up de login (static/reentrar.js, 24/11/2026) entra pelo mesmo Entrar e pede a resposta em JSON."""
    return "application/json" in (request.headers.get("Accept") or "")


def _em_json(resp):
    """O Entrar pelo Fracttal respondido ao pop-up de login (24/11/2026, Levi: os supervisores preenchiam a OS, a sessão
    caía, "aparece lá o login [...] eles perdem tudo"; "tem que sempre aparecer um pop-up em cima [...] ele loga, e ele
    não perde o que ele fez"): {"ok": true} com os MESMOS cookies da entrada de sempre (a sessão do Nexus, a do OS Creator e
    o navegador conhecido), ou {"ok": false, "erro"} com o mesmo status. As travas e os contadores são os do Entrar: o
    pop-up não é uma porta a mais."""
    if isinstance(resp, tuple):
        return jsonify({"ok": False, "erro": g.get("erro_entrar") or "Não deu para entrar."}), resp[1]
    out = jsonify({"ok": True})
    for c in resp.headers.getlist("Set-Cookie"):
        out.headers.add("Set-Cookie", c)
    return out


def _tela_entrar(**contexto):
    """A página do Entrar. Com a porta única ligada, ela encerra a sessão do passe que estiver aberta na plataforma neste
    navegador (`plataforma_sair`, revisão de 10/10/2026): num PC compartilhado (a sala do NOC), A não clica em Sair, a
    sessão dele no Nexus vence e B entra; a de A na plataforma valia mais 12 h, e todo acesso direto à plataforma
    (favorito, aba aberta) seguia como A, com o e-mail de A no diário. Sem a chave, a página de sempre."""
    cfg = current_app.config
    g.erro_entrar = contexto.get("erro")            # o pop-up de login lê o erro daqui (`_em_json`)
    return render_template("entrar.html", plataforma_sair=_plataforma_para_sair(), ms=microsoft.ligado(cfg),
                           ms_dominios=", ".join("@" + d for d in microsoft.dominios(cfg)), lembrado=lembrado(),
                           **contexto)


def _plataforma_para_sair() -> str | None:
    """A base da plataforma de Performance quando a porta única está ligada ('' = a mesma origem), ou None. A mesma
    conta das telas (`estado_da_porta`, com a conferência da origem deste pedido, revisão de 10/10/2026): com a
    NEXUS_PLATAFORMA_URL interna e o Nexus aberto por fora, o POST do Sair iria à máquina de quem está saindo."""
    from ..torres.moldura import estado_da_porta
    estado = estado_da_porta()
    return estado["plataforma"] if estado["ligada"] else None


@bp.route("/sair")
def sair():
    session.clear()
    plataforma = _plataforma_para_sair()
    if plataforma is None:
        resp = redirect(url_for("auth.entrar"))
    else:
        # Porta única (spec 5.2): o Sair do Nexus passa por /painel/nexus/sair da plataforma (POST, mesma origem), que
        # encerra a sessão que o passe abriu lá; sem isso, quem sai do Nexus continuava gravando na Performance pelo
        # mesmo navegador por até 12 h. A página faz o POST e segue para o Entrar (sem JavaScript, um botão).
        resp = make_response(render_template("sair.html", plataforma=plataforma))
        resp.headers["Cache-Control"] = "no-store"
    resp.delete_cookie("os_sessao", path=os_cookie_path())      # sai do OS Creator junto
    _esquecer(resp)                                             # e desmarca o computador (o "Continuar como" some)
    return _sem_a_sessao_velha_da_raiz(resp)


def instalar_portao(app) -> None:
    @app.before_request
    def _portao():
        if request.endpoint in ROTAS_PUBLICAS:
            return None
        if not session.get("logado"):
            # o `next` como o navegador o vê (com o prefixo): o endereço a que a pessoa volta depois de entrar
            return redirect(url_for("auth.entrar", next=na_raiz(request.full_path.rstrip("?"))))
        if request.path == "/os/logout":
            # o "sair" do OS Creator ("Sair do Fracttal nesta área") sai do Nexus também, como o Sair do Nexus sai do OS
            # Creator: sair, de qualquer lugar, sai de tudo
            return _esquecer(encerrar("saiu", json=False))          # é um Sair: desmarca o computador também
        if session.get("via") == "cliente":
            # o cliente (07/11/2026, `clientes.py`): a conta segue ativa e no mesmo cliente, e nas 12 h do login; senão
            # sai. Depois, só as telas dele
            if request.endpoint == "auth.sair":
                return None
            u = session.get("usuario") or {}
            ate = float(session.get("cliente_ate") or 0)
            if time.time() >= ate or not clientes.conta_ativa(current_app.config, str(u.get("email") or ""),
                                                                session.get("cliente_id")):
                return encerrar("cliente_fim", _destino_do_pedido())
            return setor_telas.portao_cliente()
        if request.endpoint == "auth.sair":
            return None
        if not com_pessoa():
            # a senha de administrador no Modo cliente (07/11/2026) vê o que o cliente veria
            if setor_telas.em_modo_tecnico():
                return setor_telas.portao_tecnico()
            return setor_telas.portao_cliente() if setor_telas.em_modo_cliente() else None
        # a sessão do Fracttal acaba junto com a dele; a da Microsoft, nas 12 h do login (o Fracttal fica só no OS
        # Creator, que pede o login dele de novo quando precisa, como para a senha de administrador)
        if via_fracttal() and microsoft.ligado(current_app.config):
            # a porta virou a Microsoft com a pessoa dentro pelo Fracttal: sem isto, toda sessão do Fracttal seguia até o
            # fim do token (e cada token que o clone renova estica o prazo), inclusive a de quem não é da Grid (revisão
            # adversarial de 14/10/2026). Sai junto o OS Creator, como em todo `encerrar`
            return encerrar("porta_microsoft", _destino_do_pedido())
        motivo, resposta = _fim_do_fracttal() if via_fracttal() else (_fim_da_microsoft(), None)
        if motivo:
            return encerrar(motivo, _destino_do_pedido())
        _admin_em_dia()
        if not session.get("admin"):
            session.pop("modo_cliente", None)       # perdeu o administrador: sai do Modo cliente junto
            session.pop("modo_tecnico", None)       # e do Modo técnico
        if resposta is not None:
            return resposta
        if setor_telas.em_modo_cliente():
            return setor_telas.portao_cliente()
        if setor_telas.em_modo_tecnico():
            return setor_telas.portao_tecnico()
        # o que o setor da pessoa vê (Base → Acessos, 12/10/2026): sem setor, só a mensagem; tela fora do setor, 403
        return setor_telas.portao()

    app.extensions["nexus_erros_login"] = defaultdict(deque)
