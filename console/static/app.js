"use strict";
const D=JSON.parse(document.getElementById("data").textContent);
const $=id=>document.getElementById(id),main=$("main"),ins=$("inspector-body");
const sessions=D.items.filter(x=>x.kind==="session"),reviews=D.items.filter(x=>x.kind==="review"),items=new Map(D.items.map(x=>[x.id,x]));
const icons={"search":[["circle",{"cx":"10.8","cy":"10.8","r":"6.3"}],["path",{"d":"m16 16 4 4"}]],"grid":[["rect",{"x":"3","y":"3","width":"7","height":"7","rx":"1.4"}],["rect",{"x":"14","y":"3","width":"7","height":"7","rx":"1.4"}],["rect",{"x":"3","y":"14","width":"7","height":"7","rx":"1.4"}],["rect",{"x":"14","y":"14","width":"7","height":"7","rx":"1.4"}]],"trajectory":[["circle",{"cx":"5","cy":"7","r":"2.3"}],["circle",{"cx":"12","cy":"12","r":"2.3"}],["circle",{"cx":"19","cy":"17","r":"2.3"}],["path",{"d":"m7 8.5 3 2m4 3 3 2"}]],"branch":[["circle",{"cx":"6","cy":"5","r":"2"}],["circle",{"cx":"6","cy":"19","r":"2"}],["circle",{"cx":"18","cy":"5","r":"2"}],["path",{"d":"M6 7v10m12-10c0 6-7 7-12 7"}]],"shield":[["path",{"d":"m12 3 8 3v6c0 5-4 8-8 10-4-2-8-5-8-10V6z"}],["path",{"d":"m9 12 2 2 4-5"}]],"evidence":[["path",{"d":"M5 4h14v16H5zM8 8h8M8 12h8M8 16h5"}],["path",{"d":"m15 18 2 2 4-4"}]],"file":[["path",{"d":"M6 3h8l4 4v14H6zM14 3v5h4M9 13h6M9 16h6"}]],"chevron":[["path",{"d":"m9 6 6 6-6 6"}]],"arrow":[["path",{"d":"M4 12h15m-6-6 6 6-6 6"}]],"check":[["path",{"d":"m5 12 4 4 10-10"}]],"warning":[["path",{"d":"m12 3 10 18H2z"}],["path",{"d":"M12 9v5m0 3v.2"}]],"deny":[["circle",{"cx":"12","cy":"12","r":"9"}],["path",{"d":"m6 6 12 12"}]],"dispatch":[["path",{"d":"M4 12h15m-6-6 6 6-6 6"}]],"decision":[["path",{"d":"m12 3 9 9-9 9-9-9z"}],["path",{"d":"M8 12h8"}]],"receipt":[["path",{"d":"M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6m-6 4h6"}]],"sun":[["circle",{"cx":"12","cy":"12","r":"4"}],["path",{"d":"M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"}]],"moon":[["path",{"d":"M20 15.4A8.8 8.8 0 0 1 8.6 4 9 9 0 1 0 20 15.4Z"}]],"export":[["path",{"d":"M12 3v12m-4-4 4 4 4-4M5 16v5h14v-5"}]],"panel":[["rect",{"x":"3","y":"4","width":"18","height":"16","rx":"2"}],["path",{"d":"M15 4v16"}]],"menu":[["path",{"d":"M4 6h16M4 12h16M4 18h16"}]],"clock":[["circle",{"cx":"12","cy":"12","r":"9"}],["path",{"d":"M12 6v6l4 2"}]],"code":[["path",{"d":"m9 7-5 5 5 5m6-10 5 5-5 5M13 5l-2 14"}]],"key":[["circle",{"cx":"8","cy":"9","r":"4"}],["path",{"d":"m11 12 8 8m-3-3 3-3m-2 5 3-3"}]],"lock":[["rect",{"x":"5","y":"10","width":"14","height":"11","rx":"2"}],["path",{"d":"M8 10V7a4 4 0 0 1 8 0v3"}]],"layers":[["path",{"d":"m12 3 9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5"}]],"info":[["circle",{"cx":"12","cy":"12","r":"9"}],["path",{"d":"M12 11v5m0-8v.2"}]]};
function icon(name){const s=document.createElementNS("http://www.w3.org/2000/svg","svg");s.setAttribute("viewBox","0 0 24 24");s.setAttribute("fill","none");s.setAttribute("stroke","currentColor");s.setAttribute("stroke-width","1.7");s.setAttribute("stroke-linecap","round");s.setAttribute("stroke-linejoin","round");s.setAttribute("aria-hidden","true");for(const [tag,attrs] of (icons[name]||icons.info)){const child=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const [k,v] of Object.entries(attrs))child.setAttribute(k,v);s.append(child)}return s}
function el(tag,cl,txt){const n=document.createElement(tag);if(cl)n.className=cl;if(txt!==undefined)n.textContent=String(txt);return n}
function add(n,...xs){for(const x of xs)if(x!=null)n.append(x);return n}
function button(txt,cl,fn,ico){const n=el("button",cl);n.type="button";if(ico)n.append(icon(ico));if(txt)n.append(el("span","",txt));n.addEventListener("click",fn);return n}
function pill(text,cls="",ico=null){return add(el("span","pill "+cls),ico?icon(ico):null,el("span","",text))}
function pad(n){return String(n).padStart(2,"0")}
function short(x,n=10){return String(x??"").slice(0,n)}
function dt(t){return new Date(t*1000).toLocaleString([], {month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"})}
function tm(t){return new Date(t*1000).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit",second:"2-digit"})}
function stateLabel(s){return ({committed:"Committed",denied:"Denied",approval_required:"Approval required",owner_approved:"Owner approved",admitted:"Admitted",needs_reconciliation:"Needs reconciliation",uncertain:"Uncertain",failed:"Failed unchanged",approved_at_observation:"Approved at observation",stale_review:"Stale review",checks_blocked:"Checks blocked",coverage_incomplete:"Coverage incomplete",ready_for_review:"Ready for review",blocked:"Blocked",incomplete:"Incomplete",signature_and_expected_scope_verified:"Consumer verified"})[s]||String(s).replaceAll("_"," ")}
function styleState(s){return ["committed","approved_at_observation","ready_for_review","pass","signature_and_expected_scope_verified"].includes(s)?"ok":["denied","failed","stale_review","checks_blocked","blocked","fail"].includes(s)?"bad":["uncertain","needs_reconciliation","approval_required","coverage_incomplete","incomplete","unknown"].includes(s)?"warn":""}
function eventStyle(e){return e.kind==="settlement"?e.label.includes("committed")?"ok":"warn":e.kind==="decision"?e.label==="Denied"?"bad":e.label==="Approval required"?"warn":"":e.kind==="owner_approval"?"ok":""}
function eventIcon(e){return ({decision:"decision",dispatch_intent:"dispatch",settlement:"receipt",owner_approval:"check",owner_revocation:"deny"})[e.kind]||"info"}
function toast(v){$("toast").textContent=v;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$("toast").textContent="",2300)}
function download(name,data){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);toast("Evidence exported")}
const defaults=id=>{const i=items.get(id);return {id,screen:i.kind==="session"?"activity":"changes",cp:i.kind==="session"?i.projection.checkpoints.length:1,filter:"all",selected:null,layer:null,file:null,hunk:0,line:null,inspector:window.innerWidth>1020}};
let S=defaults(D.items[0].id),picked=0,searchEntries=[];
function current(){return items.get(S.id)}
function projection(){return current().projection}
function checkpoint(){return projection().checkpoints[S.cp-1]}
function review(){return current().kind==="review"?current().review:checkpoint().review}
function op(id){return projection().operations.find(x=>x.id===id)}
function currentEvents(){return projection().events.filter(e=>e.checkpoint<=S.cp)}
function navClose(){$("sidebar").classList.remove("open");$("overlay").hidden=true}
function focusMain(){main.scrollTop=0}
function choose(id,view=null){S=defaults(id);if(view)S.screen=view;navClose();render();focusMain()}
function change(view){S.screen=view;S.selected=null;S.inspector=window.innerWidth>1020;S.layer=null;S.file=null;S.hunk=0;S.line=null;navClose();render();focusMain()}
function scrub(n){S.cp=n;S.layer=null;S.file=null;S.hunk=0;S.line=null;S.selected=null;S.inspector=window.innerWidth>1020;render();focusMain()}
function openInspector(selection){S.selected=selection;S.inspector=true;renderInspector();layoutInspector();main.querySelectorAll("[data-event]").forEach(x=>x.classList.toggle("selected",selection?.type==="event"&&Number(x.dataset.event)===selection.seq))}
function layoutInspector(){$("stage").classList.toggle("closed",!S.inspector);$("stage").classList.toggle("inspecting",S.inspector);$("toggle-inspector").setAttribute("aria-expanded",String(S.inspector));}
function rowNav(title,ico,active,fn,secondary=null,count=null,source=false){const n=button("","nav-item"+(active?" active":""),fn);if(active)n.setAttribute("aria-current","page");return add(n,source?add(el("span","source-icon"),icon(ico)):icon(ico),add(el("div","nav-copy"),el("b","",title),secondary?el("small","",secondary):null),count!=null?el("span","nav-count",count):null)}
function renderNav(){
 const i=current();$("nav-main").replaceChildren(rowNav("All work","grid",S.screen==="all",()=>change("all")),rowNav("Decisions","shield",S.screen==="controls",()=>change("controls")),rowNav("Evidence","evidence",S.screen==="evidence",()=>change("evidence")));
 $("session-count").textContent=pad(sessions.length);$("review-count").textContent=pad(reviews.length);
 $("nav-sessions").replaceChildren(...sessions.map(x=>rowNav(x.title,"trajectory",x.id===S.id&&S.screen!=="all",()=>choose(x.id),x.projection.repo_label+" · "+x.projection.branch.replace("refs/heads/",""),x.projection.events.length,true)));
 $("nav-reviews").replaceChildren(...reviews.map(x=>rowNav(x.title,"layers",x.id===S.id&&S.screen!=="all",()=>choose(x.id),stateLabel(x.governance.state),null,true)));
 $("breadcrumbs").replaceChildren(el("span","","Workspace"),el("span","crumb-slash","/"),el("span","",S.screen==="all"?"All work":i.title));
}
function page(t,k,desc,actions=[]){const w=el("div","body-wrap");main.replaceChildren(w);const title=add(el("div","page-title"),add(el("div",""),el("div","eyebrow",k),el("h1","",t),el("p","lead",desc)),actions.length?add(el("div","title-actions"),...actions):null);w.append(title);return w}
function section(title,sub){return add(el("div","section-title"),el("h2","",title),typeof sub==="string"?el("small","",sub):sub||null)}
function note(txt){return add(el("p","note-line"),icon("info"),el("span","",txt))}
function hint(txt,important=false){return el("p","hint"+(important?" important":""),txt)}
function attention(title,detail,action,ok=false){return add(el("div","attention-banner"+(ok?" ok":"")),icon(ok?"shield":"warning"),add(el("div",""),el("b","",title),el("p","",detail)),action||null)}
function tabs(w){
 const i=current();const list=i.kind==="session"?[["activity","Activity","trajectory"],["operations","Operations","decision"],["changes","Changes","branch"],["controls","Controls","shield"],["evidence","Evidence","evidence"]]:[["changes","Explain","layers"],["controls","Control","shield"],["evidence","Evidence","evidence"]];
 w.append(add(el("div","tabs"),...list.map(([v,label,ico])=>{const b=button(label,"tab"+(S.screen===v?" active":""),()=>change(v),ico);if(S.screen===v)b.setAttribute("aria-current","page");return b})))
}
function sessionHead(viewLabel,desc){
 const p=projection(),cp=checkpoint(),i=current();
 const w=page(p.title,"Session / "+viewLabel,desc,[pill("Captured "+dt(cp.observed_at)),pill(p.branch.replace("refs/heads/",""),"","branch")]);
 tabs(w);return w
}
function reviewHead(viewLabel,desc){
 const r=review(),g=current().governance;
 const w=page(r.repo_label+" / review","Review / "+viewLabel,desc,[pill(stateLabel(g.state),styleState(g.state),g.state==="stale_review"?"warning":"shield")]);
 tabs(w);return w
}
function metric(value,label,sub){return add(el("div","summary-block"),el("span","number",value),add(el("div","caption"),el("b","",label),el("span","",sub)))}
function strip(w){
 const p=projection(),cp=checkpoint(),track=el("div","strip-track");
 for(const c of p.checkpoints){const b=button("","strip-step"+(c.number===S.cp?" active":c.number<S.cp?" past":""),()=>scrub(c.number));b.setAttribute("aria-label","Checkpoint "+c.number+": "+c.label);b.title=c.label;if(c.number===S.cp)b.setAttribute("aria-current","step");add(b,el("span","node",pad(c.number)),el("span","step-label",c.label),add(el("span","event-dots"),...p.events.filter(e=>e.checkpoint===c.number).slice(0,10).map(e=>el("i","event-dot "+eventStyle(e)))),el("small","",short(c.git_head,7)));track.append(b)}
 const prev=button("","icon-btn",()=>scrub(S.cp-1),"chevron");prev.classList.add("previous");prev.disabled=S.cp===1;prev.setAttribute("aria-label","Previous checkpoint");
 const next=button("","icon-btn",()=>scrub(S.cp+1),"chevron");next.disabled=S.cp===p.checkpoints.length;next.setAttribute("aria-label","Next checkpoint");
 const range=el("input","replay-range");range.type="range";range.min="1";range.max=String(p.checkpoints.length);range.value=String(S.cp);range.setAttribute("aria-label","Replay checkpoint");range.onchange=()=>{scrub(Number(range.value));requestAnimationFrame(()=>main.querySelector(".replay-range")?.focus())};
 w.append(add(el("div","checkpoint-strip"),add(el("div","strip-title"),add(el("div",""),el("span","","Replay checkpoint"),el("small","",pad(S.cp)+" / "+pad(p.checkpoints.length)+" · "+cp.label)),add(el("div","strip-controls"),prev,next)),track,range))
}
function summary(w){
 const es=currentEvents(),ops=new Set(es.map(e=>e.operation)),files=review().files;
 w.append(add(el("div","summary-line"),metric(ops.size,"Operations","Observed by this checkpoint"),metric(es.length,"Events","Exact gateway sequence"),metric(files.length,"Changed paths","vs session opening")))
}
function selectedEvent(e){return S.selected?.type==="event"&&S.selected.seq===e.seq}
function eventRow(e){
 const o=op(e.operation),b=button("","event-row"+(selectedEvent(e)?" selected":""),()=>openInspector({type:"event",seq:e.seq}));b.dataset.event=e.seq;
 return add(b,add(el("span","event-icon "+eventStyle(e)),icon(eventIcon(e))),add(el("span","event-copy"),el("b","",e.label),el("small","",(o?.principal||"unknown")+" · "+(o?.service||"unknown")+" / "+(o?.verb||"")+" · "+e.detail)),add(el("span","event-time"),el("span","","#"+pad(e.seq)),e.verification?add(el("small","verified-icon"),icon("check"),el("span","","native")):el("small","",tm(e.at))))
}
function eventFilter(e){return S.filter==="all"||(S.filter==="authority"&&["decision","owner_approval","owner_revocation"].includes(e.kind))||(S.filter==="effects"&&["dispatch_intent","settlement"].includes(e.kind))}
function activity(){
 const p=projection(),i=current(),w=sessionHead("Activity","Read the work in sequence: what was proposed, why it was allowed or denied, and how each effect settled.");
 const os=operationStates();
 const tally=add(el("div","session-facts"),add(el("div","fact"),icon("check"),el("b","",os.filter(o=>o.state==="committed").length),el("span","","committed")),add(el("div","fact"),icon("deny"),el("b","",os.filter(o=>o.state==="denied").length),el("span","","denied")),add(el("div","fact"),icon("trajectory"),el("b","",currentEvents().length),el("span","","events")),add(el("div","fact"),icon("branch"),el("b","",review().files.length),el("span","","changed paths")));
 if(i.peer&&S.cp===p.checkpoints.length)tally.append(button("Consumer verified","inline-verified",()=>change("evidence"),"shield"));
 w.append(tally);strip(w);
 const filters=el("div","filters");for(const [v,t] of [["all","All"],["authority","Authority"],["effects","Effects"]])filters.append(button(t,"filter"+(S.filter===v?" active":""),()=>{S.filter=v;renderMain()}));w.append(section("Execution trajectory",filters));
 const flow=el("div","story");
 for(const c of p.checkpoints.filter(c=>c.number<=S.cp)){
   const es=p.events.filter(e=>e.checkpoint===c.number&&eventFilter(e));const before=c.number>1?p.checkpoints[c.number-2]:null;const moved=before&&before.git_head!==c.git_head;
   const head=add(button("","phase-head",()=>openInspector({type:"checkpoint",number:c.number})),add(el("div",""),el("b","",c.label),el("small","",dt(c.observed_at)+" · "+short(c.git_head))),pill(moved?"Revision changed":"Git observed",moved?"accent":"",moved?"branch":null));
   const list=es.length?add(el("div","event-list"),...es.map(eventRow)):el("div","phase-empty",c.number===1?"Opening anchor · earlier activity excluded":S.filter==="all"?"No new gateway events in this interval":"No matching events")
   flow.append(add(el("div","phase"+(c.number===S.cp?" active":"")),el("div","phase-marker",pad(c.number)),add(el("div","phase-inner"),head,list)))
 }
 w.append(flow,note("Git and gateway activity were observed together. This is not proof that an agent authored a particular commit."))
}
function operationStates(){
 const rows=currentEvents(),ids=[...new Set(rows.map(e=>e.operation))];
 return ids.map(id=>{const o=op(id),events=rows.filter(e=>e.operation===id),last=[...events].reverse().find(e=>["decision","settlement","owner_approval","owner_revocation","dispatch_intent"].includes(e.kind))||events[events.length-1];let state=last.kind==="decision"?last.data.decision.status:last.kind==="settlement"?last.data.report.status:last.kind==="owner_approval"?"owner_approved":last.kind==="owner_revocation"?"approval_required":last.kind==="dispatch_intent"?"uncertain":"unknown";return {...o,events,state}})
}
function operations(){
 const w=sessionHead("Operations","Effect history for the selected replay checkpoint. Select an operation to see the exact decisions and settlement.");
 strip(w);const os=operationStates(),table=el("table","operation-table"),thead=el("thead"),tr=el("tr");for(const v of ["OPERATION","OBSERVED STATUS","PRINCIPAL","EVENTS"])tr.append(el("th","",v));thead.append(tr);table.append(thead);let tb=el("tbody");
 for(const o of os){const row=el("tr");row.tabIndex=0;row.setAttribute("role","button");row.setAttribute("aria-label","Operation "+o.principal+" "+o.verb);const go=()=>openInspector({type:"operation",id:o.id});row.onclick=go;row.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();go()}};add(row,add(el("td",""),el("b","",o.service+" / "+o.verb),el("small","mono",short(o.id,14))),add(el("td",""),pill(stateLabel(o.state),styleState(o.state))),el("td","",o.principal),el("td","mono",o.events.length));tb.append(row)}
 table.append(tb);w.append(section("Operation ledger",os.length+" operations"),add(el("div","surface"),table));if(!os.length)w.append(el("div","empty","No mediated operation yet at this checkpoint."))
}
function revisionPair(base,head,labelA="BASE REVISION",labelB="OBSERVED HEAD"){
 return add(el("div","surface revision-summary"),add(el("div",""),el("small","",labelA),el("strong","",short(base,12)),el("p","",base)),icon("arrow"),add(el("div",""),el("small","",labelB),el("strong","",short(head,12)),el("p","",head)))
}
function diffBox(file,r){
 const box=el("div","diff");if(!file.hunks.length)return add(box,el("div","empty","No exact text hunk captured."));
 const i=Math.max(0,Math.min(S.hunk,file.hunks.length-1)),h=file.hunks[i],nav=el("div","diff-nav");
 const prev=button("Previous","button",()=>{S.hunk=i-1;S.line=null;renderMain()});prev.disabled=i===0;
 const next=button("Next","button",()=>{S.hunk=i+1;S.line=null;renderMain()});next.disabled=i===file.hunks.length-1;
 nav.append(prev,el("span","", "Hunk "+(i+1)+" / "+file.hunks.length+" · @@ "+h.old_start+" → "+h.new_start+" @@"),next);box.append(nav);
 const lines=el("div","diff-hunk");
 for(const row of h.lines){lines.append(add(el("div","line "+row.kind+(S.line!==null&&row.new===S.line?" highlight":"")),el("span","ln",row.old??""),el("span","ln",row.new??""),el("span","sign",row.kind==="add"?"+":row.kind==="remove"?"−":" "),el("span","code",row.text)));
   for(const finding of r.findings.filter(f=>f.path===file.path&&f.line===row.new&&row.new!=null))lines.append(add(el("div","finding-anchor"),el("b","",finding.rule+" · "),el("span","",finding.message)))
 }
 return add(box,lines)
}
function locateFinding(f){const r=review(),l=r.layers.find(x=>x.paths.includes(f.path)),file=r.files.find(x=>x.path===f.path);if(!l||!file)return;S.screen="changes";S.layer=l.id;S.file=f.path;S.line=f.line;S.hunk=Math.max(0,file.hunks.findIndex(h=>h.lines.some(row=>row.new===f.line)));S.inspector=true;S.selected={type:"finding",path:f.path,line:f.line,rule:f.rule};render();requestAnimationFrame(()=>{const target=main.querySelector(".line.highlight");target?.scrollIntoView({block:"center"})})}
function renderReview(w,r){
 if(!r.layers.some(l=>l.id===S.layer))S.layer=(r.layers.find(l=>l.findings)||r.layers.find(l=>l.changed_symbols)||r.layers[0])?.id||null;
 w.append(section("Explain the change",r.layers.length+" layers · "+r.files.length+" paths"));
 if(!S.layer){w.append(add(el("div","surface"),el("div","empty","No changes against the comparison base at this checkpoint.")));return}
 const l=r.layers.find(x=>x.id===S.layer),list=el("div","review-list"),detail=el("div","review-detail");list.append(el("div","review-list-head","Logical reading order"));
 for(const layer of r.layers){const b=button("","layer-choice"+(S.layer===layer.id?" active":""),()=>{S.layer=layer.id;S.file=null;S.hunk=0;S.line=null;renderMain()});add(b,el("span","ordinal",pad(layer.number)),add(el("div",""),el("b","",layer.title),el("small","",layer.paths.length+" "+(layer.paths.length===1?"file":"files")+(layer.findings?" · "+layer.findings+" "+(layer.findings===1?"finding":"findings"):""))));list.append(b)}
 add(detail,el("h3","",l.title),el("p","",l.declared_context?.length?l.declared_context.map(x=>x.description).join(" "):l.explanation),add(el("div","pills"),pill(l.declared_context?.length?"Reviewer-declared context":"Observed source relations"),pill(l.cycle?"Dependency cycle":l.changed_symbols+" changed "+(l.changed_symbols===1?"definition":"definitions"),l.cycle?"warn":"")));
 const defs=l.paths.flatMap(path=>r.files.find(f=>f.path===path).symbols.map(s=>({path,...s})));
 if(defs.length)detail.append(add(el("div","definition-list"),el("div","definition-title","Changed definitions"),...defs.slice(0,6).map(s=>add(button("","definition-row",()=>{S.file=s.path;S.hunk=0;S.line=null;renderMain();openInspector({type:"file",path:s.path})}),pill(s.change,s.change==="removed"?"bad":s.change==="added"?"ok":""),el("span","mono",s.name),el("small","","L"+s.start)))));
 if(l.depends_on.length)detail.append(add(el("div","dep-list"),el("span","","Prerequisites"),...l.depends_on.map(id=>{const d=r.layers.find(x=>x.id===id);return button(pad(d.number)+" "+d.title,"dependency",()=>{S.layer=id;S.file=null;S.line=null;renderMain()})})));
 for(const path of l.paths){const f=r.files.find(x=>x.path===path),selected=S.file===path,row=button("","file-row"+(selected?" active":""),()=>{S.file=selected?null:path;S.hunk=0;S.line=null;renderMain();if(!selected)openInspector({type:"file",path})});add(row,icon("file"),add(el("div",""),el("b","",path),el("small","",f.analysis)),add(el("span","file-count"),el("span","", "+"+f.additions),el("span","", "−"+f.deletions)));detail.append(row);if(selected)detail.append(diffBox(f,r))}
 w.append(add(el("div","surface review-grid"),list,detail));
 if(r.findings.length){const panel=el("div","surface");for(const f of r.findings)panel.append(add(el("div","finding-row"),pill(f.severity,f.severity==="blocking"?"bad":"warn"),add(el("div","finding-text"),el("b","",f.rule),el("p","",f.path+(f.line==null?"":" : "+f.line)+" · "+f.message)),button("Inspect","button",()=>locateFinding(f),"arrow")));w.append(section("Findings",r.findings.length+" "+(r.findings.length===1?"observation":"observations")),panel)}
}
function changes(){
 const i=current(),r=review(),w=i.kind==="session"?sessionHead("Changes","Understand the change first; inspect exact source only when it matters."):reviewHead("Explain","The reviewed revision stays readable even when the observed target moves.");
 if(i.kind==="session"){strip(w);w.append(revisionPair(r.snapshot.base,r.snapshot.head))}
 else{const g=i.governance;if(g.state==="stale_review")w.append(attention("This review is stale","The previously reviewed snapshot differs from the observed target. Approval cannot carry over.",button("See why","button",()=>change("controls"),"arrow")));w.append(revisionPair(g.reviewed_head,g.current_head,"REVIEWED HEAD","OBSERVED TARGET"))}
 w.append(add(el("div","pills"),pill("Captured checks: "+stateLabel(r.native.readiness),styleState(r.native.readiness)),pill("Snapshot "+short(r.snapshot_id,12)),pill(i.kind==="session"?"Committed comparison":"Historical review")));
 renderReview(w,r);
 if(i.kind==="session"){const c=checkpoint();w.append(section("Git history",c.history.truncated?"Bounded list":"Observed immutable revisions"));const panel=el("div","surface");for(const h of c.history.commits)panel.append(add(el("div","sentinel"),icon("branch"),add(el("div",""),el("b","",h.subject),el("p","mono",short(h.oid,14))),el("small","",dt(h.committed_at))));if(!c.history.commits.length)panel.append(el("div","empty","No commits since opening revision."));w.append(panel);if(!c.history.previous_is_ancestor)w.append(attention("Non-fast-forward movement","Previous checkpoint is not an ancestor of this revision.",null));w.append(section("Local branches","Observed, never modified"),add(el("div","surface"),...c.branches.refs.map(b=>add(el("div","sentinel"),icon("branch"),el("b","",b.ref.replace("refs/heads/","")),pill(short(b.oid))))))}
}
function checksPanel(checks,required){return add(el("div","surface"),...checks.map(c=>add(el("div","sentinel"),icon(c.status==="pass"?"check":c.status==="fail"?"deny":"info"),add(el("div",""),el("b","",c.id+" · "+(required.includes(c.id)?"required":"advisory")),el("p","",c.detail)),pill(c.status,styleState(c.status)))))}
function controls(){
 const i=current();
 if(i.kind==="session"){const w=sessionHead("Controls","Inspect recorded authority decisions, owner approvals and denial reasons. No browser action grants new authority.");strip(w);const es=currentEvents().filter(e=>["decision","owner_approval","owner_revocation"].includes(e.kind));w.append(section("Authority ledger",es.length+" events"),add(el("div","surface"),...es.map(eventRow)));if(!es.length)w.append(el("div","empty","No recorded decisions at this checkpoint."));w.append(hint("Native outcomes reflect the considered inputs at the time, not a live approval API. Owner changes must go through the existing trusted gateway."));return}
 const g=i.governance,w=reviewHead("Control","Exact revision binding, independently recaptured check results and the historical owner decision.");
 w.append(attention(stateLabel(g.state),g.reviewed_report===g.current_report?"Reviewed report matched the observed target.":"Report or target drift invalidated prior approval.",null,g.state==="approved_at_observation"));
 w.append(revisionPair(g.reviewed_head,g.current_head,"REVIEWED","OBSERVED"));
 const rows=[["Snapshot binding",g.reviewed_report===g.current_report?"Exact evidence match":"Different review evidence",g.reviewed_report===g.current_report?"pass":"fail"],["Required checks",g.native_readiness,g.native_readiness==="ready_for_review"?"pass":g.native_readiness==="blocked"?"fail":"unknown"],["Native gate",g.native_gate.reason,g.native_gate.status==="admitted"?"pass":"unknown"],["Owner decision",g.revoked?"Revoked":g.approval?"Expires "+dt(g.approval.expires):"No valid current approval",g.state==="approved_at_observation"?"pass":"unknown"]];
 w.append(section("Decision path","Recorded "+dt(g.observed_at)),add(el("div","surface"),...rows.map(([t,d,s],n)=>add(el("div","sentinel"),pill(pad(n+1)),add(el("div",""),el("b","",t),el("p","",d)),pill(s,styleState(s))))));
 if(g.historical_approval)w.append(hint("Historical approval · "+g.historical_approval.approval.principal+" · policy revision "+g.historical_approval.policy_epoch+" · "+(g.historical_approval.revoked?"invalidated":"recorded")+"; not live authority.",true));
 w.append(section("Observed checks","Recomputed by owner preflight"),checksPanel(g.checks,g.required));
 const c=g.comparison;w.append(section("Incremental evidence","Exact unchanged blob identities"),add(el("div","summary-line"),metric(c.carried.length,"Carried","Identical observations"),metric(c.observed.length,"Changed/new","Needs review"),metric(c.unmatched_prior.length,"Unmatched","Not proven resolved")),hint(c.limitation))
}
function keyval(k,v){return add(el("dl","keyval"),el("dt","",k),el("dd","",v??"Not recorded"))}
function evidence(){
 const i=current(),w=i.kind==="session"?sessionHead("Evidence","Trace the exact recorded source and native verification; a portable observation never grants an effect or merge."):reviewHead("Evidence","Inspect the captured review and its recorded governance observation; not a live authorization.");
 if(i.kind==="session"){
 const p=projection(),c=checkpoint(),peer=i.peer;strip(w);
 if(peer&&S.cp===p.checkpoints.length){w.append(section("Recorded consumer verification",pill("Verified","ok","check")),add(el("div","surface meta-table"),keyval("Issuer",peer.issuer),keyval("Audience",peer.audience),keyval("Pinned key fingerprint",peer.key_id),keyval("Operation",peer.binding.operation_id),keyval("Observed state",stateLabel(peer.binding.state)),keyval("Consumed nonce",peer.nonce),keyval("Verified at",dt(peer.verified_at)),keyval("Observation expiry",dt(peer.expires_at)),keyval("Envelope digest",peer.envelope_digest)),button("Export recorded verification","button",()=>download("ominus-accepted-observation.json",peer),"export"),hint("This is a previously recorded consumer verification, not a new signature check or live trust/expiry decision."));
 }else if(peer)w.append(hint("The recorded consumer verification belongs to the final checkpoint, not this historical position."));
 w.append(section("Source identities"),add(el("div","surface meta-table"),keyval("Session ID",p.session_id),keyval("Native engine SHA-256",p.engine_sha256),keyval("Checkpoint head",c.checkpoint_hash),keyval("Gateway head",c.gateway_head),keyval("Review snapshot",c.review.snapshot_id),keyval("Review report",c.review.report_digest)));
 if(S.cp===p.checkpoints.length)w.append(button("Export session observation","button",()=>download("ominus-work-observation.json",i.receipt),"export"));else w.append(button("Export exact checkpoint review","button",()=>download("ominus-review-record.json",c.review),"export"));
 w.append(section("Trust boundary"),add(el("div","surface pad"),...p.limitations.map(x=>hint(x))));
 }else{
 const g=i.governance,r=i.review;w.append(section("Review and policy identities"),add(el("div","surface meta-table"),keyval("Reviewed snapshot",g.reviewed_snapshot),keyval("Current snapshot",g.current_snapshot),keyval("Reviewed report",g.reviewed_report),keyval("Current report",g.current_report),keyval("Request digest",g.request_digest),keyval("Policy digest",g.policy_digest),keyval("Observation receipt",g.receipt_digest),keyval("Native engine",g.engine_sha256)),button("Export review observation","button",()=>download("ominus-review-observation.json",g),"export"),section("Trust boundary"),add(el("div","surface pad"),...g.limitations.map(x=>hint(x))));}
}
function allWork(){
 const w=page("Your work","Workspace / Records","Open a session, review a captured change, or follow a specific evidence trail. Only explicitly selected local sources are included.");
 const renderItem=i=>{const is=i.kind==="session",p=i.projection;return add(button("","event-row",()=>choose(i.id)),add(el("span","event-icon"),icon(is?"trajectory":"layers")),add(el("span","event-copy"),el("b","",i.title),el("small","",is?p.repo_label+" · "+p.checkpoints.length+" checkpoints · "+p.events.length+" events":stateLabel(i.governance.state)+" · "+i.review.files.length+" paths")),icon("chevron"))};
 if(sessions.length)w.append(section("Sessions",sessions.length+" sources"),add(el("div","surface"),...sessions.map(renderItem)));
 if(reviews.length)w.append(section("Review cases",reviews.length+" records"),add(el("div","surface"),...reviews.map(renderItem)));
 w.append(note("No hidden discovery, network traffic or live execution from this workspace."))
}
function defaultInspector(){
 const i=current(),p=i.projection;
 if(i.kind==="review"){const g=i.governance;return [el("div","inspect-kicker","Review observation"),el("h2","inspect-title",stateLabel(g.state)),el("p","inspect-summary",i.source),pill("Historical only","warn"),keyval("Observed at",dt(g.observed_at)),keyval("Policy revision",g.policy_epoch),keyval("Principal",g.principal),keyval("Native readiness",stateLabel(g.native_readiness)),keyval("Receipt",short(g.receipt_digest,18)),button("Inspect control decision","button full-width",()=>change("controls"),"shield"),hint("Select a layer, file or finding to inspect source evidence.")]}
 const c=checkpoint(),os=operationStates(),parts=[el("div","inspect-kicker","Session at checkpoint "+pad(S.cp)),el("h2","inspect-title",c.label),el("p","inspect-summary","Observed "+dt(c.observed_at)+" · "+p.branch.replace("refs/heads/","")),add(el("div","pills"),pill(short(c.git_head,12),"","branch"),pill("Captured record")),el("h3","inspect-section","Observed outcomes")];
 for(const o of os)parts.push(add(button("","ins-op",()=>openInspector({type:"operation",id:o.id})),add(el("span","event-icon "+styleState(o.state)),icon(o.state==="committed"?"check":o.state==="denied"?"deny":"clock")),add(el("div",""),el("b","",o.principal),el("small","",o.service+" / "+o.verb)),pill(stateLabel(o.state),styleState(o.state))));
 if(!os.length)parts.push(el("p","inspect-summary","No mediated operations in this interval."));
 parts.push(el("h3","inspect-section","Source anchors"),keyval("Observed HEAD",c.git_head),keyval("Gateway sequence",c.gateway_seq),keyval("Checkpoint digest",short(c.checkpoint_hash,18)));
 if(i.peer&&S.cp===p.checkpoints.length)parts.push(button("Recorded consumer verification","button full-width",()=>change("evidence"),"shield"));
 parts.push(hint("Select an event for its exact native input and recorded receipt."));return parts;
}
function rawDetails(data){return add(el("details","details-raw"),el("summary","","Raw evidence"),el("pre","raw",JSON.stringify(data,null,2)))}
function renderInspector(){
 ins.replaceChildren();const i=current(),s=S.selected;$("inspector-heading").textContent=({event:"Event details",operation:"Operation history",file:"Source details",finding:"Finding details",checkpoint:"Checkpoint details"})[s?.type]||"Source details";
 if(!s){ins.append(...defaultInspector());return}
 if(s.type==="event"&&i.kind==="session"){const e=projection().events.find(e=>e.seq===s.seq),o=op(e.operation);if(!e){ins.append(...defaultInspector());return}
 add(ins,el("div","inspect-kicker","Event #"+pad(e.seq)+" · "+tm(e.at)),el("h2","inspect-title",e.label),el("p","inspect-summary",e.detail),pill(e.verification||"Recorded event",e.verification?"ok":""),keyval("Principal",o?.principal),keyval("Operation",e.operation),keyval("Checkpoint",pad(e.checkpoint)+" · "+projection().checkpoints[e.checkpoint-1].label),keyval("Event digest",e.hash));
 if(e.data.input)add(ins,keyval("Request digest",e.data.input.request_digest),keyval("Policy digest",e.data.input.policy_digest));if(e.data.journal_digest)add(ins,keyval("Journal digest",e.data.journal_digest));
 add(ins,rawDetails(e.data),button("Operation history","button full-width",()=>openInspector({type:"operation",id:e.operation}),"arrow"));return;
 }
 if(s.type==="operation"&&i.kind==="session"){const o=operationStates().find(o=>o.id===s.id);if(!o){ins.append(...defaultInspector());return}
 add(ins,el("div","inspect-kicker",o.principal),el("h2","inspect-title",o.service+" / "+o.verb),pill(stateLabel(o.state),styleState(o.state)),keyval("Operation ID",o.id),keyval("Observed events",o.events.length),...o.events.map(eventRow));return}
 if(s.type==="checkpoint"&&i.kind==="session"){const c=projection().checkpoints.find(c=>c.number===s.number);add(ins,el("div","inspect-kicker","Checkpoint "+pad(c.number)),el("h2","inspect-title",c.label),el("p","inspect-summary",dt(c.observed_at)+" · exact captured revision"),keyval("Git HEAD",c.git_head),keyval("Gateway sequence",c.gateway_seq),keyval("Checkpoint digest",c.checkpoint_hash),button("Open changes","button full-width",()=>{S.cp=c.number;change("changes")},"branch"));return}
 if(s.type==="file"||s.type==="finding"){
 const r=review(),f=r.files.find(x=>x.path===s.path);if(!f){ins.append(...defaultInspector());return}
 add(ins,el("div","inspect-kicker",s.type==="finding"?"Source-anchored finding":"Changed file"),el("h2","inspect-title",f.path),pill(f.analysis),keyval("Old Git object",f.old_oid),keyval("New Git object",f.new_oid),keyval("Change","+"+f.additions+" / −"+f.deletions));
 for(const symbol of f.symbols)add(ins,keyval(symbol.change+" definition",symbol.name+" · L"+symbol.start));
 for(const finding of r.findings.filter(x=>x.path===s.path))add(ins,el("div","hint important",finding.rule+" · "+finding.message));
 if(f.imports.length)add(ins,keyval("Observed changed imports",f.imports.map(x=>x.target).join(", ")));
 return}
 ins.append(...defaultInspector())
}
function renderMain(){if(S.screen==="all")allWork();else if(S.screen==="activity")activity();else if(S.screen==="operations")operations();else if(S.screen==="changes")changes();else if(S.screen==="controls")controls();else evidence()}
function render(){
 renderNav();renderMain();renderInspector();layoutInspector();
}
function allSearch(){
 const out=[];
 for(const x of D.items){
   out.push({title:x.title,sub:x.kind==="session"?"Session":"Review case",ico:x.kind==="session"?"trajectory":"layers",run:()=>choose(x.id)});
   if(x.kind==="session"){
     for(const c of x.projection.checkpoints)out.push({title:c.label,sub:x.title+" · checkpoint "+c.number,ico:"branch",run:()=>{choose(x.id,"changes");scrub(c.number)}});
     for(const e of x.projection.events)out.push({title:e.label,sub:x.title+" · event #"+e.seq+" · "+e.detail,ico:eventIcon(e),run:()=>{choose(x.id);scrub(e.checkpoint);openInspector({type:"event",seq:e.seq});main.querySelector('[data-event="'+e.seq+'"]')?.scrollIntoView({block:"center"})}});
   }
   const r=x.kind==="session"?x.projection.checkpoints.at(-1).review:x.review;
   for(const f of r.files)out.push({title:f.path,sub:x.title+" · changed source",ico:"file",run:()=>{choose(x.id,"changes");S.layer=r.layers.find(l=>l.paths.includes(f.path))?.id;S.file=f.path;renderMain();openInspector({type:"file",path:f.path})}});
 }
 return out
}
function renderSearch(reset=false){if(reset)picked=0;const query=$("query").value.trim().toLowerCase().split(/\s+/).filter(Boolean);searchEntries=allSearch().filter(e=>query.every(q=>(e.title+" "+e.sub).toLowerCase().includes(q))).slice(0,35);picked=Math.min(picked,Math.max(0,searchEntries.length-1));$("results").replaceChildren(...searchEntries.map((e,n)=>{const b=button("","result"+(n===picked?" active":""),()=>{closePalette();e.run()});return add(b,icon(e.ico),add(el("div",""),el("b","",e.title),el("small","",e.sub)))}));if(!searchEntries.length)$("results").append(el("div","empty","No matching recorded evidence."));$("results").querySelector(".active")?.scrollIntoView({block:"nearest"})}
function openPalette(){if($("palette").open)return;$("palette").showModal();$("query").value="";renderSearch(true);$("query").focus()}
function closePalette(){if($("palette").open)$("palette").close()}
$("query").oninput=()=>renderSearch(true);$("query").onkeydown=e=>{if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();picked=(picked+(e.key==="ArrowDown"?1:-1)+searchEntries.length)%Math.max(1,searchEntries.length);renderSearch()}else if(e.key==="Enter"){e.preventDefault();const r=searchEntries[picked];if(r){closePalette();r.run()}}};
$("palette").addEventListener("click",e=>{if(e.target===$("palette"))closePalette()});
$("search-trigger").onclick=openPalette;document.addEventListener("keydown",e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==="k"){e.preventDefault();openPalette()}else if(e.key==="Escape"){navClose();S.inspector=false;layoutInspector()}else if(e.altKey&&current().kind==="session"&&(e.key==="ArrowLeft"||e.key==="ArrowRight")){e.preventDefault();scrub(Math.min(projection().checkpoints.length,Math.max(1,S.cp+(e.key==="ArrowLeft"?-1:1))))}});
function theme(value){document.documentElement.dataset.theme=value;$("theme").replaceChildren(icon(value==="light"?"moon":"sun"));$("theme").title=value==="light"?"Switch to dark":"Switch to light";try{localStorage.setItem("ominus-console-theme",value)}catch{}}
let remembered="dark";try{remembered=localStorage.getItem("ominus-console-theme")||"dark"}catch{}theme(remembered==="light"?"light":"dark");
$("theme").onclick=()=>theme(document.documentElement.dataset.theme==="light"?"dark":"light");
$("open-nav").onclick=()=>{$("sidebar").classList.add("open");$("overlay").hidden=false};$("close-nav").onclick=navClose;$("overlay").onclick=navClose;
$("toggle-inspector").onclick=()=>{S.inspector=!S.inspector;layoutInspector()};$("close-inspector").onclick=()=>{S.inspector=false;layoutInspector()};
$("top-export").replaceChildren(icon("export"),el("span","","Export"));$("top-export").onclick=()=>{const i=current();if(i.kind==="session"&&S.cp===i.projection.checkpoints.length)download("ominus-work-observation.json",i.receipt);else if(i.kind==="session")download("ominus-checkpoint-review.json",checkpoint().review);else download("ominus-review-observation.json",i.governance)};
if(D.served){const reload=button("Refresh","button secondary",()=>location.reload(),"clock");reload.title="Read the latest retained owner checkpoints";$("top-export").before(reload)}
$("search-icon").append(icon("search"));$("palette-icon").append(icon("search"));$("open-nav").append(icon("menu"));$("toggle-inspector").append(icon("panel"));
render();
