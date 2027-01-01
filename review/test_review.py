"""Real Git snapshot, native grouping, local findings and receipt acceptance."""
import copy,json,os,pathlib,subprocess,sys,tempfile,unittest
from demo import initialize,write,run
from snapshot import capture,identity,verify_report,receipt,digest,ReviewError,native_plan
from render import render
ROOT=pathlib.Path(__file__).resolve().parents[1];BIN=ROOT/"bin/ominus"
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="ominus-review-test-")
        self.repo,self.base,self.head=initialize(pathlib.Path(self.tmp.name)/"repo")
    def tearDown(self):self.tmp.cleanup()
    def capture(self,**kwargs):return capture(self.repo,"committed",self.base,"HEAD",BIN,**kwargs)
    def test_real_git_review(self):
        before=run(self.repo,["status","--porcelain"])
        r=self.capture();self.assertTrue(verify_report(r));self.assertEqual(r["native"]["readiness"],"blocked")
        q=next(l for l in r["layers"] if "domain/quota.py" in l["paths"])
        self.assertIn("tests/test_quota.py",q["paths"])
        p=next(l for l in r["layers"] if "domain/policy.py" in l["paths"])
        self.assertLess(p["number"],q["number"])
        finding=next(f for f in r["findings"] if f["rule"]=="python.shell-true")
        self.assertEqual(finding["path"],"service/checkout.py")
        file=next(f for f in r["files"] if f["path"]==finding["path"])
        self.assertTrue(any(line["new"]==finding["line"] and "shell=True" in line["text"] for h in file["hunks"] for line in h["lines"]))
        self.assertEqual(run(self.repo,["status","--porcelain"]),before)
        self.assertEqual(self.capture()["report_digest"],r["report_digest"])
        v=receipt(r);self.assertEqual(v["authority"],"review_evidence_only")
        self.assertEqual(v["report_digest"],r["report_digest"])
        tamper=copy.deepcopy(r);tamper["layers"][0]["title"]="forged"
        self.assertFalse(verify_report(tamper));self.assertRaises(ValueError,render,tamper)
    def test_commit_and_staged_freshness(self):
        r=self.capture()
        write(self.repo,"README.md","# Another change\n");run(self.repo,["add","README.md"])
        # committed HEAD not yet changed, exact committed snapshot remains same.
        self.assertEqual(digest(identity(self.repo,"committed",self.base,"HEAD")[0]),r["snapshot_id"])
        write(self.repo,"untracked.txt","not staged")
        write(self.repo,"domain/policy.py","def maximum():\n    return 51\n") # unstaged
        s=capture(self.repo,"staged","HEAD","HEAD",BIN)
        self.assertEqual([f["path"] for f in s["files"]],["README.md"])
        self.assertEqual(s["scope"]["untracked_paths"],1)
        self.assertEqual(s["scope"]["excluded"],"All unstaged/untracked changes")
        write(self.repo,"README.md","# changed staged\n");run(self.repo,["add","README.md"])
        self.assertNotEqual(digest(identity(self.repo,"staged","HEAD","HEAD")[0]),s["snapshot_id"])
        run(self.repo,["commit","-qm","New revision"])
        self.assertNotEqual(digest(identity(self.repo,"committed",self.base,"HEAD")[0]),r["snapshot_id"])
    def test_layout_validation_and_receipt(self):
        layout=dict(format="ominus.review-layout.v1",groups=[
            dict(id="foundation",title="Policy and validation",description="Declared context",paths=["domain/policy.py","domain/quota.py","tests/test_quota.py"],depends_on=[]),
            dict(id="consumer",title="Service and user interface",description="Declared consumer",paths=["service/checkout.py","web/client.js","web/view.js"],depends_on=["foundation"])])
        r=self.capture(layout=layout);self.assertTrue(verify_report(r))
        a=next(l for l in r["layers"] if l["id"]=="declared:foundation")
        b=next(l for l in r["layers"] if l["id"]=="declared:consumer")
        self.assertLess(a["number"],b["number"])
        self.assertIsNotNone(r["layout_digest"]);self.assertEqual(a["declared_context"][0]["description"],"Declared context")
        layout["groups"][1]["paths"].append("domain/policy.py")
        self.assertRaises(ReviewError,self.capture,layout=layout)
    def test_unsupported_content_no_false_coverage(self):
        (self.repo/"binary").write_bytes(b"\x00abc");run(self.repo,["add","binary"]);run(self.repo,["commit","-qm","Binary"])
        r=self.capture()
        self.assertEqual(next(c for c in r["checks"] if c["id"]=="capture")["status"],"unknown")
        self.assertTrue(any(f["rule"]=="capture.unsupported" for f in r["findings"]))
    def test_natively_ordered_graph_matrix(self):
        # Independent reachability oracle on every directed three-node graph
        # with no self edges (including cycles), plus reorder invariance.
        import itertools
        ids=["a","b","c"];edges=[(x,y) for x in ids for y in ids if x!=y]
        for bit in itertools.product((0,1),repeat=len(edges)):
            links={e for e,has in zip(edges,bit) if has}
            groups=[dict(id=x,dependencies=sorted(y for a,y in links if a==x)) for x in ids]
            req=dict(schema=1,groups=groups,required=["c"],checks=[dict(id="c",status="pass")])
            p=native_plan(req,BIN);req["groups"].reverse();self.assertEqual(p,native_plan(req,BIN))
            positions={g:i for i,l in enumerate(p["layers"]) for g in l["groups"]}
            self.assertEqual(set(positions),set(ids))
            reach=set(links)|{(x,x) for x in ids}
            for k in ids:
                reach|={(i,j) for i in ids for j in ids if (i,k) in reach and (k,j) in reach}
            for a,b in itertools.product(ids,repeat=2):
                self.assertEqual(positions[a]==positions[b],(a,b) in reach and (b,a) in reach)
            for a,b in links:self.assertGreaterEqual(positions[a],positions[b])
    @unittest.skipUnless(os.environ.get("OMINUS_REA"),"optional REA executable")
    def test_exact_rea_relationship(self):
        r=self.capture(rea=os.environ["OMINUS_REA"])
        e=r["rea_evidence"];self.assertEqual(e["parsed"],["web/client.js","web/view.js"])
        self.assertTrue(any(d["source"]=="web/view.js" and d["target"]=="web/client.js" for d in e["relations"]))
        a=next(l for l in r["layers"] if "web/client.js" in l["paths"]);b=next(l for l in r["layers"] if "web/view.js" in l["paths"])
        self.assertLess(a["number"],b["number"])
if __name__=="__main__":unittest.main(verbosity=2)
