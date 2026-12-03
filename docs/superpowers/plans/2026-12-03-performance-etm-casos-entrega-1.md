# ETMs em casos, entrega 1 (os casos, sem robô): plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Performance › ETMs passa a girar em torno do **caso** (um por usina, para sempre, com ciclos): o Quadro e a
Lista no padrão do Quadro da semana do PCM, a gaveta com as OS e a linha do tempo, as ações do analista (Confirmar,
Ligar e Desligar OS, Diagnóstico, Resolver, Reabrir, mover o cartão), Apontar problema, comentário do caso, Nova demanda,
Concluir no Fracttal na gaveta e o "Caso desta OS" na página da OS. Sem robô: os casos nascem da virada, das OS de ETM
novas e das pessoas.

**Architecture:** a regra sai de `nexus/engenharia/etm*.py` para o pacote `nexus/performance/etm/`. O livro novo
`nexus_etm_casos · fato_caso_etm_evento` (só cresce) guarda o que as **pessoas** fazem (e, depois, o robô e a
conferência) e a virada. Os passos **automáticos** (OS de ETM nova, 1ª filha, conclusão das OS pai) **não são gravados**:
saem, na hora de ler, da cópia do Fracttal que já existe (`etm.json.gz`) e da cópia nova das filhas, juntados aos
eventos do livro na ordem do relógio por uma função pura (`casos.montar`). A tela é servida pelo Jinja com as classes e
o script de filtros do PCM; a gaveta, o arrastar e as janelas são do `etm-casos.js`.

**Tech Stack:** Flask + Jinja, JS puro, `pcm.css` e `pcm-quadro-filtros.js` (como estão), openpyxl (o ensaio da virada),
pytest com o `pg_falso` e o Fracttal dublado, node (testes do JS).

**Spec:** `docs/superpowers/specs/2026-12-03-performance-etm-casos-design.md` (as seções 4, 6.2, 7, 8, 8.1, 9, 10 e 12
valem para esta entrega; 5, 6.1 e 8.2 ficam para as entregas 2, 3 e 4).

## Global Constraints

- Sempre pt-BR, inclusive comentários; o comentário diz o porquê citando o caso real ("Levi, 03/12/2026: ...").
- Sem emoji; tema navy; ícones Phosphor 2.1.1; sem `<select>`: campo de escolha é digitável (`lista-sugestoes.js`).
- O quadro, o cartão, os filtros e a gaveta usam **as classes e o CSS de verdade** do `pcm.css` (`q-rolo`, `q-quadro`,
  `q-col`, `q-col-cab`, `q-cartoes`, `q-cartao`, `qf-*`, `q-det`, `q-fatos`) e rodam o **`pcm-quadro-filtros.js` como
  está**; o `etm.css` só tem o que é da ETM (as cores do sinal e o miolo da gaveta).
- Livro: `nexus_etm_casos`, aba `fato_caso_etm_evento`, registrado em `catalogo.LIVROS` com `so_cresce=True` e em
  `catalogo.FATOS` **antes da 1ª gravação** (regra 10); nada de nome, e-mail nem texto livre em claro (regra 8: só
  `pessoa_hmac` e `dados_cifrados` pelo Cofre); `data_id` no dia de Brasília (regra 7); não liga = vazio + conta (regra 4).
- Quem age (8.1): o setor Performance e o administrador (`_quem_pode_etm`); todos com a tela leem, comentam no caso,
  apontam e pedem demanda; comentar, apontar e pedir exigem a pessoa (`AC._quem`); o administrador sem pessoa age, mas
  não comenta nem aponta.
- Fracttal: limite de 200 pedidos por minuto da empresa; leitura de fundo só por `fracttal_conta.de_fundo("fundo:...")`.
- Os números fixos no código (30 dias do Resolvido no quadro, 30 dias do vermelho no cartão, 30 min das filhas).
- Testes sem rede (o `conftest.py` recusa o Fracttal); nenhum nome de pessoa real em teste, mockup ou commit ("Pessoa A").
- Commit só dos próprios hunks, sem push. A virada **só grava depois do OK do Levi no ensaio**; a subida é em lote, fora
  do período solar, combinada com ele.

## Review Focus

- **A cópia do Fracttal ausente** (subida a frio sem `etm.json.gz`, Fracttal fora): os passos automáticos sumiriam e os
  casos voltariam ao estado da virada. Esperado: sem a cópia, a tela diz "Lendo as OS de ETM no Fracttal" e não desenha
  o quadro; as ações recusam ("a leitura do Fracttal ainda não terminou"). Testes nas tarefas 6 e 10.
- **Evento repetido** (duplo clique, duas máquinas gravando): o mesmo `reaberto`, `confirmado`, `apontado` ou
  `os_ligada` duas vezes. Esperado: o segundo não abre ciclo, não soma "Voltou" nem muda o estado. Teste na tarefa 4.
- **A página velha** (o cartão já mudou de coluna por outra pessoa ou por uma OS concluída): o arrastar manda o `de` que
  a página viu; o servidor confere com o estado fresco dentro da trava e responde 409 "O caso já está em Em conferência:
  a página vai recarregar". Teste na tarefa 6.
- **O fuso:** o evento gravado às 22:30 de Brasília é 01:30 UTC do dia seguinte. `data_id`, "N entraram hoje" e "há N
  dias" contam no dia de Brasília. Testes nas tarefas 2 e 8.
- **Usina com mais de uma ETM, ou sem ETM no Fracttal:** o Confirmar com várias exige escolher a ETM; sem ETM, só o
  "Confirmar sem OS" e o aviso "ETM sem cadastro no Fracttal". Teste na tarefa 6.

---

## Arquivos

| Arquivo | Responsabilidade |
|---|---|
| `nexus/performance/etm/__init__.py` | o pacote; `instalar(app)` (a cópia do Fracttal e a das filhas prontas enquanto alguém usa a tela) |
| `nexus/performance/etm/leitura.py` | = `nexus/engenharia/etm.py` de hoje (a cópia `etm.json.gz`), movido sem mudar |
| `nexus/performance/etm/marcas.py`, `historico.py`, `conferencia.py`, `comentarios.py` | os de hoje, movidos sem mudar (`etm_marcas`, `etm_historico`, `etm_conferencia`, `etm_comentarios`) |
| `nexus/performance/etm/livro.py` | o livro `nexus_etm_casos`: o formato da linha, ler, gravar sob a trava, cifrar e abrir o texto |
| `nexus/performance/etm/fluxo.py` | os estados, os nomes e `mover_para` (puro) |
| `nexus/performance/etm/casos.py` | `passos` e `montar`: o estado de cada caso a partir do livro e das cópias do Fracttal (puro) |
| `nexus/performance/etm/filhas.py` | a cópia `etm_filhas.json.gz`: as filhas das OS pai e as OS ligadas à mão, relidas por trás |
| `nexus/performance/etm/retrato.py` | junta livro + cópias + cadastro num retrato da hora (o que a tela, a gaveta, as ações e a página da OS leem) |
| `nexus/performance/etm/acoes.py` | as ações das pessoas: conferem o estado fresco dentro da trava e gravam o evento |
| `nexus/performance/etm/virada.py` | o plano da virada (puro), o ensaio em planilha e a gravação |
| `nexus/performance/etm/vista.py` | o cartão, as colunas, o parecer, a conta, os filtros e o `#qf_dados` (puro) |
| `nexus/performance/etm/linha_do_tempo.py` | as fontes de antes (comentários da OS, marcações, avulsos, demandas) e a linha do tempo por ciclo |
| `ferramentas/etm_virada.py` | a virada pela linha de comando: `--ensaio <planilha.xlsx>` e `--gravar` |
| `nexus/torres/performance/etm_tela.py` | as rotas da tela, da gaveta, das ações e do Apontar (reescrito) |
| `nexus/torres/performance/templates/performance/etm.html` | a tela (reescrita) |
| `nexus/static/etm.css`, `nexus/static/etm-casos.js` | o que é da ETM no estilo; a gaveta, as janelas, o arrastar e `EtmCasos.moverPara` |
| `nexus/torres/engenharia/__init__.py`, `templates/engenharia/os_quadro.html` | o painel "Caso desta OS" no lugar das marcações |
| `nexus/torres/oscreator/etm_concluir.py` | o Concluir para de finalizar |
| `nexus/torres/oscreator/os_creator/os_web/tradicional_web.py`, `templates/tradicional.html`, `static/tradicional.js` | o `observacao` no Criar OS |
| `nexus/dados/dominios.py`, `catalogo.py`, `explica.py` | o domínio, o fato e o livro |
| `tests/etm_casos_apoio.py` | os construtores dos testes (OS, evento, ligação falsa) |

---

### Task 1: A regra da ETM muda para `nexus/performance/etm/`

Só mudança de lugar: nenhum comportamento muda, a suíte de ETM de hoje passa como está (com os imports trocados).

**Files:**
- Move (`git mv`): `nexus/engenharia/etm.py` → `nexus/performance/etm/leitura.py`; `nexus/engenharia/etm_marcas.py` →
  `nexus/performance/etm/marcas.py`; `nexus/engenharia/etm_historico.py` → `nexus/performance/etm/historico.py`;
  `nexus/performance/etm_conferencia.py` → `nexus/performance/etm/conferencia.py`; `nexus/performance/etm_comentarios.py`
  → `nexus/performance/etm/comentarios.py`
