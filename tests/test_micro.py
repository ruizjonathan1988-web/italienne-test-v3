import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import commun
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=commun.CHROME); pg=await (await b.new_context()).new_page()
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.add_init_script("""window.SpeechRecognition=class{start(){this._s=1}stop(){const r=[{transcript:'tu es enfin rentré'}];r.isFinal=true;r.length=1;
          this.onresult&&this.onresult({results:[r]});setTimeout(()=>this.onend&&this.onend(),10)}abort(){}}""")
        await pg.route('**/*',lambda r: r.continue_() if r.request.url.startswith('http://localhost') else r.abort())
        await pg.goto(commun.URL); await pg.wait_for_timeout(1500); await commun.injecter(pg)
        r=await pg.evaluate("""async()=>{await openPlay('orphelins-babouin-bundled');let called=null;const o=_micEvaluate;window._micEvaluate=_micEvaluate=(a,c)=>{called=a};
          _pttActive=true;_micStartPTT(S.dialogues[0]);await new Promise(r=>setTimeout(r,50));_pttActive=false;_micStopPTT();await new Promise(r=>setTimeout(r,200));return called}""")
        print('évaluation appelée avec :',r,'| erreurs:',errs); await b.close()
asyncio.run(main())
