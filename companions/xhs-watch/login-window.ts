import { loadConfig } from './src/config.ts';
import { openBrowser, waitForSession } from './src/browser.ts';

const cfg = loadConfig(undefined, { ...process.env });
const ctx = await openBrowser(cfg, { headless:false });
try {
  const page = ctx.pages()[0] || await ctx.newPage();
  await page.goto(cfg.homeUrl, { waitUntil:'domcontentloaded', timeout:45000 });
  const state = await waitForSession(page);
  if (state === 'blocked') throw Error('PLATFORM_VERIFICATION');
  if (state !== 'authenticated') {
    async function viewState() {
      return page.evaluate(() => {
        const visible = (el:Element) => el.getBoundingClientRect().width > 0 && el.getBoundingClientRect().height > 0 && getComputedStyle(el).visibility !== 'hidden';
        const text = document.body.innerText.replace(/\s+/g,'');
        const dialogs = [...document.querySelectorAll('.login-container,.login-modal,[role="dialog"],[class*="login-container"]')].filter(visible);
        const qr = [...document.querySelectorAll('img,canvas')].some(el => visible(el) && (/qr.?code|scan.?code/i.test(el.className+' '+el.parentElement?.className) || (el.tagName==='CANVAS' && dialogs.some(d=>d.contains(el)))));
        return { qr, mobile:/手机上确认|手机上点击确认|扫码成功|等待确认/.test(text),
          expired:/二维码已(过期|失效)|点击刷新二维码/.test(text),
          account:[...document.querySelectorAll('a[href*="/user/profile/"]')].some(el=>visible(el)&&el.textContent?.trim()==='我'),
          scanText:/扫码登录|小红书[Aa][Pp][Pp]扫码|打开小红书.*扫一扫/.test(text),
          dialog:dialogs.length>0 };
      });
    }
    if (!(await viewState()).qr) {
      const button = page.getByText('登录', {exact:true}).filter({visible:true}).first();
      await button.click({timeout:8000});
    }
    let previous='',ready=false,announced=false;
    const until = Date.now()+25*60000;
    let lastRenewal=0;
    while (Date.now()<until) {
      const current=await waitForSession(page, {timeoutMs:3500, settleMs:900});
      if (current==='blocked') throw Error('PLATFORM_VERIFICATION');
      if (current==='authenticated') { ready=true; break; }
      const view=await viewState();
      const summary=JSON.stringify(view);
      if(summary!==previous){console.log('Official login window',summary);previous=summary;}
      if (view.qr && (view.dialog || view.scanText) && !announced) {console.log('VERIFIED_LOGIN_QR_VISIBLE');announced=true;}
      if (view.expired && Date.now()-lastRenewal>60000) {
        const renew=page.getByText(/^(点击刷新(二维码)?|刷新二维码|重新获取二维码|刷新)$/).filter({visible:true}).first();
        if (await renew.isVisible()) { await renew.click({timeout:3000}); lastRenewal=Date.now(); }
      }
      await page.waitForTimeout(1000);
    }
    if (!ready) throw Error('LOGIN_WINDOW_EXPIRED');
  }
  console.log('INTERACTIVE_SIGNIN_OBSERVED');
} finally { await ctx.close(); }