- Create: `nexus/performance/etm/__init__.py`
- Modify: `nexus/engenharia/__init__.py` (o `instalar`), os importadores: `nexus/config.py`, `nexus/dados/catalogo.py`,
  `nexus/torres/engenharia/__init__.py`, `nexus/torres/oscreator/etm_concluir.py`, `nexus/torres/oscreator/ponte.py`,
  `nexus/torres/performance/etm_tela.py`, `nexus/torres/performance/etm_satelite_tela.py`, e os testes
  `test_casca_porteiro.py`, `test_engenharia_etm.py`, `test_engenharia_etm_chamados_13_11.py`,
  `test_engenharia_etm_historico.py`, `test_engenharia_mesa.py`, `test_engenharia_quente.py`, `test_performance_etm.py`,
  `test_performance_etm_comentario_avulso_26_11.py`, `test_performance_etm_conferencia_25_11.py`,
  `test_performance_etm_satelite_02_12.py`, `test_performance_satelite_consulta_02_12.py`
- Test: `tests/test_performance_etm_pasta_03_12.py`

**Interfaces:**
- Produces: `nexus.performance.etm.leitura` (a API de hoje do `etm.py`: `dados()`, `pedir_releitura`, `reler_os`,
  `marcar_uso`, `manter_quente`, `eh_etm`, `cliente_de`, `usina_curta`, `limpar`), `nexus.performance.etm.marcas`
  (`ler`, `estado`, `encerrada_em`, `marcar`, `DIAGNOSTICOS`...), `.historico`, `.conferencia`, `.comentarios`;
  `nexus.performance.etm.instalar(app) -> None`.

- [ ] **Step 1: Atualizar o ramo.** `git -C C:/GridcoAuto/wt/nexus-etm-casos rebase origin/main` (os commits locais são
  só de `docs/`; a main traz o arrastar do Quadro do PCM, `pcm-quadro.js`). Esperado: rebase limpo.

- [ ] **Step 2: Escrever o teste que falha**

```python
# tests/test_performance_etm_pasta_03_12.py
from pathlib import Path
import importlib

RAIZ = Path(__file__).resolve().parents[1]

def test_a_regra_da_etm_mora_na_performance():
    assert not list((RAIZ / "nexus" / "engenharia").glob("etm*.py"))
    assert not list((RAIZ / "nexus" / "performance").glob("etm_*.py"))
    for m in ("leitura", "marcas", "historico", "conferencia", "comentarios"):
        importlib.import_module(f"nexus.performance.etm.{m}")

def test_ninguem_importa_o_caminho_velho():
    velhos = ("engenharia.etm", "engenharia import etm", "etm_marcas", "etm_historico", "performance.etm_conferencia",
              "performance.etm_comentarios", "import etm_conferencia", "import etm_comentarios")
    for pasta in ("nexus", "tests", "ferramentas"):
        for p in (RAIZ / pasta).rglob("*.py"):
            if p.name == "test_performance_etm_pasta_03_12.py":
                continue
            texto = p.read_text(encoding="utf-8")
            assert not [v for v in velhos if v in texto], p
```

- [ ] **Step 3: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_pasta_03_12.py` → FAIL (os
  arquivos ainda estão em `nexus/engenharia`).

- [ ] **Step 4: Mover e corrigir.** `git mv` dos cinco; nos movidos, os imports relativos sobem um nível (`from . import
  os_equipe` → `from ...engenharia import os_equipe`; `from ..campo` → `from ...campo`). Nos importadores e nos testes,
  o caminho novo (inclusive as strings do `monkeypatch.setattr("nexus.engenharia.etm....")`). `nexus/performance/etm/
  __init__.py`: o docstring (para que serve o pacote, a mudança de 03/12/2026 e por quê: a trava de pasta da Engenharia,
  `.github/workflows/pasta-da-area.yml`) e `instalar(app)` com as duas linhas que saem do `nexus/engenharia/__init__.py`
  (`etm.manter_quente(app)` e o `Timer(270, etm.pedir_releitura)` sob o `NEXUS_CAMPO_AQUECER`); o `instalar` da
  Engenharia chama `from ..performance import etm as ETM_PERF; ETM_PERF.instalar(app)` no lugar delas.

- [ ] **Step 5: Rodar.** `python -m pytest -q tests/test_performance_etm_pasta_03_12.py tests/test_engenharia_etm.py
  tests/test_engenharia_etm_chamados_13_11.py tests/test_engenharia_etm_historico.py tests/test_engenharia_quente.py
  tests/test_engenharia_mesa.py tests/test_casca_porteiro.py tests/test_performance_etm.py
  tests/test_performance_etm_comentario_avulso_26_11.py tests/test_performance_etm_conferencia_25_11.py
  tests/test_performance_etm_satelite_02_12.py tests/test_performance_satelite_consulta_02_12.py` → PASS.

- [ ] **Step 6: Commit.** `git add -A nexus/engenharia nexus/performance nexus/torres nexus/config.py
  nexus/dados/catalogo.py tests` e `git commit -m "refactor(performance): a regra da ETM sai da Engenharia para
  nexus/performance/etm (sem mudar comportamento)"`.

---

### Task 2: O livro `nexus_etm_casos` e o domínio

**Files:**
- Modify: `nexus/dados/dominios.py`, `nexus/dados/catalogo.py` (um `Fato` em `FATOS` e um `Livro` em `LIVROS`, no molde
  do `comentario_etm_usina`, `catalogo.py:498-511` e `1937-1941`), `nexus/dados/explica.py` (`RESUMO` e `PARA_QUE`)
- Modify: `docs/superpowers/specs/2026-12-03-performance-etm-casos-design.md` §7 e §13 (corrigir, não empilhar: as
  colunas novas, os eventos derivados e o porquê)
- Create: `nexus/performance/etm/livro.py`
- Test: `tests/test_performance_etm_casos_livro.py`

**Interfaces:**
- Produces (`dominios.py`): `ESTADOS_CASO_ETM = ("sug","abe","tra","con","res","des")`; `EVENTOS_CASO_ETM =
  ("sugerido","apontado","confirmado","descartado","etm_escolhida","os_ligada","os_desligada","diagnostico","comentario",
  "movido","conferencia_reprovou","resolvido","reaberto","sinal","migracao")`; `REGRAS_ETM = ("1_ipoa","1_ghi",
  "2_travado","3_ipoa_baixo","4_ipoa_alto","6_pr","satelite")`; `ORIGENS_CASO_ETM = ("robo","pessoa","conferencia",
  "migracao")`; `MODOS_CONFIRMAR_ETM = ("abrir","ligar","sem")`.
- Produces (`livro.py`):
  - `LIVRO = "nexus_etm_casos"`, `NOME_LIVRO = "ETMs em casos (Performance)"`, `ABA = "fato_caso_etm_evento"`
  - `CAB = ("id","registrado_em","data_id","caso_id","usina_id","usina_ligada_por","ciclo","evento","estado_de",
    "estado_para","modo","equipamento_id","etm_codigo","regra","valor_pct","dias_qtd","os_id","os_folio",
    "diagnostico_id","silencio_dias_qtd","data_id_conclusao","origem","pessoa_hmac","dados_cifrados")`
  - `caso_id_da_usina(usina_id: int) -> str` (uuid5 de `f"nexus/etm-caso/{usina_id}"`, `.hex`)
  - `novo_evento(cofre, *, usina_id: int, usina_ligada_por: str, ciclo: int, evento: str, origem: str, quem: dict |
    None, texto: str = "", quando: datetime | None = None, **campos) -> dict`
  - `abrir(cofre, linha: dict) -> dict` (`{"quem": {"nome","email"}, "texto"}`; ilegível → `{}`)
  - `ler(forcar: bool = False) -> dict` (`{"eventos": list[dict], "lido_em": float, "erro": str}`)
  - `gravar_com(faz: Callable[[list[dict]], list[dict]]) -> list[dict]` (devolve as linhas gravadas)
  - `limpar() -> None`

Por que as colunas a mais (corrigir no §7 da spec): `estado_de`/`estado_para` guardam o "de onde para onde" do mover à
mão (e o estado da virada), como a pessoa viu; `modo` diz se o Confirmar abriu, ligou ou foi sem OS; `data_id_conclusao`
é a data da última conclusão do caso que a virada pôs em Resolvido (regra 7: segunda data = papel). Os eventos
`aberto_por_os` e `em_conferencia` da spec **saem do domínio**: são passos do Fracttal, lidos da cópia, não gravados
(ver a tarefa 4); entra `movido`.

- [ ] **Step 1: Escrever os testes que falham**

