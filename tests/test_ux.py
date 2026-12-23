"""Parcours sur téléphone (décembre 2026), sans la pièce de référence : tout doit être trouvable et utilisable.

Enregistrement de la voix (faux micro de Chrome), appui long, surlignage, onglets, minuteur,
réglages gardés après rechargement, écran allumé pendant l'italienne, boutons dans l'écran.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun, faux_firebase as ff
from faux_firebase import check, wait
from playwright.sync_api import sync_playwright

errs = []
VEILLE = """window.__veille=0;Object.defineProperty(navigator,'wakeLock',{value:{request:async()=>{window.__veille++;const h=[];
  return{addEventListener:(t,f)=>h.push(f),release:async()=>{window.__veille--;h.forEach(f=>f());}}}}});"""

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=commun.CHROME, args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'])
    ctx, A = ff.make_ctx(b, 'uidA', errs, 'A')
    ctx.add_init_script(VEILLE)
    A.set_viewport_size({'width': 360, 'height': 740})
    A.goto(commun.URL); wait(A, "typeof S!=='undefined'")
    E = A.evaluate
    E("""async t=>{const p=parseScript(t,'Essai','',false,'txt');await DB.put('plays',p);S.plays.unshift(p);
      await openPlay(p.id);await new Promise(x=>setTimeout(x,450));}""", commun.SCENE_COURTE)
    role = E("S.dialogues[1].role")
    E("r=>{closeRoleLayer();selectRole(r);}", role); A.wait_for_timeout(200)

    def appui_long(sel, bouge=0):
        A.evaluate("""async([s,b])=>{const el=document.querySelector(s),r=el.getBoundingClientRect(),x=r.x+40,y=r.y+12;
          const t=(n,yy)=>{const o=new Touch({identifier:1,target:el,clientX:x,clientY:yy});
            el.dispatchEvent(new TouchEvent(n,{bubbles:true,cancelable:true,touches:n==='touchend'?[]:[o],changedTouches:[o]}));};
          t('touchstart',y);if(b){await new Promise(r=>setTimeout(r,100));t('touchmove',y+b);}
          await new Promise(r=>setTimeout(r,800));t('touchend',y+b);}""", [sel, bouge])

    print('── Appui long')
    check(E("!!$('aide-appui')"), "l'aide sur l'appui long s'affiche la première fois")
    appui_long('#sl-1', 60); check(not E("!!$('line-menu')"), "défiler avec le doigt posé n'ouvre pas le menu")
    appui_long('#sl-1'); check(E("!!$('line-menu')&&S.lineIdx===0"), "appui long sur une autre réplique que l'actuelle : menu ouvert, sans déplacer la lecture")
    check(not E("!!$('aide-appui')"), "l'aide disparaît une fois l'appui long connu")

    print('── Enregistrer sa voix')
    A.click('#line-menu-rec'); check(E("!!$('rec-start')&&!$('rec-play')"), 'le menu propose d’enregistrer')
    A.click('#rec-start'); wait(A, "!!$('rec-time')"); A.wait_for_timeout(1300)
    E("S.lineIdx=2")  # la réplique enregistrée est celle du menu, pas la réplique courante
    A.click('#rec-stop'); wait(A, "!!$('rec-play')")
    check(E("Object.keys(localStorage).filter(k=>k.startsWith('rec_')).join()===`rec_${S.play.id}_1`"), 'son rangé sur la bonne réplique')
    check(E("localStorage.getItem(`rec_${S.play.id}_1`).startsWith('data:audio/')"), 'le son est de l’audio')
    check(E("!S.notes[1]") and E("!!document.querySelector('#sl-1 .rec-badge')"), 'repère 🎙 sur la réplique, sans note ajoutée')
    check(not ff.get('shared_recordings') and not ff.get('users/uidA/recordings'), 'aucun envoi à la troupe ni dans le cloud')
    A.click('#rec-play'); A.wait_for_timeout(200); check(E("!!_recPlayer&&!_recPlayer.error"), 'écoute possible')
    A.click('#rec-start'); wait(A, "!!$('rec-time')"); A.wait_for_timeout(300); av = E("localStorage.getItem(`rec_${S.play.id}_1`).length")
    E("_edClose()"); A.wait_for_timeout(500)
    check(E("_rec===null") and E("localStorage.getItem(`rec_${S.play.id}_1`).length") == av, 'fenêtre fermée pendant l’enregistrement : micro coupé, ancien son gardé')
    plein = E("""()=>{let n=4e6;while(n>1000){try{localStorage.setItem('bourre'+n+Math.random(),'x'.repeat(n));}catch{n=Math.floor(n/2);}}
      const ok=_recStore(`rec_${S.play.id}_1`,'data:audio/x,'+'y'.repeat(50));const v=localStorage.getItem(`rec_${S.play.id}_1`);
      Object.keys(localStorage).filter(k=>k.startsWith('bourre')).forEach(k=>localStorage.removeItem(k));return[ok,v.length];}""")
    check(plein == [False, av], 'mémoire pleine : refus signalé, ancien enregistrement intact')
    E("openEnregistrements()"); wait(A, "$('enreg-list').textContent.includes('Essai')"); check(True, 'visible dans la liste des enregistrements')
    E("showScreen('play');recSheet(1)"); A.click('#rec-del'); wait(A, "!$('rec-play')&&!!$('rec-start')")
    check(E("!hasRec(1)&&!document.querySelector('.rec-badge')"), 'suppression'); E("_edClose()")

    print('── Surligner')
    E("showLineMenu(1)"); A.click('#line-menu-hl'); A.locator('#hl-words .ed-word').first.click(); E("_edClose();renderScript()")
    check(E("document.querySelectorAll('#sl-1 .hl-word').length") == 1, 'un mot touché est surligné dans le texte')
    check(E("DB.get('highlights',S.play.id).then(x=>x.data[1].join())") == '0', 'surlignage gardé')

    print('── Onglets et réglages')
    for t in ('marques', 'reglages', 'texte'):
        A.click('#tab-' + t); A.wait_for_timeout(80)
        check(A.is_visible('#tab-bar') and E("t=>$('tab-'+t).classList.contains('active')", t), f'onglets visibles dans « {t} »')
    A.click('#tab-reglages'); E("renderSettingsTab('affichage')"); A.click('#sw-show-timer'); A.click('#tab-texte')
    check(A.is_visible('#timer-display'), 'minuteur trouvable depuis Réglages'); A.click('#timer-display'); A.wait_for_timeout(1200)
    check(E("$('timer-display').textContent") == '00:01', 'le minuteur tourne'); A.click('#timer-display')
    E("switchTab('reglages');renderSettingsTab('technique')"); A.fill('#az-key2', 'cle'); A.select_option('#az-region2', 'westeurope')
    E("[...document.querySelectorAll('#settings-body button')].find(b=>b.getAttribute('onclick').includes('saveAZKey')).click()")
    check(E("getAZKey()+getAZRegion()") == 'clewesteurope', 'clé Azure enregistrable sur téléphone'); E("localStorage.removeItem('it.az_key')")
    E("renderSettingsTab('session');setCurseur('tts-speed',1.4);setCurseur('souffleur-delay',9);setCurseur('line-limit',10);setCurseur('autochain-delay',2)")
    A.reload(); wait(A, "typeof S!=='undefined'&&S.plays.length>0")
    check(E("['tts-speed','souffleur-delay','line-limit','autochain-delay'].map(i=>+$(i).value).join()") == '1.4,9,10,2', 'vitesse et délais gardés après rechargement')
    check(not A.is_visible('#tab-bar'), 'pas d’onglets dans la bibliothèque')

    print('── Lecture')
    E("r=>openPlay(S.plays[0].id).then(()=>{closeRoleLayer();selectRole(r);})", role); A.wait_for_timeout(500)
    check(not E("!!$('aide-appui')"), 'l’aide ne revient pas')
    E("S.lineIdx=0;startPlay()"); wait(A, "window.__veille===1"); check(True, 'écran gardé allumé pendant l’italienne')
    E("stopAll()"); A.wait_for_timeout(100); check(E("window.__veille") == 0, 'écran libéré à l’arrêt')
    E("()=>{S.lineIdx=0;S.dialogues.forEach(d=>delete d.cut);}")
    r = E("""()=>{const ds=S.dialogues,m=ds.findIndex((d,i)=>i>2&&isMyLine(d.role)&&!isMyLine(ds[i-1].role)&&!isMyLine(ds[i-2].role));
      const k=m>0?m:ds.findIndex((d,i)=>i>1&&isMyLine(d.role));ds[k].cut=true;S.lineIdx=k-2<0?0:k-2;goToMyNextCue();const ok=!ds[S.lineIdx].cut;
      const suiv=nextLiveIdx(S.lineIdx+1,1);delete ds[k].cut;return ok&&(suiv<0||suiv!==k);}""")
    check(r, '⏭ moi ignore les répliques coupées')

    E('''async r=>{closeRoleLayer();setMode('lecture');S.autoChain=true;S.myLineBehavior='skip';setCurseur('autochain-delay',3);window.__a=[];TTS.speakRole=(t,ro,o)=>{__a.push(t);};
      S.lineIdx=S.dialogues.findIndex((d,i)=>isMyLine(d.role)&&S.dialogues[i+1]&&!isMyLine(S.dialogues[i+1].role));window.__i=S.lineIdx;startPlay();}''')
    wait(A, "S._myTurnPending"); check(E("micMode()") == 'manuel', 'micro en mode manuel (par défaut)')
    A.wait_for_timeout(200); wait(A, "S.lineIdx===__i+1&&__a.length>0", 12000)
    check(E("S.lineIdx===__i+1"), '« Enchaîner automatiquement » passe à la suite même avec le micro manuel')
    E("stopAll();S.autoChain=false")

    print('── Micro')
    E('''()=>{window.__q=[];window.SpeechRecognition=window.webkitSpeechRecognition=class{start(){const t=window.__q.shift();setTimeout(()=>{
        if(t===undefined){this.onerror&&this.onerror({error:'no-speech'});return;}
        const r=[{transcript:t}];r.isFinal=true;this.onresult({results:[r]});this.onend&&this.onend();},20);}stop(){}abort(){}};
      window.__ev=null;const o=_micEvaluate;_micEvaluate=(a,c)=>{window.__ev=a;return o(a,c);};
      S.play.lines.forEach(()=>{});S.mode='lecture';window.__d=S.dialogues.findIndex(d=>isMyLine(d.role));window.__t=S.dialogues[__d].text;}''')
    def dire(texte, morceaux):
        E("([t,q])=>{S.dialogues[__d].text=t;__q=q;__ev=null;startMicEval(__d);}", [texte, morceaux]); wait(A, "$('mic-result').classList.contains('show')")
        r = E("[__ev[0],parseInt(document.querySelector('.mic-result-pct').textContent)]"); E("closeMicResult()"); return r
    check(dire('Et toi ?', ['et toi'])[1] == 100, 'réplique de mots courants bien dite : 100 %')
    check(dire('Et toi ?', ['bonjour'])[1] == 0, 'réplique de mots courants mal dite : 0 %')
    long = "Hier soir la grande maison brillait, puis soudain toutes les lampes ont disparu dans le jardin."
    check(dire(long, ['hier soir la grande maison brillait', 'puis soudain toutes les lampes ont disparu dans le jardin'])[1] == 100, 'une pause au milieu ne coupe plus l’écoute')
    r = dire(long, ['hier soir la grande maison']); check(r[0] == 'hier soir la grande maison' and r[1] < 60, 'réplique incomplète : évaluée après le silence')
    E("S.dialogues[__d].text=__t")

    print('── Largeur des écrans (360 px)')
    E("closeSearch()")
    for nom, js in [('texte', "switchTab('texte')"), ('recherche', "toggleSearch()"), ('réglages', "closeSearch();switchTab('reglages')"), ('affichage', "switchSettingsTab('affichage')"),
                    ('technique', "switchSettingsTab('technique')"), ('partage', "openPartage()"), ('quiz', "openQuiz()"), ('lettres', "openLettres()"), ('éditeur', "openEditor()"), ('import', "showScreen('import')")]:
        E(js); A.wait_for_timeout(150)
        d = E("""()=>[...document.querySelectorAll('.screen.active button,.screen.active input,.screen.active select')].filter(x=>{const r=x.getBoundingClientRect();
          return x.id!=='jeu-input'&&x.id!=='file-input'&&!x.closest('.play-sidebar')&&r.width&&(r.right>innerWidth+1||r.left<-1)}).map(x=>x.id||x.textContent)""")
        check(not d, f'{nom} : aucun bouton coupé {d or ""}')
    check(not errs, f'aucune erreur JavaScript {errs[:3]}')
    b.close()
print('RESULTAT', f'{check.fails} ÉCHEC(S)' if check.fails else 'TOUT OK')
raise SystemExit(1 if check.fails else 0)
