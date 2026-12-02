import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import commun
import asyncio, json
from playwright.async_api import async_playwright
MP3=commun.MP3
PLAY="""Scène 1
MARIE : Bonjour Mme Bonnet, entrez donc.
PAUL, furieux, s'écrie : Je ne veux pas la voir !
MARIE (à voix basse) : Tais-toi, elle t'entend.
LE PETIT GARÇON : Maman, j'ai faim.
GRAND-MÈRE : Viens là, mon petit."""
EL_VOICES=[{"voice_id":"elF1","name":"Léa","labels":{"gender":"female","age":"young"}},{"voice_id":"elM1","name":"Marc","labels":{"gender":"male","age":"middle_aged"}},
           {"voice_id":"elF2","name":"Odette","labels":{"gender":"female","age":"old"}},{"voice_id":"elM2","name":"Hugo","labels":{"gender":"male","age":"young"}},{"voice_id":"elF3","name":"Zoé","labels":{"gender":"female","age":"middle_aged"}}]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=commun.CHROME,args=['--autoplay-policy=no-user-gesture-required'])
        ctx=await b.new_context(viewport={'width':390,'height':844})
        await ctx.add_init_script("""window.__ssml=[];window.__ws=[];
          window.SpeechSDK={SpeechConfig:{fromSubscription:()=>({})},SpeechSynthesisOutputFormat:{},ResultReason:{SynthesizingAudioCompleted:1},
            SpeechSynthesizer:function(){this.speakSsmlAsync=(s,ok)=>{window.__ssml.push(s);setTimeout(()=>ok({reason:1,audioData:new ArrayBuffer(10)}),20)};this.close=()=>{}}};
          const sp=speechSynthesis.speak.bind(speechSynthesis);speechSynthesis.speak=u=>{window.__ws.push({t:u.text,v:u.volume,p:u.pitch,r:u.rate});};""")
        page=await ctx.new_page(); errs=[]; bodies=[]
        page.on('pageerror',lambda e: errs.append(str(e)[:200]))
        async def route(r):
            u=r.request.url
            if u.startswith('http://localhost'):
                return await r.continue_()
            if 'api.elevenlabs.io' in u and '/text-to-speech/' in u:
                bodies.append({'url':u,'body':json.loads(r.request.post_data)}); return await r.fulfill(status=200,body=MP3,content_type='audio/mpeg')
            await r.abort()
        await page.route('**/*',route)
        await page.goto(commun.URL); await page.wait_for_timeout(2000)
        E=page.evaluate
        await E("showScreen('import')"); await page.fill('#paste-area',PLAY); await page.fill('#play-title','Voix'); await E("importFromPaste()"); await page.wait_for_timeout(1000)
        print('distribution devinée:',await E("Object.fromEntries(S.play.roles.map(r=>[r.name,getCast(r.name)]))"))
        # --- Web Speech (aucune clé)
        await E("S.voiceAssignments={};S.voiceProfiles={};TTS.autoAssign(S.play.roles)")
        await E("""(async()=>{for(const d of S.dialogues){TTS.speakRole(d.text,d.role,{});await new Promise(r=>setTimeout(r,250));}})()"""); await page.wait_for_timeout(2000)
        print('WEB SPEECH:'); [print('  ',x) for x in await E("__ws")]
        # --- ElevenLabs
        await E(f"localStorage.setItem('it.el_key','x');_elVoices={json.dumps(EL_VOICES)};S.voiceAssignments={{}};TTS.autoAssign(S.play.roles)")
        print('VOIX EL:',await E("Object.fromEntries(S.play.roles.map(r=>[r.name,(_elVoices.find(v=>v.voice_id===voiceForRole(r.name))||{}).name]))"))
        await E("""(async()=>{for(const d of S.dialogues){await new Promise(res=>TTS.speakRole(d.text,d.role,{onend:res}));}})()"""); await page.wait_for_timeout(9000); print("nb requêtes EL:",len(bodies), await E("__ws.length"))
        await E("TTS.stop()")
        print('ELEVENLABS:')
        for x in bodies[:3]: print('  ',x['url'][-45:],json.dumps({k:x['body'][k] for k in x['body'] if k in('text','previous_text','next_text')},ensure_ascii=False), x['body']['voice_settings'])
        # --- Azure
        await E("localStorage.removeItem('it.el_key');_elVoices=[];localStorage.setItem('it.az_key','x');S.voiceAssignments={};TTS.autoAssign(S.play.roles)")
        print('VOIX AZURE:',await E("Object.fromEntries(S.play.roles.map(r=>[r.name,voiceForRole(r.name)]))"))
        await E("""(async()=>{for(const d of S.dialogues.slice(1,3)){TTS.speakRole(d.text,d.role,{});await new Promise(r=>setTimeout(r,400));}})()"""); await page.wait_for_timeout(1500); await E("TTS.stop()")
        print('AZURE SSML:'); [print('  ',' '.join(s.split())) for s in await E("__ssml")]
        # --- UI distribution
        await E("renderVoiceAssign()")
        n=await E("document.querySelectorAll('#voice-assign-list select[data-cast]').length")
        await E("""(()=>{const s=document.querySelector('#voice-assign-list select[data-cast=\"PAUL\"][data-field=\"gender\"]');s.value='F';s.dispatchEvent(new Event('change'))})()""")
        print('UI: menus',n,'| PAUL passé en Femme →',await E("voiceForRole('PAUL')"),await E("getCast('PAUL')"))
        print('erreurs:',errs)
        await b.close()
asyncio.run(main())
