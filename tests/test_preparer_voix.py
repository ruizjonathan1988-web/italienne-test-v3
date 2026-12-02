import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import commun
# Le metteur en scène prépare les voix (clé ElevenLabs) ; un autre téléphone, sans clé, les entend.
import asyncio, json, urllib.parse
from playwright.async_api import async_playwright
STOCK={}   # faux Firebase Storage, partagé entre les deux téléphones
MOCK="""(()=>{const st={ref:p=>({put:async(b)=>{const r=await fetch('https://fs.test/put/'+encodeURIComponent(p),{method:'POST',body:b});if(!r.ok)throw new Error('put')},
 getDownloadURL:async()=>{const r=await fetch('https://fs.test/has/'+encodeURIComponent(p));if(!r.ok){const e=new Error('404');e.code='storage/object-not-found';throw e}return 'https://fs.test/get/'+encodeURIComponent(p)},delete:async()=>{}})};
 const db={ref:()=>({set:async()=>{},update:async()=>{},once:async()=>({exists:()=>false,val:()=>null}),on:()=>{},off:()=>{},remove:async()=>{}})};
 window.firebase={apps:[],initializeApp(){this.apps.push(1)},database:()=>db,storage:()=>st,auth:()=>({signInAnonymously:async()=>({user:{uid:'u'+Math.random()}})})};})();"""
EL=[{"voice_id":"elF1","name":"Léa","labels":{"gender":"female"}},{"voice_id":"elM1","name":"Marc","labels":{"gender":"male"}}]
async def telephone(b,cle):
    ctx=await b.new_context(viewport={'width':390,'height':844}); page=await ctx.new_page(); errs=[]; el=[]
    page.on('pageerror',lambda e:errs.append(str(e)[:150]))
    async def route(r):
        u=r.request.url
        if commun.est_local(u): return await r.continue_()
        if 'firebase-app-compat' in u: return await r.fulfill(status=200,body=MOCK,content_type='text/javascript')
        if 'firebasejs' in u: return await r.fulfill(status=200,body='',content_type='text/javascript')
        if u.startswith('https://fs.test/'):
            act,p=u[16:].split('/',1); p=urllib.parse.unquote(p)
            if act=='put': STOCK[p]=r.request.post_data_buffer; return await r.fulfill(status=200,body='ok')
            if act=='has': return await r.fulfill(status=200 if p in STOCK else 404,body='')
            if act=='get': return await r.fulfill(status=200,body=STOCK[p],content_type='audio/mpeg')
        if 'api.elevenlabs.io' in u: el.append(u); return await r.fulfill(status=200,body=commun.MP3,content_type='audio/mpeg')
        await r.abort()
    await page.route('**/*',route)
    await page.goto(commun.URL); await page.wait_for_timeout(2500)
    await page.evaluate("async t=>{const p=parseScript(t,'Préparation','');await DB.put('plays',p);S.plays.unshift(p);await openPlay(p.id);}",commun.SCENE_COURTE)
    if cle: await page.evaluate(f"localStorage.setItem('it.el_key','x');_elVoices={json.dumps(EL)};S.voiceAssignments={{}};TTS.autoAssign(S.play.roles)")
    return page,errs,el
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=commun.CHROME,args=['--autoplay-policy=no-user-gesture-required'])
        A,ea,elA=await telephone(b,True)
        await A.evaluate("prechauffer()"); await A.wait_for_function("!_prechauffing",timeout=60000)
        msg=await A.evaluate("document.getElementById('prechauffe-txt').textContent")
        voix=await A.evaluate("JSON.stringify(S.voiceByPlay)")
        print('A :',msg,'| fichiers partagés :',len(STOCK),'| appels ElevenLabs :',len(elA))
        Bp,eb,elB=await telephone(b,False)
        # B reçoit la pièce comme par une session : la copie porte la distribution du metteur en scène
        partage=await A.evaluate("JSON.stringify({...S.play,voices:_playVoicesSnapshot(S.play),sessionVersion:1})")
        await Bp.evaluate("async j=>{const p=JSON.parse(j);p.id='copie-troupe';await DB.put('plays',p);S.plays.unshift(p);await openPlay(p.id);}",partage)
        r=await Bp.evaluate("""async()=>{let n=0;for(const d of S.dialogues){const b=await audioCacheGet(voiceForRole(d.role)+'||'+d.text);if(b)n++;}return n+'/'+S.dialogues.length}""")
        print('B (sans clé) trouve dans le partage :',r,'| appels ElevenLabs de B :',len(elB))
        print('erreurs :',ea+eb)
        ok=len(STOCK)>0 and r.split('/')[0]==r.split('/')[1] and not elB and not ea and not eb
        print('RESULTAT', 'TOUT OK' if ok else 'ECHEC')
        await b.close()
asyncio.run(main())
