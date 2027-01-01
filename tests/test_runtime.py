"""Independent oracle plus live process lifecycle checks for OMINUS 0.1."""
import copy, json, pathlib, random, subprocess as sp, sys, tempfile, time, shutil, selectors
root=pathlib.Path(__file__).resolve().parents[1]; binary=root/"bin/ominus"
def plugin(id,provides=(),deps=(),effects=(),ceiling=(),revision="1"):
    return dict(id=id,revision=revision,provides=list(provides),dependencies=list(deps),effects=list(effects),ceiling=list(ceiling))
def manifest(plugins,grants=()):
    return dict(schema=1,grants=list(grants),plugins=plugins)
def request(m,old=None):
    inp=dict(version=1,id="external",op="compose" if old is None else "reconcile",target=m,previous=old)
    p=sp.run([binary,"request"],input=json.dumps(inp),text=True,capture_output=True,timeout=10)
    assert p.returncode==0,(p.returncode,p.stderr)
    return json.loads(p.stdout)
def plan(m): return request(m)["plan"]
empty=manifest([])
safe=manifest([plugin("consumer",deps=["storage@1"],ceiling=["disk"]),plugin("store",["storage@1"],effects=["disk"],ceiling=["disk"]),plugin("telemetry")],["disk"])
target=copy.deepcopy(safe); target["plugins"][1]["revision"]="2"
unsafe=copy.deepcopy(safe); unsafe["plugins"][0]["ceiling"]=[]
assert plan(empty)["ok"]
assert [p["id"] for p in plan(safe)["nodes"]]==["store","consumer","telemetry"]
r=plan(unsafe); assert r["errors"][0]["code"]=="authority_escape" and r["errors"][0]["path"]==["consumer","store"]
assert plan(manifest([plugin("p",["service@1"]),plugin("q",["service@1"])]))["errors"][0]["code"]=="ambiguous_provider"
assert plan(manifest([plugin("p",deps=["missing@1"])]))["errors"][0]["code"]=="missing_service"
c=plan(manifest([plugin("a",["a@1"],["b@1"]),plugin("b",["b@1"],["a@1"])]))["errors"][0]
assert c["code"]=="dependency_cycle" and c["path"]==["a","b","a"],c
assert plan(manifest([plugin("p",effects=["disk"],ceiling=["disk"])]))["errors"][0]["code"]=="grant_exceeds_profile"
assert plan(manifest([plugin("same"),plugin("same")]))["errors"][0]["code"]=="duplicate_plugin"
assert plan(manifest([plugin("self",["self@1"],["self@1"])]))["errors"][0]["path"]==["self","self"]
change=request(target,safe)["change"]
assert change["stop"]==["consumer","store"] and change["start"]==["store","consumer"] and change["keep"]==["telemetry"],change
swapped=copy.deepcopy(safe); swapped["plugins"][1]["id"]="better-store"
c=request(swapped,safe)["change"]; assert c["stop"]==["consumer","store"] and c["start"]==["better-store","consumer"]
bad=request(unsafe,safe)["change"]; assert not bad["ok"] and not bad["start"] and not bad["stop"]
# Exhaustive 4-node directed DAG candidate family across all 64 edge subsets.
# Compute reachability and lexicographical topological order independently.
rng=random.Random(0x0A11)
runs=0
def oracle(m):
    by={p["id"]:p for p in m["plugins"]}
    svc={s:p["id"] for p in by.values() for s in p["provides"]}
    dep={k:{svc[s] for s in p["dependencies"]} for k,p in by.items()}
    todo=set(by); order=[]; eff={}
    while todo:
        ready=sorted(k for k in todo if not (dep[k]&todo))
        assert ready
        k=ready[0]; todo.remove(k); order.append(k)
        eff[k]=set(by[k]["effects"]).union(*(eff[x] for x in dep[k]))
    return order,eff,dep
for bits in range(64):
    ps=[]; count=0
    for i in range(4):
        deps=[]
        for j in range(i):
            if (bits>>count)&1: deps.append(f"s{j}@1")
            count+=1
        ps.append(plugin(f"p{i}",[f"s{i}@1"],deps,["disk"] if i==0 else [],["disk"]))
    m=manifest(ps,["disk"]); order,eff,dep=oracle(m)
    r=plan(m); assert r["ok"] and [n["id"] for n in r["nodes"]]==order
    assert {n["id"]:{e["effect"] for e in n["authority"]} for n in r["nodes"]}==eff
    for n in r["nodes"]:
        for e in n["authority"]:
            assert e["path"][0]==n["id"]
            assert all(b in dep[a] for a,b in zip(e["path"],e["path"][1:]))
    shuffled=copy.deepcopy(m); rng.shuffle(shuffled["plugins"])
    for p in shuffled["plugins"]: rng.shuffle(p["dependencies"])
    assert plan(shuffled)==r
    revised=copy.deepcopy(m); changed=rng.choice(order)
    for p in revised["plugins"]:
        if p["id"]==changed:p["revision"]="2"
    affected={changed}
    while True:
        nxt=affected|{x for x,y in dep.items() if y&affected}
        if nxt==affected:break
        affected=nxt
    d=request(revised,m)["change"]
    assert d["stop"]==[x for x in reversed(order) if x in affected]
    assert d["start"]==[x for x in order if x in affected]
    assert d["keep"]==[x for x in order if x not in affected]
    runs+=3
