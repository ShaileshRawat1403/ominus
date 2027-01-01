const $=id=>document.getElementById(id);
const make=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const copy=x=>structuredClone(x), list=s=>s.split(',').map(x=>x.trim()).filter(Boolean);
let draftTab='session',runTab='outcome',hostSelection=null;
let boot,space,view='workflows',draft=null,profile=null,run=null,selectedTask=-1,selectedPlugin=-1,selectedEvent=-1,plan=null,dirty=false,profileDirty=false,profilePlan=null,busy=false,filter='',paletteItems=[],paletteIndex=0,inspectorOpen=true;
function btn(text,fn,cls='button'){const e=make('button',text,cls);e.onclick=fn;return e}
function badge(text,type=''){return make('span',text,'badge '+type)}
function field(label,value,onInput,opts={}){
 const wrap=make('label',undefined,'field'),caption=make('span',label),input=make(opts.area?'textarea':opts.options?'select':'input');
 if(opts.options){for(const o of opts.options){const option=make('option',o.name);option.value=o.value;input.append(option)}}else if(!opts.area){input.type='text'}
 input.value=value??'';if(opts.placeholder)input.placeholder=opts.placeholder;input.setAttribute('aria-label',label);input.oninput=()=>onInput(input.value);wrap.append(caption,input);return wrap
}
async function api(path,body={}){const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-OMINUS-Token':boot.token},body:JSON.stringify(body)});const data=await r.json();if(!r.ok)throw Error(data.error||'Operation failed');return data}
let toastTimer;function toast(s){$('toast').textContent=s;$('toast').classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.remove('visible'),3800)}
function error(e){toast(e.message||String(e))}
function showInspector(open=true){inspectorOpen=open;$('main-grid').classList.toggle('inspector-closed',!open);$('inspector-toggle').setAttribute('aria-expanded',open)}
function inspector(title){$('inspector-title').textContent=title;$('inspect-content').replaceChildren();return $('inspect-content')}
function setCrumbs(...labels){$('breadcrumbs').replaceChildren();labels.forEach((x,i)=>{if(i)$('breadcrumbs').append(make('span','/'));$('breadcrumbs').append(make('span',x))})}
const settingsSections=[['settings','General','M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2'],['profiles','Profiles','M4 6h16M4 12h16M4 18h16M9 3v6m6 0v6m-5 0v6'],['plugins','Extensions','M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z'],['hosts','Application hosts','M4 4h16v7H4zM4 13h16v7H4zM8 7.5h.1M8 16.5h.1m5-9h3m-3 9h3'],['contracts','Contracts','M4 7h15m-4-4 4 4-4 4M20 17H5m4-4-4 4 4 4']];
function settingIcon(path){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),shape=document.createElementNS(svg.namespaceURI,'path');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('fill','none');svg.setAttribute('aria-hidden','true');svg.classList.add('setting-icon');shape.setAttribute('d',path);svg.append(shape);return svg}
const isSettings=()=>settingsSections.some(([id])=>id===view)||view==='profile';
function content(wide=false){
 $('view').replaceChildren();
 if(isSettings()){
  const outer=make('section',undefined,'content settings-shell'),rail=make('nav',undefined,'settings-rail'),main=make('div',undefined,'settings-content');rail.setAttribute('aria-label','Settings sections');
  const heading=make('div',undefined,'settings-heading');heading.append(make('div','WORKSPACE','eyebrow'),make('h2','Settings'));rail.append(heading);
  for(const [id,label,icon] of settingsSections){const active=(view==='profile'?'profiles':view)===id,button=btn('',()=>go(id),'setting-nav'+(active?' active':''));button.dataset.nav=id;button.append(settingIcon(icon),make('span',label));if(active)button.setAttribute('aria-current','page');rail.append(button)}
  outer.append(rail,main);$('view').append(outer);return main;
 }
 const a=make('section',undefined,'content'+(wide?' wide':''));$('view').append(a);return a
}
function title(c,name,sub,action){const r=make('div',undefined,'title-row'),a=make('div');a.append(make('h1',name),make('p',sub));r.append(a);if(action)r.append(action);c.append(r);return r}
function section(c,name,detail){const a=make('div',undefined,'section-title');a.append(make('span',name));if(detail)a.append(make('span',detail));c.append(a);return a}
function navName(){return isSettings()?'settings':['draft','workflows'].includes(view)?'workflows':view==='run'?'runs':view}
function syncNav(){
 $('inspector-toggle').hidden=isSettings();
 document.querySelectorAll('.navitem').forEach(x=>{const active=x.dataset.nav===navName();x.classList.toggle('active',active);if(active)x.setAttribute('aria-current','page');else x.removeAttribute('aria-current')});
 const w=$('workflow-nav');w.replaceChildren();
 for(const item of space.workflows){const b=btn('',()=>openDraft(item.id),'navrow'+(view==='draft'&&draft?.id===item.id?' active':''));b.append(make('span','','marker'),make('span',item.name));if(view==='draft'&&draft?.id===item.id)b.setAttribute('aria-current','page');b.title=item.name;w.append(b)}
 const rr=$('run-nav');rr.replaceChildren();for(const item of space.runs.slice(0,15)){
 const b=btn('',()=>openRun(item.id),'navrow'+(view==='run'&&run?.id===item.id?' active':''));b.append(make('span','','marker '+(item.status==='committed'?'good':item.status==='needs_reconciliation'?'bad':'red')),make('span',item.name));if(view==='run'&&run?.id===item.id)b.setAttribute('aria-current','page');b.title=item.name;rr.append(b)}
 if(!space.runs.length)rr.append(make('div','No executions yet','hint'));
}
function mobileClose(){if(innerWidth<=760){$('shell').classList.add('nav-collapsed');$('mobile-overlay').hidden=true}}
function openNav(){const collapsed=$('shell').classList.toggle('nav-collapsed');if(innerWidth<=760)$('mobile-overlay').hidden=collapsed}
function clearView(){draftTab='session';runTab='outcome';plan=null;dirty=false;profileDirty=false;selectedTask=-1;selectedPlugin=-1;selectedEvent=-1;filter='';$('view').scrollTop=0;mobileClose()}
function confirmLeave(action){if((dirty||profileDirty)&&!confirm('Discard unsaved workspace changes?'))return;action()}
function go(name){confirmLeave(()=>{clearView();view=name;syncNav();if(name==='settings')renderGeneral();if(name==='workflows')renderWorkflows();if(name==='profiles')renderProfiles();if(name==='plugins')renderPlugins();if(name==='contracts')renderContracts();if(name==='runs')renderRuns();if(name==='hosts')renderHosts()})}
function openDraft(id){confirmLeave(()=>{clearView();view='draft';draft=copy(space.workflows.find(x=>x.id===id));syncNav();showInspector(false);renderDraft();validateDraft(false)})}
function newDraft(){
 confirmLeave(()=>{clearView();view='draft';const compatible=space.profiles.find(p=>p.manifest.plugins.some(q=>q.id==='ledger'&&q.revision==='1'));
 draftTab='build';draft={id:null,name:'Untitled workflow',profile_id:(compatible||space.profiles[0]).id,tasks:[],contracts:compatible?copy(boot.starter.contracts):null};dirty=true;syncNav();renderDraft();showInspector(true);renderSetup()})
}
function renderWorkflows(){const c=content();setCrumbs('Workspace','Workflows');title(c,'Workflows','Compose a repeatable sequence of operations, then validate it against a profile.',btn('＋ New workflow',newDraft,'button primary'));const t=make('div',undefined,'list-table');for(const w of space.workflows){const b=btn('',()=>openDraft(w.id),'list-row');const a=make('div');a.append(make('strong',w.name),make('small',w.tasks.length+' operations · '+(space.profiles.find(p=>p.id===w.profile_id)?.name||'Missing profile')));b.append(a,badge('Open'));t.append(b)}c.append(t);showInspector(false)}
function changed(){dirty=true;plan=null;$('view').querySelectorAll('.op-route').forEach(n=>{n.className='op-route';n.textContent='Validate to resolve host'});$('inspect-content').querySelector('.inspector-route')?.remove();const bindings=$('panel-bindings');if(bindings){bindings.replaceChildren();renderBindings(bindings)}const graph=$('view').querySelector('.graph-head small');if(graph)graph.textContent='Draft changed · validate to refresh native tickets';$('view').querySelectorAll('.node-number').forEach(n=>n.textContent='—');$('view').querySelector('.graph-panel')?.classList.add('stale');$('view').querySelector('.preflight-strip')?.remove();const heading=$('view').querySelector('.section-title span:last-child');if(heading)heading.textContent='Draft changed · validate to resolve order';updateBottom()}
function updateBottom(){
 if(!$('draft-status'))return;
 $('draft-status').textContent=dirty?'Unsaved changes':plan?.ok?(plan.host_supported?'Preflight passed · all hosts ready':'Preflight passed · host unavailable'):'Validate before launching';
 $('draft-status').className='hint '+(plan?.ok?'good':'');
 $('save-draft').disabled=busy;
 $('run-draft').disabled=busy||dirty||!draft.id||!plan?.ok||!plan.host_supported||!draft.tasks.length;
 $('validate-draft').disabled=busy;
}

