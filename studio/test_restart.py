"""Studio's workspace/journal survive a complete server process restart."""
import hashlib,json,pathlib,subprocess as sp,sys,tempfile,time,socket,urllib.request,urllib.error,sqlite3
ROOT=pathlib.Path(__file__).resolve().parents[1]
def port():
    with socket.socket() as s:s.bind(("127.0.0.1",0));return s.getsockname()[1]
p=port();base=f"http://127.0.0.1:{p}"
def req(path,data=None,token=None,origin=base,expected=200):
    h={}
    if data is not None:h={"Content-Type":"application/json","Origin":origin,"X-OMINUS-Token":token or ""}
    q=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=h)
    try:
        with urllib.request.urlopen(q,timeout=10) as r:
            assert r.status==expected
            return json.load(r)
    except urllib.error.HTTPError as e:
        assert e.code==expected,(e.code,e.read());return json.load(e)
def start(d):
    server=sp.Popen([sys.executable,ROOT/"studio/server.py","--port",str(p),"--data",str(d)],stdout=sp.PIPE,stderr=sp.PIPE,text=True)
    for _ in range(50):
        try:return server,req("/api/bootstrap")
        except OSError:time.sleep(.05)
    raise RuntimeError("server failed to start")
def stop(process):process.terminate();process.wait(timeout=5)
with tempfile.TemporaryDirectory() as td:
 d=pathlib.Path(td);s,b=start(d);token=b["token"]
 try:
    req("/api/state",{},token,origin="https://wrong.example",expected=403)
    req("/api/state",{},None,expected=403)
    draft=b["space"]["workflows"][0];draft["name"]="Persisted independently"
    saved=req("/api/workflow/save",draft,token)["draft"]
    r=req("/api/run",{"workflow_id":saved["id"],"mode":"lost"},token)
    runid=r["id"]
    for _ in range(50):
        r=req("/api/run/detail",{"id":runid},token)
        if not r["active"]:break
        time.sleep(.05)
    assert not r["active"] and r["report"]["status"]=="needs_reconciliation",r
 finally:stop(s)
 s,b=start(d);token=b["token"]
 try:
    assert any(x["name"]=="Persisted independently" for x in b["space"]["workflows"])
    assert any(x["id"]==runid and x["status"]=="needs_reconciliation" for x in b["space"]["runs"])
    rec=req("/api/run/recover",{"id":runid},token)
    assert rec["report"]["status"]=="committed"
    with sqlite3.connect(d/"runs"/runid/"receipt.sqlite") as db:
      assert db.execute("select count(*) from receipts").fetchone()[0]==3
    # Launch snapshot metadata and exact source survive process replacement.
    snap=rec["snapshot"]
    assert snap["hash_verified"] and hashlib.sha256(snap["source_json"].encode()).hexdigest()==snap["sha256"]
    pr=b["space"]["profiles"][0]
    pr["manifest"]["plugins"].append({"id":"observer","revision":"1","provides":[],"dependencies":[],"effects":[],"ceiling":[]})
    assert req("/api/profile/save",pr,token)["ok"]
    changed=req("/api/run/detail",{"id":runid},token)
    assert changed["snapshot"]["comparison"]["status"]=="changed"
    assert any(x["task"]=="Execution profile" for x in changed["snapshot"]["comparison"]["changes"])
    fork=req("/api/run/fork",{"id":runid},token)
    fp=next(p for p in fork["space"]["profiles"] if p["id"]==fork["draft"]["profile_id"])
    assert fp["id"]!=pr["id"] and fp["manifest"]==snap["workflow"]["profile"]
    assert len(fork["space"]["runs"])==1
    assert len(list((d/"runs").iterdir()))==1
    # Digest is integrity detection against recorded metadata, not protection
    # against malicious local edits to both files.
    source=d/"runs"/runid/"workflow.json"
    source.write_text(snap["source_json"]+" ")
    rejected=req("/api/run/detail",{"id":runid},token,expected=400)
    assert "digest mismatch" in rejected["error"]
    source.write_text(snap["source_json"])
    req("/api/run/detail",{"id":"../something"},token,expected=400)
 finally:stop(s)
print("Studio restart PASS: real saved workspace, lost acknowledgement retained after process restart, verified recovery without duplicate writes, origin/token and path guards.")
