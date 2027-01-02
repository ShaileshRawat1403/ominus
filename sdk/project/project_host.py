"""Application host for one project folder: read a file, write a file, run the tests.

It keeps paths inside the folder, keeps its own receipts and reports what it
measured. It does not decide what is approved; Blood does that before a call.
"""
import argparse,hashlib,json,os,pathlib,re,signal,subprocess,sys,tempfile,time
HERE=pathlib.Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"host_bridge")]
from protocol import VERSION,LIMIT,binding_key,binding_dict,encode,parse
from tree import TreeError,read_file,write_file,snapshot,tree_digest
SERVICE="project@1"
PACK="project-pack@1"
EFFECTS={"read":"project.read","write":"project.write","check":"project.check"}
BINDINGS={v:("project-host","1",SERVICE,v,e,PACK) for v,e in EFFECTS.items()}
RUN=re.compile(r"^[a-f0-9]{32}$")
OBSERVED=4096
SPARE=2  # seconds between the tests' own limit and this host's

def sha(b):return hashlib.sha256(b).hexdigest()
def fit(body,key):
    """Keep the end of one text field so the whole receipt stays in bounds."""
    while len(json.dumps(body).encode())>OBSERVED:
        excess=len(json.dumps(body).encode())-OBSERVED
        body[key]=body[key][max(1,excess//6):]
    return json.dumps(body)
def request_data(req):
    verb=req.get("verb")
    if verb not in BINDINGS or binding_key(req)!=BINDINGS[verb] or not RUN.fullmatch(req.get("run_id","")) or req.get("ticket")!=1:raise ValueError("unregistered project request")
    data=json.loads(req["payload"])
    if set(data)!={"read":{"path"},"write":{"path","content"},"check":set()}[verb] or any(not isinstance(x,str) for x in data.values()):raise ValueError("invalid project request")
    return verb,data
def read(a,data):
    try:text=read_file(a.project,data["path"]);body=json.dumps(dict(content=text.decode(),sha256=sha(text)))
    except (TreeError,UnicodeDecodeError) as e:return dict(outcome="failed_unchanged",observed=str(e) if isinstance(e,TreeError) else "not a text file")
    if len(body)>OBSERVED:return dict(outcome="failed_unchanged",observed="file is larger than one 4 KB action can carry")
    return dict(outcome="ok",observed=body)
def write(a,data):
    content=data["content"].encode()
    # TreeError is raised before the file is replaced, so nothing has changed.
    try:write_file(a.project,data["path"],content)
    except TreeError as e:return dict(outcome="failed_unchanged",observed=str(e))
    return dict(outcome="ok",observed=json.dumps(dict(sha256=sha(read_file(a.project,data["path"])))))
def check(a,data):
    files=snapshot(a.project,keep=True)
    if None in files.values():return dict(outcome="failed_unchanged",observed="project holds something that is not a plain file")
    tested=tree_digest({k:sha(v) for k,v in files.items()})
    with tempfile.TemporaryDirectory(prefix="ominus-check-") as copy,tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as log:
        os.chmod(copy,0o755)
        for path,content in files.items():
            p=pathlib.Path(copy,path);p.parent.mkdir(mode=0o755,parents=True,exist_ok=True);p.write_bytes(content);p.chmod(0o644)
        argv=["/usr/bin/timeout","-s","KILL",str(a.check_seconds),sys.executable,"-I","-B",str(HERE/"check_runner.py"),copy]
        if a.check_user:argv=["/usr/bin/sudo","-n","-u",a.check_user,"--",*argv]
        started=time.monotonic()
        # No caller environment reaches the tests: credentials stay behind.
        p=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=out,stderr=log,cwd="/",env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"},start_new_session=True)
        try:p.wait(a.check_seconds+SPARE)
        except subprocess.TimeoutExpired:pass
        took=time.monotonic()-started
        try:os.killpg(p.pid,signal.SIGKILL)
        except (ProcessLookupError,PermissionError):pass
        if p.poll() is None:p.wait(1)
        out.seek(0);raw=out.read(4096)
        log.seek(0,2);log.seek(max(0,log.tell()-3000));text=log.read().decode("utf-8","replace").replace(copy,"")
    try:
        r=json.loads(raw)
        if set(r)!={"ran","failed"} or any(type(x) is not int or x<0 for x in r.values()):raise ValueError
    except ValueError:r=None
    timed_out=r is None and took>=a.check_seconds
    passed=r is not None and p.returncode==0 and r["failed"]==0 and r["ran"]==a.expect_tests
    body=dict(passed=passed,ran=r["ran"] if r else 0,failed=r["failed"] if r else 0,expected=a.expect_tests,timed_out=timed_out,reported=r is not None,tested=tested,output=text)
    return dict(outcome="ok",observed=fit(body,"output"))
def receipt(a,req):return a.data/"receipts"/(req["run_id"]+".json")
def perform(a,req):
    verb,data=request_data(req)
    result=dict(read=read,write=write,check=check)[verb](a,data)
    if result["outcome"]!="ok":return result
    fd,tmp=tempfile.mkstemp(dir=a.data,prefix=".receipt-")
    try:
        with os.fdopen(fd,"w") as f:json.dump(dict(request=req,observed=result["observed"]),f);f.flush();os.fsync(f.fileno())
        os.link(tmp,receipt(a,req))
    finally:os.unlink(tmp)
    return result
def verify(a,req):
    request_data(req);p=receipt(a,req)
    if p.is_symlink() or not p.is_file():return dict(outcome="unknown",observed="no exact project receipt")
    r=json.loads(p.read_text())
    return dict(outcome="ok",observed=r["observed"]) if r["request"]==req else dict(outcome="unknown",observed="project receipt mismatch")
def main():
    p=argparse.ArgumentParser();p.add_argument("--project",type=pathlib.Path,required=True);p.add_argument("--data",type=pathlib.Path,required=True)
    p.add_argument("--expect-tests",type=int,required=True);p.add_argument("--check-seconds",type=int,required=True)
    p.add_argument("--check-user",help="run the tests as this separate account, through sudo")
    p.add_argument("--test-crash",choices=EFFECTS,help="fault injection only: exit after this effect, before acknowledgement")
    a=p.parse_args();s=a.data.stat()
    if s.st_uid!=os.getuid() or s.st_mode&0o077:raise SystemExit("owner-private host directory required")
    instance=(a.data/"instance-id").read_text().strip();body=dict(version=VERSION,instance=instance);req=None
    try:
        m=parse(sys.stdin.buffer.readline(LIMIT+1))
        if m.get("version")!=VERSION or m.get("instance")!=instance:raise ValueError("wrong host instance")
        if m.get("op")=="ping":body.update(status="ready",bindings=[binding_dict(b) for b in BINDINGS.values()])
        elif m.get("op") in ("perform","verify"):
            req=m["request"];result=(perform if m["op"]=="perform" else verify)(a,req)
            if a.test_crash==req["verb"] and m["op"]=="perform":os._exit(73)
            body.update(run_id=req["run_id"],ticket=req["ticket"],**result)
        else:raise ValueError("unknown host method")
    except Exception:
        if isinstance(req,dict):body.update(run_id=req.get("run_id"),ticket=req.get("ticket"),outcome="unknown",observed="project host could not confirm the effect")
        else:body.update(status="denied")
    sys.stdout.buffer.write(encode(body));sys.stdout.buffer.flush()
if __name__=="__main__":main()
