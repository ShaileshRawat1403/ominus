// OMINUS reference SDK for Node. The Blood runtime is the sole policy and
// journal engine. A local trusted registry explicitly binds allowed handlers.
import {spawn,spawnSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import readline from 'node:readline';

const key=r=>JSON.stringify(['provider','revision','service','verb','effect','contract_id'].map(x=>r[x]??null));
export class OminusError extends Error {}
// Convert data only; the application chooses the run ID and trusted host.
export function workflowFromPack(pack,runId){
 const fields=['contracts','format','name','profile','profile_name','tasks'];
 if(!pack||typeof pack!=='object'||Array.isArray(pack)||!['ominus-workflow-pack-v1','ominus-workflow-pack-v2'].includes(pack.format)||JSON.stringify(Object.keys(pack).sort())!==JSON.stringify(fields))throw new OminusError('unsupported workflow pack');
 if(typeof runId!=='string'||!runId)throw new OminusError('explicit run ID required');
 return structuredClone({schema:pack.format.endsWith("v2")?2:1,run_id:runId,profile:pack.profile,tasks:pack.tasks,contracts:pack.contracts});
}
export class HostRegistry {
  #methods=new Map();
  register(binding,handler){
    let k=key(binding);if(this.#methods.has(k))throw new OminusError('duplicate host method registration');
    if(typeof handler!=='function')throw new TypeError('handler must be callable');
    this.#methods.set(k,handler);
  }
  async perform(req){
    const handler=this.#methods.get(key(req));
    if(!handler)return {outcome:'failed_unchanged',observed:'no exact registered host method'};
    try{
      const r=await handler(structuredClone(req));
      if(!r||!['ok','failed_unchanged','unknown'].includes(r.outcome)||typeof r.observed!=='string')return {outcome:'unknown',observed:'host handler returned malformed settlement'};
      return {outcome:r.outcome,observed:r.observed};
    }catch{return {outcome:'unknown',observed:'host handler raised; effect outcome unknown'};}
  }
}
export class Runtime {
  constructor(binary){this.binary=resolve(binary)}
  #call(args,body){
    const p=spawnSync(this.binary,args.map(String),{input:body===undefined?undefined:JSON.stringify(body),encoding:'utf8',timeout:20000,maxBuffer:8*1024*1024});
    try{return JSON.parse(p.stdout)}catch{throw new OminusError('native runtime did not return a protocol response')}
  }
  compose(target){return this.#call(['request'],{version:1,id:'js-sdk',op:'compose',target,previous:null}).plan}
  reconcile(previous,target){return this.#call(['request'],{version:1,id:'js-sdk',op:'reconcile',target,previous}).change}
  #files(op,objects){const d=mkdtempSync(join(tmpdir(),'ominus-sdk-'));try{const paths=objects.map((obj,i)=>{const p=join(d,`${i}.json`);writeFileSync(p,JSON.stringify(obj));return p});return this.#call([op,...paths])}finally{rmSync(d,{recursive:true,force:true})}}
  plan(workflow){return this.#files('work-plan',[workflow])}
  contractDiff(old,target){return this.#files('contract-diff',[old,target])}
  inspect(journal){return this.#call(['work-inspect',journal])}
  resolve(journal,settlement){const d=mkdtempSync(join(tmpdir(),'ominus-sdk-'));try{const p=join(d,'attestation.json');writeFileSync(p,JSON.stringify(settlement));return this.#call(['work-resolve',journal,p])}finally{rmSync(d,{recursive:true,force:true})}}
  async #drive(args,host,onFrame){
    if(!(host instanceof HostRegistry))throw new TypeError('explicit HostRegistry required');
    const child=spawn(this.binary,args.map(String),{stdio:['pipe','pipe','ignore']});
    const exit=new Promise((resolve,reject)=>{child.once('error',reject);child.once('close',resolve)});
    // Suppress unhandled rejected promises while waiting for readline.
    exit.catch(()=>{});
    const read=readline.createInterface({input:child.stdout,crlfDelay:Infinity});let terminal;
    try{
      for await(const line of read){
        const frame=JSON.parse(line);if(onFrame)await onFrame(frame);
        if(frame.kind==='terminal'){terminal=frame.report;break}
        if(frame.kind!=='effect')throw new OminusError('native preflight rejected workflow or invalid host frame');
        const req=frame.request,result=await host.perform(req);
        const settlement={run_id:req.run_id,ticket:req.ticket,...result};
        await new Promise((resolve,reject)=>child.stdin.write(JSON.stringify(settlement)+'\n',err=>err?reject(err):resolve()));
      }
      child.stdin.end();
      if(!terminal)throw new OminusError('no terminal response; inspect journal before resuming');
      const code=await exit;if((code===0)!==(terminal.status==='committed'))throw new OminusError('inconsistent terminal status');
      return terminal;
    }finally{read.close();if(child.exitCode===null)child.kill();await exit.catch(()=>{})}
  }
  async start(workflow,journal,host,onFrame){const d=mkdtempSync(join(tmpdir(),'ominus-sdk-'));try{const p=join(d,'workflow.json');writeFileSync(p,JSON.stringify(workflow));return await this.#drive(['work-start',p,journal],host,onFrame)}finally{rmSync(d,{recursive:true,force:true})}}
  async resume(journal,host,onFrame){return this.#drive(['work-resume',journal],host,onFrame)}
}
