"""Real Git and native-kernel acceptance; no Git writes outside test fixtures."""
import copy,json,pathlib,tempfile,unittest,subprocess,sys
from unittest.mock import patch
from demo import run,write
from snapshot import digest,ReviewError
from governance import Store,policy,MANDATORY,CHECKS,ROOT,compare,native_gate

def fixture(root):
    root.mkdir();run(root,["init","-q","-b","main"])
    run(root,["config","user.name","OMINUS test"]);run(root,["config","user.email","test@example.invalid"])
    write(root,"stock.py","def limit():\n    return 10\n")
    write(root,"notify.py","import subprocess\n")
    run(root,["add","."]);run(root,["commit","-qm","Initial"])
    run(root,["checkout","-qb","review"])
    write(root,"stock.py","def limit():\n    return 12\n")
    write(root,"notify.py","import subprocess\n\ndef notify(cmd):\n    return subprocess.run(cmd, shell=True)\n")
    run(root,["add","."]);run(root,["commit","-qm","Candidate"])
    return root

class Governance(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.t.name)
        self.repo=fixture(self.root/"repo")
        self.p=policy(self.repo,"committed","refs/heads/main","HEAD","reviewer",list(MANDATORY))
        self.s=Store.initialize(self.root/"private",self.p)
        self.r=self.s._refresh(self.p)
    def tearDown(self):self.t.cleanup()
    def check(self,r=None,s=None):return (s or self.s).assess(r or self.r)[0]
    def approve(self,r=None,s=None,ttl=300):
        s=s or self.s;r=r or self.r;d=self.check(r,s)
        return s.assess(r,(d["request_digest"],d["policy_digest"]),ttl)[0]
    def test_approval_reopen_expiry_revoke(self):
        d=self.check();self.assertEqual(d["state"],"approval_required")
        before=run(self.repo,["status","--porcelain"])
        d=self.approve();self.assertEqual(d["state"],"approved_at_observation")
        self.assertEqual(d["native_gate"]["reason"],"bound_owner_approval")
        self.assertEqual(d["authority"],"point_in_time_review_evidence_only")
        self.assertEqual(self.check(s=Store(self.s.root))["state"],"approved_at_observation")
        with patch("governance.time.time",return_value=d["approval"]["expires"]):
            self.assertEqual(self.check()["state"],"approval_required")
        self.s.revoke(d["request_digest"]);self.assertTrue(self.check()["revoked"])
        self.assertEqual(self.check()["state"],"approval_required")
        with self.assertRaises(ReviewError):self.approve()
        self.assertEqual(run(self.repo,["status","--porcelain"]),before)
    def test_ref_drift_and_incremental(self):
        approved=self.approve();write(self.repo,"stock.py","def limit():\n    return 18\n")
        run(self.repo,["add","."]);run(self.repo,["commit","-qm","Move head"])
        d=self.check();self.assertEqual(d["state"],"stale_review");self.assertNotEqual(d["current_snapshot"],d["reviewed_snapshot"])
        self.assertEqual([x["path"] for x in d["comparison"]["carried"]],["notify.py"])
        self.assertEqual(d["historical_approval"]["approval"]["request_digest"],approved["request_digest"])
        self.assertIsNone(d["approval"])
        self.assertEqual(d["comparison"]["changed_or_new_paths"],["stock.py"])
        with self.assertRaises(ReviewError):self.s.assess(self.r,(approved["request_digest"],approved["policy_digest"]))
        # Change a finding's source: never claim it was resolved.
        write(self.repo,"notify.py","import subprocess\n\ndef notify(cmd):\n    return subprocess.run(cmd)\n")
        run(self.repo,["add","."]);run(self.repo,["commit","-qm","Change finding"])
        d=self.check();self.assertEqual(len(d["comparison"]["unmatched_prior"]),1);self.assertEqual(d["comparison"]["carried"],[])
    def test_forged_and_missing_checks(self):
        d=self.check()
        for mode in ("replace","omit"):
            forged=copy.deepcopy(self.r)
            if mode=="replace":forged["checks"][-1]["status"]="pass"
            else:forged["checks"].pop()
            forged["report_digest"]=digest({k:v for k,v in forged.items() if k!="report_digest"})
            self.assertEqual(self.check(forged)["state"],"stale_review")
            with self.assertRaises(ReviewError):self.s.assess(forged,(d["request_digest"],d["policy_digest"]))
        self.s.revise(list(CHECKS))
        self.assertEqual(self.check()["state"],"coverage_incomplete")
        forged=copy.deepcopy(self.r)
        forged["checks"][-1]["status"]="pass"
        forged["report_digest"]=digest({k:v for k,v in forged.items() if k!="report_digest"})
        self.assertNotEqual(self.check(forged)["state"],"approved_at_observation")
    def test_observed_drift_cannot_resurrect(self):
        self.approve()
        head=run(self.repo,["rev-parse","HEAD"])
        write(self.repo,"stock.py","def limit():\n    return 18\n")
        run(self.repo,["add","."]);run(self.repo,["commit","-qm","Temporary revision"])
        self.assertEqual(self.check()["state"],"stale_review")
        run(self.repo,["reset","--hard",head]) # disposable fixture only
        after=self.check()
        self.assertEqual(after["state"],"approval_required");self.assertTrue(after["revoked"])
        with self.assertRaises(ReviewError):self.approve()
    def test_policy_revision_cannot_resurrect(self):
        d=self.approve();self.s.revise(list(CHECKS));self.s.revise(list(MANDATORY))
        after=self.check();self.assertEqual(after["state"],"approval_required");self.assertNotEqual(d["policy_digest"],after["policy_digest"])
        with self.assertRaises(ReviewError):self.s.assess(self.r,(d["request_digest"],d["policy_digest"]))
    def test_staged_drift(self):
        write(self.repo,"stock.py","def limit():\n    return 14\n");run(self.repo,["add","stock.py"])
        p=policy(self.repo,"staged","HEAD","HEAD","reviewer",list(MANDATORY))
        s=Store.initialize(self.root/"stage",p);r=s._refresh(p);self.assertEqual(self.approve(r,s)["state"],"approved_at_observation")
        write(self.repo,"stock.py","def limit():\n    return 15\n");run(self.repo,["add","stock.py"])
        self.assertEqual(self.check(r,s)["state"],"stale_review")
    def test_live_base_and_branch(self):
        self.approve()
        run(self.repo,["branch","-f","main","HEAD"])
        self.assertEqual(self.check()["state"],"stale_review")
        run(self.repo,["checkout","-qb","other"])
        with self.assertRaisesRegex(ReviewError,"HEAD branch changed"):self.check()
        with self.assertRaises(ReviewError):policy(self.repo,"committed",self.r["snapshot"]["base"],"HEAD","reviewer",list(MANDATORY))
    def test_real_race_refuses_mixed_decision(self):
        # Commit a new actual revision between recapture and final observation.
        def move(*args,**kwargs):
            result=native_gate(*args,**kwargs)
            write(self.repo,"stock.py","def limit():\n    return 19\n")
            run(self.repo,["add","stock.py"]);run(self.repo,["commit","-qm","Concurrent update"])
            return result
        with patch("governance.native_gate",side_effect=move):
            with self.assertRaisesRegex(ReviewError,"Git changed during preflight"):self.check()
    def test_cli_and_inspection_only_rehash(self):
        def cli(*args,ok=True):
            r=subprocess.run([sys.executable,str(ROOT/"review/governance.py"),"--state",str(self.s.root),*map(str,args)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0 if ok else 1,r.stderr);return r
        report=self.root/"report.json";cli("capture","--out",report)
        observation=self.root/"observation.json";cli("inspect",report,"--out",observation)
        d=json.loads(observation.read_text())
        self.assertEqual(d["state"],"approval_required")
        cli("approve",report,"--request","0"*64,"--policy",d["policy_digest"],"--out",self.root/"wrong.json",ok=False)
        approved=self.root/"approved.json";cli("approve",report,"--request",d["request_digest"],"--policy",d["policy_digest"],"--out",approved)
        self.assertEqual(json.loads(approved.read_text())["state"],"approved_at_observation")
        cli("revoke",d["request_digest"])
        self.assertEqual(self.check()["state"],"approval_required")
    def test_blocking_and_unsupported(self):
        write(self.repo,"README.md","Bad trailing whitespace. \n");run(self.repo,["add","."]);run(self.repo,["commit","-qm","Whitespace"])
        r=self.s._refresh(self.p);d=self.check(r);self.assertEqual(d["state"],"checks_blocked")
        with self.assertRaises(ReviewError):self.approve(r)
        write(self.repo,"README.md","Clean\n");write(self.repo,"unknown.rs","fn main() {}\n")
        run(self.repo,["add","."]);run(self.repo,["commit","-qm","Unknown syntax"])
        self.assertEqual(self.check(self.s._refresh(self.p))["state"],"coverage_incomplete")
if __name__=="__main__":unittest.main(verbosity=2)
