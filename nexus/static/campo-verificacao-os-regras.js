/* Verificação de OS — as regras da nota (Usinas 360° > Verificação de OS, 11/12/2026).

   CÓPIA da lógica da página de verificação que a supervisão de campo já usava (logica-verificacao-os.js, entregue ao
   Nexus em 11/12/2026: "portar as regras como estão, NÃO reescrever"). As funções abaixo são as originais; mudou só o
   que a página original tirava de variáveis globais, que aqui chega por parâmetro (o mesmo arquivo roda no navegador e
   no Node, para o teste e para a comparação dos modelos de IA):
   - `S.rows` → as linhas da fila que o servidor manda já com os nomes do contrato (`montarOS(linhas, usinaDe)`);
   - `USINA_BY_G` (a lista fixa de 16 usinas da página original) → `usinaDe(g)`, o cadastro do Nexus pelo de-para
     "Fracttal · Classificação 1";
   - `S.sub[o.id].items` → `o.subs` (as subtarefas que a leitura de fundo guardou);
   - `S.pend` → o parâmetro `pend` de `avaliar` (as pendências registradas no livro do Nexus);
   - `S.os` → o parâmetro `lista` do índice de falhas;
   - o `msgTecnico` e o `mailPend` devolvem o texto (a tela mostra); a assinatura do e-mail é quem está logado (a
     original trazia o nome de uma pessoa fixo) e o assunto dos setores cita os clusters da lista (a original dizia
     "Clusters SP/MS", que era a carteira de quem a escreveu).
   O de-para dos campos (o REST que o Nexus lê × o contrato da lógica) está em nexus/torres/campo/DEPARA_VERIFICACAO_OS.md.
   Mudou uma regra aqui, muda a explicação da tela (o "!" amarelo) e o CLAUDE.md da área no mesmo trabalho. */
