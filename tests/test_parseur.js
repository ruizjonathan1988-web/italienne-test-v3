// Test du parseur, sans navigateur : node tests/test_parseur.js
// Extrait le bloc « PARSEUR » de index.html et vérifie les formats de pièces courants.
const fs=require('fs'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const a=html.indexOf('// ════ PARSEUR ════'),b=html.indexOf('  return play;\n}',a)+'  return play;\n}'.length;
const code=html.slice(a,b)+"\nconst uuid=()=>'x';\nreturn {parseScript,matchDialogue,SCENE_RE,PAGE_RE,docxXmlToText,decodeTexte,bilanImport,nomsProches};";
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
// ── Formats supplémentaires (textes écrits pour les tests, tests/fixtures/formats/) ──
const F=f=>fs.readFileSync(path.join(__dirname,'fixtures','formats',f),'utf8');
const dl=p=>p.lines.filter(l=>l.type==='dialogue');
const resume=p=>p.roles.map(r=>r.name+':'+r.count).join(', ');
// Nom seul sur sa ligne, en vers (Molière, domaine public)
const t1=P.parseScript(F('tartuffe-nom-seul.txt'),'T','');
ok(resume(t1)==='TARTUFFE:5, DORINE:5','nom seul en capitales (Tartuffe) : '+resume(t1));
ok(dl(t1)[0].text.startsWith('Laurent, serrez')&&dl(t1)[0].text.endsWith('les deniers.'),'tirade en vers sur plusieurs lignes réunie');
ok(dl(t1).some(l=>l.role==='TARTUFFE'&&l.text.startsWith('Couvrez ce sein que je ne saurais voir : Par de pareils')),'vers avec deux-points gardé dans la réplique');
ok(t1.lines.some(l=>l.type==='direction'&&l.text==='Il tire un mouchoir de sa poche.'),'didascalie entre parenthèses au milieu d’une réplique');
ok(t1.lines.some(l=>l.type==='direction'&&l.text==='TARTUFFE, LAURENT, DORINE.')&&t1.scenes.length===2,'liste de noms sous le titre de scène');
// « NOM, à part. », « NOM (essoufflée) », didascalies [ ] et * *, liste des personnages
const t2=P.parseScript(F('nom-seul-didascalies.txt'),'T','');
ok(resume(t2)==='LÉON:4, MARGOT:3, LE FACTEUR:2','nom seul avec didascalie : '+resume(t2));
const dirs2=t2.lines.filter(l=>l.type==='direction').map(l=>l.text);
ok(['à part','essoufflée','ému','posant le paquet'].every(d=>dirs2.includes(d)),'« NOM, à part. » et « NOM (essoufflée) » → didascalies');
ok(dirs2.includes('Un grenier encombré. Il pleut.')&&dirs2.includes('Un temps.'),'didascalies [entre crochets] et *entre astérisques*');
ok(dirs2.includes('Il sort.'),'« Il sort. » après la dernière réplique reste une didascalie');
ok(dl(t2).find(l=>l.role==='MARGOT'&&l.text.startsWith('La rouillée')).text.endsWith('boîte à biscuits.'),'réplique sur deux lignes');
// Nom seul en minuscules (« Victoire »), liste des personnages non prise pour des répliques
const t3=P.parseScript(F('nom-seul-minuscules.txt'),'T','');
ok(resume(t3)==='Victoire:4, Bastien:4, Madame Lune:2','nom seul en minuscules : '+resume(t3));
ok(t3.lines.some(l=>l.type==='direction'&&l.text==='moqueur')&&t3.lines.some(l=>l.type==='direction'&&l.text==='paniquée'),'« Bastien, moqueur. » et « Victoire (paniquée) »');
// Sans titre de scène, la liste des personnages (noms collés les uns aux autres) n'ouvre pas de répliques
const t3b=P.parseScript(F('nom-seul-didascalies.txt').replace('Tableau 1\n',''),'T','');
ok(dl(t3b).length===9&&!dl(t3b).some(l=>/vieux marin|petite-fille/.test(l.text)),'liste des personnages sans titre de scène ignorée');
// Un mot seul qui ne revient pas n'est pas un personnage
const t3c=P.parseScript('MARIE : Bonjour.\nPAUL : Salut.\nRIDEAU\nMARIE : Fin.\nSilence\nPAUL : Oui.','T','');
ok(resume(t3c)==='MARIE:2, PAUL:2','mots seuls (« RIDEAU », « Silence ») sans effet');
// « Nom. — », « NOM. – », « Nom.- », « Nom, didascalie. — », « Nom (didascalie). »
const t4=P.parseScript(F('point-tiret.txt'),'T','');
ok(resume(t4)==='Rémi:5, Sophie:4, NADIA:3','formats point-tiret : '+resume(t4));
ok(dl(t4).find(l=>l.role==='NADIA'&&l.text.startsWith('J’ai mieux')||l.text.startsWith("J'ai mieux")).text==="J'ai mieux : un tracteur.",'« NADIA, souriante. — J’ai mieux : … » (deux-points dans la réplique)');
ok(['croisant les bras','fouillant ses poches','montrant le champ'].every(d=>t4.lines.some(l=>l.type==='direction'&&l.text===d)),'didascalies des formats point-tiret');
ok(P.matchDialogue('TARTUFFE, à Dorine. — Couvrez ce sein').role==='TARTUFFE'&&P.matchDialogue('JEAN-PIERRE.- Oui').role==='JEAN-PIERRE','« NOM, à Dorine. — » et « JEAN-PIERRE.- »');
// « Victoire. Texte » : seulement des noms qui reviennent ; « Merci. Au revoir. », « Bon. » restent du texte
const t5=P.parseScript(F('point-minuscules.txt'),'T','');
ok(resume(t5)==='Victoire:4, Hugo:3, Clémence:3','noms en minuscules au format point : '+resume(t5));
ok(dl(t5).some(l=>l.role==='Victoire'&&l.text.endsWith('tous les matins.'))&&dl(t5).some(l=>l.role==='Hugo'&&l.text.endsWith('on parle ?')),'« Merci. » et « Bon. » ne créent pas de personnage');
// Le format point en minuscules ne s'active pas dans un texte au format « Nom : »
const t5b=P.parseScript('Scène 1\nVictoire : Bonjour.\nHugo : Salut.\nVictoire : Tu vas bien ?\nHugo : Oui.\nVictoire : Tant mieux.\nHugo : Et toi ?\nVictoire : Aussi.\nMerci. Au revoir.\nHugo : Bon.\nMerci. À demain.\nVictoire : Ciao.','T','');
ok(resume(t5b)==='Victoire:5, Hugo:4','« Merci. » ignoré dans un texte « Nom : »');
// Tabulations et fins de ligne Windows (\r\n), 3 espaces
const t6raw=F('tabulations-crlf.txt');const t6=P.parseScript(t6raw,'T','');
ok(/\r\n/.test(t6raw)&&resume(t6)==='ALICE:4, TOM:4, GRAND-MÈRE:2','« NOM⇥texte » en \\r\\n : '+resume(t6));
ok(!dl(t6).some(l=>/\r|\t/.test(l.text+l.role))&&t6.lines.some(l=>l.type==='direction'&&l.text==='bâillant'),'ni \\r ni tabulation dans les répliques');
ok(P.parseScript('A : un\rB : deux\rA : trois','T','').lines.length===3,'fins de ligne Mac (\\r seul)');
// Titres de scène
const t7=P.parseScript(F('titres-scenes.txt'),'T','');
ok(t7.scenes.map(s=>s.title).join('|')==='ACTE PREMIER|SCÈNE PREMIÈRE|Scène II|Deuxième acte|Tableau 2|Scène dernière','titres : '+t7.scenes.map(s=>s.title).join('|'));
ok(dl(t7).length===8&&dl(t7)[2].text.startsWith('Acte de naissance'),'« Acte de naissance » n’est pas un titre (titres-scenes.txt)');
for(const [t,att] of [['Scène deux',true],['Acte trois : le retour',true],['Scène un peu plus tard',false],['Premier acte',true],['Deuxième partie de cartes',false],['SCENE 4',true],['Tableau II',true]])
  ok(P.SCENE_RE.test(t)===att,`titre de scène « ${t} » → ${att}`);
const t8=P.parseScript(F('romain-classique.txt'),'T','');
ok(t8.scenes.map(s=>s.title).join('|')==='I.|II.'&&resume(t8)==='GASTON:3, HONORINE:3, LE MAIRE:2','« I. » suivi de noms = titre de scène : '+resume(t8));
ok(P.parseScript('Scène 1\nLÉA : Trois raisons.\nI.\nLa première.\nLÉA : Voilà.','T','').scenes.length===1,'« I. » suivi d’une phrase ≠ titre');
// DOCX : un paragraphe = une ligne, tabulations et tableaux à deux colonnes, texte supprimé ignoré
const docx=P.docxXmlToText(F('document.xml'));
const docxL=docx.split('\n').map(l=>l.trim()).filter(Boolean);
ok(docxL.join('|')==="Scène 1|MARIE : Bonjour, c'est moi.|PAUL : Entre & assieds-toi.|(Elle s'assoit.)|MARIE\tJe ne reste pas.|PAUL\tDommage.|MARIE\tÀ demain.",'DOCX → lignes : '+JSON.stringify(docxL));
const pd=P.parseScript(docx,'T','',true,'docx');
ok(resume(pd)==='MARIE:3, PAUL:2','DOCX analysé : '+resume(pd));
// TXT : UTF-8, Windows-1252, UTF-16
const enc=new Uint8Array([0x53,0x63,0xE8,0x6E,0x65]);// « Scène » en Windows-1252
ok(P.decodeTexte(new TextEncoder().encode('Scène').buffer)==='Scène'&&P.decodeTexte(enc.buffer)==='Scène','TXT UTF-8 et Windows-1252');
ok(P.decodeTexte(new Uint8Array([0xFF,0xFE,0x53,0,0xE8,0]).buffer)==='Sè','TXT UTF-16');
// ── Bilan d'import ──
const bi=P.bilanImport(t1,F('tartuffe-nom-seul.txt'));
ok(bi.repliques===10&&bi.scenes===2&&bi.roles.length===2&&!bi.alertes.length&&!bi.echec,'bilan sans alerte pour Tartuffe');
const prose=Array.from({length:12},(_,i)=>`Le vent soufflait sur la lande depuis des heures, et personne au village n'osait sortir ${i}.`).join('\n');
const b0=P.bilanImport(P.parseScript(prose,'T',''),prose);
ok(b0.echec&&b0.repliques===0&&b0.alertes[0].grave,'bilan : 0 réplique → échec');
const peu='Scène 1\nMARIE : Bonjour.\nPAUL : Salut.\n'+Array.from({length:50},(_,i)=>`Marie raconte longuement son voyage en Bretagne, la pluie, le vent, ${i}.`).join('\n');
const bp=P.bilanImport(P.parseScript(peu,'T',''),peu);
ok(bp.alertes.some(a=>a.grave&&/n'a reconnu que 2 répliques/.test(a.texte)),'bilan : très peu de répliques pour la longueur du texte');
const longDir='Scène 1\n'+Array.from({length:4},(_,i)=>'MARIE : Oui.\nPAUL : Non.\n'+'Il se lève lentement, traverse toute la pièce en regardant chaque meuble, ouvre la fenêtre, respire longuement l’air froid du soir, puis revient s’asseoir sans un mot pendant que la pendule sonne '+(i+1)+' coups.').join('\n');
ok(P.bilanImport(P.parseScript(longDir,'T',''),longDir).alertes.some(a=>/didascalies sont très longues/.test(a.texte)),'bilan : didascalies très longues');
const proches='Scène 1\nUrsule : Un.\nVictor : Deux.\nUrsule : Trois.\nVictor : Quatre.\nUrsule Poivron : Cinq.\nUrsule Poivron : Six.\nChloé : Sept.\nChloé : Huit.\nChloée : Neuf.\nChloée : Dix.\nALBERT : Onze.';
const bpr=P.bilanImport(P.parseScript(proches,'T',''),proches);
ok(bpr.alertes.some(a=>/« Ursule » et « Ursule Poivron »/.test(a.texte))&&bpr.alertes.some(a=>/Chloé/.test(a.texte)&&/Chloée/.test(a.texte)),'bilan : noms proches (Ursule / Ursule Poivron, Chloé / Chloée)');
ok(bpr.alertes.some(a=>/« ALBERT » ne parle qu'une fois/.test(a.texte)),'bilan : personnage qui ne parle qu’une fois');
ok(!P.nomsProches('Ursule','Ursule 2')&&!P.nomsProches('MÈRE','PÈRE')&&!P.nomsProches('ALEX','AXEL')&&!P.nomsProches('PÈRE','VOIX DU PERE')&&P.nomsProches('White','Mme White'),'noms proches : Ursule 2, MÈRE/PÈRE, ALEX/AXEL et voix off exclus');
// Pièce de référence en minuscules (hors dépôt, texte protégé) : 634 répliques, compté à la main scène par scène
const fL=path.join(__dirname,'fixtures','laferre.txt');
if(fs.existsSync(fL)){const pl=P.parseScript(fs.readFileSync(fL,'utf8'),'L','',true);const n=pl.lines.filter(l=>l.type==='dialogue').length;
  ok(n===634&&pl.roles.length===17&&pl.scenes.length===9,`L’Affaire Laferre : ${n} répliques, ${pl.roles.length} rôles, ${pl.scenes.length} scènes`);
  const bl=P.bilanImport(pl,fs.readFileSync(fL,'utf8'));ok(!bl.alertes.length,'L’Affaire Laferre : bilan sans fausse alerte '+bl.alertes.map(a=>a.texte).join(' / '));}
else console.log('SAUTÉ  L’Affaire Laferre (tests/fixtures/laferre.txt absent)');
// Orphelins à temps partiel (hors dépôt) reconstruit en texte « NOM : réplique » : 688 répliques
const fO=path.join(__dirname,'fixtures','orphelins.json');
if(fs.existsSync(fO)){const j=JSON.parse(fs.readFileSync(fO,'utf8'));
  const txt=j.lines.map(l=>l.type==='dialogue'?l.role+' : '+l.text:l.text).join('\n');
  const po=P.parseScript(txt,'O','');const n=dl(po).length;const bo=P.bilanImport(po,txt);
  ok(n===688&&po.roles.length===21&&po.scenes.length===13,`Orphelins reconstruit : ${n} répliques, ${po.roles.length} rôles, ${po.scenes.length} scènes`);
  ok(!bo.alertes.length,'Orphelins : bilan sans fausse alerte '+bo.alertes.map(a=>a.texte).join(' / '));}
else console.log('SAUTÉ  Orphelins (tests/fixtures/orphelins.json absent)');
console.log(ko?`\n${ko} ÉCHEC(S)`:'\nTOUT OK');process.exit(ko?1:0);
