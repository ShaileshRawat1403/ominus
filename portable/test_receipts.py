"""Disposable actual signer/consumer processes, no real keys or effects."""
import copy,json,os,pathlib,subprocess,sys,tempfile,time,unittest,shutil
from unittest.mock import patch
from importlib.util import spec_from_file_location,module_from_spec
from receipts import *
from session import project
from snapshot import ReviewError
# Resolve existing public fixture explicitly (there are multiple demo modules).
spec=spec_from_file_location("_portable_work_demo",ROOT/"workdetails/demo.py")
demo=module_from_spec(spec);spec.loader.exec_module(demo)
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix="ominus-portable-test-")
        cls.root=pathlib.Path(cls.tmp.name)
        cls.owner=demo.scene(cls.root/"scene")
        r=project(cls.owner.export())
        cls.binding=session_binding(r,next(o["id"] for o in r["operations"] if o["state"]=="committed"))
        cls.keys=cls.root/"keys";keygen(cls.keys)
        cls.wrong=cls.root/"wrong";keygen(cls.wrong)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=self.root);self.d=pathlib.Path(self.temp.name)
        self.c=Consumer.initialize(self.d/"consumer",self.keys/"public.der","issuer-A","workflow-B")
    def tearDown(self):self.temp.cleanup()
    def signed(self,c=None):
        c=c or self.c.challenge(self.binding)
        return c,issue(self.keys,c,self.owner.root,issuer="issuer-A",audience="workflow-B")
    def test_independent_cli_and_reopen(self):
        b=self.d/"binding.json";b.write_text(canonical(self.binding))
        def call(*args,ok=True):
            r=subprocess.run([sys.executable,str(ROOT/"portable/receipts.py"),*map(str,args)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0 if ok else 1,r.stderr)
        challenge=self.d/"challenge";signed=self.d/"signed";result=self.d/"accepted"
        call("challenge","--consumer",self.c.root,"--binding",b,"--out",challenge)
        call("issue","--keys",self.keys,"--challenge",challenge,"--source",self.owner.root,"--issuer","issuer-A","--audience","workflow-B","--out",signed)
        call("consume","--consumer",self.c.root,"--envelope",signed,"--out",result)
        c=read(challenge);a=read(result);self.assertEqual(a["status"],"signature_and_expected_scope_verified")
        self.assertEqual(Consumer(self.c.root).accepted(c["nonce"]),a)
        call("consume","--consumer",self.c.root,"--envelope",signed,"--out",self.d/"duplicate",ok=False)
        self.assertNotIn(str(self.root),canonical(a));self.assertNotIn("PRIVATE KEY",signed.read_text())
    def test_single_file_consumer_without_runtime(self):
        isolated=self.d/"consumer-only";isolated.mkdir()
        script=isolated/"receipts.py";shutil.copyfile(ROOT/"portable/receipts.py",script)
        consumer=isolated/"independent-state";binding=isolated/"binding.json";binding.write_text(canonical(self.binding))
        def call(*args):
            r=subprocess.run([sys.executable,"-I",str(script),*map(str,args)],cwd=isolated,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
        call("init","--consumer",consumer,"--public",self.keys/"public.der","--issuer","issuer-A","--audience","workflow-B")
        path=isolated/"challenge.json";call("challenge","--consumer",consumer,"--binding",binding,"--out",path)
        c=read(path);e=issue(self.keys,c,self.owner.root,issuer="issuer-A",audience="workflow-B")
        signed=isolated/"signed.json";signed.write_text(canonical(e))
        out=isolated/"accepted.json";call("consume","--consumer",consumer,"--envelope",signed,"--out",out)
        again=isolated/"stored.json";call("accepted","--consumer",consumer,"--nonce",c["nonce"],"--out",again)
        self.assertEqual(read(out)["binding"],self.binding);self.assertEqual(read(again),read(out))
        self.assertFalse((isolated/"bin/ominus").exists())
    def test_tampered_payload_and_wrong_key_retry(self):
        c,e=self.signed();t=copy.deepcopy(e);t["payload"]["source_digest"]="0"*64
        with self.assertRaisesRegex(Refused,"signature verification failed"):self.c.consume(t)
        secret,_=signer_key(self.wrong);t=copy.deepcopy(e);t["signature"]=sign_bytes(secret,t["payload"])
        with self.assertRaisesRegex(Refused,"signature verification failed"):self.c.consume(t)
        self.assertEqual(self.c.consume(e)["binding"],self.binding)
    def test_scope_and_checkpoint_rejected(self):
        for k,v in (("checkpoint_head","0"*64),("git_head","a"*40),("operation_id","0"*32),("principal","another"),("state","denied"),("review_report","0"*64)):
            with self.subTest(k=k):
                b=dict(self.binding,**{k:v});c=self.c.challenge(b)
                with self.assertRaises((Refused,ReviewError)):issue(self.keys,c,self.owner.root,issuer="issuer-A",audience="workflow-B")
        c=self.c.challenge(self.binding)
        for issuer,audience in (("wrong","workflow-B"),("issuer-A","wrong")):
            with self.assertRaisesRegex(Refused,"issuer/audience"):issue(self.keys,c,self.owner.root,issuer=issuer,audience=audience)
        with self.assertRaisesRegex(Refused,"different key"):issue(self.wrong,c,self.owner.root,issuer="issuer-A",audience="workflow-B")
    def test_wrong_audience_and_unknown_challenge(self):
        c,e=self.signed()
        other=Consumer.initialize(self.d/"other",self.keys/"public.der","issuer-A","different")
        with self.assertRaisesRegex(Refused,"unknown consumer challenge"):other.consume(e)
        t=copy.deepcopy(e);t["payload"]["audience"]="different"
        with self.assertRaisesRegex(Refused,"mismatch"):self.c.consume(t)
        self.c.consume(e)
    def test_expiry_and_age(self):
        c,e=self.signed()
        with patch("receipts.now",return_value=e["payload"]["expires_at"]):
            with self.assertRaisesRegex(Refused,"expired"):self.c.consume(e)
        self.c.consume(e)
        observed=self.owner.export()["checkpoints"][-1]["completed_at"]
        with patch("receipts.now",return_value=observed+100):
            c=self.c.challenge(self.binding,max_age=1)
            with self.assertRaises((Refused,ReviewError)):issue(self.keys,c,self.owner.root,issuer="issuer-A",audience="workflow-B")
    def test_two_consumers_race_one_accepts(self):
        c,e=self.signed();path=self.d/"signed";path.write_text(canonical(e))
        procs=[subprocess.Popen([sys.executable,str(ROOT/"portable/receipts.py"),"consume","--consumer",str(self.c.root),"--envelope",str(path),"--out",str(self.d/f"out-{i}")],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for i in range(2)]
        codes=[]
        for p in procs:p.communicate(timeout=30);codes.append(p.returncode)
        self.assertEqual(sorted(codes),[0,1])
    def test_review_current_binding(self):
        from governance import policy,Store,MANDATORY
        repo=demo.create_repo(self.d/"review")
        (repo/"inventory.py").write_text("def limit():\n    return 11\n");demo.git(repo,"add",".");demo.git(repo,"commit","-qm","Review candidate")
        p=policy(repo,"committed","refs/heads/main","HEAD","reviewer",list(MANDATORY))
        s=Store.initialize(self.d/"review-owner",p);r=s._refresh(p);rp=self.d/"report.json";rp.write_text(canonical(r))
        d,_=s.assess(r);d,_=s.assess(r,(d["request_digest"],d["policy_digest"]),30)
        b=review_binding(d);self.assertEqual(b["state"],"approved_at_observation");c=self.c.challenge(b)
        e=issue(self.keys,c,s.root,issuer="issuer-A",audience="workflow-B",report=rp)
        self.assertLessEqual(e["payload"]["expires_at"],d["approval"]["expires"]);self.assertEqual(self.c.consume(e)["binding"],b)
        c=self.c.challenge(b);s.revoke(d["request_digest"])
        with self.assertRaisesRegex(Refused,"actual source does not match"):issue(self.keys,c,s.root,issuer="issuer-A",audience="workflow-B",report=rp)
        (repo/"inventory.py").write_text("def limit():\n    return 22\n");demo.git(repo,"add",".");demo.git(repo,"commit","-qm","Changed review")
        with self.assertRaisesRegex(Refused,"actual source does not match"):issue(self.keys,c,s.root,issuer="issuer-A",audience="workflow-B",report=rp)
    def test_no_generic_signer_or_key_leak(self):
        self.assertEqual((self.keys/"private.pem").stat().st_mode&0o777,0o600)
        self.assertEqual(len((self.keys/"public.der").read_bytes()),44)
        with self.assertRaises(Refused):keygen(ROOT/"portable"/"illegal-key")
        raw=self.d/"bad.der";raw.write_bytes(b"not ed25519")
        with self.assertRaises(Refused):Consumer.initialize(self.d/"bad",raw,"issuer-A","workflow-B")
        with self.assertRaises(ValueError):strict_json('{"x":1,"x":2}')
if __name__=="__main__":unittest.main(verbosity=2)
