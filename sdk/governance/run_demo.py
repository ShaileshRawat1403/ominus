"""Record a fully local sample trace for the offline audit report."""
import argparse,json,pathlib
from demo import initialize
from gateway import Gateway,verify_evidence
from audit_report import render
from test_gateway import MCP
def main():
    p=argparse.ArgumentParser();p.add_argument("directory");a=p.parse_args()
    root=initialize(a.directory);g=Gateway(root);m=MCP(root)
    try:
        a=m.propose("review-01","Publish reviewed release note.")
        assert m.execute(a["id"])["state"]=="approval_required"
        d=g.review(a["id"]);g.approve(a["id"],d["request_digest"],d["policy_digest"])
        assert m.execute(a["id"])["state"]=="committed"
        b=g.propose("blocked","blocked-01","artifact@1","publish",{"value":"Unapproved publication."})
        assert b["state"]=="denied"
        p=json.loads((root/"policy.json").read_text());p["routes"][0]["argv"].append("--test-drop-ticket-one")
        (root/"policy.json").write_text(json.dumps(p))
        c=g.propose("application","recover-01","artifact@1","publish",{"value":"Inventory receipt created."})
        assert g.execute("application",c["id"])["state"]=="uncertain"
        assert Gateway(root).recover(c["id"])["state"]=="committed"
    finally:m.close()
    rows=g.evidence();assert verify_evidence(rows)
    export=dict(format="ominus-evidence-v1",chain_valid=True,head=rows[-1]["hash"],events=rows)
    (root/"evidence.json").write_text(json.dumps(export,indent=2))
    (root/"audit.html").write_text(render(export))
    print(f"Recorded {len(rows)} events, {len(list((root/'artifacts').glob('*.json')))} durable receipts. Audit report: {root/'audit.html'}")
if __name__=="__main__":main()
