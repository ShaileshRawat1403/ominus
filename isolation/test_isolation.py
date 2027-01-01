"""Actual Linux VM acceptance. Never modifies real accounts or system policy."""
import hashlib,json,os,pathlib,selectors,socket,subprocess,sys,tempfile,time,fcntl,unittest
HERE=pathlib.Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(ROOT/"sdk/governance"))
from demo import initialize
from gateway import Gateway,verify_evidence

def line(fp,timeout=15):
    buf=getattr(fp,"_ominus_buffer",b"")
    deadline=time.monotonic()+timeout
    while b"\n" not in buf:
        with selectors.DefaultSelector() as sel:
            sel.register(fp,selectors.EVENT_READ)
            if not sel.select(max(0,deadline-time.monotonic())):raise TimeoutError("worker response timeout")
        part=os.read(fp.fileno(),4096)
        if not part:raise EOFError("worker ended: "+buf.decode(errors="replace"))
        buf+=part
    data,fp._ominus_buffer=buf.split(b"\n",1)
    try:return json.loads(data)
    except ValueError:raise ValueError(data)
class Session:
    def __init__(self,base,root,principal,workload,extra=(),rogue=False,rogue_op=None,pass_fds=(),stdout=None):
        channel_dir=base/(principal+"-channel");channel_dir.mkdir(mode=0o700)
        self.events=[]
        cmd=[str(ROOT/"bin/ominus-broker"),*(["--test-rogue-operation",rogue_op] if rogue_op else ["--test-rogue"] if rogue else []),str(channel_dir),sys.executable,str(ROOT/"sdk/governance/mcp_gateway.py"),str(root),principal,"--",sys.executable,str(HERE/"sealed_entry.py"),"--seal",str(ROOT/"bin/libominus_seal.so"),"--workload",str(HERE/workload),"--wait-start",*map(str,extra)]
        self.p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=stdout or subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1,pass_fds=pass_fds)
        try:
            event=line(self.p.stderr);self.events.append(event);assert event["event"]=="channel_ready"
            if rogue or rogue_op:
                # Broker deliberately supplies a second process with the
                # inherited endpoint. Kernel per-packet credentials reject it.
                for _ in range(2 if rogue_op else 1):
                    e=line(self.p.stderr);self.events.append(e);assert e["event"]=="peer_denied" and e["uid"]==os.getuid() and e["pid"]!=event["expected_pid"]
            self.p.stdin.write("start\n");self.p.stdin.flush()
        except BaseException:self.stop();raise
    def ready(self):
        e=line(self.p.stderr);self.events.append(e);assert e["event"]=="seal_installed"
        a=line(self.p.stderr);self.events.append(a);assert a["event"]=="peer_accepted" and a["pid"]==self.events[0]["expected_pid"]
        return e
    def call(self,q):
        self.p.stdin.write(json.dumps(q)+"\n");self.p.stdin.flush()
        return line(self.p.stdout)
    def tool(self,name,**args):return self.call(dict(tool=name,args=args))
    def stop(self):
        if self.p.poll() is None:
            try:self.p.stdin.close();self.p.wait(timeout=8)
            except (OSError,subprocess.TimeoutExpired):
                self.p.kill();self.p.wait()
        for f in (self.p.stdin,self.p.stdout,self.p.stderr):
            if f is not None:f.close()
    def close(self):
        self.p.stdin.close();r=self.p.wait(timeout=12)
        err=self.p.stderr.read()
        if r!=0:raise AssertionError(f"broker exited {r}: {err}")
        for f in (self.p.stdout,self.p.stderr):
            if f is not None:f.close()

