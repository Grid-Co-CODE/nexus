/* As curvas, os trackers, a estação e os pedidos do Tempo real no Nexus Pocket (static/pocket/tempo-contas.js) contra respostas de
   mentira, uma por fonte. Quem roda é o test_pocket_tempo_27_12.py: node pocket_curvas_node.js <tempo-contas.js> */
"use strict";
var assert = require("assert"), m = require(process.argv[2]);
/* as strings de um inversor como a curva as recebe */
function detalhe(strings, noite) { return m.agoraDasStrings(m.normalizarInversor({id: 1, nome: "x", ultima_leitura: "2026-12-27 10:40", strings: strings}, false), noite); }
/* o inversor da resposta: {parado, caiu} */
function doInversor(b, noite) { var d = m.agoraDasStrings(m.normalizarInversor(b, noite), noite); return {parado: d.parado, caiu: d.caiu}; }
function hh(q){return m.hora(q);}
function sol(q){return Math.max(0,Math.sin((q-340)/(1110-340)*Math.PI));}
// 1. API PV: de 9 em 9 min, desde 00:00; ST 03 morta (ativa false), ST 05 com o canal sem leitura (32,77)
function spv(ate,passo){var inv=[],k,s,q; for(k=1;k<=2;k++){var c={},st=[]; for(s=1;s<=12;s++){var x=[],y=[]; for(q=0;q<=ate;q+=passo){x.push(hh(q)); y.push(s===3?0:s===5?32.77:+(9.2*sol(q)).toFixed(2));} c["ST "+("0"+s).slice(-2)]={x:x,y:y}; st.push({nome:"ST "+("0"+s).slice(-2),ativa:s!==3,energia:1,pct:s===3?null:100,sub:false});}
 inv.push({id:9000+k,nome:"Inversor 1."+k,strings:st,curva:c,pac:{x:c["ST 01"].x,y:c["ST 01"].y.map(function(v){return +(v*10).toFixed(2);})}});} return {idusina:1,data:"27/12/2026",inversores:inv,unidade:"corrente"};}
