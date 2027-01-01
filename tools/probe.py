import traceback, asyncio, time, json, sys
from playwright.async_api import async_playwright
U='https://foreclime.com/'
PG=['','#citta','#adesso','#giorni3','#giorni10','#deep','#stagionale','#membro','#ieri','#viaggi','#outdoor','#storico']
async def main():
    async with async_playwright() as p:
        b=await p.webkit.launch(); print('webkit',b.version)
        cx=await b.new_context(**{k:v for k,v in p.devices['iPhone 14'].items() if k!='default_browser_type'},locale='it-IT',timezone_id='Europe/Rome')
        pg=await cx.new_page(); t0=time.time(); R={}; L=[]
        pg.on('pageerror',lambda e:L.append('ERR '+str(e)[:300])); pg.on('console',lambda m:m.type in('error','warning') and L.append(m.type+' '+m.text[:300]))
        pg.on('request',lambda r:R.__setitem__(r,time.time()))
        pg.on('requestfailed',lambda r:L.append('FAIL '+r.url[:140]+' '+str(r.failure)[:80]))
        S=[]
        async def done(r):
            try: s=(await r.sizes())['responseBodySize']
            except Exception: s=-1
            S.append((time.time()-R.get(r,t0),s,r.url[:110],r.resource_type))
        pg.on('requestfinished',lambda r:asyncio.ensure_future(done(r)))
        await pg.add_init_script("""try{localStorage.setItem('lang','"it"');localStorage.setItem('world','"home"');localStorage.setItem('onb','1');localStorage.setItem('installDismissed',String(Date.now()+1e10));localStorage.setItem('tutorialDone','1');localStorage.setItem('place',JSON.stringify({name:'Milano',lat:45.4642,lon:9.19,elev:120,prov:'MI'}))}catch(e){};
window.__long=[];(()=>{let l=performance.now();const f=()=>{const n=performance.now();if(n-l>200)window.__long.push([Math.round(l),Math.round(n-l)]);l=n;requestAnimationFrame(f)};requestAnimationFrame(f)})()""")
        for i,h in enumerate(PG):
          try:
              L.clear(); S.clear(); t=time.time(); await pg.evaluate("window.__long=[]") if i else None
              if i==0: await pg.goto(U,wait_until='commit')
              else: await pg.evaluate("h=>{location.hash=h}",h)
              await pg.wait_for_timeout(14000 if i==0 else 12000)
              q=await asyncio.wait_for(pg.evaluate("""()=>({long:window.__long,n:document.querySelectorAll('img').length,bad:[...document.images].filter(i=>i.complete&&!i.naturalWidth&&i.src).map(i=>i.src.slice(0,120)).slice(0,6),pend:[...document.images].filter(i=>!i.complete).map(i=>i.loading+' '+i.src.slice(0,100)).slice(0,6),cv:[...document.querySelectorAll('canvas')].map(c=>[c.id||c.className,c.width,c.height]).slice(0,12),fcp:(performance.getEntriesByName('first-contentful-paint')[0]||{}).startTime,tx:(document.querySelector('#main')||document.body).innerText.slice(0,70)})"""),25)
              print('\n===',h or 'home','MB',round(sum(max(0,x[1]) for x in S)/1e6,2),'richieste',len(S)); print(json.dumps(q)[:1500])
              for x in sorted(S,key=lambda x:-x[1])[:22 if i==0 else 6]: print('  grande',x[1],round(x[0],1),x[2],x[3])
              for x in L[:12]: print('  ',x)
              await pg.screenshot(path=f'shot/w{i}.png',timeout=20000)
          except Exception as e: print('BLOCCATA',h,repr(e)[:200])
        await b.close()
import os; os.makedirs('shot',exist_ok=True)
asyncio.run(main())
