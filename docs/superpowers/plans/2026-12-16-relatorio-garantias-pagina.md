# O relatório de Garantias como página — plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o "Exportar relatório" de Garantias baixa a página HTML no estilo da analista de chamados, e o Início de
Chamados ganha a barra por fornecedor e os números de com quem está.

**Architecture:** o servidor monta os dados do quadro (`relatorio_chamados.dados`) e desenha um template HTML sozinho
(dados em JSON, CSS, JS e logo embutidos). O JS da página filtra, ordena, abre o histórico, imprime e gera o `.xlsx`. O
Início só reconta os cartões que já guarda.

**Tech Stack:** Flask/Jinja (o clone do OS Creator), JS puro, pytest.

**Spec:** `docs/superpowers/specs/2026-12-16-relatorio-garantias-pagina-design.md`

## Global Constraints
- pt-BR, sem emoji, nome de colega e de cliente real fora de arquivo versionado (fixtures com nomes de mentira).
- Página: navy `#090d18`, verde `#b5d334`, logo `os_creator/assets/grid-logo.png` em data URI; abre sem rede.
- Início: cor só por token do `nexus.css`; larguras de quebra só 480, 640, 820, 900, 1100, 1180.
- Nada vai ao Fracttal: tudo sai do quadro guardado (`rotas_acomp._montar(False)`).

## Review Focus
- Texto de observação com `</script>`, aspas ou quebra de linha: a página não pode quebrar (`|tojson`).
- Cliente sem chamado em andamento e só com concluídos: a página abre com a aba vazia dita, sem erro.
- Fornecedor vazio: a barra o chama "Sem fornecedor" (como a dela).
- O `.xlsx` precisa abrir no Excel: conferido abrindo o gerado com o openpyxl.
- A página a 375 px: topo, números e tabela sem estourar (a tabela rola dentro do cartão).

---

### Task 1: os dados da página
**Files:** Modify `nexus/torres/oscreator/os_creator/os_web/relatorio_chamados.py` (troca `modelo`/`gerar` por
`dados`), `os_web/acomp_web.py` (`cartao` ganha `fim_iso`). Test: `tests/test_oscreator_relatorio_pagina_16_12.py`.

**Interfaces — Produces:** `dados(cards, cliente: str | None, hoje: dt.datetime, obs: list, notas: dict, lido_em: str)
-> dict` com `{"cliente", "todos", "lidoEm", "abertos": [...], "concluidos": [...]}`; cada item `{os, cliente, usina,
ativo, tipo, forn, ticket, st, com, dias, cd, cm, hist: [{d, t}]}`, concluído com `fechado` (AAAA-MM-DD). `cliente`
None = todos. `obs` = `obs_store.vigentes(listar())`; `notas` = {nº: nota da OS} (o histórico da retroativa).

- [ ] Teste: andamento e concluídos separados; `com` = Fabricante/Grid/Cliente/Standby/Sem status; `st` vazio vira
  "Sem status (novo)"; `cd`/`cm` = a última obs (tipo obs); `hist` do mais novo ao mais antigo, com a abertura no fim;
  retroativa traz o histórico da nota sem a linha excluída; cancelada fora; `cliente` None traz todos.
- [ ] Implementar; rodar; commit.

### Task 2: a página, a rota e o diálogo
**Files:** Create `os_web/templates/relatorio_chamados.html`. Modify `os_web/rotas_acomp.py` (`relatorio`),
`os_web/templates/acomp.html` (diálogo: "Todos os clientes" e o texto), `os_web/static/acomp.js` (nome `.html`/`.zip`).
Tests: o mesmo arquivo + atualizar `tests/test_oscreator_garantias_28_10.py` e `..._exportar_os_13_11.py`.

- [ ] Teste: um cliente → `text/html` com o título "Chamados em Garantia - Cliente A", `data:image/png;base64`, o JSON;
  dois → `.zip` de `.html`; `__todos__` → "Todos os clientes"; nenhum → 400; texto com `</script>` não fecha o script.
- [ ] Implementar a página no molde da dela (abas, números, barra por fornecedor, filtros, tabela que ordena, linha que
  abre o histórico, Exportar PDF por `window.print` com `@media print`, Exportar Excel por um `.xlsx` montado em JS: zip
  sem compressão com CRC32, `inlineStr`, cabeçalho em negrito); rodar; commit.
- [ ] Prova no navegador (bancada falsa): filtros, ordem, histórico, 375 px, e o `.xlsx` gerado aberto no openpyxl.

### Task 3: o Início de Chamados
**Files:** Modify `nexus/inicio/chamados_vista.py` (`fab["linhas"][i]["partes"]` e `fab["leg"]`),
`nexus/templates/_inicio_chamados.html` (os painéis "Por fabricante" e "Com quem está"), `nexus/static/inicio-chamados.css`.
Test: `tests/test_inicio_chamados_12_12.py`.

- [ ] Teste: cada fabricante traz as partes por com quem está, somando o total, com a largura relativa ao maior; o
  painel desenha a barra empilhada e os três números.
- [ ] Implementar; rodar `tests/test_inicio_chamados_12_12.py tests/test_tema.py tests/test_larguras_de_quebra.py`; commit.

### Task 4: docs, revisão e subida
- [ ] README do OS Creator (a seção do relatório de 28/10 corrigida), `nexus/inicio/CLAUDE.md` (a tabela dos painéis).
- [ ] Revisão de design (ui-design-review) da página e do Início; suíte da área; OK do Levi; push; conferir no ar.