```python
# tests/test_performance_etm_casos_livro.py  (usa a fixture `banco` de test_engenharia_etm)
from datetime import datetime, timezone
from test_engenharia_etm import banco  # noqa: F401
from nexus.dados import catalogo, dominios, explica
from nexus.performance.etm import livro as L

QUEM = {"nome": "Pessoa A", "email": "pessoa.a@exemplo.com", "hmac": "h-a"}

def test_livro_e_fato_registrados_antes_da_gravacao():
    lv = catalogo.LIVRO_POR_NOME["nexus_etm_casos"]
    assert lv.abas == ("fato_caso_etm_evento",) and lv.so_cresce
    f = next(f for f in catalogo.FATOS if f.livro == "nexus_etm_casos · fato_caso_etm_evento")
    assert f.tipo == "sem_medida" and f.chave == ("id",) and f.grao.startswith("1 linha = 1 evento")
    assert f.id in explica.RESUMO and f.id in explica.PARA_QUE

def test_caso_id_e_um_por_usina_para_sempre():
    assert L.caso_id_da_usina(42) == L.caso_id_da_usina(42) != L.caso_id_da_usina(43)

def test_evento_nao_leva_texto_em_claro(banco):
    from nexus.engenharia import acompanhamento as AC
    e = L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="de-para do Fracttal", ciclo=1, evento="comentario",
                      origem="pessoa", quem=QUEM, texto="o piranômetro está sujo")
    linha = " ".join(str(v) for v in e.values())
    assert "piranômetro" not in linha and "Pessoa A" not in linha and "exemplo.com" not in linha
    assert e["pessoa_hmac"] == "h-a" and L.abrir(AC._cofre(), e)["texto"] == "o piranômetro está sujo"
    assert set(e) == set(L.CAB)

def test_data_id_no_dia_de_brasilia(banco):
    from nexus.engenharia import acompanhamento as AC
    quando = datetime(2026, 12, 4, 1, 30, tzinfo=timezone.utc)      # 22:30 de 03/12 em Brasília
    e = L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="x", ciclo=1, evento="resolvido", origem="pessoa",
                      quem=QUEM, texto="ok", quando=quando)
    assert e["data_id"] == 20261203 and e["registrado_em"] == "2026-12-04T01:30:00Z"

def test_evento_fora_do_dominio_recusa(banco):
    from nexus.engenharia import acompanhamento as AC
    import pytest
    with pytest.raises(ValueError):
        L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="x", ciclo=1, evento="aberto_por_os",
                      origem="pessoa", quem=QUEM)

def test_gravar_acrescenta_e_rele(banco):
    from nexus.engenharia import acompanhamento as AC
    def faz(antes):
        assert antes == []
        return [L.novo_evento(AC._cofre(), usina_id=42, usina_ligada_por="x", ciclo=1, evento="apontado",
                              origem="pessoa", quem=QUEM, texto="lê zero")]
    gravadas = L.gravar_com(faz)
    assert [e["evento"] for e in L.ler(forcar=True)["eventos"]] == ["apontado"] and len(gravadas) == 1
    L.gravar_com(lambda antes: [dict(antes[0], id="outro")])
    assert len(L.ler(forcar=True)["eventos"]) == 2
```

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_livro.py` → FAIL (`KeyError:
  'nexus_etm_casos'` / módulo inexistente).

- [ ] **Step 3: Implementar.** Domínio, catálogo e `explica` (o `RESUMO` de 15 a 70 caracteres sem ponto final; o
  `PARA_QUE` com 80 ou mais e ponto final: o caso de ETM da usina, a linha do tempo, o pedido do Levi de 03/12/2026).
  `livro.py` no molde do `comentarios.py` movido (a cópia de 60 s, o prazo de 8 s, `_TRAVA`, `_reler` que recusa com
  `GravacaoRecusada` quando o livro existe e veio sem a aba, o `publicar` com `{ABA: (list(CAB), linhas)}`). Em
  `novo_evento`: `id = uuid4().hex[:12]`; `caso_id = caso_id_da_usina(usina_id)`; `evento`, `origem`, `regra`, `modo`,
  `estado_de` e `estado_para` conferidos nas listas do `dominios` (fora delas: `ValueError`, é código nosso, não fonte);
  `etm_codigo` → `equipamento_id` por `equipamento.equipamento_id`; `dados_cifrados` só quando há texto ou pessoa, com o
  contexto `f"banco/etm_casos/{id}/dados"`; `pessoa_hmac = quem["hmac"]` (vazio sem pessoa). `gravar_com` roda o `faz`
  com os eventos relidos **dentro da trava** (o molde do `cadeia_os._gravar`) e grava antes + novos.

- [ ] **Step 4: Corrigir a spec** (§7: a tabela de colunas com as quatro novas, o domínio de `evento` sem
  `aberto_por_os`/`em_conferencia` e com `movido`, e um parágrafo "Os passos do Fracttal não são gravados" com o porquê;
  §13, nas minhas escolhas: o estado sai do livro **e** da cópia do Fracttal, na ordem do relógio).

- [ ] **Step 5: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_livro.py tests/test_dados_camada.py
  tests/test_dados_organograma.py tests/test_dados_livros_trava.py` → PASS.

- [ ] **Step 6: Commit.** `git add nexus/dados/dominios.py nexus/dados/catalogo.py nexus/dados/explica.py
  nexus/performance/etm/livro.py tests/test_performance_etm_casos_livro.py docs/superpowers/specs/2026-12-03-performance-etm-casos-design.md`
  e `git commit -m "feat(performance): o livro nexus_etm_casos (eventos do caso de ETM, só cresce, texto cifrado)"`.

---

### Task 3: `mover_para`, no Python e no JS, com as mesmas 25 respostas

**Files:**
- Create: `nexus/performance/etm/fluxo.py`, `nexus/static/etm-casos.js` (só o começo: o IIFE e `EtmCasos.moverPara`)
- Test: `tests/test_performance_etm_casos_mover.py`

**Interfaces:**
- Produces (`fluxo.py`): `ESTADOS`, `COLUNAS = ("sug","abe","tra","con","res")`, `NOME = {"sug": "Sugerido", "abe":
  "Aberto", "tra": "Em tratamento", "con": "Em conferência", "res": "Resolvido", "des": "Descartado"}`, `QUEM_AGE =
  {"sug": "o analista confirma ou descarta", "abe": "o analista de ETM assume", "tra": "OS filhas e diagnóstico", "con":
  "OS concluídas, a conferir", "res": "nos últimos 30 dias"}`, `mover_para(de: str, para: str) -> dict` →
  `{"acao": "confirmar" | "resolver" | "reabrir" | "mover" | None, "aviso": str}`.
- Produces (`etm-casos.js`): `globalThis.EtmCasos.moverPara(de, para)` com a mesma saída.

A regra (a ordem dos testes importa; texto exato dos avisos):

```python
AVISO_CONFIRME = "Primeiro confirme o problema: solte o cartão no Aberto."
AVISO_SUGERIDO = "O Sugerido é a entrada do robô e de quem aponta: o caso confirmado não volta para lá."
AVISO_RESOLVIDO = "O caso resolvido volta pelo Aberto: soltar lá reabre, com um ciclo novo."
# de == para → {acao: None, aviso: ""}; de "sug": para "abe" → confirmar, senão AVISO_CONFIRME;
# para "sug" → AVISO_SUGERIDO; de "res": para "abe" → reabrir, senão AVISO_RESOLVIDO; para "res" → resolver; senão mover
```

- [ ] **Step 1: Escrever o teste que falha.** Uma tabela `ESPERADO` com as 25 combinações de `COLUNAS × COLUNAS` (a ação
  ou o aviso de cada uma, pela regra acima); `test_mover_para_no_python` confere `fluxo.mover_para` nas 25;
  `test_mover_para_no_node` (skip sem node, no molde do `test_pcm_quadro_arrastar_30_11.py`: `require` do arquivo e
  `globalThis.EtmCasos.moverPara`) confere as mesmas 25 no JS; `test_descartado_nao_e_coluna`: `mover_para("des","abe")`
  devolve aviso (o descartado não está no quadro) — `{"acao": None, "aviso": "O caso descartado não está no quadro."}`.

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_mover.py` → FAIL.

- [ ] **Step 3: Implementar** `fluxo.py` e o começo do `etm-casos.js` (`(function (raiz) { "use strict"; ...
  raiz.EtmCasos = { moverPara: moverPara }; })(typeof globalThis !== "undefined" ? globalThis : this);`).

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_mover.py` → PASS (o do node pula sem node).

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): mover_para (a regra do arrastar das ETMs) no Python e no JS"`
  com os três arquivos.

---

### Task 4: O estado do caso: `casos.passos` e `casos.montar`

O coração da entrega. Função pura: recebe o livro, a cópia do Fracttal, a das filhas e a ligação, e devolve os casos.

**Files:**
- Create: `nexus/performance/etm/casos.py`, `tests/etm_casos_apoio.py`
- Test: `tests/test_performance_etm_casos_fluxo.py`

**Interfaces:**
- Consumes: `fluxo.ESTADOS`, `fluxo.NOME`; o formato da OS da cópia (`leitura.dados()["os"]`: `os`, `wid`, `status`,
  `titulo`, `tipo`, `usina`, `codigo`, `responsavel`, `criada_iso`, `fim_iso`, `atividade_iso`); o da filha
  (`os_equipe._cartao`, as mesmas chaves).