// Graph is a projection of declarations, not a second scheduler. Tickets and
// state come only from the native plan and journal, respectively.
let mapZoom=1;
function dependencyLayout(tasks){
 const ids=new Set(tasks.map(t=>t.id));
 if(ids.size!==tasks.length||tasks.some(t=>!t.id||!Array.isArray(t.after)||t.after.some(a=>!ids.has(a))))return null;
 const levels=new Map(),pending=new Map(tasks.map(t=>[t.id,t]));
 while(pending.size){let progress=false;
  for(const [id,t] of pending){if(t.after.every(a=>levels.has(a))){
   levels.set(id,t.after.length?Math.max(...t.after.map(a=>levels.get(a)))+1:0);pending.delete(id);progress=true;
  }}if(!progress)return null;
 }
 const columns=[];for(const [id,n] of levels){(columns[n]??=[]).push(id)}
 for(const col of columns)col.sort((a,b)=>a<b?-1:a>b?1:0);
 return columns
}
function edgeSvg(tag,attrs){const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);return e}
function graphPanel(tasks,{tickets=new Map(),states=new Map(),chosen=null,choose=()=>{},live=false,validated=false}={}){
 const panel=make('section',undefined,'graph-panel');const header=make('div',undefined,'graph-head'),lab=make('div');
 const links=tasks.reduce((n,t)=>n+(t.bindings?.length||0),0);lab.append(make('div',links?'Dataflow map':'Dependency map','graph-name'),make('small',validated?'Native tickets · declared dependencies':'Declared dependencies · not yet validated'));
 const actions=make('div',undefined,'graph-actions');const minus=btn('−',()=>zoom(-.1),'icon outlined'),plus=btn('+',()=>zoom(.1),'icon outlined'),fit=btn('Fit',()=>{mapZoom=1;resize(true)},'button small');
 minus.setAttribute('aria-label','Zoom out');plus.setAttribute('aria-label','Zoom in');fit.setAttribute('aria-label','Fit dependency map');
 const zoomLabel=make('span','100%','hint');actions.append(minus,zoomLabel,plus,fit);header.append(lab,actions);panel.append(header);
 const cols=dependencyLayout(tasks);if(!cols){panel.append(make('div','Graph unavailable: duplicate IDs, missing dependencies or a cycle. Validate for the native diagnostic.','graph-empty'));return panel}
 if(!tasks.length){panel.append(make('div','Add an operation to begin the dependency map.','graph-empty'));return panel}
 const vertical=innerWidth<=760,W=vertical?174:174,H=vertical?64:76,GX=vertical?22:44,GY=vertical?22:26,P=vertical?18:25,rows=Math.max(...cols.map(c=>c.length)),w=P*2+(vertical?rows:cols.length)*W+((vertical?rows:cols.length)-1)*GX,h=P*2+(vertical?cols.length:rows)*H+((vertical?cols.length:rows)-1)*GY;
 const frame=make('div',undefined,'graph-frame');frame.tabIndex=0;frame.setAttribute('aria-label','Scrollable dependency map');
 const spacer=make('div',undefined,'graph-spacer'),canvas=make('div',undefined,'graph-canvas');
 const pos=new Map(),wires=edgeSvg('svg',{viewBox:'0 0 '+w+' '+h,width:w,height:h,'aria-hidden':'true',class:'graph-wires'});
 cols.forEach((col,x)=>col.forEach((id,y)=>pos.set(id,vertical?{x:P+(rows-col.length)*(W+GX)/2+y*(W+GX),y:P+x*(H+GY)}:{x:P+x*(W+GX),y:P+(rows-col.length)*(H+GY)/2+y*(H+GY)})));
 for(const t of tasks){const to=pos.get(t.id);for(const a of t.after){const from=pos.get(a),x1=from.x+(vertical?W/2:W),y1=from.y+(vertical?H:H/2),x2=to.x+(vertical?W/2:0),y2=to.y+(vertical?0:H/2),mid=vertical?(y1+y2)/2:(x1+x2)/2;
 const dataLink=t.bindings?.some(b=>b.task===a), active=chosen===t.id||chosen===a, state=states.get(a)==='settled'&&states.get(t.id)==='settled'?' settled':'';
 wires.append(edgeSvg('path',{d:vertical?'M '+x1+' '+y1+' C '+x1+' '+mid+', '+x2+' '+mid+', '+x2+' '+y2:'M '+x1+' '+y1+' C '+mid+' '+y1+', '+mid+' '+y2+', '+x2+' '+y2,class:'wire'+(dataLink?' data-wire':'')+(active?' highlight':'')+state}),edgeSvg('circle',{cx:x2,cy:y2,r:3,class:'wire-end'+(active?' highlight':'')}))
 }}
 canvas.append(wires);
 for(const t of tasks){const xy=pos.get(t.id),status=states.get(t.id),node=btn('',()=>choose(t.id),'map-node'+(chosen===t.id?' selected':'')+(status?' '+status:''));
 node.style.left=xy.x+'px';node.style.top=xy.y+'px';node.style.width=W+'px';node.style.height=H+'px';node.dataset.task=t.id;node.setAttribute('aria-label','Inspect '+t.id+(status?' · '+status:''));
 const top=make('span',undefined,'node-top');top.append(make('span',tickets.has(t.id)?String(tickets.get(t.id)).padStart(2,'0'):'—','node-number'),make('span',status==='settled'?'✓':status==='uncertain'?'!':status==='failed'?'×':status==='intent'?'◉':'○','node-state'));
 node.append(top,make('strong',t.id),make('small',t.service+' / '+t.verb));canvas.append(node)}
 frame.append(spacer);spacer.append(canvas);panel.append(frame);
 const foot=make('div',undefined,'graph-foot');
 foot.append(make('span',tasks.length+' operations  ·  '+tasks.reduce((n,t)=>n+t.after.length,0)+' dependencies'+(links?' · '+links+' typed links':'')),make('span',live?'Journal-backed state':links?'Red line: typed value':validated?'Execution remains serial':'Select a node to inspect'));
 panel.append(foot);
 function resize(fitNow=false){const base=Math.min(1,Math.max(vertical?.45:.65,(frame.clientWidth||w)/w));const z=base*mapZoom;canvas.style.width=w+'px';canvas.style.height=h+'px';canvas.style.transform='scale('+z+')';spacer.style.width=w*z+'px';spacer.style.height=h*z+'px';zoomLabel.textContent=Math.round(z*100)+'%';if(fitNow){frame.scrollLeft=0;frame.scrollTop=0}}
 function zoom(step){mapZoom=Math.max(.65,Math.min(2,mapZoom+step));resize()}
 frame.addEventListener('ominus-fit',()=>resize());requestAnimationFrame(()=>resize());return panel
}
function runStates(records){
 const states=new Map(),tickets=new Map();
 for(const r of records||[]){const id=r.request.task;tickets.set(id,r.request.ticket);
  states.set(id,r.settlement?.outcome==='ok'?'settled':r.settlement?.outcome==='unknown'?'uncertain':r.settlement?.outcome==='failed_unchanged'?'failed':r.kind==='intent'?'intent':'uncertain')
 }return {states,tickets}
}
function downloadJSON(data,filename){
 const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
 const a=make('a');a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
async function exportPack(){
 if(dirty||!draft.id){toast('Save the workflow before exporting');return}
 try{const pack=await api('workflow/export',{id:draft.id});downloadJSON(pack,'ominus-workflow-'+draft.id.slice(0,8)+'.json');toast('Portable workflow pack exported')}catch(e){error(e)}
}
async function importPack(file){
 if(!file)return;
 try{
 if(file.size>950000)throw Error('Workflow pack exceeds import size limit');
 const pack=JSON.parse(await file.text());
 if(!pack||pack.format!=='ominus-workflow-pack-v1')throw Error('Not an OMINUS workflow pack');
 if(!confirm('Import '+String(pack.name).slice(0,100)+' as a separate workflow and profile? This imports declarations only and executes nothing.'))return;
 if((dirty||profileDirty)&&!confirm('Discard unsaved workspace changes?'))return;
 const r=await api('workflow/import',{pack});space=r.space;dirty=false;profileDirty=false;openDraft(r.draft.id);toast(r.host_supported?'Imported and validated locally':'Imported; external host required')
 }catch(e){error(e)}finally{$('import-file').value=''}
}
function downloadEvidence(){
 const data={format:'ominus-run-evidence-v1',id:run.id,meta:run.meta,snapshot:run.snapshot,report:run.report,journal:run.journal};
 downloadJSON(data,'ominus-run-'+run.id.slice(0,8)+'.json');toast('Run evidence exported locally')
}
async function forkSnapshot(){
 if(busy)return;busy=true;
 try{const r=await api('run/fork',{id:run.id});space=r.space;openDraft(r.draft.id);toast('Forked captured definitions into a new workflow. No effects executed.')}catch(e){error(e)}finally{busy=false;updateBottom()}
}
function renderSnapshot(c){
 if(!run.snapshot)return;
 const snap=run.snapshot,cmp=snap.comparison,box=make('div',undefined,'snapshot-box');
 const header=make('div',undefined,'snapshot-header');const title=make('div');title.append(make('strong','Launch snapshot'),make('small','Captured workflow, profile and contracts · SHA-256 '+snap.sha256.slice(0,12)));
 header.append(title,badge(cmp.status==='same'?'Matches current':cmp.status==='missing'?'Original unavailable':'Configuration changed',cmp.status==='same'?'good':'bad'));box.append(header);
 if(cmp.changes.length){const details=make('details');details.append(make('summary',cmp.changes.length+' change'+(cmp.changes.length===1?'':'s')+' since this run'));for(const d of cmp.changes){const row=make('div',undefined,'snapshot-change');row.append(badge(d.kind,d.kind==='removed'?'red':''),make('span',d.task),make('small',d.fields.join(', ')));details.append(row)}box.append(details)}
 const controls=make('div',undefined,'inline');controls.append(btn('Inspect snapshot',()=>{showInspector(true);const a=inspector('Captured configuration');a.append(make('h3','Launch snapshot'),make('p','This is the historical launch input, not the current draft.','subtle'),make('pre',JSON.stringify(snap.workflow,null,2)))}),btn('Fork snapshot',forkSnapshot),btn('Export evidence',downloadEvidence));box.append(controls);c.append(box)
}


// Original accessible segmented control, inspired by the reference's controlled
// selection and keyboard focus (no source or CSS copied).
function segmented(values,labels,selected,choose){
 const box=make('div',undefined,'seg-tabs');box.setAttribute('role','tablist');box.setAttribute('aria-label','Session sections');
 const indicator=make('span',undefined,'seg-indicator');indicator.setAttribute('aria-hidden','true');box.append(indicator);
 const buttons=[];
 function apply(value,fire=true){const i=values.indexOf(value);box.style.setProperty('--seg-index',i);box.style.setProperty('--seg-count',values.length);buttons.forEach((b,n)=>{b.setAttribute('aria-selected',n===i);b.tabIndex=n===i?0:-1});if(fire)choose(value)}
 values.forEach((value,i)=>{const b=btn(labels[i],()=>apply(value),'seg-tab');b.id='tab-'+value;b.setAttribute('role','tab');b.setAttribute('aria-controls','panel-'+value);
 b.onkeydown=e=>{let next=e.key==='ArrowRight'?(i+1)%values.length:e.key==='ArrowLeft'?(i+values.length-1)%values.length:e.key==='Home'?0:e.key==='End'?values.length-1:-1;if(next<0)return;e.preventDefault();apply(values[next]);buttons[next].focus()};buttons.push(b);box.append(b)});apply(selected,false);return box
}
function statusMark(status){const e=make('span',status==='ready'?'Ready':status==='unregistered'?'Unregistered':'Unavailable','state-label '+status);e.prepend(make('span','','state-point'));return e}
function renderBindings(target){
 if(!plan?.ok){target.append(make('div','Validate the workflow to resolve exact provider, revision, service, method and contract bindings.','empty-state'));return}
 const routes=plan.routes||[],ready=routes.filter(r=>r.status==='ready').length,top=make('div',undefined,'binding-summary');
 const description=make('div');description.append(make('h2',ready+' of '+routes.length+' operations ready'),make('p','Native plan identities matched against owner-configured host methods. No imported workflow can grant host authority.','subtle'));top.append(description,btn('Refresh bindings',()=>validateDraft(true)));target.append(top);
 for(const route of routes){const b=btn('',()=>{selectedTask=draft.tasks.findIndex(t=>t.id===route.task);showInspector(true);renderTask(selectedTask)},'binding-row');const idx=make('span',String(route.ticket).padStart(2,'0'),'op-index');const body=make('div');body.append(make('strong',route.task),make('small',route.binding.provider+' @ '+route.binding.revision+' · '+route.binding.service+' / '+route.binding.verb),make('small',route.binding.effect+' · '+(route.binding.contract_id||'Untyped')));const tail=make('div',undefined,'binding-tail');tail.append(make('b',route.host_name||'No exact binding'),statusMark(route.status));b.append(idx,body,tail);target.append(b)}
}
async function importArtifactDemo(dataflow=false){
 try {const r=await api('workflow/import',{pack:dataflow===true?boot.dataflow_pack:boot.artifact_pack});space=r.space;openDraft(r.draft.id);toast('Example saved as declarations; no operations executed.')}catch(e){error(e)}
}
function showHost(h){
 hostSelection=h.id;showInspector(true);const a=inspector('Application host');a.append(make('h3',h.name),statusMark(h.status),make('p',h.transport==='built-in'?'Receipt store owned by Studio.':'Independent application adapter invoked with an explicit owner-configured command and bounded stdio.','subtle'));
 if(h.detail)a.append(make('p',h.detail,'notice red'));
 a.append(make('h4','Exact registered methods'));for(const b of h.bindings){const table=make('dl',undefined,'host-binding-detail');detail(table,'Provider / revision',b.provider+' @ '+b.revision);detail(table,'Service / verb',b.service+' / '+b.verb);detail(table,'Effect',b.effect);detail(table,'Contract',b.contract_id||'Untyped');a.append(table)}
 a.append(make('h4','Authority'),make('p','Registered at Studio startup. Importing a workflow cannot install or authorize a host.','subtle'));
}
function renderHosts(){
 const c=content(true);setCrumbs('Settings','Application hosts');title(c,'Application hosts','Inspect the actual independent applications that receive native execution requests.',btn('↻ Refresh',refreshHosts));
 const overview=make('div',undefined,'host-overview');overview.append(make('div','HOST REGISTRY','eyebrow'),make('h2',(boot.hosts||[]).filter(h=>h.status==='ready').length+' ready host'+((boot.hosts||[]).filter(h=>h.status==='ready').length===1?'':'s')),make('p','Exact method bindings · local-only transport · explicit trust','subtle'));c.append(overview);
 section(c,'Registered applications','Latest health probe');
 for(const h of boot.hosts||[]){const b=btn('',()=>showHost(h),'host-row');const icon=make('span',h.transport==='built-in'?'▤':'◇','host-icon');const body=make('div');body.append(make('strong',h.name),make('small',h.transport+' · '+h.bindings.length+' exact methods'));b.append(icon,body,statusMark(h.status),make('span','›','chev'));c.append(b)}
 const demo=make('div',undefined,'host-example');const d=make('div');d.append(make('span','REFERENCE WORKFLOW','eyebrow'),make('h3','Publish & audit an artifact'),make('p','One workflow, two application hosts. Writes text inside the notebook and records an audit receipt. Try planning even before the notebook is connected.','subtle'));demo.append(d,btn('Import example',()=>importArtifactDemo(),'button'));c.append(demo);const chain=make('div',undefined,'host-example data-example'),info=make('div');info.append(make('span','NATIVE DATAFLOW','eyebrow'),make('h3','Verified receipt chain'),make('p','Publish → audit → archive. Each application consumes the actual receipt produced by the previous one. No copied strings or model in the loop.','subtle'));chain.append(info,btn('Import receipt chain',()=>importArtifactDemo(true),'button primary'));c.append(chain);
 if(hostSelection&&(boot.hosts||[]).some(h=>h.id===hostSelection))showHost(boot.hosts.find(h=>h.id===hostSelection));else showInspector(false)
}
async function refreshHosts(){try{boot.hosts=await api('hosts');if(view==='hosts')renderHosts();toast('Host health refreshed')}catch(e){error(e)}}
function initResizable(id,variable,key,min,max,initial,invert=false){
 const el=$(id),root=document.documentElement;
 let width=Math.max(min,Math.min(max,Number(localStorage.getItem(key))||initial));
 const set=v=>{width=Math.max(min,Math.min(max,v));root.style.setProperty(variable,width+'px');el.setAttribute('aria-valuemin',min);el.setAttribute('aria-valuemax',max);el.setAttribute('aria-valuenow',width)};
 set(width);let start=null;
 el.onpointerdown=e=>{if(innerWidth<=760)return;e.preventDefault();start={x:e.clientX,w:width};el.setPointerCapture(e.pointerId);document.body.classList.add('resizing')};
 el.onpointermove=e=>{if(start)set(Math.round(start.w+(e.clientX-start.x)*(invert?-1:1)))};
 const done=()=>{if(start){start=null;localStorage.setItem(key,String(width));document.body.classList.remove('resizing')}};
 el.onpointerup=done;el.onpointercancel=done;el.onlostpointercapture=done;
 el.onkeydown=e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();set(e.key==='Home'?min:e.key==='End'?max:width+(e.key==='ArrowRight'?12:-12)*(invert?-1:1));localStorage.setItem(key,String(width))}
}

