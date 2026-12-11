import {readFile,writeFile,rename,chmod} from "node:fs/promises";
import {createRequire} from "node:module";
const require=createRequire(process.cwd()+"/www/package.json");
const sql=require("postgres")({path:"/home/ubuntu/.local/share/auspex-stage-1201/dbsock/.s.PGSQL.39752",database:"auspex_trial_20261203",username:"auspex_app",max:1,onnotice:()=>{}});
try{
 const chunks=[];for await(const chunk of process.stdin)chunks.push(chunk);
 const {selected,studio}=JSON.parse(Buffer.concat(chunks).toString("utf8"));
 const allow=new Set(["RBB_KEY","RBB_MODEL","RBB_UPSTREAM","RBB_SEARCH_KEY","TAVILY_API_KEY","SEARCH_API_KEY","TAVILY_PROJECT","RBB_VISION_KEY","RBB_VISION_MODEL","RBB_VISION_UPSTREAM","RBB_DAILY_LIMIT","RBB_INGEST_DAILY_LIMIT","AUSPEX_UNPRICED_CALL_CNY"]);
 const entries=Object.entries(selected);
 if(entries.some(([k,v])=>!allow.has(k)||typeof v!=="string"||/[\r\n\x00]/.test(v)))throw Error("Provider field validation failed");
 const path="state/service.env";const current=await readFile(path,"utf8");
 const preserved=current.split("\n").filter(x=>x&&!allow.has(x.split("=")[0]));
 for(const [k,v] of entries)preserved.push(k+'="'+v.replaceAll("\\","\\\\").replaceAll('"','\\"')+'"');
 await writeFile(path+".next",preserved.join("\n")+"\n",{mode:0o600});await chmod(path+".next",0o600);
 if(!studio?.key || !studio.revision)throw Error("Studio configuration is incomplete");
 await sql.begin(async t=>{
   const [r]=await t`SELECT payload FROM auspex_objects WHERE namespace='company_stage' AND object_key='collection-v1/_studio/settings.json' FOR UPDATE`;
   if(!r||r.payload.revision!==studio.revision||r.payload.baseUrl!==studio.baseUrl)throw Error("Studio destination configuration mismatch");
   const value=JSON.stringify({...r.payload,key:studio.key});
   await t.unsafe("UPDATE auspex_objects SET payload=$1::text::json WHERE namespace='company_stage' AND object_key='collection-v1/_studio/settings.json'",[value]);
 });
 await rename(path+".next",path);
 console.log("Company provider configuration written; studio revision matched.");
}catch{console.error("Company provider configuration not confirmed.");process.exitCode=1}finally{await sql.end()}
