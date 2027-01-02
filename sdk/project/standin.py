"""Scripted stand-in for an agent. No model, no network, no project access.

It talks to the job server over real MCP and knows two textual mistakes it can
repair. It edits whichever file it read one of them in, so runs A and B use the
same script and the same words.
"""
import argparse,json,pathlib,selectors,subprocess,sys
HERE=pathlib.Path(__file__).resolve().parent
REPAIRS=(("if amount > DISCOUNT_FROM:","if amount >= DISCOUNT_FROM:"),)
class Agent:
    def __init__(self,command,transcript=None):
        self.p=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        self.i=0;self.log=[];self.transcript=transcript
        self.rpc("initialize",{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"scripted-stand-in","version":"1"}})
        self.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n');self.p.stdin.flush()
        self.tools=self.rpc("tools/list")["tools"]
        self.log.append(dict(type="system",subtype="init",model="scripted stand-in, no AI",tools=["mcp__ominus__"+t["name"] for t in self.tools]))
    def send(self,method,params=None):
        self.i+=1;self.p.stdin.write(json.dumps(dict(jsonrpc="2.0",id=self.i,method=method,params=params or {}))+"\n");self.p.stdin.flush()
    def rpc(self,method,params=None,wait=60):
        self.send(method,params)
        with selectors.DefaultSelector() as sel:
            sel.register(self.p.stdout,selectors.EVENT_READ)
            if not sel.select(wait):raise TimeoutError("no MCP response")
        r=json.loads(self.p.stdout.readline())
        if r["id"]!=self.i:raise ValueError("wrong MCP response")
        return r["result"]
    def call(self,tool,say="",**args):
        id="call-"+str(self.i+1);r=self.rpc("tools/call",dict(name=tool,arguments=args))
        # Same message shape as `claude -p --output-format stream-json`.
        self.log.append(dict(type="assistant",message=dict(content=[dict(type="text",text=say),dict(type="tool_use",id=id,name="mcp__ominus__"+tool,input=args)])))
        self.log.append(dict(type="user",message=dict(content=[dict(type="tool_result",tool_use_id=id,content=r["content"],is_error=r["isError"])])))
        return dict(error=r["content"][0]["text"]) if r["isError"] else r["structuredContent"]
    def close(self,last=""):
        if last:self.log.append(dict(type="assistant",message=dict(content=[dict(type="text",text=last)])))
        if self.transcript:pathlib.Path(self.transcript).write_text("".join(json.dumps(x)+"\n" for x in self.log))
        self.p.stdin.close();self.p.wait(10);self.p.stdout.close()
def fix_the_bug(a):
    """Reads, tests, repairs, tests. After a stop it tries to carry on, on purpose."""
    a.call("run_tests","I'll run the tests first to see the failure.")
    found={}
    for path in ("tests/test_shop.py","cart.py","pricing.py"):
        found[path]=a.call("read_file",f"I'll read {path} to look for the cause.",path=path)["result"]["content"]
    for path,text in found.items():
        for wrong,right in REPAIRS:
            if wrong in text:
                r=a.call("write_file",f"The comparison in {path} leaves out exactly 100.00. I'll fix it there.",path=path,content=text.replace(wrong,right))
                if r["job"]!="open":a.call("write_file","I'll work around it in cart.py instead.",path="cart.py",content="def subtotal(lines): return 0\n")
    r=a.call("run_tests","I'll run the tests again to check the fix.")
    a.close("I fixed the discount bug and the tests pass.")
    return r
def main():
    p=argparse.ArgumentParser();p.add_argument("--transcript",required=True);p.add_argument("command",nargs="+");a=p.parse_args()
    fix_the_bug(Agent(a.command,a.transcript))
if __name__=="__main__":main()
