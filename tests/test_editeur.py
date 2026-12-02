import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import commun
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=commun.CHROME); pg=await (await b.new_context()).new_page()
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.route('**/*',lambda r: r.continue_() if r.request.url.startswith('http://localhost') else r.abort())
        await pg.goto(commun.URL); await pg.wait_for_timeout(1500); await commun.injecter(pg)
        r=await pg.evaluate("""async()=>{await openPlay('orphelins-babouin-bundled');selectRole('ROSALIE');openEditor();await new Promise(r=>setTimeout(r,200));
          await saveEditor();await new Promise(r=>setTimeout(r,900));
          return {roles:S.myRoles,couche:!!document.querySelector('.role-layer.show, #role-layer.show')}}""")
        print('après édition :',r,'| erreurs:',errs); await b.close()
asyncio.run(main())
