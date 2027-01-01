"""Optional loopback workstation. All decisions come from the native executable.
Only the bundled synthetic SQLite lab can execute effects; no external shell,
models, accounts, network targets or user plugins are automatically executed.
"""
import argparse,json,pathlib,re,secrets,sqlite3,subprocess,tempfile,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Lock
ROOT=pathlib.Path(__file__).resolve().parents[1]
BIN=ROOT/"bin"/"ominus"
STATIC=pathlib.Path(__file__).parent/"static"
TOKEN=secrets.token_urlsafe(24)
LAB_LOCK=Lock()
def load(path):return json.loads(path.read_text())
def put(path,obj):path.write_text(json.dumps(obj))
def cli(args,body=None):
    p=subprocess.run([BIN,*args],input=None if body is None else json.dumps(body),capture_output=True,text=True,timeout=15)
    if not p.stdout.strip():raise RuntimeError("Native runtime returned no response")
    return json.loads(p.stdout)
def request(op,target,previous=None):
    return cli(["request"],dict(version=1,id=uuid.uuid4().hex,op=op,target=target,previous=previous))
def db_at(d):
    db=sqlite3.connect(d/"receipt.sqlite")
    db.execute("create table if not exists receipts(run text, ticket integer, payload text, primary key(run,ticket))")
    db.commit();return db
def state(d):
    return dict(id=d.name,report=cli(["work-inspect",d/"run.journal"]),journal=load(d/"run.journal"))