def accept_scene(base):
    base=pathlib.Path(base).resolve();root=initialize(base/"owner")
    g=Gateway(root);target=root/"artifacts/instance-id"
    # Same UID can open this real host-owned resource before sealing. Test
    # attempts to mutate it after sealing; only disposable data is at risk.
    f=os.open(target,os.O_WRONLY|os.O_APPEND);os.close(f)
    before=hashlib.sha256(target.read_bytes()).hexdigest()
    witness=base/"inherited-witness";witness.write_bytes(b"unchanged")
    with witness.open("ab") as w:
        extra=fcntl.fcntl(w.fileno(),fcntl.F_DUPFD,64)
        try:
            agent=Session(base,root,"agent","mcp_workload.py",(target,extra),rogue=True,pass_fds=(extra,))
        finally:os.close(extra)
        try:
            agent.ready();probes=line(agent.p.stdout);assert probes["event"]=="os_probes"
            assert all(x["denied"] and x["errno"]==1 for x in probes["probes"])
            assert hashlib.sha256(target.read_bytes()).hexdigest()==before
            assert witness.read_bytes()==b"unchanged"
            a=agent.tool("propose",key="release",service="artifact@1",verb="publish",arguments={"value":"Approved release note"})
            assert not a["isError"];op=a["structuredContent"]["id"]
            wait=agent.tool("execute",operation=op)["structuredContent"];assert wait["state"]=="approval_required"
            assert not list((root/"artifacts").glob("*.json"))
            # Attempt to forge authority through the broker's public endpoint.
            assert agent.tool("propose",key="forged",service="artifact@1",verb="publish",arguments={"value":"forged"},principal="application")["isError"]
            assert agent.tool("approve",operation=op)["isError"]
            # Owner outside the client authorizes exact request and policy.
            review=g.review(op);g.approve(op,review["request_digest"],review["policy_digest"])
            result=agent.tool("execute",operation=op)["structuredContent"];assert result["state"]=="committed"
            assert len(list((root/"artifacts").glob("*.json")))==1
            agent.close()
        finally:agent.stop()
    # A separately launched application receives its own fixed authority.
    # Fault injection on the independent real host causes post-write lost ack.
    p=json.loads((root/"policy.json").read_text());p["routes"][0]["argv"].append("--test-drop-ticket-one")
    countfile=base/"host-witness.jsonl"
    p["routes"][0]["argv"]=[sys.executable,str(HERE/"count_host.py"),str(countfile),*p["routes"][0]["argv"]]
    (root/"policy.json").write_text(json.dumps(p))
    app=Session(base,root,"application","application_workload.py")
    try:
        app.ready()
        b=app.call(dict(action="record",key="inventory",value="Inventory receipt: +4 units"))["structuredContent"]
        oid=b["id"]
        blocked=app.call(dict(action="status",id=op));assert blocked["isError"]
        r=app.call(dict(action="commit",id=oid))["structuredContent"];assert r["state"]=="uncertain"
        artifacts=list((root/"artifacts").glob("*.json"));assert len(artifacts)==2
        host_file=root/"artifacts"/(oid+"-1.json");assert host_file in artifacts
        first=hashlib.sha256(host_file.read_bytes()).hexdigest()
        assert app.call(dict(action="commit",id=oid))["structuredContent"]["state"]=="uncertain"
        # Independent store inspection + native verification, no redispatch.
        settled=Gateway(root).recover(oid);assert settled["state"]=="committed"
        assert hashlib.sha256(host_file.read_bytes()).hexdigest()==first
        assert len(list((root/"artifacts").glob("*.json")))==2
        calls=[json.loads(x) for x in countfile.read_text().splitlines()]
        assert [r["op"] for r in calls if r["run_id"]==oid]==["perform","verify"]
        app.close()
    finally:app.stop()
    # Explicit denied effect from a third configured principal.
    denied=Session(base,root,"blocked","application_workload.py")
    try:
        denied.ready();d=denied.call(dict(action="record",key="denied",value="Unapproved change"))["structuredContent"]
        assert d["state"]=="denied"
        assert denied.call(dict(action="commit",id=d["id"]))["structuredContent"]["state"]=="denied"
        assert len(list((root/"artifacts").glob("*.json")))==2
        denied.close()
    finally:denied.stop()
    rows=g.evidence();head=rows[-1]["hash"];assert verify_evidence(rows,head)
    export=dict(format="ominus-isolation-evidence-v1",scope="sealed compute worker; not arbitrary agent sandbox",profile="sealed-compute-v1",kernel=os.uname().release,
        unsealed_baseline_write_open=True,protected_resource="artifact host instance identity and receipt directory",
        ipc_events=agent.events+app.events+denied.events,os_probes=probes["probes"],protected_resource_unchanged=hashlib.sha256(target.read_bytes()).hexdigest()==before,
        inherited_witness_unchanged=witness.read_bytes()==b"unchanged",outcomes=[dict(operation=op,state=result["state"],receipt=result["receipt"]),dict(operation=oid,initial="uncertain",state=settled["state"],receipt=settled["receipt"],independent_file_digest=first),dict(operation=d["id"],state="denied")],artifact_count=2,host_invocation_witness=calls,head=head,events=rows)
    (base/"isolation-evidence.json").write_text(json.dumps(export,indent=2))
    print(f"Isolation scene PASS: actual SCM_CREDENTIALS refusal, {len(probes['probes'])} kernel-level direct access denials, 2 real receipts, 1 denied effect, recovery without duplicate mutation; {len(rows)} Blood journal events.")
    return export

def targeted_scene(base):
    base=pathlib.Path(base);root=initialize(base/"owner");g=Gateway(root)
    op=g.propose("agent","preapproved","artifact@1","publish",{"value":"targeted operation"})["id"]
    rev=g.review(op);g.approve(op,rev["request_digest"],rev["policy_digest"])
    a=Session(base,root,"agent","mcp_workload.py",(root/"artifacts/instance-id",),rogue_op=op)
    try:
        a.ready();assert line(a.p.stdout)["event"]=="os_probes"
        assert g.status("agent",op)["state"]=="ready"
        assert not list((root/"artifacts").glob("*.json"))
        assert len([x for x in a.events if x["event"]=="peer_denied"])==2
        result=a.tool("execute",operation=op)["structuredContent"];assert result["state"]=="committed"
        assert len(list((root/"artifacts").glob("*.json")))==1
        a.close()
    finally:a.stop()
    return dict(events=a.events,operation=op,preapproved=True,artifacts_before_legitimate=0,artifacts_after_legitimate=1,final_state=result["state"],receipt=result["receipt"])

class Tests(unittest.TestCase):
    def test_acceptance(self):
        with tempfile.TemporaryDirectory(prefix="ominus-isolation-") as d:accept_scene(d)
    def test_wrong_pid_cannot_execute_preapproved_operation(self):
        with tempfile.TemporaryDirectory(prefix="ominus-isolation-") as d:targeted_scene(d)
    def test_fail_closed_regular_file_stdio(self):
        # A file-backed stdout might be a protected inherited write handle.
        # Required profile must reject it BEFORE workload code can execute.
        with tempfile.TemporaryDirectory(prefix="ominus-isolation-") as d:
            base=pathlib.Path(d);root=initialize(base/"owner");target=base/"stdout-file"
            with target.open("wb") as out:
                a=Session(base,root,"agent","mcp_workload.py",(root/"artifacts/instance-id",),stdout=out)
                try:
                    a.p.stdin.close();rc=a.p.wait(timeout=10)
                    stderr=a.p.stderr.read()
                    self.assertNotEqual(rc,0);self.assertIn("workload not started",stderr);self.assertEqual(target.read_bytes(),b"")
                    self.assertFalse(list((root/"artifacts").glob("*.json")))
                finally:a.stop()
if __name__=="__main__":unittest.main(verbosity=2)
