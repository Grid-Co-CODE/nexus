"""Os domínios dos fatos do Nexus: a lista fechada de valores de cada atributo, num lugar só.

Auditoria Kimball de 08/10/2026 (GR-1, DR-5): a mesma coluna da ronda tinha significados diferentes conforme o livro.
- Vala: o App e o checklist usam {Limpa, Parcial, Obstruída, Não se aplica}; o formulário da ronda avulsa de 07/10 usava
  {Limpa, Parcial, Suja, Não se aplica}. "Suja" não existe no App e não soma com "Obstruída".
- Sensor: no checklist 0 = verificado limpo e vazio = não se aplica; no formulário da avulsa de 07/10, 0 = "não
  marcado", que contava como limpo sem ninguém ter olhado.
A avulsa foi alinhada em 08/10, ANTES da 1ª gravação do livro dela (decisão 3 do Levi, spec seção 9): a vala com as
opções do App (`VALA_OPCOES`) e o sensor em três estados, gravado como o texto do domínio (`SENSOR_ROTULO`: "Sujo",
"Limpo"; vazio = não verificado), que se distingue do 1/0 do formulário de 07/10.
Daqui em diante o fato importa ESTA definição (`fato_ronda`, `fato_pt`) e a fonte nova também deve importar. Valor fora
da lista vira VAZIO e conta na qualidade: nunca se chuta o vizinho mais parecido (regra 4 do `nexus/dados/CLAUDE.md`).

O mapeamento dos domínios ANTIGOS (o que já está gravado) para o novo está em `MAPA_ANTIGO`, escrito como dado para os
testes provarem cada linha dele.
"""
import re
import unicodedata


