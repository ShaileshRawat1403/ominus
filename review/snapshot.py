"""Local immutable Git review evidence. No checkout, hooks, PR writes or code execution.

Committed comparisons and staged-only comparisons are supported. Source content
comes from immutable Git objects, never from a mutable worktree file. A staged
capture is explicitly rechecked for index drift. Untracked/unstaged are excluded
and disclosed, not silently treated as reviewed.
"""
from __future__ import annotations
import argparse,ast,hashlib,json,os,pathlib,re,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
MAX_FILES=128
MAX_DIFF=4*1024*1024
MAX_BLOB=256*1024
SHA=re.compile(r"^[0-9a-f]{40,64}$")
HUNK=re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")
class ReviewError(ValueError):pass
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def hashbytes(x):return hashlib.sha256(x).hexdigest()
def git(repo,args,allowed=(0,),limit=MAX_DIFF):
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0",GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_NO_REPLACE_OBJECTS="1",LC_ALL="C",GIT_TERMINAL_PROMPT="0")
    p=subprocess.run(["git","--no-pager","--literal-pathspecs","-c","core.fsmonitor=false","-c","core.untrackedCache=false","-C",str(repo),*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=30)
    if p.returncode not in allowed:raise ReviewError("Git inspection failed: "+p.stderr.decode("utf-8","replace")[:240])
    if len(p.stdout)>limit:raise ReviewError("Git capture exceeds size bound; split the comparison")
    return p
def revision(repo,ref):
    if not isinstance(ref,str) or not ref or len(ref)>256:raise ReviewError("bounded Git revision required")
    sha=git(repo,["rev-parse","--verify","--end-of-options",ref+"^{commit}"],limit=512).stdout.decode().strip()
    if not SHA.fullmatch(sha):raise ReviewError("invalid commit identity")
    return sha
def diff_args(mode,base,head):
    return ["diff","--no-ext-diff","--no-textconv","--no-renames","--no-color","--ignore-submodules=none",*(["--cached",base] if mode=="staged" else [base,head])]
def raw_files(raw):
    parts=raw.split(b"\0")
    if parts[-1]!=b"":raise ReviewError("malformed Git raw output")
    parts=parts[:-1]
    if len(parts)%2 or len(parts)//2>MAX_FILES:raise ReviewError(f"comparison exceeds {MAX_FILES} changed paths")
    out=[]
    for i in range(0,len(parts),2):
        m=re.fullmatch(rb":(\d{6}) (\d{6}) ([0-9a-f]{40,64}) ([0-9a-f]{40,64}) ([AMDT])",parts[i])
        if not m:raise ReviewError("unsupported unmerged/rename or malformed raw status")
        path=parts[i+1].decode("utf-8","strict")
        if not path or len(path.encode())>512:raise ReviewError("unsupported long path")
        old,new,o,n,s=[x.decode() for x in m.groups()]
        out.append(dict(path=path,old_mode=old,new_mode=new,old_oid=o,new_oid=n,status=s))
    paths=[x["path"] for x in out]
    if len(set(paths))!=len(paths):raise ReviewError("duplicate Git path")
    return sorted(out,key=lambda x:x["path"])
def identity(repo,mode,base_ref,head_ref):
    base=revision(repo,base_ref);head=revision(repo,head_ref)
    if mode=="staged" and base!=head:raise ReviewError("staged review must compare with current HEAD")
    args=diff_args(mode,base,head)
    raw=git(repo,[*args,"--raw","--no-abbrev","-z"]).stdout
    # Full-index, no text conversion; binary patch identity and exact object
    # IDs are bound. Large captures fail rather than silently truncating.
    patch=git(repo,[*args,"--full-index","--binary","--unified=3"]).stdout
    status=git(repo,["ls-files","--others","--exclude-standard","-z"],limit=MAX_DIFF).stdout if mode=="staged" else b""
    files=raw_files(raw)
    snapshot=dict(schema=1,mode=mode,base=base,head=head,base_ref=base_ref,head_ref=head_ref,raw_sha256=hashbytes(raw),patch_sha256=hashbytes(patch),status_sha256=hashbytes(status) if mode=="staged" else None,paths=len(files))
    return snapshot,files,status
def blob(repo,oid,mode):
    if mode=="000000":return b""
    if mode not in ("100644","100755"):return None
    size=int(git(repo,["cat-file","-s",oid],limit=64).stdout)
    if size>MAX_BLOB:return None
    return git(repo,["cat-file","blob",oid],limit=MAX_BLOB).stdout
def text_blob(b):
    if b is None or b"\0" in b:return None
    try:return b.decode("utf-8","strict")
    except UnicodeDecodeError:return None
def hunks(patch):
    out=[];h=None;old=new=0
    for line in patch.split("\n"):
        m=HUNK.match(line)
        if m:
            a,ac,b,bc,title=m.groups();old=int(a);new=int(b)
            h={"old_start":old,"old_count":int(ac or "1"),"new_start":new,"new_count":int(bc or "1"),"title":title.strip(),"lines":[]}
            out.append(h);continue
        if h is None or not line:continue
        tag=line[0]
        if tag==" ":
            h["lines"].append(dict(kind="context",old=old,new=new,text=line[1:]));old+=1;new+=1
        elif tag=="+":
            h["lines"].append(dict(kind="add",old=None,new=new,text=line[1:]));new+=1
        elif tag=="-":
            h["lines"].append(dict(kind="remove",old=old,new=None,text=line[1:]));old+=1
        elif tag=="\\":h["lines"].append(dict(kind="note",old=None,new=None,text=line))
    return out
def symbols(tree):
    result={}
    def visit(n,prefix=""):
        for child in ast.iter_child_nodes(n):
            if isinstance(child,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
                name=prefix+child.name
                result[name]={"name":name,"kind":"class" if isinstance(child,ast.ClassDef) else "function","start":child.lineno,"end":child.end_lineno or child.lineno,"digest":hashbytes(ast.dump(child,include_attributes=False).encode())}
                if isinstance(child,ast.ClassDef):visit(child,name+".")
    visit(tree)
    return result
def module_name(path):
    p=pathlib.PurePosixPath(path);parts=list(p.parts)
    if p.suffix!=".py":return []
    parts[-1]=p.stem
    if parts[-1]=="__init__":parts.pop()
    if not parts:return []
    names=[".".join(parts)]
    if parts[0]=="src" and len(parts)>1:names.append(".".join(parts[1:]))
    return names
def imports(tree,path,modules):
    out={}
    own=module_name(path)
    pkg=own[0].split(".") if own else []
    if not path.endswith("/__init__.py"):pkg=pkg[:-1]
    def add(m,line):
        matches=modules.get(m,[])
        if not matches:
            # A standalone script can import a sibling module; record the
            # lexical candidate only when an exact changed sibling exists.
            sibling=str(pathlib.PurePosixPath(path).parent / (m.replace(".","/")+".py"))
            matches=[sibling] if any(sibling in v for v in modules.values()) else []
        if len(matches)==1 and matches[0]!=path:
            out[(matches[0],line,m)]=dict(target=matches[0],line=line,module=m)
    for n in ast.walk(tree):
        if isinstance(n,ast.Import):
            for a in n.names:add(a.name,n.lineno)
        elif isinstance(n,ast.ImportFrom):
            if n.level:
                keep=len(pkg)-(n.level-1)
                if keep<0:continue
                base=".".join(pkg[:keep]+([n.module] if n.module else []))
            else:base=n.module or ""
            if base:add(base,n.lineno)
            for a in n.names:
                if a.name!="*":add((base+"." if base else "")+a.name,n.lineno)
    return sorted(out.values(),key=lambda x:(x["target"],x["line"],x["module"]))
def risky_calls(tree):
    # Evidence of exact syntactic pattern only, not proof of exploitability.
    aliases={"subprocess"}
    for n in ast.walk(tree):
        if isinstance(n,ast.Import):
            for a in n.names:
                if a.name=="subprocess":aliases.add(a.asname or a.name)
    out=[]
    for n in ast.walk(tree):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id in aliases and n.func.attr in ("run","call","Popen","check_call","check_output"):
            if any(k.arg=="shell" and isinstance(k.value,ast.Constant) and k.value.value is True for k in n.keywords):
                out.append(("python.shell-true",n.lineno,"Literal shell=True on a subprocess call; inspect input provenance and authority."))
    return out
def finding(rule,path,line,message,severity="major"):
    return dict(id=digest(dict(rule=rule,path=path,line=line,message=message))[:20],rule=rule,path=path,line=line,severity=severity,source="deterministic",message=message)
def status_counts(status,mode):
    # Staged review never reads or filters dirty tracked worktree content.
    # Untracked, non-ignored names are counted but not reviewed.
    return dict(unstaged_paths=None,untracked_paths=len([p for p in status.split(b"\0") if p]) if mode=="staged" else None,
                excluded="All unstaged/untracked changes" if mode=="staged" else "All working tree changes")
def native_plan(data,binary):
    p=subprocess.run([str(binary),"review-plan"],input=canon(data),capture_output=True,text=True,timeout=25)
    try:result=json.loads(p.stdout)
    except ValueError as e:raise ReviewError("native review projection unavailable") from e
    if p.returncode or not result.get("ok"):raise ReviewError("native review projection rejected the input")
    return result
def capture(repo,mode,base_ref,head_ref,binary,layout=None,rea=None):
    repo=pathlib.Path(repo).resolve()
    root=pathlib.Path(git(repo,["rev-parse","--show-toplevel"],limit=4096).stdout.decode().strip()).resolve()
    if root!=repo:raise ReviewError("provide repository root")
    snap,raw,status=identity(repo,mode,base_ref,head_ref)
    files=[];findings=[];errors=[];unparsed=[];trees={};js_blobs={};rea_evidence=None
    modules={}
    for f in raw:
        for m in module_name(f["path"]):modules.setdefault(m,[]).append(f["path"])
    args=diff_args(mode,snap["base"],snap["head"])
    for f0 in raw:
        f=dict(f0);path=f["path"];f["id"]="file-"+digest(path)[:16]
        new=text_blob(blob(repo,f["new_oid"],f["new_mode"]));old=text_blob(blob(repo,f["old_oid"],f["old_mode"]))
        diff=git(repo,[*args,"--full-index","--unified=3","--",path]).stdout.decode("utf-8","replace")
        f["hunks"]=hunks(diff);f["additions"]=sum(row["kind"]=="add" for h in f["hunks"] for row in h["lines"]);f["deletions"]=sum(row["kind"]=="remove" for h in f["hunks"] for row in h["lines"])
        f["analysis"]="text-only";f["symbols"]=[];f["imports"]=[]
        if new is None or old is None:
            f["analysis"]="unsupported-content";errors.append(path)
            findings.append(finding("capture.unsupported",path,None,"Binary, symlink, submodule, oversized or non-UTF-8 content; not inspected.","attention"))
        elif path.endswith(".py") and f["new_mode"]!="000000":
            try:
                tree=ast.parse(new);trees[path]=tree;f["analysis"]="python-ast"
                now=symbols(tree)
                try:prior=symbols(ast.parse(old))
                except SyntaxError:prior={}
                for name,n in sorted(now.items()):
                    if name not in prior or n["digest"]!=prior[name]["digest"]:
                        f["symbols"].append(dict(**n,change="added" if name not in prior else "changed"))
                for name,n in sorted(prior.items()):
                    if name not in now:f["symbols"].append(dict(**n,change="removed"))
                added_lines={row["new"] for h in f["hunks"] for row in h["lines"] if row["kind"]=="add"}
                for rule,line,msg in risky_calls(tree):
                    if line in added_lines:findings.append(finding(rule,path,line,msg,"attention"))
            except SyntaxError as ex:
                f["analysis"]="syntax-error";findings.append(finding("python.syntax",path,ex.lineno,ex.msg,"blocking"))
        elif path.endswith(".json") and f["new_mode"]!="000000":
            try:json.loads(new);f["analysis"]="json-parse"
            except ValueError as ex:findings.append(finding("json.syntax",path,getattr(ex,"lineno",None),"Invalid JSON document","blocking"));f["analysis"]="syntax-error"
        elif f["new_mode"]!="000000" and pathlib.PurePosixPath(path).suffix.lower() not in (".md",".txt",".yaml",".yml",".toml",".ini",".cfg",".rst"):
            if path not in ("LICENSE","Makefile",".gitignore"):f["analysis"]="unparsed-code";unparsed.append(path)
            if pathlib.PurePosixPath(path).suffix.lower() in (".js",".mjs",".cjs",".jsx",".ts",".tsx") and new is not None:js_blobs[path]=new.encode("utf-8")
        checked=git(repo,[*args,"--check","--",path],allowed=(0,2,3))
        check=checked.stdout.decode("utf-8","replace")
        if checked.returncode and not check:findings.append(finding("git.diff-check",path,None,"Git diff check failed without a line-level diagnostic","blocking"))
        if check:
            for msg in check.splitlines():
                if not msg.startswith(("+","-"," ")):
                    m=re.search(r":(\d+):",msg)
                    findings.append(finding("git.diff-check",path,int(m.group(1)) if m else None,msg[:300],"blocking"))
        files.append(f)
    for f in files:
        if f["path"] in trees:f["imports"]=imports(trees[f["path"]],f["path"],modules)
    if rea and js_blobs:
        try:
            from rea_adapter import analyze
            rea_evidence=analyze(rea,js_blobs)
            parsed=set(rea_evidence["parsed"])
            for f in files:
                if f["path"] in parsed:
                    f["analysis"]="rea-js-static"
                    if f["path"] in unparsed:unparsed.remove(f["path"])
                    f["imports"].extend(dict(target=d["target"],line=d["line"],module=d["module"],authority=d["authority"],edge_id=d["edge_id"]) for d in rea_evidence["relations"] if d["source"]==f["path"])
        except (ValueError,OSError,KeyError,subprocess.SubprocessError):
            rea_evidence={"adapter":"REA static JavaScript","status":"unavailable","limitation":"Analyzer did not yield bounded, validated observations; no coverage credit."}
    # Group test modules with their actual uniquely matching changed import
    # instead of putting all tests in a different directory bucket.
    bypath={f["path"]:f for f in files};groups={};declared={};path_group={}
    if layout is not None:
        if not isinstance(layout,dict) or set(layout)!={"format","groups"} or layout["format"]!="ominus.review-layout.v1" or not isinstance(layout["groups"],list) or len(layout["groups"])>128:raise ReviewError("invalid owner-provided layout")
        for g in layout["groups"]:
            if not isinstance(g,dict) or set(g)!={"id","title","description","paths","depends_on"} or not isinstance(g["id"],str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",g["id"]):raise ReviewError("invalid declared layer")
            key="declared:"+g["id"]
            if key in declared or not isinstance(g["title"],str) or not 1<=len(g["title"])<=80 or not isinstance(g["description"],str) or len(g["description"])>500 or not isinstance(g["paths"],list) or not g["paths"] or not isinstance(g["depends_on"],list):raise ReviewError("invalid declared layer contents")
            if any(not isinstance(x,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",x) for x in g["depends_on"]):raise ReviewError("invalid declared dependency")
            if len(set(g["depends_on"]))!=len(g["depends_on"]):raise ReviewError("duplicate declared dependency")
            for path in g["paths"]:
                if not isinstance(path,str) or path not in bypath or path in path_group:raise ReviewError("layout path missing or assigned twice")
                path_group[path]=key
            declared[key]=g
    for f in files:
        path=f["path"];stem=pathlib.PurePosixPath(path).stem
        is_test=stem.startswith("test_") or stem.endswith("_test")
        if path in path_group:group=path_group[path];reason="owner-provided logical change grouping"
        elif is_test:
            possible=sorted({d["target"] for d in f["imports"] if not pathlib.PurePosixPath(d["target"]).stem.startswith("test_")})
            exact=[x for x in possible if stem in ("test_"+pathlib.PurePosixPath(x).stem,pathlib.PurePosixPath(x).stem+"_test")]
            target=exact[0] if len(exact)==1 else possible[0] if len(possible)==1 else None
            group="file:"+target if target else "tests:unlinked"
            reason="test import anchors this verification to its implementation" if target else "test relation not unambiguous"
        elif pathlib.PurePosixPath(path).suffix.lower() in (".md",".rst",".txt"):group="docs:changes";reason="supporting documentation"
        else:group="file:"+path;reason="changed implementation or definition"
        f["group"]=group;f["group_reason"]=reason
        groups.setdefault(group,[]).append(path)
    deps={g:set() for g in groups}
    for key,g in declared.items():
        for d in g["depends_on"]:
            target="declared:"+d
            if target not in declared or target==key:raise ReviewError("missing/self declared dependency")
            deps[key].add(target)
    for f in files:
        for d in f["imports"]:
            target=bypath[d["target"]]["group"]
            if target!=f["group"]:deps[f["group"]].add(target)
    check_data=[
        dict(id="capture",status="unknown" if errors else "pass",detail="All changed text captured" if not errors else "Uninspected content: "+", ".join(errors)),
        dict(id="diff-check",status="fail" if any(x["rule"]=="git.diff-check" for x in findings) else "pass",detail="Git diff --check on each changed path"),
        dict(id="syntax",status="fail" if any(x["rule"] in ("python.syntax","json.syntax") for x in findings) else "unknown" if unparsed else "pass",detail="Python AST / JSON syntax and optional verified REA JS parse observations"+("; unparsed code: "+", ".join(unparsed) if unparsed else "")),
        dict(id="tests",status="unknown",detail="No project code or test command executed. Test changes are not test results.")
    ]
    native_input=dict(schema=1,groups=[dict(id=g,dependencies=sorted(deps[g])) for g in sorted(groups)],required=["capture","diff-check","syntax"],checks=[dict(id=c["id"],status=c["status"]) for c in check_data])
    native=native_plan(native_input,binary)
    # Reobserve the selected refs and index/diff after all analysis. Never
    # silently combine differing snapshots. For staged-only, disclose excluded
    # local changes from the same status observation.
    after,_,_=identity(repo,mode,base_ref,head_ref)
    if after!=snap:raise ReviewError("Git comparison changed during capture; rerun")
    layers=[]
    for i,l in enumerate(native["layers"],1):
        paths=[p for g in l["groups"] for p in groups[g]]
        if l["cycle"]:title="Interdependent changes"
        elif l["id"] in declared:title=declared[l["id"]]["title"]
        elif l["id"]=="docs:changes":title="Supporting documentation"
        elif l["id"]=="tests:unlinked":title="Unlinked verification"
        else:
            main=l["id"].removeprefix("file:")
            title=pathlib.PurePosixPath(main).stem.replace("_"," ").replace("-"," ").capitalize()
        layers.append(dict(id=l["id"],number=i,title=title,groups=l["groups"],depends_on=l["dependencies"],cycle=l["cycle"],paths=paths,
            explanation=("Read as one inseparable layer: the observed import graph has a cycle." if l["cycle"] else "Dependencies are shown before this layer." if l["dependencies"] else "No changed prerequisite was observed by the supported parser."),
            declared_context=[dict(title=declared[g]["title"],description=declared[g]["description"],declared_dependencies=declared[g]["depends_on"]) for g in l["groups"] if g in declared],
            changed_symbols=sum(len(bypath[p]["symbols"]) for p in paths),findings=sum(x["path"] in paths for x in findings)))
    report=dict(format="ominus.review.v1",snapshot=snap,snapshot_id=digest(snap),repo_label=root.name,scope=status_counts(status,mode),layout_digest=digest(layout) if layout is not None else None,layers=layers,files=files,findings=sorted(findings,key=lambda x:(x["path"],x["line"] or 0,x["rule"])),checks=check_data,rea_evidence=rea_evidence,native_input=native_input,native=native,
       limitations=["Review readiness is evidence only, not approval, a GitHub check or merge authority.","Relationships are limited to uniquely resolved changed Python imports and optional exact-digest REA JavaScript static edges; other languages and dynamic references may be missing.","No project code or untrusted test commands were executed.","Grouping uses declared observed graph and test imports, not inferred business intent.","Git objects are inspected read-only; evidence is local and not independently signed."])
    report["report_digest"]=digest(report)
    return report
def receipt(r):
    if not verify_report(r):raise ReviewError("report digest mismatch")
    return dict(format="ominus.review-receipt.v1",authority="review_evidence_only",snapshot_id=r["snapshot_id"],report_digest=r["report_digest"],base=r["snapshot"]["base"],head=r["snapshot"]["head"],mode=r["snapshot"]["mode"],readiness=r["native"]["readiness"],reasons=r["native"]["reasons"],checks=r["checks"],limitations=r["limitations"])
def verify_report(r):
    if not isinstance(r,dict) or r.get("format")!="ominus.review.v1":return False
    payload={k:v for k,v in r.items() if k!="report_digest"}
    return r.get("report_digest")==digest(payload) and r.get("snapshot_id")==digest(r["snapshot"])
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="cmd",required=True)
    s=sub.add_parser("capture");s.add_argument("--repo",required=True);s.add_argument("--base");s.add_argument("--head",default="HEAD");s.add_argument("--staged",action="store_true");s.add_argument("--out",required=True);s.add_argument("--layout",help="Explicit owner-provided layer grouping and dependencies");s.add_argument("--rea",help="Owner-configured REA executable for static JS coverage");s.add_argument("--binary",default=str(ROOT/"bin/ominus"))
    v=sub.add_parser("freshness");v.add_argument("--repo",required=True);v.add_argument("report")
    w=sub.add_parser("receipt");w.add_argument("report")
    a=p.parse_args()
    try:
        if a.cmd=="capture":
            if a.staged and (a.base or a.head!="HEAD"):raise ReviewError("--staged compares index against HEAD; do not supply revisions")
            if not a.staged and not a.base:raise ReviewError("committed review requires --base")
            r=capture(a.repo,"staged" if a.staged else "committed","HEAD" if a.staged else a.base,a.head,a.binary,layout=json.loads(pathlib.Path(a.layout).read_bytes()) if a.layout else None,rea=a.rea)
            with open(a.out,"x",encoding="utf-8") as f:json.dump(r,f,indent=2,ensure_ascii=True)
            print(json.dumps(dict(snapshot=r["snapshot_id"],readiness=r["native"]["readiness"],layers=len(r["layers"]),files=len(r["files"]),findings=len(r["findings"]))))
        elif a.cmd=="receipt":
            print(json.dumps(receipt(json.loads(pathlib.Path(a.report).read_bytes())),indent=2))
        else:
            r=json.loads(pathlib.Path(a.report).read_bytes())
            if not verify_report(r):raise ReviewError("report digest mismatch")
            s=r["snapshot"];current,_,_=identity(a.repo,s["mode"],s["base_ref"],s["head_ref"])
            fresh=digest(current)==r["snapshot_id"];print(json.dumps(dict(state="fresh" if fresh else "stale",reviewed=r["snapshot_id"],current=digest(current))))
            if not fresh:return 2
    except (ReviewError,ValueError,OSError,subprocess.SubprocessError) as e:print("Review refused: "+str(e),file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
