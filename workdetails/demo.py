"""Real local synthetic application, MCP and Git observations for Work Details."""
import argparse,pathlib,sys,json
from session import Session,project,receipt,ROOT,canon
from gateway import Gateway
# Existing disposable gateway fixture -- no external resource writes.
from demo_gateway import initialize_gateway,Client
from render_work import render
from subprocess import run as call
def git(repo,*args):
    return call(["git","-C",str(repo),*args],check=True,text=True,capture_output=True).stdout.strip()
def create_repo(root):
    root.mkdir();git(root,"init","-q","-b","main");git(root,"config","user.name","OMINUS fixture");git(root,"config","user.email","fixture@example.invalid")
    (root/"inventory.py").write_text("def limit():\n    return 10\n")
    (root/"README.md").write_text("# Inventory service\n")
    git(root,"add",".");git(root,"commit","-qm","Initial product");git(root,"checkout","-qb","review")
    return root
def scene(output):
    output=pathlib.Path(output).resolve();output.mkdir()
    repo=create_repo(output/"inventory");gate=initialize_gateway(output/"gateway");g=Gateway(gate)
    session=Session.start(output/"session",repo,gate,"Inventory release / governed work")
    m=Client(gate)
    try:
        a=m.propose("release-note","Publish reviewed inventory release note.")
        assert m.execute(a["id"])["state"]=="approval_required"
        (repo/"inventory.py").write_text("def limit():\n    return 12\n")
        git(repo,"add","inventory.py");git(repo,"commit","-qm","Change stock threshold")
        session.checkpoint("Candidate revision observed")
        d=g.review(a["id"]);g.approve(a["id"],d["request_digest"],d["policy_digest"])
        assert m.execute(a["id"])["state"]=="committed"
        b=g.propose("blocked","blocked-01","artifact@1","publish",{"value":"Unapproved publication."})
        assert b["state"]=="denied"
        session.checkpoint("Approval and denial observed")
        p=json.loads((gate/"policy.json").read_text());p["routes"][0]["argv"].append("--test-drop-ticket-one")
        (gate/"policy.json").write_text(json.dumps(p))
        c=g.propose("application","recover-01","artifact@1","publish",{"value":"Inventory receipt created."})
        assert g.execute("application",c["id"])["state"]=="uncertain"
        session.checkpoint("Lost acknowledgement observed")
        assert Gateway(gate).recover(c["id"])["state"]=="committed"
        (repo/"README.md").write_text("# Inventory service\n\nReview limit changes before publication.\n")
        git(repo,"add","README.md");git(repo,"commit","-qm","Document stock limit review")
        session.checkpoint("Reconciled receipt and new Git revision")
    finally:m.close()
    s=session.export();p=project(s)
    (output/"OMINUS-0.14-Work-Details.html").write_text(render(p))
    (output/"receipt.json").write_text(canon(receipt(s)))
    (output/"private-session-export.json").write_text(canon(s))
    print(len(p["events"]),"events",len(p["checkpoints"]),"checkpoints",len(p["operations"]),"operations")
    return session
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("output");scene(a.parse_args().output)
