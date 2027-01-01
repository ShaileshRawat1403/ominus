"""Real local Git + native gateway acceptance; test-only disposable sources."""
import copy,hashlib,json,pathlib,sqlite3,subprocess,sys,tempfile,unittest
from session import Session,project,receipt,verify_session,checkpoint_hash,head,digest,canon,ReviewError,ZERO,ROOT
from gateway import Gateway
from demo_gateway import initialize_gateway
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location("_workdetails_demo",ROOT/"workdetails/demo.py")
mod=module_from_spec(spec);spec.loader.exec_module(mod)
create_repo,scene,git=mod.create_repo,mod.scene,mod.git

def rehash(s):
    prior=ZERO
    for row in s["gateway_events"]:
        row["prior"]=prior;row["hash"]=hashlib.sha256((prior+"\n"+row["body"]).encode()).hexdigest();prior=row["hash"]
    s["gateway_head"]=prior;prior=ZERO
    for c in s["checkpoints"]:
        c["gateway_head"]=head(s["gateway_events"][:c["gateway_seq"]]);c["prior"]=prior
        c["checkpoint_hash"]=checkpoint_hash(c);prior=c["checkpoint_hash"]
    s["digest"]=digest({k:v for k,v in s.items() if k!="digest"})
    return s

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.directory=pathlib.Path(cls.temp.name)
        cls.owner=scene(cls.directory/"real");cls.s=cls.owner.export()
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_real_trace_and_receipt(self):
        p=project(self.s);self.assertEqual((len(p["events"]),len(p["operations"]),len(p["checkpoints"])),(12,3,5))
        self.assertEqual(sorted(o["state"] for o in p["operations"]),["committed","committed","denied"])
        self.assertTrue(any(e["verification"]=="Native journal inspected: needs_reconciliation" for e in p["events"]))
        self.assertEqual(len(p["checkpoints"][-1]["history"]["commits"]),2)
        self.assertEqual(len(p["checkpoints"][-1]["review"]["files"]),2)
        r=receipt(self.s,expected_head=p["checkpoint_head"]);self.assertTrue(r["external_checkpoint_matched"])
        self.assertEqual(r["authority"],"session_evidence_only")
        self.assertNotIn(str(self.directory),canon(r));self.assertNotIn("Publish reviewed inventory",canon(r))
        self.assertEqual(r["receipt_digest"],digest({k:v for k,v in r.items() if k!="receipt_digest"}))
    def test_digest_and_external_checkpoint(self):
        s=copy.deepcopy(self.s);s["checkpoints"][-1]["label"]="tampered"
        with self.assertRaises(ReviewError):verify_session(s)
        s=copy.deepcopy(self.s);s["checkpoints"].pop();s["gateway_events"]=s["gateway_events"][:s["checkpoints"][-1]["gateway_seq"]]
        rehash(s);self.assertTrue(verify_session(s))
        with self.assertRaises(ReviewError):verify_session(s,self.s["checkpoints"][-1]["checkpoint_hash"])
    def test_rehashed_decision_rejected_by_blood(self):
        s=copy.deepcopy(self.s)
        for row in s["gateway_events"]:
            e=json.loads(row["body"])
            if e["kind"]=="decision":e["data"]["decision"]["reason"]="fabricated result";row["body"]=canon(e);break
        rehash(s);self.assertTrue(verify_session(s))
        with self.assertRaisesRegex(ReviewError,"does not replay"):project(s)
    def test_rehashed_review_result_refused(self):
        s=copy.deepcopy(self.s);r=s["checkpoints"][-1]["review"]
        r["native"]["readiness"]="fabricated"
        r["report_digest"]=digest({k:v for k,v in r.items() if k!="report_digest"})
        rehash(s);self.assertTrue(verify_session(s))
        with self.assertRaisesRegex(ReviewError,"review plan does not replay"):project(s)
    def test_rehashed_journal_cannot_be_reassigned(self):
        s=copy.deepcopy(self.s);settled=[(r,json.loads(r["body"])) for r in s["gateway_events"] if json.loads(r["body"])["kind"]=="settlement"]
        a=settled[0][1];row,b=settled[-1];b["data"]["journal"]=a["data"]["journal"];b["data"]["journal_digest"]=digest(b["data"]["journal"]);row["body"]=canon(b)
        rehash(s);self.assertTrue(verify_session(s))
        with self.assertRaisesRegex(ReviewError,"journal inspection refused"):project(s)
    def test_rollback_refused_at_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);repo=create_repo(root/"repo");gate=initialize_gateway(root/"gate");g=Gateway(gate)
            owner=Session.start(root/"session",repo,gate,"Rollback test")
            g.propose("blocked","one","artifact@1","publish",{"value":"test"})
            owner.checkpoint("Observed denied operation")
            with g._locked() as db:db.execute("DELETE FROM evidence")
            with self.assertRaisesRegex(ReviewError,"rollback or divergent prefix"):owner.checkpoint("Cannot append")
    def test_prior_activity_excluded_and_branch_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);repo=create_repo(root/"repo");gate=initialize_gateway(root/"gate");g=Gateway(gate)
            a=g.propose("agent","one","artifact@1","publish",{"value":"before"})
            owner=Session.start(root/"session",repo,gate,"Existing operation")
            d=g.review(a["id"]);g.approve(a["id"],d["request_digest"],d["policy_digest"])
            owner.checkpoint("Approval observed")
            p=project(owner.export());self.assertEqual(len(p["events"]),1);self.assertTrue(p["operations"][0]["started_before_session"])
            git(repo,"checkout","-qb","different")
            with self.assertRaisesRegex(ReviewError,"branch changed"):owner.checkpoint("Invalid branch")
    def test_non_fast_forward_is_observation_not_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);repo=create_repo(root/"repo");gate=initialize_gateway(root/"gate")
            owner=Session.start(root/"session",repo,gate,"Branch motion")
            start=git(repo,"rev-parse","HEAD")
            (repo/"inventory.py").write_text("def limit():\n    return 25\n")
            git(repo,"add",".");git(repo,"commit","-qm","New candidate");owner.checkpoint("Forward")
            git(repo,"reset","--hard",start)  # isolated fixture only
            s=owner.checkpoint("Returned")
            self.assertFalse(s["checkpoints"][-1]["history"]["previous_is_ancestor"])
            self.assertEqual(project(s)["head"],start)
            self.assertNotEqual(s["checkpoints"][-2]["git_head"],start)
    def test_cli_read_only_exports(self):
        root=self.directory/"real";before=git(root/"inventory","status","--porcelain");gateway=Gateway(root/"gateway");rows=gateway.evidence()
        for cmd in ("render","receipt","export"):
            f=self.directory/(cmd+".out")
            r=subprocess.run([sys.executable,str(ROOT/"workdetails/session.py"),"--state",str(root/"session"),cmd,"--out",str(f),"--checkpoint-head",self.s["checkpoints"][-1]["checkpoint_hash"]],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertGreater(f.stat().st_size,0)
        self.assertEqual(git(root/"inventory","status","--porcelain"),before);self.assertEqual(gateway.evidence(),rows)
if __name__=="__main__":unittest.main(verbosity=2)