function humanName(id){return id.replaceAll(/[-_]/g,' ').replace(/^./,c=>c.toUpperCase())}
function renderSession(target){
 const intro=make('div',undefined,'session-intro');
 intro.append(make('div','EXECUTION SESSION','eyebrow'),make('h2','Prepare your run'),make('p','Set the inputs. OMINUS validates the workflow and records each result before proceeding.','session-lead'));target.append(intro);
 const ordered=plan?.ok?plan.requests.map(r=>draft.tasks.find(t=>t.id===r.task)).filter(Boolean):draft.tasks;
 if(!ordered.length){target.append(make('p','This workflow has no operations yet.','subtle'),btn('Build workflow',()=>{draftTab='build';renderDraft();addTask()},'button primary'));return}
 const profileName=space.profiles.find(p=>p.id===draft.profile_id)?.name||'Missing profile',line=make('div',undefined,'session-context');
 line.append(make('span',profileName),make('span',ordered.length+' operations'),make('span',draft.contracts?'Typed contract':'Untyped payloads'));target.append(line);
 const fields=make('section',undefined,'session-inputs');fields.append(make('h3','Inputs'));
 let count=0;
 for(const t of ordered){
  const m=draft.contracts?.methods.find(x=>x.service===t.service&&x.verb===t.verb);
  if(m?.input.fields.length===1&&m.input.fields[0].kind==='string'&&!t.bindings?.length){
   const f=m.input.fields[0],block=make('div',undefined,'session-field');let v='';try{v=JSON.parse(t.payload)[f.name]||''}catch{}
   block.append(make('div',humanName(t.id),'session-field-title'),field(humanName(t.id)+' · '+f.name,v,value=>{t.payload=JSON.stringify({[f.name]:value});changed();},{area:true}),make('small',f.max_bytes+' bytes maximum','hint'));fields.append(block);count++;
  }
 }
 if(!count)fields.append(make('p','No simple literal inputs to edit here. Open Workflow to edit declarations.','hint'));target.append(fields);
 const steps=make('section',undefined,'session-steps');const header=make('div',undefined,'session-section-head');header.append(make('h3','What will run'),btn('Edit workflow',()=>{draftTab='build';renderDraft()},'button quiet'));steps.append(header);
 ordered.forEach((t,i)=>{const route=plan?.routes?.find(x=>x.task===t.id),row=btn('',()=>{draftTab='build';selectedTask=draft.tasks.indexOf(t);renderDraft();showInspector(true);renderTask(selectedTask)},'session-step');row.append(make('span',String(i+1).padStart(2,'0'),'session-step-index'));const info=make('div');info.append(make('strong',humanName(t.id)),make('small',route?.host_name||t.service+' / '+t.verb));if(t.bindings?.length)info.append(make('small','Receives '+t.bindings.map(b=>b.task+'.'+b.output).join(', '),'session-link'));row.append(info,make('span','›','chev'));steps.append(row)});target.append(steps);
}
function renderDraft(){
 const c=content();setCrumbs('Workspace','Workflows',draft.name);
 const tools=make('div',undefined,'inline title-actions');tools.append(btn('Export pack',exportPack),btn('Workflow settings',()=>{showInspector(true);renderSetup()}));title(c,draft.name,'',tools);
 const meta=make('div',undefined,'metadata-line');meta.append(make('span','Profile','subtle'));
 const select=make('select',undefined,'select');select.setAttribute('aria-label','Execution profile');
 for(const p of space.profiles){const o=make('option',p.name);o.value=p.id;select.append(o)}select.value=draft.profile_id;select.onchange=()=>{draft.profile_id=select.value;changed();renderSetup();renderDraft()};meta.append(select,badge(draft.contracts?'Typed methods':'Untyped operations'),badge('Serial execution'));
 if(draft.forked_from){const lineage=make('div',undefined,'lineage');lineage.append(make('span','Forked from run '+draft.forked_from.run_id.slice(0,8)),btn('Open original run',()=>openRun(draft.forked_from.run_id),'button small'));c.append(lineage)}
 const session=make('div',undefined,'work-panel session-body');session.id='panel-session';session.setAttribute('role','tabpanel');session.setAttribute('aria-labelledby','tab-session');session.hidden=draftTab!=='session';renderSession(session);
 const build=make('div',undefined,'work-panel');build.id='panel-build';build.setAttribute('role','tabpanel');build.setAttribute('aria-labelledby','tab-build');build.hidden=draftTab!=='build';
 const bindings=make('div',undefined,'work-panel');bindings.id='panel-bindings';bindings.setAttribute('role','tabpanel');bindings.setAttribute('aria-labelledby','tab-bindings');bindings.hidden=draftTab!=='bindings';renderBindings(bindings);
 c.append(segmented(['session','build','bindings'],['Session','Workflow','Host bindings'],draftTab,tab=>{draftTab=tab;session.hidden=tab!=='session';build.hidden=tab!=='build';bindings.hidden=tab!=='bindings';if(tab==='session')showInspector(false);if(tab==='build')requestAnimationFrame(()=>build.querySelector('.graph-frame')?.dispatchEvent(new Event('ominus-fit')))}),session,build,bindings);build.append(meta);
 const graph=graphPanel(draft.tasks,{tickets:new Map((plan?.ok?plan.requests:[]).map(r=>[r.task,r.ticket])),chosen:draft.tasks[selectedTask]?.id,validated:!!plan?.ok,choose:id=>{selectedTask=draft.tasks.findIndex(t=>t.id===id);showInspector(true);renderDraft();renderTask(selectedTask)}});
 build.append(graph);
 section(build,'Operation sequence',plan?.ok?'Native execution order · '+plan.requests.length+' operations':draft.tasks.length+' declared · validate to order');
 const ops=make('div',undefined,'ops flow');
 const ordered=plan?.ok?plan.requests.map(r=>draft.tasks.findIndex(t=>t.id===r.task)):draft.tasks.map((_,i)=>i);
 ordered.filter(i=>i>=0).forEach((i,order)=>{
 const t=draft.tasks[i],b=btn('',()=>{selectedTask=i;showInspector(true);renderDraft();renderTask(i)},'op'+(selectedTask===i?' selected':''));
 b.dataset.index=i;const idx=make('span',String(order+1).padStart(2,'0'),'op-index');
 const info=make('span');info.append(make('b',t.id,'op-name'),make('span',t.service+' / '+t.verb,'op-description'));
 let preview=t.bindings?.length?t.bindings.map(b=>b.input+' ← '+b.task+'.'+b.output).join(' · '):t.payload;try{const x=JSON.parse(t.payload);if(!t.bindings?.length&&x&&typeof x.value==='string')preview=x.value}catch{}
 info.append(make('span',preview||'Empty input','op-preview'));const route=plan?.routes?.find(x=>x.task===t.id);if(route)info.append(make('small',(route.host_name||'Unregistered method')+' · '+route.status,'op-route '+route.status));
 const tail=make('span',undefined,'op-tail');tail.append(badge(t.after?.length?'After '+t.after.join(', '):'Entry'),make('span','›','chev'));
 b.append(idx,info,tail);ops.append(b)});
 build.append(ops,btn('＋ Add operation',addTask,'add-row'));
 if(plan?.ok&&draft.tasks.length){
 const proof=make('div',undefined,'preflight-strip');const symbol=make('span','✓','preflight-symbol');
 const message=make('div');message.append(make('b','Native preflight passed'),make('small',plan.host_supported?'Every operation resolves to an explicit ready host.':'Plans are valid; at least one host binding needs attention.'));
 proof.append(symbol,message,badge(draft.contracts?'Typed input/output':'Declared effects','good'));build.append(proof)
 }
 if(plan&&!plan.ok){const n=make('div',undefined,'notice red');n.append(make('b',plan.error.code.replaceAll('_',' ')),make('p',plan.error.subject+' · '+plan.error.detail));c.append(n)}
 if(plan?.ok&&!plan.host_supported){const n=make('div',undefined,'notice');n.append(make('b','Application host required'),make('p','The native plan is valid. Check Host bindings for unavailable or unregistered methods.'),btn('Check host bindings',()=>{draftTab='bindings';renderDraft()}));c.append(n)}
 const bottom=make('div',undefined,'bottom-bar');const status=make('span','','hint');status.id='draft-status';bottom.append(status);
 const actions=make('div',undefined,'inline');const save=btn('Save',saveDraft);save.id='save-draft';const valid=btn('Validate',()=>validateDraft(true));valid.id='validate-draft';const launch=btn('Run workflow ↗',()=>{document.querySelector('input[name=mode][value=normal]').checked=true;$('test-modes').open=false;$('run-dialog').showModal();$('confirm-run').disabled=false},'button primary');launch.id='run-draft';actions.append(save,valid,launch);bottom.append(actions);$('view').append(bottom);updateBottom();
 if(selectedTask<0)renderSetup()
}
function renderSetup(){
 if(!inspectorOpen)return;const a=inspector('Workflow setup');a.append(make('h3','Configuration'));
 a.append(field('Workflow name',draft.name,v=>{draft.name=v;changed();setCrumbs('Workspace','Workflows',v)}),field('Profile',draft.profile_id,v=>{draft.profile_id=v;changed();renderDraft()},{options:space.profiles.map(p=>({name:p.name,value:p.id}))}));
 a.append(make('h4','Method contract'),make('p',draft.contracts?'Version '+draft.contracts.id+' · typed payloads and receipts':'No method catalog attached.','subtle'));
 if(draft.contracts)a.append(btn('Inspect contract',()=>{a.append(make('pre',JSON.stringify(draft.contracts,null,2)))}));
 if(plan?.ok){a.append(make('h4','Native execution order'));for(const r of plan.requests)a.append(make('p',String(r.ticket).padStart(2,'0')+' · '+r.task,'hint'))}
}
function addTask(){
 const current=new Set(draft.tasks.map(t=>t.id));let i=draft.tasks.length+1;while(current.has('step-'+i))i++;
 const t=copy(boot.starter.tasks[0]);t.id='step-'+i;t.after=draft.tasks.length?[draft.tasks[draft.tasks.length-1].id]:[];t.payload=draft.contracts?JSON.stringify({value:''}):'';
 draft.tasks.push(t);selectedTask=draft.tasks.length-1;changed();renderDraft();showInspector(true);renderTask(selectedTask)
}
function renderTask(i){
 const t=draft.tasks[i];if(!t)return renderSetup();const actualOrder=plan?.ok?plan.requests.find(r=>r.task===t.id)?.ticket:undefined;const a=inspector(actualOrder?'Operation '+String(actualOrder).padStart(2,'0'):'Operation declaration '+String(i+1).padStart(2,'0'));a.append(make('h3',t.id));
 const route=plan?.routes?.find(x=>x.task===t.id);if(route){const box=make('div',undefined,'inspector-route');box.append(statusMark(route.status),make('span',route.host_name||'Not registered'));a.append(box)}
 const set=(k,v)=>{t[k]=v;changed();const row=$('view').querySelector('.op[data-index="'+i+'"]');if(row){row.querySelector('.op-name').textContent=t.id;row.querySelector('.op-description').textContent=t.service+' / '+t.verb;let pv=t.payload;try{const x=JSON.parse(pv);if(x&&typeof x.value==='string')pv=x.value}catch{}row.querySelector('.op-preview').textContent=pv||'Empty input'}};
 a.append(field('Operation ID',t.id,v=>{const old=t.id;for(const step of draft.tasks){step.after=step.after.map(x=>x===old?v:x);for(const b of step.bindings||[])if(b.task===old)b.task=v}set('id',v)}));
 a.append(field('Caller component',t.caller,v=>set('caller',v)),field('Service',t.service,v=>set('service',v)),field('Method',t.verb,v=>set('verb',v)),field('Effect',t.effect,v=>set('effect',v)));
 const dep=make('div',undefined,'dependency-editor');dep.append(make('h4','Depends on'));
 for(const step of draft.tasks.filter(x=>x!==t)){const label=make('label',undefined,'dependency-choice');const check=make('input');check.type='checkbox';check.checked=t.after.includes(step.id);check.setAttribute('aria-label','Depends on '+step.id);check.onchange=()=>{t.after=check.checked?[...t.after,step.id]:t.after.filter(x=>x!==step.id);changed();renderDraft();renderTask(i)};label.append(check,make('span',step.id));dep.append(label)}
 // Keep invalid or missing dependency IDs visible for troubleshooting.
 for(const missing of t.after.filter(id=>!draft.tasks.some(x=>x.id===id)||id===t.id)){dep.append(btn('Remove invalid dependency '+missing,()=>{t.after=t.after.filter(id=>id!==missing);changed();renderDraft();renderTask(i)},'button red'))}
 if(draft.tasks.length===1)dep.append(make('p','No other operations.','hint'));a.append(dep);

 const method=draft.contracts?.methods.find(m=>m.service===t.service&&m.verb===t.verb);
 if(method?.input.fields.length===1&&method.input.fields[0].kind==='string'){
 const f=method.input.fields[0],bind=t.bindings?.find(b=>b.input===f.name),choices=[];
 for(const depId of t.after){const dep=draft.tasks.find(x=>x.id===depId),source=draft.contracts.methods.find(m=>m.service===dep?.service&&m.verb===dep?.verb);for(const out of source?.output.fields||[])if(out.required&&out.kind===f.kind&&out.max_bytes<=f.max_bytes)choices.push({name:depId+' · '+out.name,value:JSON.stringify([depId,out.name])})}
 const current=bind?JSON.stringify([bind.task,bind.output]):'literal';
 if(bind&&!choices.some(c=>c.value===current))choices.push({name:'Invalid link · '+bind.task+'.'+bind.output,value:current});
 if(choices.length||bind){const block=make('div',undefined,'data-source');block.append(make('h4','Input source'),field('Source · '+f.name,current,v=>{if(v==='literal'){t.bindings=null;t.payload=JSON.stringify({[f.name]:''})}else{const [task,output]=JSON.parse(v);t.bindings=[{input:f.name,task,output}];t.payload='{}';draft.schema=2}changed();renderDraft();renderTask(i)},{options:[{name:'Literal value',value:'literal'},...choices]}));if(bind){block.append(make('div',bind.task+'.'+bind.output+' → '+f.name,'data-path'),make('p','Resolved by Blood only after a definitive settlement. The exact input is saved before dispatch.','hint'))}a.append(block)}
 if(!bind){let value='';try{value=JSON.parse(t.payload)[f.name]||''}catch{}a.append(field('Input · '+f.name,value,v=>set('payload',JSON.stringify({[f.name]:v})),{area:true}));}
 a.append(make('p','Strict string input · '+f.max_bytes+' bytes maximum','hint'))
 }else{if(t.bindings?.length){const block=make('div',undefined,'data-source');block.append(make('h4','Declared input sources'));for(const b of t.bindings)block.append(make('div',b.task+'.'+b.output+' → '+b.input,'data-path'));block.append(make('p','Imported multi-field links are preserved. Edit the pack to change them.','hint'));a.append(block)}a.append(field('Payload (literal fields)',t.payload,v=>set('payload',v),{area:true}));}
 a.append(btn('Remove operation',()=>{const id=t.id;draft.tasks.splice(i,1);draft.tasks.forEach(s=>s.after=s.after.filter(x=>x!==id));selectedTask=-1;changed();renderDraft()},'button red'))
}
async function validateDraft(notify){
 try{busy=true;updateBottom();const old=draft;const r=await api('workflow/plan',{draft});if(draft!==old)return;plan={...r.plan,host_supported:r.host_supported,routes:r.routes||[]};if(draftTab==='build'&&selectedTask<0&&plan.ok&&plan.requests.length&&innerWidth>760)selectedTask=draft.tasks.findIndex(t=>t.id===plan.requests[0].task);renderDraft();if(selectedTask>=0&&inspectorOpen)renderTask(selectedTask);if(notify)toast(plan.ok?'Native preflight passed':'Native preflight refused')}catch(e){error(e)}finally{busy=false;updateBottom()}
}
async function saveDraft(){
 try{busy=true;updateBottom();const r=await api('workflow/save',draft);space=r.space;draft=copy(r.draft);dirty=false;syncNav();toast('Workflow saved to local workspace');await validateDraft(false)}catch(e){error(e)}finally{busy=false;updateBottom()}
}
async function launch(){
 const mode=document.querySelector('input[name=mode]:checked').value;$('run-dialog').close();
 try{busy=true;updateBottom();toast('Dispatching through the native runtime…');const r=await api('run',{workflow_id:draft.id,mode});space=r.space;dirty=false;clearView();run=r;view='run';syncNav();showInspector(false);renderRun();if(run.active){pollRun(run.id);toast('Native runtime started')}else toast('Execution journal saved')}catch(e){error(e)}finally{busy=false;updateBottom()}
}
function renderRuns(){const c=content();setCrumbs('Workspace','Run history');title(c,'Run history','Durable records from this local workspace. Reopen an execution without repeating effects.');
 const t=make('div',undefined,'list-table');if(!space.runs.length)t.append(make('div','No executions. Open a workflow to start an operation sequence.','empty-state'));
 for(const r of space.runs){const b=btn('',()=>openRun(r.id),'list-row');const a=make('div');a.append(make('strong',r.name),make('small',new Date(r.created).toLocaleString()+' · '+r.completed+'/'+r.total+' settled'));b.append(a,badge(r.status.replaceAll('_',' '),r.status==='committed'?'good':'bad'));t.append(b)}c.append(t);showInspector(false)}
