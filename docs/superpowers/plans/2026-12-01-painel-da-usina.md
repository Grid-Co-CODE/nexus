# O painel da usina no Mapa de equipe: plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** no Mapa de equipe › Usinas, o clique na usina abre o painel dela (Agora do COS, ocorrências, aviso do INMET,
chuva agora e os 5 técnicos mais perto), sem recarregar a página.

**Architecture:** tudo no servidor: `?ver=usinas&usina=<id>` monta o painel no `.eq-lado`; o `campo-mapa.js` troca o
painel no lugar (a mesma troca do percurso). A chuva sai dos blocos do radar que o Nexus já repassa, lidos com o Pillow
pela tabela cor → dBZ da RainViewer. Os técnicos mais perto saem de `_linhas` depois do registro da LGPD.

**Tech Stack:** Flask + Jinja, MapLibre (já no ar), Pillow 12.2 (já no requirements), pytest, node (testes do JS).

**Spec:** `docs/superpowers/specs/2026-12-01-painel-da-usina-mapa-equipe-design.md`

## Global Constraints

- Mais perto: só posição de HOJE (`s["no_mapa"]`, não `s["velho"]`, chave diferente de `sem_permissao`), sem a pessoa
  de teste, os 5 mais perto, em linha reta (`PERTO_N = 5`).
- Chuva: o maior dBZ a até 5 km (`RAIO_CHUVA_KM = 5.0`), zoom 7, último quadro. Régua: < 20 sem chuva (ok), 20-29 fraca
  (info), 30-39 moderada (info), 40-49 forte (alerta), >= 50 muito forte (critico).
- LGPD: "abriu_mapa" com `usina_id` gravado ANTES de ler posição; sem o registro, painel sem técnicos e com o porquê.
  Coordenada de técnico NUNCA na página do Usinas.
- Sem `<select>`, sem emoji, tokens do Nexus (navy), comentários com o porquê citando o Levi e a data.
- Nenhum nome de pessoa real em teste ou commit.

## Review Focus

- Usina pedida que não existe (ou id torto): a lista de sempre, sem gravar nada.
- O radar fora (lista ou bloco 503) ou o bloco sem chuva: "o radar não respondeu" / "Sem chuva", o resto do painel vale.
- Usina perto da borda do bloco do radar: o raio de 5 km lê o bloco vizinho também.
- Sem a fotografia do COS: a lista pelo nome e o painel diz que não leu as ocorrências.
- O `?usina=` com a sessão sem quem-vê (cliente, sem setor): 403 antes de qualquer leitura.

---

### Task 1: a chuva no ponto (`nexus/campo/equipe/chuva.py`, puro)

**Files:** Create `nexus/campo/equipe/chuva.py`; Test `tests/test_equipe_painel_usina_01_12.py`

**Interfaces — Produces:**
- `DBZ_DA_COR: dict[tuple[int,int,int,int], int]` (a coluna Universal Blue da tabela pública, a chuva e a neve; cor
  repetida fica com o maior dBZ)
- `blocos_do_raio(lat, lon, raio_km=RAIO_CHUVA_KM, z=7) -> list[tuple[int,int]]` (os (x, y) dos blocos que o raio toca)
- `maior_dbz(blocos: dict[tuple[int,int], bytes], lat, lon, raio_km=RAIO_CHUVA_KM, z=7) -> int | None` (None = nenhum
  pixel com eco no raio)
- `regua(dbz: int | None) -> dict` → `{"texto", "tom", "dbz"}`

- [ ] Testes: `test_a_cor_do_radar_vira_dbz_pela_tabela` ((0,163,224,255) → 20; (255,68,0,255) → 45);
  `test_a_regua_da_chuva` (None e 19 → "Sem chuva"/ok; 20 → "Fraca"; 30 → "Moderada"; 40 → "Forte"/alerta;
  50 → "Muito forte"/critico); `test_o_maior_valor_no_raio_de_5_km` (PNG feito no teste: eco 45 a ~3 km do ponto e 55
  a ~9 km → 45); `test_o_raio_na_borda_le_o_bloco_vizinho` (ponto a 1 px da borda, eco no bloco ao lado → lido);
  `test_bloco_sem_eco_da_none`.