var c=m.curvaDoInversor(spv(642,9),{id:"9001",nome:"Inversor 1.1"},{});
assert.equal(c.un,"A"); assert.equal(c.strings.length,12); assert.equal(c.strings[0].n,"1"); assert.equal(c.strings[2].ativa,false);
assert.equal(c.x[0],340); assert.equal(c.x[c.x.length-1],639);
assert.ok(c.strings[4].y.every(function(v){return v===null;}),"32,77 vira vazio"); assert.equal(c.strings[4].pico,null);
assert.ok(c.strings[0].y.every(function(v){return v!=null;}),"sem furo falso de 9 em 9");
c.x.forEach(function(q){assert.ok(q>=330&&q<=1125);});
assert.equal(m.curvaDoInversor(spv(642,9),{id:"9001"},{"7":true}).strings.length,11);
assert.equal(m.curvaDoInversor(spv(642,9),{id:"x",nome:"y"},{}),null);
assert.equal(m.curvaDoInversor({inversores:[]},{id:1},{}),null); var um=spv(642,9); um.inversores.pop(); assert.equal(m.curvaDoInversor(um,{id:"9002",nome:"Inversor 1.2"},{}),null,"o único da resposta é de outro inversor");
var se=m.seriesDoInversor(c,[{n:"3",estado:"sem_corrente"},{n:"9",estado:"baixa_perf"}],"3"); assert.equal(se[2].cor,"var(--critico-cheio)"); assert.equal(se[2].larg,3); assert.equal(se[8].cor,"var(--severo-cheio)"); assert.equal(se[0].opaco,.42);
var u=c.x.length-1; assert.ok(Math.abs(m.mediaEm(c,u,"3")-c.strings[0].y[u])<.001,"a média não conta a acesa nem a vazia");
// parou às 09:00
var p=spv(642,9); Object.keys(p.inversores[0].curva).forEach(function(n){var q=p.inversores[0].curva[n]; q.y=q.y.map(function(v,i){return m.minuto(q.x[i])>540?0:v;});});
var cp=m.curvaDoInversor(p,{id:9001},{}); assert.deepStrictEqual(m.marcaDaParada(cp,true,true),{x:550,texto:"Parou 09:10"}); assert.equal(m.marcaDaParada(m.curvaDoInversor(spv(642,9),{id:9001},{}),true,true).x,639); assert.equal(m.marcaDaParada(cp,true,false),null); assert.equal(m.marcaDaParada(cp,false,true),null);
var pot=m.potenciaDoInversor(spv(642,9),{id:9001}); assert.equal(pot.un,"kW"); assert.ok(pot.y[pot.y.length-1]>50);
// a reserva em potência da API PV
var w=spv(1439,9); w.unidade="misto"; w.inversores[1].unidade="potencia"; Object.keys(w.inversores[1].curva).forEach(function(n){w.inversores[1].curva[n].y=w.inversores[1].curva[n].y.map(function(v){return v*900;});});
assert.equal(m.curvaDoInversor(w,{id:9001},{}).un,"A"); var cw=m.curvaDoInversor(w,{id:9002},{}); assert.equal(cw.un,"kW"); assert.ok(m.picoDe(cw)>8&&m.picoDe(cw)<40);
// 2. pg: sem unidade, 5 min, com um furo de 1 h
var pg={plant_id:1,data:"2026-12-27",inversores:[{id:5,nome:"Inversor 1",nome_api:"x",strings:[{nome:"ST 01",ativa:true}],curva:{"ST 01":{x:[],y:[]}}}]};
for(var q=0;q<=1435;q+=5) if(!(q>600&&q<660)){pg.inversores[0].curva["ST 01"].x.push(hh(q));pg.inversores[0].curva["ST 01"].y.push(+(8*sol(q)).toFixed(2));}
var cg=m.curvaDoInversor(pg,{id:5},{}); assert.equal(cg.un,"A"); assert.equal(cg.x[cg.x.length-1],1125); assert.ok(cg.strings[0].y[cg.x.indexOf(630)]===null,"o furo corta a linha"); assert.ok(cg.strings[0].y[cg.x.indexOf(605)]!==null);
// 3. scadaGridco: 1 em 1 min, nome "1"
var sg={plant_id:"x",data:"2026-12-27",unidade:"A",inversores:[{id:"3",nome:"Inversor 1.3",nome_api:"INV 3",strings:[{nome:"1",ativa:true},{nome:"10",ativa:true},{nome:"2",ativa:true}],curva:{"1":{x:[],y:[]},"10":{x:[],y:[]},"2":{x:[],y:[]}}}]};
for(q=0;q<=642;q++)["1","10","2"].forEach(function(n){sg.inversores[0].curva[n].x.push(hh(q));sg.inversores[0].curva[n].y.push(8*sol(q));});
var cs=m.curvaDoInversor(sg,{id:"3"},{}); assert.deepStrictEqual(cs.strings.map(function(s){return s.n;}),["1","2","10"]); assert.ok(cs.x.length<70); assert.equal(cs.x[cs.x.length-1],642);
// 4. SolarEdge: W de 15 em 15
var so={plant_id:1,data:"2026-12-27",unidade:"W",inversores:[{id:"7A",nome:"Inversor 41",strings:[],curva:{"41.1":{x:[],y:[]},"41.10":{x:[],y:[]},"41.2":{x:[],y:[]}}}],lotes_falhos:0};
for(q=300;q<=630;q+=15)["41.1","41.2","41.10"].forEach(function(n){so.inversores[0].curva[n].x.push(hh(q));so.inversores[0].curva[n].y.push(+(14000*sol(q)).toFixed(1));});
var cz=m.curvaDoInversor(so,{id:"7A"},{}); assert.equal(cz.un,"kW"); assert.deepStrictEqual(cz.strings.map(function(s){return s.n;}),["41.1","41.2","41.10"]); assert.ok(m.picoDe(cz)>12&&m.picoDe(cz)<14.1); assert.ok(cz.strings[0].y.every(function(v){return v!=null;}));
// 5. trackers
var H="2026-12-27",O="2026-12-26";
var lista={usina:"U",plant_id:1,total:6,tem_trackers:true,ultima_leitura:"2026-12-27 10:40:00",trackers:[{id:"TRK1",alvo:-12,atual:-11.6,disparidade:.4,status:"normal",sem_comunicacao:false},{id:"TRK2",alvo:-12,atual:0,disparidade:12,status:"parado",sem_comunicacao:false},{id:"TRK3",alvo:-12,atual:0.2,disparidade:12.2,status:"severo",sem_comunicacao:false},{id:"TRK4",alvo:-12,atual:0,disparidade:12,status:"normal",sem_comunicacao:true},{id:"TRK5",alvo:-12,atual:-11,disparidade:1,status:"severo",sem_comunicacao:false},{id:"TRK10",alvo:-12,atual:-12,disparidade:0,status:"leve",sem_comunicacao:false}]};
var T=m.trackersDaUsina(lista,{TRK2:"2026-12-26T15:10"},H,O); assert.deepStrictEqual(T.lista.map(function(t){return t.id;}),["TRK2","TRK3","TRK5","TRK4","TRK10","TRK1"]);
assert.deepStrictEqual(T.lista.map(function(t){return t.nota;}),["Parado desde 15:10 de ontem","12° fora do alvo","Desvio severo hoje","Sem comunicação","Desvio leve hoje",""]);
assert.equal(T.alerta.length,4); assert.equal(T.lida,"2026-12-27 10:40:00"); assert.equal(T.lista[3].at,null);
assert.equal(m.desdeQuando("2026-12-27T05:50",H,O),"05:50"); assert.equal(m.desdeQuando("2026-11-03T08:00",H,O),"08:00 de 03/11"); assert.equal(m.desdeQuando("2025-11-03T08:00",H,O),"08:00 de 03/11/25");
assert.equal(m.trackersDaUsina({tem_trackers:false,total:0,trackers:[]},{},H,O).tem,false);
// de madrugada o supervisório (GreenYellow, Apolo) diz a usina inteira parada, sem amplitude: ninguém é julgado. O dia já começado, a leitura de ontem e a parada com amplitude são
function madru(q,amp){return {trackers:[1,2,3].map(function(k){return {id:"tracker-ncu1-00"+k,atual:-10,alvo:null,amplitude:amp,disparidade:null,status:"parado",sem_comunicacao:false};}),ultima_leitura:q};}
var M=m.trackersDaUsina(madru("2026-12-27 02:33",null),{},H,O); assert.equal(M.cedo,true); assert.equal(M.alerta.length,0); assert.equal(M.parados.length,0); assert.deepStrictEqual(m.abaDosTrackers(M),{texto:"Sem sol agora",tom:""});
[madru("2026-12-27 07:10",null),madru("2026-12-26 18:00",null),madru("2026-12-27 02:33",4.2)].forEach(function(d){assert.deepStrictEqual(m.abaDosTrackers(m.trackersDaUsina(d,{},H,O)),{texto:"3 com alerta",tom:"critico"});});
// um tracker mudo no meio não faz a madrugada virar "usina inteira parada"; ele segue sem comunicação
var Md=madru("2026-12-27 02:33",null); Md.trackers[1].sem_comunicacao=true; Md.trackers[1].status="sem_comunicacao"; M=m.trackersDaUsina(Md,{},H,O); assert.equal(M.cedo,true); assert.equal(M.parados.length,0);
assert.deepStrictEqual(M.alerta.map(function(t){return t.nota;}),["Sem comunicação"]); assert.equal(m.abaDosTrackers(M).texto,"Sem sol agora");
// a usina de trackers muda (ou a SunOp pausada): só o topo da resposta diz, e cada tracker chega "normal" sem ângulo. Sem leitura não é "no alvo"
var Mu=m.trackersDaUsina({sem_comunicacao:true,ultima_leitura:null,trackers:[1,2].map(function(k){return {id:"TRK"+k,atual:null,alvo:null,disparidade:null,status:"normal",sem_comunicacao:false};})},{},H,O);
assert.equal(Mu.bons.length,0); assert.deepStrictEqual(Mu.alerta.map(function(t){return t.nota;}),["Sem comunicação","Sem comunicação"]); assert.deepStrictEqual(m.abaDosTrackers(Mu),{texto:"Sem comunicação",tom:"semcom"});
// por que não leu: a SunOp pausada
assert.equal(m.comPausa("Sem leitura dos trackers agora","domingo"),"Sem leitura dos trackers agora: a SunOp está pausada (domingo)."); assert.equal(m.comPausa("Sem leitura",""),"Sem leitura.");
assert.equal(m.fraseDoErro({status:502,motivo:"SunOp pausada (domingo, só a ronda busca)"},"sunop","A leitura dos inversores"),"A leitura dos inversores não veio: a SunOp está pausada (domingo).");
assert.equal(m.fraseDoErro({status:502,motivo:"SunOp pausada (teto do dia atingido, só a ronda busca)"},"sunop","A curva de 26/12"),"A curva de 26/12 não veio: a SunOp está pausada (teto do dia atingido).");
assert.equal(m.pausaDoErro({status:502,motivo:"a SunOp não respondeu"}),""); assert.equal(m.pausaDoErro(undefined),"");
// a curva: pv sem alvo (frota), e a reserva com data por extenso; pg com Z falso e alvo
function trk(fmt,alvo){var o={plant:1,trackers:[],alvo:null},k,q,ang=function(q){return +(Math.max(-55,Math.min(55,(q-720)*.19))).toFixed(2);};
 for(k=1;k<=5;k++){var x=[],y=[];for(q=0;q<=640;q+=10){x.push(fmt(q));y.push(k===2?3:ang(q)+(k-3)*.3);}o.trackers.push({id:"TRK"+k,x:x,y:y,status:k===2?"parado":"normal",sem_comunicacao:false,disparidade:0});}
 if(alvo){o.alvo={x:o.trackers[0].x,y:o.trackers[0].x.map(function(h){return ang(m.minuto(h));})};} return o;}
