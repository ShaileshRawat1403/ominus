"""Build a real integrated Console demo from disposable local sources.

Two actual gateway sessions, one historical live-review preflight, one
consumed signature. No effect or Git mutation outside fixture directories.
"""
import argparse,pathlib,tempfile,sys,json,importlib.util
from render import assemble,render,ROOT
from receipts import Consumer,keygen,issue,session_binding
from session import Session,project
from gateway import Gateway
spec=importlib.util.spec_from_file_location("_console_work_demo",ROOT/"workdetails/demo.py")
work=importlib.util.module_from_spec(spec);spec.loader.exec_module(work)
from governance import Store,policy,MANDATORY
from demo_gateway import initialize_gateway
from snapshot import canon

def init_repo(root,files):
    root.mkdir()
    work.git(root,"init","-q","-b","main");work.git(root,"config","user.name","OMINUS fixture");work.git(root,"config","user.email","fixture@example.invalid")
    for path,c in files.items():
        name=root/path;name.parent.mkdir(parents=True,exist_ok=True);name.write_text(c)
    work.git(root,"add",".");work.git(root,"commit","-qm","Initial application baseline");work.git(root,"checkout","-qb","review")
    return root
def scene(output):
    output=pathlib.Path(output).resolve();output.mkdir()
    with tempfile.TemporaryDirectory(prefix="ominus-console-demo-") as t:
        root=pathlib.Path(t);owner=work.scene(root/"inventory")
        p=project(owner.export());b=session_binding(p,next(o["id"] for o in p["operations"] if o["state"]=="committed"))
        keys=root/"signer";keygen(keys);consumer=Consumer.initialize(root/"consumer",keys/"public.der","ominus-local-demo","independent-workflow")
        challenge=consumer.challenge(b);accepted=consumer.consume(issue(keys,challenge,owner.root,issuer="ominus-local-demo",audience="independent-workflow"))
        repo=init_repo(root/"invoice",{"invoice.py":"def total(items):\n    return sum(items)\n","README.md":"# Invoice validation\n"})
        gate=initialize_gateway(root/"invoice-gateway");g=Gateway(gate)
        second=Session.start(root/"invoice-session",repo,gate,"Invoice validation")
        denied=g.propose("blocked","invoice-01","artifact@1","publish",{"value":"Invoice candidate"})
        assert denied["state"]=="denied"
        (repo/"invoice.py").write_text("def total(items):\n    if any(n < 0 for n in items):\n        raise ValueError('Negative item')\n    return sum(items)\n")
        work.git(repo,"add",".");work.git(repo,"commit","-qm","Reject negative invoice values");second.checkpoint("Denied publication and candidate revision")
        # A separate real review case; no false association with either session.
        review_repo=init_repo(root/"catalog-policy",{
          "domain/rules.py":"def maximum():\n    return 10\n",
          "domain/stock.py":"from domain.rules import maximum\n\ndef allowed(count):\n    return count <= maximum()\n",
          "service/checkout.py":"from domain.stock import allowed\n\ndef approve(count):\n    return allowed(count)\n",
          "tests/test_stock.py":"from domain.stock import allowed\n\ndef test_limit():\n    assert allowed(10)\n",
          "README.md":"# Catalog policy\n"})
        changes={
          "domain/rules.py":"def maximum():\n    return 12\n\ndef minimum():\n    return 1\n",
          "domain/stock.py":"from domain.rules import maximum, minimum\n\ndef allowed(count):\n    return minimum() <= count <= maximum()\n",
          "service/checkout.py":"from domain.stock import allowed\nimport subprocess\n\ndef approve(count):\n    return allowed(count)\n\ndef notify(command):\n    return subprocess.run(command, shell=True)\n",
          "tests/test_stock.py":"from domain.stock import allowed\n\ndef test_limit():\n    assert allowed(12)\n    assert not allowed(13)\n    assert not allowed(0)\n",
          "README.md":"# Catalog policy\n\nAccept quantities between one and twelve.\n"}
        for path,c in changes.items():(review_repo/path).write_text(c)
        work.git(review_repo,"add",".");work.git(review_repo,"commit","-qm","Validate catalog quantities")
        pol=policy(review_repo,"committed","refs/heads/main","HEAD","reviewer",list(MANDATORY))
        store=Store.initialize(root/"review-owner",pol);r=store._refresh(pol);d,_=store.assess(r)
        assert d["state"]=="approval_required";approved,_=store.assess(r,(d["request_digest"],d["policy_digest"]))
        assert approved["state"]=="approved_at_observation"
        (review_repo/"domain/rules.py").write_text("def maximum():\n    return 14\n\ndef minimum():\n    return 1\n")
        work.git(review_repo,"add",".");work.git(review_repo,"commit","-qm","Revise upper bound after approval")
        stale,_=store.assess(r);assert stale["state"]=="stale_review"
        rr=root/"review.json";gg=root/"stale.json";rr.write_text(canon(r));gg.write_text(canon(stale))
        data=assemble([owner.root,second.root],[(rr,gg)],[(consumer.root,accepted["nonce"])])
        (output/"OMINUS-0.16-Console.html").write_text(render(data))
        # Explicitly record only test fixture statistics, not owner private state.
        print("Console sources:",[(i["kind"],i["title"]) for i in data["items"]])
        print("Actual session counts:",[(len(x["projection"]["events"]),len(x["projection"]["checkpoints"])) for x in data["items"] if x["kind"]=="session"])
        print("Review:",stale["state"],"files",len(r["files"]),"layers",len(r["layers"]))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output");scene(p.parse_args().output)
