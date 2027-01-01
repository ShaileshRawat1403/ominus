"""Owner-only CLI. Run on the trusted side; do not expose to an agent."""
import argparse,json,pathlib
from gateway import Gateway,verify_evidence
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);sub=p.add_subparsers(dest="cmd",required=True)
    for cmd in ("review","revoke","recover"):
        s=sub.add_parser(cmd);s.add_argument("operation")
    a=sub.add_parser("approve");a.add_argument("operation");a.add_argument("request_digest");a.add_argument("policy_digest");a.add_argument("--ttl",type=int,default=300)
    sub.add_parser("export")
    a=p.parse_args();g=Gateway(a.data)
    if a.cmd=="approve":result=g.approve(a.operation,a.request_digest,a.policy_digest,a.ttl)
    elif a.cmd=="export":
        rows=g.evidence();result=dict(format="ominus-evidence-v1",chain_valid=verify_evidence(rows),head=rows[-1]["hash"] if rows else "0"*64,events=rows)
    else:result=getattr(g,a.cmd)(a.operation)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