[function(q){return "2026-12-27 "+hh(q);},function(q){return "Sun, 27 Dec 2026 "+hh(q)+":00 GMT";}].forEach(function(f){var k=m.curvaDoTracker(trk(f,false),"TRK2"); assert.equal(k.nomeAlvo,"mediana dos demais"); assert.ok(k.temAlvo); assert.equal(k.y[0],3); assert.ok(k.alvo[0]<-50); assert.equal(k.x[k.x.length-1],640); assert.equal(k.estado,"parado");});
var kz=m.curvaDoTracker(trk(function(q){return "2026-12-27T"+hh(q)+":00Z";},true),"TRK1"); assert.equal(kz.nomeAlvo,"alvo"); assert.equal(kz.x[kz.x.length-1],640); assert.ok(kz.y.every(function(v){return v!=null;}));
assert.equal(m.curvaDoTracker(trk(function(q){return hh(q);},false),"TRK99"),null); assert.equal(m.curvaDoTracker({plant:1,trackers:[],alvo:null},"TRK1"),null);
var dois=trk(function(q){return hh(q);},false); dois.trackers=dois.trackers.slice(0,3); var kd=m.curvaDoTracker(dois,"TRK1"); assert.equal(kd.temAlvo,false); assert.ok(kd.alvo.every(function(v){return v===null;}));
// 6. ETM
var an={rows:[{usina:"U · ESTM 1",plant_id:"AAA100",etm_est:"ESTM_1",flags:[{t:"GHI zerado",tipo:"crit",sensor:"GHI",info:"pico 0 W/m²"}],severidade:0,spark:{labels:["05:40","05:50","06:00","06:10"],poa:[0,10,30,null],ghi:[0,0,0,0]},sensores:{poa:{pico:null,status:"sem_leitura"},ghi:{pico:0,status:"zerado"},poari:{pico:null,status:"sem_leitura"}},ultima_leitura:"2026-12-27 06:10",temp_mod:{agora:48.2,pico:61,em:"10:40"}},{usina:"U · ESTM 2",plant_id:"AAA100",etm_est:"ESTM_2",flags:[],severidade:3,spark:{labels:[],poa:[],ghi:[]},ultima_leitura:null,sem_dados:true}]};
var L=m.linhasDaEtm(an,"AAA100","U"); assert.equal(L.length,2); assert.deepStrictEqual(m.sinaisDaEtm(L[0]).aba,"GHI zerado"); assert.equal(m.sinaisDaEtm(L[0]).tom,"critico"); assert.equal(m.sinaisDaEtm(L[1]).aba,"Sem leitura");
var ir=m.irradiancia(L[0].spark); assert.equal(ir.pico.poa,30); assert.equal(ir.pico.poari,null); assert.equal(ir.poa[ir.poa.length-1],null); assert.equal(ir.ultima,370);
assert.deepStrictEqual(m.sensor("GHI",0,"zerado"),["GHI","Zerado com sol","critico"]); assert.deepStrictEqual(m.sensor("POA",1034.6,"ok"),["POA","Pico de 1.035 W/m²",""]); assert.deepStrictEqual(m.sensor("GHI",null,"sem_leitura"),["GHI","Sem leitura",""]);
assert.deepStrictEqual(m.modulo(L[0]),["Módulo","48,2 °C às 10:40",""]); assert.equal(m.modulo({temp_mod:{agora:0}}),null); assert.equal(m.modulo({}),null);
assert.equal(m.irradiancia({labels:[],poa:[],ghi:[]}).x.length,0);
// de tarde a estação chega de 22 em 22 min: o eixo é o das leituras (na grade de 15 a linha saía em escada), e o buraco de mais de 2,5 passos corta
var ta=[330,352,374,396,418,440,462,600,622],tk=m.irradiancia({labels:ta.map(hh),poa:ta.map(function(q){return q;}),ghi:ta.map(function(){return 1;})}); assert.deepStrictEqual(tk.x,[330,352,374,396,418,440,462,531,600,622]);
assert.deepStrictEqual(tk.poa,[330,352,374,396,418,440,462,null,600,622]); assert.equal(tk.ultima,622);
// a curva guardada de outro dia não é a de hoje
assert.equal(m.outroDia({ultima_leitura:"2026-12-26 18:10"},H),"2026-12-26"); assert.equal(m.outroDia({ultima_leitura:H+" 05:41"},H),""); assert.equal(m.outroDia({},H),"");

