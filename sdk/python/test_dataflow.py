"""Native planner and inspector, tested through public SDK, no simulation of native decisions."""
import copy,json,pathlib,tempfile
from ominus import Runtime,HostRegistry,workflow_from_pack
ROOT=pathlib.Path(__file__).resolve().parents[2]
rt=Runtime(ROOT/"bin/ominus")
base=workflow_from_pack(json.loads((ROOT/"examples/dataflow-workflow-pack.json").read_text()),"dataflow-test")
assert rt.plan(base)["deferred_tasks"]==["archive-summary","audit-publication"]
checks=0
def reject(f):
    global checks
    w=copy.deepcopy(base);f(w);assert not rt.plan(w)["ok"],w;checks+=1
def task(w):return w["tasks"][1]
def binding(w):return task(w)["bindings"][0]
reject(lambda w:w.update(schema=1))
reject(lambda w:w.update(contracts=None))
reject(lambda w:task(w).update(after=[]))
reject(lambda w:binding(w).update(task="audit-publication"))
reject(lambda w:binding(w).update(task="archive-summary"))
reject(lambda w:binding(w).update(output="missing"))
reject(lambda w:binding(w).update(input="missing"))
reject(lambda w:task(w).update(payload='{"value":"literal collision"}'))
reject(lambda w:task(w).update(payload='{"extra":1}'))
reject(lambda w:task(w).update(bindings=[]))
reject(lambda w:task(w)["bindings"].append(dict(binding(w))))
reject(lambda w:w["contracts"]["methods"][1]["output"]["fields"][0].update(required=False))
reject(lambda w:w["contracts"]["methods"][1]["output"]["fields"][0].update(max_bytes=65))
reject(lambda w:w["contracts"]["methods"][1]["output"]["fields"][0].update(kind="boolean",max_bytes=0))
reject(lambda w:task(w).update(after=["archive-summary"]))
# This exact settlement includes JSON escaping and UTF-8. No textual substitution.
receipt='A "quoted" \\ value\nΩ'
def registry(fn):
    hosts=HostRegistry()
    for provider,service,verb,effect in [
        ("ledger","ledger@1","append","ledger.write"),
        ("artifact-notebook","artifact@1","publish","artifact.write")]:
        hosts.register(provider=provider,revision="1",service=service,verb=verb,effect=effect,contract_id="artifact-pack@1",handler=fn)
    return hosts
with tempfile.TemporaryDirectory() as tmp:
    path=pathlib.Path(tmp)/"flow.journal";seen=[]
    def handler(req):
        seen.append(req)
        if req["ticket"]==1:return dict(outcome="unknown",observed="lost")
        return dict(outcome="ok",observed=json.dumps({"receipt":"from-"+str(req["ticket"])}))
    h=registry(handler)
    res=rt.start(base,path,h);assert res["status"]=="needs_reconciliation" and res["next"] is None and len(seen)==1
    assert rt.resume(path,h)["status"]=="needs_reconciliation" and len(seen)==1
    # invalid receipt must not progress; public SDK raises when native refuses.
    try: rt.resolve(path,dict(run_id=base["run_id"],ticket=1,outcome="ok",observed='{"receipt":false}'))
    except RuntimeError: pass
    else: raise AssertionError("invalid receipt accepted")
    assert rt.inspect(path)["status"]=="needs_reconciliation"
    ready=rt.resolve(path,dict(run_id=base["run_id"],ticket=1,outcome="ok",observed=json.dumps({"receipt":receipt})))
    assert json.loads(ready["next"]["payload"])=={"value":receipt}
    assert rt.resume(path,h)["status"]=="committed"
    assert [r["ticket"] for r in seen]==[1,2,3]
    assert json.loads(seen[1]["payload"])=={"value":receipt}
    assert json.loads(seen[2]["payload"])=={"value":"from-2"}
    j=json.loads(path.read_text())
    for record in j["records"]:
        if record["request"]["ticket"]==2:record["request"]["payload"]='{"value":"forged"}'
    path.write_text(json.dumps(j))
    assert rt.inspect(path)["status"]=="invalid_journal"
print(f"Native dataflow PASS: {checks} invalid declarations, blocked unknown, typed reconciliation, exact JSON escaping, three dispatches, tamper refusal.")

# Independent construction of multi-field typed dataflow. The runtime handles
# primitive types, partial literal objects, and dynamic byte-limit refusal.
def multi_case(value, kind, max_bytes=0, copies=1):
    w=copy.deepcopy(base);w["tasks"]=w["tasks"][:2]
    src=w["contracts"]["methods"][1];dst=w["contracts"]["methods"][0]
    src["output"]["fields"]=[dict(name="value",kind=kind,required=True,max_bytes=max_bytes)]
    dst["input"]["fields"]=[dict(name=f"target{i}",kind=kind,required=True,max_bytes=max_bytes) for i in range(copies)]+[dict(name="literal",kind="string",required=True,max_bytes=32)]
    t=w["tasks"][1];t["payload"]='{"literal":"kept"}'
    t["bindings"]=[dict(input=f"target{i}",task=w["tasks"][0]["id"],output="value") for i in range(copies)]
    assert rt.plan(w)["ok"]
    seen=[]
    def host(req):
        seen.append(req)
        return dict(outcome="ok",observed=json.dumps({"value":value},ensure_ascii=False) if req["ticket"]==1 else '{"receipt":"ok"}')
    with tempfile.TemporaryDirectory() as d:
        j=pathlib.Path(d)/"case.journal";report=rt.start(w,j,registry(host))
        expected={"literal":"kept",**{f"target{i}":value for i in range(copies)}}
        if len(json.dumps(expected,ensure_ascii=False,separators=(",",":")).encode())>4096:
            assert report["status"]=="blocked_input" and report["next"] is None and len(seen)==1
            assert rt.inspect(j)==report
        else:
            assert report["status"]=="committed" and len(seen)==2
            assert json.loads(seen[1]["payload"])==expected
for value,kind in [(2**64-1,"u64"),(-2**63,"i64"),(False,"boolean"),(None,"null"),(1.25,"number")]:
    multi_case(value,kind)
multi_case("a" * 2500,"string",2500,2)
multi_case('non-ascii Ω, "quote" and newline\n',"string",64,2)
print("Native typed multi-field PASS: all six primitive kinds, multiple links + literal, oversize blocks without dispatch.")