def norm(v) -> str:
    """Sem acento, sem caixa, espaço único: "Obstruída " e "obstruida" são o mesmo rótulo."""
    s = unicodedata.normalize("NFKD", "" if v is None else str(v)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


# ── Ronda ────────────────────────────────────────────────────────────────────────────────────────────────────────
ORIGEM_RONDA = ("app_os", "app_sem_os", "avulsa")
TIPO_RONDA = ("curta", "longa")
# O texto livre ("Criada — Fracttal barrou por excesso de requisições", 15 variações em 08/10) vira 4 situações (5 desde 15/12/2026); o
# motivo longo fica fora do fato (é mensagem de erro, e a API do banco tem leitura aberta).
OS_SITUACAO = ("criada", "em_verificacao", "criada_com_aviso", "nao_criada", "sem_os_cliente")
# "Sem OS (regra do cliente)" (App v424, 15/12/2026): a equipe que atende a Élis não tem conta no Fracttal da Grid e o
# App pedia a conexão para abrir a ronda; o Levi liberou a ronda SEM OS para esse cliente. Não é a pendência "OS não
# criada" (falha do Fracttal ou da conta): é a regra, e a ronda conta como feita.
SEM_OS_CLIENTE = "sem os (regra do cliente"
# De onde vieram as respostas do checklist da linha. "app" é o passo 2 (o App manda as respostas no livro de rondas);
# "carga_unica_texto_os" só existe se o Levi aprovar a carga única das respostas lidas do texto da OS (spec, seção 9).
CHECKLIST_FONTE = ("app", "carga_unica_sem_os", "avulsa", "carga_unica_texto_os")

# Vala: um nível ordenado (1 melhor, 3 pior), para tirar média e comparar com a perda. "Não se aplica" (usina sem vala)
# e sem resposta = vazio.
VALA = {"limpa": 1, "parcial": 2, "obstruida": 3}
VALA_ROTULO = {1: "Limpa", 2: "Parcial", 3: "Obstruída"}
VALA_NAO_SE_APLICA = "nao se aplica"
# As opções que o App mostra para a vala, na ordem dele: o formulário da avulsa usa as mesmas (08/10/2026)
VALA_OPCOES = (*VALA_ROTULO.values(), "Não se aplica")

# Sensor (IPOA, GHI, albedômetro): 1 = sujo, 0 = VERIFICADO limpo, vazio = não verificado ou não se aplica.
SENSOR = {"sujo": 1, "limpo": 0}
# O que a avulsa grava no livro dela (08/10/2026): a palavra, como o App escreve no texto da OS ("IPOA ...: Limpo"). O
# 0 do formulário de 07/10 não dizia se alguém olhou; a palavra diz, e as duas formas não se confundem no livro.
SENSOR_ROTULO = {1: "Sujo", 0: "Limpo"}

# As falhas que o App escreve na ronda ("Falhas", separadas por ";"). Medido em 08/10: 6 rótulos, 421 de 867 rondas com
# alguma. Cada uma vira um indicador 1/0 no fato. "evidência incompleta (faltam fotos)" casa pelo começo.
FALHAS = {"ronda longa pendente": "longa_pendente", "item sem foto de evidencia": "item_sem_foto",
          "acao prescrita sem registro": "acao_sem_registro", "checklist incompleto": "checklist_incompleto",
          "sem gps": "sem_gps", "evidencia incompleta": "evidencia_incompleta"}
INDICADORES_FALHA = tuple(FALHAS.values())

# ── PT ───────────────────────────────────────────────────────────────────────────────────────────────────────────
# "vencida" entra porque a tela de PT do Nexus já trata a PT vencida (nexus/torres/campo SITUACAO_PT): é uma PT que teve
# o De acordo e passou do prazo. Deixar fora apagaria uma situação que o App escreve.
PT_SITUACAO = ("aguardando", "de_acordo", "negada", "vencida")
PT_DECIDIDAS = ("de_acordo", "negada", "vencida")
PT_PARADA_MIN = 120          # o mesmo limite da tela (nexus/campo/visao.PT_PARADA_MIN): esperando há mais de 2 h

# ── O que já está gravado, traduzido para o domínio novo (documentação viva: os testes leem daqui) ───────────────────
MAPA_ANTIGO = {
    "vala": {
        # App (texto da OS) e checklist da carga única de 06/10 (`nexus_rondas_checklist`)
        "app_e_checklist": {"Limpa": 1, "Parcial": 2, "Obstruída": 3, "Não se aplica": None, "": None},
        # formulário da avulsa de 07/10: nenhuma linha dele chegou ao banco (o livro não existia em 08/10, conferido por
        # GET); a tradução fica porque um Nexus com o código velho na memória grava assim até ser reiniciado. "Suja"
        # não tem par no App -> vazio (e conta em `vala_fora`)
        "avulsa_07_10": {"Limpa": 1, "Parcial": 2, "Suja": None, "Não se aplica": None, "": None},
        # formulário da avulsa de 08/10 em diante: as opções do App (`VALA_OPCOES`)
        "avulsa": {"Limpa": 1, "Parcial": 2, "Obstruída": 3, "Não se aplica": None, "": None},
    },
    "sensor": {
        # checklist: já 1/0/vazio com o significado certo
        "checklist": {1: 1, 0: 0, None: None, "Sujo": 1, "Limpo": 0, "Não se aplica": None},
        # avulsa de 07/10: grava int(marcado). 0 = não marcado, que NÃO é limpo verificado -> vazio
        "avulsa_07_10": {1: 1, 0: None, None: None},
        # avulsa de 08/10 em diante (três estados): a palavra; vazio = não verificado
        "avulsa": {"Sujo": 1, "Limpo": 0, "": None, None: None},
    },
}


def vala(v):
    """"Obstruída" -> 3; "Não se aplica", vazio e qualquer outro texto ("Suja") -> None."""
    return VALA.get(norm(v))


def vala_fora(v) -> bool:
    """O texto veio preenchido e não é do domínio nem "Não se aplica" (ex.: "Suja"): conta na qualidade."""
    n = norm(v)
    return bool(n) and n not in VALA and n != VALA_NAO_SE_APLICA


def sensor(v):
    """Sensor no domínio novo: "Sujo"/1 -> 1, "Limpo"/0 -> 0; "Não se aplica", vazio e o resto -> None. Vale para o
    checklist (que já gravou 1/0 com 0 = limpo verificado)."""
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return int(v) if v in (0, 1) else None
    n = norm(v)
    if n in SENSOR:
        return SENSOR[n]
    return {"1": 1, "0": 0, "1.0": 1, "0.0": 0}.get(n)


def sensor_avulsa(v):
    """A avulsa: o texto do domínio ("Sujo", "Limpo"; vazio = não verificado), que o formulário grava desde 08/10; o 1/0
    do formulário de 07/10 vale só no 1 (0 = não marcado, não verificado)."""
    if isinstance(v, str) and norm(v) in SENSOR:
        return SENSOR[norm(v)]
    return 1 if sensor(v) == 1 else None


def nivel(v, maximo=5):
    """Sujidade e vegetação: 1 a 5; outro valor = vazio."""
    try:
        i = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return i if 1 <= i <= maximo else None


def sim_nao(v):
    """"sim" -> 1, "não" -> 0, vazio -> None (o sombreamento da avulsa)."""
    n = norm(v)
    return 1 if n in ("sim", "1", "true") else (0 if n in ("nao", "0", "false") else None)


def tipo_ronda(v):
    n = norm(v)
    return n if n in TIPO_RONDA else None


def os_situacao(txt):
    """A "Situação da OS" do App -> o domínio. "Criada" sozinho = criada; "Criada — <aviso>" = criada_com_aviso;
    "Sem OS (regra do cliente)" = sem_os_cliente (a ronda feita sem OS de propósito, não a falha)."""
    n = norm(txt)
    if not n:
        return None
    if n.startswith("nao criada"):
        return "nao_criada"
    if n.startswith("em verificacao"):
        return "em_verificacao"
    if n == "criada":
        return "criada"
    if n.startswith("criada"):
        return "criada_com_aviso"
    if n.startswith(SEM_OS_CLIENTE):
        return "sem_os_cliente"
    return None


def falhas(txt) -> tuple[set, list]:
    """("Falhas" do App) -> (indicadores presentes, rótulos desconhecidos). Rótulo repetido conta uma vez."""
    achadas, desconhecidas = set(), []
    for parte in str(txt or "").split(";"):
        n = norm(parte)
        if not n:
            continue
        col = next((c for rot, c in FALHAS.items() if n == rot or n.startswith(rot + " ") or n.startswith(rot + "(")),
                   None)
        if col:
            achadas.add(col)
        elif n not in desconhecidas:
            desconhecidas.append(n)
    return achadas, desconhecidas


def pt_situacao(txt):
    """A "Situação" da PT. Vazia = aguardando (como a tela lê, `visao.pts`); fora da lista = None."""
    n = norm(txt).replace(" ", "_")
    if not n:
        return "aguardando"
    return n if n in PT_SITUACAO else None


_CODIGO = re.compile(r"^[a-z0-9_]{1,30}$")


def codigo(v):
    """Valor que o sistema escreve como código curto ("anexada", "Admin"): minúsculo, sem acento; o que não tem forma
    de código (frase, texto livre) = vazio, porque texto livre não entra no fato (regra 8)."""
    n = norm(v).replace(" ", "_")
    return n if _CODIGO.match(n) else None


# ── Estrutura das usinas: a linhagem do kWp e do ativo do Fracttal (20/10/2026) ───────────────────────────────────
# O de-para do tempo real (o "Modo de-para" da plataforma) passou a gravar o kWp de cada inversor pela regra do Levi
# ("kWp da usina no Registro mestre ÷ strings corretas da usina × strings do inversor"; sem a potência real, a
# contratual) e o ativo do Fracttal de cada inversor e cabine. O livro `nexus_estrutura_usina` diz de onde veio cada um
# (regra 5, linhagem): `potencia_regra` no `dim_cabine` e no `dim_inversor`, `fracttal_ligado_por` no `dim_inversor`.
# Vazio = de antes desta linhagem (os 1.932 inversores do "Ligar pela aba" de 13/10) ou sem número. Valor fora da lista
# vira vazio na leitura, nunca o vizinho mais parecido (regra 4).
POTENCIA_REGRA = ("real_por_string",          # a regra, com a potência REAL do Registro mestre (MWp × 1.000)
                  "contratual_por_string",    # a regra, com a CONTRATUAL (usina sem a real: decisão do Levi, 20/10)
                  "informada")                # digitado na Base > Equipamentos das usinas (o "Distribuir" inclusive)
# "conferido": alguém clicou Conferido na linha; "sugestao": gravado como a tela sugeriu, ainda sem conferir
FRACTTAL_LIGADO_POR = ("conferido", "sugestao")


def da_lista(v, lista) -> str:
    """O código da lista fechada, ou vazio. A estrutura das usinas guarda texto vazio (não None): o selo da usina tem
    de sair igual do que está na memória e do que o banco devolve depois de gravar."""
    n = codigo(v)
    return n if n in lista else ""


# ── O número anômalo da Performance (18/10/2026) ──────────────────────────────────────────────────────────────────
# Levi: "apenas sinalize que o número está anômalo e o dado pode estar errado, temos que sinalizar pela plataforma e não
# ficar travando a construção!". A plataforma marca, na coluna `anomalia` do `nexus_performance · fato_meta_usina_mes`
# (no fim do fato), um ou mais CÓDIGOS desta lista separados por vírgula; a frase é daqui (regra 8: no fato, nada de
# texto). O número não muda: a Visão do responsável mostra a etiqueta "anômalo" e a frase. A régua é a da plataforma, e
# o Levi escolheu UMA só (18/10/2026): a meta do mês fora de 2 a 8 kWh por kWp por dia (recusou PR do mês acima de
# 130%, geração acima de 8 kWh/kWp/dia e atingimento acima de 200%). Caso que criou: em 10/2026, Santo Anastácio e
# Álvares Machado com 217% e 331% da meta (a meta de outubro de 1,3 e 0,9 kWh/kWp/dia no BD_Thopen).
# `geracao_impossivel`: a usina tem dia tirado da conta pelo filtro da plataforma (geração acima da potência × 12 h), o
# que o Levi pediu "especificamente para essa usina" (a Ibirapuã II: os contadores acumulados digitados como geração)
ANOMALIA_META = {"meta_baixa": "a meta do mês está abaixo de 2 kWh por kWp por dia (o normal é de 2 a 8)",
                 "meta_alta": "a meta do mês está acima de 8 kWh por kWp por dia (o normal é de 2 a 8)",
                 "geracao_impossivel": "há dia com geração acima da potência × 12 h, que ficou fora da conta"}
# código que a plataforma criou e o Nexus ainda não conhece: o sinal aparece assim, nunca some
ANOMALIA_DESCONHECIDA = "número anômalo (a plataforma sinalizou)"


def anomalias(v) -> list[str]:
    """As frases dos códigos da coluna `anomalia` (separados por vírgula), sem repetir; vazio = nenhuma."""
    out = []
    for parte in str(v or "").split(","):
        if not parte.strip():
            continue
        frase = ANOMALIA_META.get(codigo(parte)) or ANOMALIA_DESCONHECIDA
        if frase not in out:
            out.append(frase)
    return out

# ── Almoxarifado ─────────────────────────────────────────────────────────────────────────────────────────────────
# O motivo da peça recusada no lançamento pelo App (25/10/2026). Tirado das recusas reais: as 13 de 21–22/10 foram a
# chave recusada pelo Fracttal (FOREIGN_KEY_VIOLATION, o erro corrigido no App v294). O texto do erro NUNCA vai ao
# banco (pode trazer nome): o App classifica, e o que não for destes vira "outro".
RECUSA_PECA = ("chave recusada pelo Fracttal", "sem permissão", "outro")


# ── Inventário do almoxarifado ───────────────────────────────────────────────────────────────────────────────────
# A situação de uma peça contada no lote que o PCM revisa (26/10/2026): só as três primeiras mexem no estoque do Fracttal.
# É a mesma lista de `nexus/pcm/inventario/contas.SITUACOES` (as contas do PCM mandam; a camada de dados não importa o
# PCM, e `tests/test_pcm_inventario_livro.py` confere que as duas são iguais). Vai à coluna `situacao` do
# `fato_evento_inventario`: coluna em claro de uma API aberta aceita só estes códigos (ou vazio), nunca o texto de um erro.
SITUACAO_INVENTARIO = ("para_cima", "para_baixo", "zerar", "sem_alteracao", "nao_tocada", "curadoria")
# O almoxarifado de cada usina, marcado pelo PCM (12/11/2026, `nexus_almoxarifado_usinas · dim_almoxarifado_usina`, o contrato
# com o App v343): a usina sem almoxarifado (o inventário dela deixa de ser cobrado), a que usa o de outra usina do mesmo
# cliente (o técnico vê e conta o da dona) e a que tem o próprio (anula o par da App Setting do App)
SITUACAO_ALMOX_USINA = ("sem_almoxarifado", "compartilha", "proprio")


# ── O status do chamado de garantia (28/10/2026) ─────────────────────────────────────────────────────────────────
# O que a analista de chamados escolhe na tela de Garantias do OS Creator (CÓPIA de `acomp_web.STATUS_CHAMADO`, na grafia
# dela; `tests/test_dados_fato_chamado_status.py` confere as duas). Até ela escolher, vale o "Status atual" escrito na
# nota da OS retroativa, que vem da planilha de gestão de chamados, com a mesma lista. Medido em 28/10/2026 nas 254 OS de
# acompanhamento abertas: 205 com um status da lista na nota, 46 sem a linha (as do App: sem status até a analista
# escolher), 2 "STANDBY – chamado fechado pelo fabricante…" e 1 "(em branco na V02)"; 2 trocados pela tela.
STATUS_CHAMADO = ("Testes em campo", "Aguardando retorno do Cliente", "Aguardando retorno do Supervisor",
                  "Aguardando retorno do Fabricante", "Aguardando retorno Pré - Operação", "Aguardando Abertura de OS",
                  "Standby", "Aguardando coleta do equipamento defeituoso", "Aguardando transportadora")
# O chamado com a OS concluída no Fracttal é "Concluído", sozinho (05/12/2026, a sugestão de 17/11 da equipe de chamados:
# "o status ficou numa etapa antiga, como 'Aguardando retorno do Fabricante' ou 'Testes em campo'" com a OS já fechada, e
# esses chamados seguiam abertos nos relatórios; medido em 05/12: 65 assim). Não é escolha da analista: não entra na lista
# dela (`STATUS_CHAMADO`), e vem da OS (`acomp_web.STATUS_CONCLUIDO`, a mesma grafia).
STATUS_CONCLUIDO = "Concluído"
# de onde veio o status (regra 5, linhagem): a última troca pela tela de Garantias, sem troca a nota da OS, e a OS
# concluída (`os`, que vale por cima das duas)
STATUS_CHAMADO_POR = ("tela", "nota", "os")
_STATUS_CHAMADO = sorted(((norm(s), s) for s in STATUS_CHAMADO + (STATUS_CONCLUIDO,)), key=lambda x: -len(x[0]))


# ── O local da falha do chamado de garantia (10/12/2026) ─────────────────────────────────────────────────────────
# Levi: "tem que ter a opção de escolher onde foi a falha ... às vezes é motor, às vezes é no próprio inversor, às vezes é
# no próprio tracker". O que a pessoa escolhe na tela de Garantias do OS Creator, um ou mais (CÓPIA de
# `acomp_local.LOCAIS`, na mesma ordem; `tests/test_dados_fato_chamado_local.py` confere as duas). As opções saíram do
# levantamento dos 168 chamados de tracker abertos em 10/12/2026 (a nota de cada um): 91 na TCU, 20 no motor, 39 sem nada.
LOCAL_FALHA = ("TCU (controlador do tracker)", "Motor / atuador", "NCU", "RSU", "Bateria", "Painel / módulo dedicado",
               "Estrutura do tracker / mecânica", "O próprio inversor", "Ventoinha", "O próprio equipamento",
               "Placa de comunicação", "Fonte de alimentação", "Cabos e conectores", "Outro")
# de onde veio (regra 5, linhagem): a escolha de uma pessoa na tela, ou a carga do levantamento de 10/12/2026 (Levi:
# "Pode gravar os 129 em lote": a sugestão pela nota dos chamados de tracker abertos, gravada com a marca
# `extra.por` = "levantamento"). A sugestão que a tela mostra sem gravar não é dado: só vira quando alguém confirma
LOCAL_FALHA_POR = ("tela", "levantamento")


def local_falha(locais):
    """(o texto do fato, fora da lista): os locais da lista na ordem dela, juntos por " + "; vazio = None. Um local fora
    da lista derruba o todo (regra 4: vazio e conta), em vez de gravar a escolha pela metade."""
    vistos = [str(x or "").strip() for x in (locais or ()) if str(x or "").strip()]
    if not vistos:
        return None, False
    if any(x not in LOCAL_FALHA for x in vistos):
        return None, True
    return " + ".join(x for x in LOCAL_FALHA if x in vistos), False


def _minusculo_sem_acento(v) -> str:
    """Como o `norm`, mas guarda a pontuação (o `norm` joga fora o travessão, que separa o status do resto)."""
    s = "".join(c for c in unicodedata.normalize("NFKD", "" if v is None else str(v)) if not unicodedata.combining(c))
    return " ".join(s.lower().split())


def status_chamado(v):
    """O status da lista (`STATUS_CHAMADO`, na grafia da tela) ou None (fora da lista: vazio e conta, regra 4). Vale o
    texto igual a um da lista, sem acento nem caixa, e o que COMEÇA por um da lista seguido de travessão, hífen ou
    dois-pontos (Levi, 28/10/2026, sobre os 2 "STANDBY – chamado fechado pelo fabricante…" da planilha: "Standby nos 2;
    Sem status no outro"). O "(em branco na V02)" não começa por nenhum: fica vazio."""
    n = norm(v)
    if not n:
        return None
    for k, s in _STATUS_CHAMADO:
        if n == k:
            return s
    t = _minusculo_sem_acento(v)
    for k, s in _STATUS_CHAMADO:
        if t.startswith(k) and re.match(r"\s*[-–—:]", t[len(k):]):
            return s
    return None


# ── Os casos de ETM da Performance (Levi, 03/12/2026) ─────────────────────────────────────────────────────────────
# Um caso por usina, para sempre, com ciclos. Os passos que o Fracttal conta (a OS aberta, a conferência) NÃO são eventos
# do livro: são lidos da cópia do Fracttal (duas máquinas do Nexus gravariam o automático em dobro). `movido` é o mover à
# mão entre colunas, com o de-onde-para-onde em estado_de/estado_para.
ESTADOS_CASO_ETM = ("sug", "abe", "tra", "con", "res", "des")
# `problema` (05/12/2026, Levi, rodada 2 da gaveta): o problema do caso escrito por quem age, no lugar do título da OS.
# `problema_onde` (07/12/2026, Levi, rodada 5): onde está o problema (os canais da ETM), para ligar aos Furos de coleta
EVENTOS_CASO_ETM = ("sugerido", "apontado", "confirmado", "descartado", "etm_escolhida", "os_ligada", "os_desligada",
                    "diagnostico", "comentario", "movido", "conferencia_reprovou", "resolvido", "reaberto", "sinal",
                    "migracao", "problema", "problema_onde")
# Os canais da ETM que a coleta grava (Levi, 07/12/2026: "no ETM a gente tem [IPOA], GHI e [Temperatura]. E chuva, a
# gente vai setar esses 4"), na ordem dos botões da gaveta. Cada um é a coluna 1/0 `onde_<canal>` do evento
# `problema_onde` (regra 3: indicador sim/não como 1/0, como as falhas da ronda); o nome é o que a tela mostra
CANAIS_ETM = ("ipoa", "ghi", "temperatura", "chuva")
CANAIS_ETM_NOME = {"ipoa": "IPOA", "ghi": "GHI", "temperatura": "Temperatura", "chuva": "Chuva"}
REGRAS_ETM = ("1_ipoa", "1_ghi", "2_travado", "3_ipoa_baixo", "4_ipoa_alto", "6_pr", "satelite")
ORIGENS_CASO_ETM = ("robo", "pessoa", "conferencia", "migracao")
MODOS_CONFIRMAR_ETM = ("abrir", "ligar", "sem")