async function openRun(id){confirmLeave(async()=>{try{clearView();run=await api('run/detail',{id});view='run';syncNav();showInspector(false);renderRun();if(run.active)pollRun(run.id)}catch(e){error(e)}})}
function renderRun(){
 const c=content();setCrumbs('Workspace','Run history',run.meta.name);
 title(c,run.meta.name,new Date(run.meta.created).toLocaleString()+' · '+run.id.slice(0,8),btn('Open workflow',()=>openDraft(run.meta.workflow_id)));
 const h=make('div',undefined,'run-heading');h.append(badge(run.active?'running':run.report.status.replaceAll('_',' '),run.report.status==='committed'?'good':run.active?'':'bad'),make('span',run.report.completed+' / '+run.meta.total+' operations settled','hint'),make('span',(run.journal?.records.length||0)+' records','hint'));c.append(h);
 if(!run.active&&run.report.status==='needs_reconciliation'){const n=make('div',undefined,'notice red');n.append(make('b','Uncertain external effect'),make('p','A request has a durable intent but no definitive settlement. OMINUS will not repeat it. Verify the original pinned application host’s receipt first.'),btn('Verify receipt & resume',recover,'button'));c.append(n)}
 if(!run.active&&run.report.status==='blocked_input'){const n=make('div',undefined,'notice red');n.append(make('b','Input could not be resolved safely'),make('p',run.report.detail+' · No dependent effect was dispatched.'));c.append(n)}
 const outcome=make('section',undefined,'work-panel session-body'),trajectory=make('section',undefined,'work-panel');
 outcome.id='panel-outcome';outcome.setAttribute('role','tabpanel');outcome.setAttribute('aria-labelledby','tab-outcome');outcome.hidden=runTab!=='outcome';
 trajectory.id='panel-trajectory';trajectory.setAttribute('role','tabpanel');trajectory.setAttribute('aria-labelledby','tab-trajectory');trajectory.hidden=runTab!=='trajectory';
 c.append(segmented(['outcome','trajectory'],['Outcome','Trajectory'],runTab,tab=>{runTab=tab;outcome.hidden=tab!=='outcome';trajectory.hidden=tab!=='trajectory';if(tab==='outcome')showInspector(false);if(tab==='trajectory')requestAnimationFrame(()=>trajectory.querySelector('.graph-frame')?.dispatchEvent(new Event('ominus-fit')))}),outcome,trajectory);
 renderOutcome(outcome);
 if(run.snapshot){
 const {states,tickets}=runStates(run.journal?.records);const chosen=run.journal?.records[selectedEvent]?.request.task;
 trajectory.append(graphPanel(run.snapshot.workflow.tasks,{states,tickets,chosen,validated:true,live:true,choose:id=>{
  const records=run.journal?.records||[],i=records.findLastIndex(r=>r.request.task===id);
  if(i>=0)selectEvent(i);else{showInspector(true);const a=inspector('Unsettled operation'),t=run.snapshot.workflow.tasks.find(t=>t.id===id);a.append(make('h3',id),make('p','No journal record has been issued for this operation.','subtle'),make('pre',JSON.stringify(t,null,2)))}
 }}));renderSnapshot(trajectory)}
 section(trajectory,'Execution timeline','Native journal');
 const bar=make('div',undefined,'timeline-toolbar'),input=make('input');input.placeholder='Filter events…';input.setAttribute('aria-label','Filter events');input.value=filter;input.oninput=()=>{filter=input.value;renderTimeline(t)};bar.append(input,btn('Clear',()=>{filter='';input.value='';renderTimeline(t)}));trajectory.append(bar);
 const t=make('div',undefined,'timeline');trajectory.append(t);renderTimeline(t)
}
function renderOutcome(target){
 const committed=run.report.status==='committed',heading=run.active?'Running operations':committed?'Run completed':run.report.status==='needs_reconciliation'?'Waiting for verification':run.report.status==='blocked_input'?'Input blocked':'Run '+run.report.status.replaceAll('_',' ');
 const top=make('div',undefined,'outcome-title'),mark=make('span',committed?'✓':run.active?'◉':'!', 'outcome-mark '+(committed?'complete':run.active?'running':''));
 const body=make('div');body.append(make('h2',heading),make('p',committed?'Every operation has a definitive recorded settlement.':run.active?'The native runtime is dispatching eligible operations.':run.report.detail,'session-lead'));top.append(mark,body);target.append(top);
 const progress=make('div',undefined,'session-progress');progress.setAttribute('role','progressbar');progress.setAttribute('aria-label','Operations settled');progress.setAttribute('aria-valuemin','0');progress.setAttribute('aria-valuemax',String(run.meta.total));progress.setAttribute('aria-valuenow',String(run.report.completed));const fill=make('span');fill.style.width=100*run.report.completed/Math.max(1,run.meta.total)+'%';progress.append(fill);target.append(progress);
 if(run.report.status==='invalid_journal'){target.append(make('p','The journal failed native inspection. Open Trajectory for the raw records; no result is treated as verified.','notice red'));return}
 const items=run.snapshot?.workflow.tasks||[],records=run.journal?.records||[];
 // Current display is a projection of actual durable journal records, not a scheduler.
 const ordered=[...items].sort((a,b)=>(run.meta.routes?.find(r=>r.task===a.id)?.ticket||999)-(run.meta.routes?.find(r=>r.task===b.id)?.ticket||999));
 const list=make('div',undefined,'session-steps');const h=make('div',undefined,'session-section-head');h.append(make('h3','Operations'),make('small',run.report.completed+' of '+run.meta.total+' settled','hint'));list.append(h);
 ordered.forEach((task,i)=>{const eventIndex=records.findLastIndex(r=>r.request.task===task.id),r=records[eventIndex],ok=r?.settlement?.outcome==='ok',awaiting=run.active&&r?.kind==='intent',uncertain=r?.settlement?.outcome==='unknown'||(!run.active&&r?.kind==='intent'),failed=r?.settlement?.outcome==='failed_unchanged';const state=ok?'Settled':awaiting?'Awaiting receipt':uncertain?'Uncertain':failed?'Failed':'Not issued';
  const row=make('div',undefined,'outcome-row');row.append(make('span',ok?'✓':awaiting?'◉':uncertain?'!':failed?'×':'○','outcome-state '+(ok?'good':uncertain?'bad':'')));
  const info=make('div');info.append(make('strong',humanName(task.id)),make('small',run.meta.routes?.find(x=>x.task===task.id)?.host_name||task.service));
  if(ok){let display=r.settlement.observed;try{const obj=JSON.parse(display);if(typeof obj.receipt==='string')display=obj.receipt}catch{}info.append(make('code',display,'receipt-preview'))}
  else if(uncertain||awaiting)info.append(make('p',r.settlement?.observed||'Intent recorded; no definitive result yet.','hint'));
  row.append(info,make('span',state,'hint'));if(r){const inspect=btn('Inspect',()=>selectEvent(eventIndex),'button quiet');row.append(inspect)}list.append(row)});
 target.append(list);
 if(committed){const actions=make('div',undefined,'session-end');actions.append(btn('Export evidence',downloadEvidence),btn('Run again',()=>openDraft(run.meta.workflow_id),'button primary'));target.append(actions)}
}
function renderTimeline(t){
 t.replaceChildren();const rows=run.journal?.records||[];
 rows.forEach((r,i)=>{const desc=r.settlement?.observed||r.request.service+' · '+r.request.verb;const label=r.kind+' · '+r.request.task;if(filter&&!JSON.stringify(r).toLowerCase().includes(filter.toLowerCase()))return;
 const b=btn('',()=>selectEvent(i),'event'+(i===selectedEvent?' selected':''));const point=make('span',String(i+1).padStart(2,'0'),'eventpoint '+(r.settlement?.outcome==='ok'?'good':r.settlement?.outcome==='unknown'?'red':''));
 const text=make('span');text.append(make('strong',label),make('small',desc));b.dataset.event=i;b.append(point,text,badge(r.settlement?.outcome||'durable intent',r.settlement?.outcome==='ok'?'good':r.settlement?.outcome==='unknown'?'red':''));t.append(b)});
 if(!t.children.length)t.append(make('div',run.active?'Waiting for durable journal events…':'No matching journal records.','empty-state'))
}
function detail(dl,label,value){dl.append(make('dt',label),make('dd',String(value??'—')))}
function selectEvent(i){
 selectedEvent=i;const r=run.journal.records[i];if(!r)return;document.querySelectorAll('.map-node').forEach(n=>n.classList.toggle('selected',n.dataset.task===r.request.task));document.querySelectorAll('.event').forEach(b=>b.classList.toggle('selected',Number(b.dataset.event)===i));showInspector(true);const a=inspector('Journal entry '+(i+1));a.append(make('h3',r.request.task),badge(r.kind));
 const task=run.snapshot?.workflow.tasks.find(t=>t.id===r.request.task),hasLinks=task?.bindings?.length&&run.report.status!=='invalid_journal';
 const route=run.meta.routes?.find(x=>x.ticket===r.request.ticket);
 const dl=make('dl');detail(dl,'Operation identity',r.request.run_id+':'+r.request.ticket);detail(dl,'Provider revision',r.request.provider+' @ '+r.request.revision);if(route)detail(dl,'Pinned application host',route.host_name);detail(dl,'Service / method',r.request.service+' / '+r.request.verb);detail(dl,'Effect',r.request.effect);detail(dl,'Contract',r.request.contract_id||'Untyped');detail(dl,'Settlement',r.settlement?.outcome||'Intent');detail(dl,'Observation',r.settlement?.observed||'Not yet settled');
 if(hasLinks){
  const trace=make('section',undefined,'data-trace'),head=make('div',undefined,'trace-title');head.append(make('h4','Resolved input'),badge('Durable intent','good'));trace.append(head,make('p','Resolved by Blood before dispatch.','hint'));
  for(const b of task.bindings){const sourceIndex=run.journal.records.findLastIndex((entry,index)=>index<i&&entry.request.task===b.task&&entry.settlement?.outcome==='ok');const link=btn('',()=>selectEvent(sourceIndex),'source-link');link.append(make('span','SOURCE', 'eyebrow'),make('strong',b.task+'.'+b.output),make('span','↗','trace-arrow'));if(sourceIndex<0)link.disabled=true;
   const value=sourceIndex>=0?run.journal.records[sourceIndex].settlement.observed:'Not available';let display=value;try{display=JSON.stringify(JSON.parse(value)[b.output])}catch{}const result=make('div',undefined,'trace-value');result.append(make('span','INPUT · '+b.input,'eyebrow'),make('code',display));trace.append(link,make('div','↓','trace-down'),result);}
  const payload=make('details',undefined,'payload-disclosure');payload.append(make('summary','Exact dispatch payload'),make('pre',r.request.payload));trace.append(payload);a.append(trace);
  const meta=make('details',undefined,'operation-disclosure');meta.open=true;meta.append(make('summary','Operation & receipt'),dl);a.append(meta);
 }else a.append(dl);
 a.append(btn('Show raw record',()=>{const old=a.querySelector('.raw-record');if(old)old.remove();else a.append(make('pre',JSON.stringify(r,null,2),'raw-record'))}))
}
async function pollRun(id){if(view!=='run'||run?.id!==id)return;try{const next=await api('run/detail',{id});if(view!=='run'||run?.id!==id)return;const changed=next.active!==run.active||next.report.status!==run.report.status||(next.journal?.records.length||0)!==(run.journal?.records.length||0);run=next;if(changed){renderRun();if(runTab==='trajectory'&&run.journal?.records.length&&selectedEvent<0)selectEvent(run.journal.records.length-1)}if(run.active)setTimeout(()=>pollRun(id),250);else{space=await api('state');syncNav();toast('Execution finished · '+run.report.status.replaceAll('_',' '))}}catch(e){error(e)}}
async function recover(){if(busy)return;busy=true;try{const r=await api('run/recover',{id:run.id});space=r.space;run=r;filter='';syncNav();renderRun();if(runTab==='trajectory')selectEvent(run.journal.records.length-1);toast('Receipt verified; recovery recorded')}catch(e){error(e)}finally{busy=false}}
const systemTheme=matchMedia('(prefers-color-scheme: light)');
function themePreference(){const saved=localStorage.getItem('ominus-studio-theme');return ['dark','light','system'].includes(saved)?saved:'dark'}
function applyTheme(pref=themePreference()){
 document.documentElement.classList.toggle('light',pref==='light'||(pref==='system'&&systemTheme.matches));
 document.documentElement.dataset.themePreference=pref;
}
function setTheme(pref){const top=$('view').scrollTop,restore=document.activeElement?.closest('[aria-label=Appearance]');localStorage.setItem('ominus-studio-theme',pref);applyTheme(pref);if(view==='settings'){renderGeneral();if(restore)$('view').querySelector('[aria-label=Appearance] [aria-checked=true]')?.focus({preventScroll:true});$('view').scrollTop=top}}
function motionPreference(){return localStorage.getItem('ominus-studio-motion')==='reduced'?'reduced':'system'}
function applyMotion(pref=motionPreference()){document.documentElement.dataset.motion=pref}
function setupRadioKeys(group){group.onkeydown=e=>{const items=[...group.querySelectorAll('[role=radio]')],index=items.indexOf(document.activeElement);if(index<0)return;let next=e.key==='ArrowRight'||e.key==='ArrowDown'?(index+1)%items.length:e.key==='ArrowLeft'||e.key==='ArrowUp'?(index+items.length-1)%items.length:e.key==='Home'?0:e.key==='End'?items.length-1:-1;if(next<0)return;e.preventDefault();items[next].click()};return group}
function preferenceGroup(label,options,selected,choose){
 const group=make('div',undefined,'preference-options');group.setAttribute('role','radiogroup');group.setAttribute('aria-label',label);
 for(const [value,label,caption] of options){const item=btn('',()=>choose(value),'preference-option'+(value===selected?' selected':''));item.setAttribute('role','radio');item.setAttribute('aria-checked',value===selected?'true':'false');item.setAttribute('aria-label',label);item.tabIndex=value===selected?0:-1;item.append(make('strong',label),make('small',caption));group.append(item)}return setupRadioKeys(group)
}
function renderGeneral(){
 const c=content();setCrumbs('Settings','General');title(c,'General','Make Studio fit the way you work. Preferences apply to this browser.');
 const theme=make('section',undefined,'settings-group');theme.append(make('h3','Appearance'),make('p','Choose a theme. OMINUS keeps its restrained red accent in every mode.','subtle'));
 const options=make('div',undefined,'theme-choices');options.setAttribute('role','radiogroup');options.setAttribute('aria-label','Appearance');
 for(const [id,label] of [['dark','Dark'],['light','Light'],['system','System']]){const preview=make('div',undefined,'theme-preview '+id),side=make('span',undefined,'theme-mini-sidebar'),body=make('span',undefined,'theme-mini-main');side.append(make('i'),make('i'),make('i'));body.append(make('i'),make('i'),make('b'));preview.append(side,body);const choice=btn('',()=>setTheme(id),'theme-option'+(themePreference()===id?' selected':''));choice.setAttribute('role','radio');choice.setAttribute('aria-checked',themePreference()===id?'true':'false');choice.setAttribute('aria-label',label);choice.tabIndex=themePreference()===id?0:-1;choice.append(preview,make('span',label),make('span',themePreference()===id?'✓':'','theme-check'));options.append(choice)}
 theme.append(setupRadioKeys(options));c.append(theme);
 const motion=make('section',undefined,'settings-group');motion.append(make('h3','Motion'),make('p','Use system accessibility preferences or reduce interface motion. Runtime behavior is unchanged.','subtle'),preferenceGroup('Motion',[['system','Follow system','Respect device preferences'],['reduced','Reduced','Minimize transitions']],motionPreference(),v=>{const top=$('view').scrollTop;localStorage.setItem('ominus-studio-motion',v);applyMotion(v);renderGeneral();$('view').querySelector('[aria-label=Motion] [aria-checked=true]')?.focus({preventScroll:true});$('view').scrollTop=top}));c.append(motion);
 const runtime=make('section',undefined,'settings-group runtime-settings');runtime.append(make('h3','Runtime'));const dl=make('dl');detail(dl,'Native engine','Blood');detail(dl,'Executable size',Math.round(boot.runtime_bytes/1024)+' KiB');detail(dl,'Application hosts',(boot.hosts||[]).filter(h=>h.status==='ready').length+' ready · '+(boot.hosts||[]).length+' registered');detail(dl,'Saved declarations',space.profiles.length+' '+(space.profiles.length===1?'profile':'profiles')+' · '+space.workflows.length+' '+(space.workflows.length===1?'workflow':'workflows'));runtime.append(dl,btn('Inspect application hosts',()=>go('hosts'),'button'));c.append(runtime);showInspector(false)
}
function renderProfiles(){const c=content();setCrumbs('Settings','Profiles');title(c,'Profiles','Define service providers, dependencies and capability ceilings.',btn('＋ New profile',newProfile,'button primary'));const t=make('div',undefined,'list-table');for(const p of space.profiles){const b=btn('',()=>openProfile(p.id),'list-row');const a=make('div');a.append(make('strong',p.name),make('small',p.manifest.plugins.length+' components · '+p.manifest.grants.length+' grants'));b.append(a,badge('Edit'));t.append(b)}c.append(t);showInspector(false)}
function openProfile(id){confirmLeave(()=>{clearView();view='profile';profile=copy(space.profiles.find(p=>p.id===id));syncNav();showInspector(false);renderProfile();validateProfile(false)})}
function newProfile(){confirmLeave(()=>{clearView();view='profile';profile={id:null,name:'Untitled profile',manifest:{schema:1,grants:[],plugins:[]}};profileDirty=true;syncNav();showInspector(false);renderProfile()})}
function markProfile(){profileDirty=true;profilePlan=null;$('view').querySelector('.notice')?.remove();const hint=$('view').querySelector('.bottom-bar .hint');if(hint)hint.textContent='Unsaved profile changes'}
function grantEditor(){const wrap=make('div',undefined,'grant-editor');wrap.append(make('label','Effect grants','grant-label'));const chips=make('div',undefined,'grant-chips'),bar=make('div',undefined,'grant-entry'),input=make('input');input.type='text';input.id='grant-input';input.placeholder='e.g. ledger.write';input.setAttribute('aria-label','New effect grant');const add=btn('Add grant',()=>commitGrant(),'button');bar.append(input,add);function redraw(){chips.replaceChildren();for(const grant of profile.manifest.grants){const chip=make('span',undefined,'grant-chip');chip.append(make('code',grant));const remove=btn('×',()=>{profile.manifest.grants=profile.manifest.grants.filter(g=>g!==grant);markProfile();redraw();input.focus()},'grant-remove');remove.setAttribute('aria-label','Remove grant '+grant);chip.append(remove);chips.append(chip)}if(!chips.children.length)chips.append(make('span','No effects granted','hint'));add.disabled=!input.value.trim()}function commitGrant(){const grants=list(input.value);if(!grants.length)return;profile.manifest.grants=[...new Set([...profile.manifest.grants,...grants])];input.value='';markProfile();redraw();input.focus()}input.oninput=()=>{add.disabled=!input.value.trim()};input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();commitGrant()}};wrap.append(chips,bar,make('small','Add exact effect identifiers. Saved changes must pass native composition validation.','hint'));redraw();return wrap}
function renderProfile(){
 const c=content();setCrumbs('Settings','Profiles',profile.name);title(c,profile.name,'Service declarations and authority',btn('All profiles',()=>go('profiles'),'button quiet'));
 const general=make('section',undefined,'settings-group');general.append(make('h3','Composition'),make('p','Grants limit the effects available to this profile. Changes become part of the workspace only when saved.','subtle'),field('Profile name',profile.name,v=>{profile.name=v;markProfile()}),grantEditor(),btn('Duplicate profile',()=>{profile.id=null;profile.name+=' copy';markProfile();renderProfile();toast('Unsaved profile copy created')},'button quiet'));c.append(general);
 section(c,'Extensions',profile.manifest.plugins.length+' declarations');const table=make('div',undefined,'ops');
 profile.manifest.plugins.forEach((p,i)=>{const b=btn('',()=>{selectedPlugin=i;showInspector(true);renderProfile();renderPlugin(i)},'op'+(selectedPlugin===i&&inspectorOpen?' selected':''));const text=make('span');text.append(make('strong',p.id,'op-name'),make('small',(p.provides.join(', ')||'No service')+' · rev '+p.revision,'op-description'));b.append(make('span','≋','op-index'),text,badge('Declared'));table.append(b)});
 c.append(table,btn('＋ Add extension declaration',()=>{profile.manifest.plugins.push({id:'extension-'+(profile.manifest.plugins.length+1),revision:'1',provides:[],dependencies:[],effects:[],ceiling:[]});selectedPlugin=profile.manifest.plugins.length-1;markProfile();renderProfile();showInspector(true);renderPlugin(selectedPlugin)},'add-row'));
 if(profilePlan){const n=make('div',undefined,'notice '+(profilePlan.ok?'good':'red'));n.append(make('b',profilePlan.ok?'Declared composition accepted':profilePlan.errors[0].code.replaceAll('_',' ')));if(!profilePlan.ok)n.append(make('p',profilePlan.errors[0].detail+' · '+profilePlan.errors[0].path.join(' → ')));else n.append(make('p','Mount order: '+profilePlan.nodes.map(n=>n.id).join(' → ')));c.append(n)}
 const bar=make('div',undefined,'bottom-bar');bar.append(make('span',profileDirty?'Unsaved profile changes':'Saved profile','hint'));const b=make('div',undefined,'inline');b.append(btn('Validate',()=>validateProfile(true)),btn('Save profile',saveProfile,'button primary'));bar.append(b);$('view').append(bar);
 if(selectedPlugin<0)showInspector(false)
}
function renderPlugin(i){const p=profile.manifest.plugins[i];if(!p)return;const a=inspector('Extension declaration');a.append(make('h3',p.id));for(const [label,k] of [['Component ID','id'],['Revision','revision'],['Provides','provides'],['Service dependencies','dependencies'],['Direct effects','effects'],['Effect ceiling','ceiling']])a.append(field(label,Array.isArray(p[k])?p[k].join(', '):p[k],v=>{p[k]=Array.isArray(p[k])?list(v):v;markProfile()}));a.append(make('p','Declarations do not install or run arbitrary code. Actual effects require a registered host.','hint'),btn('Remove declaration',()=>{profile.manifest.plugins.splice(i,1);selectedPlugin=-1;markProfile();renderProfile()},'button red'))}
async function validateProfile(toastResult){try{profilePlan=await api('profile/validate',{manifest:profile.manifest});renderProfile();if(selectedPlugin>=0)renderPlugin(selectedPlugin);if(toastResult)toast(profilePlan.ok?'Native composition accepted':'Native composition refused')}catch(e){error(e)}}
async function saveProfile(){try{const r=await api('profile/save',profile);if(!r.ok){profilePlan=r.plan;renderProfile();toast('Profile rejected; resolve the conflict before saving');return}space=r.space;profile=r.profile;profileDirty=false;profilePlan=null;syncNav();renderProfile();toast('Profile saved to local workspace')}catch(e){error(e)}}
function renderPlugins(){const c=content(true);setCrumbs('Settings','Extensions');title(c,'Extensions','Inspect declarations registered in saved profiles. Executable host installation is deliberately separate.');
 const input=make('input');input.placeholder='Filter components or services';input.className='select';input.setAttribute('aria-label','Filter extensions');c.append(input);
 const t=make('div',undefined,'list-table');c.append(t);
 function draw(){t.replaceChildren();for(const p of space.profiles)for(const e of p.manifest.plugins){if(input.value&&!JSON.stringify(e).toLowerCase().includes(input.value.toLowerCase()))continue;const b=btn('',()=>{showInspector(true);const a=inspector('Extension details');a.append(make('h3',e.id),badge('Profile declaration'));const dl=make('dl');detail(dl,'Profile',p.name);detail(dl,'Revision',e.revision);detail(dl,'Provides',e.provides.join(', ')||'None');detail(dl,'Requires',e.dependencies.join(', ')||'None');detail(dl,'Authority ceiling',e.ceiling.join(', ')||'None');a.append(dl,btn('Edit profile',()=>openProfile(p.id)))},'list-row');const info=make('div');info.append(make('strong',e.id),make('small',p.name+' · '+(e.provides.join(', ')||'Consumer')));b.append(info,badge(e.id==='ledger'&&e.revision==='1'?'Local receipt host':'Declaration'));t.append(b)}}
 input.oninput=draw;draw();showInspector(false)
}
function renderContracts(){const c=content();setCrumbs('Settings','Contracts');title(c,'Method contracts','Compare provider versions and detect backward-compatibility breaks before replacement.');
 const cols=make('div',undefined,'split');let [a,b]=boot.catalogs.map(copy);
 const old=field('Baseline catalog',JSON.stringify(a,null,2),v=>{},{area:true}),next=field('Replacement catalog',JSON.stringify(b,null,2),v=>{},{area:true});cols.append(old,next);const advanced=make('details',undefined,'catalog-editors');advanced.append(make('summary','Edit raw contract catalogs'),make('p','The comparison starts with bundled example catalogs. Paste your own declared catalogs here; this view never installs or replaces a provider.','subtle'),cols);
 const buttons=make('div',undefined,'inline'),out=make('div');const check=async()=>{try{const result=await api('contract-diff',{old:JSON.parse(old.querySelector('textarea').value),target:JSON.parse(next.querySelector('textarea').value)});out.replaceChildren();if(result.ok){const n=make('div',undefined,'notice good');n.append(make('b','Compatible'),make('p','Existing inputs preserved, output promise narrowed, effect identity unchanged.'));out.append(n)}else for(const e of result.errors){const n=make('div',undefined,'notice red');n.append(make('b',e.code.replaceAll('_',' ')),make('p',e.subject+' · '+e.detail));out.append(n)}}catch(e){error(e)}};
 const compareHead=make('div',undefined,'contract-summary');const baseLabel=make('b',a.id||'Baseline catalog'),targetLabel=make('b',b.id||'Replacement catalog');compareHead.append(baseLabel,make('span','→','contract-arrow'),targetLabel);c.append(compareHead);function updateCatalogLabels(){try{baseLabel.textContent=JSON.parse(old.querySelector('textarea').value).id||'Baseline catalog';targetLabel.textContent=JSON.parse(next.querySelector('textarea').value).id||'Replacement catalog'}catch{baseLabel.textContent='Baseline catalog';targetLabel.textContent='Replacement catalog'}};buttons.append(btn('Swap versions',()=>{const v=old.querySelector('textarea'),w=next.querySelector('textarea'),temp=v.value;v.value=w.value;w.value=temp;updateCatalogLabels();check()}),btn('Check compatibility',()=>{updateCatalogLabels();check()},'button primary'));c.append(buttons,out,advanced);showInspector(false);check()
}
function openPalette(){
 paletteItems=[{title:'Settings',type:'Navigation',action:()=>go('settings')},{title:'Method contracts',type:'Navigation',action:()=>go('contracts')},{title:'New workflow',type:'Command',action:newDraft},{title:'Profiles',type:'Navigation',action:()=>go('profiles')},{title:'Extensions',type:'Navigation',action:()=>go('plugins')},{title:'Application hosts',type:'Navigation',action:()=>go('hosts')},{title:'Run history',type:'Navigation',action:()=>go('runs')},...space.workflows.map(w=>({title:w.name,type:'Workflow',action:()=>openDraft(w.id)})),...space.profiles.map(p=>({title:p.name,type:'Profile',action:()=>openProfile(p.id)})),...space.runs.map(r=>({title:r.name+' · '+r.id.slice(0,8),type:'Run',action:()=>openRun(r.id)}))];
 $('palette-input').value='';paletteIndex=0;drawPalette();$('palette').showModal();$('palette-input').focus()
}
function filteredPalette(){const q=$('palette-input').value.toLowerCase();return paletteItems.filter(x=>(x.title+' '+x.type).toLowerCase().includes(q))}
function drawPalette(){const t=$('palette-results');t.replaceChildren();const xs=filteredPalette();if(!xs.length)t.append(make('div','No matches','empty-state'));xs.forEach((x,i)=>{const b=btn('',()=>{$('palette').close();x.action()},i===paletteIndex?'selected':'');b.append(make('span',x.title),make('small',x.type));t.append(b)})}
(async()=>{try{
 boot=await fetch('/api/bootstrap').then(r=>r.json());space=boot.space;initResizable('resize-nav','--nav-width','ominus-nav-width',210,340,250);initResizable('resize-inspector','--inspector-width','ominus-inspector-width',270,440,320,true);$('core-size').textContent=Math.round(boot.runtime_bytes/1024)+' KiB native';
 document.querySelectorAll('[data-nav]').forEach(b=>b.onclick=()=>go(b.dataset.nav));
 $('new-workflow').onclick=newDraft;$('new-small').onclick=newDraft;$('search').onclick=openPalette;$('import-pack').onclick=()=>$('import-file').click();$('import-file').onchange=e=>importPack(e.target.files[0]);
 $('collapse-side').onclick=openNav;$('open-side').onclick=openNav;$('mobile-overlay').onclick=mobileClose;
 $('inspector-toggle').onclick=()=>{showInspector(!inspectorOpen);if(inspectorOpen&&view==='draft'){if(selectedTask>=0)renderTask(selectedTask);else renderSetup()}if(inspectorOpen&&view==='run'&&run.journal?.records.length)selectEvent(selectedEvent>=0?selectedEvent:run.journal.records.length-1)};$('close-inspector').onclick=()=>showInspector(false);
 $('theme').onclick=()=>setTheme(document.documentElement.classList.contains('light')?'dark':'light');applyTheme();applyMotion();systemTheme.addEventListener('change',()=>{if(themePreference()==='system')applyTheme()});
 $('palette-input').oninput=()=>{paletteIndex=0;drawPalette()};$('palette-input').onkeydown=e=>{const xs=filteredPalette();if(!xs.length)return;if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();paletteIndex=(paletteIndex+(e.key==='ArrowDown'?1:-1)+xs.length)%xs.length;drawPalette()}if(e.key==='Enter'){e.preventDefault();$('palette').close();xs[paletteIndex].action()}};
 document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key===','){e.preventDefault();go('settings');return}if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();if($('palette').open)$('palette').close();else openPalette()}});
 $('close-run-dialog').onclick=$('cancel-run').onclick=()=>$('run-dialog').close();$('confirm-run').onclick=launch;$('test-modes').ontoggle=()=>{if(!$('test-modes').open)document.querySelector('input[name=mode][value=normal]').checked=true};
 if(innerWidth<=760){$('shell').classList.add('nav-collapsed');showInspector(false)}
 syncNav();if(space.workflows.length)openDraft(space.workflows[0].id);else go('workflows');
}catch(e){error(e)}})();
