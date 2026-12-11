import {loadConfig} from "./src/config.ts";
import {openBrowser,waitForSession,readProfile,guard} from "./src/browser.ts";
const cfg=loadConfig();
const context=await openBrowser(cfg,{headless: false});
try{
 const page=context.pages()[0]||await context.newPage();
 await page.goto("https://www.xiaohongshu.com/explore",{waitUntil:"domcontentloaded",timeout:45000});
 const state=await waitForSession(page);
 console.log("Company browser account state:",state);
 if(state!=="authenticated")process.exitCode=2;
 else{
  const a=cfg.accounts.find(a=>a.entityId==="linlee");if(!a)throw Error("Missing configured brand");
  await page.goto(a.profileUrl,{waitUntil:"domcontentloaded",timeout:45000});
  let count=0;
  for(let i=0;i<8;i++){if(await guard(page)!=="ok")break;count=(await readProfile(page)).notes.length;if(count)break;await page.waitForTimeout(1000);}
  if(count)console.log("Company brand profile read successfully; visible notes:",count);
  else{console.log("Company brand profile was not readable");process.exitCode=3}
 }
}finally{await context.close()}
