import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import commun
# Une voix générée est enregistrée sur le téléphone : la réécouter, même après rechargement, n'appelle plus l'API.
# Vérifie aussi la page de comparaison Gemini / ElevenLabs.
import asyncio, base64, json
from playwright.async_api import async_playwright
EL=[{"voice_id":"elF1","name":"Léa","labels":{"gender":"female"}},{"voice_id":"elM1","name":"Marc","labels":{"gender":"male"}}]
OUVRIR="async()=>{const p=S.plays.find(x=>x.title==='Voix gardées');await openPlay(p.id);}"
LIRE="async()=>{for(const d of S.dialogues)await new Promise(ok=>TTS.speakRole(d.text,d.role,{onend:ok}));}"
ok=True
def verif(nom,cond,detail=''):
    global ok; ok=ok and bool(cond); print('OK  ' if cond else 'ECHEC',nom,detail)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=commun.CHROME,args=['--autoplay-policy=no-user-gesture-required'])
        ctx=await b.new_context(viewport={'width':390,'height':844}); page=await ctx.new_page()
        errs=[]; tts=[]; gem=[]
        page.on('pageerror',lambda e:errs.append(str(e)[:200]))
        async def route(r):
            u=r.request.url
            if commun.est_local(u): return await r.continue_()
            if '/text-to-speech/' in u:
                tts.append(u); await asyncio.sleep(.3); return await r.fulfill(status=200,body=commun.MP3,content_type='audio/mpeg')
            if u.endswith('/v1/voices'): return await r.fulfill(status=200,json={'voices':EL})
            if 'generativelanguage' in u:
                gem.append((u,json.loads(r.request.post_data)))
                return await r.fulfill(status=200,json={'candidates':[{'content':{'parts':[{'inlineData':{'mimeType':'audio/l16','data':base64.b64encode(bytes(4800)).decode()}}]}}]})
            await r.abort()
        await ctx.route('**/*',route)
        # L'extrait de test dure 4 s : lu 16 fois plus vite
        await ctx.add_init_script("const _p=Audio.prototype.play;Audio.prototype.play=function(){if(!this.controls)this.playbackRate=16;return _p.call(this);};")
        E=page.evaluate
        await page.goto(commun.URL); await E("localStorage.setItem('it.el_key','x')")
        await page.reload(); await page.wait_for_function("_elVoices.length===2")
        await E("async t=>{const p=parseScript(t,'Voix gardées','');await DB.put('plays',p);S.plays.unshift(p);await openPlay(p.id);}",commun.SCENE_COURTE)
        n=await E("new Set(S.dialogues.map(d=>voiceForRole(d.role)+d.text)).size")

        # Pause puis ▶ pendant la génération : un seul appel
        await E("()=>{const d=S.dialogues[0];TTS.speakRole(d.text,d.role,{});}"); await page.wait_for_timeout(120)
        await E("()=>{const d=S.dialogues[0];return new Promise(ok=>TTS.speakRole(d.text,d.role,{onend:ok}));}")
        verif('réplique relancée pendant sa génération : un seul appel',len(tts)==1,len(tts))

        await E(LIRE); verif('première lecture : un appel par réplique',len(tts)==n,f'{len(tts)}/{n}')
        await E(LIRE); verif('deuxième lecture : aucun nouvel appel',len(tts)==n,len(tts))
        await page.reload(); await page.wait_for_function("_elVoices.length===2"); await E(OUVRIR)
        await E(LIRE); verif('après rechargement : aucun nouvel appel',len(tts)==n,len(tts))
        await E("updateCacheStatus()"); t=await E("$('cache-status').textContent")
        total=await E("S.dialogues.length"); verif('compteur de la pièce',t.startswith(f'{total}/{total} '),t)
        await E("prechauffer()"); verif('« Enregistrer toutes les voix » ne regénère rien',len(tts)==n,len(tts))
        # Autre voix : elle compte comme non enregistrée
        await E("()=>{Object.keys(S.voiceAssignments).forEach(k=>S.voiceAssignments[k]='autre');return updateCacheStatus();}")
        t=await E("$('cache-status').textContent"); verif('voix changée : compteur à zéro',t.startswith('Aucune voix'),t)
        # Écriture impossible : message
        await E("async()=>{const db=await openAudioDB();db.transaction=()=>{throw new Error('QuotaExceededError')};await audioCachePut('k',new Blob(['x']),false);}")
        t=await E("$('toast').textContent"); verif('voix non enregistrée : message affiché','Voix non enregistrée' in t)

        # Page de comparaison
        tts.clear(); await page.goto(commun.URL.replace('index.html','comparer-voix.html'))
        await page.wait_for_function("document.querySelectorAll('#e-voix option').length===2")
        verif('comparaison : répliques de la pièce proposées',await E("document.querySelectorAll('#replique option').length")==total)
        await page.click('#g-go'); await page.wait_for_selector('#g-etat.err'); t=await page.text_content('#g-etat'); verif('comparaison : sans clé Gemini, message clair','clé Gemini' in t and not gem,t)
        await page.fill('#g-cle','cle-test')
        for tour in range(2):
            for x in 'ge':
                await page.click(f'#{x}-go'); await page.wait_for_function(f"document.getElementById('{x}-etat').className.includes('ok')&&!document.getElementById('{x}-go').disabled")
        verif('comparaison : un appel par service pour deux écoutes',len(gem)==1 and len(tts)==1,(len(gem),len(tts)))
        verif('comparaison : PCM de Gemini lisible',await E("async()=>{const a=document.getElementById('g-audio');for(let i=0;i<40&&!a.duration;i++)await new Promise(r=>setTimeout(r,50));return Math.abs(a.duration-.1)<.02}"))
        verif('comparaison : modèle et voix Gemini','gemini-3.8-flash-tts:generateContent' in gem[0][0] and gem[0][1]['generationConfig']['speechConfig']['voiceConfig']=={'voice':'Kore'})
        verif('comparaison : pas de défilement horizontal',await E("document.documentElement.scrollWidth<=innerWidth"))
        await page.screenshot(path='/tmp/italiennes-comparer.png',full_page=True)
        verif('aucune erreur de page',not errs,errs)
        print('RESULTAT','TOUT OK' if ok else 'ECHEC'); await b.close()
        sys.exit(0 if ok else 1)
asyncio.run(main())
