"""Optional stdio MCP adapter for a configured caller. No owner tools exposed."""
import argparse,json,sys
from gateway import Gateway, GateError, OminusError, strict_json
INFO={"name":"ominus-governance","version":"0.10.0"}
MAX=65536
def definition(name,description,props,read,destructive=False):
    return dict(name=name,description=description,inputSchema=dict(type="object",properties=props,required=list(props),additionalProperties=False),annotations={"readOnlyHint":read,"destructiveHint":destructive,"idempotentHint":True,"openWorldHint":False})
S={"type":"string","maxLength":128}
TOOLS=[
    definition("ominus_propose","Propose a named application operation. Returns policy decision state; does not perform the effect.",{"key":S,"service":S,"verb":S,"arguments":{"type":"object"}},False),
    definition("ominus_execute","Request execution of an existing operation. Blood controls admission; owner approval may be required. Never retries uncertain effects.",{"operation":S},False,True),
    definition("ominus_status","Read state of your own operation.",{"operation":S},True),
]
INSTRUCTIONS="Only registered mediated effects. Request approval from the gateway owner outside MCP."
def dispatch(g,principal,name,a):
    if name=="ominus_propose" and set(a)=={"key","service","verb","arguments"}:return g.propose(principal,**a)
    if name=="ominus_execute" and set(a)=={"operation"}:return g.execute(principal,a["operation"])
    if name=="ominus_status" and set(a)=={"operation"}:return g.status(principal,a["operation"])
    raise GateError("unknown tool or invalid arguments")
def serve(g,principal,inp=sys.stdin.buffer,out=sys.stdout,tools=TOOLS,dispatch=dispatch,instructions=INSTRUCTIONS):
    initialized=False
    while True:
        line=inp.readline(MAX+1)
        if not line:return
        if len(line)>MAX or not line.endswith(b"\n"):return
        id=None
        try:
            q=strict_json(line)
            if not isinstance(q,dict) or q.get("jsonrpc")!="2.0":raise GateError("invalid JSON-RPC")
            if "id" not in q:continue
            id=q["id"];method=q["method"];p=q.get("params",{})
            if not isinstance(p,dict) or type(id) not in (str,int):raise GateError("invalid request")
            if method=="initialize":
                version=p.get("protocolVersion")
                if version not in ("2025-11-25","2025-06-18","2025-03-26"):version="2025-11-25"
                result=dict(protocolVersion=version,serverInfo=INFO,capabilities={"tools":{"listChanged":False}},instructions=instructions)
                initialized=True
            elif not initialized:raise GateError("initialize first")
            elif method=="ping":result={}
            elif method=="tools/list":result={"tools":tools}
            elif method=="tools/call":
                name=p.get("name");a=p.get("arguments",{})
                try:
                    if not isinstance(a,dict):raise GateError("invalid arguments")
                    v=dispatch(g,principal,name,a)
                    result={"content":[{"type":"text","text":json.dumps(v)}],"structuredContent":v,"isError":False}
                except GateError as e:result={"content":[{"type":"text","text":str(e)}],"isError":True}
                except Exception:result={"content":[{"type":"text","text":"Gateway failed closed; check operation status before continuing."}],"isError":True}
            else:raise GateError("unsupported method")
            r=dict(jsonrpc="2.0",id=id,result=result)
        except (ValueError,KeyError,TypeError,UnicodeError):
            r=dict(jsonrpc="2.0",id=id,error={"code":-32602,"message":"Invalid request"})
        print(json.dumps(r,separators=(",",":")),file=out,flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--principal",required=True);a=p.parse_args()
    serve(Gateway(a.data),a.principal)
if __name__=="__main__":main()
