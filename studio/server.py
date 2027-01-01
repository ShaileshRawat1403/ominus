"""OMINUS Studio: persistent local workspaces and execution history.
Native Blood decides every plan and journal transition. Effects go only to
explicit owner-configured application bindings.
"""
import argparse,copy,hashlib,datetime as dt,http.server,json,os,pathlib,re,secrets,sys,tempfile,threading,uuid
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"workstation"))
from server import cli,request,state,load,put,BIN
from hosts import Hosts
STATIC=pathlib.Path(__file__).parent/"static"
TOKEN=secrets.token_urlsafe(24)
LOCK=threading.RLock()
ACTIVE=set()
ID=re.compile(r"^[a-f0-9]{32}$")
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
def uid():return uuid.uuid4().hex
def atomic(path,value):
    fd,name=tempfile.mkstemp(dir=path.parent,prefix=".studio-")
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(value,f,separators=(",",":"));f.flush();os.fsync(f.fileno())
        os.replace(name,path)
        parent=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(parent)
        finally:os.close(parent)
    finally:
        if os.path.exists(name):os.unlink(name)
def valid_id(x):
    if not isinstance(x,str) or not ID.fullmatch(x):raise ValueError("invalid identifier")
    return x
def name(x):
    if not isinstance(x,str) or not 0<len(x.strip())<=100:raise ValueError("name must contain 1–100 characters")
    return x.strip()
def example():return load(ROOT/"examples"/"typed-workflow.json")
def init_space(data):
    p=data/"workspace.json"
    if p.exists():return
    w=example();pid=uid();did=uid()
    profile=dict(id=pid,name="Local receipt host",updated=stamp(),manifest=w["profile"])
    draft=dict(id=did,name="Durable receipt workflow",profile_id=pid,updated=stamp(),contracts=w["contracts"],tasks=w["tasks"])
    atomic(p,dict(schema=1,profiles=[profile],workflows=[draft]))
def locate(items,id):
    return next((x for x in items if x["id"]==id),None)
def workflow_for(space,draft):
    p=locate(space["profiles"],draft["profile_id"])
    if p is None:raise ValueError("profile not found")
    return dict(schema=draft.get("schema",1),run_id="preview",profile=p["manifest"],tasks=draft["tasks"],contracts=draft["contracts"])
def native_work_plan(workflow):
    with tempfile.TemporaryDirectory() as t:
        p=pathlib.Path(t)/"workflow.json";put(p,workflow);return cli(["work-plan",p])
def snapshot_detail(data,r,meta):
    # Snapshot is the actual launch input, not the mutable workspace draft.
    raw=(r/"workflow.json").read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if meta.get("snapshot_sha256") and meta["snapshot_sha256"]!=digest:raise ValueError("captured launch snapshot digest mismatch")
    snap=json.loads(raw)
    result=dict(workflow=snap,source_json=raw.decode("utf-8"),sha256=digest,hash_verified=bool(meta.get("snapshot_sha256")))
    db=load(data/"workspace.json")
    current=locate(db["workflows"],meta["workflow_id"])
    if current is None:return {**result,"comparison":{"status":"missing","changes":[]}}
    now=workflow_for(db,current)
    oldtasks={x["id"]:x for x in snap["tasks"]};newtasks={x["id"]:x for x in now["tasks"]}
    changes=[]
    for key in sorted(oldtasks.keys()|newtasks.keys()):
        old=oldtasks.get(key);new=newtasks.get(key)
        if old is None:changes.append(dict(kind="added",task=key,fields=[]))
        elif new is None:changes.append(dict(kind="removed",task=key,fields=[]))
        elif old!=new:changes.append(dict(kind="modified",task=key,fields=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))))
    if snap["schema"]!=now["schema"]:changes.append(dict(kind="modified",task="Workflow schema",fields=["schema"]))
    if snap["profile"]!=now["profile"]:changes.append(dict(kind="modified",task="Execution profile",fields=["manifest"]))
    if snap.get("contracts")!=now.get("contracts"):changes.append(dict(kind="modified",task="Method catalog",fields=["contracts"]))
    # Declaration ordering also belongs to the snapshot, even if native plan matches.
    if [x["id"] for x in snap["tasks"]]!=[x["id"] for x in now["tasks"]] and oldtasks.keys()==newtasks.keys():
        changes.append(dict(kind="modified",task="Declaration order",fields=["tasks"]))
    if snap["tasks"]!=now["tasks"] and not changes:changes.append(dict(kind="modified",task="Operation declarations",fields=["tasks"]))
    return {**result,"comparison":{"status":"changed" if changes else "same","changes":changes}}
