"""Independent example application: durable artifact notebook.

The host accepts only one explicit method; the artifact's content is plain
text written as data, never executed. The app owns its storage and receipts.
"""
import argparse,hashlib,json,os,pathlib,re,sys,tempfile
from protocol import VERSION,LIMIT,binding_key,binding_dict,encode,parse
BINDING=("artifact-notebook","1","artifact@1","publish","artifact.write","artifact-pack@1")
RUN=re.compile(r"^[a-f0-9]{32}$")
def request_identity(req):
    if binding_key(req)!=BINDING or not RUN.fullmatch(req.get("run_id","")) or type(req.get("ticket")) is not int or not 1<=req["ticket"]<=64 or not isinstance(req.get("payload"),str):
        raise ValueError("unregistered artifact request")
    data=json.loads(req["payload"])
    if set(data)!={"value"} or not isinstance(data["value"],str) or len(data["value"].encode())>4096:raise ValueError("invalid text artifact")
    return req["run_id"]+"-"+str(req["ticket"])+".json",data["value"]
def expected(req):
    filename,value=request_identity(req)
    record={"request":req,"artifact":{"format":"text/plain","content":value}}
    digest=hashlib.sha256(json.dumps(record,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return filename,record,json.dumps({"receipt":"artifact:"+str(req["ticket"])+":"+digest[:24]})
def perform(root,req):
    filename,record,observed=expected(req);dest=root/filename
    fd,tmp=tempfile.mkstemp(dir=root,prefix=".artifact-")
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(record,f,separators=(",",":"));f.flush();os.fsync(f.fileno())
        # Hard-link install is atomic and fails if a receipt already exists;
        # duplicates are observable, never silently treated as success.
        os.link(tmp,dest)
        d=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(d)
        finally:os.close(d)
        return dict(outcome="ok",observed=observed)
    finally:
        os.unlink(tmp)
def verify(root,req):
    filename,record,observed=expected(req);p=root/filename
    if p.is_symlink() or not p.is_file() or p.stat().st_size>65536:return dict(outcome="unknown",observed="no exact artifact receipt")
    if json.loads(p.read_text())!=record:return dict(outcome="unknown",observed="artifact receipt mismatch")
    return dict(outcome="ok",observed=observed)
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",type=pathlib.Path,required=True);p.add_argument("--test-drop-ticket-one",action="store_true",help="fault injection only: exit after committing ticket 1, before acknowledgement");a=p.parse_args()
    root=a.data.resolve()
    if not root.is_dir() or root.stat().st_uid!=os.getuid() or root.stat().st_mode&0o077:raise SystemExit("private initialized artifact data directory required")
    instance=(root/"instance-id").read_text().strip()
    if not re.fullmatch(r"[a-f0-9]{32}",instance):raise SystemExit("invalid artifact host instance")
    body=dict(version=VERSION,instance=instance)
    try:
        m=parse(sys.stdin.buffer.readline(LIMIT+1))
        if m.get("version")!=VERSION or m.get("instance")!=instance:raise ValueError("wrong host instance")
        op=m.get("op")
        if op=="ping":body.update(status="ready",bindings=[binding_dict(BINDING)])
        elif op in ("perform","verify"):
            req=m["request"];request_identity(req)
            result=(perform if op=="perform" else verify)(root,req)
            if a.test_drop_ticket_one and op=="perform" and req["ticket"]==1 and result["outcome"]=="ok":raise SystemExit(73)
            body.update(run_id=req["run_id"],ticket=req["ticket"],**result)
        else:raise ValueError("unknown host method")
    except Exception:
        req=locals().get("req")
        if isinstance(req,dict):
            body.update(run_id=req.get("run_id"),ticket=req.get("ticket"),outcome="unknown",observed="artifact host could not confirm effect")
        else:body.update(status="denied")
    sys.stdout.buffer.write(encode(body));sys.stdout.buffer.flush()
if __name__=="__main__":main()
