/* O Mapa de equipe com o mapa de verdade (11/11/2026).
   Levi, com o guia e a prévia do Willian: "Quero que utilize essa referência para completar nosso mapa", com três
   condições: "Pode tirar a opção 3D, não deve ter pois é muito pesada e sem necessidade", "Quero que apareça só Brasil"
   e "Quero em estilo Nexus".
   - O mapa: MapLibre GL 4.7.1 (static/vendor) sobre o mapa base do Brasil, um PMTiles servido pelo próprio Nexus
     (Base > Mapa base; o esquema do Protomaps, dados do OpenStreetMap). Nenhum bloco, fonte ou rota sai para terceiro.
   - Só o Brasil: a câmera não sai do Brasil (maxBounds), e o que é de outro país fica coberto pela máscara (o contorno
     do IBGE como buraco num retângulo do mundo).
   - Sem 3D: sem inclinação, sem giro, sem terreno e sem prédio em pé (maxPitch: 0, dragRotate: false).
   - Estilo Nexus: o estilo é montado aqui a partir dos tokens do nexus.css (os dois temas), sem cor escrita no script;
     a troca de tema refaz o estilo.
   - O visual do mapa do Monitoramento do COS (17/12/2026, Levi: "Esse estilo de mapa também ficou bem legal vamos usar
     ele e satélite [...] deixa esse estilo padrão e com opção de mudar para satélite"): o Brasil num verde bem leve sobre
     o fundo do Nexus, o litoral brilhando em verde Grid, as divisas finas, a sigla de cada estado e a grade de 5 em 5
     graus; as ruas e as cidades só de perto. A usina com os pontos de lá ("gostei muito do estilo dos pontos de usinas").
   - Leve: parado, o mapa não redesenha nada. Até 17/12 a divisa do Brasil pulsava (a cada 1,3 s, com uma transição de
     1,3 s): o mapa ficava redesenhando o tempo todo. O pulso segue só no vídeo wall, que tem o mapa dele.
   O servidor manda tudo pronto no JSON #eq-dados (equipe_tela._dados_do_mapa), depois do registro da LGPD e só com a
   coordenada de quem o mapa mostra. A regra (situação, eventos, percurso, clima) é toda do servidor. */
