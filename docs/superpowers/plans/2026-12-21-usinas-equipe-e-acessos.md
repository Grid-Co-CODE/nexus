# Início › Usinas: equipe como na intranet, fonte da tabela, busca nos acessos — plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar no Início › Usinas, a partir do desenho aprovado: o cartão da equipe com o desligado marcado e os celulares, a fonte maior na tabela e a busca e o destaque de linha nos acessos.

**Architecture:** `nexus/inicio/usinas.py` põe os dados novos no JSON da página. `nexus/static/inicio-usinas.js` desenha, e `inicio-usinas.css` dá o estilo. A página nunca espera, porque lê a cópia em memória.

**Tech Stack:** Flask, Jinja, JS sem framework, pytest. O banco é falso, o de `tests/test_campo_visao.py`.

**Spec:** `docs/superpowers/specs/2026-12-21-usinas-equipe-e-acessos-design.md`

## Global Constraints

- Tudo em pt-BR, sem emoji, só com os tokens de cor do `nexus.css`. A única cor nova de alerta é `var(--alerta)` no "Desligado".
- O repositório é público: os testes usam nomes e telefones inventados.
- A senha e a nota nunca entram na busca nem no JSON da página.
- Fonte da tabela:
  - 11 px em Usina, Técnicos, Supervisor de campo e Gestor de contrato;
  - 9 px em Cliente, MWp, Inversores e Equipe;
  - 7,5 px no código do Fracttal.

## Review Focus

- **Usina sem equipe:** sem "Ver a equipe" e sem "Mesma equipe"; fica o "sem equipe" em vermelho, como hoje. Coberto na Task 1 (campo `ei` nulo) e na Task 2 (estático).
- **Telefone fora do padrão de 10 ou 11 dígitos:** o texto aparece como veio, e o `tel:` leva só os dígitos. Task 1.
- **Sem a chave do cadastro:** o nome vira "Técnico N", o celular fica vazio e o selo "Sem celular corporativo registrado" aparece. Task 1.
- **Equipe só de desligados:** a coluna Técnicos mostra "sem técnico", e o cartão lista o desligado. Task 2 (estático: o filtro `!t.d`).
- **Busca com acento ou caixa diferente:** passa por `norm()`. Task 3 (estático).

---

### Task 1: os dados da equipe

**Files:** Modify `nexus/inicio/usinas.py` (`_cadastro`). Test: `tests/test_usinas_equipe_21_12.py` (novo).

**Produces:** cada usina do JSON ganha os campos abaixo.

- `ei`: o `equipe_id`, ou null.
- `eb`: a base. É a `base_equipe` da usina; sem ela, a base da região da equipe; sem as duas, "".
- `gd` e `rd`: `true` quando o Gestor de contrato ou o Responsável O&M está Desligado.
- `tn`: a lista `[{n, c, d, tc, tp}]`, com todas as pessoas de campo não excluídas da equipe. Os ativos vêm primeiro, por nome, e os desligados por último.
  - `d`: `true` se a pessoa está desligada;
  - `tc` e `tp`: o celular corporativo e o pessoal, formatados por `tipos.exibir("telefone", ...)`, ou "".

- [ ] Teste `test_a_equipe_traz_o_desligado_por_ultimo_e_os_celulares`. Ele regrava `cadastro_nexus · pessoas` com nomes e telefones inventados e confere:
  - na Altair: `[t["n"] for t in tn] == ["Ana Teste", "Bruno Teste", "Caio Teste"]`, com `d` só no Caio;
  - `tc == "(11) 91234-5678"` e `tp == ""` em quem não tem o pessoal;
  - `ei == 10` e `eb == "São José do Rio Preto/SP"`, porque a usina não tem `base_equipe`;
  - com `base_equipe` na usina, `eb` é ela;
  - `gd is True` quando o gestor 90 está Desligado;
  - sem `NEXUS_CHAVE_CADASTRO`: `n == "Técnico 1"` e `tc == ""`.
- [ ] Rodar o teste e ver falhar. Implementar decifrando, uma vez, a ficha das pessoas das equipes das usinas mobilizadas. Rodar e ver passar.

### Task 2: o cartão Quem cuida e a fonte da tabela

**Files:** Modify `nexus/static/inicio-usinas.js` (`ficha`, `tecnicos` vira `equipe(u)`, `desenha`, novo `abrirUsina(id)`), `nexus/static/inicio-usinas.css`, `nexus/templates/inicio_usinas.html` (`data-equipe="/t/base/equipe/"` no `#us`). Test: `tests/test_usinas_equipe_21_12.py` e ajuste do `test_a_ficha_em_blocos_com_o_quem_cuida_destacado`.

- [ ] Teste estático `test_o_cartao_da_equipe_como_na_intranet`. No JS devem estar:
  - `function equipe(u)`, `Ver a equipe`, `Mesma equipe:`, `Sem celular corporativo registrado`, `us-desligado`, `'tel:'`;
  - o filtro da coluna Técnicos, `.filter(function (t) { return !t.d; })`;
  - `data-abre` e `function abrirUsina(id)`.

  No CSS: `.us-desligado{color:var(--alerta)`. No template: `data-equipe=`.
- [ ] Teste estático `test_a_fonte_da_tabela`. No CSS:
  - `.us-t td{` com `font-size:11px`;
  - `.us-t td.us-pq{font-size:9px}`;
  - `.us-cod{font:500 7.5px`.

  No JS, as células de Cliente, MWp, Inversores e Equipe com a classe `us-pq`.
- [ ] Implementar e rodar os dois testes e o arquivo `tests/test_usinas_ficha_blocos_21_12.py`.

### Task 3: acessos, destaque da linha e busca

**Files:** Modify `nexus/static/inicio-usinas.js` (`blocoDeAcessos`, `acessos`, ouvintes de `input`/`keydown` da busca) e `inicio-usinas.css`. Test: `tests/test_usinas_equipe_21_12.py`.

- [ ] Teste estático `test_os_acessos_destacam_a_linha_e_a_busca_filtra`:
  - CSS: `table.us-ac tbody tr:hover>td{background:`;
  - JS: `class="us-ac-busca"` vem DEPOIS de `</details>` dentro de `blocoDeAcessos` (fora do summary);
  - JS: `data-busca="` nas linhas, sem `a.p`, `senha` ou `nota` no texto da busca;
  - JS: `'Nenhum acesso com esse texto.'` e `' de ' +` na contagem;
  - JS: `e.key === 'Escape'`.
- [ ] Implementar e rodar.

### Task 4: documentação e prova

- [ ] `nexus/inicio/CLAUDE.md`: o parágrafo da equipe, o da fonte, o da busca e "Como provar".
- [ ] Rodar os testes da aba: `tests/test_inicio_usinas_14_12.py`, `tests/test_usinas_ficha_blocos_21_12.py` e `tests/test_usinas_equipe_21_12.py`.
- [ ] Prova com o dado real, só leitura: `scratchpad/prova_tela.py`, e uma foto do Edge sem cabeça na Altair de teste e numa usina com desligado. Na foto mostrada ao Levi, os telefones aparecem como estão, porque ela é local e não vai ao repositório.
- [ ] Commit; o push só quando o Levi disser "sobe".