assert.equal(m.rotaCurva("pv",12,"9","2026-12-26"),"/api/spv/usina/12?full=1&data=26%2F12%2F2026"); assert.equal(m.rotaCurva("owen","77","9","2026-12-26"),"/api/spv/usina/77?full=1&data=26%2F12%2F2026"); assert.equal(m.rotaCurva("owen","SETE",1,"2026-12-26"),null);
assert.equal(m.rotaCurva("pg",5,"9","2026-12-26"),"/api/pg/curva/5?data=2026-12-26"); assert.equal(m.rotaCurva("solaredge",5,"7A 1","2026-12-26"),"/api/solaredge/curva/5?inv=7A%201&data=2026-12-26");
assert.equal(m.chaveCurva("pg",5,"9","2026-12-26"),"curva-pg:5:*:2026-12-26"); assert.equal(m.chaveCurva("sunop","A","INV_1","2026-12-26"),"curva-sunop:A:INV_1:2026-12-26");
// a curva guardada: a de hoje vale 5 min; a de ontem, só se foi lida depois da meia-noite (a de antes parou no meio do dia); nunca mais que um dia
assert.deepStrictEqual([["2026-12-27",480],["2026-12-26",480],["2026-12-26",1],["2026-12-20",1439]].map(function(x){ return m.validadeDoDia(x[0],"2026-12-27",x[1])/60000; }),[5,480,1,1439]);
assert.equal(m.rotaTrackers("semp",5),"/api/pv/trackers/5"); assert.equal(m.rotaTrackers("alveslima",5),null); assert.equal(m.rotaCurvaTrk("pg",5,"2026-12-26"),"/api/pg/trackers/5/chart?ini=2026-12-26&fim=2026-12-26");
assert.equal(m.rotaEtm("pv"),"/api/etm/analise"); assert.equal(m.rotaEtm("semp"),"/api/semp/etm/analise"); assert.equal(m.rotaEtm("solaredge"),null); assert.equal(m.rotaEtmDia("pv",5,"2026-12-26"),null); assert.equal(m.rotaEtmDia("sunop","A","2026-12-26","ESTM_1"),"/api/sunop/etm/chart?plant=A&date=2026-12-26&estacao=ESTM_1");
assert.equal(m.rotaPotencia("owen","77","2026-12-26"),"/api/relatorio/potencia-ativa?fonte=2capi&usina=77&ini=2026-12-26&fim=2026-12-26"); assert.equal(m.rotaPotencia("axis","x","2026-12-26"),null);
assert.equal(m.rotaParou("pv",5,["TRK1","Tracker 2.10"]),"/api/trackers/parado-desde?fonte=pv&plant_id=5&trackers=TRK1%2CTracker%202.10");
assert.equal(m.porqueVazia({motivo_api:"cota_api",motivo:"token_vencido",token_exp:"30/11"},{id:1,nome:"Inversor 1"}).indexOf("A fonte não trouxe a curva por string deste inversor neste dia: a API PV chegou à cota"),0); assert.equal(m.porqueVazia(null,{}),"A fonte não trouxe a curva por string deste inversor neste dia."); ["http_503","erro_rede","resposta_invalida","data_invalida"].forEach(function(k){assert.equal(m.porqueVazia({motivo_api:k,motivo:"sem_token"},{}),"A fonte não trouxe a curva por string deste inversor neste dia: a API PV não respondeu; a leitura reserva está sem acesso, avise o administrador.");});
assert.equal(m.porqueVazia({msg:"Sem dados de inversores para esta usina/data (API PV)."},{}),"A fonte não trouxe a curva por string deste inversor neste dia: a API PV não tem leitura de inversor desta usina neste dia.");
/* a potência que não veio: a exceção do Python é do log */
[["a SunOp não respondeu (ReadTimeout: HTTPSConnectionPool(host='api.exemplo.test', port=443): Read timed out. (read timeout=30))","a SunOp não respondeu"],["o banco da Thopen não respondeu (OperationalError: connection to server at \"10.0.0.1\"\nfailed)","o banco da Thopen não respondeu"],["KeyError: 'P'","a fonte não respondeu"],["a SunOp não traz a medida de potência (P) dos inversores desta usina","a SunOp não traz a medida de potência (P) dos inversores desta usina"]].forEach(function(x){assert.deepStrictEqual(m.porqueSemPotencia({dias:[{situacao:"falhou",motivo:x[0]}]}),{falhou:true,texto:"Sem a potência deste inversor neste dia: "+x[1]+"."});});
assert.deepStrictEqual(m.porqueSemPotencia({dias:[{situacao:"sem_dado",motivo:null}]}),{falhou:false,texto:"Sem a potência deste inversor neste dia."}); assert.deepStrictEqual(m.porqueSemPotencia(null),{falhou:false,texto:"Sem a potência deste inversor neste dia."});

