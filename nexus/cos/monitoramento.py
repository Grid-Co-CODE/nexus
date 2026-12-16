"""O Monitoramento do COS (09/11/2026): a geração em kW ao vivo e a curva do dia de cada usina com logger (SCADA Grid) e
do SunOP.

O dono: "geração em kw ao vivo com a curva de cada usina atualizando constantemente, somente as que tem logger e as que
são sunop, as da plataforma. Ignora esse monitoramento que já existe no nexus" (a Performance › Tempo real, que é a
Plataforma de Performance, outra fonte).

Nada aqui é regra de geração: o kW, a situação, o frescor e a curva vêm prontos da Ronda COS (o mesmo cartão da tela de
monitoramento de lá, pelo Andamento: `andamento.ler_geracao` e `andamento.ler_curvas`). Daqui são só os filtros, as
contas da faixa e o desenho da curva (o caminho do SVG), que é puro e testável sem Flask.
"""
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, urlencode

from . import andamento as AND

# A situação do cartão (a `chave` da Ronda COS, `ChaveSituacaoScada`) no grupo do filtro e no tom da casa. STANDBY é o
# inversor dormindo de noite ou sem sol: não é falha. A chave que o Nexus não conhece cai em "outras", neutra, com o
# texto que a Ronda COS mandou.
SITUACOES = {
    "GERANDO": ("gerando", "ok"),
    "PAROU": ("parada", "critico"),
    "SEM_COMUNICACAO": ("sem_comunicacao", "alerta"),
    "SEM_INVERSOR": ("outras", "neutro"),
    "STANDBY": ("outras", "neutro"),
}
GRUPOS = {
    "gerando": "Gerando",
    "parada": "Parada",
    "inversor": "Inversor desligado",
    "sem_comunicacao": "Sem comunicação",
    "outras": "Outras",
}
# A parada e a sem comunicação primeiro: o operador olha o que caiu antes do que gera.
# O INVERSOR DESLIGADO (15/12/2026; o dono: "em casos em que existe 1 inversor desligado, o card não sobe pro topo, é
# essencial que tenha isso, assim como alarme do desligamento"): a usina gerando com um inversor parado tem a situação
# GERANDO, e descia junto das que geram. É o ALARME da Ronda COS (`alarme`, na linha do Andamento) que separa: ele já tem a
# persistência, o ciclo do código 39 no amanhecer e a guarda da noite, e o Nexus não refaz a regra. Vem logo depois da
# parada, em vermelho, antes da sem comunicação: as duas vermelhas são geração que se mediu perdida.
_ORDEM_DO_GRUPO = {"parada": 0, "inversor": 1, "sem_comunicacao": 2, "outras": 3, "gerando": 4}
# As usinas com logger que a Ronda COS não liga a cliente nenhum: no catálogo do SCADA dela (scada.ponte.ts) estão com
# `usina_code: null`, sem usina no cadastro por serem da operação assistida, e o Andamento não chuta cliente. Saíam no
# grupo "(sem cliente)" com 3,2 MW. O dono, 12/11/2026: "é THOPEN - Operação Assistida" (na Plataforma de Performance a
# Nova Iguaçu e a Areia Branca são das assistidas da Thopen, `disp_comentarios.ASSISTIDAS`). Pelo id do cartão, que é o
# do catálogo e não muda. ⚠ O certo é a Ronda COS mandar o cliente; quando mandar, o dela vale e isto não é usado.
CLIENTE_DA_ASSISTIDA = "Thopen - Operação Assistida"
CLIENTE_SEM_CADASTRO = {"scada-noig": CLIENTE_DA_ASSISTIDA, "scada-noigb": CLIENTE_DA_ASSISTIDA,      # Nova Iguaçu 2.1 e 2.2
                        "scada-arbr": CLIENTE_DA_ASSISTIDA, "scada-arbrb": CLIENTE_DA_ASSISTIDA}      # Areia Branca 1.1 e 1.2
BUSCA_MAX = 80
# O selo da fonte no cartão, pelo `fonte` da linha da Ronda COS. 30/11/2026: as usinas da RenoGrid vêm do portal
# SolarEdge (`fonte: "SOLAREDGE"`, id `solaredge-<código>`); antes tudo que não era SunOP saía "SCADA Grid".
ROTULO_DA_FONTE = {"SUNOP": "SunOP", "SOLAREDGE": "SolarEdge"}


def dobrar(texto: str) -> str:
    """O texto sem acento e em minúscula: a busca "ribeirao" acha a Ribeirão (13/11/2026). A MESMA regra do navegador
    (`dobrar` em static/cos/monitoramento.js), que filtra ao digitar antes de o servidor responder."""
    return "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn").lower()

# A janela da curva: o dia solar. Fora dela não há amostra (o coletor não grava das 19h às 4h, `scada_amostra`); as
# usinas ficam lado a lado no mesmo eixo, para a curva de uma se comparar com a da outra.
CURVA_DE_H, CURVA_ATE_H = 5, 19
LARGURA, ALTURA = 160, 36