- Produces:
  - `@dataclass Ciclo`: `n: int`, `aberto_em: datetime`, `origem: str` (`"pessoa"`, `"fracttal"`, `"migracao"`),
    `estado: str`, `mudou_em: datetime`, `pais: list[str]` (folios, na ordem de entrada), `filhas: dict[str, list[str]]`
    (folio pai → folios), `etms: list[str]`, `diagnostico_id: int | None`, `resolvido_em: datetime | None`,
    `resolvido_por: str` (`"pessoa"` / `"migracao"`), `posto_em_conferencia_em: datetime | None`,
    `apontado_id: str` (o `id` do 1º `apontado` do ciclo, para a frase), `passos: list[dict]`
  - `@dataclass Caso`: `caso_id: str`, `usina_id: int`, `ciclos: list[Ciclo]`, `antes: list[dict]` (o ciclo 0);
    propriedades `atual -> Ciclo`, `estado -> str`, `voltou -> int` (= `len(ciclos) - 1`)
  - `passos(eventos: list[dict], oss: list[dict], filhas: dict[str, list[dict]], ligadas: dict[str, dict]) -> list[dict]`
    (cada passo: `{"quando": datetime, "ordem": int, "tipo": str, "os": str, "linha": dict}`; `tipo` = o `evento` do
    livro, ou `os_criada`, `os_concluida`, `os_cancelada`, `filha_criada` do Fracttal)
  - `montar(eventos: list[dict], oss: list[dict], filhas: dict[str, list[dict]], ligadas: dict[str, dict],
    usina_da_os: Callable[[dict], tuple[int | None, str | None]]) -> tuple[dict[int, Caso], dict]` → `({usina_id:
    Caso}, {"sem_ligacao": int, "ignorados": int, "virada_em": datetime | None})`

**As regras do `montar`** (as linhas da 4.2 desta entrega; o que não está aqui não muda o estado e só vai à linha do tempo):
- **A virada (`virada_em`)** = o menor `registrado_em` de um `migracao` no livro inteiro. Sem nenhum: `({}, {...,
  "virada_em": None})`. Passos antes dela vão para `Caso.antes` (o ciclo 0) e não mudam nada.
- `migracao` (da usina): abre o ciclo 1 com `estado = estado_para`, `origem="migracao"`; `resolvido_em` =
  `data_id_conclusao` quando `res`. Os `os_ligada` de origem `migracao` põem as OS no ciclo 1 como pai; `aberto_em` do
  ciclo 1 = a `criada_iso` mais antiga delas (sem OS: o `registrado_em`).
- **Quando** de cada passo do Fracttal: `os_criada`/`filha_criada` = `criada_iso`; `os_concluida`/`os_cancelada` =
  `fim_iso`, senão `atividade_iso`, senão `criada_iso`. Empate de horário: os do Fracttal antes, depois os do livro na
  ordem da gravação.
- Só a OS ligada à usina conta (`usina_da_os(o)`); a que não liga soma `sem_ligacao` e não vira caso.

| Passo | No estado | Faz |
|---|---|---|
| `os_criada` | sem caso, `res`, `des` | ciclo novo (`n+1`), `abe`, origem `fracttal`, a OS entra como pai |
| `os_criada` | `sug` | `abe` no mesmo ciclo, a OS entra como pai |
| `os_criada` | `abe`, `tra`, `con` | a OS entra como pai; o estado fica |
| `apontado` | sem caso, `res`, `des` | ciclo novo, `sug`, origem `pessoa`, `apontado_id` |
| `confirmado` | `sug` | `abe`; com `modo="ligar"`, a OS do `os_folio` entra como pai |
| `os_ligada` | `sug`, `abe`, `tra`, `con` | a OS entra como pai (a mesma duas vezes: uma só) |
| `os_desligada` | em andamento | a OS sai do ciclo; depois, a regra da conclusão |
| `etm_escolhida` | em andamento | `etm_codigo` entra em `etms` (sem repetir) |
| `filha_criada` (pai no ciclo atual) | `abe` | `tra`; a filha entra em `filhas[pai]` |
| `diagnostico` | `abe` | `tra`; `diagnostico_id` |
| `diagnostico` | `tra`, `con` | `diagnostico_id` |
| `os_concluida`, `os_cancelada`, `os_desligada` | `abe`, `tra` | se o ciclo tem ao menos uma OS pai `Concluída` e nenhuma pai aberta (a `Cancelada` não conta para nenhum lado): `con` |
| `resolvido` | `abe`, `tra`, `con` | `res`, `resolvido_em`, `resolvido_por="pessoa"` |
| `reaberto` | `res` | ciclo novo, `abe`, origem `pessoa` |
| `movido` | `estado_de` ∈ `abe`,`tra`,`con` e = o estado atual; `estado_para` ∈ `abe`,`tra`,`con` | `estado_para`; para `con`, `posto_em_conferencia_em` |
| `comentario`, qualquer outro | — | só a linha do tempo |

Cada mudança de estado grava `mudou_em`. O passo de pessoa que não vale no estado (o 2º `reaberto`, o `confirmado` num
`abe`, o `movido` com `estado_de` velho) soma `ignorados` e só vai à linha do tempo: é isso que torna o evento repetido
inofensivo (Review Focus). Os passos de entregas futuras (`sugerido`, `descartado`, `sinal`, `conferencia_reprovou`)
também só vão à linha do tempo nesta entrega.

- [ ] **Step 1: Escrever o apoio dos testes** `tests/etm_casos_apoio.py`: `os_(folio, *, usina="Cliente X - Usina Alfa -
  MG", criada="2026-12-05T09:00", status="Em Processo", fim="", wid=None, titulo="Corretiva · ETM", responsavel="Pessoa
  A") -> dict`; `ev(evento, quando, *, usina_id=1, **campos) -> dict` (uma linha do livro com `registrado_em` em UTC e
  as colunas vazias); `liga(o) -> tuple` (usina "Alfa" → 1, "Beta" → 2, o resto → `(None, None)`); `VIRADA =
  ev("migracao", "2026-12-04T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20261101)` (uma usina
  qualquer, para haver virada).

- [ ] **Step 2: Escrever os testes que falham** (cada um chama `montar([VIRADA, ...], oss, filhas, ligadas, liga)` e
  olha `casos[1]`):
  - `test_sem_virada_nao_ha_caso`: sem `migracao` → `({}, virada_em None)` mesmo com OS nova;
  - `test_os_antes_da_virada_e_o_ciclo_0`: OS criada em 01/12 → nenhum caso da usina 1, e ela está em `antes` quando
    a usina tem `migracao`;
  - `test_os_nova_abre_o_caso_em_aberto`: OS criada em 05/12 → `estado == "abe"`, `atual.origem == "fracttal"`,
    `atual.pais == ["18480"]`;
  - `test_apontado_e_depois_os_nova`: `apontado` 05/12 08:00 + OS 05/12 09:00 → `abe` no ciclo 1 (`voltou == 0`);
  - `test_primeira_filha_poe_em_tratamento` e `test_diagnostico_poe_em_tratamento`;
  - `test_conclusao_de_todas_as_pai_poe_em_conferencia`: duas pai, uma concluída → `abe`; as duas → `con`; uma
    concluída e outra cancelada → `con`; só cancelada → fica;
  - `test_resolver_e_reabrir_abrem_ciclo_novo`: `resolvido` → `res`; `reaberto` → `abe`, `len(ciclos) == 2`,
    `voltou == 1`; OS nova depois do `res` → ciclo novo também;
  - `test_movido_a_mao_nao_e_desfeito_pelo_automatico`: `abe` com filha (→ `tra`), `movido` `tra→abe` às 10:00, OS pai
    concluída às 11:00 com outra pai aberta → fica `abe`; concluída a última às 12:00 → `con`;
  - `test_movido_com_estado_de_velho_e_ignorado`: `movido` `abe→con` quando o caso está `tra` → fica `tra`,
    `ignorados == 1`;
  - `test_evento_repetido_nao_muda_nada` (Review Focus): `reaberto` duas vezes, `confirmado` duas vezes, `apontado`
    duas vezes, `os_ligada` da mesma OS duas vezes → o mesmo resultado de uma vez só (`len(ciclos)`, `voltou`, `pais`);
  - `test_os_desligada_sai_e_pode_concluir`: pai A concluída, pai B aberta, `os_desligada` B → `con`;
  - `test_os_sem_ligacao_conta_e_nao_vira_caso`: usina "Gama" → `contas["sem_ligacao"] == 1`, nenhum caso;
  - `test_virada_em_resolvido_com_data_da_conclusao` e `test_virada_com_os_ligadas_da_migracao` (o ciclo 1 com as OS,
    `aberto_em` = a mais antiga);
  - `test_empate_de_horario_fracttal_primeiro`: OS concluída e `movido` no mesmo segundo → o `movido` vale.

- [ ] **Step 3: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_fluxo.py` → FAIL.

- [ ] **Step 4: Implementar** `casos.py` (só `datetime`, `dataclasses` e o `fluxo`; nada de Flask). As horas do
  Fracttal ("2026-12-05T09:00") são de Brasília (`leitura.BRT`); as do livro, UTC: compare tudo com fuso.

- [ ] **Step 5: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_fluxo.py` → PASS.

- [ ] **Step 6: Commit.** `git commit -m "feat(performance): o estado do caso de ETM a partir do livro e da cópia do
  Fracttal (casos.montar)"` com `casos.py`, o apoio e o teste.

---

### Task 5: A cópia das filhas e das OS ligadas (`filhas.py`)

**Files:**
- Create: `nexus/performance/etm/filhas.py`
- Test: `tests/test_performance_etm_casos_filhas.py`

**Interfaces:**
- Consumes: `os_equipe.filhas(wid) -> list[dict]`, `os_equipe.ler_os(folio) -> dict | None`,
  `fracttal_conta.de_fundo(nome, fn)`, `ligacoes.pasta_dados(config)`, `leitura.marcar_uso` / o mesmo "usada nas
  últimas 2 h" do `leitura`.
