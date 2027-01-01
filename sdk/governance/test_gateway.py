"""End-to-end tests, real native decisions and out-of-process write host."""
import copy,json,pathlib,selectors,subprocess,sys,tempfile,time,unittest
from demo import initialize
from gateway import Gateway,GateError,verify_evidence,digest
HERE=pathlib.Path(__file__).resolve().parent
class MCP:
    def __init__(self,root,principal="agent"):
        self.p=subprocess.Popen([sys.executable,str(HERE/"mcp_gateway.py"),"--data",str(root),"--principal",principal],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
        self.i=0
        self.rpc("initialize",{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"independent-mcp-client","version":"1"}})
    def rpc(self,method,params=None):
        self.i+=1;self.p.stdin.write(json.dumps(dict(jsonrpc="2.0",id=self.i,method=method,params=params or {}))+"\n");self.p.stdin.flush()
        with selectors.DefaultSelector() as sel:
            sel.register(self.p.stdout,selectors.EVENT_READ);assert sel.select(25),"MCP response timeout"
        result=json.loads(self.p.stdout.readline());assert result["id"]==self.i
        return result["result"]
    def tool(self,name,**a):return self.rpc("tools/call",dict(name="ominus_"+name,arguments=a))
    def propose(self,key,value):return self.tool("propose",key=key,service="artifact@1",verb="publish",arguments={"value":value})["structuredContent"]
    def execute(self,op):return self.tool("execute",operation=op)["structuredContent"]
    def close(self):self.p.stdin.close();self.p.wait(timeout=5);self.p.stdout.close()
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=initialize(pathlib.Path(self.temp.name)/"private")
        self.g=Gateway(self.root);self.mcp=MCP(self.root)
    def tearDown(self):self.mcp.close();self.temp.cleanup()
    def count(self):return len(list((self.root/"artifacts").glob("*.json")))
    def propose(self,key="a",value="approved text",principal="application"):
        return self.g.propose(principal,key,"artifact@1","publish",{"value":value})
    def approve(self,op,ttl=300):
        d=self.g.review(op);return self.g.approve(op,d["request_digest"],d["policy_digest"],ttl)
    def test_mcp_denial_approval_and_exactly_one_effect(self):
        tools=self.mcp.rpc("tools/list")["tools"];self.assertEqual(len(tools),3)
        self.assertTrue(self.mcp.tool("approve",operation="x")["isError"])
        a=self.mcp.propose("agent1","alpha");op=a["id"]
        self.assertEqual(a["state"],"approval_required")
        self.assertEqual(self.mcp.execute(op)["state"],"approval_required")
        self.assertEqual(self.count(),0)
        d=self.g.review(op)
        with self.assertRaises(GateError):self.g.approve(op,"0"*64,d["policy_digest"])
        self.approve(op)
        self.assertTrue(self.mcp.tool("propose",key="agent1",service="artifact@1",verb="publish",arguments={"value":"different"})["isError"])
        self.assertEqual(self.mcp.execute(op)["state"],"committed")
        self.assertEqual(self.mcp.execute(op)["state"],"committed")
        self.assertEqual(self.count(),1)
        report=json.loads((self.root/(op+".journal")).read_text())
        self.assertEqual(report["records"][0]["request"]["payload"],'{"value":"alpha"}')
        # Ordinary non-agent application invokes the same kernel without MCP.
        t=time.perf_counter();b=self.propose("app1","beta")
        self.assertEqual(self.g.execute("application",b["id"])["state"],"committed")
        print("Measured SDK propose + execute ms:",round((time.perf_counter()-t)*1000,1))
        self.assertEqual(self.count(),2)
        with self.assertRaises(GateError):self.g.execute("application",op)
        denied=self.propose("x",principal="blocked")
        self.assertEqual(denied["state"],"denied")
        self.assertEqual(self.g.execute("blocked",denied["id"])["state"],"denied")
        self.assertEqual(self.count(),2)
    def test_policy_change_expiry_revocation_contract(self):
        a=self.mcp.propose("stale","alpha");op=a["id"];self.approve(op)
        p=json.loads((self.root/"policy.json").read_text());p["revision"]="2"
        (self.root/"policy.json").write_text(json.dumps(p))
        self.assertEqual(self.mcp.execute(op)["state"],"approval_required")
        self.approve(op,1);time.sleep(1.1)
        self.assertEqual(self.mcp.execute(op)["state"],"approval_required")
        self.approve(op);self.g.revoke(op)
        self.assertEqual(self.mcp.execute(op)["state"],"approval_required")
        self.assertEqual(self.count(),0)
        bad=self.g.propose("application","bad","artifact@1","publish",{"value":3})
        self.assertEqual(bad["state"],"denied")
        self.assertEqual(self.count(),0)
    def test_lost_ack_recovery_no_retry_and_evidence(self):
        p=json.loads((self.root/"policy.json").read_text());p["routes"][0]["argv"].append("--test-drop-ticket-one")
        # Independent host invocation witness; count actual perform requests,
        # not only unique artifacts (which would mask an attempted duplicate).
        witness=self.root/"witness.txt";wrapper=self.root/"count_host.py"
        wrapper.write_text("import sys,json,subprocess,os\nframe=sys.stdin.buffer.readline()\nwith open(sys.argv[1], 'a') as w:\n w.write(json.loads(frame)['op']+'\\n');w.flush();os.fsync(w.fileno())\np=subprocess.run(sys.argv[2:],input=frame,stdout=subprocess.PIPE)\nsys.stdout.buffer.write(p.stdout);sys.exit(p.returncode)\n")
        p["routes"][0]["argv"]=[sys.executable,str(wrapper),str(witness),*p["routes"][0]["argv"]]
        (self.root/"policy.json").write_text(json.dumps(p))
        a=self.propose("lost");op=a["id"]
        self.assertEqual(self.g.execute("application",op)["state"],"uncertain")
        self.assertEqual(self.count(),1)
        # New Gateway instance simulates restart. Neither same key nor execute resends.
        g=Gateway(self.root)
        self.assertEqual(g.execute("application",op)["state"],"uncertain")
        self.assertEqual(self.count(),1)
        self.assertEqual(g.recover(op)["state"],"committed")
        self.assertEqual(self.count(),1)
        self.assertEqual(witness.read_text().splitlines().count("perform"),1)
        self.assertEqual(witness.read_text().splitlines().count("verify"),1)
        rows=g.evidence();head=rows[-1]["hash"]
        self.assertTrue(verify_evidence(rows,head));self.assertFalse(verify_evidence(rows[:-1],head))
        bad=copy.deepcopy(rows);bad[0]["body"]=bad[0]["body"].replace("decision","changed")
        self.assertFalse(verify_evidence(bad,head))
        self.assertEqual(json.loads(rows[-1]["body"])["data"]["journal"]["records"][-1]["kind"],"reconciled")
    def test_mcp_cross_principal_and_injection(self):
        a=self.propose("private")
        self.assertTrue(self.mcp.tool("status",operation=a["id"])["isError"])
        self.assertTrue(self.mcp.tool("propose",key="x",service="artifact@1",verb="publish",arguments={"value":"x"},principal="application")["isError"])
        self.assertTrue(self.mcp.tool("execute",operation=a["id"],approval={"fake":True})["isError"])
        self.assertEqual(self.count(),0)
if __name__=="__main__":unittest.main(verbosity=2)
