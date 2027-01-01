"""Crash and recovery conformance tests against real, durable SQLite effects.

The SQLite host is an example integration, not part of the Blood runtime.
No real business data, model, credentials or network are used.
"""
import copy,json,os,pathlib,selectors,sqlite3,subprocess as sp,sys,tempfile,time
root=pathlib.Path(__file__).resolve().parents[1]; binary=root/"bin"/"ominus"
def plugin(id,provides=(),deps=(),effects=(),ceiling=()):
    return dict(id=id,revision="1",provides=list(provides),dependencies=list(deps),effects=list(effects),ceiling=list(ceiling))
profile=dict(schema=1,grants=["ledger.write"],plugins=[
    plugin("processor",deps=["ledger@1"],ceiling=["ledger.write"]),
    plugin("ledger",provides=["ledger@1"],effects=["ledger.write"],ceiling=["ledger.write"])
])
def task(id,after=(),payload="a"):
    return dict(id=id,caller="processor",service="ledger@1",effect="ledger.write",verb="append",payload=payload,after=list(after))
def spec(run="work-a"):
    return dict(schema=1,run_id=run,profile=profile,tasks=[
        task("publish",["validate"],"order-event"),task("validate",["prepare"],"validation-event"),task("prepare",[],"request-event")])
def write(path,obj):path.write_text(json.dumps(obj,indent=2)+"\n");return path
def run(*args,check=True):
    p=sp.run([binary,*args],capture_output=True,text=True,timeout=10)
    if check: assert p.returncode==0,(p.returncode,p.stderr,p.stdout)
    return p
def output(*args):return json.loads(run(*args).stdout)
def receive(p):
    with selectors.DefaultSelector() as s:
        s.register(p.stdout,selectors.EVENT_READ)
        if not s.select(8): raise TimeoutError("no runtime frame")
    line=p.stdout.readline()
    assert line,(p.poll(),p.stderr.read())
    return json.loads(line)
def send(p,settlement):
    p.stdin.write((json.dumps(settlement)+"\n").encode());p.stdin.flush()
def launch(*args):
    return sp.Popen([binary,*args],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,bufsize=0)
def kill(p):
    if p.poll() is None:p.kill()
    p.wait(timeout=5)
def finish(p,status):
    f=receive(p); assert f["kind"]=="terminal" and f["report"]["status"]==status,f
    assert (p.wait(timeout=5)==0)==(status=="committed")
    return f["report"]
def inspect(j):return output("work-inspect",j)
def receipt(req,outcome="ok",observed="commit verified"):
    return dict(run_id=req["run_id"],ticket=req["ticket"],outcome=outcome,observed=observed)
class Host:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute("create table effects(run text, ticket integer, payload text, primary key(run,ticket))")
        self.db.commit()
    def effect(self,req):
        assert req["service"]=="ledger@1" and req["effect"]=="ledger.write" and req["provider"]=="ledger" and req["verb"]=="append"
        self.db.execute("insert into effects values(?,?,?)",(req["run_id"],req["ticket"],req["payload"]))
        self.db.commit()
        return receipt(req,observed=f"sqlite receipt {req['run_id']}:{req['ticket']}")
    def prove(self,req):
        row=self.db.execute("select payload from effects where run=? and ticket=?",(req["run_id"],req["ticket"])).fetchone()
        assert row==(req["payload"],)
        return receipt(req,observed=f"sqlite lookup confirmed commit {req['run_id']}:{req['ticket']}")
    def count(self,run):return self.db.execute("select count(*) from effects where run=?",(run,)).fetchone()[0]
def next_effect(p,j,task_id):
    f=receive(p)
    assert f["kind"]=="effect",f
    req=f["request"]
    assert req["task"]==task_id
    persisted=json.loads(j.read_text())
    assert persisted["records"][-1]["kind"]=="intent" and persisted["records"][-1]["request"]==req
    return req