- Produces:
  - `ARQUIVO = ("performance", "etm_filhas.json.gz")`, `FORMATO = 1`, `VALIDADE_S = 1800`
  - `dados() -> dict` → `{"filhas": {wid_pai: [cartão]}, "ligadas": {folio: cartão}, "lido": float, "erro": str}`
  - `reler(pais: list[dict], ligadas: list[str]) -> dict` (síncrona; devolve o novo `dados()`)
  - `pedir_releitura(app, pais: list[dict], ligadas: list[str]) -> None` (de fundo; síncrona com `TESTING`)
  - `manter_quente(app, fonte: Callable[[], tuple[list[dict], list[str]]]) -> None` (a thread chama `fonte()` dentro
    de `app.app_context()`; quem liga é o `instalar`, na tarefa 6), `limpar() -> None`

Regras: relê só a OS pai que **não está encerrada** — pai `Concluída`/`Cancelada` com todas as filhas da cópia
`Concluída`/`Cancelada` não se relê (a spec: "a filha concluída não se relê"); a pai sem `wid` não se relê. A falha de
uma pai não apaga o que a cópia já tinha dela (`erro` diz quantas falharam). O disco no molde do `leitura._gravar`
(rascunho com pid e thread, `os.replace`); o formato diferente é ignorado na subida. O `manter_quente` acorda a cada 60 s
e relê quando a cópia passou de 30 min **e** a tela foi usada nas últimas 2 h; os pais e as ligadas vêm da `fonte` (na tarefa 6, `retrato.pais_e_ligadas`: as OS pai e ligadas dos
casos `abe`, `tra`, `con`).

- [ ] **Step 1: Escrever os testes que falham** (com `app.config["NEXUS_DADOS"] = str(tmp_path)` e `os_equipe.
  _ler_fracttal` dublado para `id_parent_wo` e `wo_folio`): `test_rele_as_pai_abertas_e_grava_no_disco` (o arquivo
  existe, `dados()["filhas"]["901"]` tem as filhas); `test_pai_encerrada_nao_se_rele` (conta os pedidos: zero para a pai
  concluída com filhas concluídas); `test_falha_de_uma_pai_mantem_a_copia` (a 2ª leitura levanta → as filhas de antes
  continuam, `erro` não vazio); `test_ligadas_vem_por_ler_os`; `test_subida_le_o_disco` (`limpar()` e `dados()` devolve o
  que estava no arquivo); `test_formato_diferente_e_ignorado`.

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_filhas.py` → FAIL.

- [ ] **Step 3: Implementar** `filhas.py`.

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_filhas.py tests/test_casca_porteiro.py` →
  PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): a cópia das filhas das OS pai dos casos, relida por trás de
  30 em 30 min"`.

---

### Task 6: O retrato e as ações das pessoas

**Files:**
- Create: `nexus/performance/etm/retrato.py`, `nexus/performance/etm/acoes.py`
- Modify: `nexus/performance/etm/__init__.py` (`instalar`: `filhas.manter_quente(app, lambda:
  retrato.pais_e_ligadas(retrato.retrato()))`)
- Test: `tests/test_performance_etm_casos_acoes.py`

**Interfaces:**
- Consumes: `livro.ler`, `livro.gravar_com`, `livro.novo_evento`, `livro.caso_id_da_usina`, `casos.montar`,
  `fluxo.mover_para`, `leitura.dados()`, `filhas.dados()`, `campo.visao._Base` (`lig.usina`, `onde(uid)`, `por_id`),
  `marcas.DIAGNOSTICOS`, `AC._quem`, `AC._cofre`, `AC.Recusada`, `AC.TEXTO_MAX`.
- Produces (`retrato.py`):
  - `@dataclass Retrato`: `casos: dict[int, Caso]`, `contas: dict`, `oss: dict[str, dict]` (folio → OS da cópia, das
    filhas ou das ligadas), `etms_da_usina: dict[int, list[str]]` (códigos da ETM no Fracttal por usina), `usina:
    Callable[[int], dict]` (`{"usina", "cliente"}` do cadastro), `lido: bool`, `filhas_lidas: bool`, `virada: bool`,
    `erro: str`
  - `retrato() -> Retrato` (sem a cópia do Fracttal lida: `lido=False` e `casos={}`, Review Focus)
  - `caso_por_id(r: Retrato, caso_id: str) -> Caso | None`; `caso_da_os(r: Retrato, folio: str) -> Caso | None` (a OS
    em algum ciclo; senão o caso da usina dela)
  - `pais_e_ligadas(r: Retrato) -> tuple[list[dict], list[str]]` (o que o `filhas.manter_quente` relê)
- Produces (`acoes.py`): `ACOES = ("confirmar", "ligar_os", "desligar_os", "etm", "diagnostico", "comentar",
  "resolver", "reabrir", "mover")`;
  - `executar(caso_id: str, acao: str, dados: dict, usuario, pode_agir: bool) -> dict` → `{"ok": True, "mensagem":
    str, "ir": dict | None}` (`ir` = `{"etm", "observacao"}`: a rota monta o endereço do Criar OS com
    `vista.criar_os_url`, tarefa 9); levanta `AC.Recusada` (texto para a pessoa) e `Conflito(AC.Recusada)` (o 409 da página velha)
  - `apontar(usina_id: int, texto: str, usuario) -> dict` (todos com a tela; exige a pessoa)

As regras de cada ação (o estado é o do retrato **relido dentro da trava**, pelo `livro.gravar_com`; sem
`retrato().lido`: `Recusada("A leitura do Fracttal ainda não terminou: tente em 1 minuto.")`):

| Ação | Vale em | Grava | Pede |
|---|---|---|---|
| `confirmar` | `sug` | `confirmado` (`modo`), mais `os_ligada` no `ligar` e `etm_escolhida` com a ETM | `modo` ∈ abrir/ligar/sem; `etm` obrigatório quando a usina tem 2+ ETMs; `os_folio` no `ligar` (conferido por `os_equipe.ler_os`); no `abrir`, devolve `ir` com a ETM e a observação |
| `ligar_os` / `desligar_os` | `sug`,`abe`,`tra`,`con` | `os_ligada` / `os_desligada` | `os_folio` (ligar: a OS existe e não está no ciclo; desligar: está) |
| `etm` | em andamento | `etm_escolhida` | `etm` ∈ ETMs da usina |
| `diagnostico` | `abe`,`tra`,`con` | `diagnostico` | `diagnostico_id` ∈ `marcas.DIAGNOSTICOS` |
| `comentar` | qualquer | `comentario` | texto (exige a pessoa; todos com a tela) |
| `resolver` | `abe`,`tra`,`con` | `resolvido` | texto obrigatório |
| `reabrir` | `res` | `reaberto` | texto opcional |
| `mover` | pelo `mover_para(de_fresco, para)` | `movido` (`estado_de`, `estado_para`) ou, no `reabrir`, `reaberto` | `de` (o que a página viu) e `para`; `de != de_fresco` → `Conflito("O caso já está em {NOME}: a página vai recarregar.")`; `confirmar`/`resolver` → `Conflito` com `janela` (a página abre a janela); aviso → `Recusada(aviso)` |

Todas, menos `comentar` e `apontar`, exigem `pode_agir` (`Recusada("Só o setor Performance mexe no caso.")`). O texto
passa pelo `" ".join(texto.split())`, vazio recusa quando obrigatório, e corta em `AC.TEXTO_MAX` com a recusa "Até 2000
caracteres". Usina sem ETM no Fracttal: o `confirmar` só aceita `modo="sem"` e a mensagem leva "ETM sem cadastro no
Fracttal". O `apontar` na usina com caso em andamento grava o `apontado` (vai à linha do tempo) e diz "A usina já tem
um caso em {NOME}: o apontamento foi para a linha do tempo dele".

- [ ] **Step 1: Escrever os testes que falham** (fixture: `banco` do `test_engenharia_etm`, `leitura.dados` e
  `filhas.dados` dublados com OS do `etm_casos_apoio`, `retrato._base` dublado com a ligação falsa, um `migracao` já
  gravado): um teste por linha da tabela (vale e não vale); `test_pagina_velha_recebe_conflito` (Review Focus: `mover`
  com `de="abe"` quando o caso está `con` → `Conflito`, nada gravado); `test_duplo_reabrir_grava_um` (o 2º → `Recusada`
  "O caso não está resolvido"); `test_confirmar_com_duas_etms_exige_escolha` e `test_usina_sem_etm_so_confirma_sem_os`
  (Review Focus); `test_sem_leitura_do_fracttal_recusa` (Review Focus); `test_fora_do_setor_so_comenta_e_aponta`;
  `test_admin_sem_pessoa_age_mas_nao_comenta`; `test_texto_so_de_espacos_recusa` e `test_texto_longo_recusa`.

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_acoes.py` → FAIL.

- [ ] **Step 3: Implementar** `retrato.py` (o `_base()` é `campo.visao._Base()`, que o teste dubla; o `usina_da_os(o)`
  = `b.lig.usina(o["usina"], o["codigo"] or "")`; `etms_da_usina` pelo `leitura.dados()` das ETMs ligadas a cada usina)
  e `acoes.py`.

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_acoes.py` → PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): as ações do caso de ETM, conferidas com o estado fresco
  dentro da trava"`.

---

### Task 7: A virada (ensaio em planilha, gravação com o OK)

**Files:**
- Create: `nexus/performance/etm/virada.py`, `ferramentas/etm_virada.py`
- Test: `tests/test_performance_etm_casos_virada.py`

