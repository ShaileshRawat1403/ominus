import json,pathlib,sqlite3,tempfile
from ominus import Runtime,HostRegistry,workflow_from_pack,OminusError
root=pathlib.Path(__file__).resolve().parents[2]
r=Runtime(root/"bin/ominus")
pack=json.loads((root/"examples"/"receipt-workflow-pack.json").read_text())
w=workflow_from_pack(pack,"python-pack-test")
assert w["run_id"]=="python-pack-test"
assert r.plan(w)["requests"][0]["task"]=="prepare"
assert pack["tasks"]==w["tasks"] and pack["tasks"] is not w["tasks"]
try:workflow_from_pack({**pack,"journal":{}}, "invalid")
except OminusError:pass
else:raise AssertionError("pack with journal metadata accepted")
assert r.plan(w)["ok"] and r.compose(w["profile"])["ok"]
assert r.contract_diff(json.loads((root/"examples/contracts-v1.json").read_text()),json.loads((root/"examples/contracts-v2.json").read_text()))["ok"]
with tempfile.TemporaryDirectory() as d:
 d=pathlib.Path(d); db=sqlite3.connect(d/"app.sqlite")
 db.execute("create table receipts(ticket integer primary key,value text)")
 h=HostRegistry()
 def handler(req):
  db.execute("insert into receipts values(?,?)",(req["ticket"],json.loads(req["payload"])["value"]));db.commit()
  if req["ticket"]==1:raise RuntimeError("failure after commit")
  return {"outcome":"ok","observed":json.dumps({"receipt":f"sqlite:{req['ticket']}"})}
 h.register(provider="ledger",revision="1",service="ledger@1",verb="append",effect="ledger.write",contract_id="ledger-spec@1",handler=handler)
 j=d/"run.journal"
 result=r.start(w,j,h);assert result["status"]=="needs_reconciliation" and result["completed"]==0
 pending=r.inspect(j)["pending"];assert db.execute("select value from receipts where ticket=?",(pending["ticket"],)).fetchone()[0]==json.loads(pending["payload"])["value"]
 report=r.resolve(j,dict(run_id=pending["run_id"],ticket=pending["ticket"],outcome="ok",observed='{"receipt":"sqlite:1"}'));assert report["completed"]==1
 result=r.resume(j,h);assert result["status"]=="committed" and db.execute("select count(*) from receipts").fetchone()[0]==3
 # A missing registration has no handler side effect and definitively refuses.
 result=r.start(w,d/"unregistered.journal",HostRegistry());assert result["status"]=="failed"
 assert db.execute("select count(*) from receipts").fetchone()[0]==3
 db.close()
print("Python SDK PASS: native planning/compatibility, registry exactness, real DB failure and explicit recovery, no duplicate effects.")