def kw_txt(kw) -> str:
    """O kW em pt-BR, em MW a partir de 1.000 kW: "812 kW", "1,2 MW". None é "—" (a Ronda COS não sabe; nunca zero)."""
    if kw is None:
        return "—"
    if abs(kw) >= 1000:
        return f"{kw / 1000:.1f}".replace(".", ",") + " MW"
    return f"{kw:.0f} kW"


@dataclass
class Curva:
    """A curva do dia de uma usina no SVG: o caminho da linha e o da área (os trechos sem amostra ficam em branco, sem
    ponte entre eles), o máximo e quando, e os pontos para a dica do mouse."""
    linha: str = ""
    area: str = ""
    maximo: float | None = None
    maximo_em: str = ""
    pontos: list = field(default_factory=list)   # [(hh:mm, kw | None)] dentro da janela


def curva(kw: list, inicio: datetime | None, passo_min: int) -> Curva:
    """O desenho da curva no viewBox LARGURA × ALTURA, de CURVA_DE_H a CURVA_ATE_H, na escala da própria usina (de 0 ao
    máximo dela: a plataforma não guarda o kWp, e um teto inventado mentiria)."""
    if not inicio or not passo_min or not kw:
        return Curva()
    de = inicio.replace(hour=CURVA_DE_H, minute=0, second=0, microsecond=0)
    ate = inicio.replace(hour=CURVA_ATE_H, minute=0, second=0, microsecond=0)
    total_min = (ate - de).total_seconds() / 60
    pontos = []
    for i, v in enumerate(kw):
        t = inicio + timedelta(minutes=i * passo_min)
        if de <= t <= ate:
            pontos.append((t, v if isinstance(v, (int, float)) else None))
    valores = [v for _t, v in pontos if v is not None]
    if not valores:
        return Curva(pontos=[(t.strftime("%H:%M"), None) for t, _v in pontos])
    teto = max(max(valores), 1e-9)
    trechos, atual = [], []
    for t, v in pontos:
        if v is None:
            if atual:
                trechos.append(atual)
            atual = []
            continue
        x = (t - de).total_seconds() / 60 / total_min * LARGURA
        y = ALTURA - max(v, 0) / teto * (ALTURA - 2) - 1      # 1 px de folga em cima e embaixo, para o traço de 2 px
        atual.append((round(x, 1), round(y, 1)))
    if atual:
        trechos.append(atual)
    linha = " ".join("M" + " L".join(f"{x},{y}" for x, y in tr) for tr in trechos)
    area = " ".join(f"M{tr[0][0]},{ALTURA} " + " ".join(f"L{x},{y}" for x, y in tr) + f" L{tr[-1][0]},{ALTURA} Z"
                    for tr in trechos)
    i_max = max(range(len(pontos)), key=lambda i: pontos[i][1] if pontos[i][1] is not None else float("-inf"))
    return Curva(linha=linha, area=area, maximo=max(valores), maximo_em=pontos[i_max][0].strftime("%H:%M"),
                 pontos=[(t.strftime("%H:%M"), v) for t, v in pontos])


# ── a escolha de clientes e usinas de cada pessoa (11/12/2026) ────────────────────────────────────────────────────────
# O dono: "queria deixar um filtro em que o operador pudesse marcar quais usinas que ele quer ficar vendo no
# monitoramento. Podendo selecionar mais de um cliente." O Cliente virou lista de marcar e entrou a Usina, também de
# marcar. Os dois valem JUNTOS, como o Cliente e a Usina da PT: a usina marcada E de um cliente marcado; sem nada marcado
# num deles, ele não recorta. A escolha fica guardada NO NAVEGADOR (decisão do dono, entre o navegador e o banco), num
# cookie desta tela, e não no localStorage: o servidor a lê e a tela já abre filtrada, sem abrir a tela inteira e
# recarregar (a casa já guarda assim o tema e o limite da Visão do responsável). Ela recorta a tela inteira, a "Atenção
# agora" também (decisão do dono), e a tela diz à vista que está filtrada ("mostrando N de M usinas", com o "mostrar
# todas"): tela filtrada sem aviso faz o operador achar que a usina não existe.
COOKIE_ESCOLHA = "nexus_cos_monitoramento_escolha"
ESCOLHA_MAX_CLIENTES = 60
ESCOLHA_MAX_USINAS = 400
ESCOLHA_TEXTO_MAX = 120
# O navegador descarta calado o cookie acima de 4 KB (com o nome e os atributos). A escolha que não cabe vale na tela,
# pelo endereço, e não é guardada; a tela diz. Medido: cada usina marcada ocupa uns 20 bytes ("u=scada-par01-par02&"),
# então cabem as ~150 usinas da leitura de hoje marcadas uma a uma.
COOKIE_MAX = 3800
SEM_CLIENTE = "(sem cliente)"