def run_detail(data,id,include_snapshot=True):
    r=data/"runs"/valid_id(id)
    if not r.is_dir() or r.is_symlink():raise ValueError("unknown run")
    meta=load(r/"meta.json")
    active=id in ACTIVE
    extra={"snapshot":snapshot_detail(data,r,meta)} if include_snapshot else {}
    if not (r/"run.journal").exists():
        reason=load(r/"error.json")["error"] if (r/"error.json").exists() else "Runtime has not created the journal."
        return dict(**extra,id=id,meta=meta,active=active,journal=None,report=dict(status="starting" if active else "not_started",completed=0,pending=None,detail=reason))
    native=state(r)
    return {**native,**extra,"meta":meta,"active":active}
def overview(data):
    p=load(data/"workspace.json");runs=[]
    for d in (data/"runs").iterdir():
        if not ID.fullmatch(d.name) or not d.is_dir() or d.is_symlink() or not (d/"meta.json").is_file():continue
        try:
            detail=run_detail(data,d.name,False)
            report=detail["report"]
            runs.append(dict(id=d.name,**detail["meta"],status="running" if detail["active"] else report["status"],completed=report["completed"]))
        except (ValueError,OSError,RuntimeError):continue
    runs.sort(key=lambda x:(x["created"],x["id"]),reverse=True)
    return {**p,"runs":runs[:100]}
def launch_background(r,mode,hosts):
    # ACTIVE is process-local execution observation, not durable truth. On a
    # restart the native journal alone determines whether recovery is needed.
    ACTIVE.add(r.name)
    def worker():
        try:hosts.driver(r,mode=mode)
        except Exception:atomic(r/"error.json",{"error":"Local host or runtime interrupted; inspect the saved journal before continuing."})
        finally:
            with LOCK:ACTIVE.discard(r.name)
    threading.Thread(target=worker,daemon=True).start()