**Interfaces:**
- Consumes: `leitura.dados()["os"]`, `marcas.ler()`/`marcas.estado`/`marcas.encerrada_em`, `filhas.reler`,
  `livro.gravar_com`, `livro.novo_evento`, `retrato._base`.
- Produces:
  - `planejar(oss: list[dict], marcas_por_os: dict[str, dict], filhas: dict[str, list[dict]], usina_da_os) -> dict` →
    `{"casos": [{"usina_id": int, "estado": str, "oss": [folio], "data_id_conclusao": int | None, "por": str}],
    "sem_ligacao": [folio], "contas": {estado: int}}`
  - `planilha(plano: dict, nome_da_usina: Callable[[int], str]) -> bytes` (`.xlsx`: aba "Casos" com usina, estado, OS,
    data da conclusão; aba "Sem ligação"; aba "Contas")
  - `gravar(plano: dict) -> int` (quantos casos; `AC.Recusada("A virada já rodou em DD/MM")` se o livro já tem `migracao`)

Regra (spec 9), por usina com OS de ETM na cópia: alguma OS **aberta** no Fracttal → `abe` (`tra` se alguma aberta tem
filha), com as abertas no ciclo; todas concluídas e alguma com `marcas.encerrada_em(...) is None` ou em acompanhamento
sem o finalizado → `con`, com essas no ciclo; o resto → `res`, `data_id_conclusao` = a maior `fim_iso` em `AAAAMMDD`,
sem OS no ciclo. Cancelada não conta como aberta. `gravar`: um `migracao` (`estado_para`, `data_id_conclusao`, origem
`migracao`) e um `os_ligada` (origem `migracao`) por OS do ciclo, tudo num `gravar_com` só.

A linha de comando, no molde de `ferramentas/carregar_dados.py` (abre o app com o `.env` do servidor): `--ensaio
<saida.xlsx>` relê o Fracttal e as filhas das OS abertas, planeja, grava a planilha e imprime as contas; `--gravar`
planeja de novo e grava. **Parada obrigatória:** o ensaio vai ao Levi (a planilha anexada) e só com o OK dele roda o
`--gravar` (dado novo no banco).

- [ ] **Step 1: Escrever os testes que falham:** `test_aberta_vira_aberto`, `test_aberta_com_filha_vira_tratamento`,
  `test_concluida_sem_finalizado_vira_conferencia`, `test_acompanhamento_sem_finalizado_vira_conferencia`,
  `test_tudo_finalizado_vira_resolvido_com_a_data`, `test_cancelada_nao_conta_como_aberta`,
  `test_sem_ligacao_vai_para_a_aba_propria`, `test_planilha_abre_no_openpyxl`, `test_gravar_e_montar_concordam` (depois de
  `gravar`, `casos.montar` dá a cada usina o estado do plano), `test_virada_nao_roda_duas_vezes`.

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_virada.py` → FAIL.

- [ ] **Step 3: Implementar** `virada.py` e `ferramentas/etm_virada.py`.

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_virada.py` → PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): a virada dos casos de ETM (ensaio em planilha; grava só com
  o OK)"`.

---

### Task 8: O que a tela mostra (`vista.py`)

**Files:**
- Create: `nexus/performance/etm/vista.py`
- Test: `tests/test_performance_etm_casos_vista.py`

**Interfaces:**
- Consumes: `Retrato`, `Caso`, `Ciclo`, `fluxo.NOME`, `fluxo.QUEM_AGE`, `fluxo.COLUNAS`, `livro.abrir` (a frase do
  apontado; quem chama passa os textos já abertos).
- Produces:
  - `cartao(caso: Caso, r: Retrato, textos: dict[str, dict], hoje: date) -> dict` (`textos`: `id` do evento →
    `livro.abrir`) com `caso_id`, `estado`, `os_topo`
    (`"OS 18431"` / `"Sem OS"`), `sinal` (classe: `info`, `ale`, `ok`, `des`), `sinal_palavra`, `regra`,
    `voltou`, `usina`, `cliente`, `frase`, `etm`, `n_os`, `responsavel`, `quando` (`"12 dias"`, `"1 dia"`, `"hoje"`;
    no `res`: `"em dd/mm"`), `quando_mal` (≥ 30 dias e não resolvido), `novo_hoje`, `origem`, `mes`
  - `colunas(cartoes: list[dict], hoje: date) -> list[dict]` (`id`, `nome`, `h`, `n`, `unidade` "caso"/"casos",
    `novas`, `pico`, `largura` %, `cartoes` ordenados por `quando` desc; o Resolvido só com `resolvido_em` nos últimos
    30 dias; o descartado fora)
  - `parecer(cartoes: list[dict]) -> str`, `conta(visiveis: list[dict], total: int) -> str` (HTML com `<b
    class="gc-num">`; o texto escapado)
  - `CAMPOS_PAINEL = (("cli","Cliente","Todos os clientes","clientes"), ("usina","Usina","Todas as usinas","usinas"),
    ("estado","Estado","Todos os estados","estados"), ("origem","Origem","Todas as origens","origens"), ("regra","Regra
    do robô","Todas as regras","regras"), ("resp","Responsável","Todos os responsáveis","responsáveis"), ("mes","Aberto
    em","Qualquer mês","meses"))`
  - `valor(cartao: dict, campo: str) -> str`, `filtros_da_url(args) -> tuple[dict[str, set[str]], str]` (os repetidos
    da URL, `args.getlist`; `q` à parte), `filtrar(cartoes, filtros, q) -> list[dict]` (busca sem acento nem caixa em
    usina, cliente, OS, responsável e frase), `painel(cartoes, filtros, q) -> dict` (o `#qf_dados`: `campos`,
    `valores`, `linhas` só com a busca aplicada, `fora: []`, no formato do `pcm.quadro.painel_filtros`)

Os textos (exatos; sem robô nesta entrega, o sinal sai da origem e do estado, e a entrega 2 troca pela régua):
- `sinal`/`sinal_palavra`: `sug` → `info`/"Apontado"; `abe`,`tra`,`con` com OS → `ale`/"Em OS", sem OS → `info`/"Sem OS";
  `res` → `ok`/"Normal"; `des` → `des`/"Descartado".
- `regra` (linha do tipo): origem `pessoa` → "Apontado"; `fracttal` → "OS do Fracttal"; `migracao` → "Antes dos casos".
  `valor(c, "regra")` = "Sem regra do robô" nesta entrega; `valor(c, "origem")`: "Pessoa", "Fracttal", "Virada".
- `frase`: o texto do apontado; senão o `titulo` da OS pai mais recente; sem OS: "Sem OS no ciclo"; no `res`:
  "Resolvido em dd/mm pelo analista" ou "Resolvido em dd/mm (antes dos casos)".
- `etm` (spec 4.1): as `etms` do ciclo; senão os códigos das OS pai do ciclo que são ETM da usina; senão a única ETM
  da usina no Fracttal; sem nenhuma: "ETM sem cadastro no Fracttal".
- `responsavel`: o `responsavel` da OS pai mais recente do ciclo (sem: "Sem responsável" no filtro, vazio no cartão).
- `mes`: o mês do `aberto_em` do ciclo atual, `"dez/2026"`.
- `parecer`: "**N usinas com a ETM em caso aberto.** S sugestões esperam o analista; V casos voltaram depois de
  resolvidos. O mais antigo é X, há D dias." com o singular ("1 usina", "1 sugestão espera", "1 caso voltou depois de
  resolvido"), "nenhuma sugestão espera o analista", sem a frase do V quando zero, e só "Nenhuma usina com a ETM em caso
  aberto." quando zero.
- `conta`: "**N**[ de M] casos · **S** sugerido(s)" e " · **D** descartados na lista" quando há descartado visível.

- [ ] **Step 1: Escrever os testes que falham:** o cartão de cada estado (as chaves e os textos acima);
  `test_quando_conta_no_dia_de_brasilia` (Review Focus: `mudou_em` 01:30 UTC de 04/12 com hoje 03/12 → `novo_hoje`);
  `test_vermelho_a_partir_de_30_dias`; `test_resolvido_so_30_dias_no_quadro`; `test_parecer_singular_plural_e_zero`;
  `test_painel_no_formato_do_pcm` (as chaves, os índices `-1` para sem valor, os escolhidos que a busca não tem ficam no
  fim de `valores`); `test_filtros_varios_valores_e_busca_sem_acento` ("fernandopolis" acha "Fernandópolis").

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_vista.py` → FAIL.

- [ ] **Step 3: Implementar** `vista.py`.

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_vista.py` → PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): o cartão, as colunas, o parecer e os filtros dos casos de ETM"`.

---

### Task 9: O `observacao` no Criar OS

**Files:**
- Modify: `nexus/torres/oscreator/os_creator/os_web/tradicional_web.py` (`sugestao`), `templates/tradicional.html`
  (`#sug` ganha `data-sug-observacao`), `static/tradicional.js` (`sugerir()` põe no `#obs` vazio)
- Modify: `nexus/performance/etm/vista.py` (`criar_os_url`)
- Test: `tests/test_oscreator_tradicional_observacao_etm.py`

