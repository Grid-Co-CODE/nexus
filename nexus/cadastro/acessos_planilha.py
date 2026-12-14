"""A planilha de senhas do COS vira linhas de acesso (14/12/2026). Função pura: recebe o arquivo, devolve dicionários.

Levi, 14/12/2026, ao aprovar a aba Início › Usinas: "pode até criar um book de senhas, pode até usar como base de dados, e
aí eu vou subir na planilha senhas para atualizando". A planilha ("Senhas", 10.COS › Documentos Estruturais) é do COS e
segue sendo onde ele escreve; o Nexus lê o arquivo que o administrador envia, na memória, e não o guarda.

O molde, medido no arquivo de 14/12/2026 (16 abas à vista, 369 acessos, 321 com senha): uma aba por cliente ou frente,
cada uma com um bloco de PORTAIS (cabeçalho PLATAFORMA | USUÁRIO | SENHA | IP ou LINK | OBS, com o rótulo na coluna à
esquerda de PLATAFORMA: o escopo ou o nome da usina) e um bloco POR USINA (UFV ou COMANDO REMOTO | ANYDESK |
ANYDESK(SENHA) | COMANDO REMOTO | PC LOCAL(USUÁRIO) | PC LOCAL(SENHA) | LOGGER(...) | OBS). A leitura é pelo CABEÇALHO, e
não pela posição: cada aba começa numa coluna (Thopen na B, Op. Assistida na C, Implantação na A), e a coluna nova que o
COS criar com um destes nomes entra sozinha.

Regras:
- aba escondida não entra: a "Planilha1" é a versão antiga, em texto livre, das mesmas senhas (198 das 214 dela estão
  nas abas à vista);
- nada se perde: o que está numa coluna sem cabeçalho conhecido, e a OBS inteira, vão para a `nota` do acesso, que é tão
  secreta quanto a senha (a OBS costuma trazer senha no meio do texto);
- "-" e vazio são a mesma coisa; linha sem nenhum dado não vira acesso;
- a aba sem cabeçalho (a "SUP": uma coluna só, um acesso a cada grupo de linhas) entra em blocos.
"""
from __future__ import annotations

import io
import re
import unicodedata

LINHAS_MAX, COLUNAS_MAX = 3000, 40
BLOCO_MIN = 3        # na aba sem cabeçalho, o acesso tem o nome e mais duas linhas: um texto solto não é um acesso
VAZIOS = {"", "-", "–", "—", "n/a", "na", "nd", "n/d"}
PORTAL, USINA, SOLTO = "portal", "usina", "solto"       # o bloco de onde o acesso veio


class Recusada(ValueError):
    """O arquivo não serve: o texto vai à tela."""


def _txt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    t = re.sub(r"[ \t\xa0]+", " ", str(v)).strip()
    return "" if t.lower() in VAZIOS else t