def driver(d,cmd,lost=False,bad_output=False):
    p=subprocess.Popen([BIN,*cmd],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
    try:
        with db_at(d) as db:
            for line in p.stdout:
                frame=json.loads(line)
                if frame["kind"]=="terminal":break
                r=frame["request"]
                # The host owns its own registered surface; no dynamic dispatch
                # to arbitrary programs or resources selected by the UI.
                if (r["provider"],r["service"],r["effect"],r["verb"])!=("ledger","ledger@1","ledger.write","append"):
                    outcome,observed="failed_unchanged","unregistered demo operation"
                else:
                    # Real external commit, keyed by run/ticket; never silently dedupe
                    # if the runtime mistakenly dispatches a duplicate.
                    db.execute("insert into receipts values(?,?,?)",(r["run_id"],r["ticket"],r["payload"]))
                    db.commit()
                    if lost:
                        outcome,observed="unknown","lost acknowledgement injected AFTER SQLite commit"
                        lost=False
                    elif bad_output:
                        outcome,observed="ok",json.dumps({"receipt":123})
                        bad_output=False
                    else:
                        outcome="ok"
                        observed=json.dumps({"receipt":f"sqlite:{r['ticket']}"}) if r.get("contract_id") else f"SQLite commit confirmed: ticket {r['ticket']}"
                settlement=dict(run_id=r["run_id"],ticket=r["ticket"],outcome=outcome,observed=observed)
                p.stdin.write(json.dumps(settlement)+"\n");p.stdin.flush()
        p.wait(timeout=5)
    finally:
        if p.poll() is None:p.kill();p.wait(timeout=5)
    return state(d)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def allowed(self):
        return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")
    def send_body(self,status,obj=None,raw=None,mime="application/json"):
        data=json.dumps(obj).encode() if raw is None else raw
        self.send_response(status);self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if not self.allowed():self.send_body(403,{"error":"host denied"});return
        paths={"/":("index.html","text/html; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8")}
        if self.path in paths:
            p,m=paths[self.path];self.send_body(200,raw=(STATIC/p).read_bytes(),mime=m);return
        if self.path=="/api/bootstrap":
            examples={k:load(ROOT/"examples"/f"{v}.json") for k,v in {"Local":"local","Restricted":"authority-escape","Replacement":"replacement","Minimal":"minimal"}.items()}
            self.send_body(200,dict(token=TOKEN,profiles=examples,baseline=examples["Local"],workflow=load(ROOT/"examples"/"workflow.json"),contracts=[load(ROOT/"examples"/"contracts-v1.json"),load(ROOT/"examples"/"contracts-v2.json")],binary_bytes=BIN.stat().st_size));return
        self.send_body(404,{"error":"not found"})
    def do_POST(self):
        if not self.allowed() or self.headers.get("Origin") not in (f"http://127.0.0.1:{self.server.server_port}",f"http://localhost:{self.server.server_port}") or self.headers.get("X-OMINUS-Token")!=TOKEN:
            self.send_body(403,{"error":"origin or session denied"});return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=1048576:raise ValueError("invalid body length")
            if self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("JSON required")
            body=json.loads(self.rfile.read(n))
            if self.path=="/api/compose":out=request("compose",body["target"])["plan"]
            elif self.path=="/api/reconcile":out=request("reconcile",body["target"],body["previous"])["change"]
            elif self.path=="/api/work-plan":
                with tempfile.TemporaryDirectory() as td:
                    p=pathlib.Path(td)/"workflow.json";put(p,body["workflow"]);out=cli(["work-plan",p])
            elif self.path=="/api/contract-diff":
                with tempfile.TemporaryDirectory() as td:
                    old=pathlib.Path(td)/"old.json";new=pathlib.Path(td)/"new.json"
                    put(old,body["old"]);put(new,body["target"]);out=cli(["contract-diff",old,new])
            elif self.path=="/api/run":
                if body.get("mode") not in ("normal","lost","bad-output"):raise ValueError("invalid lab mode")
                with LAB_LOCK:
                    d=self.server.data/uuid.uuid4().hex;d.mkdir(mode=0o700)
                    w=load(ROOT/"examples"/("typed-workflow.json" if body["mode"]=="bad-output" else "workflow.json"));w["run_id"]=d.name
                    put(d/"workflow.json",w)
                    out=driver(d,["work-start",d/"workflow.json",d/"run.journal"],lost=body["mode"]=="lost",bad_output=body["mode"]=="bad-output")
            elif self.path=="/api/recover":
                id=body["id"]
                if not isinstance(id,str) or not re.fullmatch(r"[a-f0-9]{32}",id):raise ValueError("invalid run ID")
                with LAB_LOCK:
                    d=self.server.data/id
                    if not d.is_dir() or d.is_symlink():raise ValueError("unknown local run")
                    current=state(d);p=current["report"]["pending"]
                    if current["report"]["status"]!="needs_reconciliation" or p is None:raise ValueError("no unresolved effect")
                    with db_at(d) as db:
                        row=db.execute("select payload from receipts where run=? and ticket=?",(p["run_id"],p["ticket"])).fetchone()
                    if row!=(p["payload"],):raise ValueError("no matching external receipt; cannot safely continue")
                    put(d/"attestation.json",dict(run_id=p["run_id"],ticket=p["ticket"],outcome="ok",observed=json.dumps({"receipt":f"sqlite:{p['ticket']}"}) if p.get("contract_id") else f"Verified SQLite receipt for ticket {p['ticket']}"))
                    result=cli(["work-resolve",d/"run.journal",d/"attestation.json"])
                    if result["status"]!="ready" and result["status"]!="committed":raise ValueError("native reconciliation refused")
                    out=driver(d,["work-resume",d/"run.journal"])
            else:self.send_body(404,{"error":"not found"});return
            self.send_body(200,out)
        except (ValueError,KeyError,TypeError,RuntimeError,sqlite3.Error,subprocess.SubprocessError,OSError) as err:
            self.send_body(400,{"error":str(err)[:300]})
def main():
    a=argparse.ArgumentParser();a.add_argument("--port",type=int,default=8787);a.add_argument("--data",type=pathlib.Path);args=a.parse_args()
    if not BIN.is_file():raise SystemExit("Build OMINUS before launching the workstation")
    server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    server.data=args.data or pathlib.Path(tempfile.mkdtemp(prefix="ominus-lab-"))
    server.data.mkdir(mode=0o700,parents=True,exist_ok=True)
    print(f"OMINUS workstation: http://127.0.0.1:{server.server_port}",flush=True)
    server.serve_forever()
if __name__=="__main__":main()