(function () {
  "use strict";

  // ── as contas puras (testadas no node) ──────────────────────────────────────────────────────────────────────────
  function rgb(cor) {
    var c = String(cor || "").trim();
    var m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(c);
    if (m) {
      var h = m[1].length === 3 ? m[1].replace(/./g, function (x) { return x + x; }) : m[1];
      return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
    }
    m = /^rgba?\(([^)]+)\)$/i.exec(c);
    if (m) return m[1].split(",").slice(0, 3).map(function (x) { return Math.round(parseFloat(x)); });
    return [128, 128, 128];
  }
  function mistura(a, b, t) {
    // a cor `a` com a fração `t` da cor `b` (o color-mix do CSS, que o MapLibre não lê)
    var x = rgb(a), y = rgb(b);
    var r = x.map(function (v, i) { return Math.round(v + (y[i] - v) * t); });
    return "rgb(" + r.join(", ") + ")";
  }
  function comAlfa(cor, alfa) {
    return "rgba(" + rgb(cor).join(", ") + ", " + alfa + ")";
  }
  function mascara(brasil) {
    // um retângulo do mundo com o Brasil (cada pedaço do contorno do IBGE) como buraco: cobre o que é de outro país
    var buracos = [];
    (brasil.features || [brasil]).forEach(function (f) {
      var g = f.geometry || f;
      var pols = g.type === "MultiPolygon" ? g.coordinates : [g.coordinates];
      pols.forEach(function (p) { buracos.push(p[0]); });
    });
    var mundo = [[-180, -85], [180, -85], [180, 85], [-180, 85], [-180, -85]];
    return { type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [mundo].concat(buracos) } };
  }
  // a cor da usina em cada foco (Levi, 12/11/2026: "No foco técnico todas as UFVs ficam sem cor exceto desligamento e o
  // resto fica cinza. No modo usina os técnicos ficam cinzas e o foco é na usina!"): no foco técnico só a usina parada (o
  // crítico do Agora de Comando > Usinas) fica com a cor e o resto do Agora vira cinza; o nível do clima (o Incluir
  // clima, ligado de propósito) fica como está. No foco usina, a cor de sempre
  function corNoFoco(cor, foco) {
    if (foco !== "tecnico" || cor === "a_critico") return cor;
    return /^a_|^sem_leitura$|^neutra$|^dest$/.test(cor) ? "cinza" : cor;
  }
  // o percurso no lugar (27/11/2026, Levi: "Quando eu clico no técnico, ele atualiza o link para depois atualizar o
  // percurso, não, ele atualiza o percurso direto"): o endereço novo abre sem recarregar a página só quando é o MESMO
  // mapa com outro técnico, período ou painel; outro filtro, o clima, o Usinas, o vídeo wall ou outra tela seguem pelo
  // link de sempre (eles mudam a página inteira)
  function trocaNoLugar(alvo, atual) {
    var a, b;
    try { b = new URL(atual); a = new URL(alvo, b.href); } catch (e) { return false; }
    if (a.origin !== b.origin || a.pathname !== b.pathname) return false;
    if (a.searchParams.get("tv") === "1" || b.searchParams.get("tv") === "1") return false;
    // a usina escolhida no Usinas (01/12/2026, o painel da usina) também troca no lugar
    var LIVRES = { tecnico: 1, de: 1, ate: 1, painel: 1, usina: 1 }, chaves = {};
    a.searchParams.forEach(function (_v, k) { chaves[k] = 1; });
    b.searchParams.forEach(function (_v, k) { chaves[k] = 1; });
    return Object.keys(chaves).every(function (k) {
      return LIVRES[k] || a.searchParams.getAll(k).join("\u0001") === b.searchParams.getAll(k).join("\u0001");
    });
  }
  // o endereço dos blocos de um quadro do radar: o molde {z}/{x}/{y} fica FORA do URL(), que codifica as chaves (%7Bz%7D)
  // e o MapLibre não troca mais nada (27/11/2026, achado na bancada: todo bloco dava 404 e a chuva nunca aparecia)
  function blocoDoRadar(bloco, path, aqui) {
    return new URL(bloco + String(path).replace(/^\//, "") + "/", aqui).href + "256/{z}/{x}/{y}/8/1_1.png";
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { mistura: mistura, mascara: mascara, rgb: rgb, corNoFoco: corNoFoco, trocaNoLugar: trocaNoLugar,
                       blocoDoRadar: blocoDoRadar };
    return;
  }

  var dadosEl = document.getElementById("eq-dados"), caixaMapa = document.getElementById("eq-mapa");
  if (!dadosEl || !caixaMapa) return;
  var D = JSON.parse(dadosEl.textContent);
  var palco = caixaMapa.parentNode, quadro = palco.closest(".eq-quadro") || palco.parentNode;
  var dica = palco.querySelector(".eq-dica"), aviso = palco.querySelector(".eq-ml-aviso");
  var raiz = document.documentElement;
  var REDUZIDO = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  var BRASIL = [[-74.1, -33.9], [-34.7, 5.4]];
  // o zoom do clique (27/11/2026, Levi: "gostaria que desse um zoom maior para a gente conseguir ver ali a parte da
  // usina [...] ainda está um pouquinho longe"): no 15 o satélite mostra a usina; até ali era 10 na TV e 13 na tela
  var ZOOM_USINA = 15, ZOOM_TECNICO = 14;
  var FONTE = ["Noto Sans Regular"], FONTE_M = ["Noto Sans Medium"], FONTE_I = ["Noto Sans Italic"];

  function avisar(texto) { aviso.textContent = texto; aviso.hidden = false; }
  function temWebGL() {
    try { var c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); }
    catch (e) { return false; }
  }
  if (!window.maplibregl || !window.pmtiles || !temWebGL()) {
    avisar("Este navegador não abre o mapa (sem WebGL). Use o desenho dos estados: acrescente ?mapa=desenho ao endereço.");
    return;
  }

  // ── as cores: os tokens do nexus.css, lidos na hora (os dois temas) ─────────────────────────────────────────────
  var TOKENS = ["--superficie", "--superficie-2", "--fundo", "--linha", "--linha-forte", "--tinta", "--tinta-2", "--mudo",
                "--verde", "--info-cheio", "--ok-cheio", "--alerta-cheio", "--critico", "--severo", "--papel", "--papel-tinta",
                "--semcom", "--semcom-cheio"];
  function paleta() {
    var cs = getComputedStyle(raiz), t = {};
    TOKENS.forEach(function (n) { t[n] = cs.getPropertyValue(n).trim(); });
    var claro = raiz.getAttribute("data-tema") === "claro";
    // o vídeo wall NEUTRO (01/12/2026, Levi: "O mapa todo verde. [...] essa visão de satélite a gente pode ter quando
    // for dar zoom. Mas quando não for dar zoom, fica uma cor neutra, [...] pra dar um contraste legal"): a terra cinza,
    // sem a mata verde, a água mais escura e as vias e divisas cinza; o verde fica só para a borda do Brasil
    if (D.tv) {
      var cinza = mistura(t["--superficie"], t["--tinta"], claro ? 0.05 : 0.07);
      return {
        t: t, claro: claro, terra: cinza, agua: mistura(t["--fundo"], t["--tinta"], claro ? 0.12 : 0.02),
        mata: cinza, urbano: mistura(cinza, t["--tinta"], 0.06), predio: mistura(cinza, t["--tinta"], 0.12),
        casco: mistura(t["--fundo"], t["--tinta"], claro ? 0.12 : 0.0),
        viaRodovia: mistura(cinza, t["--tinta-2"], 0.45), viaMaior: mistura(cinza, t["--tinta-2"], 0.35),
        viaMedia: mistura(cinza, t["--tinta-2"], 0.25), viaMenor: mistura(cinza, t["--tinta-2"], 0.15),
        limiteUf: mistura(cinza, t["--tinta-2"], 0.4),
        verde: t["--verde"], rotulo: t["--tinta-2"], forte: t["--tinta"], fraco: t["--mudo"],
        halo: claro ? t["--superficie"] : t["--fundo"], fora: t["--fundo"],
        rotuloAgua: mistura(t["--tinta-2"], t["--fundo"], 0.3)
      };
    }
    // o visual do mapa do Monitoramento do COS (17/12/2026, Levi: "Esse estilo de mapa também ficou bem legal vamos
    // usar ele"): o fundo do Nexus fora, o Brasil num verde bem leve, a água no fundo, sem a mata e sem o casco das vias;
    // as vias e a cidade só de perto e discretas (o técnico precisa delas no zoom)
    var terraCos = mistura(t["--fundo"], t["--verde"], claro ? 0.1 : 0.075);
    return {
      t: t, claro: claro, cos: true, terra: terraCos, agua: mistura(terraCos, t["--fundo"], 0.55), mata: terraCos,
      urbano: mistura(terraCos, t["--tinta"], claro ? 0.06 : 0.05),
      predio: mistura(terraCos, t["--tinta"], claro ? 0.12 : 0.1),
      casco: t["--fundo"],
      viaRodovia: mistura(terraCos, t["--tinta-2"], claro ? 0.4 : 0.3),
      viaMaior: mistura(terraCos, t["--tinta-2"], claro ? 0.3 : 0.22),
      viaMedia: mistura(terraCos, t["--tinta-2"], claro ? 0.22 : 0.15),
      viaMenor: mistura(terraCos, t["--tinta-2"], claro ? 0.15 : 0.1),
      // as linhas do COS: a divisa fina, a grade e a sigla do estado, na cor do texto bem apagada
      limiteUf: comAlfa(t["--tinta"], claro ? 0.22 : 0.15), grade: comAlfa(t["--tinta"], claro ? 0.06 : 0.04),
      siglaUf: comAlfa(t["--tinta"], claro ? 0.3 : 0.22),
      verde: t["--verde"], rotulo: t["--tinta-2"], forte: t["--tinta"], fraco: t["--mudo"],
      halo: t["--fundo"],
      fora: t["--fundo"],
      rotuloAgua: mistura(t["--tinta-2"], t["--fundo"], 0.3)
    };
  }
  var P = paleta();
  var TOM = function () {
    return { info: P.t["--info-cheio"], ok: P.t["--ok-cheio"], alerta: P.t["--alerta-cheio"], critico: P.t["--critico"],
             neutro: P.t["--mudo"] };
  };
  var NIVEL = function () {
    return { agir: P.t["--critico"], atencao: P.t["--alerta-cheio"], regiao: P.t["--info-cheio"], sem: P.t["--ok-cheio"],
             nx: P.t["--mudo"] };
  };
  var nome = ["coalesce", ["get", "name:pt"], ["get", "name"]];
  var z = function (pares) { return ["interpolate", ["exponential", 1.5], ["zoom"]].concat([].concat.apply([], pares)); };

  // a sigla de cada estado (o mapa base traz o nome inteiro, em português)
  var SIGLAS = ["Acre", "AC", "Alagoas", "AL", "Amapá", "AP", "Amazonas", "AM", "Bahia", "BA", "Ceará", "CE",
                "Distrito Federal", "DF", "Espírito Santo", "ES", "Goiás", "GO", "Maranhão", "MA", "Mato Grosso", "MT",
                "Mato Grosso do Sul", "MS", "Minas Gerais", "MG", "Pará", "PA", "Paraíba", "PB", "Paraná", "PR",
                "Pernambuco", "PE", "Piauí", "PI", "Rio de Janeiro", "RJ", "Rio Grande do Norte", "RN",
                "Rio Grande do Sul", "RS", "Rondônia", "RO", "Roraima", "RR", "Santa Catarina", "SC", "São Paulo", "SP",
                "Sergipe", "SE", "Tocantins", "TO"];
  function siglaUf() { return ["match", nome].concat(SIGLAS, [nome]); }
  // a grade de 5 em 5 graus do mapa do COS (as retas do Mercator: dois pontos bastam)
  function gradeGeo() {
    var f = [], x, y;
    for (x = -85; x <= -25; x += 5) f.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[x, -60], [x, 20]] } });
    for (y = -45; y <= 15; y += 5) f.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[-100, y], [-12, y]] } });
    return fc(f);
  }

  // ── o estilo do mapa base (o esquema do Protomaps v4) ───────────────────────────────────────────────────────────
  function estilo() {
    var via = function (id, filtro, cor, larg, min, casco) {
      var f = ["all", ["==", ["geometry-type"], "LineString"], filtro, ["!=", ["get", "is_tunnel"], true]];
      var out = [];
      if (casco) out.push({ id: "casco-" + id, type: "line", source: "base", "source-layer": "roads", minzoom: Math.max(min, 9),
        filter: f, layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": P.casco, "line-width": z(larg.map(function (p) { return [p[0], p[1] + (p[0] >= 12 ? 2.4 : 1.2)]; })) } });
      out.push({ id: "via-" + id, type: "line", source: "base", "source-layer": "roads", minzoom: min, filter: f,
        layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": cor, "line-width": z(larg) } });
      return out;
    };
    var k = function (v) { return ["==", ["get", "kind"], v]; };
    var vias = [].concat(
      via("menor", ["in", ["get", "kind"], ["literal", ["minor_road", "other"]]], P.viaMenor, [[12, 0.4], [14, 1.6], [17, 7]], 12, !P.cos),
      via("media", k("medium_road"), P.viaMedia, [[9, 0.4], [12, 1.1], [15, 3.4], [18, 12]], 9, !P.cos),
      via("maior", k("major_road"), P.viaMaior, [[6.5, 0.5], [10, 1.3], [14, 4.2], [18, 16]], 6, !P.cos),
      via("rodovia", k("highway"), P.viaRodovia, [[4.5, 0.6], [9, 1.6], [13, 4.4], [18, 20]], P.cos ? 5 : 4, !P.cos));
    return {
      version: 8,
      glyphs: new URL(D.fontes.replace("{fontstack}", "FONTSTACK").replace("{range}", "RANGE"), location.href).href
        .replace("FONTSTACK", "{fontstack}").replace("RANGE", "{range}"),
      sources: Object.assign({
        base: { type: "vector", url: "pmtiles://" + new URL(D.blocos, location.href).href,
                attribution: "© OpenStreetMap · Protomaps" }
      }, D.satelite ? { satelite: { type: "raster", tiles: [D.satelite.url], tileSize: 256, maxzoom: 19,
                                    attribution: D.satelite.credito } } : {}),
      layers: [
        { id: "fundo", type: "background", paint: { "background-color": P.agua } }
      ].concat(D.satelite ? [{ id: "satelite", type: "raster", source: "satelite", layout: { visibility: "none" },
                               paint: { "raster-fade-duration": 150 } }] : [], [
        { id: "terra", type: "fill", source: "base", "source-layer": "earth", paint: { "fill-color": P.terra } }
      ], P.cos ? [] : [
        { id: "mata-baixa", type: "fill", source: "base", "source-layer": "landcover", filter: ["in", ["get", "kind"], ["literal", ["forest", "scrub", "grassland"]]],
          paint: { "fill-color": P.mata, "fill-opacity": 0.6 } },
        { id: "uso-verde", type: "fill", source: "base", "source-layer": "landuse",
          filter: ["in", ["get", "kind"], ["literal", ["park", "national_park", "nature_reserve", "protected_area", "forest", "wood", "grass", "meadow", "scrub", "garden"]]],
          paint: { "fill-color": P.mata, "fill-opacity": ["interpolate", ["linear"], ["zoom"], 6, 0.5, 12, 0.9] } }
      ], [
        { id: "uso-urbano", type: "fill", source: "base", "source-layer": "landuse",
          filter: ["in", ["get", "kind"], ["literal", ["residential", "commercial", "industrial", "retail", "neighbourhood", "urban_area", "railway"]]],
          paint: { "fill-color": P.urbano } },
        { id: "agua", type: "fill", source: "base", "source-layer": "water", filter: ["==", ["geometry-type"], "Polygon"],
          paint: { "fill-color": P.agua } },
        { id: "rio", type: "line", source: "base", "source-layer": "water", minzoom: 7,
          filter: ["all", ["==", ["geometry-type"], "LineString"], ["in", ["get", "kind"], ["literal", ["river", "canal", "stream"]]]],
          layout: { "line-cap": "round" },
          paint: { "line-color": P.agua, "line-width": ["interpolate", ["exponential", 1.5], ["zoom"], 8, ["match", ["get", "kind"], "river", 0.8, 0.2], 14, ["match", ["get", "kind"], "river", 4, 1.2], 18, ["match", ["get", "kind"], "river", 14, 4]] } },
        { id: "predio", type: "fill", source: "base", "source-layer": "buildings", minzoom: 13.5,
          paint: { "fill-color": P.predio, "fill-opacity": ["interpolate", ["linear"], ["zoom"], 13.5, 0, 14.5, 1] } },
        { id: "limite-uf", type: "line", source: "base", "source-layer": "boundaries", filter: k("region"),
          paint: P.cos ? { "line-color": P.limiteUf, "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.8, 10, 1.4] }
                       : { "line-color": P.limiteUf, "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.7, 10, 1.5], "line-dasharray": [3, 2] } }
      ], vias, [
        { id: "trilho", type: "line", source: "base", "source-layer": "roads", minzoom: 10, filter: k("rail"),
          paint: { "line-color": P.viaMenor, "line-width": ["interpolate", ["linear"], ["zoom"], 10, 0.6, 16, 2], "line-dasharray": [3, 3] } },
        { id: "nome-rio", type: "symbol", source: "base", "source-layer": "water", minzoom: 11,
          filter: ["all", ["==", ["geometry-type"], "LineString"], k("river")],
          layout: { "symbol-placement": "line", "text-field": nome, "text-font": FONTE_I, "text-size": 11, "symbol-spacing": 400 },
          paint: { "text-color": P.rotuloAgua, "text-halo-color": P.halo, "text-halo-width": 1.4 } },
        { id: "nome-rua", type: "symbol", source: "base", "source-layer": "roads", minzoom: 13.5,
          filter: ["in", ["get", "kind"], ["literal", ["major_road", "medium_road", "minor_road"]]],
          layout: { "symbol-placement": "line", "text-field": nome, "text-font": FONTE, "text-size": ["interpolate", ["linear"], ["zoom"], 14, 10.5, 18, 13], "symbol-spacing": 300, "text-max-angle": 30 },
          paint: { "text-color": P.rotulo, "text-halo-color": P.halo, "text-halo-width": 1.5 } },
        { id: "numero-via", type: "symbol", source: "base", "source-layer": "roads", minzoom: 7,
          filter: ["all", ["in", ["get", "kind"], ["literal", ["highway", "major_road"]]], ["has", "ref"]],
          layout: { "symbol-placement": "line", "symbol-spacing": ["interpolate", ["linear"], ["zoom"], 7, 300, 14, 500],
                    "text-field": ["get", "ref"], "text-font": FONTE_M, "text-size": 10, "text-rotation-alignment": "viewport" },
          paint: { "text-color": P.forte, "text-halo-color": P.casco, "text-halo-width": 2 } },
        { id: "nome-bairro", type: "symbol", source: "base", "source-layer": "places", minzoom: 12.5,
          filter: ["in", ["get", "kind"], ["literal", ["neighbourhood", "macrohood"]]],
          layout: { "text-field": nome, "text-font": FONTE, "text-size": 11, "text-letter-spacing": 0.04 },
          paint: { "text-color": P.fraco, "text-halo-color": P.halo, "text-halo-width": 1.4 } },
        { id: "nome-cidade", type: "symbol", source: "base", "source-layer": "places", minzoom: P.cos ? 6 : 5,
          filter: k("locality"),
          layout: { "text-field": nome, "text-font": FONTE_M,
                    "text-size": ["interpolate", ["linear"], ["zoom"], 5, 10.5, 10, 13, 14, 15],
                    "symbol-sort-key": ["coalesce", ["get", "min_zoom"], 20] },
          paint: { "text-color": P.rotulo, "text-halo-color": P.halo, "text-halo-width": 1.6 } },
        P.cos ? { id: "nome-uf", type: "symbol", source: "base", "source-layer": "places", minzoom: 3, maxzoom: 7, filter: k("region"),
          // a sigla do estado, bem discreta, como no mapa do COS
          layout: { "text-field": siglaUf(), "text-font": FONTE_M, "text-size": ["interpolate", ["linear"], ["zoom"], 3, 10, 6, 14],
                    "text-letter-spacing": 0.04 },
          paint: { "text-color": P.siglaUf } }
        : { id: "nome-uf", type: "symbol", source: "base", "source-layer": "places", minzoom: 3.5, maxzoom: 7, filter: k("region"),
          layout: { "text-field": nome, "text-font": FONTE_M, "text-size": 11, "text-transform": "uppercase", "text-letter-spacing": 0.14 },
          paint: { "text-color": mistura(P.fraco, P.verde, 0.35), "text-halo-color": P.halo, "text-halo-width": 1.2 } }
      ])
    };
  }

  // ── os ícones: a usina é o ponto do mapa do COS (o técnico é o círculo com as iniciais), na cor do dado ──────────
  // (17/12/2026, Levi, no mapa do Monitoramento do COS: "gostei muito do estilo dos pontos de usinas, vamos usar!"; até
  // ali era o losango de 11/11): a que está bem é o ponto com o brilho em volta e o miolo vazado; a de atenção (e a sem
  // comunicação) é o ponto com o "!" ao lado; a crítica é o losango vermelho com o "!" e o brilho. Sem o pulso e sem a
  // flutuação do COS (o anel que pulsava saiu a pedido do Levi em 12/11). A sem leitura do COS fica só no aro
  var GRAVE = { a_critico: 1, agir: 1 }, ATENCAO = { a_alerta: 1, atencao: 1, a_semcom: 1 };
  var ARO = { neutra: 1, sem_leitura: 1 }, APAGADA = { cinza: 1, a_neutro: 1, nx: 1 };
  function pontoCos(k, cor, selo) {
    var px = 2, L = 44, m = L / 2, rr = 5.2, cv = document.createElement("canvas");
    cv.width = cv.height = L * px;
    var g = cv.getContext("2d"), fundo = P.t["--fundo"], letra = getComputedStyle(document.body).fontFamily || "sans-serif";
    g.scale(px, px);
    g.textAlign = "center"; g.textBaseline = "middle";
    function exclama(x, y, r, corFundo, corLetra) {
      g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fillStyle = corFundo; g.fill();
      g.lineWidth = 1; g.strokeStyle = fundo; g.stroke();
      g.fillStyle = corLetra; g.font = "bold " + Math.round(r * 1.6) + "px " + letra; g.fillText("!", x, y + 0.5);
    }
    if (GRAVE[k]) {
      var r = 8.6;
      g.save(); g.translate(m, m); g.rotate(Math.PI / 4);
      g.shadowColor = cor; g.shadowBlur = 12; g.fillStyle = cor; g.fillRect(-r * 0.72, -r * 0.72, r * 1.44, r * 1.44);
      g.restore();
      g.fillStyle = P.t["--papel"]; g.font = "bold " + Math.round(r * 1.15) + "px " + letra; g.fillText("!", m, m + 0.5);
      return g.getImageData(0, 0, cv.width, cv.height);
    }
    if (ARO[k]) {
      g.beginPath(); g.arc(m, m, rr * 0.85, 0, Math.PI * 2); g.fillStyle = fundo; g.fill();
      g.lineWidth = 1.4; g.strokeStyle = k === "neutra" ? P.verde : P.t["--mudo"]; g.stroke();
    } else if (APAGADA[k]) {
      g.beginPath(); g.arc(m, m, rr * 0.8, 0, Math.PI * 2); g.fillStyle = cor; g.fill();
      g.lineWidth = 1; g.strokeStyle = fundo; g.stroke();
    } else {
      var brilho = g.createRadialGradient(m, m, 0, m, m, rr * 3.2);
      brilho.addColorStop(0, comAlfa(cor, 0.26)); brilho.addColorStop(1, comAlfa(cor, 0));
      g.beginPath(); g.arc(m, m, rr * 3.2, 0, Math.PI * 2); g.fillStyle = brilho; g.fill();
      g.beginPath(); g.arc(m, m, rr, 0, Math.PI * 2); g.fillStyle = cor; g.fill();
      g.lineWidth = 1; g.strokeStyle = fundo; g.stroke();
      g.beginPath(); g.arc(m, m, rr * 0.36, 0, Math.PI * 2); g.fillStyle = fundo; g.fill();
    }
    var br = Math.max(3.4, rr * 0.62), amarelo = k === "a_alerta" || k === "atencao";
    if (selo) exclama(m + rr * 0.9, m - rr * 0.9, br, P.t["--critico"], P.t["--papel"]);
    else if (ATENCAO[k]) exclama(m + rr * 0.9, m - rr * 0.9, br, cor, amarelo ? P.t["--papel-tinta"] : P.t["--papel"]);
    return g.getImageData(0, 0, cv.width, cv.height);
  }
  // a cor da usina (12/11/2026, Levi: "Quero as cores das usinas de acordo com o tempo real, OS Abertas do setor COS, as
  // regras estão em 'Comando > Usinas' pode pegar as cores de lá!"): o Agora de Comando > Usinas, no tom de lá (normal
  // verde, atenção amarelo, crítico vermelho, sem comunicação roxo desde 12/11/2026; sem leitura do COS só o contorno). Com o clima
  // ligado, a cor é o nível do alerta de clima, e o selo "!" diz que o COS tem crítico ou atenção
  function corDaUsina(u) {
    if (u.nivel) return u.nivel;
    if (u.agora) return u.agora.estado === "sem_leitura" ? "sem_leitura" : "a_" + u.agora.tom;
    return D.modo === "usinas" ? "dest" : "neutra";
  }
  function icones(mapa) {
    var cores = NIVEL();
    var fill = { neutra: P.terra, dest: P.verde, sem_leitura: P.terra, a_ok: P.t["--ok-cheio"],
                 a_alerta: P.t["--alerta-cheio"], a_critico: P.t["--critico"], a_neutro: P.t["--mudo"],
                 a_semcom: P.t["--semcom-cheio"],
                 cinza: mistura(P.terra, P.t["--mudo"], 0.7) };
    Object.keys(cores).forEach(function (k) { fill[k] = cores[k]; });
    Object.keys(fill).forEach(function (k) {
      [false, true].forEach(function (comSelo) {
        var id = "u-" + k + (comSelo ? "-!" : "");
        if (mapa.hasImage(id)) mapa.removeImage(id);
        mapa.addImage(id, pontoCos(k, fill[k], comSelo), { pixelRatio: 2 });
      });
    });
    // a seta do sentido do percurso
    var px = 2, cv = document.createElement("canvas");
    cv.width = cv.height = 12 * px;
    var g = cv.getContext("2d");
    g.scale(px, px); g.strokeStyle = P.t["--fundo"]; g.lineWidth = 2.2; g.lineCap = "round"; g.lineJoin = "round";
    g.beginPath(); g.moveTo(3.5, 2.5); g.lineTo(8, 6); g.lineTo(3.5, 9.5); g.stroke();
    if (mapa.hasImage("seta")) mapa.removeImage("seta");
    mapa.addImage("seta", g.getImageData(0, 0, cv.width, cv.height), { pixelRatio: 2 });
  }

  // ── os dados nossos em GeoJSON ──────────────────────────────────────────────────────────────────────────────────
  function fc(feats) { return { type: "FeatureCollection", features: feats }; }
  function ponto(c, props) { return { type: "Feature", geometry: { type: "Point", coordinates: c }, properties: props || {} }; }
  function linhaGeo(coords) {
    return fc(coords.length > 1 ? [{ type: "Feature", geometry: { type: "LineString", coordinates: coords }, properties: {} }] : []);
  }
  function usinasGeo() {
    var ORD = { agir: 9, a_critico: 8, atencao: 7, a_alerta: 6, a_semcom: 5, regiao: 4, sem: 3, nx: 2, a_neutro: 2, a_ok: 1, dest: 1,
                sem_leitura: 0, neutra: 0 };
    return fc(D.usinas.map(function (u) {
      var cor = corDaUsina(u), corT = corNoFoco(cor, "tecnico");
      var selo = !!(u.nivel && u.agora && (u.agora.tom === "critico" || u.agora.tom === "alerta"));
      // `icone` = a cor de sempre (o foco usina e o Usinas); `icone_t` = a do foco técnico
      return ponto(u.c, { id: u.id, nome: u.nome, tom: u.agora ? u.agora.tom : "", icone: "u-" + cor + (selo ? "-!" : ""),
                          sel: !!D.usina_sel && D.usina_sel === u.id,
                          icone_t: "u-" + corT + (selo && corT !== "cinza" ? "-!" : ""), ordem: ORD[cor] || 0 });
    }));
  }
  function tecnicosGeo() {
    var tom = TOM();
    return fc(D.tecnicos.map(function (t) {
      return ponto(t.c, { pid: t.pid, ini: t.ini, cor: tom[t.tom] || tom.neutro, velho: t.velho, sel: t.sel,
                          ordem: t.sel ? 3 : t.velho ? 0 : 1 });
    }));
  }
  // o trecho atual do percurso (onde as "formigas" andam): do último ponto parado ao fim
  function trechoAtual() {
    var p = D.percurso.pontos, k = 0;
    for (var i = 0; i < p.length - 1; i++) if (!p[i].mov) k = i;
    return p.slice(k).map(function (q) { return q.c; });
  }
  function rotasGeo() {
    return fc((D.rotas || []).map(function (r) {
      return { type: "Feature", geometry: { type: "LineString", coordinates: [r.de, r.para] }, properties: { rot: r.rot || "" } };
    }));
  }
  function percursoGeo() {
    var p = D.percurso;
    if (!p) return { linha: fc([]), pontos: fc([]), marcos: fc([]), atual: fc([]) };
    var tom = TOM(), n = p.pontos.length;
    return {
      linha: linhaGeo(p.linha),
      pontos: fc(p.pontos.map(function (q, i) {
        return ponto(q.c, { cor: q.mov ? tom.info : tom.neutro, ponta: i === 0 || i === n - 1, hora: q.hora });
      })),
      marcos: fc(p.marcos.map(function (m) { return ponto(m.c, { texto: m.hora + " · " + m.texto, tipo: m.tipo }); })),
      atual: linhaGeo(trechoAtual())
    };
  }

  // ── o mapa ──────────────────────────────────────────────────────────────────────────────────────────────────────
  var protocolo = new pmtiles.Protocol();
  maplibregl.addProtocol("pmtiles", protocolo.tile);
  var mapa;
  try {
    mapa = new maplibregl.Map({
      container: caixaMapa, style: estilo(), bounds: BRASIL, fitBoundsOptions: { padding: 24 },
      maxBounds: [[-100, -48], [-12, 18]], minZoom: 2.5, maxZoom: 18,
      maxPitch: 0, dragRotate: false, pitchWithRotate: false, touchPitch: false,
      attributionControl: { compact: true }, fadeDuration: REDUZIDO ? 0 : 180, locale: {
        "NavigationControl.ZoomIn": "Aproximar", "NavigationControl.ZoomOut": "Afastar",
        "AttributionControl.ToggleAttribution": "Créditos do mapa", "ScaleControl.Meters": "m", "ScaleControl.Kilometers": "km" }
    });
  } catch (e) {
    avisar("O mapa não abriu neste navegador (" + e.message + "). Use o desenho dos estados: acrescente ?mapa=desenho ao endereço.");
    return;
  }
  caixaMapa.mapa = mapa;          // para a conferência no navegador (a bancada e o teste de produção)
  // os créditos do mapa sempre recolhidos (Levi, 13/11/2026: "tem exclamação que fica estendida, mostrando de onde está
  // vindo os dados [...] Deixa essa exclamação sempre recolhida"): o MapLibre os abre no começo e só recolhe no primeiro
  // arrasto; aqui recolhe logo, e o "i" abre e fecha no toque
  // (uma vez só: os créditos chegam com as fontes, às vezes depois do load; depois, quem abre no "i" não é fechado)
  var creditosRecolhidos = false;
  function recolherCreditos() {
    if (creditosRecolhidos) return;
    var a = caixaMapa.querySelector(".maplibregl-ctrl-attrib.maplibregl-compact");
    if (a) { a.classList.remove("maplibregl-compact-show"); a.removeAttribute("open"); creditosRecolhidos = true; }
  }
  recolherCreditos();
  mapa.on("load", recolherCreditos);
  mapa.on("sourcedata", recolherCreditos);
  mapa.touchZoomRotate.disableRotation();
  mapa.keyboard.disableRotation();
  // o zoom mais rápido (Levi, 12/11/2026: "Quero o zoom um pouco mais rápido, pelo menos o dobro"): a roda do mouse 2,25x
  // (o padrão é 1/450), o trackpad 2,2x (1/100) e os botões de 2 em 2 níveis
  mapa.scrollZoom.setWheelZoomRate(1 / 200);
  mapa.scrollZoom.setZoomRate(1 / 45);
  mapa.addControl(new maplibregl.ScaleControl({ unit: "metric", maxWidth: 110 }), "bottom-left");
  mapa.on("error", function (ev) {
    var msg = ev && ev.error && ev.error.message || "";
    if (window.console) console.warn("Mapa de equipe:", msg);
    if (/404|pmtiles|Failed to fetch/i.test(msg) && !/arcgis/i.test(msg)) avisar("O mapa base não respondeu agora (" + msg.slice(0, 80) + "). Recarregue a página.");
  });

  function guardado(chave, padrao) {
    try { return localStorage.getItem(chave) || padrao; } catch (e) { return padrao; }
  }
  function guardar(chave, v) { try { localStorage.setItem(chave, v); } catch (e) { /* sem armazenamento */ } }
  // no vídeo wall (12/11/2026) o foco começa na usina: o painel ao lado é das usinas com problema, e a cor delas é a dele
  // a tela sempre abre no foco técnico (17/12/2026, Levi: "sempre abrir focado nos técnicos mas quando mudar para usina
  // vai ter esses pontos"); até ali ela lembrava o último foco
  var foco = D.modo === "tecnicos" ? (D.tv ? guardado("nexus.equipe.foco.tv", "usina") : "tecnico") : "usina";
  // no vídeo wall o satélite é fixo (27/11/2026, Levi: "Deixa fixo em modo satélite"; até ali valia só até a próxima
  // recarga, a opção A de 15/11). A cota grátis da Esri (2 milhões de imagens por mês) aguenta porque a TV não recarrega
  // mais a página a cada 2 min: ela se relê no lugar (campo-videowall.js) e o satélite baixa uma vez por hora
  // desde 01/12/2026 o vídeo wall é "auto": o mapa neutro no Brasil inteiro e o satélite entrando com o zoom (a partir do
  // 8, inteiro no 9,5), pedido do Levi; abaixo do 8 o satélite nem pede bloco (a cota da Esri agradece)
  // e a tela sempre abre no Mapa, o visual do COS (17/12/2026, Levi: "deixa esse estilo padrão e com opção de mudar para
  // satélite"); até ali ela lembrava o Satélite
  var fundoBase = D.satelite ? (D.tv ? "auto" : "mapa") : "mapa";

  var brasilGeo = null;
  function nossas() {
    icones(mapa);
    var vazio = fc([]), pg = percursoGeo();
    var add = function (id, data, extra) {
      if (!mapa.getSource(id)) mapa.addSource(id, Object.assign({ type: "geojson", data: data }, extra || {}));
    };
    add("fora", brasilGeo ? fc([mascara(brasilGeo)]) : vazio);
    if (P.cos) add("grade", gradeGeo());
    add("brasil", brasilGeo || vazio);
    add("avisos", D.clima ? D.clima.avisos : vazio);
    add("focos", fc(D.clima ? D.clima.focos.map(function (c) { return ponto(c); }) : []));
    add("aneis", fc(D.clima ? D.clima.aneis.map(function (c) { return ponto(c); }) : []));
    add("usinas", usinasGeo());
    add("tecnicos", tecnicosGeo());
    add("perc-linha", pg.linha, { lineMetrics: true });
    add("perc-atual", pg.atual);
    add("perc-pontos", pg.pontos);
    add("perc-marcos", pg.marcos);
    add("perc-agora", vazio);
    // as rotas do vídeo wall (26/11/2026): do técnico em deslocamento até a usina de destino, com a chegada prevista
    add("rotas", rotasGeo());
    var nv = { 1: P.t["--alerta-cheio"], 2: P.t["--severo"], 3: P.t["--critico"] };
    var corAviso = ["match", ["get", "nivel"], 1, nv[1], 2, nv[2], nv[3]];
    // o aviso só com as linhas (01/12/2026, Levi: "esse alerta aí de tempestade, ele fica primeiro uma sombra amarelada
    // e umas linhas, né? Deixa só as linhas, aí você pode preencher o espaço entre as linhas para mostrar ali o que tá
    // laranja, o que não tá"): o contorno na cor do nível (cheio o que vale agora, tracejado o que vai começar) e o
    // preenchimento só no laranja (Perigo) e no vermelho (Grande perigo); o amarelo (Perigo potencial) fica só na linha
    var preenche = ["match", ["get", "nivel"], 1, 0, 2, 0.2, 0.28];
    var L = [
      // o clima ANTES da máscara de fora do Brasil (01/12/2026, Levi: "tá pegando uns pontos de um possível incêndio
      // fora do país [...] pontos vermelhos no fundo preto"): o foco, o anel e o aviso de fora ficam cobertos por ela
      { id: "avisos", type: "fill", source: "avisos", filter: ["!", ["get", "futuro"]], paint: { "fill-color": corAviso, "fill-opacity": preenche } },
      { id: "avisos-linha", type: "line", source: "avisos", filter: ["!", ["get", "futuro"]], layout: { "line-join": "round" }, paint: { "line-color": corAviso, "line-width": ["match", ["get", "nivel"], 3, 2.4, 2, 2, 1.6], "line-opacity": 0.95 } },
      { id: "avisos-futuro", type: "line", source: "avisos", filter: ["get", "futuro"], paint: { "line-color": corAviso, "line-width": 1.5, "line-dasharray": [3, 2] } },
      // a área do aviso que ainda vai começar, quase transparente: só para o mouse achar o aviso (o contorno é fino)
      { id: "avisos-area", type: "fill", source: "avisos", filter: ["get", "futuro"], paint: { "fill-color": corAviso, "fill-opacity": 0.03 } },
      { id: "focos", type: "circle", source: "focos", paint: { "circle-color": P.t["--severo"], "circle-opacity": 0.8, "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 1.6, 10, 3.2] } },
      { id: "aneis", type: "circle", source: "aneis", paint: { "circle-color": comAlfa(P.t["--critico"], 0.12), "circle-stroke-color": P.t["--critico"], "circle-stroke-width": 2, "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 6, 12, 14] } },
      // só o Brasil: o resto do mundo coberto, e o contorno do país em verde Grid (pulsa de leve)
      { id: "fora", type: "fill", source: "fora", paint: { "fill-color": P.fora } }
    ].concat(P.cos ? [
      // a grade de 5 em 5 graus e o litoral que brilha (17/12/2026, o visual do mapa do COS): três faixas largas e
      // apagadas por baixo da linha firme, tudo parado
      { id: "grade", type: "line", source: "grade", paint: { "line-color": P.grade, "line-width": 1 } }
    ].concat([[16, 0.035, 8], [9, 0.07, 4], [4.5, 0.16, 1.5]].map(function (b, i) {
      return { id: "brasil-brilho-" + i, type: "line", source: "brasil", layout: { "line-join": "round" },
               paint: { "line-color": P.verde, "line-width": b[0], "line-opacity": b[1], "line-blur": b[2] } };
    })) : [], [
      { id: "brasil-borda", type: "line", source: "brasil", layout: { "line-join": "round" },
        paint: P.cos ? { "line-color": P.verde, "line-width": 2.2, "line-opacity": P.claro ? 0.9 : 0.8 }
                     : { "line-color": P.verde, "line-width": ["interpolate", ["linear"], ["zoom"], 3, 1.2, 10, 2.4], "line-opacity": 0.85,
                         "line-opacity-transition": { duration: 1300, delay: 0 } } },
      { id: "rotas", type: "line", source: "rotas", paint: { "line-color": P.t["--info-cheio"], "line-width": 2.2, "line-dasharray": [2, 2] } },
      { id: "rotas-rot", type: "symbol", source: "rotas", layout: { "symbol-placement": "line-center", "text-field": ["get", "rot"], "text-font": FONTE_M, "text-size": 12 },
        paint: { "text-color": P.t["--info-cheio"], "text-halo-color": P.halo, "text-halo-width": 2 } },
      // o percurso (a animação da prévia, Levi, 12/11/2026): a linha que esquenta do início (apagada) ao fim (verde Grid),
      // com halo, as setas do sentido, o trecho atual andando (as "formigas"), os pontos de perto, os marcos e o "agora"
      { id: "perc-halo", type: "line", source: "perc-linha", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": P.verde, "line-opacity": 0.2, "line-width": z([[5, 6], [12, 12], [16, 18]]) } },
      { id: "perc-linha", type: "line", source: "perc-linha", layout: { "line-cap": "round", "line-join": "round" }, paint: {
        "line-gradient": ["interpolate", ["linear"], ["line-progress"], 0, mistura(P.fraco, P.verde, 0.35), 1, P.verde],
        "line-width": z([[5, 2.6], [12, 4.2], [16, 6.5]]) } },
      { id: "perc-formigas", type: "line", source: "perc-atual", layout: { "line-cap": "butt", "line-join": "round" }, paint: { "line-color": P.t["--papel"], "line-opacity": 0.85, "line-width": z([[5, 1.2], [12, 1.8], [16, 2.6]]), "line-dasharray": [0, 4, 3] } },
      { id: "perc-setas", type: "symbol", source: "perc-linha", minzoom: 7, layout: { "symbol-placement": "line", "symbol-spacing": 90, "icon-image": "seta", "icon-size": ["interpolate", ["linear"], ["zoom"], 8, 0.75, 15, 1.05], "icon-allow-overlap": true, "icon-ignore-placement": true, "icon-rotation-alignment": "map" } },
      { id: "perc-pontos", type: "circle", source: "perc-pontos", minzoom: 9, filter: ["!", ["get", "ponta"]], paint: { "circle-color": ["get", "cor"], "circle-radius": 3.6, "circle-stroke-color": P.t["--superficie"], "circle-stroke-width": 1.2 } },
      { id: "perc-pontas", type: "circle", source: "perc-pontos", filter: ["get", "ponta"], paint: { "circle-color": ["get", "cor"], "circle-radius": 7, "circle-stroke-color": P.forte, "circle-stroke-width": 2.4 } },
      // a usina: o ponto do COS (desde 17/12/2026; o losango até ali) que cresce com o zoom (Levi, 11/11/2026), uma a
      // uma (nunca agrupada). O anel vermelho que pulsava em volta da crítica saiu (Levi, 12/11/2026: "TIRE ESSA BORDA
      // ENORME DAS UFVs em vermelho!")
      // a usina escolhida no Usinas (01/12/2026, o painel da usina): o anel claro com o halo escuro, como o técnico
      // escolhido (o anel branco), por baixo do ponto
      { id: "usinas-sel-halo", type: "circle", source: "usinas", filter: ["get", "sel"], paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 15, 10, 21, 15, 30], "circle-color": P.t["--papel-tinta"], "circle-opacity": 0.55 } },
      { id: "usinas-sel", type: "circle", source: "usinas", filter: ["get", "sel"], paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 12, 10, 17, 15, 25], "circle-color": "transparent", "circle-stroke-color": P.t["--papel"], "circle-stroke-width": 3 } },
      { id: "usinas", type: "symbol", source: "usinas", layout: { "icon-image": ["get", "icone"], "icon-size": tamanhoUsina(1),
        "icon-allow-overlap": true, "icon-ignore-placement": true, "symbol-sort-key": ["get", "ordem"] } },
      // no vídeo wall a usina é a bolinha na cor do estado (27/11/2026, Levi: "as usinas poderiam ficar com bolinha
      // redonda, né? E as equipes um pouquinho menores"), maior quanto mais grave
      { id: "usinas-bola", type: "circle", source: "usinas", layout: { visibility: D.tv ? "visible" : "none", "circle-sort-key": ["get", "ordem"] },
        // o redesenho de 01/12/2026 (Levi: "essas bolinhas de por usina, bora tentar fazer um redesign"): quem pede
        // ação aparece e o resto recua. A crítica grande, com o fio claro em volta; a atenção e a sem comunicação médias;
        // a normal pequena e apagada, sem contorno; a sem leitura só o aro cinza (sem cor, que não há o que dizer)
        paint: { "circle-color": ["match", ["get", "tom"], "critico", P.t["--critico"], "alerta", P.t["--alerta-cheio"], "semcom", P.t["--semcom-cheio"],
                                  "ok", mistura(P.t["--ok-cheio"], P.terra, 0.35), P.terra],
                 "circle-opacity": ["match", ["get", "tom"], "ok", 0.8, 1],
                 "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, ["match", ["get", "tom"], "critico", 7, "semcom", 5.5, "alerta", 5.5, "ok", 3.2, 2.8],
                                   10, ["match", ["get", "tom"], "critico", 13, "semcom", 10, "alerta", 10, "ok", 6.5, 5.5]],
                 "circle-stroke-color": ["match", ["get", "tom"], "critico", P.t["--papel"], "ok", P.terra, "alerta", P.t["--fundo"], "semcom", P.t["--fundo"], P.t["--mudo"]],
                 "circle-stroke-width": ["match", ["get", "tom"], "critico", 1.8, "ok", 0, "alerta", 1.4, "semcom", 1.4, 1.2] } },
      { id: "usinas-nome", type: "symbol", source: "usinas", minzoom: 8.5, layout: { "text-field": ["get", "nome"], "text-font": FONTE_M, "text-size": ["interpolate", ["linear"], ["zoom"], 8.5, 10.5, 13, 12.5],
        "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 1.1, "text-optional": true }, paint: { "text-color": P.forte, "text-halo-color": P.halo, "text-halo-width": 1.6 } },
      { id: "perc-marcos", type: "symbol", source: "perc-marcos", layout: { "text-field": ["get", "texto"], "text-font": FONTE_M, "text-size": 11.5, "text-max-width": 16,
        "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 1.2, "text-justify": "auto" }, paint: { "text-color": P.forte, "text-halo-color": P.halo, "text-halo-width": 1.8 } },
      { id: "perc-agora", type: "circle", source: "perc-agora", paint: { "circle-color": P.verde, "circle-radius": 8, "circle-stroke-color": P.t["--fundo"], "circle-stroke-width": 3 } },
      { id: "perc-agora-hora", type: "symbol", source: "perc-agora", layout: { "text-field": ["get", "hora"], "text-font": FONTE_M, "text-size": 12, "text-offset": [0, -1.6], "text-allow-overlap": true },
        paint: { "text-color": P.forte, "text-halo-color": P.halo, "text-halo-width": 2 } },
      // o técnico (Levi, 12/11/2026: "aumente um pouco o tamanho do circulo dos técnicos"): o círculo na cor da situação
      // com as iniciais (de outro dia, só o contorno); o escolhido com o anel branco e o halo escuro
      { id: "tecnicos-halo", type: "circle", source: "tecnicos", filter: ["get", "sel"], paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 14, 10, 18], "circle-color": P.t["--papel-tinta"] } },
      { id: "tecnicos", type: "circle", source: "tecnicos", layout: { "circle-sort-key": ["get", "ordem"] }, paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 10, 10, 14],
        "circle-color": corDoTecnico(),
        "circle-stroke-color": ["case", ["get", "sel"], P.t["--papel"], ["get", "velho"], P.t["--mudo"], P.t["--superficie"]],
        "circle-stroke-width": ["case", ["get", "sel"], 3.2, ["get", "velho"], 2.6, 1.8] } },
      { id: "tecnicos-ini", type: "symbol", source: "tecnicos", layout: { "text-field": ["get", "ini"], "text-font": FONTE_M, "text-size": 11, "text-allow-overlap": true, "text-ignore-placement": true },
        paint: { "text-color": ["case", ["get", "velho"], P.fraco, P.t["--fundo"]] } }
    ]);
    L.forEach(function (l) { if (!mapa.getLayer(l.id)) mapa.addLayer(l); });
    if (D.tv) mapa.setLayoutProperty("usinas", "visibility", "none");      // no vídeo wall, a bolinha no lugar do losango
    aplicarFoco();
    aplicarBase();
    radarCamadas();          // a troca de tema refaz o estilo: as camadas do radar voltam junto
  }
  function corDoTecnico() {
    return ["case", ["get", "velho"], P.t["--superficie"], ["get", "cor"]];
  }
  function tamanhoUsina(f) {
    return ["interpolate", ["linear"], ["zoom"], 3, 0.5 * f, 6, 0.65 * f, 9, 0.85 * f, 12, 1.1 * f, 15, 1.4 * f];
  }

  // os dois focos (Levi, 12/11/2026: "Quero ter dois focos, foco técnico e focos usina, dessa forma dá para focar
  // melhor"): no foco técnico o técnico manda (a usina menor e mais apagada, o nome só de perto); no foco usina a usina
  // manda (maior, com o nome mais cedo) e o técnico vira um ponto pequeno, sem as iniciais. A escolha fica no navegador
  function aplicarFoco() {
    if (!mapa.getLayer("usinas")) return;
    var u = foco === "usina";
    mapa.setLayoutProperty("usinas", "icon-size", tamanhoUsina(u ? 1.25 : (D.modo === "tecnicos" ? 0.8 : 1)));
    mapa.setLayoutProperty("usinas", "icon-image", ["get", u ? "icone" : "icone_t"]);
    mapa.setPaintProperty("usinas", "icon-opacity", u || D.modo !== "tecnicos" ? 1 : 0.75);
    mapa.setLayerZoomRange("usinas-nome", u ? 6.5 : 9.5, 24);
    if (mapa.getLayer("tecnicos")) {
      mapa.setPaintProperty("tecnicos", "circle-radius", u ? ["interpolate", ["linear"], ["zoom"], 3, 5, 10, 7]
                                                           : ["interpolate", ["linear"], ["zoom"], 3, 10, 10, 14]);
      mapa.setPaintProperty("tecnicos", "circle-color", u ? P.t["--mudo"] : corDoTecnico());
      mapa.setPaintProperty("tecnicos", "circle-opacity", u ? 0.55 : 1);
      mapa.setPaintProperty("tecnicos", "circle-stroke-opacity", u ? 0.55 : 1);
      mapa.setLayoutProperty("tecnicos-ini", "visibility", u ? "none" : "visible");
      mapa.setPaintProperty("tecnicos-halo", "circle-opacity", u ? 0.4 : 1);
    }
    quadro.querySelectorAll("[data-eq-foco]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-eq-foco") === foco));
    });
  }
  // o Mapa | Satélite (Levi, 12/11/2026: "Quero a visão de mapa e satélite"; a Esri, com a chave de Base > Chaves): no
  // satélite a imagem manda, e as ruas ficam finas e translúcidas por cima
  var SO_MAPA = ["terra", "mata-baixa", "uso-verde", "uso-urbano", "agua", "predio"];
  var ZOOM_SAT = [8, 9.5];
  function aplicarBase() {
    if (!D.satelite || !mapa.getLayer("satelite")) return;
    if (fundoBase === "auto") {
      var entra = function (a, b) { return ["interpolate", ["linear"], ["zoom"], ZOOM_SAT[0], a, ZOOM_SAT[1], b]; };
      mapa.setLayoutProperty("satelite", "visibility", "visible");
      mapa.setLayerZoomRange("satelite", ZOOM_SAT[0], 24);
      mapa.setPaintProperty("satelite", "raster-opacity", entra(0, 1));
      SO_MAPA.forEach(function (id) {
        if (mapa.getLayer(id)) { mapa.setLayoutProperty(id, "visibility", "visible"); mapa.setPaintProperty(id, "fill-opacity", entra(1, 0)); }
      });
      ["menor", "media", "maior", "rodovia"].forEach(function (v) {
        if (mapa.getLayer("via-" + v)) mapa.setPaintProperty("via-" + v, "line-opacity", entra(1, v === "menor" ? 0 : 0.55));
        if (mapa.getLayer("casco-" + v)) mapa.setPaintProperty("casco-" + v, "line-opacity", entra(1, 0));
      });
      return;
    }
    var sat = fundoBase === "satelite";
    mapa.setLayoutProperty("satelite", "visibility", sat ? "visible" : "none");
    if (mapa.getLayer("grade")) mapa.setLayoutProperty("grade", "visibility", sat ? "none" : "visible");
    SO_MAPA.forEach(function (id) { if (mapa.getLayer(id)) mapa.setLayoutProperty(id, "visibility", sat ? "none" : "visible"); });
    ["menor", "media", "maior", "rodovia"].forEach(function (v) {
      if (mapa.getLayer("via-" + v)) mapa.setPaintProperty("via-" + v, "line-opacity", sat ? (v === "menor" ? 0 : 0.55) : 1);
      if (mapa.getLayer("casco-" + v)) mapa.setPaintProperty("casco-" + v, "line-opacity", sat ? 0 : 1);
    });
    quadro.querySelectorAll("[data-eq-base]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-eq-base") === fundoBase));
    });
  }

  // o pulso das divisas do Brasil (o pedido do Levi de 11/11/2026), desde 17/12/2026 só no vídeo wall: na tela o litoral
  // brilha parado, como no mapa do COS, e o mapa não fica redesenhando à toa (a transição de 1,3 s a cada 1,3 s o
  // mantinha redesenhando o tempo todo)
  var fase = false;
  setInterval(function () {
    if (P.cos || !mapa.getLayer("brasil-borda")) return;
    fase = !fase;
    mapa.setPaintProperty("brasil-borda", "line-opacity", fase ? 0.35 : 0.95);
  }, 1300);
  // as formigas do trecho atual do percurso (a prévia; pedida pelo Levi, roda também com os efeitos desligados)
  var FORMIGAS = [[0, 4, 3], [0.5, 4, 2.5], [1, 4, 2], [1.5, 4, 1.5], [2, 4, 1], [2.5, 4, 0.5], [3, 4, 0], [0, 0.5, 3, 3.5],
                  [0, 1, 3, 3], [0, 1.5, 3, 2.5], [0, 2, 3, 2], [0, 2.5, 3, 1.5], [0, 3, 3, 1], [0, 3.5, 3, 0.5]];
  var passoFormiga = 0;
  setInterval(function () {
    if (!D.percurso || !mapa.getLayer("perc-formigas")) return;
    passoFormiga = (passoFormiga + 1) % FORMIGAS.length;
    mapa.setPaintProperty("perc-formigas", "line-dasharray", FORMIGAS[passoFormiga]);
  }, 60);

  // ── a reprodução do percurso: o traço se desenha do início ao fim, com o "agora" andando e a hora ──────────────────
  // a barra mora na gaveta, que vem DEPOIS deste script na página: é procurada quando o mapa carrega
  var rp = null, R = null;
  function horaDe(t) {
    return new Date(t * 1000).toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });
  }
  function desenharAte(t) {
    var p = D.percurso.pontos, coords = [], c = p[0].c;
    for (var i = 0; i < p.length; i++) {
      if (p[i].t <= t) { coords.push(p[i].c); c = p[i].c; continue; }
      var a = p[i - 1] || p[i], f = a.t === p[i].t ? 1 : (t - a.t) / (p[i].t - a.t);
      c = [a.c[0] + (p[i].c[0] - a.c[0]) * f, a.c[1] + (p[i].c[1] - a.c[1]) * f];
      coords.push(c);
      break;
    }
    var fim = t >= R.t1;
    mapa.getSource("perc-linha").setData(linhaGeo(fim ? D.percurso.linha : coords));
    mapa.getSource("perc-agora").setData(fim ? fc([]) : fc([ponto(c, { hora: horaDe(t) })]));
    if (rp) {
      rp.querySelector("[data-eq-replay-tempo]").value = String(Math.round((t - R.t0) / Math.max(1, R.t1 - R.t0) * 1000));
      rp.querySelector("[data-eq-replay-hora]").textContent = horaDe(t);
      var bt = rp.querySelector("[data-eq-replay-tocar] i");
      if (bt) bt.className = "ph ph-" + (R.tocando ? "pause" : "play");
    }
  }
  var ultimoQuadro = 0;
  function quadroReplay(ms) {
    if (!R || !R.tocando) return;
    var dt = ultimoQuadro ? (ms - ultimoQuadro) / 1000 : 0;
    ultimoQuadro = ms;
    R.t = Math.min(R.t1, R.t + dt * R.vel);
    if (R.t >= R.t1) R.tocando = false;
    desenharAte(R.t);
    if (R.tocando) requestAnimationFrame(quadroReplay);
  }
  function tocar(vel) {
    if (R.t >= R.t1) R.t = R.t0;
    R.vel = vel; R.tocando = true; ultimoQuadro = 0;
    requestAnimationFrame(quadroReplay);
  }
  function prepararReplay() {
    var p = D.percurso.pontos;
    if (p.length < 2) return;
    R = { t0: p[0].t, t1: p[p.length - 1].t, t: p[p.length - 1].t, tocando: false, vel: 480 };
    rp = document.querySelector("[data-eq-replay]");
    if (!rp) return;
    rp.hidden = false;
    var vel = rp.querySelector("[data-eq-replay-vel]");
    rp.querySelector("[data-eq-replay-hora]").textContent = horaDe(R.t1);
    rp.querySelector("[data-eq-replay-tocar]").addEventListener("click", function () {
      if (R.tocando) { R.tocando = false; desenharAte(R.t); } else tocar(+vel.value);
    });
    rp.querySelector("[data-eq-replay-tempo]").addEventListener("input", function (e) {
      R.tocando = false;
      R.t = R.t0 + (R.t1 - R.t0) * (+e.target.value) / 1000;
      desenharAte(R.t);
    });
    vel.addEventListener("change", function () { if (R.tocando) R.vel = +vel.value; });
  }

  mapa.on("load", function () {
    fetch(new URL(D.brasil, location.href).href, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (g) { brasilGeo = g; }).catch(function () { brasilGeo = null; })
      .then(function () {
        nossas();
        if (D.percurso && D.percurso.pontos.length > 1) {
          // o percurso aparece inteiro na hora (Levi, 26/11/2026: "Demorou um pouco para mostrar o percurso. Seria
          // interessante se mostrasse um pouquinho mais rápido"): até ali a câmera voava 1,8 s e o traço se desenhava
          // sozinho em ~8 s (a prévia de 12/11). A reprodução segue na barra, para quem quiser tocar
          prepararReplay();
          var cx = D.percurso.caixa;
          mapa.fitBounds([[cx[0], cx[1]], [cx[2], cx[3]]], { padding: 90, maxZoom: 15, duration: REDUZIDO ? 0 : 500 });
        }
        if (D.usina_sel) irAUsina(D.usina_sel, 0);          // a página aberta já com a usina escolhida
        if (D.radar && RAD.ligado) radarCarregar();
        if (D.tv) tvComecar();
      });
  });
  // a troca de tema refaz o estilo com as cores do tema novo; só depois do 1º carregamento e só quando o tema MUDA (o
  // base.html regrava o mesmo data-tema ao abrir a página, e refazer o estilo no meio do carregamento o deixava vazio)
  var temaAtual = raiz.getAttribute("data-tema"), carregado = false;
  function trocarTema() {
    var t = raiz.getAttribute("data-tema");
    if (!carregado || t === temaAtual) return;
    temaAtual = t;
    P = paleta();
    mapa.setStyle(estilo(), { diff: false });
    mapa.once("style.load", nossas);
  }
  // a troca no meio do carregamento fica para o fim dele
  mapa.once("load", function () { carregado = true; trocarTema(); });
  new MutationObserver(trocarTema).observe(raiz, { attributes: true, attributeFilter: ["data-tema"] });

  // ── a dica, o clique e os botões ────────────────────────────────────────────────────────────────────────────────
  var porPid = {}, porUsina = {};
  D.tecnicos.forEach(function (t) { porPid[t.pid] = t; });
  D.usinas.forEach(function (u) { porUsina[u.id] = u; });
  // a câmera vai à usina escolhida (01/12/2026, o painel da usina): perto o bastante para ver em volta (zoom 9, o do
  // protótipo), sem afastar quem já está mais perto
  function irAUsina(id, dur) {
    var u = porUsina[String(id)];
    if (u) mapa.easeTo({ center: u.c, zoom: Math.max(mapa.getZoom(), 9), duration: REDUZIDO ? 0 : (dur == null ? 450 : dur), essential: true });
  }
  function linha(tag, texto) {
    if (!texto) return;
    var e = document.createElement(tag); e.textContent = texto; dica.appendChild(e);
  }
  function mostrar(linhas, x, y) {
    dica.textContent = "";
    linha("b", linhas[0]); linha("span", linhas[1]); linha("small", linhas[2]); linha("small", linhas[3]);
    dica.hidden = false;
    var q = palco.getBoundingClientRect(), w = dica.offsetWidth, h = dica.offsetHeight;
    var esq = x + 14, topo = y + 14;
    if (esq + w > q.width - 6) esq = x - w - 10;
    if (topo + h > q.height - 6) topo = y - h - 10;
    dica.style.left = Math.max(6, esq) + "px";
    dica.style.top = Math.max(6, topo) + "px";
  }
  function esconder() { dica.hidden = true; }
  mapa.on("mousemove", "tecnicos", function (e) {
    var t = porPid[e.features[0].properties.pid];
    if (!t) return;
    mapa.getCanvas().style.cursor = "pointer";
    mostrar([t.nome, t.equipe || "sem equipe", t.rotulo + (t.velho ? " · última posição " + t.hora : ""),
             "Clique para ver o percurso do dia"], e.point.x, e.point.y);
  });
  function dicaUsina(e) {
    var u = porUsina[e.features[0].properties.id];
    if (!u) return;
    mapa.getCanvas().style.cursor = "pointer";
    var cos = u.agora ? "Agora (COS): " + u.agora.rotulo + (u.agora.motivo ? " · " + u.agora.motivo : "") : "";
    mostrar([u.nome, u.onde, cos, u.rotulo ? "Clima: " + u.rotulo + (u.motivo ? ": " + u.motivo : "") : ""], e.point.x, e.point.y);
  }
  mapa.on("mousemove", "usinas", dicaUsina);
  mapa.on("mousemove", "usinas-bola", dicaUsina);
  // o aviso do INMET se explica no mouse (27/11/2026, Levi: "Ao passar o mouse nessas linhas aí com pintada de amarelo,
  // laranja, não aparece muita coisa não"): o evento e o nível, o que o nível quer dizer e quando vale, o que é e o que
  // pode acontecer na usina. A usina e o técnico mandam na dica: o aviso só fala onde não há um deles
  function dicaAviso(e) {
    var sobre = ["usinas", "usinas-bola", "tecnicos"].filter(function (id) { return mapa.getLayer(id); });
    if (mapa.queryRenderedFeatures(e.point, { layers: sobre }).length) return;
    var p = e.features[0].properties, qd = String(p.quer_dizer || "");
    mapa.getCanvas().style.cursor = "help";
    mostrar(["Aviso do INMET: " + (p.evento || "") + (p.severidade ? " · " + p.severidade : ""),
             (qd ? qd.charAt(0).toUpperCase() + qd.slice(1) + " · " : "") + (p.validade || ""),
             p.o_que_e || "", p.na_usina ? "Na usina: " + p.na_usina : ""], e.point.x, e.point.y);
  }
  mapa.on("mousemove", "avisos", dicaAviso);
  mapa.on("mousemove", "avisos-area", dicaAviso);
  ["tecnicos", "usinas", "usinas-bola", "avisos", "avisos-area"].forEach(function (id) {
    mapa.on("mouseleave", id, function () { mapa.getCanvas().style.cursor = ""; esconder(); });
  });
  mapa.on("dragstart", esconder);
  mapa.on("click", "tecnicos", function (e) {
    var t = porPid[e.features[0].properties.pid];
    if (D.tv) { if (t) tvZoom(t.c, "<b>" + esc(t.nome) + "</b><small>" + esc(t.rotulo + (t.hora ? " · " + t.hora : "")) + "</small>"); return; }
    if (t && t.url) abrirNoLugar(new URL(t.url, location.href).href, true);
  });
  mapa.on("click", "usinas-bola", function (e) { if (D.tv) tvZoomUsina(e.features[0].properties.id); });
  mapa.on("click", "usinas", function (e) {
    if (D.tv) { tvZoomUsina(e.features[0].properties.id); return; }
    // no Usinas, o clique abre o painel da usina no lugar da lista (01/12/2026, a 2ª parte do redesenho de 26/11/2026)
    if (D.modo === "usinas") {
      var alvo = new URL(location.href);
      alvo.searchParams.set("usina", String(e.features[0].properties.id));
      abrirNoLugar(alvo.href, true);
      return;
    }
    var c = e.features[0].geometry.coordinates;
    mapa.flyTo({ center: c, zoom: Math.max(mapa.getZoom(), ZOOM_USINA), duration: REDUZIDO ? 300 : 900, essential: true });
  });
  quadro.addEventListener("click", function (e) {
    var ch = e.target.closest("[data-eq-chuva]");
    if (ch) { radarLigar(!RAD.ligado); guardar("nexus.equipe.chuva", RAD.ligado ? "1" : "0"); return; }
    var rt = e.target.closest("[data-eq-radar-tocar]");
    if (rt) { if (RAD.timer) radarParar(); else radarTocar(); return; }
    var f = e.target.closest("[data-eq-foco]");
    if (f) { foco = f.getAttribute("data-eq-foco"); if (D.tv) guardar("nexus.equipe.foco.tv", foco); aplicarFoco(); return; }
    var bb = e.target.closest("[data-eq-base]");
    if (bb && bb.hasAttribute("data-eq-sem-chave")) {
      // sem a chave da Esri: o botão diz o que falta (Levi, 12/11/2026: "CADÊ A OPÇÃO MAPA/SATÉLITE??")
      var falta = quadro.querySelector(".eq-sat-falta");
      if (falta) { falta.hidden = !falta.hidden; bb.setAttribute("aria-expanded", String(!falta.hidden)); }
      return;
    }
    if (bb) { fundoBase = bb.getAttribute("data-eq-base"); aplicarBase(); return; }
    var b = e.target.closest("[data-eq-zoom]");
    if (!b) return;
    var q = b.getAttribute("data-eq-zoom"), dur = REDUZIDO ? 200 : 450;
    if (q === "mais") mapa.zoomTo(mapa.getZoom() + 2, { duration: dur });
    else if (q === "menos") mapa.zoomTo(mapa.getZoom() - 2, { duration: dur });
    else if (q === "inteiro") mapa.fitBounds(BRASIL, { padding: 24, duration: dur });
    else if (q === "percurso" && D.percurso) {
      var cx = D.percurso.caixa;
      mapa.fitBounds([[cx[0], cx[1]], [cx[2], cx[3]]], { padding: 90, maxZoom: 15, duration: 900 });
    }
  });

  // ── a chuva do radar (26/11/2026) ─────────────────────────────────────────────────────────────────────────────────
  // O Levi, no redesenho do mapa: "a parte de clima poderia ser mais visual, tipo, você pode estar azul, mais chuva,
  // quando tiver fortalecendo, ficar uma região mais vermelha". Os quadros das últimas 2 h da RainViewer, pelo Nexus
  // (o navegador nunca pede a ela; equipe_tela.equipe_radar_*), do azul (fraca) ao vermelho (forte), debaixo da máscara
  // de fora do Brasil. Só o quadro da vez fica visível (o oculto não pede bloco); de perto fica mais transparente, porque
  // o radar só vai até o zoom 7. Na tela começa ligado (a escolha fica no navegador); no vídeo wall, na vez da Chuva
  var RAD = { q: [], i: 0, ligado: !D.tv && guardado("nexus.equipe.chuva", "1") === "1", timer: null, pedido: false };
  var barraRadar = palco.querySelector("[data-eq-radar]");
  function horaRadar(t) {
    var min = Math.round((Date.now() / 1000 - t) / 60), h = horaDe(t);
    return min <= 12 ? h + " · agora" : h + " · há " + (min >= 60 ? Math.floor(min / 60) + " h " + (min % 60) + " min" : min + " min");
  }
  function radarCamadas() {
    // só depois das nossas camadas (a máscara "fora"): antes do estilo carregar, o addSource quebraria
    if (!D.radar || !RAD.q.length || !mapa.getSource("fora")) return;
    var antes = mapa.getLayer("fora") ? "fora" : undefined;
    RAD.q.forEach(function (q, k) {
      var id = "radar" + k;
      if (!mapa.getSource(id)) mapa.addSource(id, { type: "raster", tileSize: 256, maxzoom: 7, attribution: "Radar: RainViewer",
        tiles: [blocoDoRadar(D.radar.bloco, q.path, location.href)] });
      if (!mapa.getLayer(id)) mapa.addLayer({ id: id, type: "raster", source: id, layout: { visibility: "none" },
        paint: { "raster-opacity": ["interpolate", ["linear"], ["zoom"], 7, 0.8, 12, 0.35], "raster-fade-duration": 0 } }, antes);
    });
    radarMostrar(RAD.i);
  }
  function radarMostrar(i) {
    RAD.i = i;
    RAD.q.forEach(function (q, k) {
      if (mapa.getLayer("radar" + k)) mapa.setLayoutProperty("radar" + k, "visibility", RAD.ligado && k === i ? "visible" : "none");
    });
    if (barraRadar && RAD.q.length) {
      barraRadar.querySelector("[data-eq-radar-quadro]").value = String(i);
      barraRadar.querySelector("[data-eq-radar-hora]").textContent = horaRadar(RAD.q[i].time);
    }
  }
  function radarTirar() {
    RAD.q.forEach(function (_q, k) {
      if (mapa.getLayer("radar" + k)) mapa.removeLayer("radar" + k);
      if (mapa.getSource("radar" + k)) mapa.removeSource("radar" + k);
    });
  }
  // `renovar` (a releitura do vídeo wall): pede a lista de novo e só troca as camadas se veio um quadro mais novo
  function radarCarregar(renovar) {
    if ((RAD.pedido && !renovar) || !D.radar) return;
    RAD.pedido = true;
    fetch(new URL(D.radar.lista, location.href).href, { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then(function (j) {
        var q = j.quadros || [];
        // no vídeo wall a chuva é o último quadro, parado (27/11/2026, Levi: "esse GIF aí do clima, não precisa não, deixa
        // sempre no último"): só ele é pedido, sem tocar e sem a barra do tempo (campo.css)
        if (D.tv) q = q.slice(-1);
        var ultimo = function (l) { return l.length ? l[l.length - 1].path : ""; };
        if (renovar && RAD.q.length && ultimo(q) === ultimo(RAD.q)) return;
        radarTirar();
        RAD.q = q;
        RAD.i = Math.max(0, RAD.q.length - 1);
        if (barraRadar) barraRadar.querySelector("[data-eq-radar-quadro]").max = String(RAD.i);
        radarCamadas();
      })
      .catch(function () {
        if (renovar && RAD.q.length) return;          // a renovação que falha deixa o quadro que já está
        RAD.pedido = false;
        if (barraRadar) barraRadar.querySelector("[data-eq-radar-hora]").textContent = "O radar da chuva não respondeu agora.";
      });
  }
  function radarTocar() {
    clearInterval(RAD.timer);
    if (!RAD.q.length) return;
    RAD.timer = setInterval(function () { radarMostrar(RAD.i >= RAD.q.length - 1 ? 0 : RAD.i + 1); }, 650);
    if (barraRadar) barraRadar.querySelector("[data-eq-radar-tocar] i").className = "ph ph-pause";
  }
  function radarParar() {
    clearInterval(RAD.timer); RAD.timer = null;
    if (barraRadar) barraRadar.querySelector("[data-eq-radar-tocar] i").className = "ph ph-play";
  }
  function radarLigar(on) {
    RAD.ligado = on;
    if (on) radarCarregar(); else radarParar();
    radarMostrar(RAD.i);
    if (barraRadar) barraRadar.hidden = !on;
    quadro.querySelectorAll("[data-eq-chuva]").forEach(function (b) { b.setAttribute("aria-pressed", String(on)); });
  }
  if (barraRadar) {
    barraRadar.querySelector("[data-eq-radar-quadro]").addEventListener("input", function (e) { radarParar(); radarMostrar(+e.target.value); });
    radarLigar(RAD.ligado);
  }

  // ── a releitura do vídeo wall no lugar (27/11/2026) ─────────────────────────────────────────────────────────────
  // O campo-videowall.js relê a página de 2 em 2 min sem recarregá-la e manda aqui os dados novos do mapa: as usinas (a
  // cor de agora), os técnicos, as rotas, o que dizer de cada usina no zoom e o clima. O mapa, o satélite, o zoom e a vez
  // do giro ficam como estão; a chuva pede a lista de novo e troca só se veio um quadro mais novo
  document.addEventListener("eqtv:dados", function (e) {
    var N = e.detail || {};
    ["usinas", "tecnicos", "rotas", "tv_usinas", "clima"].forEach(function (k) { if (k in N) D[k] = N[k]; });
    porPid = {}; porUsina = {};
    D.tecnicos.forEach(function (t) { porPid[t.pid] = t; });
    D.usinas.forEach(function (u) { porUsina[u.id] = u; });
    if (!mapa.getSource("usinas")) return;
    mapa.getSource("usinas").setData(usinasGeo());
    mapa.getSource("tecnicos").setData(tecnicosGeo());
    mapa.getSource("rotas").setData(rotasGeo());
    if (D.clima) {
      mapa.getSource("avisos").setData(D.clima.avisos);
      mapa.getSource("focos").setData(fc(D.clima.focos.map(function (c) { return ponto(c); })));
      mapa.getSource("aneis").setData(fc(D.clima.aneis.map(function (c) { return ponto(c); })));
    }
    if (D.radar) radarCarregar(true);
  });

  // ── o percurso no lugar (27/11/2026) ────────────────────────────────────────────────────────────────────────────
  // Levi: "quando eu clicar no técnico, eu gostaria de ver o percurso [...] Quando eu clico no técnico, ele atualiza o
  // link para depois atualizar o percurso, não, ele atualiza o percurso direto". O clique no técnico (no mapa, na lista,
  // nos eventos, no "Ver todos os técnicos" e no Ver percurso com outro período) pede a MESMA rota por trás (o registro
  // da LGPD do percurso é o de sempre, no servidor) e troca só o painel ao lado e o percurso no mapa, sem recarregar a
  // página: o mapa não pisca, o fundo não baixa de novo e a câmera vai direto ao percurso. Sem o painel na resposta (a
  // sessão que caiu, um erro), o link de sempre
  var trocando = null;
  function abrirNoLugar(url, empurrar) {
    if (D.tv || !trocaNoLugar(url, location.href)) { location.href = url; return; }
    if (trocando) trocando.abort();
    var ctl = window.AbortController ? new AbortController() : null;
    trocando = ctl;
    var lado = document.querySelector(".eq-lado");
    if (lado) lado.setAttribute("aria-busy", "true");
    fetch(url, { credentials: "same-origin", signal: ctl ? ctl.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.text(); })
      .then(function (html) {
        var doc = new DOMParser().parseFromString(html, "text/html");
        var dados = doc.getElementById("eq-dados"), novoLado = doc.querySelector(".eq-lado"), novoCorpo = doc.querySelector(".eq-corpo");
        var velhoLado = document.querySelector(".eq-lado"), velhoCorpo = document.querySelector(".eq-corpo");
        if (!dados || !novoLado || !novoCorpo || !velhoLado || !velhoCorpo) throw new Error("sem o painel");
        var N = JSON.parse(dados.textContent);
        if (R) R.tocando = false;
        velhoLado.replaceWith(document.adoptNode(novoLado));
        velhoCorpo.className = novoCorpo.className;
        var z0 = quadro.querySelector(".eq-zoom"), z1 = doc.querySelector(".eq-zoom");
        if (z0 && z1) z0.replaceWith(document.adoptNode(z1));
        D.percurso = N.percurso; D.tecnicos = N.tecnicos;
        var outraUsina = (N.usina_sel || null) !== (D.usina_sel || null);
        D.usina_sel = N.usina_sel || null;
        porPid = {};
        D.tecnicos.forEach(function (t) { porPid[t.pid] = t; });
        if (empurrar) history.pushState({ eq: 1 }, "", url);
        if (!mapa.getSource("tecnicos")) return;
        mapa.getSource("tecnicos").setData(tecnicosGeo());
        if (outraUsina) {
          mapa.getSource("usinas").setData(usinasGeo());
          if (D.usina_sel) irAUsina(D.usina_sel);
        }
        var pg = percursoGeo();
        mapa.getSource("perc-linha").setData(pg.linha);
        mapa.getSource("perc-atual").setData(pg.atual);
        mapa.getSource("perc-pontos").setData(pg.pontos);
        mapa.getSource("perc-marcos").setData(pg.marcos);
        mapa.getSource("perc-agora").setData(fc([]));
        R = null; rp = null;
        // a gaveta do escolhido é mais larga (eq-corpo--sel): o mapa acompanha a caixa antes de enquadrar
        requestAnimationFrame(function () {
          mapa.resize();
          if (D.percurso && D.percurso.pontos.length > 1) {
            prepararReplay();
            var cx = D.percurso.caixa;
            mapa.fitBounds([[cx[0], cx[1]], [cx[2], cx[3]]], { padding: 90, maxZoom: 15, duration: REDUZIDO ? 0 : 500 });
          }
        });
      })
      .catch(function (err) { if (!(err && err.name === "AbortError")) location.href = url; })
      .then(function () { var l = document.querySelector(".eq-lado"); if (l) l.removeAttribute("aria-busy"); });
  }
  if (!D.tv) {
    document.addEventListener("click", function (e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      var a = e.target.closest("a[href]");
      if (!a || !a.closest(".eq-lado") || a.target || a.hasAttribute("download") || !trocaNoLugar(a.href, location.href)) return;
      e.preventDefault();
      abrirNoLugar(a.href, true);
    });
    document.addEventListener("submit", function (e) {
      var f = e.target;
      if (!f.closest || !f.closest(".eq-lado") || String(f.method || "get").toLowerCase() !== "get") return;
      var u = new URL(f.getAttribute("action") || location.href, location.href);
      u.search = new URLSearchParams(new FormData(f)).toString();
      if (!trocaNoLugar(u.href, location.href)) return;
      e.preventDefault();
      abrirNoLugar(u.href, true);
    });
    // o Voltar do navegador volta ao painel e ao percurso de antes, também no lugar
    window.addEventListener("popstate", function () { abrirNoLugar(location.href, false); });
  }

  // ── o vídeo wall (26/11/2026) ─────────────────────────────────────────────────────────────────────────────────────
  // O protótipo aprovado ("ok sobe") e a referência do COS: o Brasil inteiro fixo na caixa do meio ("tem que ser que caiba
  // exatamente a figura do Brasil e não vai ficar sendo necessário dar zoom, mudar") e o clique com zoom automático e o
  // botão de voltar ("pode até clicar e dar um zoom automático. Mas é importante ter um botão para voltar pro mapa").
  // SEM giro desde 01/12/2026 (Levi: "tira esse negócio de ciclo, de ficar atualizando. Eu quero conseguir clicar e ficar
  // fixo ali [...] a pessoa decide o que vai ver"): o tipo (Usinas, Clima, Equipes) e o zoom ficam até alguém mudar; de
  // 26/11 a 01/12 o tipo girava a cada 20 s e o zoom voltava sozinho ao Brasil em 45 s
  function esc(s) { var d = document.createElement("div"); d.textContent = s == null ? "" : String(s); return d.innerHTML; }
  var TV = null;
  function tvEnquadrar(dur) { mapa.fitBounds(BRASIL, { padding: 16, duration: dur || 0 }); }
  function tvTipo(t) {
    TV.tipo = t;
    document.querySelectorAll("[data-tv-tipo]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-tv-tipo") === t)); });
    // "Clima" e não "Chuva" (01/12/2026, Levi: "Nem sempre é chuva, né? Às vezes tem incêndio também"): o radar, os avisos
    // do INMET e os focos de queimada
    if (TV.raiz) TV.raiz.classList.toggle("eqtv--clima", t === "clima");
    radarLigar(t === "clima");
    if (t === "clima" && RAD.q.length) radarMostrar(RAD.q.length - 1);
    ["avisos", "avisos-linha", "avisos-futuro", "avisos-area", "focos", "aneis"].forEach(function (id) {
      if (mapa.getLayer(id)) mapa.setLayoutProperty(id, "visibility", t === "clima" ? "visible" : "none");
    });
    foco = t === "equipes" ? "tecnico" : "usina";
    aplicarFoco();
    // o técnico um pouco menor que no mapa da tela (27/11/2026, Levi: "as equipes um pouquinho menores")
    if (t === "equipes" && mapa.getLayer("tecnicos")) {
      mapa.setPaintProperty("tecnicos", "circle-radius", ["interpolate", ["linear"], ["zoom"], 3, 8, 10, 11]);
      mapa.setLayoutProperty("tecnicos-ini", "text-size", 10);
    }
    if (mapa.getLayer("usinas-bola")) mapa.setPaintProperty("usinas-bola", "circle-opacity", t === "equipes" ? 0.55 : 1);
  }
  function tvZoom(c, html, z) {
    if (!c) return;
    TV.zoom = true;
    mapa.flyTo({ center: c, zoom: z || ZOOM_TECNICO, duration: REDUZIDO ? 0 : 1200, essential: true });
    TV.pop.setLngLat(c).setHTML(html).addTo(mapa);
    if (TV.brasil) TV.brasil.hidden = false;
  }
  function tvZoomUsina(uid) {
    var u = porUsina[String(uid)];
    if (!u) return;
    var cos = u.agora ? u.agora.rotulo + (u.agora.motivo ? " · " + u.agora.motivo : "") : "";
    var tec = ((D.tv_usinas || {})[String(uid)] || []).map(function (x) { return "<span>" + esc(x) + "</span>"; }).join("");
    tvZoom(u.c, "<b>" + esc(u.nome) + "</b>" + (cos ? "<small>" + esc(cos) + "</small>" : "") + tec, ZOOM_USINA);
  }
  // o + e o − do canto (27/11/2026): um nível por toque, pelo centro, e ficam (sem a volta sozinha desde 01/12/2026).
  // O − que chega ao tamanho do Brasil inteiro devolve o mapa de sempre (o enquadramento)
  function tvZoomBotao(q) {
    var brasil = (mapa.cameraForBounds(BRASIL, { padding: 16 }) || {}).zoom || 3;
    var alvo = Math.min(18, mapa.getZoom() + (q === "mais" ? 1 : -1));
    if (q === "menos" && alvo <= brasil + 0.25) { tvVoltar(); return; }
    TV.zoom = true;
    if (TV.brasil) TV.brasil.hidden = false;
    mapa.easeTo({ zoom: alvo, duration: REDUZIDO ? 0 : 400, essential: true });
  }
  function tvVoltar() {
    if (!TV) return;
    TV.zoom = false; TV.pop.remove();
    if (TV.brasil) TV.brasil.hidden = true;
    tvEnquadrar(REDUZIDO ? 0 : 900);
  }
  function tvComecar() {
    TV = { raiz: document.querySelector("[data-eq-tv]"), tipo: "usinas", zoom: false, brasil: document.querySelector("[data-tv-brasil]"),
           pop: new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 14, className: "eq-tvpop" }) };
    // o Brasil fixo: nada de arrastar, girar ou dar zoom com a mão (o clique ainda dá o zoom automático)
    ["scrollZoom", "boxZoom", "dragPan", "keyboard", "doubleClickZoom", "touchZoomRotate"].forEach(function (h) { mapa[h].disable(); });
    tvEnquadrar(0);
    // a visão de abertura pelo endereço (`?tipo=clima`, 01/12/2026): a parede pode abrir direto no Clima ou nas Equipes;
    // sem ele, nas Usinas, como sempre
    var pedido = new URLSearchParams(location.search).get("tipo");
    tvTipo(["usinas", "clima", "equipes"].indexOf(pedido) >= 0 ? pedido : "usinas");
    // a caixa do mapa muda de tamanho quando a página assenta (a legenda, as fontes) ou a TV muda de resolução: o mapa
    // acompanha e reenquadra o Brasil (27/11/2026: na bancada o desenho ficou com metade da caixa)
    var reenquadrar = function () { mapa.resize(); if (!TV.zoom) tvEnquadrar(0); };
    window.addEventListener("resize", function () { setTimeout(reenquadrar, 80); });
    if (window.ResizeObserver) new ResizeObserver(function () { reenquadrar(); }).observe(caixaMapa);
    setTimeout(reenquadrar, 600);
    document.addEventListener("click", function (e) {
      var tb = e.target.closest("[data-tv-tipo]");
      if (tb) { tvTipo(tb.getAttribute("data-tv-tipo")); return; }
      if (e.target.closest("[data-tv-brasil]")) { tvVoltar(); return; }
      var zb = e.target.closest("[data-tv-zoom]");
      if (zb) { tvZoomBotao(zb.getAttribute("data-tv-zoom")); return; }
      var el = e.target.closest("[data-tv-uid]");
      if (el) { tvZoomUsina(el.getAttribute("data-tv-uid")); return; }
      var tp = e.target.closest("[data-tv-pid]"), t = tp && porPid[tp.getAttribute("data-tv-pid")];
      if (t) tvZoom(t.c, "<b>" + esc(t.nome) + "</b><small>" + esc(t.rotulo + (t.hora ? " · " + t.hora : "")) + "</small>");
    });
    document.addEventListener("keydown", function (e) {
      var el = e.target.closest && e.target.closest("[data-tv-uid]");
      if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tvZoomUsina(el.getAttribute("data-tv-uid")); }
    });
  }
})();