**Interfaces:**
- Produces: `sugestao(assets, args)` devolve também `observacao: str` (o `args.get("observacao")`, `" ".join(split())`,
  até 1000 caracteres; vazio sem); `vista.criar_os_url(etm_codigo: str, observacao: str, pai: dict | None = None) ->
  str` = `na_raiz("/os/_nexus/ir") + "?" + urlencode({"url": "/os/tradicional?" + urlencode({"ativo": etm_codigo,
  "observacao": observacao, + "os_pai": pai["wid"], "os_pai_folio": pai["os"] quando há pai})})` (pelo `/os/_nexus/ir`,
  que mantém a consulta inteira; o `/os/_nexus/criar` corta tudo menos o `ativo`).
- A observação do Confirmar: `"Caso de ETM · {usina}: {frase}"`; da filha: `"Caso de ETM · {usina} · filha da OS {folio}"`.

- [ ] **Step 1: Escrever os testes que falham:** `test_sugestao_leva_a_observacao` (com espaços e quebras → uma linha;
  1500 caracteres → 1000); `test_template_poe_no_sug`; `test_criar_os_url_passa_pelo_ir` (o `url` decodificado tem
  `ativo`, `observacao` e, com pai, `os_pai` e `os_pai_folio`); `test_sem_observacao_nada_muda` (a Nova solicitação, que
  usa a mesma `sugestao`, segue igual).

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_oscreator_tradicional_observacao_etm.py` → FAIL.

- [ ] **Step 3: Implementar.**

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_oscreator_tradicional_observacao_etm.py tests -k "tradicional or
  solic"` → PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(oscreator): o Criar OS aceita a observacao (o caso de ETM abre a OS com o
  sinal escrito)"`.

---

### Task 10: A tela: Quadro, Lista e filtros

**Files:**
- Modify (reescrever): `nexus/torres/performance/etm_tela.py`, `nexus/torres/performance/templates/performance/etm.html`
- Create: `nexus/static/etm.css`
- Modify: `nexus/static/engenharia.css` (tirar as regras `.etm-*` que nenhum template usa mais: confira com
  `grep -rn "etm-" nexus/torres nexus/templates`)
- Modify: `tests/test_performance_etm.py` (os testes da tela antiga: planner, finalizar em lote, seletor Por ETM | Por OS,
  comentário avulso pela tela saem; a cópia, o `reler_os` e os endereços antigos ficam, ajustados)
- Test: `tests/test_performance_etm_casos_tela.py`

**Interfaces:**
- Consumes: `retrato.retrato`, `vista.*`, `leitura.pedir_releitura` / `marcar_uso`, `_quem_pode_etm`, `ST.acesso`.
- Produces: `GET /t/performance/etm` (`?visao=lista`, os filtros repetidos `cli`, `usina`, `estado`, `origem`, `regra`,
  `resp`, `mes`, `q`; `?caso=<id>` abre a gaveta ao carregar); o JSON `#etm-dados` = `{"pode": bool, "pessoa": bool,
  "caso": str, "casos": {caso_id: {"usina", "estado"}}}`.
- Sai: `POST /etm/finalizar`, `GET /etm/usina/comentarios`, `POST /etm/usina/comentar` (o comentário do caso entra na
  tarefa 11; o livro do avulso fica, só leitura, na linha do tempo).

A página, de cima para baixo (spec 8 e o mockup aprovado `docs/mockups/etm-casos.html`): eyebrow, título com o "!"
(o caso, o fluxo, a conta "N OS sem ligação"), as abas **Casos** e **Satélite** (link para `/etm/satelite`), o parecer,
a barra no modelo A do Quadro (copie a estrutura de `nexus/templates/pcm/quadro.html:100-152`: `form[data-q-barra]`,
`#q`, `#qf_botao`, `#qf_n`, `#qf_veu`, `#qf_painel`, `#qf_fechar`, `#qf_limpar`, `#qf_aplicar`, `#qf_nalt`,
`#qf_etiquetas`, `.qf-cel[data-filtro]` > `details.qf-multi[data-nome]`), à direita o segmentado **Quadro | Lista**
(links) e **Apontar problema** (o Exportar entra na entrega 4), as etiquetas e a conta, o `<script type="application/json"
id="qf_dados">` e o `pcm-quadro-filtros.js`; o quadro `q-rolo` > `q-quadro` (`--cols:5`) > `section.q-col[data-estado]`
com o cabeçalho do PCM e os cartões `.q-cartao.q-e--{sinal}` (`data-caso`, `draggable` só com `pode`, `role="button"`,
`tabindex="0"`); no pé do Sugerido, "N descartados em 30 dias · ver na lista" só quando N > 0; a Lista em tabela. Carrega
`nexus.css`, `pcm.css`, `etm.css`, `pcm-quadro-filtros.js`, `lista-sugestoes.js` e `etm-casos.js`. Os endereços
`#planner`, `#historico`, `#abertas`, `#fechamentos` caem em Casos (o `etm-casos.js` limpa o hash).

Os estados especiais: sem a virada (`not r.virada`): "Os casos começam na virada, que ainda não rodou." e nenhum quadro;
sem a cópia do Fracttal (`not r.lido`): "Lendo as OS de ETM no Fracttal: os casos aparecem quando a 1ª leitura
terminar." e nenhum quadro (Review Focus); sem a cópia das filhas (`not r.filhas_lidas`), o quadro sai com a linha "As
OS filhas ainda estão sendo lidas: um caso pode aparecer em Aberto em vez de Em tratamento."; a releitura pedida como
hoje (`pedir_releitura(esperar=False)`).

- [ ] **Step 1: Escrever os testes que falham:** `test_tela_tem_os_ids_que_o_script_dos_filtros_espera` (lê o
  `pcm-quadro-filtros.js`, acha cada `getElementById("...")` e confere o id no HTML; o `#qf_dados` é JSON com `campos`,
  `valores`, `linhas`, `fora`); `test_cinco_colunas_com_a_conta` ("6 casos"/"1 caso"); `test_quem_e_do_setor_arrasta_e_
  quem_e_de_fora_nao` (`draggable="true"` / `"false"`; o de fora sem o setor, mas com a tela, vê 200);
  `test_filtro_pela_url` (`?estado=Aberto&estado=Em tratamento` só mostra os dois); `test_lista_tem_descartados_e_
  resolvidos_antigos`; `test_sem_copia_do_fracttal_nao_desenha_o_quadro` e `test_sem_virada_avisa` (Review Focus);
  `test_rotas_antigas_sairam` (`/etm/finalizar` 404/405); `test_texto_escapado` (apontado com `<script>` aparece como
  `&lt;script&gt;` no cartão); `test_os_scripts_da_tela_compilam_no_node` (`node --check` no `etm-casos.js` e nos
  `<script>` inline).

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_tela.py` → FAIL.

- [ ] **Step 3: Implementar** a rota, o template e o `etm.css` (as cores do sinal `.q-e--crit/sev/ale/info/ok/des
  { --q-cor }` e `.q-st--*` no semáforo do Nexus, como no mockup; nada que o `pcm.css` já tenha).

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_tela.py tests/test_performance_etm.py` →
  PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): a tela das ETMs em casos (Quadro e Lista no padrão do Quadro
  do PCM)"`.

---

### Task 11: A gaveta, as janelas, o arrastar e o Apontar

**Files:**
- Create: `nexus/performance/etm/linha_do_tempo.py`
- Modify: `nexus/torres/performance/etm_tela.py`, `templates/performance/etm.html` (os `<dialog>`), `nexus/static/
  etm-casos.js`, `nexus/static/etm.css`
- Test: `tests/test_performance_etm_casos_gaveta.py`

**Interfaces:**
- Consumes: `retrato`, `acoes.executar`, `acoes.apontar`, `vista`, `livro.abrir`, `os_acompanhamento` (os comentários
  das OS, como a rota `/etm/usina/comentarios` de hoje lia), `marcas.ler`, `comentarios.ler`/`da_usina`,
  `etm_tela.demandas_das`, a rota de hoje `/etm/usina/demanda` (fica), `/os/_nexus/engenharia/os/<wid>/comentar` (o
  comentário na OS, como hoje), `/os/_nexus/etm/os/<wid>/concluir` (a tarefa 12 tira o finalizar dele), `vista.criar_os_url` (tarefa 9).
- Produces:
  - `linha_do_tempo.fontes(usina: dict, folios: set[str]) -> dict` (`comentarios_os`, `marcas`, `avulsos`,
    `demandas` e um `erro_<fonte>` por fonte; prazo de 8 s, a que não responde vem vazia com o erro)
  - `linha_do_tempo.montar(caso: Caso, fontes: dict, textos: dict[str, dict]) -> list[dict]` (`textos` como no
    `vista.cartao`) → por ciclo, o mais novo
    primeiro: `{"ciclo": n, "rotulo": "Ciclo 2 · aberto em 05/12", "voltou_em": "05/12" | None, "passos": [{"iso",
    "quando", "tipo", "titulo", "quem", "texto", "os"}]}`; o ciclo 0 = "Antes dos casos"
  - `GET /t/performance/etm/caso/<caso_id>` → JSON `{"caso_id", "usina", "cliente", "estado", "estado_nome",
    "etiquetas", "fatos": {"Estado", "ETM", "OS", "Responsável", "Aberto há"}, "etms", "acoes": [as que a pessoa pode
    neste estado], "oss": [{"folio", "wid", "status", "titulo", "url", "concluir": bool, "filhas": [...]}],
    "comentar_em": [{"valor": "caso", "rotulo": "O caso (sem OS)"}, {"valor": "<wid>", "rotulo": "OS 18431"}],
    "linha_do_tempo", "erros", "diagnosticos": [[id, nome]], "criar_os": {"pai": url, "filha": {folio: url}}}`
  - `POST /t/performance/etm/caso/<caso_id>` (JSON `{"acao", ...}`) → 200 `{"ok", "mensagem", "ir"}`; 400 a recusa;
    403 sem permissão; 409 o conflito (`{"erro", "janela"?}`); `POST /t/performance/etm/apontar` (`{"usina_id",
    "texto"}`)