@dataclass(frozen=True)
class Escolha:
    """O que a pessoa marcou. `usinas` guarda o id do cartão ("scada-noig"), e não o código do Fracttal: a usina só de
    monitoramento, sem cliente nem código (a Nova Iguaçu, a Areia Branca), também se marca. `origem`: "pedido" (a pessoa
    acabou de aplicar), "endereco" (um link com cliente ou usina) ou "guardada" (o cookie deste navegador)."""
    clientes: tuple = ()
    usinas: tuple = ()
    origem: str = ""

    def __bool__(self):
        return bool(self.clientes or self.usinas)


def _lista(valores, maximo: int) -> tuple:
    """Os valores sem espaço sobrando, sem repetição, sem o vazio e sem o comprido demais (endereço digitado à mão)."""
    out = []
    for v in valores or ():
        v = " ".join(str(v or "").split())
        if v and len(v) <= ESCOLHA_TEXTO_MAX and v not in out:
            out.append(v)
    return tuple(out[:maximo])


def escolha_do_cookie(valor) -> Escolha:
    """A escolha guardada neste navegador. Cookie ilegível ou vazio é "nenhuma escolha", nunca erro na tela."""
    if not valor:
        return Escolha()
    try:
        pares = parse_qsl(str(valor))
    except ValueError:
        return Escolha()
    e = Escolha(_lista([v for k, v in pares if k == "c"], ESCOLHA_MAX_CLIENTES),
                _lista([v for k, v in pares if k == "u"], ESCOLHA_MAX_USINAS), "guardada")
    return e if e else Escolha()


def cookie_da_escolha(e: Escolha) -> str | None:
    """O valor do cookie da escolha ("" é apagar), ou None quando ela não cabe num cookie."""
    v = urlencode([("c", c) for c in e.clientes] + [("u", u) for u in e.usinas])
    return v if len(v) <= COOKIE_MAX else None


def escolha_do_pedido(args, cookie=None, tv: bool = False) -> Escolha:
    """De onde vem a escolha desta vez, nesta ordem:
    - `f=1` no endereço: a pessoa acabou de aplicar (o Aplicar, o × da etiqueta, o "Mostrar todas"); vale o que veio,
      mesmo vazio, e a rota grava (ou apaga) o cookie;
    - cliente ou usina no endereço sem o `f` (o link que alguém mandou, `?cliente=Thopen` de antes): vale o endereço, e o
      cookie fica como está;
    - nada no endereço: a escolha guardada neste navegador.
    O videowall (`tv`) nunca lê o cookie: o endereço de cada tela da parede é a configuração dela."""
    clientes = _lista(args.getlist("cliente"), ESCOLHA_MAX_CLIENTES)
    usinas = _lista(args.getlist("usina"), ESCOLHA_MAX_USINAS)
    if args.get("f") == "1" and not tv:
        return Escolha(clientes, usinas, "pedido")
    if clientes or usinas:
        return Escolha(clientes, usinas, "endereco")
    return Escolha() if tv else escolha_do_cookie(cookie)


def cliente_de(x: dict) -> str:
    return x["cliente"] or SEM_CLIENTE


def na_escolha(x: dict, e: Escolha) -> bool:
    """A usina entra na tela: de um cliente marcado (ou nenhum marcado) E marcada (ou nenhuma marcada)."""
    if e.clientes and cliente_de(x) not in e.clientes:
        return False
    return not e.usinas or x["id"] in e.usinas


def rotulo_da_usina(x: dict) -> str:
    """O nome na lista de marcar: o do cartão (com a parte, como o cartão escreve) e o cliente, para achar pelo cliente
    na caixa "Digite para filtrar"."""
    nome = x["nome"] + (f" · {x['sub_usina']}" if x["sub_usina"] else "")
    return f"{nome} — {cliente_de(x)}"


def opcoes_de_usina(todas: list, e: Escolha) -> list:
    """A lista das usinas para marcar: as dos clientes marcados (todas, sem cliente marcado), por cliente e nome; a
    marcada fora deles também, senão a marca não se tiraria; e a marcada que não veio nesta leitura (o cartão trocou de
    id quando a planta ganhou um coletor, ou saiu da Ronda COS), dita assim."""
    ordem = sorted((x for x in todas if x["id"]),
                   key=lambda x: (dobrar(cliente_de(x)), dobrar(x["nome"]), str(x["sub_usina"] or "")))
    ids, out = set(), []
    for x in ordem:
        if x["id"] in ids:
            continue
        ids.add(x["id"])
        if not e.clientes or cliente_de(x) in e.clientes or x["id"] in e.usinas:
            out.append((x["id"], rotulo_da_usina(x)))
    return out + [(u, f"{u} (não veio nesta leitura)") for u in e.usinas if u not in ids]


@dataclass
class Painel:
    itens: list = field(default_factory=list)
    resumo: dict = field(default_factory=dict)
    contagem: dict = field(default_factory=dict)
    clientes: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    gerado_em: datetime | None = None
    curvas_de: datetime | None = None
    # a escolha (11/12/2026): o total da leitura, para o "mostrando N de M"; as usinas para marcar; e quantas das
    # marcadas não vieram nesta leitura
    total: int = 0
    usinas: list = field(default_factory=list)
    usinas_fora: int = 0


