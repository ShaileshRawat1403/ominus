"""Generate two truthful, disposable review observations for the Explain viewer."""
import argparse,json,pathlib
from demo import run,write
from test_governance import fixture
from governance import Store,policy,MANDATORY
from render import render

def main(output):
    output=pathlib.Path(output).resolve();output.mkdir()
    repo=fixture(output/"fixture")
    p=policy(repo,"committed","refs/heads/main","HEAD","reviewer",list(MANDATORY))
    s=Store.initialize(output/"private",p)
    r=s._refresh(p)
    d,_=s.assess(r)
    # This is an owner-triggered approval of a *synthetic fixture*, not
    # an approval of the product or any external user's code.
    approved,_=s.assess(r,(d["request_digest"],d["policy_digest"]))
    write(repo,"stock.py","def limit():\n    return 18\n")
    run(repo,["add","stock.py"]);run(repo,["commit","-qm","Revise configured stock limit"])
    stale,current=s.assess(r)
    for name,value in (("reviewed",r),("current",current),("approved",approved),("stale",stale)):
        (output/(name+".json")).write_text(json.dumps(value,indent=2))
    for name,g in (("Approved",approved),("Stale",stale)):
        (output/("OMINUS-0.13-"+name+".html")).write_text(render(r,g))
    print(approved["state"],stale["state"],"carried:",len(stale["comparison"]["carried"]))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output");main(p.parse_args().output)