def _cab(v) -> str:
    """O cabeçalho comparável: sem acento, em maiúsculas, sem espaço em volta do parêntese."""
    t = unicodedata.normalize("NFD", _txt(v)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s*\(\s*", "(", re.sub(r"\s*\)\s*", ")", re.sub(r"\s+", " ", t))).strip()


_PORTAL = {"PLATAFORMA": "acesso", "USUARIO": "usuario", "SENHA": "senha", "IP": "ip", "LINK": "link", "LINKS": "link",
           "OBS": "obs"}
_MINI = {"IP", "LINK", "LINKS", "USUARIO"}      # com SENHA na mesma linha, é o cabeçalho de uma tabelinha
_UFV = {"ANYDESK": "anydesk", "ANYDESK(SENHA)": "anydesk_senha", "COMANDO REMOTO": "comando",
        "PC LOCAL(USUARIO)": "pc_usuario", "PC LOCAL(SENHA)": "pc_senha", "LOGGER(USUARIO)": "logger_usuario",
        "LOGGER(SENHA)": "logger_senha", "OBS": "obs"}


def _cabecalho(linha):
    """(bloco, {coluna: campo}, coluna do nome, rótulo) se a linha é um cabeçalho de bloco; senão None. O rótulo só vem
    no mini-cabeçalho: é o texto que ele traz na coluna do nome, e vira o nome do acesso das linhas de baixo."""
    cab = {i: _cab(v) for i, v in enumerate(linha) if _cab(v)}
    tem = set(cab.values())
    if "PLATAFORMA" in tem and ("SENHA" in tem or "USUARIO" in tem):
        ini = min(i for i, c in cab.items() if c == "PLATAFORMA")
        return PORTAL, {i: _PORTAL[c] for i, c in cab.items() if i >= ini and c in _PORTAL}, ini - 1, ""
    if "ANYDESK" in tem and "ANYDESK(SENHA)" in tem:
        ini = min(i for i, c in cab.items() if c == "ANYDESK")
        return USINA, {i: _UFV[c] for i, c in cab.items() if i >= ini and c in _UFV}, ini - 1, ""
    if "SENHA" in tem and tem & _MINI:
        # a tabelinha no meio da aba, com o cabeçalho dela ("Navegador | IP | USUARIO | SENHA" na aba Axis de
        # 14/12/2026, abaixo do bloco por usina): sem isto as linhas dela eram lidas pelas colunas do bloco de cima, e o
        # IP saía como ID de AnyDesk, o usuário como senha, e o próprio cabeçalho virava um acesso
        ini = min(i for i, c in cab.items() if c in _PORTAL)
        rotulo = _txt(linha[ini - 1]) if ini >= 1 else ""
        return PORTAL, {i: _PORTAL[c] for i, c in cab.items() if i >= ini and c in _PORTAL}, ini - 1, rotulo
    return None


def _acesso(aba, linha, bloco, nome, acesso, endereco="", usuario="", senha="", nota="") -> dict:
    return {"aba": aba, "linha": linha, "bloco": bloco, "nome": nome, "acesso": acesso, "endereco": endereco,
            "usuario": usuario, "senha": senha, "nota": nota}


def _da_linha_portal(aba, n, nome, d, sobra, padrao="") -> list:
    if not d and not sobra:
        return []
    # com IP e link na mesma linha, o IP é o endereço e o link vai à nota
    nota = " | ".join(x for x in ([d.get("link", "")] if d.get("ip") and d.get("link") else []) + [d.get("obs", "")]
                      + sobra if x)
    return [_acesso(aba, n, PORTAL, nome, d.get("acesso") or padrao or "Acesso", d.get("ip") or d.get("link") or "",
                    d.get("usuario", ""), d.get("senha", ""), nota)]


def _da_linha_usina(aba, n, nome, d, sobra) -> list:
    out = []
    if d.get("anydesk") or d.get("anydesk_senha"):
        out.append(_acesso(aba, n, USINA, nome, "AnyDesk", d.get("anydesk", ""), "", d.get("anydesk_senha", "")))
    if d.get("comando"):
        # "Sem comando remoto" na célula é a informação, e não a senha
        sem = bool(re.search(r"(?i)\bsem\b", d["comando"]))
        out.append(_acesso(aba, n, USINA, nome, "Comando remoto", d["comando"] if sem else "", "",
                           "" if sem else d["comando"]))
    if d.get("pc_usuario") or d.get("pc_senha"):
        out.append(_acesso(aba, n, USINA, nome, "Computador da usina", "", d.get("pc_usuario", ""),
                           d.get("pc_senha", "")))
    if d.get("logger_usuario") or d.get("logger_senha"):
        out.append(_acesso(aba, n, USINA, nome, "Logger", "", d.get("logger_usuario", ""), d.get("logger_senha", "")))
    nota = " | ".join(x for x in [d.get("obs", "")] + sobra if x)
    if nota:
        out.append(_acesso(aba, n, USINA, nome, "Observação", "", "", "", nota))
    return out


def _aba_em_blocos(ws) -> list:
    """A aba sem cabeçalho: o nome, o link, o usuário e a senha de cada acesso, nessa ordem, um grupo de linhas por
    acesso; o que passar disso vai à nota. O grupo com menos de BLOCO_MIN linhas não é um acesso."""
    out, bloco, ini = [], [], 0
    linhas = [(i, [t for t in (_txt(v) for v in r) if t])
              for i, r in enumerate(ws.iter_rows(max_row=LINHAS_MAX, max_col=COLUNAS_MAX, values_only=True), 1)]
    for i, cel in linhas + [(0, [])]:
        if cel:
            ini = ini or i
            bloco.append(" ".join(cel))
            continue
        if len(bloco) >= BLOCO_MIN:
            nome, resto = bloco[0], bloco[1:]
            link = next((x for x in resto if re.match(r"(?i)https?://|www\.", x)), "")
            resto = [x for x in resto if x != link]
            out.append(_acesso(ws.title.strip(), ini, SOLTO, "", nome, link, resto[0] if resto else "",
                               resto[1] if len(resto) > 1 else "", " | ".join(resto[2:])))
        bloco, ini = [], 0
    return out


def _enderecos_dos_links(celulas, cel: list, campos: dict) -> None:
    """Na coluna de link, a célula costuma mostrar o nome do portal ("Fusion Solar") e guardar o endereço no hiperlink
    (30 células na planilha de 14/12/2026): vale o endereço, que é o que a pessoa procura. Só http(s); o e-mail que o
    Excel transforma em link (mailto) segue como texto."""
    for i, campo in campos.items():
        if campo != "link" or i >= len(celulas):
            continue
        link = getattr(celulas[i], "hyperlink", None)
        alvo = _txt(getattr(link, "target", None))
        if alvo.lower().startswith(("http://", "https://")) and alvo.lower().rstrip("/") not in cel[i].lower():
            cel[i] = alvo


def ler(pasta) -> dict:
    """{"acessos": [...], "abas": [{"aba", "titulo", "acessos"}], "fora": [{"aba", "motivo"}]} da pasta do openpyxl.
    Cada acesso: aba, linha, bloco (portal, usina ou solto), nome (o rótulo ou a usina, como a planilha escreve), acesso
    (o que é), endereco (ID, IP ou link), usuario, senha e nota. `titulo` é o 1º texto da aba ("O&M - THOPEN"): é por
    ele e pelo nome da aba que o livro acha o cliente."""
    acessos, abas, fora = [], [], []
    for ws in pasta.worksheets:
        aba = ws.title.strip()
        if ws.sheet_state != "visible":
            fora.append({"aba": aba, "motivo": "aba escondida"})
            continue
        antes, bloco, campos, col_nome, nome_atual, achou, titulo = len(acessos), None, {}, -1, "", False, ""
        padrao = ""
        for n, celulas in enumerate(ws.iter_rows(max_row=LINHAS_MAX, max_col=COLUNAS_MAX), 1):
            linha = [c.value for c in celulas]
            cab = _cabecalho(linha)
            if cab:
                bloco, campos, col_nome, padrao = cab
                nome_atual, achou = "", True
                continue
            cel = [_txt(v) for v in linha]
            _enderecos_dos_links(celulas, cel, campos)
            if not any(cel):
                continue
            if not bloco:
                titulo = titulo or next(t for t in cel if t)
                continue
            nome = cel[col_nome] if 0 <= col_nome < len(cel) else ""
            if bloco == PORTAL:
                # o rótulo do portal costuma ser célula mesclada: vale para as linhas de baixo até o próximo
                nome_atual = nome or nome_atual
                nome = nome_atual
            d = {campo: cel[i] for i, campo in campos.items() if i < len(cel) and cel[i]}
            sobra = [t for i, t in enumerate(cel) if t and i not in campos and i != col_nome]
            if bloco == USINA and not nome:
                # linha solta abaixo do bloco (as tabelinhas de IP da Axis): vai inteira à nota, nada se perde
                sobra, d = [t for t in cel if t], {}
            acessos.extend(_da_linha_portal(aba, n, nome, d, sobra, padrao) if bloco == PORTAL
                           else _da_linha_usina(aba, n, nome, d, sobra))
        if not achou:
            acessos.extend(_aba_em_blocos(ws))
        if len(acessos) == antes:
            fora.append({"aba": aba, "motivo": "nenhum acesso lido"})
        else:
            abas.append({"aba": aba, "titulo": titulo if achou else "", "acessos": len(acessos) - antes})
    return {"acessos": acessos, "abas": abas, "fora": fora}


def ler_arquivo(conteudo: bytes) -> dict:
    """O mesmo, do arquivo enviado. O que não abre como .xlsx é recusado com o motivo."""
    from openpyxl import load_workbook
    try:
        pasta = load_workbook(io.BytesIO(conteudo), data_only=True)
    except Exception as ex:      # noqa: BLE001 — arquivo que não é xlsx
        raise Recusada(f"Não consegui abrir a planilha ({type(ex).__name__}): envie o arquivo .xlsx") from ex
    lido = ler(pasta)
    if not lido["acessos"]:
        raise Recusada("Não achei nenhum acesso na planilha: as abas precisam do cabeçalho PLATAFORMA | USUÁRIO | SENHA "
                       "ou ANYDESK | ANYDESK(SENHA)")
    return lido