def alarme_da_linha(u: dict) -> dict | None:
    """O alarme que a Ronda COS manda na linha da usina (15/12/2026): {motivo, texto, desde_min, inversores_fora,
    total_inversores}, ou None. API de antes desta data não manda o campo: None, a tela de antes."""
    a = u.get("alarme")
    if not isinstance(a, dict) or a.get("motivo") not in ("PAROU", "SEM_COMUNICACAO") or not isinstance(a.get("texto"), str):
        return None
    return {"motivo": a["motivo"], "texto": a["texto"][:300], "desde_min": a.get("desde_min"),
            "inversores_fora": a.get("inversores_fora"), "total_inversores": a.get("total_inversores")}


def grupo_da_linha(u: dict, alarme: dict | None) -> tuple[str, str]:
    """(grupo, tom) da usina: o da situação, e o "inversor" quando ela GERA com um alarme de parada (o inversor desligado
    com os irmãos gerando). Só o PAROU: o alarme de comunicação parcial (um coletor de dois, "N fora da leitura") segue no
    grupo da situação, como antes."""
    grupo, tom = SITUACOES.get(str((u.get("situacao") or {}).get("chave") or ""), ("outras", "neutro"))
    if grupo == "gerando" and alarme and alarme["motivo"] == "PAROU":
        return "inversor", "critico"
    return grupo, tom


def _linha(u: dict, c: Curva | None, agora: datetime) -> dict:
    alarme = alarme_da_linha(u)
    grupo, tom = grupo_da_linha(u, alarme)
    lido = AND.instante(u.get("lido_em"))
    return {
        "id": str(u.get("id") or ""),
        "fonte": ROTULO_DA_FONTE.get(str(u.get("fonte") or ""), "SCADA Grid"),
        "codigo": u.get("usina_codigo") or "",
        "nome": str(u.get("nome") or u.get("id") or ""),
        "sub_usina": u.get("sub_usina"),
        "cliente": u.get("cliente") or CLIENTE_SEM_CADASTRO.get(str(u.get("id") or "").lower(), ""),
        "kw": u.get("kw"),
        "kw_txt": kw_txt(u.get("kw")),
        "inversores_online": u.get("inversores_online"),
        "inversores_total": u.get("inversores_total"),
        "situacao": str((u.get("situacao") or {}).get("texto") or "") or GRUPOS[grupo],
        "grupo": grupo,
        "tom": tom,
        "fresca": bool(u.get("fresca")),
        "lido": lido.strftime("%H:%M") if lido else "",
        "minutos_atras": u.get("minutos_atras"),
        "tem_curva": bool(u.get("tem_curva")),
        "curva": c,
        "alarme": alarme,
    }


# ── a faixa de números (16/12/2026) ───────────────────────────────────────────────────────────────────────────────────
# O dono, com a faixa do protótipo v2 na mão: "coloca essa tela no v4, é mais bonita que a atual" (e, aprovada: "vamos
# seguir"). Quatro cartões: Gerando agora, Usinas gerando, Energia gerada hoje e Inversores gerando agora. Os dois novos
# números do servidor saem das CURVAS que a tela já lê (a de hoje e, para comparar, a de ontem, `andamento.ler_curvas`
# com o dia): cada ponto é a média de 15 min, então a energia é a soma de ponto × 15 min, sem regra de geração nova.
# A comparação com ontem só conta a usina que tem as duas curvas, e até a última amostra de HOJE dela (a usina que calou
# às 10h não compara a manhã dela com o dia inteiro de ontem). A potência "neste horário" é a da última amostra de cada
# usina contra a de ontem no mesmo horário, só das que têm amostra nos últimos `RECENTE_MIN` (a que calou de manhã não
# entra): medido na leitura de 15/12 às 15:35, 145 usinas terminavam às 15:15 e 10 já tinham o 15:30 começando, e
# comparar só o horário mais novo de todas deixava 10 usinas falando pelas 173. Abaixo do limiar (o amanhecer, a noite)
# a variação não diz nada, e a faixa não a mostra: "+300% vs. ontem" às 05h15 é ruído.
LIMIAR_KW_PARA_COMPARAR = 50.0
LIMIAR_KWH_PARA_COMPARAR = 1.0
RECENTE_MIN = 30


