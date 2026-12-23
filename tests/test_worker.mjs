// Test du Worker sans Cloudflare : node tests/test_worker.mjs
import w from '../worker/score-semantique.js';
let ko=0;const ok=(c,m)=>{console.log((c?'OK   ':'ÉCHEC ')+m);if(!c)ko++;};
globalThis.fetch=async()=>new Response('[0.91]',{status:200});
const env={HF_KEY:'t'}; // configuration réelle : seul le secret HF_KEY existe
const req=(origine,corps,ip='1.1.1.1',methode='POST')=>new Request('https://w.test',{method:methode,headers:{'Origin':origine,'Content-Type':'application/json','CF-Connecting-IP':ip},body:methode==='POST'?JSON.stringify(corps):undefined});
const bon={inputs:{source_sentence:'Tu es enfin rentré',sentences:['tu es enfin rentré']}};
const APP='https://ruizjonathan1988-web.github.io';
let r=await w.fetch(req(APP,bon),env);ok(r.status===200&&(await r.text())==='[0.91]'&&r.headers.get('Access-Control-Allow-Origin')===APP,'app autorisée → score relayé, CORS');
r=await w.fetch(req('https://autre-site.example',bon),env);ok(r.status===403,'autre site → 403');
r=await w.fetch(req('',bon),env);ok(r.status===403,'sans origine → 403');
r=await w.fetch(req('http://localhost:8800',bon),env);ok(r.status===200,'localhost autorisé (tests)');
r=await w.fetch(req(APP,null,'1.1.1.1','OPTIONS'),env);ok(r.status===204,'pré-requête CORS');
r=await w.fetch(req(APP,{inputs:{source_sentence:'x'.repeat(700),sentences:['y']}}),env);ok(r.status===413,'texte trop long → 413');
r=await w.fetch(req(APP,{foo:1}),env);ok(r.status===400,'format invalide → 400');
let dernier;for(let i=0;i<45;i++)dernier=await w.fetch(req(APP,bon,'9.9.9.9'),env);ok(dernier.status===429,'plus de 40 appels/minute → 429');
r=await w.fetch(req(APP,bon,'8.8.8.8'),env);ok(r.status===200,'une autre IP n’est pas bloquée');
// Repli : premier modèle retiré (410) → second modèle
let appels=[];globalThis.fetch=async(u)=>{appels.push(u);return appels.length===1?new Response('{"error":"gone"}',{status:410}):new Response('[0.8]',{status:200});};
r=await w.fetch(req(APP,bon,'7.7.7.7'),env);ok(r.status===200&&(await r.text())==='[0.8]'&&appels.length===2&&appels[0].includes('multilingual'),'modèle retiré → repli sur le second');
globalThis.fetch=async()=>new Response('{"error":"x"}',{status:410});
r=await w.fetch(req(APP,bon,'6.6.6.6'),env);ok(r.status===502,'aucun modèle → 502 (l’app affiche alors le score simple)');
globalThis.fetch=async()=>{throw new Error('réseau');};
r=await w.fetch(req(APP,bon,'4.4.4.4'),env);ok(r.status===502&&r.headers.get('Access-Control-Allow-Origin')===APP,'HuggingFace injoignable → 502 avec CORS');
r=await w.fetch(req(APP,bon,'5.5.5.5'),{});ok(r.status===500,'sans secret → 500 explicite');
console.log(ko?`${ko} ÉCHEC(S)`:'TOUT OK');process.exit(ko?1:0);