(function (raiz) {
  "use strict";

  const MIN_FOTOS = {"Preventiva":4,"Corretiva":2,"Corretiva Emergencial":2,"Religamento":1,"Inspeção":3,"Handover":2};
  const CRITERIOS = [
    {k:"fotos", nome:"Evidência fotográfica", peso:20, desc:"Anexos mínimos por tipo: Preventiva 4, Inspeção 3, Corretiva/Handover 2, Religamento e demais 1."},
    {k:"relato", nome:"Relato de execução", peso:20, desc:"Observação/relato com o que foi feito, ação, resultado. ≥ 60 caracteres úteis = completo; 20–60 = parcial."},
    {k:"falha", nome:"Classificação de falha", peso:20, desc:"Só para OS de falha/corretiva: tipo de falha, causa e método de detecção preenchidos."},
    {k:"tempo", nome:"Apontamento de tempo", peso:15, desc:"Duração real > 2 min e coerente com início/fim; alerta se > 6× o previsto."},
    {k:"check", nome:"Checklist / subtarefas", peso:15, desc:"Subtarefas do formulário concluídas (quando a tarefa tem formulário)."},
    {k:"pend", nome:"Pendências tratadas", peso:10, desc:"Se o texto indica algo que depende do cliente (material, autorização, acesso) ou de um setor da Grid (Chamados, HSEQ, Suprimentos, Frota…), deve existir pendência registrada para a OS."},
  ];
  const SETORES_GRID=["Chamados","HSEQ","Suprimentos","Almoxarifado","Frota","Engenharia","PCM","COS","TI / Telecom","RH","Financeiro"];
  const DEST_RX=[
    ["HSEQ",/\b(epi|epis|luvas?|capacete|extintor\w*|seguran[çc]a|nr-?10|nr-?35|nr-?12|acidente|incidente|quase acidente|primeiros socorros|sinaliza[çc][ãa]o|apr|permiss[ãa]o de trabalho|hseq|meio ambiente|res[íi]duos?|derramamento|animal pe[çc]onhento|cobra|abelhas?)\b/i],
    ["Chamados",/\b(chamado|garantia|rma|fabricante|assist[êe]ncia t[ée]cnica|suporte t[ée]cnico|ticket)\b/i],
    ["Frota",/\b(carro|ve[íi]culo|pneu|frota|combust[íi]vel|oficina)\b/i],
    ["Suprimentos",/\b(ferramentas?|instrumentos?|mult[íi]metro|alicate|megger|termovisor|sobressalentes?|estoque)\b/i],
  ];
  function sugDestino(txt){ for(const [d,rx] of DEST_RX) if(rx.test(txt||"")) return d; return "Cliente"; }
  function destinoDe(p){ return clean(p.destino)||"Cliente"; }
  function isCliente(p){ return /^cliente$/i.test(destinoDe(p)); }
  function respLabel(p){ return isCliente(p)? "Cliente"+(p.cliente?" · "+p.cliente:"") : "Grid · "+destinoDe(p); }
  const PEND_RX = {
    "Chamado": /\b(abrir chamado|aberto chamado|abertura de chamado|chamado com|garantia|rma|assist[êe]ncia t[ée]cnica)\b/i,
    "Segurança (HSEQ)": /\b(epi|epis|luvas? isolantes?|capacete|extintor\w*|nr-?10|nr-?35|acidente|incidente|primeiros socorros|sinaliza[çc][ãa]o de seguran[çc]a|animal pe[çc]onhento)\b/i,
    "Material": /\b(troca|trocar|substitu\w*|pe[çc]a|pe[çc]as|material|materiais|fus[íi]vel|ventilador|cooler|cabo|conector|mc4|string box|queimad\w*|avariad\w*|danificad\w*|reposi[çc][ãa]o|sobressalente|compra|aquisi[çc][ãa]o|or[çc]amento|garantia|fabricante|rma|curto interno|defeito|quebrad\w*|disjuntor novo|bateria|nobreak)\b/i,
    "Autorização": /\b(autoriza\w*|aprova[çc][ãa]o do cliente|libera[çc][ãa]o|permiss[ãa]o|desligamento programado|janela de manuten[çc][ãa]o|aguardando (o )?cliente|aguarda (o )?cliente|cliente (n[ãa]o )?autoriz\w*|aval do cliente|concession[áa]ria)\b/i,
    "Acesso": /\b(sem acesso|acesso negado|chave|cadeado|port[ãa]o trancado|vigil[âa]ncia n[ãa]o|impedido|bloqueado)\b/i,
  };
  const FALHA_KW = [
    {rx:/comunica|mikrotik|switch|roteador|offline|sinal|modem|fibra|scada|supervis/i, tipo:"Conectividade/Comunicação", causa:"Perda de sinal em redes de comunicação"},
    {rx:/religa|disjuntor geral|trip|prote[çc][ãa]o|rel[ée]|27|59|86|51/i, tipo:"Desligamento", causa:"Queda de energia"},
    {rx:/inversor.*deslig|desligamento.*inversor|disjuntor do inversor/i, tipo:"Desligamento Inversor", causa:"Queda de energia"},
    {rx:/ventila|cooler|ventilador/i, tipo:"Ventilação", causa:"Quebra de peças"},
  ];
  const PST=["Aberta","Solicitada","Em andamento","Resolvida","Cancelada"];

  const esc = s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const norm = s=>String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
  const fmtDT = d=>d?new Date(d).toLocaleString("pt-BR",{timeZone:"America/Sao_Paulo",day:"2-digit",month:"2-digit",year:"2-digit",hour:"2-digit",minute:"2-digit"}):"—";
  const fmtD = d=>d?new Date(d).toLocaleDateString("pt-BR",{timeZone:"America/Sao_Paulo"}):"—";
  const fmtDur = s=>{s=Number(s)||0; if(s<60) return s+" s"; const m=Math.round(s/60); if(m<60) return m+" min"; const h=Math.floor(m/60); return h+" h "+(m%60? (m%60)+" min":"");};
  const days = d=>d?Math.max(0,Math.floor((Date.now()-new Date(d))/864e5)):null;
  const truthy = v=>v===true||v==="True"||v==="true";
  const num = v=>{const n=parseFloat(v); return isNaN(n)?0:n;};
  const clean = v=>(v==null||v==="None"||v==="nan"||v==="NaN")?"":String(v).trim();

  /* ── a OS a partir das linhas da fila (o buildOS original) ── */
  function montarOS(linhas, usinaDe){
    const map={};
    for(const r of linhas){
      const id=r.id_work_order; if(!id) continue;
      let o=map[id];
      if(!o){
        const g=clean(r.items_log_groups_1_description); const u=(usinaDe&&usinaDe(g))||{nome:g||"?",cluster:clean(r.items_log_groups_2_description)||"?",cliente:"",g};
        o=map[id]={ id, folio:clean(r.wo_folio), usinaG:g, usina:u.nome, cluster:u.cluster, cliente:u.cliente,
          usina_id:u.usina_id||null, responsavel:u.responsavel||"", gestor:u.gestor||"",
          tec:clean(r.personnel_description).replace(/\s+/g," "), criadoPor:clean(r.requested_by||r.created_by),
          criado:clean(r.creation_date), note:clean(r.note), tasks:[], anexos:0, subs:[], recursos:[],
          revisao:clean(r.review_date) };
      }
      const t={ id:r.id, desc:clean(r.tasks_description), tnote:clean(r.task_note), ativo:clean(r.items_log_description||r.items_description).replace(/\s{2,}/g," "),
        code:clean(r.code), path:clean(r.items_log_parent_description),
        tipoMain:clean(r.tasks_types_main_description), tipo:clean(r.tasks_types_description), tipo2:clean(r.tasks_types_2_description),
        prio:clean(r.priorities_description), done:truthy(r.done), ini:clean(r.initial_date), fim:clean(r.final_date), prog:clean(r.date_maintenance),
        dur:num(r.duration), real:num(r.real_duration), failure:truthy(r.failure_asset),
        fTipo:clean(r.types_description), fCausa:clean(r.causes_description), fMet:clean(r.detection_method_description), fSev:clean(r.severiry_description),
        anexosT:num(r.total_attachments_task), anexosWO:num(r.total_attachments),
        formT:num(r.form_items_total), formD:num(r.form_items_done), parada:num(r.calendar_stop_assets_sec), trigger:clean(r.trigger_description) };
      o.tasks.push(t);
      o.anexos=Math.max(o.anexos, t.anexosWO);
      if(!o.note && clean(r.note)) o.note=clean(r.note);
      if(!o.revisao && clean(r.review_date)) o.revisao=clean(r.review_date);
    }
    return Object.values(map).map(o=>{
      const tk=o.tasks;
      o.anexos = Math.max(o.anexos, tk.reduce((a,t)=>a+t.anexosT,0));
      o.tipo = tk[0].tipoMain||tk[0].tipo||"—";
      o.desc = tk[0].desc + (tk.length>1?` (+${tk.length-1} tarefas)`:"");
      o.fim = tk.map(t=>t.fim).filter(Boolean).sort().pop()||o.criado;
      o.idade = days(o.fim);
      o.failure = tk.some(t=>t.failure) || /corretiva|religamento/i.test(o.tipo);
      o.text = [o.note, ...tk.map(t=>t.tnote+" "+t.desc)].join(" \n ");
      return o;
    });
  }

  /* ── as subtarefas (o fmtSubVal e o item de subtarefa do loadDetails original) ── */
  function fmtSubVal(s){
    const v=clean(s.value), t=+s.id_task_form_item_type;
    if(v==="") return "";
    if(t===2) return /^(true|1|sim)$/i.test(v)?"Sim":/^(false|0|n[ãa]o)$/i.test(v)?"Não":v;
    if(t===4) return ({"1":"Aprovado","2":"Alerta","3":"Falha"})[v]||v;
    if(t===9){ try{ const j=JSON.parse(v); const r=j.validation&&j.validation.result; return r?("Foto "+(r==="APROBADO"?"aprovada":"reprovada")+(j.validation.missing_items&&j.validation.missing_items.length?" (faltou: "+j.validation.missing_items.join(", ")+")":"")):"Foto registrada"; }catch(e){ return "Foto registrada"; } }
    if(t===6) return "Localização registrada";
    const u=clean(s.unit_description||s.units_code); return u? v+" "+u : v;
  }
  function itemSub(r){
    return {task:r.id_work_order_task, ord:+r.order_number||0, desc:clean(r.description), val:fmtSubVal(r), raw:clean(r.value), tipo:+r.id_task_form_item_type,
      req:truthy(r.is_required), done:truthy(r.done), anexReq:truthy(r.attachments_required), anex:num(r.num_attachments), grupo:clean(r.task_form_item_group_description||r.group)};
  }
  function itemRecurso(r){ return {task:r.id_work_orders_tasks, desc:clean(r.description), tipo:clean(r.type_description), qtd:clean(r.qty)}; }
  /* as subtarefas e os recursos lidos de uma OS entram nela (o fim do loadDetails original) */
  function comDetalhe(o, det){
    o.subs=(det&&det.subtarefas||[]).map(itemSub).sort((a,b)=>a.task-b.task||a.ord-b.ord);
    o.recursos=(det&&det.recursos||[]).map(itemRecurso);
    o.detalhe=det? "ok" : "falta";
    return o;
  }
  function subsOf(o){ return o.subs||[]; }
  const SUB_RELATO=/descrev|atividade realizada|relato|observa|o que foi feito|servi[çc]o executado|a[çc][ãa]o|diagn[óo]stico|sintoma/i;
  const SUB_PEND=/pend[êe]ncia/i;
  const NEGATIVO=/^(n[ãa]o|nenhum[a]?|sem pend[êe]ncias?|n\/a|na|-)\b\.?\s*$/i;

  /* ── a avaliação ── */
  let FALHA_IDX={};
  function tokens(s){ return norm(s).replace(/\[.*?\]/g," ").split(/[^a-z0-9]+/).filter(w=>w.length>3 && !/^(thopen|verificacao|para|com|usina|realizar|realizado|religamento|from|cabine)$/.test(w)); }
  function buildFalhaIndex(lista){
    FALHA_IDX={};
    for(const o of lista) for(const t of o.tasks){ if(!(t.fTipo&&t.fCausa)) continue;
      for(const w of new Set(tokens(t.desc+" "+t.tnote))){ const k=FALHA_IDX[w]||(FALHA_IDX[w]={}); const key=t.fTipo+"|"+t.fCausa+"|"+(t.fMet||""); k[key]=(k[key]||0)+1; } }
  }
  /* o índice já contado pelo servidor sobre a fila inteira (22/12/2026, a Aprovação abre uma OS por vez) */
  function usarFalhaIndex(idx){ FALHA_IDX = idx || {}; }
  function sugerirFalha(t){
    const score={};
    for(const w of new Set(tokens(t.desc+" "+t.tnote))) for(const [k,n] of Object.entries(FALHA_IDX[w]||{})) score[k]=(score[k]||0)+n;
    const best=Object.entries(score).sort((a,b)=>b[1]-a[1])[0];
    if(best){ const [tipo,causa,met]=best[0].split("|"); return {tipo,causa,met:met||"Monitoramento de Condição Online (MCO)",fonte:"OS semelhantes do seu cluster"}; }
    const txt=t.desc+" "+t.tnote;
    for(const f of FALHA_KW) if(f.rx.test(txt)) return {tipo:f.tipo,causa:f.causa,met:"Monitoramento de Condição Online (MCO)",fonte:"palavras-chave"};
    return null;
  }
  function parseKV(tnote){
    const o={}; String(tnote||"").split("|").forEach(p=>{ const i=p.indexOf(":"); if(i>0) o[norm(p.slice(0,i)).trim()]=p.slice(i+1).trim(); }); return o;
  }
  function parseRonda(tnote){
    if(!/^Ronda/i.test(tnote||"")) return null;
    const q=(tnote.match(/qualidade\s*(\d+)%/i)||[])[1];
    const after=tnote.split("—").slice(1).join("—");
    const items=after.split(";").map(s=>{const i=s.lastIndexOf(":"); return i>0?{k:s.slice(0,i).trim(),v:s.slice(i+1).trim()}:null;}).filter(Boolean);
    const anom=items.filter(it=>/^(n[ãa]o|obstru[íi]da|desligad[oa]|nok|ruim|danificad[oa]|suj[oa]|quebrad[oa]|alta|irregular)$/i.test(it.v) || (/sujidade|vegeta/i.test(it.k) && +it.v>=3));
    return {qual:q?+q:null, items, anom};
  }
  function detectPend(o){
    const out=[]; const seen=new Set();
    const txt=(o.note||"").split("\n").filter(l=>!/^\s*-\s*\[|Subtarefas:|sugerid[oa]:|OS pai:|^\s*$/i.test(l)).join("\n");
    const sentences=txt.split(/(?<=[.!?\n])\s+/).filter(s=>!/^\s*(caso|se|recomend\w*)\b/i.test(s.replace(/^\[[^\]]*\]\s*[^:]+:\s*/,"")));
    for(const [tipo,rx] of Object.entries(PEND_RX)){
      for(const s of sentences){ if(rx.test(s) && !/normaliz|sem prote|n[ãa]o foi preciso/i.test(s)){ const d=s.replace(/^\[[^\]]*\]\s*[^:]+:\s*/,"").trim().slice(0,220); const key=d; if(d.length>8&&!seen.has(key)){ seen.add(key); out.push({tipo,descricao:d,fonte:"texto da OS",destino:sugDestino(d)}); } } }
    }
    for(const sb of subsOf(o)){
      if(!sb.val||NEGATIVO.test(sb.val)) continue;
      let tipo=null;
      if(SUB_PEND.test(sb.desc)) tipo = (Object.entries(PEND_RX).find(([k,rx])=>rx.test(sb.val))||["Outro"])[0];
      else for(const [tp,rx] of Object.entries(PEND_RX)) if(sb.tipo===1 && rx.test(sb.val) && !/n[ãa]o foi preciso|realizad[oa] com sucesso/i.test(sb.val)){ tipo=tp; break; }
      if(tipo){ const key=sb.val; if(!seen.has(key)){ seen.add(key); out.push({tipo, descricao:sb.val.slice(0,220), fonte:"subtarefa: "+sb.desc, destino:sugDestino(sb.val)}); } }
    }
    for(const t of o.tasks){ const r=parseRonda(t.tnote); if(r) for(const a of r.anom){
        const hseq=/luva|epi|extintor|sinaliza|primeiros/i.test(a.k);
        out.push({tipo:hseq?"Segurança (HSEQ)":"Outro", descricao:`Ronda: ${a.k} = ${a.v}`, fonte:"ronda", destino:hseq?"HSEQ":"Cliente"}); } }
    return out;
  }
  function avaliar(o, pend){
    const C={}; const tk=o.tasks;
    const minF = MIN_FOTOS[o.tipo] ?? 1;
    C.fotos = o.anexos>=minF ? {st:"ok",pts:1,msg:`${o.anexos} anexo(s) (mínimo ${minF})`}
            : o.anexos>0 ? {st:"pa",pts:.5,msg:`${o.anexos} de ${minF} anexos mínimos`, sug:`Solicitar ao técnico ${minF-o.anexos} foto(s) adicional(is): ${/corret|religa/i.test(o.tipo)?"antes/depois da intervenção e placa/tela do equipamento":"visão geral do ativo, detalhes inspecionados e conclusão"}.`}
            : {st:"no",pts:0,msg:"Nenhum anexo", sug:`Solicitar registro fotográfico (mínimo ${minF}) — ${/corret|religa/i.test(o.tipo)?"antes/depois, proteção atuada no relé e normalização":"evidências da execução"}.`};
    const ronda = tk.map(t=>parseRonda(t.tnote)).find(Boolean);
    const relatoTxt = (o.note||"").replace(/\[[^\]]*\]\s*[^:]{0,60}:\s*/g,"").replace(/Normaliza[çc][ãa]o registrada pelo COS:.*$/gim,"").trim();
    const subs = subsOf(o);
    const subRel = subs.filter(x=>x.tipo===1 && SUB_RELATO.test(x.desc) && x.val && x.val.length>3).map(x=>x.val).join(" ");
    const relLen = relatoTxt.length + subRel.length + (ronda? 200:0);
    const sugRel = sugerirRelato(o, ronda);
    C.relato = relLen>=60 ? {st:"ok",pts:1,msg: ronda?"Ronda com checklist preenchido":"Relato com "+(relatoTxt.length+subRel.length)+" caracteres"+(subRel?" (inclui subtarefas)":"")}
             : relLen>=20 ? {st:"pa",pts:.5,msg:"Relato curto ("+(relatoTxt.length+subRel.length)+" caracteres)", sug:sugRel}
             : {st:"no",pts:0,msg: o.note?"Relato só com registro automático do COS":"Sem relato de execução", sug:sugRel};
    if(o.failure){
      const miss=[]; let sugF=null;
      for(const t of tk){ if(!t.fTipo) miss.push("tipo de falha"); if(!t.fCausa) miss.push("causa"); if(!t.fMet) miss.push("método de detecção");
        if(miss.length && !sugF) sugF=sugerirFalha(t); }
      const m=[...new Set(miss)];
      let coer=null;
      const t0=tk[0];
      if(t0.fCausa && /comunica|mikrotik|sinal|switch/i.test(o.text) && /queda de energia/i.test(t0.fCausa) && !/energia|disjuntor|deslig/i.test(o.note)) coer="Causa 'Queda de energia' parece divergir do relato (problema de comunicação).";
      C.falha = !m.length ? (coer?{st:"pa",pts:.6,msg:"Campos preenchidos, mas há possível incoerência", sug:coer+" Conferir e, se for o caso, ajustar para 'Perda de sinal em redes de comunicação'."}:{st:"ok",pts:1,msg:`${t0.fTipo} · ${t0.fCausa}`})
        : {st:m.length>=3?"no":"pa",pts:1-m.length/3,msg:"Faltando: "+m.join(", "), sug: sugF?`Tipo: <b>${esc(sugF.tipo)}</b> · Causa: <b>${esc(sugF.causa)}</b> · Detecção: <b>${esc(sugF.met)}</b> <span class="muted">(base: ${sugF.fonte})</span>`:"Preencher tipo, causa e método de detecção conforme o relato."};
    } else C.falha={st:"na",msg:"Não se aplica (OS sem falha)"};
    const tProbs=[]; let sugT=null;
    for(const t of tk){ const span = t.ini&&t.fim ? (new Date(t.fim)-new Date(t.ini))/1000 : null;
      if(t.real<120){ tProbs.push(`tempo real ${fmtDur(t.real)}`); if(span&&span>120) sugT=`Ajustar duração real para ~${fmtDur(span)} (intervalo início→fim registrado: ${fmtDT(t.ini)} → ${fmtDT(t.fim)}), ou confirmar com o técnico.`; }
      else if(t.dur>0 && t.real>t.dur*6 && t.real>3*3600) tProbs.push(`real ${fmtDur(t.real)} vs previsto ${fmtDur(t.dur)}`); }
    C.tempo = !tProbs.length ? {st:"ok",pts:1,msg:"Real "+fmtDur(tk.reduce((a,t)=>a+t.real,0))}
            : {st:"pa",pts:.4,msg:"Suspeito: "+tProbs.slice(0,2).join("; "), sug: sugT||"Confirmar com o técnico o tempo efetivo em campo (incluindo deslocamento interno) e corrigir o apontamento."};
    const fT=tk.reduce((a,t)=>a+t.formT,0), fD=tk.reduce((a,t)=>a+t.formD,0);
    const subProb = subs.map(x=>{ const p=[];
        if((x.req||x.tipo===1) && !x.val) p.push("sem resposta");
        else if(x.tipo===1 && x.val && x.val.length<6 && !NEGATIVO.test(x.val) && !/^sim\.?$/i.test(x.val)) p.push("resposta vaga");
        if(x.anexReq && !x.anex) p.push("sem foto obrigatória");
        if(x.tipo===4 && /Falha|Alerta/.test(x.val)) p.push("verificação com "+x.val.toLowerCase());
        return p.length?{x,p}:null; }).filter(Boolean);
    C.check = subs.length ? (!subProb.length?{st:"ok",pts:1,msg:`${subs.length} subtarefa(s) respondida(s)`}
              :{st:subProb.length>=subs.length/2?"no":"pa",pts:Math.max(0,1-subProb.length/subs.length),msg:`${subProb.length} de ${subs.length} subtarefa(s) com problema`,
                sug:"Ajustar no Fracttal: "+subProb.map(({x,p})=>`“${x.desc}” (${p.join(", ")})`).join("; ")+"."})
            : fT>0 ? (fD>=fT?{st:"ok",pts:1,msg:`${fD}/${fT} subtarefas`}:{st:fD>0?"pa":"no",pts:fD/fT,msg:`${fD}/${fT} subtarefas concluídas`, sug:`Devolver para concluir ${fT-fD} subtarefa(s) pendente(s) do formulário.`})
            : ronda ? (ronda.qual!=null&&ronda.qual<90?{st:"pa",pts:ronda.qual/100,msg:`Ronda com qualidade ${ronda.qual}%`, sug:"Itens da ronda sem resposta/anômalos: "+(ronda.anom.map(a=>a.k+" = "+a.v).join("; ")||"verificar")}:{st:"ok",pts:1,msg:`Ronda ${ronda.qual??"—"}% · ${ronda.items.length} itens`})
            : {st:"na",msg:"Tarefa sem formulário"};
    o.pendDet = detectPend(o);
    const reg = (pend||[]).filter(p=>String(p.os)===String(o.folio));
    o.pendReg = reg;
    const pendRel = o.pendDet.filter(p=>!(p.fonte==="ronda"&&p.tipo==="Outro"));
    C.pend = !pendRel.length ? {st:"na",msg:"Nenhum indício de pendência (cliente ou setor Grid)"}
           : reg.length ? {st:"ok",pts:1,msg:`${reg.length} pendência(s) registrada(s)`}
           : {st:"no",pts:0,msg:`${pendRel.length} possível(is) pendência(s) sem registro`, sug:"Registrar a pendência (botões abaixo) para acompanhar até a resolução."};
    let pts=0, max=0;
    for(const c of CRITERIOS){ const r=C[c.k]; if(r.st==="na") continue; max+=c.peso; pts+=c.peso*(r.pts||0); }
    o.crit=C; o.score = max? Math.round(pts/max*100) : 100;
    o.classe = o.score>=85?"A":o.score>=65?"B":"C";
    o.alertas = CRITERIOS.filter(c=>["no","pa"].includes(C[c.k].st)).map(c=>c.nome);
    o.ronda = ronda;
    return o;
  }
  function ativoNome(t){ return clean(t.ativo).replace(/\{[^}]*\}/g,"").replace(/\s{2,}/g," ").trim()
     .replace(/\s+(Rodovia|Estrada|Fazenda|Rua|Av\.?|Avenida|S[íi]tio|Zona|Via|Estr\.|[A-Z0-9]{4}\+[A-Z0-9]{2,3})\b.*$/i,"")
     .replace(/\s+[A-ZÀ-Ú][\wÀ-ú]+?(\s[\wÀ-ú]+?){0,3}\s+(S[ãa]o Paulo|Mato Grosso do Sul|Paran[áa]|Minas Gerais)\s+Brasil\s*$/,"").trim(); }
  function frase(x){ x=clean(x).replace(/\s+/g," ").trim(); if(!x) return ""; x=x.charAt(0).toUpperCase()+x.slice(1); return /[.!?]$/.test(x)?x:x+"."; }
  function sugerirRelato(o, ronda){
    const t=o.tasks[0]; const kv=parseKV(t.tnote); const subs=subsOf(o);
    const sub = rx => (subs.find(x=>rx.test(x.desc)&&x.val&&!NEGATIVO.test(x.val))||{}).val||"";
    const subNeg = rx => subs.some(x=>rx.test(x.desc)&&x.val&&NEGATIVO.test(x.val));
    const notaLimpa = (o.note||"").split("\n").map(l=>l.replace(/^\[[^\]]*\]\s*(-\s*\[\[.*?\]\]\s*-\s*[^-]*-\s*)?/,"").replace(/^[^:]{2,40}:\s*/,"").replace(/^\[|\]$/g,"").trim())
                      .filter(l=>l && !/^Normaliza[çc][ãa]o registrada pelo COS/i.test(l));
    const cos = (o.note.match(/Como foi normalizado:\s*([^·\n]+)/i)||[])[1];
    const volta = (o.note.match(/volta\s+(\d{2}\/\d{2}\/\d{4}\s+\d{2}:\d{2})/i)||[])[1];
    const prot = kv["protecao"] || (o.note.match(/Prote[çc][ãa]o:\s*([^·\n]+)/i)||[])[1];
    const parada = (o.note.match(/Parada do ativo:\s*(sim|n[ãa]o)/i)||[])[1];
    const anexTxt = o.anexos? `Registro fotográfico anexado (${o.anexos} arquivo${o.anexos>1?"s":""}).` : "";
    const pend = sub(SUB_PEND);
    const pendTxt = pend? `Pendência: ${frase(pend)}` : subNeg(SUB_PEND)? "Sem pendências." : "";
    const periodo = t.ini&&t.fim ? ((new Date(t.fim)-new Date(t.ini))>5*60e3 ? `Atividade executada de ${fmtDT(t.ini)} a ${fmtDT(t.fim)}.` : `Atividade registrada em ${fmtDT(t.fim)}.`) : "";
    const ativo = kv["ativo"] || ativoNome(t) || t.code;
    if(ronda){
      const an = ronda.anom.length? "Pontos de atenção: "+ronda.anom.map(a=>`${a.k.toLowerCase()} (${a.v.toLowerCase()})`).join("; ")+"." : "Nenhuma anomalia identificada nos itens verificados.";
      return [`Ronda realizada na UFV ${o.usina} em ${fmtD(t.ini)}, com ${ronda.items.length} itens verificados e qualidade de ${ronda.qual??"—"}%.`, an, notaLimpa.map(frase).join(" "), anexTxt].filter(Boolean).join(" ");
    }
    if(/corret|religa/i.test(o.tipo)){
      const falha = kv["falha"] || sub(/sintoma|equipamento e/i) || t.desc.replace(/^\[[^\]]*\]\s*-?\s*/,"");
      const diag = sub(/diagn[óo]stico/i);
      const acao = sub(/descrev|atividade realizada|a[çc][ãa]o|servi[çc]o/i) || (cos&&cos.trim()) || kv["acao"] || "";
      const normz = sub(/normalizad/i);
      const sint = sub(/sintoma/i);
      const normTxt = !normz? "" : /^sim/i.test(normz)? "Ativo normalizado." : /^parc/i.test(normz)? "Normalização parcial do ativo." : /^n[ãa]o/i.test(normz)? "Ativo não normalizado." : `Normalização: ${frase(normz)}`;
      const obs = notaLimpa.map(frase).filter(x=>x && !(acao||"").includes(x.replace(/\.$/,""))).join(" ");
      return [
        `Atendimento à falha no ativo ${ativo} (${t.code}) da UFV ${o.usina}: ${frase(falha)}`,
        sint && sint!==falha? `Sintoma encontrado: ${frase(sint)}`:"",
        diag? `Diagnóstico em campo: ${frase(diag.toLowerCase())}`:"",
        prot && !/sem prote/i.test(prot)? `Proteção atuada: ${frase(prot)}` : "",
        acao? `Ação executada: ${frase(acao)}` : "",
        t.fCausa? `Causa: ${frase(t.fCausa)}` : "",
        normTxt || (volta? `Operação normalizada em ${volta}.` : ""),
        obs? `Observações: ${obs}` : "",
        parada? `Parada do ativo: ${parada.toLowerCase()}.` : "",
        periodo, anexTxt, pendTxt
      ].filter(Boolean).join(" ");
    }
    const respostas = subs.filter(x=>x.val && !SUB_PEND.test(x.desc)).map(x=>`${x.desc.replace(/\s*\(anexo obrigat[óo]rio\)/i,"")}: ${x.val.replace(/\.$/,"")}`);
    const desc = sub(/descrev|atividade realizada/i);
    if(/preventiva/i.test(o.tipo)) return [`Executada a manutenção preventiva “${t.desc}” no ativo ${ativo} (${t.code}), UFV ${o.usina}.`, desc?frase(desc):"", respostas.length?`Itens verificados — ${respostas.join("; ")}.`:"", notaLimpa.map(frase).join(" "), periodo, anexTxt, pendTxt].filter(Boolean).join(" ");
    return [`Executada a atividade “${t.desc.replace(/^\[[^\]]*\]\s*/,"")}” no ativo ${ativo} (${t.code}), UFV ${o.usina}.`, desc?frase(desc):"", respostas.filter(r=>!/descrev|atividade realizada/i.test(r)).length?`Registros: ${respostas.filter(r=>!/descrev|atividade realizada/i.test(r)).join("; ")}.`:"", notaLimpa.map(frase).join(" "), periodo, anexTxt, pendTxt].filter(Boolean).join(" ");
  }

  /* ── as mensagens (msgTecnico, mailPend e copyPend originais, devolvendo o texto) ── */
  function msgTecnico(o, comentario){
    const falt=CRITERIOS.map(c=>[c,o.crit[c.k]]).filter(([c,r])=>r.st==="no"||r.st==="pa");
    return `Olá, ${o.tec.split(" ")[0]}! Na verificação da OS ${o.folio} (${o.usina} – ${o.tipo}) ficaram os seguintes ajustes antes da finalização:\n\n`+
      (falt.length? falt.map(([c,r],i)=>`${i+1}. ${c.nome}: ${r.msg}.${r.sug?"\n   → "+String(r.sug).replace(/<[^>]+>/g,""):""}`).join("\n") : "Nenhum ajuste obrigatório — OS em ordem.")+
      ( (comentario||"").trim()? `\n\nObservação do supervisor: ${comentario.trim()}`:"")+
      `\n\nPor favor, ajuste no Fracttal e me avise. Obrigado!`;
  }
  function abertas(p){ return !["Resolvida","Cancelada"].includes(p.status); }
  function copyPend(l){
    const h=["Tipo","Responsável","Cliente","Cluster","Usina","OS","Descrição","Material/item","Qtd","Prioridade","Status","Aberta em","Dias","Solicitado em","Previsão","Contato","Obs"];
    return [h.join("\t"),...l.map(p=>[p.tipo,respLabel(p),p.cliente,p.cluster,p.usina,p.os,p.descricao,p.item,p.qtd,p.prioridade,p.status,fmtD(p.criadoEm),days(p.criadoEm),p.solicitado,p.previsao,p.contato,p.obs].map(x=>String(x??"").replace(/[\t\n]/g," ")).join("\t"))].join("\n");
  }
  function mailPend(lista, assinatura){
    const l=lista.filter(abertas); if(!l.length) return "";
    const linha=p=>`  - [${p.tipo}] ${p.descricao}${p.item?` — ${p.item}`:""}${p.qtd?` (${p.qtd})`:""}${p.os?` · OS ${p.os}`:""}${p.contato?` · ${p.contato}`:""} · em aberto há ${days(p.criadoEm)} dias${p.prioridade==="Alta"?" · PRIORIDADE ALTA":""}`;
    const porUsina=ps=>{ const byU={}; ps.forEach(p=>{ (byU[p.usina]=byU[p.usina]||[]).push(p); }); return Object.entries(byU).map(([u,pp])=>`■ ${u} (${pp[0].cluster})\n`+pp.map(linha).join("\n")).join("\n\n"); };
    const hoje=new Date().toLocaleDateString("pt-BR",{timeZone:"America/Sao_Paulo"}); const ass=`\n\nAtenciosamente,\n${assinatura||"Supervisão de O&M"}\nGrid Co.`;
    const clusters=ps=>[...new Set(ps.map(p=>p.cluster).filter(Boolean))].sort().join(", ")||"O&M";
    const blocos=[];
    const byC={}; l.filter(isCliente).forEach(p=>{ (byC[p.cliente||"Cliente"]=byC[p.cliente||"Cliente"]||[]).push(p); });
    Object.entries(byC).forEach(([cli,ps])=>blocos.push(`PARA: ${cli} (cliente)\nAssunto: Pendências de O&M que dependem de ${cli} – ${hoje}\n\nPrezados,\n\nSegue a relação de itens que dependem de ação de vocês para concluirmos as atividades de O&M nas usinas abaixo:\n\n${porUsina(ps)}\n\nPedimos, por gentileza, o retorno com previsão de atendimento.${ass}`));
    const byS={}; l.filter(p=>!isCliente(p)).forEach(p=>{ const d=destinoDe(p); (byS[d]=byS[d]||[]).push(p); });
    Object.entries(byS).forEach(([st,ps])=>blocos.push(`PARA: setor ${st} (Grid)\nAssunto: Pendências de O&M – ${clusters(ps)} – ${hoje}\n\nOlá, time ${st}!\n\nTemos as pendências abaixo aguardando apoio de vocês para concluir atividades de O&M:\n\n${porUsina(ps)}\n\nConseguem me retornar com a previsão de atendimento? Obrigado!${ass}`));
    return blocos.join("\n\n────────────\n\n");
  }

  /* ── o que vai para a IA (o `dados` do runAI original; o prompt fixo mora no servidor, que tira os nomes) ── */
  function dadosIA(o){
    const subs=subsOf(o);
    return { os:o.folio, usina:o.usina, cluster:o.cluster, cliente:o.cliente, tipo_os:o.tipo, tecnico_responsavel:o.tec, aberta_por:o.criadoPor, criada_em:fmtDT(o.criado),
      anexos_total:o.anexos, historico_e_observacoes_da_os:o.note||"(vazio)",
      tarefas:o.tasks.map(t=>({
        descricao:t.desc, instrucao_planejada:t.tnote, ativo:ativoNome(t), codigo_ativo:t.code, localizacao:t.path, tipo:[t.tipoMain,t.tipo,t.tipo2].filter(Boolean).join(" > "), prioridade:t.prio,
        inicio:fmtDT(t.ini), fim:fmtDT(t.fim), duracao_real:fmtDur(t.real), duracao_prevista:fmtDur(t.dur), parada_do_ativo:t.parada?fmtDur(t.parada):null,
        falha:t.failure?{tipo:t.fTipo||null,causa:t.fCausa||null,metodo_deteccao:t.fMet||null,severidade:t.fSev||null}:null,
        subtarefas_respondidas: subs.filter(x=>String(x.task)===String(t.id)).map(x=>({pergunta:x.desc, resposta:x.val||"(sem resposta)", obrigatoria:x.req, fotos:x.anex}))
      })),
      recursos_utilizados:(o.recursos||[]).map(r=>`${r.desc} (${r.tipo}${r.qtd?", "+r.qtd:""})`),
      avaliacao_automatica: Object.fromEntries(CRITERIOS.map(c=>[c.nome,o.crit[c.k].msg])) };
  }
  function semLacunas(x){ return typeof x==="string" ? x.replace(/\s*\[[^\]]*(a definir|preencher|completar|inserir|informar)[^\]]*\]\s*/gi," ").replace(/_{2,}/g,"").replace(/\s{2,}/g," ").trim() : x; }

  const API = { MIN_FOTOS, CRITERIOS, SETORES_GRID, PEND_RX, PST, montarOS, comDetalhe, fmtSubVal, buildFalhaIndex, usarFalhaIndex, sugerirFalha,
    parseKV, parseRonda, detectPend, avaliar, ativoNome, frase, sugerirRelato, msgTecnico, abertas, copyPend, mailPend,
    dadosIA, semLacunas, sugDestino, destinoDe, isCliente, respLabel, esc, norm, fmtDT, fmtD, fmtDur, days, clean, truthy };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  else raiz.VerificacaoOS = API;
})(typeof window !== "undefined" ? window : this);