with tempfile.TemporaryDirectory() as temp:
    d=pathlib.Path(temp); host=Host(d/"effects.sqlite")
    wf=write(d/"workflow.json",spec())
    plan=output("work-plan",wf)
    assert [r["task"] for r in plan["requests"]]==["prepare","validate","publish"]
    # Reordered client requests must yield identical native request plan.
    reversed_spec=spec();reversed_spec["tasks"].reverse()
    assert output("work-plan",write(d/"reversed.json",reversed_spec))==plan
    for mutate,reason in [
        (lambda w:w["tasks"][0].update(service="unbound@1"),"unbound_service"),
        (lambda w:w["tasks"][0].update(effect="other"),"undeclared_effect"),
        (lambda w:w["tasks"][0].update(after=["missing"]),"missing_task_dependency"),
        (lambda w:w["tasks"][2].update(after=["publish"]),"task_cycle"),
    ]:
        w=copy.deepcopy(spec());mutate(w);bad=write(d/"bad.json",w);j=d/"bad.journal"
        proc=run("work-start",bad,j,check=False)
        assert proc.returncode!=0 and json.loads(proc.stdout)["error"]["code"]==reason and not j.exists()
    # Host commits real effect, runtime is killed BEFORE settlement.
    j=d/"crash-after-effect.journal"; p=launch("work-start",wf,j)
    try:
        a=next_effect(p,j,"prepare")
        host.effect(a);kill(p)
        assert inspect(j)["status"]=="needs_reconciliation"
        before=j.read_bytes()
        q=launch("work-resume",j);finish(q,"needs_reconciliation")
        assert j.read_bytes()==before and host.count("work-a")==1
        wrong=receipt(a);wrong["ticket"]+=1
        assert run("work-resolve",j,write(d/"wrong.json",wrong),check=False).returncode!=0 and j.read_bytes()==before
        result=output("work-resolve",j,write(d/"attest.json",host.prove(a)))
        assert result["status"]=="ready" and result["completed"]==1
        # New native runtime starts at second operation. No duplicate DB insert possible.
        q=launch("work-resume",j)
        try:
            for id in ["validate","publish"]:
                req=next_effect(q,j,id);send(q,host.effect(req))
            assert finish(q,"committed")["completed"]==3
        finally:kill(q)
        assert host.count("work-a")==3
        before=j.read_bytes();q=launch("work-resume",j);finish(q,"committed")
        assert host.count("work-a")==3 and j.read_bytes()==before
        assert inspect(j)["status"]=="committed"
        # Coherent history tampering is not authenticated, but a divergent request is detected.
        bad=json.loads(j.read_text());bad["records"][0]["request"]["payload"]="tampered"
        bp=write(d/"tampered.journal",bad)
        proc=run("work-inspect",bp,check=False)
        assert proc.returncode!=0 and json.loads(proc.stdout)["status"]=="invalid_journal"
        proc=run("work-resume",bp,check=False)
        assert proc.returncode!=0 and json.loads(proc.stdout)["report"]["status"]=="invalid_journal"
        (root/"evidence"/"workflow-crash-recovered.json").write_text(j.read_text())
    finally:kill(p)
    # Crash after persisted intent, before real host effect. Concurrent resume must
    # not dispatch while the journal owner is alive; once released it must halt.
    w=write(d/"before.json",spec("work-b")); j=d/"crash-before-effect.journal"
    p=launch("work-start",w,j)
    try:
        req=next_effect(p,j,"prepare")
        q=launch("work-resume",j)
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(q.stdout,selectors.EVENT_READ)
                assert not sel.select(.2) and q.poll() is None
            kill(p);finish(q,"needs_reconciliation")
        finally:kill(q)
        assert host.count("work-b")==0
        r=output("work-resolve",j,write(d/"no-effect.json",receipt(req,"failed_unchanged","host ledger confirmed no mutation")))
        assert r["status"]=="failed"
        q=launch("work-resume",j);finish(q,"failed");assert host.count("work-b")==0
    finally:kill(p)
    # Wrong run ID on a real effect acknowledgement creates an unresolved intent,
    # never advances or automatically repeats an external effect.
    w=write(d/"wrong-run.json",spec("work-c"));j=d/"wrong-run.journal"
    p=launch("work-start",w,j)
    try:
        req=next_effect(p,j,"prepare");s=host.effect(req);s["run_id"]="other-run"
        send(p,s);finish(p,"needs_reconciliation")
        assert host.count("work-c")==1 and inspect(j)["completed"]==0
        assert json.loads(j.read_text())["records"][-1]["settlement"]["outcome"]=="unknown"
        q=launch("work-resume",j);finish(q,"needs_reconciliation")
    finally:kill(p)
    # Malformed host frame remains uncertain.
    w=write(d/"malformed.json",spec("work-d"));j=d/"malformed.journal"
    p=launch("work-start",w,j)
    try:
        next_effect(p,j,"prepare");p.stdin.write(b"not-json\n");p.stdin.flush()
        finish(p,"needs_reconciliation");assert host.count("work-d")==0
    finally:kill(p)
    # An ordinary unchanged failure settles once and prevents dependent work.
    w=write(d/"failure.json",spec("work-e"));j=d/"failed.journal"
    p=launch("work-start",w,j)
    try:
        req=next_effect(p,j,"prepare");send(p,receipt(req,"failed_unchanged","host rejected before mutation"))
        finish(p,"failed");assert host.count("work-e")==0
        q=launch("work-resume",j);finish(q,"failed")
    finally:kill(p)
    host.db.close()
    (root/"examples"/"workflow.json").write_text(wf.read_text())
print("durable workflow: preflight, deterministic order, real SQLite effect, SIGKILL before/after effect, explicit reconciliation, no duplicate effects, concurrent lock, stale/malformed settlement, terminal replay, corrupt history PASS")
