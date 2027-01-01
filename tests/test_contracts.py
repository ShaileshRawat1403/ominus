"""Method-level ABI compatibility and durable output-contract conformance."""
import copy,itertools,json,pathlib,selectors,sqlite3,subprocess as sp,tempfile
root=pathlib.Path(__file__).resolve().parents[1]; binary=root/"bin"/"ominus"
def run(*args):
    return sp.run([binary,*args],capture_output=True,text=True,timeout=8)
def write(path,obj):
    path.write_text(json.dumps(obj,indent=2)+"\n");return path
def field(name,kind,required=True,max_bytes=0):
    return dict(name=name,kind=kind,required=required,max_bytes=max_bytes)
def catalog(input_fields,output_fields,id="ledger-spec@1",effect="ledger.write"):
    return dict(schema=1,id=id,methods=[dict(service="ledger@1",verb="append",effect=effect,input=dict(fields=input_fields),output=dict(fields=output_fields))])
def contract_workflow():
    w=json.loads((root/"examples"/"workflow.json").read_text())
    w["run_id"]="typed-lab"
    w["contracts"]=catalog([field("value","string",True,64)],[field("receipt","string",True,64)])
    for t in w["tasks"]:t["payload"]=json.dumps({"value":t["payload"]})
    return w
def receive(p):
    with selectors.DefaultSelector() as s:
        s.register(p.stdout,selectors.EVENT_READ);assert s.select(8),"native frame timeout"
    line=p.stdout.readline();assert line,(p.poll(),p.stderr.read());return json.loads(line)
def send(p,obj):
    p.stdin.write((json.dumps(obj)+"\n").encode());p.stdin.flush()
def launch(*args):
    return sp.Popen([binary,*args],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,bufsize=0)
def finish(p,status):
    obj=receive(p);assert obj["kind"]=="terminal" and obj["report"]["status"]==status,obj
    p.wait(timeout=5);return obj
def ack(r,observed,outcome="ok"):
    return dict(run_id=r["run_id"],ticket=r["ticket"],outcome=outcome,observed=observed)
