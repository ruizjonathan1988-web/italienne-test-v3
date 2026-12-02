import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import commun
import json, time, sys
from playwright.sync_api import sync_playwright

BASE=commun.URL
PLAY='orphelins-babouin-bundled'
STORE={}
WRITES=[]; DENIED=[]

def parts(p): return [x for x in (p or '').strip('/').split('/') if x]
def get(path):
    cur=STORE
    for k in parts(path):
        if isinstance(cur,dict): cur=cur.get(k)
        elif isinstance(cur,list):
            try: cur=cur[int(k)]
            except: cur=None
        else: return None
        if cur is None: return None
    return cur
def setv(path,val):
    global STORE
    ks=parts(path)
    if not ks: STORE=val or {}; return
    cur=STORE
    for k in ks[:-1]:
        if not isinstance(cur.get(k),dict): cur[k]={}
        cur=cur[k]
    if val is None: cur.pop(ks[-1],None)
    else: cur[ks[-1]]=json.loads(json.dumps(val))
def allowed(uid,path,val):
    ks=parts(path)
    if ks[0]=='users': return len(ks)>1 and ks[1]==uid
    if ks[0]=='sessions' and len(ks)>=2:
        sess=get('sessions/'+ks[1])
        if sess is None or sess.get('createdBy')==uid: return True
        if len(ks)>=4 and ks[2]=='members' and ks[3]==uid: return True
        if len(ks)>=5 and ks[2]=='notes' and ks[4]==uid:
            return val is None or (isinstance(val.get('text'),str) and isinstance(val.get('at'),(int,float)))
        return False
    return False
def handle_fb(route):
    req=route.request; op=req.url.rsplit('/',1)[-1]
    body=json.loads(req.post_data or '{}'); path=body.get('path',''); uid=body.get('uid'); val=body.get('value')
    res={'value':None}
    if op=='get': res['value']=get(path)
    elif op in('set','update'):
        items=[(path,val)] if op=='set' else [((path.rstrip('/')+'/'+k) if path else k, v) for k,v in (val or {}).items()]
        bad=[p for p,v in items if not allowed(uid,p,v)]
        if bad: DENIED.append((uid,bad)); res={'error':'PERMISSION_DENIED '+bad[0]}
        else:
            for p,v in items: setv(p,v); WRITES.append((uid,op,p))
    route.fulfill(status=200, headers={'Access-Control-Allow-Origin':'*','Content-Type':'application/json'}, body=json.dumps(res))

FAKE_APP=r"""
(function(){
  const UID=window.__FAKE_UID||'anon';
  async function call(op,path,value){
    const r=await fetch('https://fakefb.test/'+op,{method:'POST',body:JSON.stringify({path,value:value===undefined?null:value,uid:UID})});
    const j=await r.json(); if(j.error){const e=new Error(j.error);e.code='PERMISSION_DENIED';throw e;} return j.value;
  }
  const snap=(path,v)=>({val:()=>v==null?null:JSON.parse(JSON.stringify(v)),exists:()=>v!=null,key:path.split('/').pop()});
  const LIS=[];
  function ref(path){
    path=(path||'').replace(/^\/+|\/+$/g,'');
    return {path,
      set:v=>call('set',path,v), update:v=>call('update',path,v), remove:()=>call('set',path,null),
      once:async()=>snap(path,await call('get',path)),
      on(ev,cb,err){let last='\u0000';const tick=async()=>{try{const v=await call('get',path);const s=JSON.stringify(v??null);if(s!==last){last=s;cb(snap(path,v));}}catch(e){err&&err(e);}};
        tick();const h=setInterval(tick,250);LIS.push({path,h});return cb;},
      off(){for(let i=LIS.length-1;i>=0;i--)if(LIS[i].path===path){clearInterval(LIS[i].h);LIS.splice(i,1);}},
      child(c){return ref(path+'/'+c);}};
  }
  window.__fakeListeners=LIS;
  const db={ref};
  const st={ref:()=>({put:async()=>({}),getDownloadURL:async()=>'',delete:async()=>{}})};
  window.firebase={apps:[],initializeApp(){this.apps.push({});},database:()=>db,storage:()=>st,
    auth:()=>({signInAnonymously:async()=>({user:{uid:UID}})})};
})();
"""