def validate_draft_shape(draft):
    if type(draft.get("schema",1)) is not int or draft.get("schema",1) not in (1,2):raise ValueError("invalid workflow schema")
    tasks=draft["tasks"]
    if not isinstance(tasks,list) or len(tasks)>64:raise ValueError("operation limit")
    for task in tasks:
        if not isinstance(task,dict) or any(not isinstance(task.get(k),str) or len(task[k])>4096 for k in ("id","caller","service","effect","verb","payload")):
            raise ValueError("invalid operation field")
        if not isinstance(task.get("after"),list) or len(task["after"])>64 or any(not isinstance(x,str) for x in task["after"]):raise ValueError("invalid dependency list")
        bindings=task.get("bindings")
        if bindings is not None and (draft.get("schema",1)!=2 or not isinstance(bindings,list) or len(bindings)>32 or any(not isinstance(b,dict) or set(b)!={"input","task","output"} or any(not isinstance(v,str) or not 0<len(v)<=128 for v in b.values()) for b in bindings)):raise ValueError("invalid input binding")
    if draft["contracts"] is not None and not isinstance(draft["contracts"],dict):raise ValueError("invalid method catalog")
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def allowed(self):
        return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")
    def send_data(self,status,obj=None,raw=None,mime="application/json"):
        b=json.dumps(obj).encode() if raw is None else raw
        self.send_response(status);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(b)));self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if not self.allowed():self.send_data(403,{"error":"host denied"});return
        paths={"/":("index.html","text/html; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8")}
        if self.path in paths:
            file,m=paths[self.path];self.send_data(200,raw=(STATIC/file).read_bytes(),mime=m);return
        if self.path=="/api/bootstrap":
            with LOCK:self.send_data(200,dict(token=TOKEN,space=overview(self.server.data),starter=example(),catalogs=[load(ROOT/"examples"/"contracts-v1.json"),load(ROOT/"examples"/"contracts-v2.json")],runtime_bytes=BIN.stat().st_size,hosts=self.server.hosts.catalog(),artifact_pack=load(ROOT/"examples"/"artifact-workflow-pack.json"),dataflow_pack=load(ROOT/"examples"/"dataflow-workflow-pack.json")));return
        self.send_data(404,{"error":"not found"})
    def do_POST(self):
        if not self.allowed() or self.headers.get("Origin") not in (f"http://127.0.0.1:{self.server.server_port}",f"http://localhost:{self.server.server_port}") or self.headers.get("X-OMINUS-Token")!=TOKEN:
            self.send_data(403,{"error":"origin or token denied"});return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=1048576 or self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("bounded JSON body required")
            obj=json.loads(self.rfile.read(n))
            if not isinstance(obj,dict):raise ValueError("object expected")
            d=self.server.data;hosts=self.server.hosts
            with LOCK:
                db=load(d/"workspace.json")
                if self.path=="/api/state":out=overview(d)
                elif self.path=="/api/hosts":out=hosts.catalog()
                elif self.path=="/api/profile/validate":out=request("compose",obj["manifest"])["plan"]
                elif self.path=="/api/profile/save":
                    p=dict(id=valid_id(obj["id"]) if obj.get("id") else uid(),name=name(obj["name"]),updated=stamp(),manifest=obj["manifest"])
                    plan=request("compose",p["manifest"])["plan"]
                    if not plan["ok"]:out=dict(ok=False,plan=plan)
                    else:
                        existing=locate(db["profiles"],p["id"])
                        if existing:db["profiles"][db["profiles"].index(existing)]=p
                        elif len(db["profiles"])<64:db["profiles"].append(p)
                        else:raise ValueError("workspace profile limit reached")
                        atomic(d/"workspace.json",db);out=dict(ok=True,profile=p,space=overview(d))
                elif self.path=="/api/workflow/plan":
                    w=workflow_for(db,obj["draft"]);plan=native_work_plan(w);routes=hosts.routes(plan);out=dict(plan=plan,routes=routes,host_supported=plan["ok"] and all(x["status"]=="ready" for x in routes))
                elif self.path=="/api/workflow/save":
                    draft=dict(id=valid_id(obj["id"]) if obj.get("id") else uid(),name=name(obj["name"]),profile_id=valid_id(obj["profile_id"]),updated=stamp(),tasks=obj["tasks"],contracts=obj.get("contracts"),schema=obj.get("schema",1))
                    validate_draft_shape(draft)
                    workflow_for(db,draft)
                    existing=locate(db["workflows"],draft["id"])
                    if existing and existing.get("forked_from"):draft["forked_from"]=existing["forked_from"]
                    if existing:db["workflows"][db["workflows"].index(existing)]=draft
                    elif len(db["workflows"])<128:db["workflows"].append(draft)
                    else:raise ValueError("workspace workflow limit reached")
                    atomic(d/"workspace.json",db);out=dict(draft=draft,space=overview(d))
                elif self.path=="/api/workflow/export":
                    draft=locate(db["workflows"],valid_id(obj["id"]))
                    if draft is None:raise ValueError("unknown workflow")
                    w=workflow_for(db,draft);plan=native_work_plan(w)
                    if not plan["ok"]:raise ValueError("save a valid workflow before exporting")
                    out=dict(format="ominus-workflow-pack-v"+str(w["schema"]),name=draft["name"],profile_name=locate(db["profiles"],draft["profile_id"])["name"],profile=w["profile"],tasks=w["tasks"],contracts=w["contracts"])
                elif self.path=="/api/workflow/import":
                    pack=obj["pack"]
                    if not isinstance(pack,dict) or pack.get("format") not in ("ominus-workflow-pack-v1","ominus-workflow-pack-v2") or set(pack)!={"format","name","profile_name","profile","tasks","contracts"}:raise ValueError("unsupported workflow pack")
                    if len(db["workflows"])>=128 or len(db["profiles"])>=64:raise ValueError("workspace capacity reached")
                    # Only data descriptors. No plugin code, host permissions,
                    # run journals, paths, or external effects imported.
                    profile=dict(id=uid(),name=name(pack["profile_name"]),updated=stamp(),manifest=pack["profile"])
                    draft=dict(id=uid(),name=name(pack["name"]),profile_id=profile["id"],updated=stamp(),tasks=pack["tasks"],contracts=pack["contracts"],schema=2 if pack["format"].endswith("v2") else 1)
                    validate_draft_shape(draft)
                    composition=request("compose",profile["manifest"])["plan"]
                    if not composition["ok"]:raise ValueError("native composition rejected: "+str(composition.get("error")))
                    db["profiles"].append(profile);db["workflows"].append(draft)
                    plan=native_work_plan(workflow_for(db,draft))
                    if not plan["ok"]:raise ValueError("native planner rejected: "+str(plan.get("error")))
                    atomic(d/"workspace.json",db);out=dict(draft=draft,space=overview(d),host_supported=hosts.ready(plan))
                elif self.path=="/api/run":
                    draft=locate(db["workflows"],valid_id(obj["workflow_id"]))
                    if draft is None:raise ValueError("save the workflow first")
                    mode=obj.get("mode","normal")
                    if mode not in ("normal","lost","bad-output"):raise ValueError("invalid lab mode")
                    w=workflow_for(db,draft);plan=native_work_plan(w)
                    routes=hosts.routes(plan)
                    if not plan["ok"] or not all(x["status"]=="ready" for x in routes):raise ValueError("native preflight failed or a registered host is unavailable")
                    if mode=="bad-output" and not w.get("contracts"):raise ValueError("invalid-output mode requires typed contracts")
                    r=d/"runs"/uid();r.mkdir(mode=0o700)
                    w["run_id"]=r.name
                    atomic(r/"workflow.json",w)
                    digest=hashlib.sha256((r/"workflow.json").read_bytes()).hexdigest()
                    atomic(r/"meta.json",dict(name=draft["name"],workflow_id=draft["id"],profile_id=draft["profile_id"],created=stamp(),total=len(w["tasks"]),mode=mode,snapshot_sha256=digest,routes=routes))
                    launch_background(r,mode,hosts)
                    out={**run_detail(d,r.name),"space":overview(d)}
                elif self.path=="/api/run/detail":out=run_detail(d,obj["id"])
                elif self.path=="/api/run/fork":
                    rec=run_detail(d,obj["id"]);snap=rec["snapshot"]["workflow"]
                    # Fork exact historical definitions, not receipts or the current profile.
                    # A private copy of the profile stops future edits to the original
                    # profile from silently changing this new workflow.
                    if len(db["workflows"])>=128 or len(db["profiles"])>=64:raise ValueError("workspace capacity reached")
                    short=rec["id"][:8]
                    profile=dict(id=uid(),name="Snapshot profile · "+short,updated=stamp(),manifest=snap["profile"])
                    draft=dict(id=uid(),name=name(obj.get("name") or (rec["meta"]["name"][:75]+" · fork "+short)),profile_id=profile["id"],updated=stamp(),tasks=snap["tasks"],contracts=snap.get("contracts"),schema=snap["schema"],forked_from=dict(run_id=rec["id"],sha256=rec["snapshot"]["sha256"]))
                    validate_draft_shape(draft)
                    db["profiles"].append(profile);db["workflows"].append(draft)
                    plan=native_work_plan(workflow_for(db,draft))
                    if not plan["ok"]:raise ValueError("historical snapshot no longer passes the native planner")
                    atomic(d/"workspace.json",db);out=dict(draft=draft,space=overview(d))
                elif self.path=="/api/run/recover":
                    rec=run_detail(d,obj["id"]);r=d/"runs"/rec["id"];pending=rec["report"]["pending"]
                    if rec["active"]:raise ValueError("runtime still executing; wait for it to settle")
                    if rec["report"]["status"]!="needs_reconciliation" or pending is None:raise ValueError("no unresolved effect")
                    pins=rec["meta"].get("routes")
                    if not hosts.check_pins(pins):raise ValueError("one or more pinned hosts unavailable; restore original host configuration")
                    proof=hosts.effect(r,pending,pins,verify=True)
                    if proof["outcome"]!="ok":raise ValueError("no matching external receipt; cannot continue")
                    put(r/"attestation.json",dict(run_id=pending["run_id"],ticket=pending["ticket"],outcome="ok",observed=proof["observed"]))
                    result=cli(["work-resolve",r/"run.journal",r/"attestation.json"])
                    if result["status"] not in ("ready","committed","blocked_input"):raise ValueError("native reconciliation refused")
                    if result["status"]=="ready":hosts.driver(r,resume=True)
                    out={**run_detail(d,rec["id"]),"space":overview(d)}
                elif self.path=="/api/contract-diff":
                    with tempfile.TemporaryDirectory() as td:
                        old=pathlib.Path(td)/"old.json";new=pathlib.Path(td)/"new.json";put(old,obj["old"]);put(new,obj["target"]);out=cli(["contract-diff",old,new])
                else:self.send_data(404,{"error":"not found"});return
            self.send_data(200,out)
        except Exception as e:
            self.send_data(400,{"error":str(e)[:240]})
def main():
    cli_args=argparse.ArgumentParser();cli_args.add_argument("--port",type=int,default=8791);cli_args.add_argument("--data",type=pathlib.Path,default=pathlib.Path.home()/".ominus"/"studio");cli_args.add_argument("--host-registry",type=pathlib.Path);a=cli_args.parse_args()
    if not BIN.is_file():raise SystemExit("Build OMINUS before starting Studio")
    data=a.data.expanduser().resolve();data.mkdir(parents=True,exist_ok=True,mode=0o700);(data/"runs").mkdir(exist_ok=True,mode=0o700);init_space(data)
    s=http.server.ThreadingHTTPServer(("127.0.0.1",a.port),Handler);s.data=data;s.hosts=Hosts(a.host_registry)
    print(f"OMINUS Studio http://127.0.0.1:{s.server_port}",flush=True);s.serve_forever()
if __name__=="__main__":main()