assert.ok(/respondeu sem curva deste inversor/.test(m.porqueVazia({faltando:[{id:7,nome:"Inversor 7",motivo:"sem_curva_na_fonte"}]},{id:"7"}))); assert.equal(m.falhouNaFonte({inversores:[],faltando:[{id:"3",motivo:"erro_fonte"}]},{id:3}),true); assert.equal(m.falhouNaFonte({inversores:[]},{id:3}),false);
var D=detalhe([{id:"Ipv1",corrente:8.2,status:"ativa"},{id:"Ipv03",corrente:0,status:"sem_corrente"},{id:"I_PV7",corrente:0,trancada:true},{id:"41.1",corrente:null,ativa:false}]); assert.deepStrictEqual(D.estados,{"1":"ativa","3":"sem_corrente","41.1":"sem_corrente"}); assert.deepStrictEqual(D.trancadas,{"7":true}); assert.equal(D.correntes["1"],8.2);
assert.equal(m.fraseDoErro({status:502,message:"x"},"pv","A curva de 26/12"),"A curva de 26/12 não veio: a fonte desta usina (API PV) não respondeu agora."); assert.ok(/segue buscando/.test(m.fraseDoErro({demorou:true,status:0},"pg","A curva de 26/12"))); assert.ok(!/segue buscando/.test(m.fraseDoErro({demorou:true,status:0},"sunop","A curva de 26/12"))); assert.equal(m.fraseDoErro({status:0,message:"Sem internet agora."},"pv","A"),"Sem internet agora."); assert.ok(/O seu perfil/.test(m.fraseDoErro({status:403,message:"m"},"pv","A")));

