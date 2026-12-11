import {readFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import {gunzipSync} from "node:zlib";
import {createRequire} from "node:module";
const require=createRequire(new URL("../www/package.json",import.meta.url));
const postgres=require("postgres");
const db=postgres({path:"/home/ubuntu/.local/share/auspex-stage-1201/dbsock/.s.PGSQL.39752",database:"auspex_trial_20261203",username:"auspex_app",max:2,onnotice:()=>{}});
const hash=b=>createHash("sha256").update(b).digest("hex");
try{
 const rows=JSON.parse(gunzipSync(await readFile("records/database.json.gz")));
 const entries=JSON.parse(await readFile("records/blob/manifest.json","utf8"));
 await db.begin(async tx=>{
   if((await tx`SELECT 1 FROM company_blob LIMIT 1`).length||(await tx`SELECT 1 FROM auspex_objects LIMIT 1`).length)throw Error("Trial database already has data");
   for(let i=0;i<rows.length;i+=100){
     const chunk = rows.slice(i,i+100);
     const args = ["company_stage"];
     const placeholders = chunk.map(row=>{
       args.push(row.object_key, JSON.stringify(row.payload));
       return "($1,$"+(args.length-1)+"::text,$"+args.length+"::text::json)";
     });
     await tx.unsafe("INSERT INTO auspex_objects(namespace,object_key,payload) VALUES "+placeholders.join(","),args);
   }
   for(const e of entries){
     if(!/^[a-f0-9]{64}$/.test(e.id)||e.id!==hash(e.key))throw Error("Invalid object ID");
     const body=await readFile("records/blob/objects/"+e.id);
     if(hash(body)!==e.sha256||body.length!==e.bytes)throw Error("Invalid Blob digest");
     const type=body.subarray(0,3).equals(Buffer.from([255,216,255]))?"image/jpeg":body.subarray(0,4).toString()==="RIFF"?"image/webp":body[0]===137?"image/png":e.key.endsWith(".json")?"application/json":"application/octet-stream";
     await tx`INSERT INTO company_blob(object_key,body,content_type) VALUES(${e.key},${body},${type})`;
   }
   const actual=await tx`SELECT object_key,payload FROM auspex_objects WHERE namespace='company_stage'`;
   const expected=new Map(rows.map(r=>[r.object_key,hash(JSON.stringify(r.payload))]));
   if(actual.length!==expected.size||actual.some(r=>expected.get(r.object_key)!==hash(JSON.stringify(r.payload))))throw Error("Database row verification failed");
   const blobs=await tx`SELECT object_key,encode(sha256(body),'hex') AS digest FROM company_blob`;
   const digests=new Map(entries.map(e=>[e.key,e.sha256]));
   if(blobs.length!==digests.size||blobs.some(b=>digests.get(b.object_key)!==b.digest))throw Error("Blob verification failed");
   console.log(JSON.stringify({databaseRows:actual.length,blobs:blobs.length,blobBytes:entries.reduce((n,e)=>n+e.bytes,0),verified:true}));
 });
}finally{await db.end()}
