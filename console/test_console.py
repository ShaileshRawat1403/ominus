"""Projection joins and owner-local read-only HTTP acceptance."""
import importlib.util,json,os,pathlib,re,subprocess,sys,tempfile,unittest,urllib.request,urllib.error
from render import assemble,render,ROOT
from receipts import Consumer,keygen,issue,session_binding
from session import Session,project
from gateway import Gateway
from governance import Store,policy,MANDATORY
spec=importlib.util.spec_from_file_location("_console_demo",ROOT/"console/demo.py");demo=importlib.util.module_from_spec(spec);spec.loader.exec_module(demo)
from demo_gateway import initialize_gateway

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="ominus-ui-tests-");cls.root=pathlib.Path(cls.temp.name)
        cls.owner=demo.work.scene(cls.root/"one")
        cls.p=project(cls.owner.export())
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):self.tmp=tempfile.TemporaryDirectory(dir=self.root);self.d=pathlib.Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_selected_scope_and_duplicate_rejected(self):
        data=assemble([self.owner.root],[]);self.assertEqual(len(data["items"]),1)
        p=data["items"][0]["projection"];self.assertEqual(len(p["events"]),12)
        html=render(data);self.assertIn("OMINUS · Console",html)
        with self.assertRaisesRegex(ValueError,"duplicate"):assemble([self.owner.root,self.owner.root],[])
    def test_consumer_acceptance_exact_join(self):
        keys=self.d/"keys";keygen(keys);c=Consumer.initialize(self.d/"consumer",keys/"public.der","issuer","consumer")
        binding=session_binding(self.p,next(o["id"] for o in self.p["operations"] if o["state"]=="committed"))
        request=c.challenge(binding);a=c.consume(issue(keys,request,self.owner.root,issuer="issuer",audience="consumer"))
        self.assertEqual(assemble([self.owner.root],[],[(c.root,a["nonce"])])["items"][0]["peer"],a)
        with self.assertRaisesRegex(ValueError,"no matching"):
            # No session or review is selected; instead supply separate owner.
            repo=demo.init_repo(self.d/"repo",{"a.py":"x=1\n"});g=initialize_gateway(self.d/"gateway")
            other=Session.start(self.d/"session",repo,g,"Independent session")
            assemble([other.root],[],[(c.root,a["nonce"])])
    def test_historical_review_binding_rejects_tamper(self):
        r=demo.init_repo(self.d/"review",{"policy.py":"def limit():\n    return 1\n"})
        (r/"policy.py").write_text("def limit():\n    return 2\n");demo.work.git(r,"add",".");demo.work.git(r,"commit","-qm","Revise")
        p=policy(r,"committed","refs/heads/main","HEAD","reviewer",list(MANDATORY));s=Store.initialize(self.d/"review-owner",p)
        report=s._refresh(p);g,_=s.assess(report)
        rp=self.d/"report.json";op=self.d/"observation.json";rp.write_text(json.dumps(report));op.write_text(json.dumps(g))
        data=assemble([],[(rp,op)]);self.assertEqual(data["items"][0]["governance"]["state"],"approval_required")
        g["reviewed_snapshot"]="0"*64;op.write_text(json.dumps(g))
        with self.assertRaisesRegex(ValueError,"binding mismatch"):assemble([],[(rp,op)])
    def test_loopback_and_actual_refresh(self):
        repo=demo.init_repo(self.d/"repo",{"main.py":"x=1\n"});groot=initialize_gateway(self.d/"gateway");g=Gateway(groot)
        owner=Session.start(self.d/"session",repo,groot,"Server test")
        proc=subprocess.Popen([sys.executable,str(ROOT/"console/serve.py"),"--session",str(owner.root),"--port","0"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            line=proc.stdout.readline()
            self.assertIn("http://127.0.0.1:",line)
            url=line.strip().split(" ")[-1];base=url.split("?")[0]
            def status(req,expected):
                try:
                    with urllib.request.urlopen(req,timeout=10) as f:return f.status,f.read()
                except urllib.error.HTTPError as e:self.assertEqual(e.code,expected);return e.code,e.read()
            self.assertEqual(status(base,403)[0],403)
            self.assertEqual(status(urllib.request.Request(url,headers={"Host":"example.invalid"}),403)[0],403)
            self.assertEqual(status(urllib.request.Request(url,data=b"{}",method="POST"),405)[0],405)
            self.assertEqual(status(url,200)[0],200)
            if os.environ.get("CHROMIUM"):
                from playwright.sync_api import sync_playwright
                with sync_playwright() as pw:
                    b=pw.chromium.launch(executable_path=os.environ["CHROMIUM"],args=["--no-sandbox"])
                    page=b.new_page(viewport={"width":1440,"height":900},reduced_motion="reduce")
                    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(url);assert page.get_by_role("heading",name="Server test").is_visible()
                    assert page.locator(".event-row").count()==0
                    g.propose("blocked","server-01","artifact@1","publish",{"value":"fixture"});owner.checkpoint("Denied")
                    page.get_by_role("button",name="Refresh",exact=True).click()
                    assert page.locator(".event-row").count()==1
                    assert not errors,errors;b.close()
        finally:
            proc.terminate();proc.communicate(timeout=10)
if __name__=="__main__":unittest.main(verbosity=2)
