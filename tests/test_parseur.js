// Test du parseur, sans navigateur : node tests/test_parseur.js
// Extrait le bloc « PARSEUR » de index.html et vérifie les formats de pièces courants.
const fs=require('fs'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const a=html.indexOf('// ════ PARSEUR ════'),b=html.indexOf('  return play;\n}',a)+'  return play;\n}'.length;
const code=html.slice(a,b)+"\nconst uuid=()=>'x';\nreturn {parseScript,matchDialogue,SCENE_RE,PAGE_RE};";
const P=new Function(code)();
let ko=0;const ok=(c,m)=>{console.log((c?'OK   ':'ÉCHEC ')+m);if(!c)ko++;};
const role=l=>{const d=P.matchDialogue(l);return d&&d.role;};
ok(role('PAUL (enlevant son manteau) : Le train')==='PAUL','didascalie entre parenthèses');
ok(role('PAUL, à part : Elle me fait peur.')==='PAUL','didascalie après virgule');
ok(role('MATHILDE en l’assoyant sur la table et en lui mettant un sandwich dans la bouche : Arrête')==='MATHILDE','longue didascalie en minuscules');
ok(role('VOIX DE Mme BONNET : Monsieur Bernard')==='VOIX DE Mme BONNET','civilité Mme');
ok(role('M. DUPONT. Bonsoir la compagnie !')==='M. DUPONT','M. avec format à point');
ok(role('LE COMTE D’ALMAVIVA : Ah')==='LE COMTE D’ALMAVIVA','apostrophe typographique');
ok(role('JEAN-PIERRE — Oui')==='JEAN-PIERRE','format à tiret');
ok(role('A : texte')==='A','personnage d’une lettre');
ok(role('Il dit : bonjour')===null,'phrase ordinaire avec deux-points');
ok(role('NON : jamais')===null,'interjection en capitales');
for(const [t,att] of [['Scène 1',true],['SCÈNE PREMIÈRE',true],['ACTE III - Le retour',true],['Acte de naissance',false],['Partie de cartes',false],['Tableau des répliques par personnage',false]])
  ok(P.SCENE_RE.test(t)===att,`titre de scène « ${t} » → ${att}`);
ok(P.PAGE_RE.test('- 12 -')&&!P.PAGE_RE.test('12 ans'),'numéros de page');
const p=P.parseScript(fs.readFileSync(path.join(__dirname,'fixtures','scene-courte.txt'),'utf8'),'T','');
const roles=p.roles.map(r=>r.name);
ok(JSON.stringify(roles)===JSON.stringify(['MARIE','PAUL','M. DUPONT','LA VOISINE','MARIE et PAUL']),'rôles de la scène courte : '+roles.join(', '));
ok(p.lines.filter(l=>l.type==='dialogue').length===10,'10 répliques dans la scène courte');
const p2=P.parseScript(fs.readFileSync(path.join(__dirname,'fixtures','pieges-parseur.txt'),'utf8'),'T','');
ok(!p2.roles.some(r=>r.name==='OK'),'« OK. » ne crée pas de personnage');
ok(p2.lines.find(l=>l.role==='MARIE').text.endsWith('OK. Tu as compris ?'),'« OK. Tu as compris ? » rattaché à la réplique de MARIE');
const p4=P.parseScript('MARIE : Je pars.\nElle sort.\nPAUL : Enfin !\nIl s’assoit, épuisé.\nPAUL : Bon.\nVous voyez ce que je veux dire ?','T','');
ok(p4.lines.filter(l=>l.type==='direction').map(l=>l.text).join('|')==='Elle sort.|Il s’assoit, épuisé.','didascalies à la 3e personne gardées comme didascalies');
ok(p4.lines.at(-1).type==='dialogue'&&p4.lines.at(-1).text.endsWith('dire ?'),'phrase en « vous … ? » rattachée à la réplique');
ok(!p2.lines.some(l=>l.type==='scene'),'« Acte de naissance » n’est pas un titre');
// Fusion d'orthographes et groupes
const p3=P.parseScript('AMÉLIE : Un.\nAMELIE : Deux.\nAXEL et ALEX : Trois.\nALEX et AXEL : Quatre.','T','');
ok(p3.roles.length===2&&p3.roles[0].count===2&&p3.roles[1].count===2,'AMÉLIE/AMELIE et AXEL et ALEX/ALEX et AXEL fusionnés');
// Noms écrits normalement (minuscules), comme dans les PDF de théâtre amateur
const p5=P.parseScript(['Personnages','Victoire Laferre','Scène 1','Tatiana entre en époussetant.','Victoire : Allez, du nerf !','Tatiana un peu pour elle-même : J’espère que non.','Victoire : Qu’est-ce que tu insinues ?','Mme White en se retournant : Bien, je m’appelle Mme White.','Mme White : Je suis venue','soigner monsieur.','Ursule à Tante Léonie : Rien de cassé ?','Tante Léonie : Non, ça va.','Ursule 2 : Je suis la vraie.','Ursule : Ah bon.','Ursule 2 : Oui.','Tatiana : Oui madame.','Tante Léonie, Victoire, Tatiana : Moi aussi.','Les autres : Moi aussi, moi aussi.','Mais attention : ceci est une phrase.','Titre de la pièce de Machin www.site.com Tous droits réservés','Ursule : Bon.','Titre de la pièce de Machin www.site.com Tous droits réservés','Tante Léonie : Ah.','Titre de la pièce de Machin www.site.com Tous droits réservés','Victoire : Fin.'].join('\n'),'T','');
const r5=p5.roles.map(r=>r.name);
ok(['Victoire','Tatiana','Mme White','Ursule','Tante Léonie','Ursule 2'].every(n=>r5.includes(n)),'noms en minuscules reconnus : '+r5.join(', '));
ok(!r5.includes('Mais')&&!r5.includes('Les'),'« Mais attention : » et « Les autres : » ne créent pas de personnage');
ok(r5.includes('TOUS')&&r5.includes('Tante Léonie, Victoire, Tatiana'),'répliques collectives reconnues');
ok(p5.lines.some(l=>l.type==='direction'&&l.text==='un peu pour elle-même'),'didascalie en ligne après un nom en minuscules');
ok(p5.lines.find(l=>l.role==='Mme White'&&l.text.startsWith('Je suis venue')).text.endsWith('soigner monsieur.'),'suite de réplique rattachée');
ok(!p5.lines.some(l=>/Tous droits/.test(l.text)),'en-tête répété à chaque page retiré');
// Pièce de référence en minuscules (hors dépôt, texte protégé) : 634 répliques, compté à la main scène par scène
const fL=path.join(__dirname,'fixtures','laferre.txt');
if(fs.existsSync(fL)){const pl=P.parseScript(fs.readFileSync(fL,'utf8'),'L','',true);const n=pl.lines.filter(l=>l.type==='dialogue').length;
  ok(n===634&&pl.roles.length===17&&pl.scenes.length===9,`L’Affaire Laferre : ${n} répliques, ${pl.roles.length} rôles, ${pl.scenes.length} scènes`);}
else console.log('SAUTÉ  L’Affaire Laferre (tests/fixtures/laferre.txt absent)');
console.log(ko?`\n${ko} ÉCHEC(S)`:'\nTOUT OK');process.exit(ko?1:0);
