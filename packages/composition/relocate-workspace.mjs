// Run only while DSH/WebView/backend writers are stopped. Uses Node standard library only.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {zstdCompressSync,zstdDecompressSync} from 'node:zlib';
import {createHash,randomUUID} from 'node:crypto';

const args=process.argv.slice(2),option=name=>{const i=args.indexOf(name);return i<0?undefined:args[i+1]};
const product=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..');
const home=path.resolve(option('--home')||path.join(product,'app/data/dsh-home'));
const from=option('--from'),to=option('--to'),mode=option('--mode')||'exact';
if(!from||!to||!path.isAbsolute(from)||!path.isAbsolute(to)||!['exact','prefix'].includes(mode))throw Error('Usage: node relocate-workspace.mjs --home <dsh-home> --from <absolute-old> --to <absolute-new> [--mode exact|prefix] [--dry-run] [--report <json>]');
const sessions=path.join(home,'sessions'),oldPath=path.resolve(from),newPath=path.resolve(to),dry=args.includes('--dry-run');
function mapped(value){
 if(typeof value!=='string'||!path.isAbsolute(value))return value;
 const resolved=path.resolve(value),relative=path.relative(oldPath,resolved);
 if(mode==='exact')return relative===''?newPath:value;
 return relative===''||(!relative.startsWith('..'+path.sep)&&relative!=='..'&&!path.isAbsolute(relative))?path.join(newPath,relative):value;
}
function segment(raw){
 if(raw==='.')return '~002E';if(raw==='..')return '~002E~002E';
 let out='';for(let i=0;i<raw.length;i++){const ch=raw[i];out+=ch!=='~'&&/^[A-Za-z0-9._-]$/.test(ch)?ch:'~'+raw.charCodeAt(i).toString(16).toUpperCase().padStart(4,'0')}return out;
}
function projectKey(cwd){
 let readable='',separator=false;
 for(let i=0;i<cwd.length;i++){
  const ch=cwd[i];if(ch==='/'||ch==='\\'||ch===':'){if(!separator)readable+='-';separator=true}
  else if(ch!=='~'&&/^[A-Za-z0-9._-]$/.test(ch)){readable+=ch;separator=false}
  else{readable+='~'+cwd.charCodeAt(i).toString(16).toUpperCase().padStart(4,'0');separator=false}
 }
 return '--'+(readable.replace(/^-+/,'')||'root').slice(0,251)+'--';
}
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const decode=(name,bytes)=>name.endsWith('.zstd')?zstdDecompressSync(bytes):bytes;
const encode=(name,bytes)=>name.endsWith('.zstd')?zstdCompressSync(bytes):bytes;
const folders=p=>fs.existsSync(p)?fs.readdirSync(p,{withFileTypes:true}).filter(x=>x.isDirectory()).map(x=>path.join(p,x.name)):[];
const seen=new Map(),plans=[],counts={log_generations:0,unique_sessions:0,matched_sessions:0,changed_generations:0,unchanged_external_sessions:0};
for(const project of folders(sessions))for(const dir of folders(project)){
 const entries=[];let id,cwd,next;
 for(const name of fs.readdirSync(dir).filter(n=>/\.jsonl(?:\.zstd)?$/.test(n))){
  const packed=fs.readFileSync(path.join(dir,name)),bytes=decode(name,packed),cut=bytes.indexOf(10);
  const header=JSON.parse(bytes.subarray(0,cut<0?bytes.length:cut).toString('utf8'));
  if(!header.id||(header.cwd!==undefined&&typeof header.cwd!=='string'))throw Error('Unsupported/missing session identity; migration refused');
  if(path.basename(project)!==(header.cwd===undefined?'_no-cwd':projectKey(header.cwd))||path.basename(dir)!==segment(header.id))throw Error('Stored session physical key differs from header before migration');
  if(id&&(id!==header.id||cwd!==header.cwd))throw Error('Session generations disagree on identity');
  id=header.id;cwd=header.cwd;next=mapped(cwd);counts.log_generations++;
  if(next!==cwd){
   const body=cut<0?Buffer.alloc(0):bytes.subarray(cut+1),newHeader={...header,cwd:next};
   const updated=Buffer.concat([Buffer.from(JSON.stringify(newHeader)+'\n'),body]);
   if(digest(body)!==digest(updated.subarray(updated.indexOf(10)+1)))throw Error('Event bytes changed unexpectedly');
   entries.push({name,packed:encode(name,updated),body_sha256:digest(body),header:newHeader});counts.changed_generations++;
  }
 }
 if(!id)continue;
 if(seen.has(id)&&seen.get(id)!==dir)throw Error('Duplicate session id across directories before migration');seen.set(id,dir);
 if(next!==cwd){
  const dest=path.join(sessions,projectKey(next),segment(id));
  if(fs.existsSync(dest)&&dest!==dir)throw Error('Destination session directory already exists; will not merge/duplicate');
  plans.push({dir,dest,entries});counts.matched_sessions++;
 }else counts.unchanged_external_sessions++;
}
counts.unique_sessions=seen.size;
if(!dry)for(const plan of plans){
 const stage=path.join(home,'.relocate-stage-'+randomUUID()),backup=path.join(home,'.relocate-original-'+randomUUID());let moved=false,installed=false;
 try{
  fs.cpSync(plan.dir,stage,{recursive:true,preserveTimestamps:true});
  for(const e of plan.entries){
   fs.writeFileSync(path.join(stage,e.name),e.packed);
   const check=decode(e.name,fs.readFileSync(path.join(stage,e.name))),cut=check.indexOf(10);
   if(JSON.stringify(JSON.parse(check.subarray(0,cut).toString('utf8')))!==JSON.stringify(e.header)||digest(check.subarray(cut+1))!==e.body_sha256)throw Error('Staged session verification failed');
  }
  fs.mkdirSync(path.dirname(plan.dest),{recursive:true});
  fs.renameSync(plan.dir,backup);moved=true;
  fs.renameSync(stage,plan.dest);installed=true;
  fs.rmSync(backup,{recursive:true});
 }catch(error){
  if(installed)fs.rmSync(plan.dest,{recursive:true});
  if(moved&&fs.existsSync(backup))fs.renameSync(backup,plan.dir);
  if(fs.existsSync(stage))fs.rmSync(stage,{recursive:true});throw error;
 }
}
let workspace_paths_changed=0,portable_pointer_changed=false;
const registry=path.join(home,'storages/workspace.json');
if(fs.existsSync(registry)){
 const value=JSON.parse(fs.readFileSync(registry,'utf8'));
 for(const record of Object.values(value.tables?.workspaces||{})){const next=mapped(record.path);if(next!==record.path){record.path=next;workspace_paths_changed++}}
 if(!dry&&workspace_paths_changed){fs.writeFileSync(registry+'.relocate-new',JSON.stringify(value,null,2));fs.renameSync(registry+'.relocate-new',registry)}
}
const pointer=path.join(path.dirname(home),'portable-workspace.txt');
if(fs.existsSync(pointer)){const value=fs.readFileSync(pointer,'utf8').trim(),next=mapped(value);if(next!==value){portable_pointer_changed=true;if(!dry)fs.writeFileSync(pointer,next)}}
const result={passed:true,dry_run:dry,mode,...counts,workspace_paths_changed,portable_pointer_changed,event_bytes_preserved:true,external_cwds_unchanged:true,duplicate_ids_created:0};
if(option('--report'))fs.writeFileSync(path.resolve(option('--report')),JSON.stringify(result,null,2));
process.stdout.write(JSON.stringify(result)+'\n');