- [ ] Implementar; rodar `python -m pytest -q tests/test_equipe_painel_usina_01_12.py -k "radar or regua or raio or eco"`.

### Task 2: as ocorrências de uma usina (`parede.da_usina`)

**Files:** Modify `nexus/campo/equipe/parede.py`; Test o mesmo arquivo

**Interfaces — Produces:** `da_usina(cos, uid, agora) -> {"lida": bool, "itens": [{"texto", "os", "quando", "ha",
"etapa", "etapa_tom", "nota", "tom"}]}` (da mais nova à mais velha; `lida` False sem a fotografia ou sem a usina nela).

- [ ] Testes: `test_as_ocorrencias_da_usina_da_mais_nova_a_mais_velha_com_a_etapa`; `test_sem_a_fotografia_nao_le`.
- [ ] Implementar reaproveitando o que `ocorrencias_recentes` monta (sem copiar a régua); rodar.

### Task 3: o painel na rota e na tela

**Files:** Modify `nexus/torres/campo/equipe_tela.py` (`_tela_usinas`, `_bloco_do_radar`, `_chuva_da_usina`,
`_painel_da_usina`), `nexus/torres/campo/templates/campo/equipe.html` (o bloco `{% if usinas %}`),
`nexus/static/campo.css` (bloco `eq-pu-*`); Test o mesmo arquivo

**Interfaces:**
- Consumes: Task 1 e Task 2.
- Produces: `_bloco_do_radar(caminho) -> bytes` (a cópia de 15 min; a rota do bloco passa a usá-la);
  `_chuva_da_usina(lat, lon) -> {"texto", "tom", "hora"} | {"erro"}`; o contexto `usina_sel` (o painel) e
  `usinas_grupos` ([(estado, título, [usina])] pelo Agora, ou None sem o COS).

- [ ] Testes (fixtures do `test_equipe_tela.py`: `cliente`, `pontos`, `setor`, `clima_das_usinas`):
  `test_o_painel_grava_abriu_mapa_com_a_usina_antes_de_mostrar_os_tecnicos`;
  `test_os_mais_perto_sao_os_de_hoje_sem_permissao_e_ponto_velho_fora` (a ordem pela distância, "0,8 km", o link do
  percurso, no máximo 5, a pessoa de teste fora, nenhum dígito de `DIGITOS` no HTML);
  `test_sem_o_registro_o_painel_abre_sem_os_tecnicos`;
  `test_a_usina_que_nao_existe_e_a_lista_de_sempre_sem_gravar`;
  `test_o_aviso_do_inmet_da_usina` (o Vendaval da Alfa; a Bravo "Nenhum");
  `test_a_chuva_no_painel_e_o_radar_fora` (blocos dublados; o 503 vira o aviso);
  `test_a_lista_do_usinas_agrupada_pelo_agora` (o `_agora_por_usina` dublado);
  `test_o_painel_e_so_de_quem_ve` (sem setor: 403, nada gravado).
- [ ] Implementar; rodar o arquivo novo e `tests/test_equipe_tela.py tests/test_equipe_radar_26_11.py`.

### Task 4: a troca no lugar e o clique no mapa (`campo-mapa.js`)

**Files:** Modify `nexus/static/campo-mapa.js`; Test o mesmo arquivo (node)

- [ ] Teste `test_a_usina_troca_no_lugar` (`trocaNoLugar` com `usina` livre: `?ver=usinas&usina=7` ↔ `?ver=usinas`
  troca; outro `ver` não).
- [ ] No modo `usinas`, o clique na usina (camada `usinas`) chama `abrirNoLugar` com `usina=<id>`; a câmera vai à usina
  (zoom >= 9) e a escolhida ganha o contorno (`D.usina_sel`, o mesmo anel do técnico escolhido). Rodar os testes node.

### Task 5: provar, documentar e subir

- [ ] Bancada (`perc_bancada.py` copiado para o scratchpad desta conversa): o painel a 1440 e 375 px, nos dois temas;
  mostrar ao Levi.
- [ ] `nexus/torres/campo/CLAUDE.md`: corrigir "A 2ª parte (a seguir)" e escrever "O painel da usina (01/12/2026)".
- [ ] Suíte inteira; rebase em `origin/main`; `git push origin HEAD:main`; conferir `/saude` e a tela por GET.