print("composition: 12 directed cases +",runs,"DAG/permutation/replacement oracle checks PASS",flush=True)

def read_json(p,timeout=5):
    # Each peer sends exactly one line per handshake. Unbuffered binary pipe
    # avoids a buffered read racing selectors.
    with selectors.DefaultSelector() as sel:
        sel.register(p.stdout,selectors.EVENT_READ)
        if not sel.select(timeout): raise TimeoutError("peer did not reply")
    line=p.stdout.readline()
    if not line:raise EOFError(f"peer exited {p.poll()}")
    return json.loads(line)
def send(p,x):p.stdin.write((json.dumps(x)+"\n").encode());p.stdin.flush()
class Host:
    def __init__(self): self.active={};self.events=[];self.created={}
    def close(self):
        for p in self.active.values():
            if p.poll() is None:p.kill()
            p.wait(timeout=5)
        self.active.clear()
    def action(self,a):
        id=a["plugin"]; rev=a["revision"]
        if a["operation"]=="start":
            assert id not in self.active
            cmd=[sys.executable,str(root/"tests/plugin.py"),id,rev] if id!="consumer" else [shutil.which("node"),str(root/"tests/plugin.mjs"),id,rev]
            p=sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,bufsize=0)
            self.active[id]=p
            obs=read_json(p);assert obs["ready"]==id and obs["revision"]==rev
            self.created[id]=self.created.get(id,[])+[p.pid]
            send(p,{"op":"ping"});assert read_json(p)==dict(plugin=id,revision=rev)
        elif a["operation"]=="stop":
            p=self.active[id]
            send(p,{"op":"ping"});assert read_json(p)==dict(plugin=id,revision=rev)
            send(p,{"op":"stop"});assert read_json(p)==dict(stopped=id)
            assert p.wait(timeout=5)==0
            del self.active[id]
        else:raise AssertionError(a)
        return "ok"
    def transition(self,old,new,fail=None,stale=False,unknown=False,malformed=False):
        with tempfile.TemporaryDirectory() as td:
            paths=[pathlib.Path(td)/n for n in ["old.json","new.json"]]
            for path,obj in zip(paths,[old,new]):path.write_text(json.dumps(obj))
            p=sp.Popen([binary,"activate",*paths],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,bufsize=0)
            try:
                expected_ticket=1
                while True:
                    frame=read_json(p)
                    if frame["kind"]=="terminal":
                        rc=p.wait(timeout=5)
                        assert (rc==0)==(frame["status"]=="committed")
                        return frame["status"]
                    a=frame["action"];self.events.append(a)
                    assert a["ticket"]==expected_ticket;expected_ticket+=1
                    if fail and fail(a):
                        out="failed_unchanged"
                    elif malformed:
                        p.stdin.write(b"not-json\n");p.stdin.flush();malformed=False;continue
                    elif stale:
                        # Simulate a lost/incorrect settlement AFTER a real effect.
                        out=self.action(a);send(p,{"ticket":a["ticket"]-1,"outcome":out});stale=False;continue
                    elif unknown:
                        out="unknown";unknown=False
                    else:out=self.action(a)
                    send(p,{"ticket":a["ticket"],"outcome":out})
            finally:
                if p.poll() is None:p.kill();p.wait(timeout=5)
    def assert_state(self,m):
        assert set(self.active)=={p["id"] for p in m["plugins"]}
        for desc in m["plugins"]:
            p=self.active[desc["id"]]
            send(p,{"op":"ping"});assert read_json(p)==dict(plugin=desc["id"],revision=desc["revision"])