def _minuto(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def series_por_hora(dados: dict) -> tuple[dict, int]:
    """({id: {minuto do dia: kW}}, passo) das curvas de um dia; o ponto sem amostra fica fora."""
    inicio, passo = AND.instante((dados or {}).get("inicio")), (dados or {}).get("passo_min") or 0
    if not inicio or not passo:
        return {}, 0
    saida = {}
    for x in (dados or {}).get("curvas") or []:
        serie = {}
        for i, v in enumerate(x.get("kw") or []):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                t = inicio + timedelta(minutes=i * passo)
                serie[t.hour * 60 + t.minute] = float(v)
        if serie:
            saida[str(x.get("id"))] = serie
    return saida, passo


def energia_kwh(serie: dict, passo: int, ate: int | None = None) -> float:
    """Os kWh da série de médias de `passo` minutos (cada ponto vale `passo` minutos), até o minuto `ate` do dia."""
    return sum(v for m, v in serie.items() if ate is None or m <= ate) * passo / 60


def variacao(hoje: float, ontem: float, limiar: float) -> float | None:
    """O quanto hoje está acima (positivo) ou abaixo de ontem, em %; None abaixo do limiar."""
    return (hoje / ontem - 1) * 100 if ontem >= limiar else None


def faixa(lista: list, curvas_hoje: dict, curvas_ontem: dict) -> dict:
    """A energia de hoje das usinas da lista e a comparação com ontem (a potência no último horário com amostra e a energia
    até ele). Usina sem curva de hoje fica fora da energia; sem a de ontem, fora da comparação."""
    hoje, passo = series_por_hora(curvas_hoje)
    ontem, passo_ontem = series_por_hora(curvas_ontem)
    ids = [str(x["id"]) for x in lista]
    agora_min = max((max(hoje[i]) for i in ids if i in hoje), default=None)       # o último horário com amostra
    energia, eh, eo, ph, po, comparadas = 0.0, 0.0, 0.0, 0.0, 0.0, 0
    for i in ids:
        s = hoje.get(i)
        if not s:
            continue
        energia += energia_kwh(s, passo)
        o = ontem.get(i)
        if not o or passo_ontem != passo:
            continue
        fim = max(s)
        eh, eo, comparadas = eh + energia_kwh(s, passo, fim), eo + energia_kwh(o, passo, fim), comparadas + 1
        if fim >= agora_min - RECENTE_MIN and fim in o:
            ph, po = ph + s[fim], po + o[fim]
    return {"energia_kwh": energia if any(i in hoje for i in ids) else None,
            "kw_vs_ontem": variacao(ph, po, LIMIAR_KW_PARA_COMPARAR),
            "energia_vs_ontem": variacao(eh, eo, LIMIAR_KWH_PARA_COMPARAR),
            "comparadas": comparadas}


def _milhar(txt: str) -> str:
    return txt.replace(",", "X").replace(".", ",").replace("X", ".")


def numero_e_unidade(valor: float | None, unidade: str) -> tuple[str, str]:
    """("1.613,9", "MWh") / ("812", "kW"): o número da faixa e a unidade, que a tela escreve menor. A partir de 1.000 sobe
    para o M (uma casa); abaixo, sem casa. None é "—", nunca zero (a mesma regra do kW_txt)."""
    if valor is None:
        return "—", ""
    if abs(valor) >= 1000:
        return _milhar(f"{valor / 1000:,.1f}"), "M" + unidade[1:] if unidade.startswith("k") else unidade
    return _milhar(f"{valor:,.0f}"), unidade


def variacao_txt(pc: float | None) -> tuple[str, str]:
    """("▲ 3,2%", "up") / ("▼ 2,7%", "dn"); ("", "") sem comparação."""
    if pc is None:
        return "", ""
    return ("▲ " if pc >= 0 else "▼ ") + f"{abs(pc):.1f}".replace(".", ",") + "%", "up" if pc >= 0 else "dn"


def painel(geracao, curvas, agora: datetime, cliente: str = "", grupo: str = "", busca: str = "",
           fixa: bool = False, escolha: Escolha | None = None, ontem=None) -> Painel | None:
    """A tela: as usinas (a parada e a sem comunicação primeiro, depois por cliente e nome), filtradas pela escolha de
    clientes e usinas, pela situação e pela busca. As contagens das opções de cliente contam ANTES dos filtros (um
    contador que encolhe ao filtrar não diz mais quanto existe); a faixa conta a lista filtrada.

    `escolha` é a de clientes e usinas (11/12/2026); sem ela, `cliente` é um cliente só, como antes (o videowall de um
    cliente por tela, `?tv=1&cliente=Thopen`).

    `fixa` é a ordem do videowall: por cliente e nome, sempre a mesma. Na parede o operador aprende onde cada usina fica,
    e a que cai não pode trocar de lugar com as outras; quem chama a atenção é a cor dela, não a posição."""
    if escolha is None:
        escolha = Escolha((cliente,) if cliente else ())
    d = geracao.dados if geracao else None
    if not d:
        return None
    c = (curvas.dados if curvas else None) or {}
    inicio, passo = AND.instante(c.get("inicio")), c.get("passo_min") or 0
    por_id = {str(x.get("id")): x.get("kw") or [] for x in c.get("curvas") or []}
    todas = [_linha(u, curva(por_id[str(u.get("id"))], inicio, passo) if str(u.get("id")) in por_id else None, agora)
             for u in d.get("usinas") or []]
    todas.sort(key=lambda x: (0 if fixa else _ORDEM_DO_GRUPO[x["grupo"]], x["cliente"].lower(), x["nome"].lower(),
                              x["sub_usina"] or 0))

    contagem_cliente: dict[str, int] = {}
    for x in todas:
        contagem_cliente[cliente_de(x)] = contagem_cliente.get(cliente_de(x), 0) + 1
    # o cliente marcado que não veio nesta leitura fica na lista, com 0: a marca dele tem de poder ser tirada
    for marcado in escolha.clientes:
        contagem_cliente.setdefault(marcado, 0)
    na_tela = [x for x in todas if na_escolha(x, escolha)]
    contagem = {g: sum(1 for x in na_tela if x["grupo"] == g) for g in GRUPOS}
    contagem["velhas"] = sum(1 for x in na_tela if not x["fresca"])
    contagem["todas"] = len(na_tela)
    palavras = dobrar(" ".join((busca or "").split())[:BUSCA_MAX]).split()
    lista = [x for x in na_tela
             if (not grupo or (grupo == "velhas" and not x["fresca"]) or x["grupo"] == grupo)
             and all(p in dobrar(" ".join((x["nome"], x["codigo"] or "", x["cliente"] or ""))) for p in palavras)]

    frescas = [x for x in lista if x["fresca"] and x["kw"] is not None]
    avisos = []
    fontes = d.get("fontes") or {}
    for nome, f in (("SCADA Grid", fontes.get("scada") or {}), ("SunOP", fontes.get("sunop") or {}),
                    ("SolarEdge", fontes.get("solaredge") or {})):
        if f.get("configurado") and not f.get("ok") and f.get("motivo"):
            avisos.append(f"{nome}: {str(f['motivo']).rstrip('. ')}")
    if (fontes.get("scada") or {}).get("canal_calado"):
        avisos.append("SCADA Grid: o canal está sem leitura nova; os números podem estar parados")
    return Painel(
        itens=lista,
        resumo={
            "usinas": len(lista),
            "kw_agora": sum(x["kw"] for x in frescas) if frescas else None,
            "gerando": sum(1 for x in lista if x["grupo"] == "gerando"),
            "paradas": sum(1 for x in lista if x["grupo"] in ("parada", "sem_comunicacao")),
            "parada": sum(1 for x in lista if x["grupo"] == "parada"),
            "sem_comunicacao": sum(1 for x in lista if x["grupo"] == "sem_comunicacao"),
            "velhas": sum(1 for x in lista if not x["fresca"]),
            **faixa(lista, c, (ontem.dados if ontem else None) or {}),
        },
        contagem=contagem,
        clientes=sorted(contagem_cliente.items(), key=lambda kv: kv[0].lower()),
        avisos=avisos,
        gerado_em=AND.instante(d.get("gerado_em")),
        curvas_de=AND.instante(c.get("gerado_em")),
        total=len(todas),
        usinas=opcoes_de_usina(todas, escolha),
        usinas_fora=sum(1 for u in escolha.usinas if u not in {x["id"] for x in todas}),
    )


# A escala do videowall (`?escala=`): 1 é uma tela só; 0,5 é a parede 2 x 2 (a letra volta ao tamanho de um monitor). O
# limite segura o endereço digitado errado (escala 0 sumiria com tudo; 10 não caberia nada).
ESCALA_MIN, ESCALA_MAX = 0.4, 2.0


def escala_pedida(v) -> float:
    try:
        e = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return 1
    return round(min(ESCALA_MAX, max(ESCALA_MIN, e)), 2) if e > 0 else 1


def anormal(x: dict) -> str:
    """O que a usina tem de anormal, para o videowall: "parada", "semcom", "velha" (sem leitura nova) ou "" (normal)."""
    if x["grupo"] == "parada":
        return "parada"
    if x["grupo"] == "inversor":
        return "inversor"
    if x["grupo"] == "sem_comunicacao":
        return "semcom"
    return "" if x["fresca"] else "velha"


_ORDEM_DA_ATENCAO = {"parada": 0, "inversor": 1, "semcom": 2, "velha": 3}


def parede(p: Painel) -> dict:
    """O videowall (09/11/2026): as usinas agrupadas por cliente, cada grupo aberto por um cartão do cliente com o total
    dele, e a coluna "Atenção agora" com as anormais (a parada, depois a sem comunicação, depois a sem leitura nova; a mais
    antiga primeiro). A coluna fica sempre à vista: quando as usinas não cabem e a grade gira em páginas, nenhum problema
    fica escondido na página que não está na tela."""
    grupos: dict[str, list] = {}
    for x in p.itens:
        grupos.setdefault(x["cliente"] or "(sem cliente)", []).append(x)
    clientes = []
    for nome, itens in grupos.items():
        frescas = [x for x in itens if x["fresca"] and x["kw"] is not None]
        clientes.append({"cliente": nome, "itens": itens, "kw_agora": sum(x["kw"] for x in frescas) if frescas else None,
                         "anormais": sum(1 for x in itens if anormal(x))})
    atencao = sorted((x for x in p.itens if anormal(x)),
                     key=lambda x: (_ORDEM_DA_ATENCAO[anormal(x)], -(x["minutos_atras"] or 0), x["nome"].lower()))
    return {"clientes": clientes, "atencao": atencao}


# ── só as com alarme, para o vídeo wall do Mapa de equipe (01/12/2026) ─────────────────────────────────────────────────
# Levi, 01/12/2026, no vídeo wall do Mapa de equipe: "na parte de monitoramento [...] tem os alarmes, então fica em
# vermelho, às vezes em amarelo. Eu quero que você faça uma visão só que está com problema. E aí vai pegar duas telas da
# direita"; e sobre os números: "Usina parada, comunicação, inversor fora". A régua é a desta tela (`anormal`): a parada e
# a sem comunicação da Ronda COS e a sem leitura nova; mais o INVERSOR FORA, a usina gerando com menos inversores
# respondendo que o total (a contagem da própria Ronda COS, `inversores_online`/`inversores_total`). Cada usina conta uma
# vez, no alarme mais grave. O STANDBY (o inversor dormindo sem sol) não é alarme.
# (alarme, ordem, tom)
ALARMES = {"parada": (0, "critico"), "semcom": (1, "alerta"), "inversor": (2, "alerta"), "velha": (3, "neutro")}


def alarme(x: dict) -> str:
    """O alarme da usina no vídeo wall: "parada", "semcom", "velha", "inversor" ou "" (sem alarme)."""
    a = anormal(x)
    if a:
        return a
    on, tot = x.get("inversores_online"), x.get("inversores_total")
    if x["grupo"] == "gerando" and tot and on is not None and on < tot:
        return "inversor"
    return ""


def _palavra(x: dict, a: str) -> str:
    if a == "parada":
        return "Parada"
    if a == "semcom":
        return "Sem comunicação"
    if a == "inversor":
        # o texto do alarme da Ronda COS quando há ("1 de 8 inversores sem gerar (INV03)"): o "8 de 8 inversores" da
        # contagem diria tudo bem, porque o inversor parado RESPONDE
        if x.get("alarme"):
            return x["alarme"]["texto"]
        return f"{x['inversores_online']} de {x['inversores_total']} inversores"
    return f"Sem leitura nova há {x['minutos_atras']} min" if x.get("minutos_atras") else "Sem leitura nova"


def alarmes(p: Painel) -> dict:
    """{"kpis" {parada, semcom, inversor, velha, com_alarme, monitoradas, kw_agora}, "clientes" [{cliente, kw_agora,
    usinas (todas as do cliente), com_alarme, por_alarme {alarme: quantas}, itens (só as com alarme, a pior primeiro, com
    alarme, palavra e tom)}]}: os clientes em ORDEM ALFABÉTICA, com o total de cada um (01/12/2026, Levi: "Tenta mostrar
    um total por cliente. E aí a gente vai por ordem alfabética"; o cliente fica sempre no mesmo lugar da parede)."""
    por_cliente: dict[str, list] = {}
    for x in p.itens:
        por_cliente.setdefault(x["cliente"] or "(sem cliente)", []).append(x)
    clientes, kpis = [], {a: 0 for a in ALARMES}
    for nome, todas in por_cliente.items():
        itens = []
        for x in todas:
            a = alarme(x)
            if a:
                kpis[a] += 1
                itens.append({**x, "alarme": a, "palavra": _palavra(x, a), "tom": ALARMES[a][1]})
        if not itens:
            continue
        itens.sort(key=lambda x: (ALARMES[x["alarme"]][0], x["nome"].lower(), x["sub_usina"] or 0))
        frescas = [x for x in todas if x["fresca"] and x["kw"] is not None]
        clientes.append({"cliente": nome, "kw_agora": sum(x["kw"] for x in frescas) if frescas else None,
                         "usinas": len(todas), "com_alarme": len(itens), "itens": itens,
                         "por_alarme": {a: n for a in ALARMES if (n := sum(1 for x in itens if x["alarme"] == a))}})
    clientes.sort(key=lambda c: dobrar(c["cliente"]))
    kpis.update(com_alarme=sum(kpis[a] for a in ALARMES), monitoradas=len(p.itens), kw_agora=p.resumo.get("kw_agora"))
    return {"kpis": kpis, "clientes": clientes}


# ── as barras por inversor das usinas SEM alarme, para o vídeo wall (02/12/2026) ──────────────────────────────────────
# Levi, 02/12/2026: na parede de 6 telas, o Monitoramento com alarme numa tela só (a de cima, à direita) e, na de baixo,
# "os gráficos de barra por inversor [...] todas menos essas que estão com algum problema [...] por cliente". A conta é a
# das barras da tela do COS (`static/cos/inversores.js`, `barrasDaUsina`, 25/11/2026): uma barra por inversor com o kW de
# agora; com a potência nominal de TODOS os que têm medida, a barra é a fração da nominal, senão o kW; a linha da MEDIANA
# dos que estão gerando; a cor do estado da Ronda COS (desligado ou em falha, sem comunicação), e sem medida só o
# contorno. Nenhum limiar inventado. Mudou a conta lá, muda aqui (e vice-versa).
_GRUPO_DO_INVERSOR = {"DESLIGADO": "fora", "FALHA": "fora", "SEM_COMUNICACAO": "semcom"}


def _num(v):
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def barras(cartao: dict) -> dict:
    """{"barras" [{nome, kw, fracao (0 a 1 da maior), pct (da nominal ou None), tom}], "por_nominal", "mediana" (fração),
    "mediana_txt"} do cartão ao vivo de uma usina (o `inversores` da Ronda COS, na ordem da usina)."""
    invs = list((cartao or {}).get("inversores") or [])
    com = [i for i in invs if _num(i.get("pac")) is not None]
    por_nominal = bool(com) and all((_num(i.get("capacidade")) or 0) > 0 for i in com)
    vals = [None if _num(i.get("pac")) is None else (_num(i.get("pac")) / _num(i.get("capacidade")) if por_nominal
                                                    else _num(i.get("pac"))) for i in invs]
    topo = max([v for v in vals if v is not None] or [0])
    gerando = [v for i, v in zip(invs, vals)
               if v is not None and (i.get("veredito") == "GERANDO" if i.get("veredito") else v > 0)]
    med = None
    if gerando:
        g, n = sorted(gerando), len(gerando)
        med = g[(n - 1) // 2] if n % 2 else (g[n // 2 - 1] + g[n // 2]) / 2
    out = []
    for i, v in zip(invs, vals):
        out.append({"nome": i.get("nome") or f"Inversor {i.get('modbus_id')}", "kw": _num(i.get("pac")),
                    "fracao": 0 if v is None or topo <= 0 else max(0.0, min(1.0, v / topo)),
                    "pct": round(v * 100) if por_nominal and v is not None else None,
                    "tom": "sem" if v is None else _GRUPO_DO_INVERSOR.get(str(i.get("veredito") or ""), "ok")})
    return {"barras": out, "por_nominal": por_nominal,
            "mediana": None if med is None or topo <= 0 else max(0.0, min(1.0, med / topo)),
            "mediana_txt": "" if med is None else (f"mediana {round(med * 100)}%" if por_nominal else f"mediana {kw_txt(med)}")}


def sem_alarme_com_barras(p: Painel, vivo: dict) -> dict:
    """{"clientes" [{cliente, kw_agora, itens (as usinas sem alarme, pelo nome, cada uma com as `barras` ou None sem a
    leitura ao vivo dos inversores)}], "usinas"}: o complemento de `alarmes` (as que lá não aparecem), os clientes em ordem
    alfabética. `vivo` = {id do cartão: o cartão ao vivo da Ronda COS (scada, sunop ou solaredge)}."""
    por_cliente: dict[str, list] = {}
    for x in p.itens:
        if alarme(x):
            continue
        c = vivo.get(x["id"])
        item = {**x, "barras": barras(c) if c and c.get("inversores") else None}
        por_cliente.setdefault(x["cliente"] or "(sem cliente)", []).append(item)
    clientes = []
    for nome, itens in sorted(por_cliente.items(), key=lambda kv: dobrar(kv[0])):
        itens.sort(key=lambda x: (dobrar(x["nome"]), x["sub_usina"] or 0))
        frescas = [x for x in itens if x["fresca"] and x["kw"] is not None]
        clientes.append({"cliente": nome, "kw_agora": sum(x["kw"] for x in frescas) if frescas else None, "itens": itens})
    return {"clientes": clientes, "usinas": sum(len(c["itens"]) for c in clientes)}


def abertas_de_inversor(fotografias) -> dict:
    """{código da usina: [[equipamento, tipo, OS, desde (AAAA-MM-DD)]]}: as ocorrências abertas que citam um INVERSOR
    (desligamento ou offline de inversor, ou um equipamento "Inversor ..."), pelas fotografias do Andamento (a mesma
    leitura da Ronda padronizada). A janela dos inversores do Monitoramento (12/11/2026) marca "aberto no COS" no inversor
    que tem ocorrência, para o operador não abrir outra. A OS "R-..." é o registro curto da ocorrência sem OS: vai vazia."""
    out: dict = {}
    for foto in fotografias or ():
        for u in (foto or {}).get("usinas") or []:
            for o in u.get("ocorrencias") or []:
                tipo = str(o.get("tipo_falha") or "")
                equip = [str(e) for e in o.get("equipamentos") or []]
                de_inversor = tipo.lower().startswith(("desligamento de inversor", "inversor offline"))
                if not u.get("codigo") or (not de_inversor and not any(e.lower().startswith("inversor") for e in equip)):
                    continue
                os_ = str(o.get("os") or "")
                out.setdefault(u["codigo"], []).append(
                    [", ".join(equip) or "inversor", tipo, "" if os_.startswith("R-") else os_,
                     str(o.get("abertura") or "")[:10]])
    return out
