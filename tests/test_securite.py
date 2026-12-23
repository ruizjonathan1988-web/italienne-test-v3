"""Sécurité et non-régression (décembre 2026), sans la pièce de référence.

Sécurité : une pièce piégée (fichier JSON, session de troupe) n'exécute rien, codes de session longs,
import PDF sans eval, SDK Azure chargé seulement avec une clé.
Bugs : suppression définitive, stockage plein signalé, arrêt et navigation pendant la lecture, noms et
mots avec apostrophe, éditeur, quiz, jeu des lettres, recherche, réglages gardés, bouton retour.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
import commun, faux_firebase as ff
from faux_firebase import check, wait
from playwright.sync_api import sync_playwright

errs = []
# Texte avec apostrophes dans les noms et les mots
APOS = """Scène 1
L'AMI : Aujourd'hui j'arrive.
PAUL : D'accord, l'ami d'hier.
L'AMI : C'est l'heure & c'est tout.
PAUL : Qu'importe !
Scène 2
L'AMI : Au revoir.
PAUL : Adieu."""

def ouvrir(pg, texte=commun.SCENE_COURTE, role=None):
    pg.evaluate("""async([t,r])=>{const p=parseScript(t,'Essai','',false,'txt');await DB.put('plays',p);S.plays.unshift(p);
      await openPlay(p.id);await new Promise(x=>setTimeout(x,450));closeRoleLayer();if(r)selectRole(r);}""", [texte, role])

# Voix du navigateur simulée : fin de réplique déclenchée à la main, cancel() émet « interrupted » comme Chrome
VOIX = """window.__dit=[];(()=>{let cur=null;const ss={paused:false,getVoices:()=>[],resume(){},
  speak(u){cur=u;window.__dit.push(u.text);},cancel(){const u=cur;cur=null;if(u)setTimeout(()=>u.onerror&&u.onerror({error:'interrupted'}),10);}};
  window.__finir=()=>{const u=cur;cur=null;u&&u.onend&&u.onend();};
  Object.defineProperty(window,'speechSynthesis',{value:ss,configurable:true});
  window.SpeechSynthesisUtterance=function(t){this.text=t;};})();"""

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=commun.CHROME)
    ctx, A = ff.make_ctx(b, 'uidA', errs, 'A')
    ctx.add_init_script(VOIX)
    charges = []
    A.on('request', lambda r: charges.append(r.url))
    A.goto(commun.URL); wait(A, "typeof FB!=='undefined'&&!!FB&&FB_UID==='uidA'")
    E = A.evaluate

    print('── Pièces piégées')
    mal = {'id': "x');window.__x=1;('", 'title': '<img src=x onerror="window.__x=2">', 'roles': [
              {'name': 'PAUL', 'count': 1, 'color': '"><img src=x onerror="window.__x=3">'}],
           'scenes': [{'idx': '0);window.__x=4;(0', 'title': 'S'}],
           'lines': [{'type': 'scene', 'text': 'Scène 1', 'scIdx': 0},
                     {'type': 'dialogue', 'role': 'PAUL', 'text': '<img src=x onerror="window.__x=5">', 'dIdx': '0"><img src=x onerror="window.__x=6">', 'scIdx': 0},
                     {'type': 'dialogue', 'role': 'PAUL', 'text': 'Suite', 'dIdx': 1, 'scIdx': 0}, None, {'type': 'dialogue'}],
           'voices': {'voices': {'PAUL': '<img src=x onerror="window.__x=7">'}, 'profiles': {}, 'cast': {}}}
    def parcourir(pg):
        pg.evaluate("""async()=>{const p=S.plays[0];renderLibrary();await openPlay(p.id);await new Promise(r=>setTimeout(r,500));
          document.querySelector('.play-card')?.click();closeRoleLayer();toggleSceneDropdown();document.querySelector('.scene-dropdown-item')?.click();
          await showStats();closeStats();renderSettingsTab('technique');openFilRouge();showScreen('play');
          document.querySelector('.scene-pip')?.click();await new Promise(r=>setTimeout(r,400));}""")
    with A.expect_file_chooser() as fc: A.evaluate("$('btn-import-json').click()")
    fc.value.set_files(files=[{'name': 'x.json', 'mimeType': 'application/json', 'buffer': json.dumps(mal).encode()}])
    wait(A, "S.plays.length===1"); parcourir(A)
    check(E("window.__x") is None, f'fichier JSON piégé : rien ne s’exécute ({E("window.__x")})')
    check(E("S.play.lines.filter(l=>l.type==='dialogue').length") == 2, 'les vraies répliques du JSON sont gardées')
    ff.STORE['sessions'] = {'SCENE1234': {'createdBy': 'uidM', 'playId': 'piege-1', 'playVersion': '<img src=x onerror="window.__x=8">', 'title': 'T', 'play': {**mal, 'id': 'piege-1'}}}
    E("(async()=>{showScreen('partage');renderPartage();$('join-code-input').value='SCÈNE1234';})()")
    # Accents facultatifs : le code enregistré peut être tapé avec ou sans accent
    ff.STORE['sessions']['SCÈNE1234'] = ff.STORE['sessions'].pop('SCENE1234'); E("$('join-code-input').value='scene1234'"); E("joinSession()")
    wait(A, "S.plays.some(p=>p.id==='piege-1')"); parcourir(A); E("openPartage()"); A.wait_for_timeout(300)
    check(E("window.__x") is None, f'pièce piégée reçue par une session : rien ne s’exécute ({E("window.__x")})')
    check(E("localStorage.getItem('it.session_code')") == 'SCÈNE1234', 'code tapé sans accent ni majuscule : session retrouvée')
    E("(async()=>{showScreen('partage');renderPartage();$('join-code-input').value='RIDEAU0000';await joinSession();})()")
    check(E("localStorage.getItem('it.session_code')") == 'SCÈNE1234', 'code inconnu : la session en cours est gardée')
    E("(async()=>{$('join-code-input').value='A/B.C#';await joinSession();})()"); A.wait_for_timeout(200)
    check(E("localStorage.getItem('it.session_code')") == 'SCÈNE1234', 'code avec caractères interdits : refusé sans erreur')

    print('── Codes et bibliothèques')
    ouvrir(A)
    codes = E("(async()=>{const o=[];for(let i=0;i<3;i++){await generateSessionCode();o.push(localStorage.getItem('it.session_code'));}return o;})()")
    check(len(set(codes)) == 3 and all('-' in c and len(c.split('-')[1]) == 6 for c in codes), f'codes de session difficiles à deviner : {codes}')
    src = E("document.documentElement.innerHTML.includes('isEvalSupported:false')")
    check(src, 'PDF : évaluation de code désactivée (CVE-2024-4367)')
    check(not any('csspeech' in u for u in charges), 'SDK Azure non chargé sans clé Azure')

    print('── Suppression et stockage')
    pid = E("S.play.id"); E("confirmDelete()"); wait(A, f"!S.plays.some(p=>p.id==='{pid}')")
    A.reload(); wait(A, "typeof FB!=='undefined'&&!!FB&&FB_UID==='uidA'")
    check(not E(f"S.plays.some(p=>p.id==='{pid}')"), 'pièce supprimée : absente après rechargement')
    ouvrir(A)
    E("window.confirm=()=>false"); E("confirmDelete()"); A.wait_for_timeout(100)
    check(E("!!S.play&&$('screen-play').classList.contains('active')"), 'suppression refusée : on reste sur la pièce')
    r = E("""async()=>{const o=Storage.prototype.setItem;Storage.prototype.setItem=function(){throw new DOMException('plein','QuotaExceededError')};
      await DB.put('notes',{id:'plein',data:{1:{text:'x'}}});Storage.prototype.setItem=o;
      const r={lu:!!(await DB.get('notes','plein')),msg:$('toast').textContent};await DB.del('notes','plein');return r;}""")
    check(r['lu'] and 'pleine' in r['msg'], f'mémoire pleine : donnée gardée pour la session et message ({r["msg"]})')
    E("S.reduceListening=true;saveSettings()"); A.reload(); wait(A, "typeof S!=='undefined'")
    check(E("S.reduceListening") is True, 'réglage « Réduire l’écoute » gardé après rechargement'); E("S.reduceListening=false;saveSettings()")

    print('── Lecture')
    wait(A, "typeof FB!=='undefined'&&!!FB&&FB_UID==='uidA'")
    E("FB_ST=null"); ouvrir(A, role='PAUL')  # pas de voix partagées : voix du navigateur
    E("setMode('lecture');S.myRoles=['MARIE'];S.myRole='MARIE';S.myLineBehavior='chain';S.lineIdx=0;__dit.length=0;startPlay()")
    wait(A, "__dit.length===1"); E("stopAll()"); A.wait_for_timeout(700)
    check(E("S.lineIdx===0&&!S.isPlaying&&__dit.length===1"), f'pause pendant ma réplique : la lecture n’avance pas (réplique {E("S.lineIdx")})')
    E("S.myLineBehavior='skip';S.myRoles=['PERSONNE'];S.lineIdx=0;__dit.length=0;startPlay()"); wait(A, "__dit.length===1")
    E("navigate(1)"); A.wait_for_timeout(900)
    check(E("S.lineIdx") == 1 and E("__dit.length") == 2, f'suivante pendant la lecture : une seule réplique avancée ({E("S.lineIdx")})')
    E("switchTab('biblio')"); A.wait_for_timeout(700)
    check(E("!S.isPlaying&&__dit.length===2"), 'retour à la bibliothèque : la lecture s’arrête')
    ouvrir(A, role='PAUL')
    ip = E("S.dialogues.findIndex(d=>d.role==='PAUL')")
    E(f"S.lineIdx={ip};startPlay()"); wait(A, "S._myTurnPending")
    ia = E("S.dialogues.findIndex((d,i)=>i>S.lineIdx&&!isMyLine(d.role))")
    E(f"__dit.length=0;jumpLine({ia});togglePlay()"); wait(A, "__dit.length===1")
    check(E("S.lineIdx") == ia, 'à mon tour puis saut ailleurs : ▶ lit la réplique choisie'); E("stopAll()")

    print('── Apostrophes')
    ouvrir(A, APOS, 'PAUL')
    E("showRoleLayer()"); A.click(".role-chip[data-role=\"L'AMI\"]"); A.click("#role-confirm-btn")
    check("L'AMI" in E("S.myRoles"), f'choisir « L’AMI » dans la fenêtre des rôles : {E("S.myRoles")}')
    E("selectRole(\"L'AMI\");S.blancLevel=4;setMode('blanc')")
    A.locator('.blanc-word').first.dispatch_event('click')
    check(E("document.querySelector('.blanc-word').textContent") == "Aujourd'hui", f'mot révélé : {E("document.querySelector(\'.blanc-word\').textContent")}')
    E("setMode('lecture');openLettres();JEU.lines=[S.dialogues[0]];JEU.total=1;JEU.idx=0;JEU.useMic=false;jeuLoadLine();jeuActivateJoker()")
    A.locator('#jeu-screen button', has_text="Aujourd'hui").click()
    check(E("JEU.words[0].state") == 'done', 'jeu des lettres : choix d’un mot avec apostrophe')
    E("jeuStart()"); E("jeuLineOk(1);jeuSkipLine()"); i1 = E("JEU.idx"); A.wait_for_timeout(1100)
    check(i1 == 1 and E("JEU.idx") == 1, f'jeu des lettres : pas de réplique sautée ({E("JEU.idx")})')
    E("openQuiz();$('qz-input').value=QZ.lines[0].text;checkQuiz();nextQuiz()"); A.wait_for_timeout(2000)
    check(E("QZ.idx") == 1, f'quiz : « Suivante » ne saute pas de question ({E("QZ.idx")})')

    print('── Écrans')
    E("showScreen('play');toggleSearch();$('search-input').value='amp';doSearch('amp')"); A.wait_for_timeout(350)
    check('&amp;' not in E("$('script-view').textContent") and '& c' in E("$('script-view').textContent"), 'recherche « amp » : le « & » du texte n’est pas abîmé')
    E("$('search-input').value='heure';doSearch('heure')"); A.wait_for_timeout(350); n = E("document.querySelectorAll('#script-view mark').length")
    E("closeSearch()"); check(n > 0 and E("document.querySelectorAll('#script-view mark').length") == 0, 'fermer la recherche enlève le surlignage')
    E("toggleSceneDropdown()"); A.wait_for_timeout(100); A.locator('.scene-dropdown-item').nth(1).click(); A.wait_for_timeout(100)
    E("$('scene-bar-title').click()"); A.wait_for_timeout(150)
    check(E("!!$('scene-dropdown')"), 'menu des scènes : se rouvre du premier coup'); E("$('scene-dropdown')?.remove()")
    E("switchTab('reglages');openQuiz()"); A.go_back(); A.wait_for_timeout(300)
    check(E("document.querySelector('.screen.active').id") == 'screen-play', f'bouton retour depuis le quiz : {E("document.querySelector(\'.screen.active\').id")}')
    check(E("$('fab-play').classList.contains('show')"), 'bouton ▶ présent en revenant au texte')
    A.go_back(); A.wait_for_timeout(300)
    check(E("document.querySelector('.screen.active').id==='screen-library'&&!$('fab-play').classList.contains('show')"), 'retour à la bibliothèque : bouton ▶ retiré')

    E("switchTab('biblio')"); ouvrir(A, role='PAUL'); E("setShowNums(true)")
    check(E("document.querySelector('.s-num').textContent") == '1', 'numéros de répliques affichés'); E("setShowNums(false)")
    E("switchTab('reglages');renderSettingsTab('technique');$('az-key2').value='x';$('az-status').textContent='Résultat'"); A.wait_for_timeout(300)
    check(E("$('az-status2').textContent") == 'Résultat', 'Réglages : le résultat du test de clé s’affiche')

    print('── Micro')
    E("""(()=>{window.SpeechRecognition=class{start(){window.__rec=(window.__rec||0)+1;
        setTimeout(()=>{const r=t=>{const a=[{transcript:t}];a.isFinal=true;return a;};this.onresult&&this.onresult({results:[r('le train avait du retard'),r("comme d'habitude")]});},50);}
      stop(){setTimeout(()=>this.onend&&this.onend(),20);}abort(){}};
      window.__eval=null;_showMicResult=(pct,dit)=>{window.__eval={pct,dit};};})()""")
    ip = E("S.dialogues.findIndex(d=>d.role==='PAUL')")
    E(f"switchTab('texte');setMode('lecture');S.lineIdx={ip};startPlay()"); wait(A, "S._myTurnPending")
    A.evaluate("()=>{const f=$('fab-play');f.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));return new Promise(r=>setTimeout(()=>{f.dispatchEvent(new PointerEvent('pointerup',{bubbles:true}));f.click();r();},650));}")
    A.wait_for_timeout(400)
    check(E("__eval&&__eval.pct===100&&__rec===1"), f'appui maintenu avec une pause : toute la réplique est évaluée, une seule écoute ({E("JSON.stringify(__eval)")}, {E("__rec")})')

    print('── Éditeur')
    ouvrir(A, role='PAUL')
    E("S.play.lines.filter(l=>l.role==='PAUL').forEach(l=>l.role='Le père');finalizePlay(S.play);S.dialogues=S.play.lines.filter(l=>l.type==='dialogue')")
    n = E("S.dialogues.length"); E("openEditor();saveEditor()"); wait(A, "$('screen-play').classList.contains('active')"); A.wait_for_timeout(200)
    check(E("S.dialogues.length") == n and E("S.play.roles.some(r=>r.name==='Le père')"), f'« Le père » reste un personnage après l’éditeur ({E("S.dialogues.length")}/{n})')
    E("localStorage.setItem('it.session_code','ZZZZ-1');troupeSetMeta({code:'ZZZZ-1',playId:S.play.id,createdBy:'autre',playVersion:1});openEditor()")
    check(not E("$('screen-editor').classList.contains('active')"), 'membre d’une session : éditeur complet refusé aussi')
    check(not errs, f'aucune erreur de page {errs}')
    b.close()
print('RESULTAT', f'{check.fails} ÉCHEC(S)' if check.fails else 'TOUT OK')
raise SystemExit(1 if check.fails else 0)