O JS (`etm-casos.js`), no desenho do mockup aprovado: clique ou Enter no cartão (e a linha da Lista) abre a gaveta
`dialog.q-det` (eyebrow "Caso de ETM · cliente", título, etiquetas, `q-fatos`, ações, "OS do caso" com pai e filhas, o
Concluir no Fracttal da pai aberta, Comentar em, linha do tempo por ciclo com o "Voltou em DD/MM"); as janelas
`<dialog>` por cima da gaveta (`showModal`): Confirmar (Abrir a OS pai, Ligar uma que existe, Sem OS agora; a ETM
digitável quando há 2+), Resolver (o Resolver desligado até ter texto), Apontar problema (a usina digitável e "o que
você viu"); o **Mover para** na gaveta (as colunas que o `moverPara` deixa); o arrastar: `dragstart`/`dragover`/`drop`,
`.q-col--alvo` no destino, `moverPara(de, para)` → aviso no `popover` de baixo, ou a janela, ou o POST `mover`, e, com
o ok, o aviso "{usina}: {de} → {para}" e o recarregar da página (os filtros ficam na URL); o 409 avisa e recarrega. Todo
texto que vem do servidor entra pelo `esc()` (ou `textContent`). O "Nova demanda" usa a rota de hoje.

- [ ] **Step 1: Escrever os testes que falham:** o JSON da gaveta (as chaves; `acoes` vazia para quem é de fora; as
  filhas embaixo da pai; `concluir` só na pai aberta); `test_linha_do_tempo_por_ciclo_com_o_ciclo_0` (a ordem, o rótulo,
  o "Voltou em"); `test_fonte_que_falha_vira_erro_e_o_resto_vem` (os comentários da OS levantam → `erros.comentarios_os`
  e a linha do tempo com o resto); `test_post_mover_grava_e_o_conflito_e_409`; `test_post_de_fora_do_setor_e_403_menos_
  comentar`; `test_apontar_pela_rota`; `test_moverPara_e_os_avisos_no_node` (o `etm-casos.js` carrega no node sem
  `document`: as funções de página só ligam com `document` presente).

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_gaveta.py` → FAIL.

- [ ] **Step 3: Implementar** `linha_do_tempo.py`, as rotas, os `<dialog>` e o JS.

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_gaveta.py tests/test_performance_etm_
  casos_tela.py` → PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): a gaveta do caso de ETM, as janelas, o arrastar e o Apontar"`.

---

### Task 12: O Concluir no Fracttal para de finalizar

**Files:**
- Modify: `nexus/torres/oscreator/etm_concluir.py` (198-217: sai o `M.marcar(osg, "finalizado", ...)` e o
  `comentar_fim`; o `reler_os` fica), o texto da mensagem ("Concluída no Fracttal." sem "e finalizada pela Performance")
- Modify: `tests/test_performance_etm.py` (a fixture `concluir` e os testes do POST)

**Interfaces:**
- Produces: o POST aceita `{folio, tarefas, comentario?}`; o comentário deixa de ser obrigatório e, quando vem, vai à
  OS pelo caminho do Comentar na OS (`os_acompanhamento.registrar_comentario`, nota no Fracttal + `nexus_engenharia_os`),
  sem o prefixo "Finalizado pela Performance: ". A OS já concluída recusa com "A OS N já está concluída no Fracttal."
  (sai o "use o Finalizar das concluídas").

- [ ] **Step 1: Ajustar os testes para falhar:** `test_concluir_nao_marca_finalizado` (o livro `nexus_engenharia_etm`
  sem evento novo depois do POST); `test_concluir_sem_comentario_vale`; a mensagem nova.

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm.py -k concluir` → FAIL.

- [ ] **Step 3: Implementar.** O `etm_concluir.py` para de importar o `texto_do_fim` e o `comentar_fim` (eles saem do
  `etm_tela.py` na tarefa 13, com a rota `marcar`, o último uso); o `COMENTARIO_FIM` fica, porque o
  `_primeiro_comentario` segue excluindo os comentários antigos que têm o prefixo.

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm.py` → PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(performance): o Concluir no Fracttal só conclui; o caso anda pela regra"`.

---

### Task 13: "Caso desta OS" na página da OS de ETM

**Files:**
- Modify: `nexus/torres/engenharia/__init__.py` (`_pagina_da_os`, 1215-1248: o `extra["etm"]` passa a `{"caso": {...},
  "checklist", "erro_checklist"}`; os kpis de `_faixa_da_etm` sem as marcas; as marcas de antes seguem na linha do tempo
  da página), `templates/engenharia/os_quadro.html` (101-139: o painel "Caso desta OS"), `nexus/torres/performance/
  etm_tela.py` (a rota `POST /etm/os/<int:folio>/marcar` sai)
- Modify: `tests/test_engenharia_etm.py` (os testes das marcações por OS: 471, 489, 513, 527, 582, 601)
- Test: `tests/test_performance_etm_casos_pagina_os.py`

**Interfaces:**
- Consumes: `retrato.retrato`, `retrato.caso_da_os`, `fluxo.NOME`, `marcas.DIAGNOSTICOS`.
- Produces: o painel `<h2>Caso desta OS</h2>` com o estado do caso, o diagnóstico do ciclo (o nome) e o link
  `/t/performance/etm?caso=<caso_id>` ("Abrir o caso"); sem caso: "Esta OS ainda não está num caso" e o link da tela;
  sem retrato (Fracttal ou livro fora): "O caso não respondeu agora" e a página segue.

- [ ] **Step 1: Escrever os testes que falham:** `test_pagina_da_os_mostra_o_caso` (o estado e o link);
  `test_pagina_da_os_sem_caso`; `test_pagina_da_os_com_o_retrato_fora` (200, o aviso); `test_marcar_saiu`
  (`POST /t/performance/etm/os/18431/marcar` → 404/405); os de `test_engenharia_etm.py` sobre o painel antigo ajustados
  para o novo.

- [ ] **Step 2: Rodar e ver falhar.** `python -m pytest -q tests/test_performance_etm_casos_pagina_os.py` → FAIL.

- [ ] **Step 3: Implementar.** Saem do `etm_tela.py` a rota `etm_os_marcar`, o `texto_do_fim` e o `comentar_fim`. De
  passagem, corrigir os dois restos que já estão errados e moram aqui: `_ROTAS_DA_OS`
  (1375) cita `"torre_engenharia.etm_os"`, que não existe mais (→ `"torre_performance.etm_os"`), e o `login_fracttal`
  (1303) monta `/t/engenharia/{tela_id}/os/...` (→ a torre da tela).

- [ ] **Step 4: Rodar.** `python -m pytest -q tests/test_performance_etm_casos_pagina_os.py tests/test_engenharia_etm.py`
  → PASS.

- [ ] **Step 5: Commit.** `git commit -m "feat(engenharia): a página da OS de ETM mostra o caso no lugar das marcações"`.

---

### Task 14: Os CLAUDE.md, a suíte, a bancada e o navegador

**Files:**
- Modify: `nexus/torres/performance/CLAUDE.md` (a seção ETMs **corrigida**, não empilhada: o caso, o fluxo, o livro,
  as cópias, as rotas, quem pode, a virada, a prova), `nexus/performance/CLAUDE.md` (o pacote `etm/`),
  `nexus/torres/engenharia/CLAUDE.md` (a página da OS de ETM com o "Caso desta OS"; a regra da ETM saiu da pasta),
  `nexus/dados/CLAUDE.md` (a tabela "O que existe", linhas 75-76: o fato novo)

- [ ] **Step 1: Escrever os CLAUDE.md.**

- [ ] **Step 2: A suíte toda.** `python -m pytest -q` a partir de `C:/GridcoAuto/wt/nexus-etm-casos` → PASS, e a última
  linha conta 0 chamadas às fontes pagas.

- [ ] **Step 3: A bancada local** (OS inventadas, no molde do `bancada_etm.py` do scratchpad, com `NEXUS_DADOS` numa
  pasta do scratchpad e o `pg_falso`): a virada gravada na bancada, um caso em cada coluna, um voltou, um sem OS.

- [ ] **Step 4: O navegador** (o painel do app, nunca janela no notebook do Levi): desktop e 375 px, os dois temas, com
  alguém do setor Performance (arrasta, Mover para, Confirmar, Resolver, Reabrir, Apontar, comentar, Concluir) e alguém
  de fora (lê, comenta, aponta; o cartão não arrasta). Os filtros pela URL, a cascata e as etiquetas.

- [ ] **Step 5: Commit.** `git commit -m "docs(performance): ETMs em casos nos CLAUDE.md"`.

- [ ] **Step 6: Parar e mostrar ao Levi** (a tela na bancada e o ensaio da virada com o dado real, a planilha anexada).
  A virada gravada e a subida (em lote, fora do período solar) só com o OK dele.