def make_ctx(browser,uid,errors,tag):
    ctx=browser.new_context(viewport={'width':390,'height':844},service_workers='block')
    ctx.add_init_script(f"window.__FAKE_UID={json.dumps(uid)};try{{localStorage.setItem('it.welcomed','1')}}catch(e){{}}")
    def router(route):
        u=route.request.url
        if u.startswith('https://fakefb.test/'): return handle_fb(route)
        if u.startswith('https://www.gstatic.com/firebasejs/'):
            body=FAKE_APP if u.endswith('firebase-app-compat.js') else '/* vide */'
            return route.fulfill(status=200,content_type='application/javascript',body=body)
        if commun.est_local(u): return route.continue_()
        return route.abort()
    ctx.route('**/*',router)
    page=ctx.new_page()
    page.on('pageerror',lambda e:errors.append(f'[{tag}] {e}'))
    page.on('dialog',lambda d:d.accept())
    return ctx,page

def wait(page,expr,timeout=8000):
    page.wait_for_function(expr,timeout=timeout)

def check(cond,msg):
    print(('OK   ' if cond else 'FAIL ')+msg)
    if not cond: check.fails+=1
check.fails=0

errors=[]
with sync_playwright() as pw:
    br=pw.chromium.launch(executable_path=commun.CHROME,headless=True)
    ctxA,A=make_ctx(br,'uidA',errors,'A')
    ctxB,B=make_ctx(br,'uidB',errors,'B')
    for P in (A,B):
        P.goto(BASE); P.wait_for_timeout(800); commun.injecter_sync(P); wait(P,"typeof FB!=='undefined'&&FB&&FB_UID&&!FB_UID.startsWith('dev_')&&S.plays.length>0")
    # ── Créateur : ouvre la pièce, crée la session
    A.click('.play-card'); wait(A,"S.play&&S.play.id==='%s'"%PLAY)
    A.wait_for_timeout(600); A.evaluate("selectRole('MÈRE');closeRoleLayer()")
    A.evaluate("openPartage()")
    A.click("text=Générer un code de session")
    wait(A,"!!localStorage.getItem('it.session_code')&&!!troupeMeta()")
    code=A.evaluate("localStorage.getItem('it.session_code')")
    check(get(f'sessions/{code}/playVersion')==1,f'session {code} créée en version 1')

    # ── Membre : n'a pas la pièce, rejoint et télécharge
    B.evaluate("(async()=>{await DB.del('plays','%s');S.plays=S.plays.filter(p=>p.id!=='%s');renderLibrary();})()"%(PLAY,PLAY))
    B.evaluate("S.play=S.plays[0]||null")  # openPartage demande une pièce ouverte : on passe par renderPartage
    B.evaluate("showScreen('partage');renderPartage()")
    B.evaluate("(function(){if(!S.play){$('partage-body').innerHTML='<input id=join-code-input><button id=jb onclick=joinSession()>Rejoindre</button>';}})()")
    B.fill('#join-code-input',code); B.click("#partage-body button:has-text('Rejoindre')")
    wait(B,"S.plays.some(p=>p.id==='%s')"%PLAY)
    check(B.evaluate("S.plays.find(p=>p.id==='%s').sessionVersion"%PLAY)==1,'membre : pièce téléchargée, version 1')
    B.evaluate("showScreen('library');renderLibrary()")
    B.click('.play-card'); wait(B,"S.play&&S.play.id==='%s'"%PLAY)
    B.wait_for_timeout(600); B.evaluate("selectRole('ROSALIE');closeRoleLayer()")
    check(B.evaluate("!document.getElementById('troupe-update')"),'membre à jour : pas de bandeau')
    # notes privées (10, 20, 60), note partagée (47), marque-page 40, position 45
    def note(di,text,share=False):
        B.evaluate(f"openNote({di})"); B.fill('#note-text',text)
        if share: B.check('#note-share')
        B.click("#notes-modal button:has-text('Sauvegarder')"); B.wait_for_timeout(150)
    note(10,'Antoine boude'); note(20,'Réplique qui sera réécrite'); note(60,'Plus fort')
    check(B.evaluate("!document.getElementById('note-share').disabled"),'case Partager active en session')
    note(47,'Je rentre côté jardin ici',share=True)
    B.evaluate("toggleBookmark(40)"); B.evaluate("jumpLine(45)"); B.wait_for_timeout(300)
    check(get(f'sessions/{code}/notes/47/uidB') and get(f'sessions/{code}/notes/47/uidB')['author']=='ROSALIE','note partagée écrite sous notes/47/uidB avec auteur ROSALIE')
    oldD=B.evaluate("S.dialogues.map(d=>d.role+'|'+d.text)")

    # ── Créateur : 2 coupes via le menu de réplique, puis éditeur
    for di in (49,51):
        A.evaluate(f"showLineMenu({di})"); A.click('#line-menu-cut'); A.wait_for_timeout(100)
    check(A.evaluate("S.dialogues[49].cut&&S.dialogues[51].cut"),'créateur : répliques 49 et 51 coupées')
    A.evaluate("openEditor()")
    txt=A.input_value('#editor-area')
    assert 'MÈRE : Non, mais depuis un mois' in txt
    txt=txt.replace('MÈRE : Non, mais depuis un mois','MÈRE : Non, mais depuis deux mois',1)
    txt=txt.replace('ROSALIE : Maman, maman, maman, maman…','ROSALIE : Maman, maman, maman, maman…\nROSALIE : Ouhou ? Y a quelqu’un ?',1)
    A.fill('#editor-area',txt)
    A.evaluate("saveEditor()"); wait(A,"S.dialogues.length===%d"%(len(oldD)+1))
    A.wait_for_timeout(600); A.evaluate("closeRoleLayer()")
    check(A.evaluate("S.dialogues[50].cut&&S.dialogues[52].cut&&!S.dialogues[49].cut&&!S.dialogues[51].cut"),'créateur : coupes conservées après édition (50, 52)')
    A.evaluate("openPartage()")
    A.screenshot(path='/tmp/italiennes-troupe-partage.png',full_page=True)
    A.click('#btn-push-version'); wait(A,"troupeMeta().playVersion===2")
    check(get(f'sessions/{code}/playVersion')==2,'version 2 publiée')
    check(get(f'sessions/{code}/notes/48/uidB') is not None and get(f'sessions/{code}/notes/47') is None,'note partagée rattachée 47 → 48 par le créateur')

    # ── Membre : prévenu en direct
    wait(B,"!!document.getElementById('troupe-update')",5000)
    check(True,'membre prévenu en direct (bandeau)')
    # ... et à la réouverture de l'app
    B.reload(); wait(B,"typeof FB!=='undefined'&&FB&&S.plays.length>0")
    B.click('.play-card'); wait(B,"S.play&&S.play.id==='%s'"%PLAY)
    B.wait_for_timeout(600); B.evaluate("selectRole('ROSALIE');closeRoleLayer()")
    wait(B,"!!document.getElementById('troupe-update')",5000)
    check(True,"membre prévenu à la réouverture de l'app")
    B.evaluate("jumpLine(45)")  # position d'avant (la réouverture repart du rôle par défaut)
    B.wait_for_timeout(300); B.screenshot(path='/tmp/italiennes-troupe-bandeau.png')
    B.click('#troupe-update-ok'); wait(B,"S.play.sessionVersion===2")
    st=B.evaluate("({notes:Object.keys(S.notes).map(Number).sort((a,b)=>a-b),bm:[...S.bookmarks],li:S.lineIdx,roles:S.myRoles,cuts:S.dialogues.map((d,i)=>d.cut?i:-1).filter(i=>i>=0),n:S.dialogues.length,t11:S.dialogues[11].text,t61:S.dialogues[61].text})")
    print('   état membre :',st)
    check(st['notes']==[11,48,61],'notes rattachées 10→11, 47→48, 60→61 ; note de la réplique réécrite abandonnée')
    check(st['bm']==[41],'marque-page 40 → 41')
    check(st['li']==46,'progression 45 → 46')
    check(st['roles']==['ROSALIE'],'rôle choisi conservé')
    check(st['cuts']==[50,52],'coupes reçues (50, 52)')
    check(oldD[10].split('|',1)[1]==st['t11'] and oldD[60].split('|',1)[1]==st['t61'],'textes des répliques annotées identiques')
    check(B.evaluate("document.querySelectorAll('#sl-50.is-cut,#sl-52.is-cut').length")==2,'coupes affichées barrées')

    # Lecture enchaînée : TTS simulé
    B.evaluate("""window.__said=[];TTS.speakRole=(text,role,o)=>{__said.push(S.lineIdx);setTimeout(()=>o&&o.onend&&o.onend(),20);};TTS.stop=()=>{};
                  S.myLineBehavior='chain';S.reduceListening=false;jumpLine(48);startPlay();""")
    B.wait_for_timeout(2500); B.evaluate("stopAll()")
    said=B.evaluate("__said")
    print('   lu :',said[:8])
    check(said[:4]==[48,49,51,53] and 50 not in said and 52 not in said,'lecture enchaînée saute 50 et 52')
    # Quiz / fil rouge / lettres / aléatoire
    B.evaluate("openQuiz()")
    q=B.evaluate("QZ.lines.map(d=>d.dIdx)")
    check(50 not in q and 52 not in q and len(q)>0,f'quiz sans les coupes ({len(q)} répliques ROSALIE)')
    B.evaluate("showScreen('play')")
    B.evaluate("openFilRouge()")
    check(B.evaluate("![...document.querySelectorAll('.fil-line')].some(e=>e.getAttribute('onclick').includes('(50)'))"),'fil rouge sans la coupe 50')
    B.evaluate("showScreen('play');jeuStart()")
    check(B.evaluate("!JEU.lines.some(d=>d.cut)"),'jeu des lettres sans les coupes')
    B.evaluate("JEU.active=false;showScreen('play')")
    check(B.evaluate("(()=>{for(let i=0;i<300;i++){jumpRandom();if(S.dialogues[S.lineIdx].cut)return false;}return true;})()"),'aléatoire ne tombe jamais sur une coupe')
    B.evaluate("S.lineIdx=49;navigate(1)")
    check(B.evaluate("S.lineIdx")==51,'navigation : 49 → 51 (saute 50)')
    # Réglage « Afficher les coupes »
    B.evaluate("setShowCuts(false)")
    check(B.evaluate("!document.getElementById('sl-50')&&!!document.getElementById('sl-51')"),'coupes cachées quand le réglage est off')
    B.evaluate("setShowCuts(true)")
    # membre ne peut pas couper
    B.evaluate("showLineMenu(30)")
    check(B.evaluate("!document.getElementById('line-menu-cut')"),'membre : pas de bouton Couper')
    B.evaluate("$('line-menu')?.remove()")

    # ── Créateur : voit la note partagée du membre
    A.evaluate("showScreen('play')")
    wait(A,"!!document.querySelector('#sl-48 .shared-note')",5000)
    sn=A.inner_text('#sl-48 .shared-note')
    check('ROSALIE' in sn and 'jardin' in sn,f'créateur voit la note partagée : {sn!r}')
    A.evaluate("jumpLine(49)"); A.wait_for_timeout(1200)
    A.screenshot(path='/tmp/italiennes-troupe-createur.png')
    B.evaluate("jumpLine(48)"); B.wait_for_timeout(1200)
    B.evaluate("openNote(48)"); B.wait_for_timeout(200)
    B.screenshot(path='/tmp/italiennes-troupe-membre-note.png')
    B.evaluate("closeNote()")
    # Hors session : case grisée
    ctxC,C=make_ctx(br,'uidC',errors,'C')
    C.goto(BASE); C.wait_for_timeout(800); commun.injecter_sync(C); wait(C,"typeof FB!=='undefined'&&FB&&S.plays.length>0")
    C.click('.play-card'); wait(C,"S.play"); C.wait_for_timeout(600); C.evaluate("closeRoleLayer();openNote(3)")
    check(C.evaluate("document.getElementById('note-share').disabled"),'sans session : case grisée — '+C.inner_text('#note-share-hint'))
    C.screenshot(path='/tmp/italiennes-troupe-sans-session.png')
    br.close()
print('DENIED:',DENIED)
print('pageerrors:',errors)
print('ÉCHECS:',check.fails)
sys.exit(1 if check.fails or errors else 0)
