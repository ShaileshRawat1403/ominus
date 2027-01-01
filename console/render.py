"""OMINUS Console: a single read-only session and review workspace.

The owner explicitly selects local session stores and/or historical review
reports. Source projection uses existing native rechecks, not mock events.
Optional consumer acceptance is read from the consumer's own private store.
"""
import argparse,json,pathlib,re,sys
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/"portable"),str(ROOT/"workdetails"),str(ROOT/"review"),str(ROOT/"sdk/governance")]
from session import Session,project,observation_receipt
from receipts import Consumer,session_binding
from snapshot import verify_report,digest,ReviewError
from governance import read_json
MAX=40*1024*1024

def assemble(sessions,reviews,peers=(),binary=ROOT/"bin/ominus"):
    if len(sessions)>8 or len(reviews)>16 or len(peers)>8 or not (sessions or reviews):
        raise ValueError("select one to eight sessions and/or up to sixteen reviews")
    accepted={}
    for consumer,nonce in peers:
        a=Consumer(consumer).accepted(nonce);b=a["binding"]
        if b["kind"]!="session" or a["status"]!="signature_and_expected_scope_verified":
            raise ValueError("only a recorded accepted session observation can join a session")
        if b["session_id"] in accepted:raise ValueError("choose one acceptance per session")
        accepted[b["session_id"]]=a
    items=[];seen=set()
    for path in sessions:
        s=Session(path,binary).export();sid=s["id"];peer=accepted.pop(sid,None)
        if sid in seen:raise ValueError("duplicate selected session")
        seen.add(sid)
        p=project(s,binary,peer["binding"]["checkpoint_head"] if peer else None)
        if peer and (peer["source_digest"]!=s["digest"] or peer["binding"]!=session_binding(p,peer["binding"]["operation_id"])):
            raise ValueError("consumer observation does not match selected session")
        items.append(dict(kind="session",id=sid,title=p["title"],source="Native replay · retained local session",projection=p,receipt=observation_receipt(p),peer=peer))
    if accepted:raise ValueError("recorded acceptance has no matching selected session")
    for report_path,observation_path in reviews:
        r=read_json(report_path);g=read_json(observation_path)
        if not verify_report(r) or g.get("format")!="ominus.review-governance.v1" or g.get("authority")!="point_in_time_review_evidence_only" or g.get("reviewed_report")!=r["report_digest"] or g.get("reviewed_snapshot")!=r["snapshot_id"] or g.get("receipt_digest")!=digest({k:v for k,v in g.items() if k!="receipt_digest"}):
            raise ValueError("historic review/observation binding mismatch")
        key=g["receipt_digest"]
        if key in seen:raise ValueError("duplicate selected review")
        seen.add(key)
        items.append(dict(kind="review",id=key,title=r["repo_label"]+" / review",source="Historical owner-local preflight · digest checked",review=r,governance=g))
    return dict(format="ominus.console.v1",items=items)

def render(data):
    if data.get("format")!="ominus.console.v1":raise ValueError("invalid console data")
    raw=json.dumps(data,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    if len(raw)>MAX:raise ValueError("console projection exceeds size bound")
    parts={"CSS":(HERE/"static/style.css").read_text(),"JS":(HERE/"static/app.js").read_text(),"DATA":raw}
    return re.sub(r"/\*OMINUS_(CSS|JS|DATA)\*/",lambda m:parts[m.group(1)],(HERE/"static/index.html").read_text())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session",action="append",default=[]);p.add_argument("--review",nargs=2,action="append",default=[],metavar=("REPORT","OBSERVATION"))
    p.add_argument("--peer",nargs=2,action="append",default=[],metavar=("CONSUMER","NONCE"))
    p.add_argument("--binary",default=str(ROOT/"bin/ominus"));p.add_argument("--out",required=True)
    a=p.parse_args()
    try:
        data=assemble(a.session,a.review,a.peer,a.binary)
        from receipts import write_new
        write_new(a.out,render(data).encode("utf-8"));print("Rendered",len(data["items"]),"verified or digest-checked sources");return 0
    except (ValueError,RuntimeError,KeyError,TypeError,OSError) as e:print("Console refused: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
