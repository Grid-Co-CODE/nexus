"""A curadoria do inventário do almoxarifado (PCM → Almoxarifado → Curadoria; 26/10/2026).

Levi, 26/10/2026: a peça que o técnico acha fora do catálogo vira pendência: o campo descreve, fotografa e conta, e quem
decide é o PCM. Desenho: `docs/superpowers/specs/2026-10-26-inventario-almoxarifado-design.md`, seção 4.5. Três fontes de
pendência, nas contagens que ainda não foram gravadas:

- `fora_do_catalogo` (a descrição, a foto e a quantidade): o PCM **cadastra** a peça no Fracttal (código `SP-<sigla>-NNN`, o
  próximo livre da sigla, nome e unidade), diz que **é a peça X** (do catálogo) ou **descarta** (com o motivo);
- `identificar` (o genérico com saldo, um por específico): o PCM **confirma** o específico que o técnico escolheu (ou outro);
- `avariado` (30/10/2026, a aba Avariados do App; `avariados.py`): a avariada de uma peça boa cujo `<código>-AV` não está no
  catálogo do App, a **"avariada sem cadastro"**. O PCM **cadastra** o -AV (o código é FIXO, `avariados.codigo_av`, nunca um
  `SP-<sigla>-NNN`; o nome no padrão dos -AV, `"[AVARIADO] " + o nome da boa`, e a unidade da boa, que a tela já traz e o PCM
  pode corrigir), diz que **é a peça X** ou **descarta**. O cadastro procura o -AV no Fracttal antes (`achar_peca`): achou
  (outra contagem o cadastrou, ou a resposta do criar se perdeu, e a varredura do App ainda não o viu), grava a decisão
  `e_a_peca` com aquele ID e não cria nada. Sem a reserva de código dos outros cadastros: o código fixo é a chave da nova
  tentativa. A revisão de 31/10/2026: o -AV REPETIDO no catálogo (dois itens com o código) não se cadastra (409; o PCM escolhe
  pelo "é a peça X"); "é a peça X" com X a própria peça boa é 400 (avariado nunca entra no bom), e com X qualquer peça que não
  é avariada também (`regua.avariada`, "as avariadas só entram numa peça avariada (-AV)"); e sem o catálogo do App lido agora a
  avariada não pede decisão (503 se pedirem), porque "não está no catálogo" seria falso.

A decisão vai ao livro do inventário (`fato_curadoria_inventario`, mais o evento `curadoria` da auditoria) e a quantidade
entra no lote pela `contas.contado_efetivo`: "é a peça X" e "cadastrar" somam as achadas ao contado da peça NESSA contagem (o
total substitui o saldo); o genérico confirmado tira as unidades do genérico e as põe no específico. A peça cadastrada é ligada
ao almoxarifado e ajustada na gravação da contagem, não aqui. `decisoes(cfg, contagem)` devolve as decisões no formato que as
contas pedem. Só `pcm.telas.pode_programar()` decide.

Regras com o caso que as criou:

- **A decisão vale só até a contagem ser gravada.** Depois ela não mudaria o que já foi gravado: a tela recusa (409) e manda
  fazer uma nova contagem. Gravada, ou com a gravação começada (aprovada), ou recusada (recontagem pedida), ou substituída pela
  mais nova do almoxarifado: nenhuma pede decisão.
- **Uma linha decidida não se decide de novo** (dois do PCM com a mesma tela aberta não cadastram a mesma peça duas vezes).
- **Cadastrar sem duplicar.** O `criar_peca` pode criar a peça e perder a resposta (a conexão cai depois de o Fracttal gravar).
  Antes de criar, o código escolhido vai para um controle local (`<NEXUS_DADOS>/almox_inventario/curadoria_<contagem>.json`,
  sem login, sem nome): na nova tentativa da mesma linha o código reservado é o da linha; se ele já existe no Fracttal
  (`Estoque.peca`), não cria de novo, acha o ID e só grava a decisão; se não existe, cria com ele. A reserva também vale
  para as outras linhas da mesma sigla (a peça recém-criada pode ainda não aparecer na lista do Fracttal). A reserva guarda a sigla,
  o nome e a unidade, e a nova tentativa tem de vir com os mesmos (`Conflito` se não); e a peça achada pelo código reservado tem de ter
  o mesmo nome (`field_1`), senão o código foi usado por outra pessoa e a decisão não se liga a ela. O `criar_peca` que o Fracttal
  RECUSA (`ErroFracttal`: nada foi criado) solta a reserva, para a nova tentativa com os dados corrigidos; a resposta perdida não.
- **Antes de escrever, o estado da contagem é conferido de novo** (o cadastro leva segundos, e a gravação pode chegar no meio): a
  decisão que chega à contagem já fechada é recusada, e a mensagem do cadastro diz o código que ficou criado no Fracttal.
- **As travas são por chave** (`travas.Travas`: a linha, a sigla, o arquivo de controle), nunca uma do módulo segurada enquanto se
  espera o Fracttal.
- **O próximo código usa o `Estoque.codigos`**, que traz as peças DESATIVADAS também (a lista de Peças e Suprimentos do Fracttal
  mostra "Não" em "Habilitado" e as mantém): o código de peça desativada não é reaproveitado.
- **A sigla `TST` só no almoxarifado de teste** (`almoxarifado.ids_de_teste`): a prova das gravações é lá, e `SP-TST-NNN` não
  pode nascer no catálogo de um cliente.
- **A foto** é a do achado, guardada em `<NEXUS_DADOS>/almox_inventario/fotos/<nome_da_foto(chave)>.jpg` e servida pela rota
  `.../curadoria/foto/<nome>.jpg` (`?mini=1`, a miniatura de 160 px; como as dos extintores, que o App envia ao Nexus e ficam em
  disco: nunca no banco, que a API abre a quem quiser). O App as envia pela rota assinada `POST .../pecas/inventario/foto`
  (`fotos_app.py`, 30/10/2026: a "Foto" da peça e as dos dados), com a chave que pôs no livro; o nome é o SHA-1 da chave
  (qualquer chave cabe num nome de arquivo). A descrição do técnico e a foto só aparecem para quem decide (`pode_programar`).
- **O Tipo e as duas Classificações vão ao Fracttal no cadastrar** (12/11/2026, item 3 da 2ª rodada; até ali a tela dizia que
  "não se gravam pela API", pelo teste do PCM de 09/10, e a prova de 12/11/2026 no Fracttal de verdade mostrou que o
  `item_insert` grava os três): a tela os sugere pelas mesmas parecidas da sigla, com o Tipo e as Classificações DAS PEÇAS DO
  FRACTTAL pelo código (`sugerir_classificacao` sobre o mapa da `classificacao.mapa_guardado`; a "Curva ABC" do catálogo do App
  vem vazia para os Ranks; na avariada, os da peça boa), as opções são as do Fracttal com o id (`classificacao.py`, pela
  ponte, que também manda as sugestões), o cadastrar confere cada id contra elas,
  manda só os que vieram, e a decisão guarda as descrições do que foi (`dados["grupos"]`, cifrado). O lembrete de completar no
  Fracttal fica só para o que o PCM deixou "sem". **O fabricante, o modelo e o número de série NÃO vão** (revisão final de
  31/10/2026): o `item_insert` responde o `description` como "<nome>    { CODE }" (o passo 0), um campo de exibição, e ninguém
  provou o que escrevê-lo faz com o catálogo do cliente. O cadastrar não os manda (o `criar_peca` guarda o `descricao=""`, sem
  uso), e o cartão da linha que os tem lembra de completá-los no Fracttal (`descricao_dos_dados`).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Response, abort, current_app, jsonify, redirect, render_template, request, session
from werkzeug.exceptions import RequestEntityTooLarge

from ...campo import visao
from ...cadastro.ligacoes import pasta_dados
from ...dados import almoxarifado as A
from ...dados import fato_inventario as F
from ...dados import fatos as D
from ...dados.dominios import norm
from ...prefixo import na_raiz
from .. import almox_filtro as FL
from .. import telas
from . import avariados
from . import classificacao as CL
from . import contas as C
from . import erros, leitura, quem, regua, travas
from . import estoque as E
from .erros import Conflito
from .leitura import SEM_CATALOGO
from .regua import fmt
from .travas import Travas

# as siglas do catálogo de peças (design 3.8); a do teste só no almoxarifado de teste
SIGLAS = ("PEL", "PME", "CAB", "SEN", "CTR", "COM", "INS", "ARM", "EAX", "HSE", "CSM", "GER")
SIGLA_DE_TESTE = "TST"
DECISOES_DO_TIPO = {"fora_do_catalogo": C.DECISOES_DO_ACHADO, "identificar": ("confirmar",),
                    "avariado": C.DECISOES_DO_ACHADO}
_O_QUE_E = {"fora_do_catalogo": "o achado fora do catálogo", "identificar": "o genérico a identificar",
            "avariado": "a avariada sem cadastro"}
UNIDADES = ("UNIDADE", "METRO", "MASSA")        # as que o catálogo de peças tem (as opções da tela)
NOME_MAX, MOTIVO_MAX = 120, 300
_FOTO_ID = re.compile(r"[0-9a-f]{24}")
# Uma trava por chave, nunca uma do módulo inteiro (o `criar_peca` e as páginas do catálogo levam segundos, e todo o PCM esperaria):
# - `_LINHA`, por (contagem, linha): ler, conferir e escrever a decisão (a mesma linha por dois ao mesmo tempo: um ganha, o outro 409);
# - `_SIGLA`, por sigla: escolher o próximo código e reservá-lo (duas linhas da mesma sigla não escolhem o mesmo número);
# - `_ARQUIVO`, por arquivo de controle: ler e regravar as reservas de uma contagem (linhas de siglas diferentes dividem o arquivo);
# - `_CODIGO_AV`, pelo código -AV: procurar e criar a avariada (duas contagens com a avariada da mesma peça boa não criam o -AV
#   duas vezes), no lugar da sigla e do arquivo, que a avariada não usa.
# A ordem é sempre essa (linha, sigla ou código -AV, arquivo), para uma não esperar pela outra em círculo; a da contagem
# (`travas.CONTAGEM`, a vez contra a aprovação) vem por último, só em volta da conferência final e da escrita, com as outras soltas.
_LINHA, _SIGLA, _ARQUIVO, _CODIGO_AV = Travas(), Travas(), Travas(), Travas()
_txt, _id = A._txt, A._id


# ── o código novo ────────────────────────────────────────────────────────────────────────────────────────────────────
def siglas(cfg, id_almox) -> tuple[str, ...]:
    """As siglas que se pode cadastrar neste almoxarifado: as do catálogo, e a do teste só no almoxarifado de teste."""
    return SIGLAS + ((SIGLA_DE_TESTE,) if _id(id_almox) in A.ids_de_teste(cfg) else ())


def proximo_codigo(codigos: list[str], sigla: str) -> str:
    """`SP-<sigla>-NNN`: o número seguinte ao maior que já existe na sigla (três dígitos, e mais quando passa de 999). O
    sufixo do código (`-AV`) não tira o número: SP-CAB-005-AV já gastou o 005. Sem caixa; o que é de outra sigla não conta."""
    sigla = str(sigla or "").strip().upper()
    if not sigla:
        raise ValueError("a sigla não pode ser vazia")
    padrao = re.compile(rf"SP-{re.escape(sigla)}-(\d+)(?:-[A-Z]+)?", re.IGNORECASE)
    maior = 0
    for c in codigos or []:
        m = padrao.fullmatch(str(c or "").strip())
        if m:
            maior = max(maior, int(m.group(1)))
    return f"SP-{sigla}-{maior + 1:03d}"


# ── a sigla sugerida (11/11/2026, item 1 da 2ª rodada do Almoxarifado) ────────────────────────────────────────────────
# O PCM: "Curadoria: sugerir o código baseado nas famílias já criadas". O PCM escolhia a sigla à mão entre as 12; o Nexus a
# propõe pelo nome que o técnico escreveu, comparado ao catálogo do App (o livro Itens: o código, o nome e a Família de cada peça;
# nunca uma planilha de fora: "só Fracttal ou Nexus"). A sugestão não grava nada: o PCM manda a sigla que quiser, e o código
# continua saindo do `proximo_codigo`, com ela.
_PALAVRA, _PEDACO = re.compile(r"[a-z0-9]+"), re.compile(r"[a-z]+|\d+")
_DE_LIGACAO = frozenset(("a", "o", "as", "os", "de", "da", "do", "das", "dos", "e", "em", "na", "no", "nas", "nos", "para",
                         "por", "com", "sem", "um", "uma"))
_SIGLA_DO_CODIGO = re.compile(r"SP-([A-Z]{3})-\d+", re.IGNORECASE)
PARECIDAS_VOTAM, PARECIDAS_NA_TELA = 5, 3
# a semelhança mínima (o cosseno com o peso das palavras raras) para a peça contar como parecida: abaixo disso, só uma palavra
# comum em muitas peças é igual (um "conector" que bate com todo conector do catálogo), e o voto dela seria barulho
PARECIDA_MIN = 0.1


def palavras(nome) -> set[str]:
    """As palavras de um nome de peça, sem acento nem caixa (`dominios.norm`): a palavra inteira e, na que mistura letra e número,
    os pedaços dela ("MC4" é "mc4" e "mc"; "6mm" é "6mm" e "mm", e casa com o "6 mm" do catálogo). Fica de fora a palavra de
    ligação e o pedaço de um caractere só (o "A" de "10A", o "4" de "MC4": um dígito solto casaria com qualquer bitola)."""
    out = set()
    for w in _PALAVRA.findall(norm(nome)):
        out.add(w)
        out.update(_PEDACO.findall(w))
    return {p for p in out if len(p) > 1 and p not in _DE_LIGACAO}


def _sigla_do_codigo(codigo) -> str:
    """A sigla de um código `SP-<sigla>-NNN` (o -AV no fim não muda a sigla); vazio no código de outro formato."""
    m = _SIGLA_DO_CODIGO.match(_txt(codigo))
    return m.group(1).upper() if m else ""


def indice(catalogo: dict | None) -> dict:
    """O catálogo do App pronto para comparar nomes (uma vez por tela, não por pendência). Fica de fora a avariada
    (`regua.avariada`): ela é a boa com "[AVARIADO]" na frente e dobraria o voto da boa. O peso de cada palavra é o da raridade
    (IDF, log(peças / peças com ela)): a palavra que está em todas pesa 0, a de uma peça só pesa o máximo; a que o catálogo não
    tem pesa como a de uma peça só (deixa o nome perguntado mais específico, e a semelhança menor). `sigla_da_familia`:
    {Família: as siglas dos códigos dela, contadas}."""
    pecas = []
    for iid, v in (catalogo or {}).items():
        if v.get("avariado") or regua.avariada(v.get("codigo")):
            continue
        ps = palavras(v.get("nome"))
        if ps:
            pecas.append({"id": iid, "codigo": _txt(v.get("codigo")), "nome": _txt(v.get("nome")),
                          "familia": _txt(v.get("familia")), "palavras": ps})
    n = len(pecas)
    peso = {p: math.log(n / k) for p, k in Counter(p for x in pecas for p in x["palavras"]).items()}
    for x in pecas:
        x["norma"] = math.sqrt(sum(peso[p] ** 2 for p in x["palavras"]))
    por_familia: dict[str, Counter] = {}
    for x in pecas:
        sigla = _sigla_do_codigo(x["codigo"])
        if sigla and x["familia"]:
            por_familia.setdefault(x["familia"], Counter())[sigla] += 1
    return {"pecas": pecas, "peso": peso, "desconhecida": math.log(n) if n else 0.0, "sigla_da_familia": por_familia}


def _sigla_da_familia(idx: dict, familia: str, validas) -> str:
    """A sigla mais comum dos códigos da Família no catálogo, entre as que valem (empate: a primeira em ordem alfabética)."""
    candidatas = [(n, s) for s, n in (idx["sigla_da_familia"].get(familia) or {}).items() if s in validas]
    return min(candidatas, key=lambda c: (-c[0], c[1]))[1] if candidatas else ""


def _parecidas(nome, idx: dict) -> list[tuple[float, dict]]:
    """As peças do catálogo parecidas com o nome, da mais parecida à menos: [(semelhança, peça)], só as de semelhança de ao
    menos `PARECIDA_MIN` (o cosseno com o peso das palavras raras, `indice`). A conta da sigla e a da classificação usam as
    mesmas."""
    q = palavras(nome)
    norma_q = math.sqrt(sum(idx["peso"].get(p, idx["desconhecida"]) ** 2 for p in q))
    if not norma_q:
        return []
    ranking = []
    for x in idx["pecas"]:
        comum = q & x["palavras"]
        if comum and x["norma"]:
            s = sum(idx["peso"][p] ** 2 for p in comum) / (norma_q * x["norma"])
            if s >= PARECIDA_MIN:
                ranking.append((s, x))
    ranking.sort(key=lambda r: (-r[0], r[1]["codigo"], r[1]["id"]))
    return ranking


def sugerir(nome, idx: dict, validas) -> dict:
    """A sigla sugerida para cadastrar a peça de nome `nome` (o que o técnico escreveu), pelo catálogo do App (`indice`), só
    entre as `validas` do almoxarifado (`siglas`: a de teste só no de teste). `{"sigla", "por", "familia", "parecidas"}`.

    As parecidas são as peças do catálogo com palavras em comum, pela semelhança de cosseno com o peso das palavras raras
    (`indice`): "MC4" decide mais que "conector". As 5 mais parecidas (com a semelhança de ao menos `PARECIDA_MIN`) votam, cada
    uma com a sua semelhança, na sigla do código dela; a de código sem a sigla (o formato antigo) vota na sigla mais comum da
    Família dela, e a sem nenhuma das duas não vota. Vence a sigla com mais peso; `por` diz de onde ela veio: "parecidas" (ao
    menos uma das que votaram nela tem a sigla no código) ou "familia" (só pela Família, que vai em `familia`). Sem parecida, ou
    sem voto, nada é sugerido (o PCM escolhe): sugerir sem base seria chutar. `parecidas`: as 3 mais parecidas (`codigo`,
    `nome`), o contexto que a tela mostra."""
    vazio = {"sigla": "", "por": "", "familia": "", "parecidas": []}
    ranking = _parecidas(nome, idx)
    if not ranking:
        return vazio
    votos: dict[str, dict] = {}
    for s, x in ranking[:PARECIDAS_VOTAM]:
        sigla, pelo_codigo = _sigla_do_codigo(x["codigo"]), True
        if sigla not in validas:
            sigla, pelo_codigo = _sigla_da_familia(idx, x["familia"], validas), False
        if not sigla:
            continue
        v = votos.setdefault(sigla, {"peso": 0.0, "pelo_codigo": False, "familia": x["familia"]})
        v["peso"] += s
        v["pelo_codigo"] = v["pelo_codigo"] or pelo_codigo
    parecidas = [{"codigo": x["codigo"], "nome": x["nome"]} for _, x in ranking[:PARECIDAS_NA_TELA]]
    if not votos:
        return dict(vazio, parecidas=parecidas)
    sigla = min(votos, key=lambda k: (-votos[k]["peso"], k))
    v = votos[sigla]
    return {"sigla": sigla, "por": "parecidas" if v["pelo_codigo"] else "familia",
            "familia": "" if v["pelo_codigo"] else v["familia"], "parecidas": parecidas}


# ── o Tipo e as Classificações sugeridos (12/11/2026, item 3 da 2ª rodada do Almoxarifado) ────────────────────────────
# O PCM: "se você conseguisse que eu colocasse pelo Nexus ou com base nos que já existem e são parecidos ele indicasse e
# colocasse automaticamente como sugestão". As parecidas são as da sigla (o catálogo do App, pelo nome), e o Tipo e as
# Classificações de cada uma vêm DA PEÇA NO FRACTTAL, pelo código (o mapa da lista de peças, `classificacao.mapa_guardado`): a
# "Curva ABC" do catálogo do App vem vazia para os Ranks do Fracttal ("2. Rank A"; o `_almox_curva` do App só aceita a letra
# sozinha, a revisão do item 3), e a Família do catálogo fica só como reserva do Tipo.
def _mais_votado(votos: dict) -> str:
    """O valor com mais peso (empate: o primeiro em ordem alfabética), ou vazio."""
    return min(votos, key=lambda k: (-votos[k], k)) if votos else ""


def _pela_chave(votos: dict, campo: str) -> tuple[str, str]:
    """(a chave vencedora, o texto que mais pesou nela): os votos somam pela `classificacao.chave` ("1.Crítico" e
    "1.Essencial" são o nível 1 e somam juntos; a revisão, M1), e a tela mostra o texto mais votado da chave que venceu. O texto
    sem chave (o "1.Avariado" no Rank) não vota."""
    por: dict[str, dict] = {}
    for texto, peso in votos.items():
        k = CL.chave(campo, texto)
        if k:
            g = por.setdefault(k, {"peso": 0.0, "textos": {}})
            g["peso"] += peso
            g["textos"][texto] = g["textos"].get(texto, 0.0) + peso
    if not por:
        return "", ""
    k = min(por, key=lambda c: (-por[c]["peso"], c))
    return k, _mais_votado(por[k]["textos"])


def _da_peca(mapa: dict | None, codigo) -> dict:
    return (mapa or {}).get("".join(_txt(codigo).split()).upper()) or {}


def grupos_por_tipo(mapa: dict | None) -> dict[str, dict[str, dict[str, int]]]:
    """{chave do Tipo: {campo: {texto: quantas peças}}} das Classificações 1 e 2 das peças do Fracttal: a reserva da
    `sugerir_classificacao` (a classificação mais comum no Tipo sugerido). Uma vez por tela."""
    out: dict = {}
    for g in (mapa or {}).values():
        k = CL.chave("tipo", g.get("tipo"))
        if not k:
            continue
        for campo in ("classificacao_1", "classificacao_2"):
            v = g.get(campo)
            if v:
                c = out.setdefault(k, {}).setdefault(campo, {})
                c[v] = c.get(v, 0) + 1
    return out


def sugerir_classificacao(nome, idx: dict, mapa: dict | None, por_tipo: dict | None = None) -> dict:
    """O Tipo, a Classificação 1 e a Classificação 2 sugeridos para a peça de nome `nome` (o que o técnico escreveu):
    `{"campos": {campo: {"valor", "chave", "por"}}, "tipo"}`, só com os campos que têm sugestão.

    As 5 mais parecidas (as da sigla, `_parecidas`) votam, cada uma com a sua semelhança, no Tipo e nas Classificações DA PEÇA
    NO FRACTTAL (`mapa`, pelo código; a Família do catálogo só quando o Fracttal não diz o Tipo); a chave mais votada vence
    (`_pela_chave`, `por` "parecidas"). A Classificação 1 ou a 2 sem voto vem da mais comum no Tipo sugerido, nas peças do
    Fracttal (`por_tipo`, `grupos_por_tipo`; `por` "tipo"). Sem parecida, nada é sugerido: chutar seria pior que deixar o PCM
    escolher."""
    votos: dict[str, dict] = {c: {} for c in CL.CAMPOS}
    for s, x in _parecidas(nome, idx)[:PARECIDAS_VOTAM]:
        g = _da_peca(mapa, x["codigo"])
        for campo, v in (("tipo", g.get("tipo") or x["familia"]), ("classificacao_1", g.get("classificacao_1")),
                         ("classificacao_2", g.get("classificacao_2"))):
            if v:
                votos[campo][v] = votos[campo].get(v, 0.0) + s
    campos = {}
    for campo, vs in votos.items():
        k, v = _pela_chave(vs, campo)
        if k:
            campos[campo] = {"valor": v, "chave": k, "por": "parecidas"}
    tipo = campos.get("tipo")
    if tipo:
        por_tipo = grupos_por_tipo(mapa) if por_tipo is None else por_tipo
        for campo in ("classificacao_1", "classificacao_2"):
            if campo not in campos:
                k, v = _pela_chave(dict((por_tipo.get(tipo["chave"]) or {}).get(campo) or {}), campo)
                if k:
                    campos[campo] = {"valor": v, "chave": k, "por": "tipo"}
    return {"campos": campos, "tipo": tipo["valor"] if tipo else ""}


def classificacao_da_boa(l: dict, catalogo: dict, mapa: dict | None) -> dict:
    """Na avariada sem cadastro, o Tipo e a Classificação 1 sugeridos são os da PEÇA BOA no Fracttal (o -AV é a mesma
    peça, avariada), pelo código dela (o do catálogo do App pelo ID e, sem ele, o Código da linha); a Família do catálogo é a
    reserva do Tipo. A Classificação 2 não se sugere: o Rank da boa não é o da avariada. O formato da `sugerir_classificacao`,
    com `por` "boa"."""
    iid = A.id_ou_vazio(l.get("ID do item"))
    boa = catalogo.get(iid) if iid else None
    codigo = _txt((boa or {}).get("codigo")) or avariados.codigo_da_linha(l)
    if boa is None:
        alvo = "".join(codigo.split()).upper()
        boa = next((v for v in catalogo.values() if alvo and "".join(_txt(v.get("codigo")).split()).upper() == alvo), None)
    g = _da_peca(mapa, codigo)
    campos = {}
    for campo, v in (("tipo", g.get("tipo") or _txt((boa or {}).get("familia"))), ("classificacao_1", g.get("classificacao_1"))):
        if v and CL.chave(campo, v):
            campos[campo] = {"valor": v, "chave": CL.chave(campo, v), "por": "boa"}
    return {"campos": campos, "tipo": campos.get("tipo", {}).get("valor", "")}


def sugestoes_de_classificacao(cfg, mapa: dict | None) -> dict[str, dict]:
    """{"<contagem>|<linha>": a sugestão} das pendências que cadastram (o achado e a avariada), para a ponte mandar junto
    das opções: o mapa das peças do Fracttal só existe lá (o login dele). O livro que não se lê agora não derruba as opções:
    sem sugestões."""
    try:
        return {f"{p['contagem_id']}|{p['chave_linha']}": p["classificacao"] for p in pendencias(cfg, mapa=mapa)
                if p["classificacao"] is not None and p["decisao"] is None}
    except (F.Recusada, visao.SemBanco, OSError):
        return {}


# ── o que o livro e o catálogo dizem ─────────────────────────────────────────────────────────────────────────────────
# o estado da lista das contagens (`leitura.ESTADOS`) como a curadoria o diz: a contagem aprovada, gravando ou gravada não se
# decide mais, nem a recusada nem a substituída
_DA_LEITURA = {"nova": "aberta", "revisada": "aberta", "recontagem_pedida": "recontagem", "substituida": "substituida",
               "cancelada": "cancelada", "concluida": "concluida",
               "gravando": "gravada", "gravada": "gravada", "gravada_com_conflitos": "gravada"}


def _estados(cfg, forcar: bool = False) -> tuple[dict, dict]:
    """({contagem_id: as linhas do livro das contagens}, {contagem_id: estado}). O estado diz se ainda se decide: `aberta`; ou
    `gravada` (a gravação feita ou começada), `recontagem` (recusada) e `substituida` (a mais nova do almoxarifado a substituiu).

    Pela leitura da lista das contagens (`leitura.ler`), a mesma regra das outras telas: o estado pelos eventos e a
    substituição só pelas contagens vivas e boas (`leitura._pode_substituir`). A curadoria tinha a conta dela, sem esse
    filtro: a contagem do futuro (o relógio do celular) ou fora do contrato sumia com as pendências da boa, que a lista ainda
    mostrava para aprovar (a revisão final de 27/10/2026). Sem o almoxarifado de teste, como as outras telas: até 27/10/2026
    ele aparecia só aqui, e uma decisão do PCM do servidor podia cair numa contagem da prova; a cópia de prova esvazia o
    `NEXUS_ALMOX_TESTE_IDS` para vê-lo. `forcar`: o livro do inventário relido agora (quem vai escrever)."""
    from . import leitura
    if forcar:
        F.ler(cfg, forcar=True)
    contagens = leitura.ler(cfg)["contagens"]
    return ({c["contagem_id"]: c["linhas"] for c in contagens},
            {c["contagem_id"]: _DA_LEITURA[c["estado"]] for c in contagens})


# por que a contagem não se decide mais: (como está agora, como já estava quando a decisão chegou ao fim)
_PORQUE = {"gravada": ("já foi gravada no Fracttal (ou a gravação já começou)",
                       "já tinha sido gravada no Fracttal (ou a gravação já tinha começado)"),
           "recontagem": ("foi recusada (recontagem pedida)", "já tinha sido recusada (recontagem pedida)"),
           "substituida": ("foi substituída por uma contagem mais nova do almoxarifado",
                           "já tinha sido substituída por uma contagem mais nova do almoxarifado"),
           "cancelada": ("foi cancelada pelo PCM", "já tinha sido cancelada pelo PCM"),
           "concluida": ("foi concluída sem alteração pelo PCM", "já tinha sido concluída sem alteração pelo PCM")}


FOI_GRAVAR = ("Esta contagem já foi para a gravação: o lote foi congelado na aprovação, e a decisão não entra mais nele. Faça "
             "uma nova contagem.")


def _foi_para_a_gravacao(cfg, contagem_id: str) -> bool:
    """A contagem já tem o controle da gravação (`gravacao.existe`)? Vale mesmo quando o livro ainda a mostra aberta: o
    `iniciar` cria o controle ANTES de registrar a aprovação no livro, e se o registro falhou no meio (o banco que não
    confirmou), a contagem segue "nova" nos eventos com o lote já congelado. O controle ilegível conta como existente (na
    dúvida, nada entra)."""
    from . import gravacao
    try:
        return gravacao.existe(cfg, contagem_id)
    except F.Recusada:
        return True


def contagens_abertas(cfg) -> dict[str, list[dict]]:
    """`{contagem_id: linhas}` das contagens que ainda não foram gravadas (nem recusadas nem substituídas). A mesma linha
    reenviada pela fila offline do App conta uma vez (`contas._unicas`)."""
    por, estado = _estados(cfg)
    return {cid: C._unicas(ls) for cid, ls in por.items() if estado[cid] == "aberta"}


def quantas_pendem(cfg) -> int:
    """Quantas linhas pedem decisão e ainda não têm (o número da Minha fila do Almoxarifado, 21/12/2026): a mesma regra das
    `pendencias`, sem montar os cartões (as fotos, as sugestões e o índice do catálogo, que só a tela da curadoria usa)."""
    decididas = _decisoes_do_livro(F.ler(cfg)[F.ABA_CURADORIA])
    return sum(1 for cid, linhas in contagens_abertas(cfg).items() for l in linhas
               if _eh_pendencia(l) and (cid, _id(l.get("ID da linha"))) not in decididas)


def _eh_pendencia(l: dict) -> bool:
    """A linha pede decisão: é do campo `fora_do_catalogo`, `identificar` ou `avariado` (a avariada que a leitura não levou ao
    -AV: a resolvida já chega como `item`), tem "ID da linha" e foi CONTADA (em branco, não há o que decidir: o achado em branco
    nem entra no lote). A avariada sem o ID E sem o Código da peça boa não é de peça nenhuma, como nas contas (a leitura põe
    o aviso do App na contagem). A avariada que não se resolveu porque o catálogo do App NÃO se leu agora (`_sem_catalogo`) não
    pede decisão enquanto ele não se lê: "não está no catálogo" seria falso, e a decisão vale mesmo depois de a linha se
    resolver (um "descartar" tomado agora venceria o -AV que existe). O ID "None" ou "nan" (o vazio do `sync-xlsx`) é sem ID
    (`almoxarifado.id_ou_vazio`)."""
    tipo = _txt(l.get("Tipo")).lower()
    return tipo in DECISOES_DO_TIPO and bool(_id(l.get("ID da linha"))) and A.contado(l.get("Contado")) is not None \
        and (tipo != "avariado" or ((bool(A.id_ou_vazio(l.get("ID do item"))) or bool(avariados.codigo_da_linha(l)))
                                    and not l.get("_sem_catalogo")))


def _decisoes_do_livro(linhas: list[dict]) -> dict:
    """{(contagem_id, chave_linha): a última decisão}: vale a mais nova pela hora gravada (a ordem do livro desempata)."""
    ultima: dict = {}
    for i, r in enumerate(linhas):
        k = (_txt(r.get("contagem_id")), _id(r.get("chave_linha")))
        marca = (_txt(r.get("decidida_em")), i)
        if k not in ultima or marca >= ultima[k][0]:
            ultima[k] = (marca, r)
    return {k: r for k, (_, r) in ultima.items()}


def decisoes(cfg, contagem_id: str) -> dict[str, dict]:
    """As decisões de uma contagem no formato da `contas.contado_efetivo` e da `contas.itens_do_lote`:
    `{ID da linha: {"decisao", "id_item", "codigo"}}` (o `codigo` é o da peça cadastrada)."""
    cid = _txt(contagem_id)
    return {chave: {"decisao": _txt(r.get("decisao")), "id_item": _id(r.get("id_item")), "codigo": _txt(r.get("codigo_criado"))}
            for (c, chave), r in _decisoes_do_livro(F.ler(cfg)[F.ABA_CURADORIA]).items() if c == cid}


def _catalogo() -> dict[str, dict] | None:
    """{id_item: {"codigo", "nome", "familia", "avariado"}} do catálogo do App (a varredura diária, a tela do Almoxarifado;
    `avariado` é a definição da casa, `regua.avariada`: o código -AV ou a marca do catálogo; a Família é a da sigla sugerida,
    `sugerir`, e a reserva do Tipo da classificação sugerida); None quando o saldo do App não chegou inteiro (número pela
    metade não vai para a tela, nem vira destino de peça). Sem a criticidade e a curva: a classificação sugerida sai das peças
    do Fracttal (a "Curva ABC" daqui vem vazia para os Ranks)."""
    from .. import almoxarifado
    d = almoxarifado.montar().dados or {}
    if d.get("estado") != "ok":
        return None
    return {_id(c.get("id")): {"codigo": _txt(c.get("codigo")), "nome": _txt(c.get("nome")), "familia": _txt(c.get("familia")),
                               "avariado": bool(c.get("avariado"))}
            for c in d.get("catalogo", [])}


def _usina_id(nome) -> int | None:
    """A usina do cadastro pelo nome que o Fracttal dá (a de-para; nunca o código). Sem ela, vazio."""
    lig = D.Ligador(visao._livro("cadastro_nexus", "usinas"), visao._livro("cadastro_nexus", "de_para"),
                    visao._livro("cadastro_nexus", "equipes"), {})
    uid = lig.usina_do_fracttal(nome)
    return int(uid) if uid else None


# ── as fotos ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def nome_da_foto(chave) -> str:
    """O nome (sem a extensão) da foto no disco: o SHA-1 da chave que o App pôs no livro. Qualquer chave cabe num nome de
    arquivo, e a chave nunca vira caminho."""
    return hashlib.sha1(_txt(chave).encode("utf-8")).hexdigest()[:24]


def _pasta_fotos(cfg) -> Path | None:
    try:
        return pasta_dados(cfg) / "almox_inventario" / "fotos"
    except RuntimeError:            # teste sem pasta de dados própria: não lê nem grava a de verdade
        return None


def foto(cfg, foto_id: str) -> bytes | None:
    """A foto do achado (JPEG), ou None. O nome tem de ser o de `nome_da_foto`: nada de caminho."""
    pasta = _pasta_fotos(cfg)
    if pasta is None or not _FOTO_ID.fullmatch(str(foto_id or "")):
        return None
    arq = pasta / f"{foto_id}.jpg"
    return arq.read_bytes() if arq.is_file() else None


def _tem_foto(cfg, chave) -> bool:
    return bool(_versao_da_foto(cfg, chave))


def _versao_da_foto(cfg, chave) -> str:
    """O instante do arquivo da foto (nanossegundos, em texto), ou "" sem a foto. Vai no endereço da tela (`?v=`): a mesma
    chave reenviada substitui a foto (o técnico a refez), e sem a versão o navegador mostraria a velha da cópia de 1 h
    (`Cache-Control: private, max-age=3600`; a revisão final de 31/10/2026)."""
    pasta = _pasta_fotos(cfg)
    if not _txt(chave) or pasta is None:
        return ""
    try:
        return str((pasta / f"{nome_da_foto(chave)}.jpg").stat().st_mtime_ns)
    except OSError:
        return ""


# ── fabricante, modelo e número de série (30/10/2026, itens 2 e 3 das melhorias) ────────────────────────────────────
# o rótulo da "Fotos dos dados" (`A.ROTULOS_FOTOS_DOS_DADOS`), a coluna do livro (que é também o rótulo da tela e da foto) e o
# rótulo curto do lembrete de completar no Fracttal; na ordem da tela
_DADOS_DA_PECA = (("fabricante", "Fabricante", "Fabricante"), ("modelo", "Modelo", "Modelo"),
                  ("serie", "Número de série", "Série"))
NAO_TEM = "não tem"
SEM_NUMERO = "sem número legível"       # o "n/a" da peça contada por unidade: a plaqueta não se lê (App v432)


def _dado(v) -> str:
    """O fabricante, o modelo ou o número de série como a tela os diz: o "n/a" do técnico (sem caixa) é "não tem" (ele olhou, e a
    peça não tem); o vazio e o "None" que o `sync-xlsx` escreve no vazio são vazio (o livro de hoje, sem a coluna, também)."""
    t = A.campo(v)
    return NAO_TEM if t.lower() == A.NA else t


def _os_dados(l: dict, separador: str) -> str:
    """Os três dados da linha que a peça tem (sem o "n/a" e o vazio), "Fabricante<separador>X · Modelo<separador>Y · Série<...>Z"."""
    partes = []
    for _, coluna, curto in _DADOS_DA_PECA:
        v = _dado(l.get(coluna))
        if v and v != NAO_TEM:
            partes.append(f"{curto}{separador}{' '.join(v.split())}")
    return " · ".join(partes)


def _sem_a_serie(l: dict) -> dict:
    return {k: v for k, v in l.items() if k != "Número de série"}


def descricao_dos_dados(l: dict) -> str:
    """"Fabricante: X · Modelo: Y · Série: Z", o que o cartão lembra de completar na tela do Fracttal depois de cadastrar (só
    os três dados: o Tipo e a Classificação que ficarem "sem", quem lembra é o quadro das seleções e o `completar_no_fracttal`).
    NÃO vai ao Fracttal pela API (revisão final de 31/10/2026): o `item_insert` não tem campo próprio para eles, e o `description` que ele tem é o de exibição
    ("<nome>    { CODE }" na resposta do passo 0), sem prova do que escrevê-lo faz. O "n/a" e o vazio saem; sem nenhum, vazio
    (e o cartão não lembra nada a mais)."""
    return _os_dados(l, ": ")


def completar_no_fracttal(l: dict, decisao: dict | None) -> str:
    """"Complete no Fracttal: Fabricante X · Modelo Y · Série Z · Tipo · Classificação 2", o lembrete da linha em "Já
    decididas" (a revisão final de 04/11/2026): o do cartão (`descricao_dos_dados`) some quando a linha é decidida, e a API não
    grava os três dados. Desde 12/11/2026 também o Tipo e as Classificações que o cadastro deixou "sem" (`decisao["grupos"]`,
    as descrições gravadas; sem o registro, a decisão de antes, os três: nada disso ia pela API). Só na peça CADASTRADA pela
    curadoria (as outras decisões não criaram peça a completar) e só com algo a completar."""
    if not decisao or _txt(decisao.get("decisao")) != "cadastrar":
        return ""
    if decisao.get("serial"):                   # a série vai ao Fracttal com a contagem: não há o que completar dela
        l = _sem_a_serie(l)
    partes = [p for p in (_os_dados(l, " "),) if p] + CL.faltam(decisao.get("grupos"))
    return f"Complete no Fracttal: {' · '.join(partes)}" if partes else ""


def _fotos_da_linha(cfg, l: dict) -> list[dict]:
    """As fotos do achado na ordem da tela: a da peça ("Foto") e as dos dados ("Fotos dos dados", `A.fotos_dos_dados`), só as que
    o App escreveu na linha (o dado "n/a" não tem foto). `tem`: a foto já chegou ao Nexus (ela vai depois da linha, pela fila
    offline do App; sem ela, a tela diz "foto ainda não chegou" ou, com o App de hoje, que não manda as fotos, "o App ainda não
    envia as fotos": `leitura.app_com_fotos`); `versao`: o instante do arquivo, para o endereço (`_versao_da_foto`)."""
    chaves = [("Peça", A.campo(l.get("Foto")))]
    dos_dados = A.fotos_dos_dados(l.get("Fotos dos dados"))
    chaves += [(coluna, dos_dados.get(rotulo_col, "")) for rotulo_col, coluna, _ in _DADOS_DA_PECA]
    out = []
    for rotulo, c in chaves:
        if c:
            versao = _versao_da_foto(cfg, c)
            out.append({"rotulo": rotulo, "foto_id": nome_da_foto(c), "tem": bool(versao), "versao": versao})
    return out


# o título de cada grupo de fotos na tela da contagem, pelo "Tipo" da linha do App
_TITULO_DO_TIPO = {"fora_do_catalogo": "Fora do catálogo", "vazio": "Almoxarifado vazio", "avariado": "Avariada",
                   "identificar": "Genérico a identificar", "item": "Peça"}


# O App v428 (17/12/2026, "inversor, NCU, RSU e TCU: campo obrigatório para serial number com foto, uma foto por ativo") e o
# v432 (25/12/2026, toda peça Rank A; o "n/a" é a plaqueta ilegível ou sem número, com a foto obrigatória):
# essas peças se contam por UNIDADE, uma linha `item`/`avariado` por unidade, com Contado 1, o "Número de série", a foto da
# PLAQUETA em "Fotos dos dados" (o rótulo serie) e a do EQUIPAMENTO, opcional, na "Foto". As contas somam as linhas da mesma
# peça; a tela das fotos diz a série de cada unidade e o que é cada foto.
_ROTULO_DA_UNIDADE = {"Peça": "Equipamento", "Número de série": "Plaqueta"}


def e_unidade(l: dict) -> bool:
    """A linha de UMA unidade de uma peça contada por série (o App v428): Tipo `item` (a avariada, depois do `avariados.resolver`,
    também chega `item`) ou `avariado`, com o "Número de série". Antes da v428 só a fora do catálogo e o genérico traziam série."""
    return _txt(l.get("Tipo")).lower() in ("item", "avariado") and bool(_dado(l.get("Número de série")))


AJUSTES_N = 100
_ROTULO_AJUSTE = {"nome": "nome", "fabricante": "fabricante", "modelo": "modelo"}


def texto_do_ajuste(ajuste: dict) -> str:
    """"nome → X; fabricante → Y", na ordem do contrato (`A.ROTULOS_AJUSTE`)."""
    return "; ".join(f"{_ROTULO_AJUSTE[r]} → {ajuste[r]}" for r in A.ROTULOS_AJUSTE if ajuste.get(r))


def ajustes_pedidos(cfg, contagens: list[dict], catalogo: dict | None = None, n: int = AJUSTES_N) -> list[dict]:
    """Os "Cadastro errado?" que os técnicos mandaram (03/12/2026, o App v401), da contagem mais nova para a mais velha: a peça,
    o almoxarifado e a usina, o que está errado e como deveria ser, a observação e a foto. O PCM corrige no Fracttal (o Nexus
    só mostra); a lista não depende de a contagem ainda estar aberta."""
    from . import leitura
    catalogo = catalogo or {}
    out = []
    for c in sorted(contagens or [], key=lambda x: str(x.get("enviada_em") or ""), reverse=True):
        for item, a in leitura.ajustes_da_contagem(c).items():
            meta = catalogo.get(item) or {}
            foto = None
            if a["foto"]:
                versao = _versao_da_foto(cfg, a["foto"])
                foto = {"foto_id": nome_da_foto(a["foto"]), "tem": bool(versao), "versao": versao}
            out.append({"codigo": a["codigo"] or meta.get("codigo", "") or item, "nome": meta.get("nome", ""),
                        "ajuste": texto_do_ajuste(a["ajuste"]), "obs": a["obs"], "foto": foto,
                        "almox": c.get("almox") or "", "usina": c.get("usina") or "",
                        "quando": _quando_txt(c.get("contada_em"))})
            if len(out) >= n:
                return out
    return out


def fotos_da_contagem(cfg, linhas: list[dict]) -> list[dict]:
    """As fotos que o técnico mandou numa contagem, uma entrada por linha do App que tem foto: `{"titulo", "fotos"}` (as de
    `_fotos_da_linha`). 01/12/2026: o App manda desde 04/11 a foto da peça fora do catálogo, as dos dados dela e a do
    almoxarifado vazio, e o Nexus só as mostrava na Curadoria, com a contagem aberta; depois de gravada, nenhuma tela as
    mostrava ("as fotos que o técnico tira na hora de fazer inventário não estão aparecendo")."""
    out = []
    for l in linhas or []:
        fotos = _fotos_da_linha(cfg, l)
        chave_ajuste = A.campo(l.get("Foto do ajuste"))
        if chave_ajuste:                # a placa ou etiqueta do "Cadastro errado?" (03/12/2026, o App v401)
            versao = _versao_da_foto(cfg, chave_ajuste)
            fotos.append({"rotulo": "Ajuste do cadastro", "foto_id": nome_da_foto(chave_ajuste), "tem": bool(versao),
                          "versao": versao})
        if not fotos:
            continue
        tipo = _txt(l.get("Tipo")).lower()
        if tipo == "item" and "_avariado_de" in l:
            tipo = "avariado"               # a avariada que o `avariados.resolver` levou ao -AV
        titulo = _TITULO_DO_TIPO.get(tipo, "Linha do App")
        detalhe = "" if tipo == "vazio" else (_txt(l.get("Descrição")) or _txt(l.get("Código")))
        if e_unidade(l):                    # a unidade (o App v428): a série no título, e o que é cada foto
            serie = " ".join(_dado(l.get("Número de série")).split())
            serie = SEM_NUMERO if serie == NAO_TEM else f"série {serie}"
            detalhe = f"{detalhe} · {serie}" if detalhe else serie
            for f in fotos:
                f["rotulo"] = _ROTULO_DA_UNIDADE.get(f["rotulo"], f["rotulo"])
        out.append({"titulo": f"{titulo}: {detalhe}" if detalhe else titulo, "fotos": fotos, "linha": _id(l.get("ID da linha"))})
    return out


def escrito(l: dict) -> str:
    """O que o técnico escreveu da peça: "Medidor de Energia · FABRICANTE · MODELO" (o "n/a" e o vazio saem)."""
    dados = (_dado(l.get(c)) for c in ("Descrição", "Fabricante", "Modelo"))
    return " · ".join(" ".join(d.split()) for d in dados if d and d != NAO_TEM)


def fotos_nas_pecas(itens: list[dict], linhas: list[dict], decididas: dict, grupos: list[dict], alvo: str = "") -> list[dict]:
    """Põe em cada peça da tabela "Peças contadas" as fotos dela (`fotos`, cada uma com a `legenda`) e marca a da linha `alvo`
    (de onde o "Abrir" do Nº de série veio). Devolve os `grupos` que não são de peça nenhuma da tabela (o almoxarifado vazio, o
    achado descartado). 25/12/2026, Levi: "quando vai para a contagem, não tem a foto do item": as fotos só apareciam numa
    lista à parte, longe da peça. A linha é da peça que o PCM decidiu (`decididas`, `leitura.curadoria_da`), da que espera a
    curadoria (`pendentes`) ou da que ela mesma diz, nesta ordem. A peça sem nome no catálogo (a cadastrada que saiu dele) ganha
    o que o técnico escreveu, como no Nº de série."""
    por_id, por_linha = {}, {}
    for x in itens:
        x["fotos"] = []
        if x.get("id_item"):
            por_id.setdefault(x["id_item"], x)
        for chave in x.get("pendentes") or []:
            por_linha[chave] = x
    for l in linhas or []:
        chave = _id(l.get("ID da linha"))
        dec = decididas.get(chave) or {}
        if chave in por_linha or _txt(dec.get("decisao")) == "descartar":
            continue
        x = por_id.get(_id(dec.get("id_item"))) or por_id.get(A.id_ou_vazio(l.get("ID do item")))
        if x:
            por_linha[chave] = x
            x["nome"] = x.get("nome") or escrito(l) or ("" if x.get("codigo") else _txt(l.get("_codigo_av") or l.get("Código")))
    alvo = _id(alvo)
    if alvo in por_linha:
        por_linha[alvo]["alvo"] = True
    sobra = []
    for g in grupos:
        x = por_linha.get(g["linha"])
        if x is None:
            sobra.append(g)
        else:
            x["fotos"] += [dict(f, legenda=f"{f['rotulo']} · {g['titulo']}") for f in g["fotos"]]
    return sobra


# ── as pendências ────────────────────────────────────────────────────────────────────────────────────────────────────
_BRT = timezone(timedelta(hours=-3))


def _quando_txt(iso) -> str:
    """"26/10, 10:00" (hora de Brasília) de uma hora ISO do livro; o que não é hora volta vazio."""
    try:
        d = E.instante(iso)
    except ValueError:
        return ""
    return d.astimezone(_BRT).strftime("%d/%m, %H:%M")


def _reservas_da_contagem(cfg, cid: str) -> dict:
    """As reservas de código desta contagem para a tela repetir os mesmos dados (`reserva` na pendência). Sem pasta de dados ou
    com o controle ilegível, vazio: quem decide encontra o erro de verdade ao cadastrar (`_ler_reservas`), a tela só não ajuda."""
    try:
        with _ARQUIVO.de(_arquivo_reserva(cfg, cid).name):
            return _ler_reservas(_arquivo_reserva(cfg, cid))
    except (F.Recusada, OSError):
        return {}


def pendencias(cfg, mapa: dict | None = None) -> list[dict]:
    """As linhas `fora_do_catalogo`, `identificar` e `avariado` das contagens que não foram gravadas, na ordem em que a
    contagem as trouxe (a mais antiga primeiro), cada uma com a foto e a decisão que já tem (`decisao`: None se pende).
    `contado` já é número. No genérico, o específico que o técnico escolheu vem com o código e o nome do catálogo do App
    (quando o catálogo veio). A `reserva` é o que uma tentativa anterior de cadastrar esta linha reservou (código, sigla, nome,
    unidade), ou None. Na avariada sem cadastro, `codigo_av` (o -AV que falta), `nome_av` e `unidade_av` são o cadastrar já
    preenchido (as marcas do `avariados.resolver`), e `av_repetido` diz que há mais de um item com aquele código no catálogo
    (sem cadastrar: o PCM escolhe pelo "é a peça X"); nas outras, vazios.

    Desde 30/10/2026 (itens 2 e 3): `fabricante`, `modelo` e `serie` (texto; o "n/a" do técnico vira "não tem"; sem a coluna,
    vazio), `lembrar_no_fracttal` (o que o cartão lembra de completar na tela do Fracttal, `descricao_dos_dados`: não vai pela
    API), `completar_no_fracttal` (o mesmo lembrete na linha de "Já decididas" da peça cadastrada, 04/11/2026) e `fotos`, a da
    peça e as dos dados na ordem da tela: `[{"rotulo": "Peça" | "Fabricante" | "Modelo" | "Número de
    série", "foto_id", "tem", "versao"}]` (`versao`: o instante do arquivo, que vai no endereço como `?v=`).
    O livro de hoje, sem as colunas novas, dá os três vazios e só a foto da peça: a tela de hoje.

    Desde 11/11/2026, `sugestao`: no achado fora do catálogo (o único que cadastra com sigla), a sigla sugerida pelo nome que o
    técnico escreveu e as peças parecidas do catálogo do App (`sugerir`); nos outros, None.

    Desde 12/11/2026, `classificacao`: o Tipo e as Classificações sugeridos para o cadastrar (`sugerir_classificacao` no achado;
    na avariada, os da peça boa, `classificacao_da_boa`), só com o `mapa` das peças do Fracttal (a ponte o tem; a página, não:
    ela recebe as sugestões junto das opções); no genérico e sem o mapa, None. E a decisão `cadastrar` traz em `grupos` as
    descrições do que foi ao Fracttal (o `dados` cifrado da decisão; None na decisão de antes, sem o registro)."""
    abertas = contagens_abertas(cfg)
    decididas = _decisoes_do_livro(F.ler(cfg)[F.ABA_CURADORIA])
    catalogo = _catalogo() or {}
    idx = indice(catalogo)                      # uma vez por tela: o peso das palavras é do catálogo inteiro
    por_tipo = grupos_por_tipo(mapa) if mapa is not None else None
    out = []
    for cid, linhas in sorted(abertas.items(), key=lambda kv: (_txt(kv[1][0].get("Contada em")), kv[0])):
        reservas = _reservas_da_contagem(cfg, cid)
        for l in linhas:
            if not _eh_pendencia(l):
                continue
            chave = _id(l.get("ID da linha"))
            d = decididas.get((cid, chave))
            if d is not None:
                d = dict(d, **_do_cadastro(cfg, d))
            como, tipo = _id(l.get("Identificado como")), _txt(l.get("Tipo")).lower()
            out.append({
                "contagem_id": cid, "chave_linha": chave, "tipo": _txt(l.get("Tipo")).lower(),
                "id_almox": _id(l.get("ID do almoxarifado")), "usina": _txt(l.get("Usina")),
                "contada_em": _txt(l.get("Contada em")), "contada_txt": _quando_txt(l.get("Contada em")), "contado": A.contado(l.get("Contado")),
                "descricao": _txt(l.get("Descrição")), "foto": _txt(l.get("Foto")),
                "foto_id": nome_da_foto(l.get("Foto")) if _txt(l.get("Foto")) else "",
                "tem_foto": _tem_foto(cfg, l.get("Foto")),
                "id_item": A.id_ou_vazio(l.get("ID do item")), "codigo": _txt(l.get("Código")),
                "identificado_como": como, "identificado_codigo": catalogo.get(como, {}).get("codigo", ""),
                "identificado_nome": catalogo.get(como, {}).get("nome", ""),
                "reserva": reservas.get(chave) if isinstance(reservas.get(chave), dict) else None,
                "codigo_av": _txt(l.get("_codigo_av")), "nome_av": _txt(l.get("_nome_av")),
                "unidade_av": _txt(l.get("_unidade_av")), "av_repetido": bool(l.get("_av_repetido")),
                "fabricante": _dado(l.get("Fabricante")), "modelo": _dado(l.get("Modelo")),
                "serie": _dado(l.get("Número de série")), "lembrar_no_fracttal": descricao_dos_dados(l),
                # o "Controlado por serial" (22/12/2026): as séries lidas, uma por linha, e o lembrete sem a série, que aí vai pela
                # contagem
                "series_lidas": "\n".join(C.series_do_texto(l.get("Número de série"))),
                "lembrar_com_serial": descricao_dos_dados(_sem_a_serie(l)),
                "completar_no_fracttal": completar_no_fracttal(l, d),
                "fotos": _fotos_da_linha(cfg, l),
                "sugestao": sugerir(l.get("Descrição"), idx, siglas(cfg, l.get("ID do almoxarifado")))
                if tipo == "fora_do_catalogo" else None,
                "classificacao": None if mapa is None else sugerir_classificacao(l.get("Descrição"), idx, mapa, por_tipo)
                if tipo == "fora_do_catalogo" else classificacao_da_boa(l, catalogo, mapa) if tipo == "avariado" else None,
                "decisao": None if d is None else {
                    "decisao": _txt(d.get("decisao")), "id_item": _id(d.get("id_item")),
                    "codigo_criado": _txt(d.get("codigo_criado")), "quando": _txt(d.get("decidida_em")),
                    "quando_txt": _quando_txt(d.get("decidida_em")), "grupos": d.get("grupos"),
                    "serial": bool(d.get("serial"))}})
    return out


def _do_cadastro(cfg, d: dict) -> dict:
    """O que o cadastro mandou ao Fracttal, do `dados` cifrado da decisão: `grupos`, as descrições do Tipo e das Classificações
    (`{campo: descrição}`), e `serial`, a peça "Controlado por serial" (22/12/2026). `grupos` None: a decisão que não é
    `cadastrar`, a de antes de 12/11/2026 (sem o registro) e o `dados` que não se abre (aí o lembrete pede os três, o que não
    engana)."""
    if _txt(d.get("decisao")) != "cadastrar" or not _txt(d.get("dados_cifrados")):
        return {"grupos": None, "serial": False}
    dados = F.decifrar(cfg, F.ABA_CURADORIA, d)
    g = dados.get("grupos")
    return {"grupos": g if isinstance(g, dict) else None, "serial": bool(dados.get("serial"))}


# ── o controle do cadastro: o código reservado antes de criar ───────────────────────────────────────────────────────
def _pasta_controle(cfg) -> Path:
    try:
        return pasta_dados(cfg) / "almox_inventario"
    except RuntimeError:
        raise F.Recusada("Este Nexus está em teste e sem pasta de dados própria: não cadastro peça, porque o controle do "
                         "código reservado precisa de onde ficar. Nada foi feito.") from None


def _arquivo_reserva(cfg, contagem_id: str) -> Path:
    """Um arquivo por contagem. O ID da contagem é opaco (o App o gera): o que não cabe num nome de arquivo vira o hash dele."""
    cid = _txt(contagem_id)
    seguro = re.sub(r"[^A-Za-z0-9_-]", "_", cid)
    nome = seguro if seguro == cid and len(cid) <= 60 else f"{seguro[:40]}_{hashlib.sha1(cid.encode()).hexdigest()[:10]}"
    return _pasta_controle(cfg) / f"curadoria_{nome}.json"


def _ler_reservas(arq: Path) -> dict:
    """{chave_linha: {"codigo", ...}}. Arquivo que não existe é vazio; o que existe e não se lê PARA tudo: ignorá-lo escolheria
    o código de novo, e a peça que a tentativa anterior criou ficaria duplicada."""
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as ex:
        raise F.Recusada(f"Não consegui ler o controle dos códigos reservados ({arq.name}): nada foi cadastrado, para não "
                         "criar a peça duas vezes.") from ex
    if not isinstance(d, dict):
        raise F.Recusada(f"O controle dos códigos reservados ({arq.name}) está num formato que não conheço: nada foi cadastrado.")
    return d


def _gravar_reservas(arq: Path, dados: dict) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(arq)


def _reservados(cfg, sigla: str) -> list[str]:
    """Os códigos da sigla que alguma contagem já reservou (a peça pode ter sido criada e ainda não aparecer na lista)."""
    pasta, prefixo = _pasta_controle(cfg), f"SP-{sigla}-".upper()
    codigos = []
    for arq in sorted(pasta.glob("curadoria_*.json")):
        for r in _ler_reservas(arq).values():
            c = _txt(r.get("codigo") if isinstance(r, dict) else "")
            if c.upper().startswith(prefixo):
                codigos.append(c)
    return codigos


# ── decidir ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _achar_a_linha(cfg, contagem_id: str, chave_linha: str) -> dict:
    """A linha do livro das contagens que se decide, se ela pede decisão e a contagem ainda está aberta; senão `ValueError`
    (pedido sem sentido) ou `Conflito` (a contagem já foi gravada, recusada ou substituída)."""
    por, estado = _estados(cfg, forcar=True)           # quem decide vai escrever: o que foi gravado agora vale
    cid = _txt(contagem_id)
    if cid not in por:
        raise ValueError(f"A contagem {cid[:30]!r} não está no livro das contagens do App.")
    if estado[cid] != "aberta":
        raise Conflito(f"Esta contagem {_PORQUE[estado[cid]][0]}: a decisão não muda o que já foi gravado. Faça uma nova "
                       "contagem.")
    if _foi_para_a_gravacao(cfg, cid):                 # antes do Fracttal: o cadastro nem cria a peça
        raise Conflito(FOI_GRAVAR)
    chave = _id(chave_linha)
    for l in C._unicas(por[cid]):
        if _id(l.get("ID da linha")) == chave:
            if l.get("_sem_catalogo"):
                raise F.Recusada(f"{SEM_CATALOGO}. Decidir por esta avariada agora poderia valer contra o -AV que já existe: "
                                 "nada foi feito.")
            if not _eh_pendencia(l):
                raise ValueError("Esta linha não pede decisão (é peça da lista, ou ninguém a contou).")
            return l
    raise ValueError(f"A linha {chave[:30]!r} não está na contagem {cid[:30]!r}.")


def _peca_do_catalogo(cfg, id_item, cadastradas: dict[str, str]) -> str:
    """O ID de uma peça que o PCM disse: tem de estar no catálogo do App ou ter sido cadastrada por aqui (a varredura diária
    ainda não a viu; `cadastradas` é {id_item: o código criado}). ID chutado não vira peça: as unidades iriam para um item que
    não existe."""
    alvo = _id(id_item)
    if not alvo:
        raise ValueError("Informe a peça (o código ou o ID dela no Fracttal).")
    if not alvo.isdigit():
        raise ValueError(f"Não achei a peça {alvo[:30]!r} no catálogo do Fracttal: use o código dela (como SP-CAB-004) ou o ID.")
    if alvo in cadastradas:
        return alvo
    catalogo = _catalogo()
    if catalogo is None:
        raise F.Recusada("Não consegui ler o catálogo de peças do App agora (os livros do almoxarifado não estão inteiros): "
                         "não decido para uma peça que não consigo conferir. Tente de novo em instantes.")
    if alvo not in catalogo:
        raise ValueError(f"A peça {alvo} não existe no catálogo do Fracttal.")
    return alvo


def _nome_igual(a, b) -> bool:
    """O mesmo nome de peça, sem ligar para a caixa nem para o espaço a mais."""
    return " ".join(_txt(a).split()).casefold() == " ".join(_txt(b).split()).casefold()


def _conferir_a_reserva(reserva: dict, sigla: str, nome: str, unidade: str, grupos: dict | None = None,
                        serial: bool = False) -> None:
    """A nova tentativa de uma linha que já reservou código tem de vir com os MESMOS dados: o código reservado é de uma peça com
    aquela sigla, aquele nome e aquela unidade, e uma tentativa com outros dados criaria, se a anterior não chegou ao Fracttal,
    uma peça diferente da que a pessoa pensa ter pedido, ou, se chegou, ligaria a decisão a uma peça com o nome errado. A
    página já volta preenchida com a reserva (`pendencias`, `reserva`). `Conflito`; nada vai ao Fracttal. Desde 12/11/2026 o
    Tipo e as Classificações também (`grupos`, `{campo: id}`): a peça criada pela tentativa anterior tem os dela, e a decisão
    registraria os desta. A reserva de antes, sem a chave `grupos`, não confere esse dado."""
    diferencas = []
    if _txt(reserva.get("sigla")) and _txt(reserva.get("sigla")).upper() != sigla:
        diferencas.append(f"a sigla ({_txt(reserva.get('sigla')).upper()}, e não {sigla})")
    if _txt(reserva.get("nome")) and not _nome_igual(reserva.get("nome"), nome):
        diferencas.append(f"o nome ({_txt(reserva.get('nome'))!r}, e não {nome!r})")
    if _txt(reserva.get("unidade")) and _txt(reserva.get("unidade")).upper() != unidade:
        diferencas.append(f"a unidade ({_txt(reserva.get('unidade')).lower()}, e não {unidade.lower()})")
    if isinstance(reserva.get("grupos"), dict) and reserva["grupos"] != (grupos or {}):
        diferencas.append("o Tipo ou a Classificação")
    if bool(reserva.get("serial")) != serial:            # a reserva de antes de 22/12/2026, sem a chave, criou sem o controle
        diferencas.append('o "Controlado por serial"')
    if diferencas:
        raise Conflito(f"Uma tentativa anterior desta linha já reservou o código {_txt(reserva.get('codigo'))}, e esta vem com "
                       f"outro dado: {'; '.join(diferencas)}. Repita com os dados da reserva (a página já vem preenchida com "
                       "eles): trocar agora poderia criar uma segunda peça. Nada foi enviado ao Fracttal.")


def _conferir_o_nome_da_peca(achada: dict, reserva: dict, codigo: str) -> None:
    """A peça que o código reservado achou no Fracttal tem de ser a que ESTA linha pediu: com outro nome, o código foi usado por
    outra pessoa depois da reserva, e ligar a decisão a ela juntaria as unidades achadas à peça dos outros. O nome que o
    Fracttal não diz (a linha da lista sem `field_1`) não prova diferença e não bloqueia. `Conflito`."""
    do_fracttal = _txt(achada.get("nome"))
    if do_fracttal and not _nome_igual(do_fracttal, reserva.get("nome")):
        raise Conflito(f"O código {codigo} existe no Fracttal com outro nome ({do_fracttal!r}; esta linha reservou "
                       f"{_txt(reserva.get('nome'))!r}): não é a peça criada pela tentativa anterior, e a decisão NÃO foi ligada "
                       "a ela. Decida de outro jeito (é a peça de tal código, ou descartar) ou confira o código na tela do "
                       "Fracttal.")


def _unidade_do_cadastro(unidade, da_boa="") -> str:
    """A unidade que vai ao Fracttal no cadastro: a que o PCM mandou ou, sem ela, a `da_boa` (a avariada sem cadastro); sem
    nenhuma, UNIDADE. A decisão `cadastrar` a guarda (a régua lê dela a unidade da peça que o catálogo do App ainda não traz)."""
    return (_txt(unidade) or _txt(da_boa)).upper() or "UNIDADE"


def _reserva_da_linha(cfg, contagem_id: str, chave: str) -> dict | None:
    """A reserva de uma tentativa anterior desta linha, ou None (sem pasta de dados, sem arquivo ou ilegível: o `_cadastrar`
    acha o erro de verdade)."""
    try:
        arq = _arquivo_reserva(cfg, contagem_id)
        with _ARQUIVO.de(arq.name):
            r = _ler_reservas(arq).get(chave)
    except (F.Recusada, OSError):
        return None
    return r if isinstance(r, dict) else None


def _ids_dos_grupos(grupos: dict | None) -> dict[str, str]:
    """`{campo: id}` dos grupos conferidos (`classificacao.conferir`): o que vai ao `criar_peca` e à reserva."""
    return {c: v["id"] for c, v in (grupos or {}).items()}


def _criar(estoque, codigo, nome, unidade, ids: dict, serial: bool = False) -> str:
    """O `criar_peca` com o Tipo, as Classificações e o serial só quando vieram (a assinatura de antes vale para quem não os
    manda)."""
    return str(estoque.criar_peca(codigo, nome, unidade, **({"grupos": ids} if ids else {}),
                                  **({"serial": True} if serial else {})))


SERIE_MAX = 80


def _series_da_peca(l: dict, texto) -> list[str]:
    """As séries que o PCM digitou para a peça "Controlado por serial": uma por unidade da linha, sem repetir. O Fracttal só
    fecha o ajuste assim (`gravacao.conflito_da_serie`): conferir aqui, com quem sabe a resposta, evita o conflito depois."""
    n = A.contado(l.get("Contado")) or 0
    series = C.series_do_texto(texto)
    if n != int(n):
        raise ValueError(f"A peça controlada por serial se conta por unidade inteira, e esta linha tem {fmt(n)}. "
                         "Nada foi enviado ao Fracttal.")
    if len(series) != n:
        raise ValueError(f"Informe um número de série por unidade, sem repetir: a contagem tem {int(n)} e vieram "
                         f"{len(series)}. Nada foi enviado ao Fracttal.")
    if any(len(s) > SERIE_MAX for s in series):
        raise ValueError(f"Um número de série passa de {SERIE_MAX} letras: ponha um por linha. Nada foi enviado ao Fracttal.")
    return series


def _cadastrar(cfg, contagem_id, chave, almox, sigla, nome, unidade, estoque, grupos=None,
               serial: bool = False) -> tuple[str, str, bool]:
    """Cria a peça no Fracttal sem duplicar. Devolve (id do item, código, criou agora).

    Linha SEM reserva: escolhe o próximo código da sigla (a lista do Fracttal e as reservas de todas as contagens), RESERVA-O no
    controle (com a sigla, o nome e a unidade pedidos) e só então cria. Linha COM reserva (uma tentativa anterior): confere que os
    dados são os mesmos (`_conferir_a_reserva`); se o código já existe no Fracttal, a peça foi criada e a resposta se perdeu:
    confere o nome (`_conferir_o_nome_da_peca`) e só devolve o ID, sem criar outra; se não existe, cria com o MESMO código.
    Sem a descrição: o fabricante, o modelo e a série não vão ao Fracttal (ver o cabeçalho). `grupos`: o Tipo e as
    Classificações já conferidos (`classificacao.conferir`), que vão no `criar_peca` e ficam na reserva."""
    sigla = _txt(sigla).upper()
    ids = _ids_dos_grupos(grupos)
    if sigla not in siglas(cfg, almox):
        raise ValueError(f"A sigla {sigla[:10]!r} não é uma das do catálogo ({', '.join(siglas(cfg, almox))}).")
    nome = " ".join(_txt(nome).split())
    if not nome or len(nome) > NOME_MAX:
        raise ValueError(f"Informe o nome da peça (até {NOME_MAX} letras).")
    unidade = _unidade_do_cadastro(unidade)
    if estoque is None:
        raise ValueError("Cadastrar fala com o Fracttal: é preciso o login do Fracttal de quem decide.")
    arq = _arquivo_reserva(cfg, contagem_id)
    with _ARQUIVO.de(arq.name):
        reserva = _ler_reservas(arq).get(chave)
    if isinstance(reserva, dict) and _txt(reserva.get("codigo")):
        codigo = _txt(reserva["codigo"])             # o código desta linha já foi escolhido numa tentativa anterior
        _conferir_a_reserva(reserva, sigla, nome, unidade, ids, serial)
        achada = estoque.peca(codigo)                # criou e perdeu a resposta? então só falta o ID
        if achada is not None:
            _conferir_o_nome_da_peca(achada, reserva, codigo)
            return achada["id"], codigo, False
    else:
        with _SIGLA.de(sigla):
            codigo = proximo_codigo(list(estoque.codigos(sigla)) + _reservados(cfg, sigla), sigla)
            with _ARQUIVO.de(arq.name):
                reservas = _ler_reservas(arq)
                reservas[chave] = {"codigo": codigo, "sigla": sigla, "nome": nome, "unidade": unidade, "grupos": ids,
                                   "grupos_desc": {c: v["descricao"] for c, v in (grupos or {}).items()}, "serial": serial,
                                   "reservado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
                _gravar_reservas(arq, reservas)      # ANTES de criar: se a resposta se perder, a nova tentativa sabe qual era
    try:
        return _criar(estoque, codigo, nome, unidade, ids, serial), codigo, True
    except E.Recusado:
        # o Fracttal recusou com todas as letras (o `success: false`): nada foi criado. A reserva sai, para a nova tentativa com
        # os dados corrigidos não ficar presa no "repita com os dados da reserva" (a revisão final de 27/10/2026). SÓ o
        # `Recusado`: o `ErroFracttal` sem corpo ou sem o id, a resposta perdida (rede) e o 429 NÃO soltam, porque a peça pode
        # ter sido criada; a reserva fica, e a nova tentativa a acha pelo código e confere o nome (`peca`). Soltar no "sem o
        # id" escolheria outro código e criaria uma 2ª peça no catálogo do cliente (a re-revisão de 27/10/2026)
        with _ARQUIVO.de(arq.name):
            reservas = _ler_reservas(arq)
            minha = reservas.get(chave)
            if isinstance(minha, dict) and _txt(minha.get("codigo")) == codigo:
                reservas.pop(chave)
                _gravar_reservas(arq, reservas)
        raise


def _e_a_peca_boa(l: dict, escolhida: str) -> bool:
    """O "é a peça X" de uma avariada que aponta a PRÓPRIA peça boa: as avariadas somariam ao estoque bom (o desenho: avariado
    nunca entra no bom). Pelo ID da boa; na linha sem o ID (o "None" do `sync-xlsx` inclusive: comparar com "None" deixava
    passar a boa), pelo Código dela contra o código de X no catálogo do App."""
    bom = A.id_ou_vazio(l.get("ID do item"))
    if bom:
        return _id(escolhida) == bom
    codigo = avariados.codigo_da_linha(l)
    if not codigo:
        return False
    de_x = ((_catalogo() or {}).get(_id(escolhida)) or {}).get("codigo", "")
    return "".join(_txt(de_x).split()).upper() == "".join(codigo.split()).upper()


def _e_avariada(id_item: str, cadastradas: dict[str, str]) -> bool:
    """A peça X do "é a peça X" de uma avariada é avariada (`regua.avariada`: o código com -AV no fim, ou a marca Avariado do
    catálogo)? Qualquer outra peça boa somaria as avariadas ao estoque bom dela (a revisão final de 31/10/2026: antes só a
    PRÓPRIA boa era recusada). Pelo catálogo do App ou, na peça cadastrada por aqui que a varredura ainda não viu, pelo código
    que a curadoria criou."""
    item = (_catalogo() or {}).get(id_item)
    if item:
        return regua.avariada(item.get("codigo"), item.get("avariado"))
    return regua.avariada(cadastradas.get(id_item, ""))


def _cadastrar_avariado(l: dict, nome, unidade, estoque, grupos=None) -> tuple[str, str, bool]:
    """O -AV da avariada sem cadastro, sem duplicar. Devolve (id do item, código, criou agora).

    O código é FIXO (`avariados.codigo_av` da peça boa, que o `resolver` deixou na linha): nunca o próximo `SP-<sigla>-NNN` (o
    que o cadastro do achado fora do catálogo escolhe), porque a casa reconhece a avariada pelo código (`regua.avariada`). Antes
    de criar, procura o código no Fracttal (`achar_peca`): achou, devolve o ID dele e não cria (outra contagem o cadastrou, ou
    a resposta do criar se perdeu, e a varredura do App ainda não o trouxe). O código fixo é a chave da nova tentativa, então a
    reserva em arquivo dos outros cadastros não é preciso; a trava por código faz duas contagens com a avariada da mesma boa
    procurarem e criarem uma de cada vez. O nome e a unidade são os que o PCM mandou ou, sem eles, os que a tela propõe (o
    padrão dos -AV e a unidade da boa). Sem a descrição, como no outro cadastro (ver o cabeçalho). `grupos`: o Tipo e as
    Classificações conferidos, só no -AV criado agora (o achado já tem os dele)."""
    codigo = _txt(l.get("_codigo_av"))
    if not codigo:
        raise ValueError("Esta avariada veio sem o código da peça boa: não há o -AV para cadastrar. Diga qual é a peça ou "
                         "descarte.")
    if l.get("_av_repetido"):
        # dois itens com o mesmo código no catálogo: o `achar_peca` escolheria um deles, que é o chute que o resolver evitou
        raise Conflito(f"Há mais de um item com o código {codigo} no catálogo: escolha pelo 'é a peça X'. Nada foi enviado ao "
                       "Fracttal.")
    nome = " ".join(_txt(nome or l.get("_nome_av")).split())
    if not nome or len(nome) > NOME_MAX:
        raise ValueError(f"Informe o nome da peça (até {NOME_MAX} letras).")
    unidade = _unidade_do_cadastro(unidade, l.get("_unidade_av"))
    if estoque is None:
        raise ValueError("Cadastrar fala com o Fracttal: é preciso o login do Fracttal de quem decide.")
    with _CODIGO_AV.de(codigo.upper()):
        achada = estoque.achar_peca(codigo)
        if achada:
            return str(achada), codigo, False
        return _criar(estoque, codigo, nome, unidade, _ids_dos_grupos(grupos)), codigo, True


def decidir(cfg, contagem_id: str, chave_linha: str, decisao: str, *, id_item: str | None = None, sigla: str | None = None,
            nome: str | None = None, unidade: str | None = None, motivo: str | None = None,
            estoque: E.Estoque | None = None, pessoa: dict | None, grupos: dict | None = None, opcoes_grupos=None,
            serial: bool = False, series: str | None = None) -> dict:
    """Registra a decisão do PCM sobre uma linha da contagem e devolve `{"decisao", "id_item", "codigo", "criada", "texto"}`.

    - `cadastrar` (achado fora do catálogo): cria a peça (`estoque.criar_peca`, no login de quem decide) com `sigla`, `nome` e
      `unidade`, e grava a decisão com o ID e o código criados. Na avariada sem cadastro, o código é o -AV fixo (a `sigla` não
      conta; `nome` e `unidade` vazios são os que a tela propõe), e o -AV que já existe no Fracttal vira `e_a_peca` com o ID
      dele, sem criar (`_cadastrar_avariado`);
    - `e_a_peca` (achado e avariada): `id_item` é a peça do catálogo a que as unidades pertencem;
    - `confirmar` (genérico): `id_item` é o específico (sem ele, o que o técnico escolheu);
    - `descartar` (achado): `motivo` obrigatório, cifrado.
    `motivo` também vai (cifrado) nas outras decisões, quando vem. No `cadastrar`, `grupos` (12/11/2026) é o Tipo e as
    Classificações que a página mandou (`{campo: id}`, o vazio é "sem"), conferidos contra `opcoes_grupos` (as opções do
    Fracttal, `classificacao.guardadas`, ou a função que as dá) antes de qualquer pedido: o id que não está nelas é
    `ValueError`. Só os que vieram vão ao `criar_peca`, e a decisão guarda as descrições (`dados["grupos"]`, cifrado). `grupos`
    None (a página que não teve as opções e não mandou os campos) repete os da reserva de uma tentativa anterior, se houver.
    `serial` (22/12/2026, só no achado): a peça nasce "Controlado por serial", e `series` é o texto com uma série por unidade
    (`_series_da_peca`), que a decisão guarda (`dados["series"]`, cifrado) e a gravação da contagem lança.

    `ValueError`: o pedido não faz sentido (nada foi feito). `Conflito`: a linha já foi decidida ou a contagem já não está
    aberta. `Recusada`: o livro (ou o controle do código) não deixou. O Fracttal levanta `Limite`, `SemLogin` e `ErroFracttal`.
    A decisão de uma linha é uma só: a 2ª é recusada, e o Fracttal nem é chamado."""
    if decisao not in F.DECISOES_CURADORIA:
        raise ValueError(f"Decisão que a curadoria não conhece: {str(decisao)[:20]!r}.")
    cid, chave = _txt(contagem_id), _id(chave_linha)
    motivo = " ".join(_txt(motivo).split())
    if len(motivo) > MOTIVO_MAX:
        raise ValueError(f"O motivo passa de {MOTIVO_MAX} letras.")
    with _LINHA.de((cid, chave)):
        l = _achar_a_linha(cfg, cid, chave)
        tipo = _txt(l.get("Tipo")).lower()
        if decisao not in DECISOES_DO_TIPO[tipo]:
            raise ValueError(f"A decisão {decisao!r} não é para esta linha ({_O_QUE_E[tipo]}): "
                             f"aqui vale {' ou '.join(DECISOES_DO_TIPO[tipo])}.")
        livro = F.ler(cfg, forcar=True)
        if (cid, chave) in _decisoes_do_livro(livro[F.ABA_CURADORIA]):
            raise Conflito("Nada foi feito: esta linha já foi decidida (por outra pessoa do PCM, ou num clique anterior). "
                           "Uma linha decidida não se decide de novo.")
        if decisao == "descartar" and not motivo:
            raise ValueError("Descartar pede o motivo (fica cifrado, na auditoria).")
        almox = _id(l.get("ID do almoxarifado"))
        cadastradas = {_id(r.get("id_item")): _txt(r.get("codigo_criado")) for r in livro[F.ABA_CURADORIA]
                       if _txt(r.get("decisao")) == "cadastrar" and _id(r.get("id_item"))}
        codigo, criada, texto, escolhidos, reserva = "", False, "", {}, None
        serial = bool(serial) and decisao == "cadastrar" and tipo != "avariado"     # a avariada (-AV) segue sem o controle
        as_series = _series_da_peca(l, series) if serial else []
        if decisao == "cadastrar":
            reserva = _reserva_da_linha(cfg, cid, chave) if tipo != "avariado" else None
            if grupos is None and isinstance(reserva, dict) and isinstance(reserva.get("grupos"), dict):
                # a página sem as opções (o Fracttal instável) não manda os campos: repete os da tentativa anterior (a revisão, M3;
                # pedir à pessoa os mesmos dados sem ela poder vê-los dava um 409 que enganava)
                escolhidos = {c: {"id": i, "descricao": (reserva.get("grupos_desc") or {}).get(c, "")}
                              for c, i in reserva["grupos"].items()}
            else:
                escolhidos = CL.conferir(grupos, opcoes_grupos)  # antes do Fracttal: o id chutado nem vai
        if decisao == "cadastrar" and tipo == "avariado":
            id_final, codigo, criada = _cadastrar_avariado(l, nome, unidade, estoque, escolhidos)
            if criada:
                texto = f"Peça avariada cadastrada no Fracttal: {codigo}. As unidades avariadas contam nela nesta contagem."
            else:
                # o -AV já existia (outra contagem o cadastrou, ou o criar perdeu a resposta): nada foi criado agora, e a
                # decisão é "é a peça" com aquele ID; o código vai só para a auditoria (`codigo_criado` é o que se criou)
                decisao = "e_a_peca"
                texto = (f"A peça {codigo} já existe no Fracttal: as unidades avariadas contam nela nesta contagem, sem "
                         "criar outra.")
        elif decisao == "cadastrar":
            id_final, codigo, criada = _cadastrar(cfg, cid, chave, almox, sigla, nome, unidade, estoque, escolhidos,
                                                  serial)
            texto = (f"Peça cadastrada no Fracttal: {codigo}{', controlada por serial' if serial else ''}." if criada else
                     f"A peça {codigo} já estava no Fracttal (a tentativa anterior a criou): usei ela, sem criar outra.")
            if not criada and isinstance(reserva, dict) and "grupos" not in reserva:
                # a reserva de antes de 12/11/2026 (sem a chave): a peça achada foi criada sem o Tipo e as Classificações, e
                # registrar os desta tentativa seria um fato falso (a revisão, M4)
                escolhidos = {}
        elif decisao == "descartar":
            id_final = ""
            texto = ("Avariadas descartadas: não entram na contagem." if tipo == "avariado"
                     else "Achado descartado: não entra na contagem.")
        else:
            escolhida = _id(id_item) or (_id(l.get("Identificado como")) if decisao == "confirmar" else "")
            if not escolhida:
                raise ValueError("Informe qual é a peça: o técnico não disse qual era o específico.")
            if tipo == "avariado" and _e_a_peca_boa(l, escolhida):
                raise ValueError("As avariadas não entram na peça boa: escolha o -AV (o código da boa com -AV no fim), ou "
                                 "cadastre-o.")
            id_final = _peca_do_catalogo(cfg, escolhida, cadastradas)
            if tipo == "avariado" and not _e_avariada(id_final, cadastradas):
                raise ValueError("As avariadas só entram numa peça avariada (-AV): escolha o -AV da peça (o código dela com -AV "
                                 "no fim, ou a marcada como avariada no catálogo), ou cadastre-o.")
            texto = ("As unidades saem do genérico e entram na peça escolhida." if decisao == "confirmar"
                     else "As unidades avariadas contam como unidades dessa peça nesta contagem." if tipo == "avariado"
                     else "As unidades achadas contam como unidades dessa peça nesta contagem.")
        if decisao == "cadastrar" and CL.faltam(escolhidos):
            # o lembrete fica só para o que o PCM deixou "sem" (o -AV que já existia virou "é a peça": nada a completar)
            texto += f" Complete no Fracttal: {_em_lista(CL.faltam(escolhidos))}."
        usina = _usina_id(_txt(l.get("Usina")))
        quem_ = quem.colunas(cfg, pessoa)
        # a vez da contagem (`travas.CONTAGEM`) da conferência até a escrita: a aprovação que está lendo o lote termina antes, e
        # a decisão que chegou no meio dela é recusada aqui, em vez de gravada e ignorada pelo lote já montado (27/10/2026)
        with travas.CONTAGEM.de(cid):
            # a contagem pode ter sido gravada (ou recusada, ou substituída) enquanto o catálogo era paginado e a peça criada:
            # a decisão só vale para o lote de uma contagem ainda aberta. O estado vem do livro de AGORA, logo antes de escrever
            estado_agora = _estados(cfg, forcar=True)[1].get(cid)
            if estado_agora == "aberta" and _foi_para_a_gravacao(cfg, cid):
                estado_agora = "gravada"                 # o controle da gravação existe: o lote já foi congelado
            if estado_agora != "aberta":
                ja = _PORQUE.get(estado_agora, ("deixou de estar aberta", "já tinha deixado de estar aberta"))[1]
                if decisao == "cadastrar" and codigo:
                    # a avariada não reserva código: o -AV é fixo, e a nova contagem o acha pelo código no Fracttal
                    guarda = ("a próxima avariada desta peça o acha pelo código, sem criar outro" if tipo == "avariado"
                              else "o código continua reservado nesta linha")
                    raise Conflito(f"A peça {codigo} foi criada no Fracttal, mas a contagem {ja}: a decisão não foi registrada, "
                                   f"e {guarda}. Faça uma nova contagem.")
                raise Conflito(f"Esta contagem {ja} enquanto você decidia: a decisão não foi registrada. Faça uma nova "
                               "contagem.")
            # `codigo_criado` é o que esta decisão criou no Fracttal; o -AV achado (a avariada que virou "é a peça") vai só no
            # `codigo` do evento da auditoria
            linha = {"contagem_id": cid, "chave_linha": chave, "decisao": decisao, "id_item": id_final or None,
                     "codigo_criado": (codigo or None) if decisao == "cadastrar" else None, "id_almoxarifado": almox,
                     "usina_id": usina,
                     "usina_ligada_por": F.USINA_LIGADA_POR[0] if usina else None, **quem_}
            # a unidade da peça criada (a re-revisão de 11/11/2026): até a varredura seguinte do App, o catálogo não a traz, e a
            # régua a lê daqui (sem ela, o acordado decimal em METRO da peça nova era recusado)
            dados = {"motivo": motivo} if motivo else {}
            if decisao == "cadastrar":
                dados["unidade"] = _unidade_do_cadastro(unidade, l.get("_unidade_av") if tipo == "avariado" else "")
                # o Tipo e as Classificações que foram ao Fracttal, pelas descrições (12/11/2026): "Já decididas" lembra de
                # completar só o que ficou "sem" (`completar_no_fracttal`; sem a chave, os três); cifrado com a unidade
                if escolhidos:
                    dados["grupos"] = {c: v["descricao"] for c, v in escolhidos.items()}
                if serial:
                    dados.update(serial=True, series=as_series)
            if dados:
                linha["dados"] = dados
            F.acrescentar(cfg, F.ABA_CURADORIA, [linha])
            try:
                F.acrescentar(cfg, F.ABA_EVENTO, [{
                    "tipo": "curadoria", "contagem_id": cid, "id_almoxarifado": almox, "id_item": id_final or None,
                    "codigo": codigo or None, "usina_id": usina,
                    "usina_ligada_por": F.USINA_LIGADA_POR[0] if usina else None, **quem_}])
            except F.Recusada as ex:
                raise F.Recusada(f"A decisão ficou registrada, mas não consegui anotá-la na auditoria ({ex}).") from ex
    return {"decisao": decisao, "id_item": id_final, "codigo": codigo, "criada": criada, "texto": texto}


def _em_lista(itens: list[str]) -> str:
    """"A", "A e B", "A, B e C"."""
    return itens[0] if len(itens) == 1 else f"{', '.join(itens[:-1])} e {itens[-1]}"


# ── as telas ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _peca_pelo_codigo_ou_id(texto) -> str:
    """O PCM conhece o código da peça (SP-CAB-004), não o ID: aceita o código (sem caixa) ou o ID, e devolve o ID. O que não
    está no catálogo volta como veio, e o `decidir` o recusa com o motivo."""
    t = _txt(texto)
    catalogo = _catalogo() or {}
    por_codigo = {v["codigo"].upper(): i for i, v in catalogo.items() if v["codigo"]}
    return por_codigo.get(t.upper(), t)


def _pagina(*, erro: str = "", status: int = 200):
    cfg = current_app.config
    erro_livro, lista = "", []
    try:
        lista = pendencias(cfg)
    except F.Recusada as ex:
        erro_livro = str(ex)
    except (visao.SemBanco, OSError) as ex:
        erro_livro = f"Não consegui ler as contagens no banco ({type(ex).__name__}): tente de novo em instantes."
    catalogo = _catalogo() or {}
    try:
        sem_catalogo = not erro_livro and not leitura.catalogo_lido()
        # a foto que falta diz o que o App faz (04/11/2026): o de hoje NÃO manda as fotos, e "ainda não chegou" prometia
        app_com_fotos = leitura.app_com_fotos()
    except (F.Recusada, visao.SemBanco, OSError):
        sem_catalogo = app_com_fotos = False     # o erro de leitura do livro do App já está na tela
    aviso = session.pop("pcm_curadoria_aviso", None) if status == 200 else None
    pode = telas.pode_programar()
    if not pode:
        # o que o técnico escreveu e a foto dele são de quem decide (podem mostrar gente, placa de equipamento, o que estiver à
        # volta): quem só olha vê que há um achado, a quantidade e a usina. Os dados da peça (fabricante, modelo, série) e as
        # fotos deles também (30/10/2026), como a descrição, e o lembrete de completá-los da peça já cadastrada (04/11/2026)
        # e a sigla e a classificação sugeridas (11 e 12/11/2026), que saem do que o técnico escreveu
        lista = [dict(p, descricao="", foto="", foto_id="", tem_foto=False, reserva=None, fabricante="", modelo="", serie="",
                      lembrar_no_fracttal="", series_lidas="", lembrar_com_serial="", completar_no_fracttal="", fotos=[], sugestao=None, classificacao=None)
                 for p in lista]
    pendentes = [p for p in lista if p["decisao"] is None]
    # a barra de cliente e usina e os números que filtram (22/12/2026); a busca só leva o que quem abriu pode ver (a `lista`)
    FL.marcar(cfg, pendentes)
    f_barra, tipo = FL.barra(request.args, pendentes), _txt(request.args.get("tipo"))
    tipo = tipo if tipo in DECISOES_DO_TIPO else ""
    for p in pendentes:
        p["busca"] = norm(" ".join((p["descricao"], p["codigo"], p["codigo_av"], p["identificado_codigo"], p["usina"], p["f_usina"])))
        p["oculta"] = not FL.passa(p, f_barra) or (bool(tipo) and p["tipo"] != tipo)
    # os "Cadastro errado?" do App (03/12/2026): só para quem decide, como a descrição e as fotos dos achados
    try:
        ajustes = ajustes_pedidos(cfg, leitura.ler(cfg)["contagens"], catalogo) if pode and not erro_livro else []
    except (F.Recusada, visao.SemBanco, OSError):
        ajustes = []
    resp = render_template(
        "pcm/inventario_curadoria.html", ajustes=ajustes, pendentes=pendentes, decididas=[p for p in lista if p["decisao"] is not None],
        f_barra=f_barra, tipo=tipo, siglas_de=lambda almox: siglas(cfg, almox), unidades=UNIDADES, fmt=fmt, pode=pode, ok=aviso or "",
        erro=erro, erro_livro=erro_livro, sem_catalogo=sem_catalogo, app_com_fotos=app_com_fotos,
        pecas=sorted(((v["codigo"], v["nome"]) for v in catalogo.values() if v["codigo"])),
        # o Tipo e as Classificações (12/11/2026): as opções vêm pela ponte (o login do Fracttal); quem entrou pela senha de
        # administrador não é uma pessoa, não cadastra, e a tela já diz que eles ficam para o Fracttal
        campos_grupo=[(c, CL.ROTULO[c]) for c in CL.CAMPOS], com_pessoa=bool(_txt(quem.do_pedido().get("email"))))
    return resp, status


def registrar(bp) -> None:
    @bp.route("/pecas/inventario/curadoria", endpoint="inventario_curadoria")
    def curadoria_tela():
        return _pagina()

    @bp.route("/pecas/inventario/curadoria/foto/<foto_id>.jpg", endpoint="inventario_curadoria_foto")
    def curadoria_foto(foto_id):
        """A foto do achado, só para quem decide (`pode_programar`: administrador e setor PCM; quem só vê a tela não a vê). O portão de
        login e o da tela valem; não é rota pública. `?mini=1` é a miniatura de 160 px do cartão (`fotos_app.mini`); sem ele, a
        inteira, que a caixa da foto carrega só ao abrir."""
        from . import fotos_app
        if not telas.pode_programar():
            abort(403)
        dados = (fotos_app.mini if request.args.get("mini") else foto)(current_app.config, foto_id)
        if dados is None:
            abort(404)
        return Response(dados, mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    @bp.route("/pecas/inventario/foto", methods=["POST"], endpoint="inventario_foto_receber")
    def inventario_foto_receber():
        """O App envia cada foto do inventário (a "Foto" da peça e as do fabricante, do modelo e do número de série; 30/10/2026,
        `fotos_app.py`). Sem sessão: vale a assinatura HMAC (`fotos_app.receber`), e o portão de login deixa só o POST passar
        (`auth.ROTAS_PUBLICAS`). Como o precedente do PCM (`telas.motivo_do_app`), sem a régua de origem (`_de_outro_site`) e sem
        o CSRF das telas: o pedido vem do App, de outra origem e sem cookie, e quem prova que é o App é a assinatura.

        O corpo tem teto POR PEDIDO, posto antes de tocar no `request.files` (`fotos_app.TETO_DO_PEDIDO`: os 8 MB da foto mais 64 KB
        para os campos e o envelope do multipart; o precedente é a sugestão da casca): o pedido que declara mais é recusado sem
        ser lido, e o sem tamanho declarado para no teto; os dois viram o JSON do contrato (400), não o 413 em HTML. Dentro do
        teto, o Werkzeug já pôs o multipart no disco temporário quando a rota lê o arquivo, e o `receber` confere os 8 MB da foto
        (a revisão final de 31/10/2026: a nota antiga dizia que a foto grande era recusada sem ser lida, e não era)."""
        from . import fotos_app
        request.max_content_length = fotos_app.TETO_DO_PEDIDO
        try:
            arq = request.files.get("foto")
            chave, ts, sig = request.form.get("chave"), request.form.get("ts"), request.form.get("assinatura")
            dados = arq.read(fotos_app.TAMANHO_MAX + 1) if arq else b""
        except RequestEntityTooLarge:
            status, msg = 400, fotos_app.CORPO_GRANDE
        else:
            status, msg = fotos_app.receber(current_app.config, chave, ts, sig, dados)
        if status != 200:
            # a integração com o App acha a chave errada ou o relógio adiantado por aqui (sem a assinatura: `registrar_recusa`)
            fotos_app.registrar_recusa(status, msg)
        return jsonify({"ok": status == 200, "mensagem": msg}), status

    @bp.route("/pecas/inventario/curadoria/decidir", methods=["POST"], endpoint="inventario_curadoria_decidir")
    def curadoria_decidir():
        """Decide uma linha: "é a peça X", confirmar o genérico ou descartar. Só administrador e setor PCM (`pode_programar`).
        São decisões do Nexus, que só gravam no livro. **Cadastrar não passa por aqui**: ele cria a peça no Fracttal com o
        login de quem decide, e esse login (o cookie `os_sessao`) só chega às rotas debaixo de /os: o cadastro roda na ponte
        `/os/_nexus/inventario/curadoria/cadastrar` (`ponte_os.py`)."""
        if not telas.pode_programar() or telas._de_outro_site():
            abort(403)
        f = request.form
        decisao = _txt(f.get("decisao"))
        try:
            if decisao == "cadastrar":
                raise ValueError("Cadastrar fala com o Fracttal e roda pela ponte do login do Fracttal "
                                 "(/os/_nexus/inventario/curadoria/cadastrar), não por esta rota. Nada foi feito.")
            r = decidir(current_app.config, _txt(f.get("contagem")), _txt(f.get("linha")), decisao,
                        id_item=_peca_pelo_codigo_ou_id(f.get("peca")) if f.get("peca") else None, motivo=f.get("motivo"),
                        pessoa=quem.do_pedido())
        except (ValueError, OSError) as ex:
            status, texto = erros.resposta(ex)
            return _pagina(erro=texto, status=status)
        session["pcm_curadoria_aviso"] = r["texto"]
        return redirect(na_raiz("/t/pcm/pecas/inventario/curadoria"), code=303)
