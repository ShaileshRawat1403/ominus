"use strict";
const R=JSON.parse(document.getElementById("review-data").textContent);
const G=JSON.parse(document.getElementById("governance-data").textContent);
const $=id=>document.getElementById(id), main=$("main"), files=new Map(R.files.map(x=>[x.path,x])), layers=new Map(R.layers.map(x=>[x.id,x]));
const fileLayer=new Map(R.layers.flatMap(l=>l.paths.map(p=>[p,l.id])));
let state={view:"overview",layer:null,file:null,hunk:0,focusLine:null}, searchOpen=false;
function el(tag,cl,txt){const x=document.createElement(tag);if(cl)x.className=cl;if(txt!==undefined)x.textContent=String(txt);return x}
function add(parent,...nodes){for(const n of nodes)if(n!==null&&n!==undefined)parent.append(n);return parent}
function button(txt,cl,fn){let b=el("button",cl,txt);b.type="button";b.addEventListener("click",fn);return b}
function chip(txt,cl=""){return el("span","chip "+cl,txt)}
function code(txt){return el("span","chip code",txt)}
function number(n){return String(n).padStart(2,"0")}
function counts(fs){return fs.reduce((v,f)=>[v[0]+f.additions,v[1]+f.deletions], [0,0])}
function countText(fs){const [a,d]=counts(fs);return add(el("div","layer-numbers"),el("span","plus","+"+a),el("span","minus","−"+d))}
function onLayer(l,path=null,line=null){state={view:"layer",layer:l,file:path,hunk:0,focusLine:line};if(path&&line!=null){const f=files.get(path);const i=f.hunks.findIndex(h=>h.lines.some(r=>r.new===line));if(i>=0)state.hunk=i}render();if(path){requestAnimationFrame(()=>{const target=document.getElementById(files.get(path).id);target?.scrollIntoView({block:"start",behavior:"auto"})})}}
function navigate(view){state={view,layer:null,file:null,hunk:0,focusLine:null};render()}
function navItem(label,icon,active,fn,count){const b=button("", "nav-item"+(active?" active":""),fn);if(active)b.setAttribute("aria-current","page");add(b,el("span","nav-icon",icon),el("span","nav-label",label),count!==undefined?el("span","nav-badge",count):null);return b}
function readiness(){const s=R.native.readiness;return chip(s==="blocked"?"Checks blocked":s==="incomplete"?"Coverage incomplete":"Ready for human review",s==="blocked"?"blocked":s==="incomplete"?"incomplete":"ready")}
function sectionTitle(title,sub){return add(el("div","section-head"),el("h2","",title),sub?el("small","",sub):null)}
function title(k,t,d){add(main,el("div","eyebrow",k),el("h1","",t),el("p","lead",d))}
function reviewContext(l){if(l.declared_context?.length)return l.declared_context.map(x=>x.description).join(" ");const fn=l.changed_symbols;return (fn?fn+" changed Python definitions. ":"")+l.paths.length+" changed "+(l.paths.length===1?"path":"paths")+". "+l.explanation}
function gotoFinding(f){const l=fileLayer.get(f.path);if(l)onLayer(l,f.path,f.line)}
function findingRow(f){const row=el("div","finding-row");const s=el("span","severity "+f.severity,f.severity==="blocking"?"BLOCKING":"ATTENTION");const b=add(el("div","finding-copy"),el("b","",f.rule),el("small","",f.path+(f.line==null?"":" : "+f.line)),el("p","",f.message));const open=button("Inspect","subtle",()=>gotoFinding(f));return add(row,s,b,open)}
function checkRow(c){const required=R.native_input.required.includes(c.id);return add(el("div","check-row"),el("span","check-state "+c.status,c.status.toUpperCase()),add(el("div","finding-copy"),el("b","",c.id+" · "+(required?"required":"advisory")),el("p","",c.detail)))}
function layerRow(l){const f=l.paths.map(p=>files.get(p));const b=button("","layer-row",()=>onLayer(l.id));const tags=el("div","layer-tags");tags.append(chip(l.paths.length+" "+(l.paths.length===1?"file":"files")));if(l.declared_context?.length)tags.append(chip("Declared reading order"));if(l.depends_on.length)tags.append(chip("After "+l.depends_on.map(x=>"L"+number(layers.get(x).number)).join(", ")));if(l.findings)tags.append(chip(l.findings+" findings","blocked"));
return add(b,el("span","ordinal",number(l.number)),add(el("div",""),el("h3","",l.title),el("p","",reviewContext(l)),tags),add(countText(f),el("span","arrow","›")))}
function gateLabel(){return ({stale_review:"Reviewed revision is stale",checks_blocked:"Required checks failed",coverage_incomplete:"Required evidence incomplete",approval_required:"Owner approval required",approved_at_observation:"Approved at observation",denied:"Native gate denied"})[G?.state]||"Not observed"}
function gateStrip(){return add(el("div","attention-strip gov-strip"),el("span","attention-dot"+(G.state==="approved_at_observation"?" approved":"")),add(el("div",""),el("b","",gateLabel()),el("small","","Point-in-time · not live merge authority")),state.view==="governance"?chip("Recorded observation"):button("View decision","subtle",()=>navigate("governance")))}
function governanceView(){
  title("REVIEW / CONTROL","Review authority.", "An exact local observation, not a reusable merge token. The reviewed snapshot remains readable even after the target moves.");
  main.append(gateStrip());
  let dates=add(el("div","meta-row"),chip("Observed "+new Date(G.observed_at*1000).toLocaleString()),chip("Policy revision "+G.policy_epoch),chip(G.principal));main.append(dates);
  function revCard(label,head,snap,report){return add(el("div","revision-card"),el("small","",label),el("strong","",head.slice(0,12)),el("p","","Snapshot "+snap.slice(0,16)),el("p","","Report "+report.slice(0,16)))}
  main.append(sectionTitle("Snapshot binding",G.reviewed_report===G.current_report?"Exact evidence match":"Reviewed evidence differs from current"));
  main.append(add(el("div","revision-grid"),revCard("REVIEWED",G.reviewed_head,G.reviewed_snapshot,G.reviewed_report),revCard("OBSERVED TARGET",G.current_head,G.current_snapshot,G.current_report)));
  main.append(sectionTitle("Decision chain","Trusted local recapture → native readiness → owner gate"));
  const panel=el("section","panel");
  const decision=(n,label,detail,status)=>add(el("div","decision-row"),el("span","ordinal",n),add(el("div","finding-copy"),el("b","",label),el("p","",detail)),chip(status,status==="pass"?"ready":status==="fail"?"blocked":"incomplete"));
  panel.append(decision("01","Snapshot and report",G.scope.mode+" · "+G.scope.base_ref+" → "+G.scope.head_ref,G.reviewed_report===G.current_report?"pass":"fail"));
  panel.append(decision("02","Current required evidence",G.required.join(" · "),G.native_readiness==="ready_for_review"?"pass":G.native_readiness==="blocked"?"fail":"unknown"));
  panel.append(decision("03","Native gate for observed target",G.native_gate.reason.replaceAll("_"," "),G.native_gate.status==="admitted"?"pass":"pending"));
  panel.append(decision("04","Owner approval",G.revoked?"Revoked for this request":G.approval?"Expires "+new Date(G.approval.expires*1000).toLocaleString():"No matching current approval",G.state==="approved_at_observation"?"pass":G.revoked?"fail":"pending"));
  main.append(panel);
  if(G.historical_approval && G.reviewed_report!==G.current_report){
    const h=G.historical_approval;
    main.append(add(el("div","context-note"),el("label","","HISTORICAL APPROVAL · NOT VALID FOR CURRENT REVISION"),el("p","",h.approval.principal+" · policy revision "+h.policy_epoch+" · "+(h.revoked?"Revoked":"Original expiry "+new Date(h.approval.expires*1000).toLocaleString()+" · invalidated for current revision"))))
  }
  main.append(sectionTitle("Observed checks","From recapture; not caller claims"),add(el("section","panel"),...G.checks.map(c=>add(el("div","check-row"),el("span","check-state "+c.status,c.status.toUpperCase()),add(el("div","finding-copy"),el("b","",c.id+" · "+(G.required.includes(c.id)?"required":"advisory")),el("p","",c.detail))))));
  const comp=G.comparison;
  main.append(sectionTitle("Evidence since review","Exact source identity only"));
  const comparePanel=el("section","panel");
  for(const [label,list,detail] of [["Exact unchanged paths",comp.exact_unchanged_paths,"Same old/new Git blobs and analysis"],["Changed or new paths",comp.changed_or_new_paths,"Needs a new review"],["No longer in diff",comp.no_longer_in_diff,"Not an inferred resolution"]]){
    comparePanel.append(add(el("div","decision-row"),el("span","ordinal",String(list.length)),add(el("div","finding-copy"),el("b","",label),el("p","",detail),...list.map(x=>el("p","mono",x)))))}
  main.append(comparePanel);
  for(const [label,list,sub] of [["Carried observations",comp.carried,"Uniquely matching exact unchanged source"],["New or changed observations",comp.observed,"No automatic approval carryover"],["Unmatched prior observations",comp.unmatched_prior,"Not proven resolved"]]){
    if(!list.length)continue;main.append(sectionTitle(label,sub),add(el("section","panel"),...list.map(f=>add(el("div","decision-row"),el("span","severity "+f.severity,f.severity.toUpperCase()),add(el("div","finding-copy"),el("b","",f.rule),el("p","",f.path+(f.line==null?"":" : "+f.line)),el("p","",f.message))))))}
  main.append(sectionTitle("Evidence receipt","Owner-local, unsigned"),add(el("div","panel panel-padding"),el("p","scope",G.receipt_digest),...G.limitations.map(x=>el("p","scope",x)),button("Download observation","button",exportGovernance)));
}
function exportGovernance(){const url=URL.createObjectURL(new Blob([JSON.stringify(G,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="ominus-review-observation-"+G.receipt_digest.slice(0,12)+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),100)}
function overview(){
  title("PINNED CHANGE / REVIEW OVERVIEW","Understand the change.","Read the logical sequence first. Open exact changed lines only when a detail needs your attention.");
  add(main,add(el("div","meta-row"),readiness(),code(R.snapshot.base.slice(0,8)+" → "+R.snapshot.head.slice(0,8)),chip(R.snapshot.mode==="staged"?"Staged only":"Committed comparison"),chip("Snapshot "+R.snapshot_id.slice(0,12))));
  if(G)main.append(gateStrip());
  const [a,d]=counts(R.files);
  const stat=(k,v,sub)=>add(el("div","stat"),el("small","",k),el("strong","",v),el("span","",sub));
  add(main,add(el("div","stats"),stat("CHANGE LAYERS",R.layers.length,"Logical reading order"),stat("FILES",R.files.length,"+"+a+" / −"+d+" lines"),stat("FINDINGS",R.findings.length,R.findings.filter(f=>f.severity==="blocking").length+" blocking")));
  if(R.native.readiness!=="ready_for_review"||R.findings.length){const issues=R.checks.filter(c=>c.status!=="pass");const blocking=R.findings.filter(f=>f.severity==="blocking").length;const text=blocking?blocking+" blocking finding"+(blocking===1?"":"s")+" · "+(R.findings.length-blocking)+" other observations":issues.length+" incomplete or failed checks · no release verdict";const strip=add(el("div","attention-strip"),el("span","attention-dot"),add(el("div",""),el("b","","Review needs attention"),el("small","",text)),button(blocking?"View findings":"Inspect evidence","subtle",()=>navigate(blocking?"findings":"evidence")));main.append(strip)}
  add(main,sectionTitle("Read the change",R.layout_digest?"Owner-declared narrative + observed dependencies":"Deterministic source relationships"),add(el("section","panel flow"),...R.layers.map(layerRow)));
  add(main,sectionTitle("Needs attention","Actual findings and coverage gaps"));
  let attention=el("section","panel");R.findings.forEach(f=>attention.append(findingRow(f)));R.checks.filter(c=>c.status!=="pass").forEach(c=>attention.append(checkRow(c)));if(!attention.children.length)attention.append(el("p","panel-padding","No findings from the configured checks. This is not proof of correctness."));main.append(attention);
  if(R.rea_evidence)add(main,add(el("div","notice"),el("b","","REA static evidence"),el("p","",R.rea_evidence.statistics?R.rea_evidence.statistics.parsed_javascript_files+" exact changed JS files parsed; "+R.rea_evidence.relations.length+" validated static import relationships.":"Unavailable; no coverage credited.")));
}
function fileSummary(f){const card=el("article","file-card");card.id=f.id;card.style.scrollMarginTop="80px";
  const selected=state.file===f.path;
  const header=add(el("div","file-header"),add(el("div",""),el("div","file-path",f.path),el("small","file-sub",f.analysis+" · "+f.group_reason)),add(el("div",""),countText([f]),button(selected?"Hide diff":"Read diff","subtle",()=>{state.file=selected?null:f.path;state.hunk=0;state.focusLine=null;render();requestAnimationFrame(()=>document.getElementById(f.id)?.scrollIntoView({block:"nearest"}))})));
  card.append(header);
  if(f.symbols.length||f.imports.length){let info=el("div","file-body");for(const s of f.symbols.slice(0,8)){const node=add(el("div","symbol"),el("span","symbol-tag "+s.change,s.change),el("span","",s.name),el("small","","L"+s.start));info.append(node)}if(f.symbols.length>8)info.append(el("p","",String(f.symbols.length-8)+" more changed definitions in source evidence."));
    for(const d of f.imports){info.append(add(el("div","symbol"),el("span","symbol-tag","imports"),button(d.target+" : "+d.line,"dep-link",()=>onLayer(fileLayer.get(d.target),d.target)),el("small","",d.authority?"REA":"Python AST")))}card.append(info)}
  if(selected)card.append(diffView(f));return card;
}
function diffView(f){const box=el("div","diff-holder");if(!f.hunks.length){box.append(el("p","panel-padding","No text hunk captured (mode-only or unsupported content). Inspect coverage."));return box}
  const i=Math.min(Math.max(0,state.hunk),f.hunks.length-1),h=f.hunks[i];
  const prev=button("‹ Previous","subtle",()=>{state.hunk=i-1;state.focusLine=null;render()});prev.disabled=i===0;
  const next=button("Next ›","subtle",()=>{state.hunk=i+1;state.focusLine=null;render()});next.disabled=i===f.hunks.length-1;
  box.append(add(el("div","hunk-nav"),prev,el("span","", "Hunk "+(i+1)+" / "+f.hunks.length),next));
  box.append(el("div","hunk-bar","@@ −"+h.old_start+","+h.old_count+" +"+h.new_start+","+h.new_count+" @@ "+h.title));const scroll=el("div","diff-scroll");
  for(const line of h.lines){const mark=line.new!==null&&line.new===state.focusLine;
    scroll.append(add(el("div","diff-line "+line.kind+(mark?" highlight":"")),el("span","ln",line.old??""),el("span","ln",line.new??""),el("span","sign",line.kind==="add"?"+":line.kind==="remove"?"−":" "),el("span","code-text",line.text)));
    if(line.new!=null){for(const finding of R.findings.filter(x=>x.path===f.path&&x.line===line.new))scroll.append(add(el("div","finding-anchor"),el("b","",finding.rule+": "),el("span","",finding.message)))}
  }
  box.append(scroll);
  if(state.focusLine!==null&&!h.lines.some(x=>x.new===state.focusLine))box.append(el("div","notice","Finding refers to source line "+state.focusLine+" outside the captured hunk."));
  return box;
}
function layerView(){
  const l=layers.get(state.layer);title("LAYER "+number(l.number)+" / "+number(R.layers.length),l.title,reviewContext(l));
  add(main,add(el("div","meta-row"),chip(l.paths.length+" changed files"),chip(l.changed_symbols+" Python definitions"),chip(l.findings+" findings",l.findings?"blocked":""),l.cycle?chip("Dependency cycle","incomplete"):null));
  for(const item of l.declared_context||[]){main.append(add(el("div","context-note"),el("label","","REVIEWER-DECLARED CONTEXT · NOT MODEL VERIFIED"),el("p","",item.description)))}
  if(l.depends_on.length){const row=add(el("div","dep-row"),el("span","label","READ AFTER"));for(const d of l.depends_on){const ancestor=layers.get(d);row.append(button(number(ancestor.number)+" "+ancestor.title,"dep-link",()=>onLayer(d)))}main.append(row)}
  if(l.findings){main.append(sectionTitle("Findings in this layer"));main.append(add(el("section","panel"),...R.findings.filter(f=>l.paths.includes(f.path)).map(findingRow)))}
  main.append(sectionTitle("Changed source","Select one file and hunk at a time"));
  for(const p of l.paths)main.append(fileSummary(files.get(p)));
  const prev=button("← Previous layer","button",()=>onLayer(R.layers[l.number-2].id));prev.disabled=l.number===1;
  const next=button("Next layer →","button",()=>onLayer(R.layers[l.number].id));next.disabled=l.number===R.layers.length;
  main.append(add(el("div","layer-footer"),prev,next))
}
function findingsView(){title("REVIEW / FINDINGS","Review what's actionable.","Deterministic observations only. A syntactic security pattern is a reason to inspect, not evidence of exploitability.");const panel=el("div","panel");for(const f of R.findings)panel.append(findingRow(f));if(!R.findings.length)panel.append(el("p","panel-padding","No findings from the configured checks."));main.append(panel)}
function evidenceView(){title("REVIEW / EVIDENCE","What the review actually knows.","The source snapshot is immutable. These checks do not grant authority to commit or merge.");main.append(add(el("div","meta-row"),readiness(),code(R.snapshot_id.slice(0,16))));
main.append(sectionTitle("Required and advisory checks"),add(el("div","panel"),...R.checks.map(checkRow)));
if(R.rea_evidence){main.append(sectionTitle("REA analysis"),add(el("div","panel panel-padding"),el("p","",R.rea_evidence.limitation),el("pre","raw",JSON.stringify(R.rea_evidence,null,2))))}
main.append(sectionTitle("Native decision input / output"),add(el("div","panel panel-padding"),el("pre","raw",JSON.stringify({input:R.native_input,output:R.native},null,2))));
main.append(sectionTitle("Limits"),add(el("div","panel panel-padding"),...R.limitations.map(x=>el("p","scope",x)),el("p","scope","Excluded scope: "+R.scope.excluded+(R.scope.untracked_paths==null?"":" · "+R.scope.untracked_paths+" untracked paths"))))
}
function render(){
 $("crumb").textContent=state.view==="layer"?layers.get(state.layer).title:state.view[0].toUpperCase()+state.view.slice(1);$("repo-meta").replaceChildren(el("b","",R.repo_label),el("small","","HEAD "+R.snapshot.head.slice(0,12)));$("layer-count").textContent=number(R.layers.length);
 $("review-nav").replaceChildren(navItem("Overview","◉",state.view==="overview",()=>navigate("overview")),navItem("Findings","◇",state.view==="findings",()=>navigate("findings"),R.findings.length),navItem("Evidence","≡",state.view==="evidence",()=>navigate("evidence")),...(G?[navItem("Control","⊖",state.view==="governance",()=>navigate("governance"))]:[]));
 $("layer-nav").replaceChildren(...R.layers.map(l=>navItem(l.title,number(l.number),state.view==="layer"&&state.layer===l.id,()=>onLayer(l.id),l.findings||undefined)));
 main.replaceChildren();if(state.view==="overview")overview();else if(state.view==="layer")layerView();else if(state.view==="findings")findingsView();else if(state.view==="governance")governanceView();else evidenceView();
 $("footer").textContent="Snapshot "+R.snapshot_id.slice(0,16)+" · Evidence only · Freshness must be rechecked against Git before action.";
 $("rail").classList.remove("open");$("menu-btn").setAttribute("aria-expanded","false");
}
function exportReceipt(){const receipt={format:"ominus.review-receipt.v1",authority:"review_evidence_only",snapshot_id:R.snapshot_id,report_digest:R.report_digest,base:R.snapshot.base,head:R.snapshot.head,mode:R.snapshot.mode,readiness:R.native.readiness,reasons:R.native.reasons,checks:R.checks,limitations:R.limitations};
 const url=URL.createObjectURL(new Blob([JSON.stringify(receipt,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="ominus-review-receipt-"+R.snapshot_id.slice(0,12)+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),100)}
$("export-btn").addEventListener("click",exportReceipt);
$("menu-btn").addEventListener("click",()=>{$("rail").classList.toggle("open");$("menu-btn").setAttribute("aria-expanded",String($("rail").classList.contains("open")))});
function search(){const q=$("search-input").value.trim().toLowerCase();const matches=R.files.filter(f=>!q||f.path.toLowerCase().includes(q)||f.symbols.some(s=>s.name.toLowerCase().includes(q))).slice(0,30);$("search-results").replaceChildren(...matches.map(f=>{const b=button("","search-hit",()=>{toggleSearch(false);onLayer(fileLayer.get(f.path),f.path)});return add(b,el("b","",f.path),el("small","",layers.get(fileLayer.get(f.path)).title))}));if(!matches.length)$("search-results").append(el("p","empty","No matching changed files."))}
function toggleSearch(show=!searchOpen){searchOpen=show;$("search-box").hidden=!show;if(show){$("search-input").focus();search()}else $("search-toggle").focus()}
$("search-toggle").addEventListener("click",()=>toggleSearch());$("search-input").addEventListener("input",search);document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();toggleSearch(true)}if(e.key==="Escape"&&searchOpen)toggleSearch(false)});
render();
