import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { loadConfig } from './src/config.ts';
import { openBrowser,waitForSession } from './src/browser.ts';
const cfg=loadConfig(undefined,{...process.env});
const ctx=await openBrowser(cfg,{headless:false});
try {
  const page=ctx.pages()[0]||await ctx.newPage();
  await page.goto(cfg.homeUrl,{waitUntil:'domcontentloaded',timeout:45000});
  let shown=false, previous='';
  const until=Date.now()+15*60_000;
  while(Date.now()<until) {
    if(ctx.pages().length!==1) throw Error('OFFICIAL_WINDOW_CHANGED');
    const url=new URL(page.url());
    if(url.protocol!=='https:' || !(url.hostname==='xiaohongshu.com' || url.hostname.endsWith('.xiaohongshu.com'))) throw Error('OFFICIAL_WINDOW_CHANGED');
    const state=await waitForSession(page,{timeoutMs:2500,settleMs:900});
    if(state==='authenticated') {console.log('INTERACTIVE_SIGNIN_OBSERVED');break;}
    if(!shown) {
      const area=await page.evaluate(()=>{
        const border=Math.max(0,Math.floor((window.outerWidth-window.innerWidth)/2));
        const x=Math.max(0,window.screenX+border+4);
        const y=Math.max(0,window.screenY+Math.max(0,window.outerHeight-window.innerHeight-border)+4);
        return {x,y,w:Math.min(window.innerWidth-8,screen.width-x),h:Math.min(window.innerHeight-8,screen.height-y)};
      });
      if(!Object.values(area).every(Number.isInteger) || area.w<400 || area.h<300 || area.x<0 || area.y<0 || area.x+area.w>1400 || area.y+area.h>1000) throw Error('DISPLAY_GEOMETRY_INVALID');
      writeFileSync(join(process.env.RUNTIME_DIRECTORY!,'content-rectangle'),area.w+'x'+area.h+'+'+area.x+'+'+area.y,{mode:0o600});
      shown=true;
    }
    const puzzle=await page.getByText('拖动箭头完成拼图',{exact:false}).first().isVisible().catch(()=>false);
    const label=puzzle?'WAITING_FOR_USER_PUZZLE':state==='login-required'?'OFFICIAL_LOGIN_PAGE':'WAITING_FOR_OFFICIAL_PAGE';
    if(previous!==label){console.log(label);previous=label;}
    await page.waitForTimeout(800);
    if(Date.now()>=until) throw Error('MANUAL_WINDOW_EXPIRED');
  }
  if(await waitForSession(page)!=='authenticated') throw Error('ACCOUNT_NOT_CONFIRMED');
} finally { await ctx.close(); }
