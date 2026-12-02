import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import commun
import asyncio, json, sys
from playwright.async_api import async_playwright
MP3=commun.MP3
PLAY=commun.SCENE_COURTE
MOCK="""
(()=>{const store={};const get=p=>p.split('/').filter(Boolean).reduce((o,k)=>o==null?undefined:o[k],store);
const setp=(p,v)=>{const ks=p.split('/').filter(Boolean);let o=store;ks.slice(0,-1).forEach(k=>{o[k]=o[k]||{};o=o[k]});if(v===null)delete o[ks.at(-1)];else o[ks.at(-1)]=JSON.parse(JSON.stringify(v));};
const snap=v=>({exists:()=>v!==undefined&&v!==null,val:()=>v===undefined?null:JSON.parse(JSON.stringify(v))});
const ref=p=>({set:async v=>setp(p,v),update:async v=>Object.entries(v).forEach(([k,x])=>setp(p+'/'+k,x)),once:async()=>snap(get(p)),on:(e,cb)=>cb(snap(get(p))),off:()=>{},remove:async()=>setp(p,null)});
window.__store=store;window.__uid='anon_A';
window.firebase={apps:[],initializeApp(){this.apps.push(1)},database:()=>({ref}),storage:()=>({ref:()=>({put:async()=>{},getDownloadURL:async()=>'x',delete:async()=>{}})}),
 auth:()=>({signInAnonymously:async()=>({user:{uid:window.__uid}})})};})();
"""
res={}
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=commun.CHROME,args=['--autoplay-policy=no-user-gesture-required'])
        ctx=await b.new_context(viewport={'width':390,'height':844})
        await ctx.add_init_script("window.__auds=[];const _A=window.Audio;window.Audio=function(...a){const x=new _A(...a);window.__auds.push(x);return x};window.Audio.prototype=_A.prototype;window.__ac=0;const AC=window.AudioContext;window.AudioContext=function(...a){window.__ac++;return new AC(...a)};")
        page=await ctx.new_page()
        errs=[]
        page.on('pageerror',lambda e: errs.append(str(e)[:200]))
        async def route(r):
            u=r.request.url
            if u.startswith('http://localhost'): return await r.continue_()
            if 'tts_cache' in u: await asyncio.sleep(0.8); return await r.fulfill(status=200,body=MP3,content_type='audio/mpeg')
            if 'firebase' in u and u.endswith('.js'): return await r.fulfill(status=200,body=MOCK if 'app-compat' in u else '',content_type='text/javascript')
            await r.abort()
        await page.route('**/*',route)
        await page.goto(commun.URL); await page.wait_for_timeout(2500); await commun.injecter(page)
        E=page.evaluate
        res['titre']=await page.title()
        res['piece_reference']=await E("(()=>{const p=S.plays.find(p=>p.id==='orphelins-babouin-bundled');return p&&{rep:p.lines.filter(l=>l.type==='dialogue').length,bonnet:p.roles.some(r=>r.name==='Mme BONNET')}})()")
        res['fb_uid_auth']=await E("FB_UID")
        # import + modes
        await E("showScreen('import')"); await page.fill('#paste-area',PLAY); await page.fill('#play-title','Test')
        await E("importFromPaste()"); await page.wait_for_timeout(1200)
        res['roles_import']=await E("S.play.roles.map(r=>r.name)")
        await E("selectRole('PAUL')")
        res['paul_lignes']=await E("S.dialogues.filter(d=>isMyLine(d.role)).length")
        for m in ['lecture','masquer','blanc','karaoke','tts','souffleur','amorce','aleatoire']:
            await E(f"setMode('{m}')"); await E("typeof nextLine=='function'&&nextLine()"); await E("togglePlay()"); await page.wait_for_timeout(700); await E("stopAll()")
        for fn in ['openQuiz()','openLettres()','openFilRouge()','openEditor()','openPartage()','openEnregistrements()']:
            try: await E(fn); await page.wait_for_timeout(400)
            except Exception as e: errs.append(fn+' '+str(e)[:100])
        await E("showScreen('play')")
        # sharing between two devices
        await E("generateSessionCode()"); await page.wait_for_timeout(500)
        code=await E("localStorage.getItem('it.session_code')")
        res['code']=code
        res['join']=await E("""async()=>{const id=S.play.id;
          // appareil B : autre identité, n'a pas la pièce
          FB_UID='anon_B';S.plays=S.plays.filter(p=>p.id!==id);await DB.del?.('plays',id).catch?.(()=>{});
          window.confirm=()=>true;document.body.insertAdjacentHTML('beforeend','<input id=join-code-input>');
          document.querySelectorAll('#join-code-input').forEach(e=>e.value=%s);
          await joinSession();await new Promise(r=>setTimeout(r,1500));
          return {recue:S.plays.some(p=>p.id===id),membres:Object.keys(__store.sessions[%s].members||{})}}"""%(json.dumps(code),json.dumps(code)))
        res['collision']=await E("""async()=>{FB_UID='anon_C';const c=%s;const ok=await fbCreateSession(c,'x');return {ecrase:!ok?false:true,createur:__store.sessions[c].createdBy}}"""%json.dumps(code))
        # audio
        res['race']=await E("""async()=>{__auds.length=0;TTS.speak('Premiere','v1');await new Promise(r=>setTimeout(r,100));TTS.speak('Deuxieme','v1');await new Promise(r=>setTimeout(r,1100));
           return 'audios en lecture simultanée: '+__auds.filter(a=>!a.paused&&!a.ended).length}""")
        res['audioctx_30']=await E("""async()=>{const a0=__ac;for(let i=0;i<30;i++){await new Promise(res=>TTS.speak('l'+i,'v1',{onend:res}))}return __ac-a0}""")
        res['stopReco']=await E("typeof stopReco")
        try: await E("stopRecording()"); res['stopRecording']='ok'
        except Exception as e: res['stopRecording']=str(e)[:80]
        res['xss']=await E("""async()=>{const t=parseScript('A : x','<img src=x onerror="window.__x=1">','');await DB.put('plays',t);S.plays.unshift(t);await openPlay(t.id);renderLibrary();await new Promise(r=>setTimeout(r,600));return !!window.__x}""")
        res['sw']=await E("navigator.serviceWorker.getRegistration().then(r=>!!r)")
        await page.wait_for_timeout(1500)
        await ctx.set_offline(True)
        try: await page.reload(timeout=8000); res['offline_reload']=await page.title()
        except Exception as e: res['offline_reload']='ECHEC '+str(e)[:60]
        res['pageerrors']=errs
        print(json.dumps(res,ensure_ascii=False,indent=1))
        await b.close()
asyncio.run(main())
