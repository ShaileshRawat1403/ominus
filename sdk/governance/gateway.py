"""Local governed effect gateway. Blood decides; stdlib owns process/SQLite I/O.

Trust boundary: the owner runs this service and configures a principal per
connection. Local same-UID clients are NOT sandboxed. Only mediated calls go
through this boundary; use a separate OS identity for untrusted callers.
"""
from __future__ import annotations
import contextlib, fcntl, hashlib, json, os, pathlib, re, sqlite3, sys, time, uuid
HERE=pathlib.Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/"python"),str(HERE.parent/"host_bridge")]
from ominus import Runtime, HostRegistry, OminusError, _key
from protocol import binding_key, call, validate_argv, validate_seconds

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
def digest(obj):return hashlib.sha256(canonical(obj).encode()).hexdigest()
def no_duplicates(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate JSON key")
        result[k]=v
    return result
def strict_json(s):
    return json.loads(s,object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("non-finite JSON")))
KEY=re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
ID=re.compile(r"^[0-9a-f]{32}$")
class GateError(ValueError):pass

class Gateway:
    def __init__(self,root,binary=None):
        self.root=pathlib.Path(root).resolve()
        if not self.root.is_dir() or self.root.stat().st_uid!=os.getuid() or self.root.stat().st_mode&0o077:
            raise GateError("owner-private gateway directory required")
        self.runtime=Runtime(binary or HERE.parents[1]/"bin/ominus")
    @contextlib.contextmanager
    def _locked(self):
        # Serialize admission and dispatch across owner and client processes.
        # No mutation of policy files by untrusted clients is supported.
        with open(self.root/"gate.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            db=sqlite3.connect(self.root/"gate.sqlite",isolation_level=None)
            db.row_factory=sqlite3.Row
            try:
                db.execute("PRAGMA synchronous=FULL")
                db.executescript("""
                CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY,
                  principal TEXT NOT NULL, idem TEXT NOT NULL, request TEXT NOT NULL,
                  state TEXT NOT NULL, approval TEXT, admitted TEXT, last_decision TEXT,
                  UNIQUE(principal,idem));
                CREATE TABLE IF NOT EXISTS evidence(seq INTEGER PRIMARY KEY, prior TEXT NOT NULL,
                  body TEXT NOT NULL, hash TEXT NOT NULL);
                """)
                yield db
            finally:db.close()
    def _policy(self):
        raw=(self.root/"policy.json").read_bytes()
        if len(raw)>256*1024:raise GateError("policy exceeds size bound")
        p=strict_json(raw)
        if set(p)!={"schema","profile","contracts","rules","routes","revision"} or p["schema"]!=1:
            raise GateError("invalid policy envelope")
        if not isinstance(p["revision"],str) or not p["revision"]:raise GateError("policy revision required")
        if not isinstance(p["routes"],list):raise GateError("route list required")
        seen=set()
        for r in p["routes"]:
            # "seconds" is an optional owner-set deadline for one slow effect.
            if set(r)-{"seconds"}!={"binding","argv","instance"}:raise GateError("invalid route")
            k=binding_key(r["binding"])
            if k in seen or not isinstance(r["instance"],str) or not ID.fullmatch(r["instance"]):raise GateError("ambiguous or invalid route")
            seen.add(k);validate_argv(r["argv"]);validate_seconds(r.get("seconds",3))
        return p
    def _event(self,db,op,kind,body):
        prev=db.execute("SELECT seq,hash FROM evidence ORDER BY seq DESC LIMIT 1").fetchone()
        seq=1 if prev is None else prev["seq"]+1
        prior="0"*64 if prev is None else prev["hash"]
        content=canonical(dict(seq=seq,operation=op,kind=kind,at=int(time.time()),data=body))
        h=hashlib.sha256((prior+"\n"+content).encode()).hexdigest()
        db.execute("INSERT INTO evidence VALUES(?,?,?,?)",(seq,prior,content,h))
    @contextlib.contextmanager
    def _tx(self,db):
        db.execute("BEGIN IMMEDIATE")
        try:yield;db.execute("COMMIT")
        except BaseException:db.execute("ROLLBACK");raise
    def _row(self,db,op,principal=None):
        if not isinstance(op,str) or not ID.fullmatch(op):raise GateError("invalid operation id")
        row=db.execute("SELECT * FROM operations WHERE id=?",(op,)).fetchone()
        if row is None or (principal is not None and row["principal"]!=principal):raise GateError("operation not found")
        return row
    def _decision(self,row,p,approval=True):
        req=strict_json(row["request"])
        methods=[m for m in p["contracts"]["methods"] if m["service"]==req["service"] and m["verb"]==req["verb"]]
        effect=methods[0]["effect"] if len(methods)==1 else "unregistered"
        task=dict(id="effect",caller=row["principal"],service=req["service"],verb=req["verb"],effect=effect,payload=canonical(req["arguments"]),after=[])
        workflow=dict(schema=1,run_id=row["id"],profile=p["profile"],tasks=[task],contracts=p["contracts"])
        # The request digest binds the operation ID, configured principal and
        # canonical arguments. Policy digest binds profile, contracts and routes.
        gate=dict(schema=1,principal=row["principal"],request_digest=digest(dict(id=row["id"],principal=row["principal"],request=req)),policy_digest=digest(p),now=int(time.time()),workflow=workflow,rules=p["rules"],approval=strict_json(row["approval"]) if approval and row["approval"] else None)
        d=self.runtime._call(["gate"],gate)
        if d.get("status") not in ("denied","approval_required","admitted"):raise GateError("invalid native decision")
        return gate,d
    def _view(self,row):
        view=dict(id=row["id"],principal=row["principal"],state=row["state"],request=strict_json(row["request"]),approval=strict_json(row["approval"]) if row["approval"] else None)
        if row["last_decision"]:
            view["decision"]=strict_json(row["last_decision"])
        if row["state"] in ("committed","failed_unchanged"):
            journal=strict_json((self.root/(row["id"]+".journal")).read_bytes())
            view["receipt"]=journal["records"][-1]["settlement"]
        return view
    def propose(self,principal,key,service,verb,arguments):
        for value in (principal,key,service,verb):
            if not isinstance(value,str) or not KEY.fullmatch(value.replace("@",":")):raise GateError("invalid request identity")
        if not isinstance(arguments,dict) or len(canonical(arguments).encode())>4096:raise GateError("bounded arguments object required")
        req=canonical(dict(service=service,verb=verb,arguments=arguments))
        with self._locked() as db:
            row=db.execute("SELECT * FROM operations WHERE principal=? AND idem=?",(principal,key)).fetchone()
            if row:
                if row["request"]!=req:
                    with self._tx(db):self._event(db,row["id"],"idempotency_conflict",{"attempt":strict_json(req)})
                    raise GateError("idempotency key already binds different arguments")
                return self._view(row)
            op=uuid.uuid4().hex;p=self._policy()
            with self._tx(db):
                db.execute("INSERT INTO operations VALUES(?,?,?,?,?,?,?,?)",(op,principal,key,req,"proposed",None,None,None))
                row=self._row(db,op)
                g,d=self._decision(row,p)
                self._event(db,op,"decision",{"input":g,"decision":d})
                db.execute("UPDATE operations SET state=?,last_decision=? WHERE id=?",(d["status"] if d["status"]!="admitted" else "ready",canonical({"status":d["status"],"reason":d["reason"],"request_digest":g["request_digest"],"policy_digest":g["policy_digest"]}),op))
            return self._view(self._row(db,op))
    def approve(self,op,request_digest,policy_digest,ttl=300):
        if type(ttl) is not int or not 1<=ttl<=3600:raise GateError("approval TTL must be 1–3600 seconds")
        with self._locked() as db:
            row=self._row(db,op);p=self._policy()
            if row["state"] not in ("approval_required","ready"):raise GateError("operation not awaiting approval")
            g,d=self._decision(row,p,False)
            if d["status"]!="approval_required" or g["request_digest"]!=request_digest or g["policy_digest"]!=policy_digest:
                raise GateError("review outdated or operation not approvable")
            a=dict(principal=row["principal"],request_digest=request_digest,policy_digest=policy_digest,expires=g["now"]+ttl)
            with self._tx(db):
                db.execute("UPDATE operations SET approval=?,state='ready' WHERE id=?",(canonical(a),op))
                self._event(db,op,"owner_approval",a)
            return self._view(self._row(db,op))
    def revoke(self,op):
        with self._locked() as db:
            row=self._row(db,op)
            if row["state"] not in ("ready","approval_required") or not row["approval"]:raise GateError("no revocable owner approval")
            with self._tx(db):
                db.execute("UPDATE operations SET approval=NULL,state='approval_required' WHERE id=?",(op,))
                self._event(db,op,"owner_revocation",{"previous":strict_json(row["approval"]) if row["approval"] else None})
            return self._view(self._row(db,op))
    def review(self,op):
        with self._locked() as db:
            row=self._row(db,op);g,d=self._decision(row,self._policy(),False)
            return dict(operation=self._view(row),request_digest=g["request_digest"],policy_digest=g["policy_digest"],decision=d)
    def _route(self,p,req):
        matches=[r for r in p["routes"] if binding_key(r["binding"])==_key(req)]
        if len(matches)!=1:raise GateError("no exact owner-configured route")
        return matches[0]
    def _host_response(self,route,op,req):
        # Route instance and method must match for every dispatch and receipt.
        ping=call(route["argv"],route["instance"],"ping")
        if ping.get("status")!="ready" or _key(req) not in [binding_key(x) for x in ping.get("bindings",[])]:raise GateError("host route not ready")
        response=call(route["argv"],route["instance"],op,req,route.get("seconds",3) if op=="perform" else 3)
        if response.get("run_id")!=req["run_id"] or response.get("ticket")!=req["ticket"] or response.get("outcome") not in ("ok","failed_unchanged","unknown") or not isinstance(response.get("observed"),str):
            raise GateError("invalid effect receipt")
        return {k:response[k] for k in ("outcome","observed")}
    def execute(self,principal,op):
        with self._locked() as db:
            row=self._row(db,op,principal)
            if row["state"] not in ("ready","approval_required"):return self._view(row)
            p=self._policy();g,d=self._decision(row,p)
            with self._tx(db):
                self._event(db,op,"decision",{"input":g,"decision":d})
                db.execute("UPDATE operations SET last_decision=? WHERE id=?",(canonical({"status":d["status"],"reason":d["reason"],"request_digest":g["request_digest"],"policy_digest":g["policy_digest"]}),op))
                if d["status"]!="admitted":
                    db.execute("UPDATE operations SET state=? WHERE id=?",(d["status"],op))
                    return self._view(self._row(db,op))
                try:route=self._route(p,d["request"])
                except GateError:
                    self._event(db,op,"dispatch_blocked",{"reason":"no_exact_owner_route"})
                    return self._view(self._row(db,op))
                # Commit durable admission before starting the native journal.
                admission=dict(input=g,decision=d,route=route)
                db.execute("UPDATE operations SET state='uncertain',admitted=? WHERE id=?",(canonical(admission),op))
                self._event(db,op,"dispatch_intent",admission)
            registry=HostRegistry()
            req=d["request"]
            registry.register(**{k:req[k] for k in ("provider","revision","service","verb","effect","contract_id")},handler=lambda r: self._host_response(route,"perform",r) if r==req else {"outcome":"failed_unchanged","observed":"native request mismatch"})
            try:report=self.runtime.start(g["workflow"],self.root/(op+".journal"),registry)
            except Exception:report={"status":"uncertain","error":"dispatch interrupted; never automatically retried"}
            self._finish(db,op,report)
            return self._view(self._row(db,op))
    def _finish(self,db,op,report):
        status=report["status"]
        state="committed" if status=="committed" else "failed_unchanged" if status=="failed" else "uncertain"
        with self._tx(db):
            journal=self.root/(op+".journal")
            snapshot=strict_json(journal.read_bytes()) if journal.is_file() else None
            self._event(db,op,"settlement",dict(report=report,journal=snapshot,journal_digest=digest(snapshot) if snapshot else None))
            db.execute("UPDATE operations SET state=? WHERE id=?",(state,op))
    def recover(self,op):
        # Owner-only reconciliation, never effect re-dispatch. If process died
        # before journal creation, absence alone cannot prove no effect.
        with self._locked() as db:
            row=self._row(db,op)
            if row["state"]!="uncertain" or not row["admitted"]:return self._view(row)
            a=strict_json(row["admitted"]);j=self.root/(op+".journal")
            if not j.is_file():return self._view(row)
            report=self.runtime.inspect(j)
            req=a["decision"]["request"]
            if report.get("status")=="committed":
                self._finish(db,op,report)
            elif report.get("pending")==req:
                # Query the original recorded route, not current routing.
                try:r=self._host_response(a["route"],"verify",req)
                except Exception:return self._view(row)
                if r["outcome"]=="ok":
                    report=self.runtime.resolve(j,dict(run_id=op,ticket=req["ticket"],**r))
                    self._finish(db,op,report)
            return self._view(self._row(db,op))
    def status(self,principal,op):
        with self._locked() as db:return self._view(self._row(db,op,principal))
    def evidence(self):
        with self._locked() as db:return [dict(r) for r in db.execute("SELECT * FROM evidence ORDER BY seq")]
def verify_evidence(rows,expected_head=None):
    prior="0"*64
    for seq,r in enumerate(rows,1):
        if r["seq"]!=seq or r["prior"]!=prior or strict_json(r["body"])["seq"]!=seq:return False
        if hashlib.sha256((prior+"\n"+r["body"]).encode()).hexdigest()!=r["hash"]:return False
        prior=r["hash"]
    return expected_head is None or prior==expected_head
