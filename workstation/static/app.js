const $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
let boot, selectedProfile='Local', target, plan, selected='', runState, current='compose', busy=false;
const fmt=n=>new Intl.NumberFormat().format(n);
let toastTimer;
function toast(message){$('toast').textContent=message;$('toast').classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.remove('visible'),3200)}
async function api(path,data){const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-OMINUS-Token':boot.token},body:JSON.stringify(data)});const j=await r.json();if(!r.ok)throw new Error(j.error||'Native operation failed');return j;}
function switchView(name){current=name;$('composition').hidden=name!=='compose';$('contracts').hidden=name!=='contracts';$('lab').hidden=name!=='lab';$('current-title').textContent=name==='compose'?'Composition':name==='contracts'?'Method contracts':'Execution lab';['compose','contracts','lab'].forEach(v=>{$('nav-'+v).classList.toggle('active',v===name);$('side-'+v).classList.toggle('selected',v===name)});if(name==='compose')requestAnimationFrame(drawEdges)}
function pills(parent,values){if(!values?.length){parent.append(el('span','None','muted'));return;}for(const v of values)parent.append(el('span',v,'pill'))}
function field(dl,label,values){dl.append(el('dt',label));const dd=el('dd');if(Array.isArray(values))pills(dd,values);else dd.textContent=String(values??'—');dl.append(dd)}
function selectProfile(name){selectedProfile=name;target=structuredClone(boot.profiles[name]);$('manifest').value=JSON.stringify(target,null,2);$('profile-select').value=name;document.querySelectorAll('[data-profile]').forEach(e=>e.classList.toggle('selected',e.dataset.profile===name));selected='';$('change').textContent='Baseline: Local profile. Preview restart cut without changing processes.';validate()}
function errorDisplay(msg){toast(msg)}
async function validate(){
 try{
   target=JSON.parse($('manifest').value);$('validate').disabled=true;plan=await api('compose',{target});
   $('profile-name').textContent=selectedProfile;
   $('node-count').textContent=fmt(target.plugins.length);$('binding-count').textContent=fmt(plan.bindings.length);
   $('verdict').textContent=plan.ok?'Verified':'Refused';$('verdict').className=plan.ok?'green':'danger';
   $('graph-tag').textContent=plan.ok?'VALID COMPOSITION':'COMPOSITION BLOCKED';
   $('graph-footer').replaceChildren(el('span','','status-dot'),el('span',plan.ok?'Native preflight accepted declared manifest':'Native preflight rejected configuration'));
   $('graph-footer').firstChild.style.background=plan.ok?'var(--green)':'var(--red)';
   const defaultId=plan.ok?plan.nodes[0]?.id:plan.errors[0]?.subject;
   if(!target.plugins.find(p=>p.id===selected))selected=defaultId||'';
   renderGraph();renderInspector();
 }catch(e){errorDisplay(e.message)}finally{$('validate').disabled=false}
}
function renderGraph(){
 const graph=$('graph');graph.replaceChildren();
 let ids=target.plugins.map(p=>p.id);
 const bindings=plan.ok?plan.bindings:target.plugins.flatMap(p=>p.dependencies.flatMap(s=>target.plugins.filter(q=>q.provides.includes(s)).map(q=>({consumer:p.id,provider:q.id,service:s}))));
 const layers=new Map();if(plan.ok){for(const n of plan.nodes){const deps=bindings.filter(b=>b.consumer===n.id);layers.set(n.id,deps.length?1+Math.max(...deps.map(b=>layers.get(b.provider)||0)):0)}}
 else{ids.forEach((id,i)=>layers.set(id,i%2))}
 if(!ids.length){const d=el('div',undefined,'empty');d.append(el('span','O−'),el('h3','Minimal runtime'),el('p','No enabled plugins or effects.'));graph.append(d);return}
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('class','graphsvg');svg.setAttribute('aria-hidden','true');graph.append(svg);
 for(let l=0;l<=Math.max(...layers.values());l++){
  const row=el('div',undefined,'graphrow');
  for(const id of ids.filter(id=>layers.get(id)===l).sort()){
   const p=target.plugins.find(p=>p.id===id),b=el('button',undefined,'graphnode'+(id===selected?' active':''));
   b.dataset.node=id;b.setAttribute('aria-label','Inspect '+id);
   b.append(el('span',p.provides.length?'PROVIDER':'COMPONENT','tag'),el('strong',id),el('small',p.provides.join(' · ')||'rev '+p.revision));b.onclick=()=>{selected=id;document.querySelectorAll('.graphnode').forEach(n=>n.classList.toggle('active',n.dataset.node===id));renderInspector()};row.append(b)
  } graph.append(row);
 }
 graph._bindings=bindings;requestAnimationFrame(drawEdges);
}
function drawEdges(){
 const graph=$('graph'),svg=graph.querySelector('svg');if(!svg)return;
 svg.replaceChildren();const base=graph.getBoundingClientRect(),nodes=[...graph.querySelectorAll('[data-node]')];
 for(const b of graph._bindings||[]){
  const a=nodes.find(n=>n.dataset.node===b.provider),c=nodes.find(n=>n.dataset.node===b.consumer);if(!a||!c)continue;
  const p=a.getBoundingClientRect(),q=c.getBoundingClientRect(),sx=p.left+p.width/2-base.left,sy=p.bottom-base.top,tx=q.left+q.width/2-base.left,ty=q.top-base.top;
  const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d',`M${sx} ${sy} C${sx} ${(sy+ty)/2},${tx} ${(sy+ty)/2},${tx} ${ty}`);path.setAttribute('stroke',plan.ok?'var(--faint)':'var(--red)');path.setAttribute('stroke-width','1.3');path.setAttribute('fill','none');path.setAttribute('stroke-dasharray',plan.ok?'4 4':'2 3');svg.append(path)
 }
}
function renderInspector(){
 const body=$('inspect');body.replaceChildren();
 if(!plan.ok){
  const d=plan.errors[0],box=el('div',undefined,'witness');box.append(el('h3',d.code.replaceAll('_',' ')),el('p',d.detail));
  if(d.path.length)box.append(el('pre',d.path.join(' → ')));body.append(box)
 }
 const p=target.plugins.find(p=>p.id===selected);if(!p){body.append(el('p','No selected component.','muted'));return}
 const n=plan.nodes.find(n=>n.id===p.id);
 body.append(el('h3',p.id),el('span','REVISION '+p.revision,'tag'));
 const dl=el('dl');field(dl,'Provides',p.provides);field(dl,'Requires',p.dependencies);field(dl,'Direct effects',p.effects);field(dl,'Granted ceiling',p.ceiling);field(dl,'Inherited authority',(n?.authority||[]).map(e=>e.effect+' • '+e.path.join(' → ')));body.append(dl)
}
async function compare(){try{const change=await api('reconcile',{previous:boot.baseline,target:JSON.parse($('manifest').value)}),body=$('change');body.replaceChildren();if(!change.ok){body.append(el('span','Refused: '+change.errors[0].code,'danger'));return}for(const [label,items] of [['Stop',change.stop],['Start',change.start],['Keep',change.keep]]){body.append(el('b',label+' '));pills(body,items);body.append(el('br'))}}catch(e){errorDisplay(e.message)}}
function renderWorkPlan(p){const w=$('workplan');w.replaceChildren();for(const r of p.requests){const d=el('div',undefined,'workitem');d.append(el('small','OPERATION '+String(r.ticket).padStart(2,'0')),el('strong',r.task),el('small',r.service+' / '+r.verb));w.append(d)}}
async function execute(recover=false){
 if(busy)return;busy=true;$('run').disabled=true;$('recover').disabled=true;
 try{runState=await api(recover?'recover':'run',recover?{id:runState.id}:{mode:$('bad-output').checked?'bad-output':$('fault').checked?'lost':'normal'});renderRun();toast(recover?'Verified receipt; native runtime resumed':'Native operation run finished')}
 catch(e){errorDisplay(e.message)}finally{busy=false;$('run').disabled=false;$('recover').disabled=false}
}
function renderRun(){
 const r=runState.report,records=runState.journal.records;
 $('run-status').textContent=r.status.replaceAll('_',' ');$('run-status').className=r.status==='committed'?'green':r.status==='needs_reconciliation'?'danger':'';
 $('completed').textContent=r.completed+' / '+runState.journal.workflow.tasks.length;$('event-count').textContent=records.length;
 $('recoverbox').hidden=r.status!=='needs_reconciliation';
 const t=$('timeline');t.replaceChildren();
 records.forEach((row,i)=>{
  const b=el('button',undefined,'timelinebutton');b.dataset.outcome=row.settlement?.outcome||'intent';const label=el('div');label.append(el('strong',row.kind==='intent'?'Intent · '+row.request.task:row.kind==='reconciled'?'Reconciled · '+row.request.task:'Settlement · '+row.request.task),el('span',row.settlement?.observed||row.request.service+' / '+row.request.verb));
  b.append(el('span',String(i+1).padStart(2,'0'),'eventnum'),label,el('span',row.settlement?.outcome||'durable','tag'));b.onclick=()=>setRecord(i);t.append(b)
 });if(records.length)setRecord(records.length-1)
}
function setRecord(index){document.querySelectorAll('.timelinebutton').forEach((b,i)=>b.classList.toggle('active',i===index));const row=runState.journal.records[index],d=$('event-inspect');d.replaceChildren(el('h3',row.request.task),el('span',row.kind.toUpperCase(),'tag'));const dl=el('dl');field(dl,'Operation ID',row.request.run_id+':'+row.request.ticket);field(dl,'Provider',row.request.provider+' @ '+row.request.revision);field(dl,'Capability',row.request.effect);field(dl,'Method contract',row.request.contract_id||'No typed contract');field(dl,'Outcome',row.settlement?.outcome||'intent');d.append(dl,el('pre',JSON.stringify(row,null,2)))}
function contractFields(node,c){
 node.replaceChildren();
 for(const m of c.methods){
  node.append(el('h3',m.service+' / '+m.verb),el('span',m.effect,'tag'));
  for(const [label,shape] of [['Input accepts',m.input],['Output promises',m.output]]){
   node.append(el('h4',label,'sectionlabel'));
   if(!shape.fields.length)node.append(el('p','Closed empty object','muted'));
   for(const f of shape.fields){
    const row=el('div',undefined,'contractfield');row.append(el('strong',f.name),el('span',f.kind+(f.kind==='string'?' ≤ '+f.max_bytes+' B':''),'pill'),el('span',f.required?'REQUIRED':'OPTIONAL','tag'));node.append(row)
   }
  }
 }
}
async function checkContracts(){
 try{
  const old=JSON.parse($('old-contract-json').value),target=JSON.parse($('new-contract-json').value);
  const r=await api('contract-diff',{old,target});$('old-version').textContent=old.id;$('new-version').textContent=target.id;$('method-count').textContent=target.methods.length;
  $('contract-verdict').textContent=r.ok?'Compatible':'Breaking change';$('contract-verdict').className=r.ok?'green':'danger';
  contractFields($('old-fields'),old);contractFields($('new-fields'),target);const box=$('contract-results');box.replaceChildren();
  if(r.ok){for(const text of ['Existing input language is preserved','Replacement output language satisfies old callers','Effect identity remains unchanged']){const d=el('p','✓ '+text,'green');box.append(d)}}
  else for(const e of r.errors){const d=el('div',undefined,'contracterror');d.append(el('strong',e.code.replaceAll('_',' ')),el('p',e.subject+' · '+e.detail));box.append(d)}
 }catch(e){errorDisplay(e.message)}
}
(async()=>{
 try{boot=await fetch('/api/bootstrap').then(r=>r.json());$('binary-size').textContent=fmt(boot.binary_bytes)+' bytes';
  for(const name of Object.keys(boot.profiles)){const b=el('button',name,'sidebutton');b.dataset.profile=name;b.onclick=()=>{switchView('compose');selectProfile(name)};$('profile-list').append(b);const opt=el('option',name);opt.value=name;$('profile-select').append(opt)}
  $('profile-select').onchange=e=>selectProfile(e.target.value);$('validate').onclick=validate;$('compare').onclick=compare;
  $('toggle-json').onclick=()=>{$('profile-editor').hidden=!$('profile-editor').hidden;$('toggle-json').textContent=$('profile-editor').hidden?'Edit JSON':'Hide JSON'};
  ['compose','contracts','lab'].forEach(v=>{$('nav-'+v).onclick=()=>switchView(v);$('side-'+v).onclick=()=>switchView(v)});
  $('theme').onclick=()=>{document.documentElement.classList.toggle('light');localStorage.setItem('ominus-theme',document.documentElement.classList.contains('light')?'light':'dark')};
  if(localStorage.getItem('ominus-theme')==='light')document.documentElement.classList.add('light');
  $('old-contract-json').value=JSON.stringify(boot.contracts[0],null,2);$('new-contract-json').value=JSON.stringify(boot.contracts[1],null,2);
  $('verify-contract').onclick=checkContracts;$('swap-contract').onclick=()=>{const old=$('old-contract-json').value;$('old-contract-json').value=$('new-contract-json').value;$('new-contract-json').value=old;checkContracts()};
  $('edit-contracts').onclick=()=>{$('contract-json').hidden=!$('contract-json').hidden;$('edit-contracts').textContent=$('contract-json').hidden?'Edit JSON':'Hide JSON'};
  $('fault').onchange=()=>{if($('fault').checked)$('bad-output').checked=false};$('bad-output').onchange=()=>{if($('bad-output').checked)$('fault').checked=false};
  checkContracts();$('run').onclick=()=>execute();$('recover').onclick=()=>execute(true);$('help').onclick=()=>toast('Compose validates declared profiles. Lab executes only the bundled local SQLite demonstration.');
  $('manifest').addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key==='Enter')validate()});
  window.addEventListener('resize',()=>{if(current==='compose')drawEdges()});
  selectProfile('Local');renderWorkPlan(await api('work-plan',{workflow:boot.workflow}));
 }catch(e){errorDisplay(e.message)}
})();