/* a lista do dia */
D=detalhe([{id:"1.1",corrente:9000,unidade:"W",ativa:true},{id:"1.2",corrente:0,unidade:"W",ativa:false}],false); assert.equal(D.correntes["1.1"],9); assert.equal(D.estados["1.2"],"sem_corrente"); assert.equal(detalhe([{id:"1.2",corrente:0,ativa:false}],true).estados["1.2"],"inativa"); assert.equal(detalhe([{id:"Ipv5",corrente:32.77,status:"sem_leitura"}]).correntes["5"],null);
var cc={un:"A",strings:[{n:"1",agora:8,pico:9.4,ativa:true},{n:"2",agora:0,pico:0,ativa:false}]}, DD=detalhe([{id:"Ipv1",corrente:8.3,status:"ativa"},{id:"Ipv2",corrente:0,status:"sem_corrente"},{id:"Ipv3",corrente:0,status:"sem_corrente"}]);
assert.deepStrictEqual(m.stringsDoDia(cc,DD,true),[{n:"1",valor:8.3,estado:"ativa"},{n:"2",valor:0,estado:"sem_corrente"},{n:"3",valor:0,estado:"sem_corrente"}]); assert.deepStrictEqual(m.stringsDoDia(cc,DD,false),[{n:"1",valor:9.4,estado:""},{n:"2",valor:0,estado:"sem_corrente"}]); assert.deepStrictEqual(m.stringsDoDia(null,DD,true).length,3); assert.deepStrictEqual(m.stringsDoDia(null,null,false),[]); assert.equal(m.stringsDoDia(cc,DD,true).filter(m.ruim)[0].n,"2");
/* a noite, o inversor parado e o ruído */
var nn=detalhe([{id:"Ipv1",corrente:0,status:"inativa"},{id:"Ipv2",corrente:0,status:"inativa"}],true); assert.deepStrictEqual(m.stringsDoDia(cc,nn,true).map(function(s){return s.estado;}),["","sem_corrente"]);
var off={un:"A",x:[600],strings:[{n:"1",agora:0,pico:0,ativa:false,y:[0]},{n:"2",agora:0,pico:.2,ativa:true,y:[.2]}]}; assert.equal(m.stringsDoDia(off,null,false).filter(m.ruim).length,0,"inversor que não gerou no dia: nenhuma string é o defeito"); assert.equal(m.marcaDaParada(off,true,true),null);
var rd={un:"A",x:[540,550,560,570],strings:[{n:"1",y:[6,6,.2,.2]},{n:"2",y:[6,6,.3,null]}]}; assert.deepStrictEqual(m.marcaDaParada(rd,true,true),{x:560,texto:"Parou 09:20"},"o ruído de décimos não esconde a parada");
assert.ok(/só manda a curva do inversor que teve corrente/.test(m.porqueVazia({idusina:1,inversores:[{id:9}]},{id:7,nome:"Inversor 7"}))); assert.ok(!/só manda/.test(m.porqueVazia({plant_id:1,inversores:[{id:9}]},{id:7})));
/* a aba */
assert.deepStrictEqual(m.abaDosTrackers(T),{texto:"4 com alerta",tom:"critico"}); assert.deepStrictEqual(m.abaDosTrackers(null),{texto:"Não tem",tom:""}); assert.deepStrictEqual(m.abaDosTrackers(m.trackersDaUsina({sem_comunicacao:true,trackers:[{id:"TRK1",sem_comunicacao:true}]},{},H,O)),{texto:"Sem comunicação",tom:"semcom"}); assert.deepStrictEqual(m.abaDosTrackers(m.trackersDaUsina({trackers:[{id:"TRK1",status:"leve"},{id:"TRK2",status:"normal"}]},{},H,O)),{texto:"2 no alvo",tom:""});
assert.equal(m.SK["thopen-db"],"pg");
/* o inversor do detalhe */
assert.deepStrictEqual(doInversor({id:7,nome:"I",strings:[],desligado:true},false),{parado:true,caiu:true}); assert.equal(doInversor({id:7,desligado:true},true).caiu,false); assert.equal(doInversor({id:7,strings_ativas:0,falha_comunicacao:true},false).caiu,false); assert.equal(doInversor({id:7,strings_ativas:12},false).parado,false); assert.equal(doInversor({id:7,strings_ativas:null},false).parado,false);
assert.deepStrictEqual(detalhe([{id:"Ipv1",corrente:0,status:"desligado",ativa:false}]).estados,{"1":"inativa"});
assert.equal(m.stringsDoDia({un:"A",x:[1],strings:[{n:"5",agora:3,pico:9,ativa:true,y:[3]}]},detalhe([{id:"Ipv5",corrente:32.77,status:"sem_leitura"}]),true)[0].valor,null);
var es=m.estacoesDoScada({estacoes:[{eq:"w1",ok:true,medidas:[{nome:"POA",valor:812.4,unidade:"W/m²"},{nome:"Temperatura ambiente",valor:31.42,unidade:"°C"}]},{eq:"w2",ok:false,medidas:[]}]}); assert.deepStrictEqual(es[0].itens,[["POA","812 W/m²",""],["Temperatura ambiente","31,4 °C",""]]); assert.equal(es[1].itens[0][1],"Sem comunicação"); assert.equal(m.estacoesDoScada({estacoes:[]}),null); assert.equal(m.estacoesDoScada(null),null);
assert.equal(m.fraseDoErro({status:503,message:"x"},"scada","A leitura dos trackers"),"A leitura dos trackers não veio: o supervisório não respondeu agora."); assert.equal(m.SK["2c"],"owen");
/* a falha que veio com 200 */
assert.equal(m.falhouNaFonte({inversores:[],motivo_api:"erro_rede",motivo:"token_vencido"},{id:1}),true); assert.equal(m.falhouNaFonte({inversores:[],motivo_api:"cota_api",motivo:"token_vencido"},{id:1}),false); assert.equal(m.falhouNaFonte({inversores:[],motivo:"fora_do_historico"},{id:1}),false); assert.equal(m.falhouNaFonte(null,{}),false);
assert.ok(/reserva está sem acesso/.test(m.porqueVazia({faltando:[{id:7,nome:"Inversor 7",motivo:"token_vencido"}]},{id:7}))); assert.ok(/não respondeu por este inversor/.test(m.porqueVazia({faltando:[{id:"3",motivo:"erro_fonte"}]},{id:3}))); assert.ok(/a SunOp está pausada \(domingo\)\.$/.test(m.porqueVazia({inversores:[]},{id:1},"domingo"))); assert.ok(/45 dias/.test(m.porqueVazia({inversores:[],motivo:"fora_do_historico"},{id:1})));
/* o supervisório */
var sc={ok:true,situacao:"tem",quando:"10:42",trackers:{total:3,lista:[{eq:"tracker-1",atual:-30.2,alvo:-31,desvio:0.8,fora:false,sem_com:false,alarmes:0},{eq:"tracker-2",atual:null,alvo:-31,desvio:null,fora:false,sem_com:true,alarmes:0},{eq:"tracker-3",atual:5,alvo:-31,desvio:-36,fora:true,sem_com:false,alarmes:1}]},estacoes:[{eq:"w1",ok:false,medidas:[]},{eq:"w2",ok:true,medidas:[{nome:"Temperatura ambiente",valor:31.42,unidade:"°C"}]}]};
var ts=m.trackersDoScada(sc); assert.deepStrictEqual(ts.lista.map(function(t){return t.id;}),["tracker-3","tracker-2","tracker-1"]); assert.equal(ts.lista[0].nota,"36° fora do alvo"); assert.equal(ts.lida,"10:42"); assert.equal(ts.muda,false); assert.equal(ts.alerta.length,2); assert.equal(ts.lista[1].at,null);
assert.equal(m.trackersDoScada({ok:true,situacao:"fora_do_scada"}),null); assert.equal(m.trackersDoScada({ok:true,situacao:"tem",trackers:null}),null);
assert.deepStrictEqual(m.ambiente(sc),["Ambiente","31,4 °C às 10:42",""]); assert.equal(m.ambiente({ok:true,situacao:"tem",estacoes:[]}),null); assert.equal(m.ambiente(null),null);
assert.equal(m.rotaScada("axis","A 1","Usina Boa Vista 1"),"/api/sala/scada?usina=Usina%20Boa%20Vista%201&fonte=axis&id=A%201");
/* os pedidos */
(async function () {
  function er(status, message) { return Object.assign(new Error(message || "x"), {status: status}, /passou de/.test(message || "") ? {demorou: true} : {}); }
  function leitor(respostas) { var log = [], noAr = 0, junto = 0, l = m.criarLeitor(function (r, o) { log.push([r, o.prazo]); noAr++; junto = Math.max(junto, noAr); return new Promise(function (ok, nao) { setTimeout(function () { noAr--; var q = respostas.length ? respostas.shift() : {ok: 1}; q instanceof Error ? nao(q) : ok(q); }, 5); }); }, function () { return Promise.resolve(); }); l.log = log; l.junto = function () { return junto; }; return l; }
  async function falha(p) { try { await p; } catch (e) { return e; } throw new Error("era para falhar"); }
  var L = leitor([er(502), {a: 1}]); assert.deepStrictEqual(await L.curva("sunop", "A", "INV_1", "2026-12-26"), {a: 1}); assert.equal(L.log.length, 2);
  L = leitor([er(502), er(502), {b: 2}]); var p1 = falha(L.curva("greenyellow", "A", "1", "2026-12-26")), p2 = L.curva("greenyellow", "A", "2", "2026-12-26"); assert.equal((await p1).status, 502); assert.deepStrictEqual(await p2, {b: 2}); assert.equal(L.junto(), 1);
  L = leitor([er(0, "A leitura passou de 90 segundos."), {c: 3}]); assert.deepStrictEqual(await L.curva("pg", 5, "9", "2026-12-26"), {c: 3}); assert.deepStrictEqual(L.log.map(function (q) { return q[1]; }), [90000, 120000]);
  L = leitor([er(502)]); var e = await falha(L.curva("pv", 5, "9", "2026-12-26")); assert.equal(L.log.length, 1); assert.equal(!!e.demorou, false);
  L = leitor([er(0, "A leitura passou de 90 segundos."), er(0, "A leitura passou de 90 segundos.")]); e = await falha(L.curva("pv", 5, "9", "2026-12-26")); assert.equal(L.log.length, 2); assert.equal(!!e.demorou, true);
  L = leitor([er(0, "A leitura passou de 90 segundos.")]); e = await falha(L.curva("solaredge", 5, "9", "2026-12-26")); assert.equal(L.log.length, 1);
  L = leitor([]); e = await falha(L.curva("sunop", "A", "INV_1", "2026-12-26", function () { return false; })); assert.equal(e.saiu, true); assert.equal(L.log.length, 0);
  L = leitor([er(403)]); e = await falha(L.curva("sunop", "A", "INV_1", "2026-12-26")); assert.equal(L.log.length, 1);
  L = leitor([]); e = await falha(L.curva("owen", "ABC", "1", "2026-12-26")); assert.ok(/não traz a curva por string/.test(e.message));
  L = leitor([er(0, "A leitura passou de 90 segundos."), {d: 4}]); assert.deepStrictEqual(await L.curvaTrk("semp", 5, "2026-12-26"), {d: 4}); assert.equal(L.log[1][0], "/api/pv/trackers/5/chart?ini=2026-12-26&fim=2026-12-26");
  L = leitor([er(503)]); e = await falha(L.curvaTrk("pg", 5, "2026-12-26")); assert.equal(L.log.length, 1);
  L = leitor([er(502), {f: 6}]); p1 = falha(L.estacao("sunop", "A", "2026-12-25", "ESTM_1")); p2 = L.curva("sunop", "A", "INV_1", "2026-12-25"); assert.equal((await p1).status, 502); assert.deepStrictEqual(await p2, {f: 6}); assert.equal(L.junto(), 1); assert.equal(L.log[0][0], "/api/sunop/etm/chart?plant=A&date=2026-12-25&estacao=ESTM_1");
  e = await falha(m.comFrase(Promise.reject(er(503)), "pg", "A lista dos trackers")); assert.equal(e.message, "A lista dos trackers não veio: a fonte desta usina (Banco de dados) não respondeu agora."); assert.equal(e.status, 503);
  e = await falha(m.comFrase(Promise.reject(Object.assign(new Error("A pessoa saiu da tela."), {saiu: true})), "pg", "x")); assert.equal(e.message, "A pessoa saiu da tela.");
  assert.equal(m.rotaTrackers("axis", "A"), null); assert.equal(m.rotaTrackers("solaredge", 1), null); assert.equal(m.rotaTrackers("semp", 1), "/api/pv/trackers/1");
  console.log("tudo certo");
})().catch(function (x) { console.error(x); process.exit(1); });