h=Host()
try:
    assert h.transition(empty,safe)=="committed";h.assert_state(safe)
    pid=h.active["telemetry"].pid
    assert h.transition(safe,target)=="committed";h.assert_state(target)
    assert h.active["telemetry"].pid==pid
    before=len(h.events);assert h.transition(target,unsafe)=="refused";assert len(h.events)==before;h.assert_state(target)
    assert h.transition(target,safe,fail=lambda a:a["phase"]=="apply" and a["operation"]=="start" and a["plugin"]=="consumer")=="rolled_back"
    h.assert_state(target);assert h.active["telemetry"].pid==pid
    assert h.transition(target,safe,fail=lambda a:a["phase"]=="apply" and a["operation"]=="stop" and a["plugin"]=="store")=="rolled_back"
    h.assert_state(target)
    assert h.transition(target,safe,stale=True)=="needs_reconciliation"
    trace_first=copy.deepcopy(h.events)
finally:h.close()
h=Host()
try:
    assert h.transition(empty,safe)=="committed";h.assert_state(safe)
    assert h.transition(safe,target,unknown=True)=="needs_reconciliation"
    h.assert_state(safe)
    assert h.transition(safe,target,malformed=True)=="needs_reconciliation"
    h.assert_state(safe)
finally:h.close()
h=Host()
try:
    assert h.transition(empty,safe)=="committed";h.assert_state(safe)
    assert h.transition(safe,target,fail=lambda a:(a["phase"]=="apply" and a["operation"]=="start" and a["plugin"]=="consumer") or a["phase"]=="rollback")=="needs_reconciliation"
finally:h.close()
print("live lifecycle: Python/Node worker boot, replacement, preserved observer PID, invalid preflight, rollback on start/stop failures, stale/unknown/malformed settlements, rollback failure PASS",flush=True)
# Preserve example inputs and machine evidence for reproducibility.
for name,obj in [("minimal",empty),("local",safe),("updated",target),("authority-escape",unsafe),("replacement",swapped)]:
    (root/"examples"/(name+".json")).write_text(json.dumps(obj,indent=2)+"\n")
(root/"evidence"/"lifecycle-actions.json").write_text(json.dumps({"successful_and_failed":trace_first,"failed_rollback":h.events},indent=2)+"\n")

def profile(base,layers):
    spec=dict(base=base,overlays=layers)
    with tempfile.TemporaryDirectory() as td:
        path=pathlib.Path(td)/"stack.json";path.write_text(json.dumps(spec))
        proc=sp.run([binary,"profile",path],capture_output=True,text=True,timeout=10)
        result=json.loads(proc.stdout)
        assert (proc.returncode==0)==result["ok"]
        return result
stack=[dict(name="plugin-bundle",remove=[],upsert=safe["plugins"],restrict=None),
       dict(name="replace-store",remove=[],upsert=[target["plugins"][1]],restrict=None)]
base=manifest([],["disk"])
assembled=profile(base,stack);assert assembled["ok"] and plan(assembled["manifest"])==plan(target)
r=profile(base,[dict(name="narrow",remove=[],upsert=[],restrict=[]),dict(name="widen",remove=[],upsert=[],restrict=["disk"])])
assert not r["ok"] and r["plan"]["errors"][0]["code"]=="grant_expansion"
r=profile(base,[dict(name="remove-missing",remove=["not-present"],upsert=[],restrict=None)])
assert not r["ok"] and r["plan"]["errors"][0]["code"]=="unknown_removal"
r=profile(base,[dict(name="duplicate",remove=[],upsert=[plugin("same"),plugin("same")],restrict=None)])
assert not r["ok"] and r["plan"]["errors"][0]["code"]=="conflicting_overlay_operation"
(root/"examples"/"stack.json").write_text(json.dumps(dict(base=base,overlays=stack),indent=2)+"\n")
print("profile: compositional overlays, provider override, monotonic grants and invalid edits PASS")
# Exhaustively check every directed graph on three labelled nodes, including
# all self-edges. A separate permutation-based oracle needs no topo algorithm.
import itertools
vertices=["a","b","c"]; pairs=list(itertools.product(vertices,repeat=2)); count=0
for bits in range(512):
    edges={edge for i,edge in enumerate(pairs) if bits&(1<<i)}
    m=manifest([plugin(x,[x+"@1"],[y+"@1" for y in vertices if (x,y) in edges]) for x in vertices])
    orders=[order for order in itertools.permutations(vertices) if all(order.index(y)<order.index(x) for x,y in edges)]
    r=plan(m)
    assert r["ok"]==bool(orders),(bits,r)
    if orders:
        assert [n["id"] for n in r["nodes"]]==list(min(orders))
    else:
        e=r["errors"][0];path=e["path"]
        assert e["code"]=="dependency_cycle" and len(path)>=2 and path[0]==path[-1]
        assert all(pair in edges for pair in zip(path,path[1:])),(bits,path)
    count+=1
print(f"graph exhaustive: all {count} directed three-node graphs (including self-cycles) checked against permutation oracle PASS")
