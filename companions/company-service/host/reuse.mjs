import {readFile,access,writeFile,mkdir} from "node:fs/promises";
import {createHash} from "node:crypto";
import {createRequire} from "node:module";
const hash=b=>createHash("sha256").update(b).digest("hex");
const require=createRequire(new URL("../www/package.json",import.meta.url));
const db=require("postgres")({path:"/home/ubuntu/.local/share/auspex-stage-1201/dbsock/.s.PGSQL.39752",database:"auspex_stage",username:"auspex_app",max:1,onnotice:()=>{}});
try{
 const entries=JSON.parse(await readFile("records/blob/manifest.json"));let reused=0;const missing=[];
 for(const e of entries){
  if(e.id!==hash(e.key))throw Error("Invalid manifest entry");
  const dest="records/blob/objects/"+e.id;
  try{await access(dest); continue;}catch{}
  const [row]=await db`SELECT body FROM company_blob WHERE object_key=${e.key}`;
  if(!row||hash(row.body)!==e.sha256){missing.push(e.id);continue;}
  await writeFile(dest,row.body,{mode:0o600});reused++;
 }
 console.log(JSON.stringify({verifiedReused:reused,missing:missing.length}));
 if(missing.length){console.log(JSON.stringify(missing));process.exitCode=2}
}finally{await db.end()}
