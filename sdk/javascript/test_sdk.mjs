import {Runtime,HostRegistry,workflowFromPack} from './ominus.mjs';
import {readFileSync,writeFileSync,openSync,fsyncSync,closeSync,mkdtempSync,rmSync,readdirSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../../',import.meta.url));
const r=new Runtime(join(root,'bin/ominus')),pack=JSON.parse(readFileSync(join(root,'examples/receipt-workflow-pack.json'),'utf8')),w=workflowFromPack(pack,'javascript-pack-test');
assert.equal(w.run_id,'javascript-pack-test');assert.equal(r.plan(w).requests[0].task,'prepare');
assert.deepEqual(w.tasks,pack.tasks);assert.notEqual(w.tasks,pack.tasks);
assert.throws(()=>workflowFromPack({...pack,journal:{}},'invalid'),/unsupported workflow pack/);
assert.equal(r.plan(w).ok,true);assert.equal(r.compose(w.profile).ok,true);
const d=mkdtempSync(join(tmpdir(),'ominus-js-app-'));
try{
 const host=new HostRegistry();
 host.register({provider:'ledger',revision:'1',service:'ledger@1',verb:'append',effect:'ledger.write',contract_id:'ledger-spec@1'},async request=>{
   // The example application has its own durable receipt implementation, not
   // shared with Python. Only trusted numeric tickets select output filenames.
   assert(Number.isSafeInteger(request.ticket)&&request.ticket>0&&request.ticket<=64);
   const path=join(d,`receipt-${request.ticket}`);const fd=openSync(path,'wx',0o600);
   try{writeFileSync(fd,request.payload);fsyncSync(fd)}finally{closeSync(fd)}
   if(request.ticket===1)throw new Error('lost response after file write');
   return {outcome:'ok',observed:JSON.stringify({receipt:`file:${request.ticket}`})};
 });
 const journal=join(d,'run.journal');let report=await r.start(w,journal,host);
 assert.equal(report.status,'needs_reconciliation');let pending=r.inspect(journal).pending;
 assert.equal(readFileSync(join(d,`receipt-${pending.ticket}`),'utf8'),pending.payload);
 report=r.resolve(journal,{run_id:pending.run_id,ticket:pending.ticket,outcome:'ok',observed:'{"receipt":"file:1"}'});assert.equal(report.completed,1);
 report=await r.resume(journal,host);assert.equal(report.status,'committed');
 assert.equal(readdirSync(d).filter(x=>x.startsWith('receipt-')).length,3);
 report=await r.start(w,join(d,'unregistered.journal'),new HostRegistry());assert.equal(report.status,'failed');
 console.log('JavaScript SDK PASS: native planning, exact registry, real file effect lost response and typed receipt recovery, no duplicates.');
}finally{rmSync(d,{recursive:true,force:true})}
