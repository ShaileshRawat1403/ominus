"use strict";
const D=JSON.parse(document.getElementById("data").textContent);
const $=id=>document.getElementById(id), main=$("main"), inspector=$("inspect-body");
const ops=new Map(D.operations.map(o=>[o.id,o])), events=new Map(D.events.map(e=>[e.seq,e]));
let S={view:"trajectory",cp:D.checkpoints.length,op:null,filter:"all",selected:null,openPath:null,hunk:0};
function el(t,c,txt){const n=document.createElement(t);if(c)n.className=c;if(txt!==undefined)n.textContent=String(txt);return n}
function add(n,...items){for(const i of items)if(i!=null)n.append(i);return n}
function btn(txt,c,fn){const b=el("button",c,txt);b.type="button";b.addEventListener("click",fn);return b}
function pill(txt,c=""){return el("span","pill "+c,txt)}
function short(x,n=12){return String(x).slice(0,n)}
function pad(n){return String(n).padStart(2,"0")}
function stateLabel(s){return ({committed:"Committed",denied:"Denied",approval_required:"Approval required",owner_approved:"Owner approved",admitted:"Admitted, not settled",needs_reconciliation:"Needs reconciliation",uncertain:"Uncertain",failed:"Failed unchanged"})[s]||s.replaceAll("_"," ")}
function stateClass(s){return s==="committed"?"good":s==="denied"||s==="failed"?"bad":s==="needs_reconciliation"||s==="uncertain"||s==="approval_required"?"warn":""}
function time(n){return new Date(n*1000).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit",second:"2-digit"})}
function heading(k,t,d){add(main,el("div","eyebrow",k),el("h1","",t),el("p","lead",d))}
function section(t,d){return add(el("div","section-head"),el("h2","",t),d?el("small","",d):null)}
function kv(k,v){return add(el("div","kv"),el("label","",k),el("div","",v))}
function download(name,data,type="application/json"){const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function show(v,cp=null,op=null){S={...S,view:v,cp:cp??S.cp,op,selected:null,openPath:null,hunk:0};$("columns").classList.remove("inspecting");closeNav();render();window.scrollTo(0,0)}
function nav(label,icon,active,fn,detail){const b=btn("","nav-item"+(active?" active":""),fn);if(active)b.setAttribute("aria-current","page");return add(b,el("span","",icon),el("span","nav-text",label),detail==null?null:el("small","",detail))}
function select(seq){S.selected=seq;renderInspector();$("columns").classList.remove("closed");$("columns").classList.add("inspecting");document.querySelectorAll(".event-row").forEach(x=>x.classList.toggle("active",Number(x.dataset.seq)===seq))}
function eventRow(e){const o=ops.get(e.operation);const icons={decision:"◇",dispatch_intent:"→",owner_approval:"✓",owner_revocation:"×",settlement:"◎"};const b=btn("","event-row"+(S.selected===e.seq?" active":""),()=>select(e.seq));b.dataset.seq=e.seq;return add(b,el("span","event-icon",icons[e.kind]||"·"),add(el("div",""),el("b","",e.label),el("p","",(o?.principal||"unknown")+" · "+(o?.service||"unknown")+" / "+(o?.verb||"")+" · "+e.detail)),el("small","", "#"+pad(e.seq)))}
function metric(label,value,detail){return add(el("div","metric"),el("small","",label),el("strong","",value),el("p","",detail))}
function selectedFilter(e){return S.filter==="all"||(S.filter==="authority"&&["decision","owner_approval","owner_revocation"].includes(e.kind))||(S.filter==="effects"&&["dispatch_intent","settlement"].includes(e.kind))}
function trajectory(){
 heading("SESSION / TRAJECTORY","Work details",D.title+". Follow observed operations and revisions, with exact evidence behind each event.");
 add(main,add(el("div","meta-row"),pill(D.branch.replace("refs/heads/","")),pill(short(D.baseline)+" → "+short(D.head)),pill(D.external_checkpoint_matched?"External anchor matched":"Local chain rechecked", "good")));
 if(D.peer_verification)add(main,add(el("div","peer-strip"),add(el("div",""),el("b","","Consumer accepted this observation"),el("p","","Recorded Ed25519 verification · "+D.peer_verification.audience+" · inspected source, not execution authority")),btn("View verification","button",()=>show("evidence"))));
 add(main,add(el("div","summary"),metric("OPERATIONS",D.operations.length,"Mediated only"),metric("EVENTS",D.events.length,"After session start"),metric("CHECKPOINTS",D.checkpoints.length,"Git + gateway anchors")));
 add(main,section("Activity trajectory","Recorded order; checkpoint boundaries"));
 const filters=el("div","filters");for(const [v,l] of [["all","All events"],["authority","Authority"],["effects","Effects"]])filters.append(btn(l,"filter"+(S.filter===v?" active":""),()=>{S.filter=v;renderMain()}));main.append(filters);
 const tl=el("div","timeline");for(const c of D.checkpoints){
   const prior=c.number>1?D.checkpoints[c.number-2]:null;
   const rows=D.events.filter(e=>e.checkpoint===c.number&&selectedFilter(e));
   let card=el("section","cp-card");
   const header=add(el("div","cp-header"),add(btn("","",()=>show("git",c.number)),el("b","",pad(c.number)+"  "+c.label),el("small","",time(c.observed_at)+" · "+short(c.git_head))),pill(prior&&prior.git_head!==c.git_head?"Git revision changed":"Git observed",prior&&prior.git_head!==c.git_head?"warn":""));
   card.append(header);const body=el("div","cp-events");for(const e of rows)body.append(eventRow(e));if(!rows.length)body.append(el("div","empty",c.number===1?"Session starting anchor · earlier activity excluded":S.filter==="all"?"No new gateway events":"No matching events"));card.append(body);tl.append(card);
 }main.append(tl);
 main.append(el("p","note","Git and gateway observations share a checkpoint. This does not prove that an agent wrote a particular commit."));
}
function operationRow(o){return add(btn("","operation-row",()=>show("operation",null,o.id)),el("span","event-icon","◎"),add(el("div",""),el("b","",o.principal+" · "+o.service+" / "+o.verb),el("p","",short(o.id)+" · "+o.events.length+" in-session events"+(o.started_before_session?" · started before session":""))),pill(stateLabel(o.state),stateClass(o.state)))}
function operationsView(){
 heading("SESSION / OPERATIONS","Operation ledger","Each operation is a mediated effect with an exact runtime decision and recorded outcome, not an agent conversation.");
 main.append(add(el("div","panel"),...D.operations.map(operationRow)));
}
function operationView(){
 const o=ops.get(S.op);heading("OPERATION / "+short(o.id),o.service+" / "+o.verb,"Configured principal "+o.principal+". Inspect each event to view the native decision, policy scope or receipt.");
 add(main,add(el("div","meta-row"),pill(stateLabel(o.state),stateClass(o.state)),pill(o.events.length+" events"),o.started_before_session?pill("Started before session","warn"):null));
 const rows=o.events.map(seq=>events.get(seq));main.append(section("Operation history","Gateway sequence"),add(el("div","panel"),...rows.map(eventRow)));
 main.append(el("p","note","State is the latest recorded observation in this export. A pending or uncertain effect never counts as a completed effect."));
}
function gitView(){
 const c=D.checkpoints[S.cp-1],r=c.review;heading("GIT / CHECKPOINT "+pad(c.number),c.label,"Exact committed comparison against the session's opening revision. Unstaged and untracked changes are excluded.");
 let jump=el("div","filters");for(const cp of D.checkpoints)jump.append(btn(pad(cp.number),"filter"+(cp.number===S.cp?" active":""),()=>show("git",cp.number)));main.append(jump);
 const card=(title,hash)=>add(el("div","panel git-card"),el("div","eyebrow",title),el("div","git-hash",short(hash)),el("p","note",hash));
 main.append(add(el("div","split"),card("SESSION BASE",D.baseline),card("OBSERVED HEAD",c.git_head)));
 add(main,add(el("div","meta-row"),pill(r.files.length+" changed paths"),pill(r.native.readiness.replaceAll("_"," "),r.native.readiness==="ready_for_review"?"good":r.native.readiness==="blocked"?"bad":"warn"),pill("snapshot "+short(r.snapshot_id))));
 main.append(add(section("Explain the change","Native dependency order"),btn("Open Explain HTML","button",()=>download("OMINUS-Explain-checkpoint-"+c.number+".html",D.explain[String(c.number)],"text/html"))));
 const f=new Map(r.files.map(x=>[x.path,x])),panel=el("div","panel");
 if(!r.layers.length)panel.append(el("div","empty","No changes against opening revision."));
 for(const l of r.layers){panel.append(el("div","layer-group",pad(l.number)+" / "+l.title));for(const path of l.paths){const file=f.get(path);
 panel.append(add(btn("","path-row",()=>{S.openPath=S.openPath===path?null:path;S.hunk=0;renderMain()}),el("span","event-icon",file.status),add(el("div",""),el("b","",path),el("p","",file.analysis)),el("span","diff-count","+"+file.additions+" / −"+file.deletions)));
 if(S.openPath===path){
   let box=el("div","file-detail");if(file.hunks.length){const h=file.hunks[Math.min(S.hunk,file.hunks.length-1)];const prev=btn("‹ Previous","button subtle",()=>{S.hunk--;renderMain()}),next=btn("Next ›","button subtle",()=>{S.hunk++;renderMain()});prev.disabled=S.hunk===0;next.disabled=S.hunk===file.hunks.length-1;box.append(add(el("div","filters"),prev,pill("Hunk "+(S.hunk+1)+" / "+file.hunks.length),next));const lines=el("div","hunk");for(const v of h.lines)lines.append(el("div",v.kind,(v.kind==="add"?"+":v.kind==="remove"?"−":" ")+" "+v.text));box.append(el("div","hunk-title","@@ −"+h.old_start+" +"+h.new_start+" @@"),lines)}else box.append(el("p","note","No captured text hunk."));panel.append(box);
 }}}
 main.append(panel,section("Observed local branches",c.branches.truncated?"Bounded list":"Read only"));
 const branches=el("div","panel");for(const x of c.branches.refs)branches.append(add(el("div","branch-row"),el("span","",x.ref.replace("refs/heads/","")+(x.ref===D.branch?" · session":"")),el("b","",short(x.oid))));main.append(branches);
 main.append(section("Revision history",c.history.truncated?"First 32 reachable commits":"Session base → observed revision"));
 if(!c.history.previous_is_ancestor)main.append(el("p","note","Non-fast-forward movement observed. Earlier revision was not an ancestor of the new head."));
 const commits=el("div","panel");for(const h of c.history.commits)commits.append(add(el("div","operation-row"),el("span","event-icon","◇"),add(el("div",""),el("b","",h.subject),el("p","",short(h.oid)+" · "+new Date(h.committed_at*1000).toLocaleString())),pill("commit")));
 if(!c.history.commits.length)commits.append(el("p","empty","No commits relative to session base."));main.append(commits);
 main.append(section("Checkpoint evidence"),add(el("div","panel git-card"),kv("Checkpoint SHA-256",c.checkpoint_hash),kv("Gateway chain head at event "+c.gateway_seq,c.gateway_head),kv("Review report digest",r.report_digest),btn("Export review record","button",()=>download("review-checkpoint-"+c.number+".json",JSON.stringify(r,null,2)))));
}
function evidenceView(){heading("SESSION / PROVENANCE","Evidence boundary","A locally checked observation for other applications and workflow owners. This offline view is not live verification, merge approval or proof that an external side effect occurred.");
 if(D.peer_verification){
 const v=D.peer_verification;
 main.append(section("Recorded consumer verification","Not live validity"),add(el("div","panel git-card"),pill("Signature + expected scope verified","good"),
 kv("Issuer",v.issuer),kv("Audience",v.audience),kv("Pinned key fingerprint (SHA-256)",v.key_id),kv("Operation / observed state",v.binding.operation_id+" · "+stateLabel(v.binding.state)),kv("Consumed challenge",v.nonce),kv("Verified at",new Date(v.verified_at*1000).toLocaleString()),kv("Observation expires",new Date(v.expires_at*1000).toLocaleString()),kv("Signed envelope digest",v.envelope_digest),
 el("p","note","The configured consumer accepted this exact observation once. This offline view does not reverify the signature, clock, consumer database or current Git state, and grants no approval."),
 btn("Download recorded verification","button",()=>download("ominus-accepted-observation.json",JSON.stringify(v,null,2)))));
 }
 main.append(add(el("div","panel git-card"),kv("Session ID",D.session_id),kv("Native engine SHA-256",D.engine_sha256),kv("Checkpoint chain head",D.checkpoint_head),kv("Gateway chain head",D.gateway_head),kv("External checkpoint",D.external_checkpoint_matched?"Matched caller-supplied head":"Not supplied")));
 main.append(section("What this can prove"),add(el("div","panel git-card"),...D.limitations.map(t=>el("p","note",t))));
 main.append(section("Private evidence projection"),add(el("div","panel git-card"),el("p","note","The full projection includes private source, operation arguments and host route evidence. Share only with an authorized recipient."),btn("Export private projection","button",()=>download("ominus-private-projection-"+short(D.session_id)+".json",JSON.stringify(Object.fromEntries(Object.entries(D).filter(([k])=>k!=="explain")),null,2)))));
}
function renderInspector(){
 inspector.replaceChildren();const e=events.get(S.selected);
 if(!e){add(inspector,el("div","eyebrow","SELECT AN EVENT"),el("h3","","Inspect the actual evidence"),el("p","note","Open any trajectory event to inspect its exact native decision or recorded settlement."),kv("Checkpoint head",D.checkpoint_head),kv("Gateway head",D.gateway_head),pill(D.external_checkpoint_matched?"External anchor matched":"Local consistency only"));return}
 const o=ops.get(e.operation);add(inspector,el("div","eyebrow","EVENT "+pad(e.seq)),el("h3","",e.label),el("p","note",e.detail),pill(e.verification||"Recorded gateway evidence",e.verification?.includes("matched")?"good":""));
 add(inspector,kv("Principal",o?.principal||"unknown"),kv("Operation",e.operation),kv("Checkpoint","#"+pad(e.checkpoint)+" · "+D.checkpoints[e.checkpoint-1].label),kv("Gateway event hash",e.hash),kv("Recorded at",new Date(e.at*1000).toLocaleString()));
 const g=e.data.input;
 if(g){add(inspector,kv("Request digest",g.request_digest),kv("Policy digest",g.policy_digest));if(g.approval)add(inspector,kv("Approval expiry",new Date(g.approval.expires*1000).toLocaleString()))}
 if(e.data.journal_digest)add(inspector,kv("Native journal digest",e.data.journal_digest));
 const details=el("details");details.append(el("summary","raw-toggle","Exact event payload"),el("pre","raw",JSON.stringify(e.data,null,2)));inspector.append(details);
 inspector.append(btn("See operation history","button",()=>show("operation",null,e.operation)));
}
function renderMain(){main.replaceChildren();if(S.view==="trajectory")trajectory();else if(S.view==="operations")operationsView();else if(S.view==="operation")operationView();else if(S.view==="git")gitView();else evidenceView()}
function render(){
 $("session-title").replaceChildren(el("b","",D.title),el("small","",D.repo_label+" · "+D.branch.replace("refs/heads/","")));
 $("cp-count").textContent=pad(D.checkpoints.length);$("op-count").textContent=pad(D.operations.length);
 $("views").replaceChildren(nav("Trajectory","◉",S.view==="trajectory",()=>show("trajectory")),nav("Operations","◎",S.view==="operations",()=>show("operations"),D.operations.length),nav("Git","◇",S.view==="git",()=>show("git",D.checkpoints.length)),nav("Evidence","≡",S.view==="evidence",()=>show("evidence")));
 $("checkpoints").replaceChildren(...D.checkpoints.map(c=>nav(c.label,pad(c.number),S.view==="git"&&S.cp===c.number,()=>show("git",c.number))));
 $("operations").replaceChildren(...D.operations.map(o=>nav(o.principal+" / "+o.verb,"·",S.view==="operation"&&S.op===o.id,()=>show("operation",null,o.id),o.events.length)));
 $("crumb").textContent=({trajectory:"Trajectory",operations:"Operations",operation:"Operation details",git:"Git / checkpoint "+pad(S.cp),evidence:"Evidence"})[S.view];
 renderMain();renderInspector();
}
function closeNav(){$("nav").classList.remove("open");$("overlay").hidden=true}
$("menu").addEventListener("click",()=>{$("nav").classList.add("open");$("overlay").hidden=false});
$("overlay").addEventListener("click",closeNav);
$("close-inspector").addEventListener("click",()=>{$("columns").classList.add("closed");$("columns").classList.remove("inspecting")});
$("export").addEventListener("click",()=>download("ominus-session-observation-"+short(D.session_id)+".json",JSON.stringify(D.receipt,null,2)));
document.addEventListener("keydown",e=>{if(e.key==="Escape"){closeNav();$("columns").classList.remove("inspecting")}});
render();