with tempfile.TemporaryDirectory() as tmp:
    d=pathlib.Path(tmp)
    a=d/"old.json";b=d/"new.json"
    v=field("value","string",True,3)
    old=catalog([v],[field("receipt","string",False,3)])
    new=catalog([v,field("note","boolean",False)],[field("receipt","string",True,1)],id="ledger-spec@2")
    assert run("contract-diff",write(a,old),write(b,new)).returncode==0
    r=run("contract-diff",write(a,new),write(b,old));assert r.returncode!=0
    assert {e["code"] for e in json.loads(r.stdout)["errors"]}=={"input_narrowed","output_widened"}
    changed=copy.deepcopy(old);changed["methods"][0]["effect"]="other"
    r=run("contract-diff",write(a,old),write(b,changed));assert r.returncode!=0
    # Complete finite oracle for this small fragment: closed object with zero/one
    # optional or required string fields; all lengths relevant to bounds <=3.
    shapes=[[]]+[[field("value","string",required,m)] for required in (False,True) for m in (1,2,3)]
    objects=[{}]+[{"value":"x"*n} for n in range(5)]+[{"value":0},{"value":False},{"extra":""}]
    def accepted(shape,obj):
        if not shape:return not obj
        f=shape[0]
        if not obj:return not f["required"]
        return set(obj)=={"value"} and type(obj["value"]) is str and len(obj["value"])<=f["max_bytes"]
    count=0
    for x,y in itertools.product(shapes,repeat=2):
        old=catalog(x,[]);new=catalog(y,[])
        expected=all(not accepted(x,obj) or accepted(y,obj) for obj in objects)
        actual=run("contract-diff",write(a,old),write(b,new))
        assert (actual.returncode==0)==expected,(x,y,actual.stdout)
        # Same language inclusion applied in the reverse direction for outputs.
        old=catalog([],y);new=catalog([],x)
        actual=run("contract-diff",write(a,old),write(b,new))
        assert (actual.returncode==0)==expected,(x,y,actual.stdout)
        count+=2
    print(f"contract inclusion: {count} finite independent input/output variance checks PASS")
    workflow=contract_workflow();wf=write(d/"typed.json",workflow)
    assert run("work-plan",wf).returncode==0
    for payload in ['{"value":42}','{"extra":"hi"}','{"value":"x","value":"y"}','{"value":"x","extra":1}','[]','not json']:
        bad=copy.deepcopy(workflow);bad["tasks"][0]["payload"]=payload
        path=write(d/"bad.json",bad);journal=d/"no-journal"
        p=run("work-start",path,journal)
        assert p.returncode!=0 and json.loads(p.stdout)["error"]["code"]=="invalid_method_input",p.stdout
        assert not journal.exists()
    bad=copy.deepcopy(workflow);bad["tasks"][0]["verb"]="undeclared"
    p=run("work-plan",write(d/"bad.json",bad))
    assert p.returncode!=0 and json.loads(p.stdout)["error"]["code"]=="unregistered_method"
    bad=copy.deepcopy(workflow);bad["contracts"]["methods"][0]["effect"]="other"
    p=run("work-plan",write(d/"bad.json",bad))
    assert p.returncode!=0 and json.loads(p.stdout)["error"]["code"]=="method_effect_mismatch"
    print("method preflight: schema, duplicate keys, unknown fields, unregistered verbs and effect substitution PASS")
    journal=d/"typed.journal"
    conn=sqlite3.connect(d/"external.sqlite");conn.execute("create table receipts(ticket integer primary key,value text)");conn.commit()
    p=launch("work-start",wf,journal)
    try:
        effect=receive(p)["request"];assert effect["ticket"]==1 and effect["contract_id"]=="ledger-spec@1"
        conn.execute("insert into receipts values(?,?)",(effect["ticket"],json.loads(effect["payload"])["value"]));conn.commit()
        send(p,ack(effect,'{"receipt":123}'))
        f=finish(p,"needs_reconciliation")
        assert f["report"]["completed"]==0 and f["report"]["pending"]["ticket"]==1
        saved=json.loads(journal.read_text());assert saved["records"][-1]["settlement"]["outcome"]=="unknown"
        wrong=write(d/"bad-attestation.json",ack(effect,'{"receipt":123}'))
        assert run("work-resolve",journal,wrong).returncode!=0
        assert json.loads(journal.read_text())==saved
        actual=conn.execute("select value from receipts where ticket=1").fetchone()[0]
        assert actual==json.loads(effect["payload"])["value"]
        good=write(d/"attest.json",ack(effect,'{"receipt":"sqlite:1"}'))
        result=run("work-resolve",journal,good);assert result.returncode==0 and json.loads(result.stdout)["completed"]==1
        q=launch("work-resume",journal)
        try:
            for i in [2,3]:
                e=receive(q)["request"];assert e["ticket"]==i
                conn.execute("insert into receipts values(?,?)",(i,json.loads(e["payload"])["value"]));conn.commit()
                send(q,ack(e,json.dumps({"receipt":f"sqlite:{i}"})))
            finish(q,"committed")
        finally:
            if q.poll() is None:q.kill();q.wait()
        assert conn.execute("select count(*) from receipts").fetchone()[0]==3
        j=json.loads(journal.read_text())
        (root/"evidence"/"typed-contract-recovery.json").write_text(json.dumps(j,indent=2)+"\n")
        altered=copy.deepcopy(j);altered["records"][2]["settlement"]["observed"]='{"receipt":999}'
        badj=write(d/"corrupt.journal",altered)
        r=run("work-inspect",badj);assert r.returncode!=0 and json.loads(r.stdout)["status"]=="invalid_journal"
        print("nonconforming success: real committed external effect halted, invalid attestation rejected, verified typed receipt resumed with no duplicate effects PASS")
    finally:
        if p.poll() is None:p.kill();p.wait()
        conn.close()
    (root/"examples"/"typed-workflow.json").write_text(json.dumps(workflow,indent=2)+"\n")
    (root/"examples"/"contracts-v1.json").write_text(json.dumps(catalog([field("value","string",True,32)],[field("receipt","string",False,64)]),indent=2)+"\n")
    (root/"examples"/"contracts-v2.json").write_text(json.dumps(catalog([field("value","string",True,64),field("note","boolean",False)],[field("receipt","string",True,32)],id="ledger-spec@2"),indent=2)+"\n")
