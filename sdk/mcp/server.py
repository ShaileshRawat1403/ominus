"""Optional local MCP planning adapter; no effects, file reads, model calls,
arbitrary subprocess commands, host credentials or network tools are exposed.
MCP framing (2026-07-28 + legacy 2025-11-25/2025-06-18); OMINUS owns preflight.
"""
import json,pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"python"))
from ominus import Runtime,OminusError
ROOT=pathlib.Path(__file__).resolve().parents[2]
MODERN="2026-07-28"; LEGACY=("2025-11-25","2025-06-18")
VERSIONS=[MODERN,*LEGACY]; PREFIX="io.modelcontextprotocol/"
INFO={"name":"ominus","version":"0.4.0"}
CAPS={"tools":{"listChanged":False}}
MAX=1048576
runtime=Runtime(ROOT/"bin/ominus")
def tool(name,desc,fields):
    return dict(name=name,description=desc,inputSchema=dict(type="object",properties={x:{"type":"object"} for x in fields},required=fields,additionalProperties=False),annotations={"readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":False})
TOOLS=[
 tool("ominus_compose","Validate the declared service graph and transitive authority. No activation or external effects.",["manifest"]),
 tool("ominus_contract_diff","Check backward-compatible replacement of method contracts. No activation.",["old","target"]),
 tool("ominus_plan","Preflight a proposed workflow and return its typed deterministic effect schedule. Does not execute.",["workflow"]),
 tool("ominus_reconcile","Preview dependency-safe plugin restarts; does not mount or unload actual plugins.",["old","target"]),
]
CALLS={
 "ominus_compose":lambda args:runtime.compose(args["manifest"]),
 "ominus_contract_diff":lambda args:runtime.contract_diff(args["old"],args["target"]),
 "ominus_plan":lambda args:runtime.plan(args["workflow"]),
 "ominus_reconcile":lambda args:runtime.reconcile(args["old"],args["target"]),
}
DEFS={x["name"]:x for x in TOOLS}
legacy=False
def error(id,code,message,data=None):
    e={"code":code,"message":message}
    if data is not None:e["data"]=data
    return dict(jsonrpc="2.0",id=id,error=e)
def result(id,value,modern=False):
    if modern:value={**value,"resultType":"complete","_meta":{PREFIX+"serverInfo":INFO}}
    return dict(jsonrpc="2.0",id=id,result=value)
def handle(req):
    global legacy
    if isinstance(req,dict) and "id" not in req and req.get("jsonrpc")=="2.0" and isinstance(req.get("method"),str):
        # Notifications do not execute tools and never receive a response.
        if req["method"]=="notifications/initialized":pass
        return None
    if not isinstance(req,dict) or req.get("jsonrpc")!="2.0" or type(req.get("id")) not in (str,int) or not isinstance(req.get("method"),str):return error(None,-32600,"Invalid request")
    id=req["id"]; method=req["method"];params=req.get("params",{})
    if not isinstance(params,dict):return error(id,-32602,"Expected object params")
    meta=params.get("_meta",{})
    if not isinstance(meta,dict):return error(id,-32602,"Invalid _meta")
    version=meta.get(PREFIX+"protocolVersion")
    if method=="server/discover":
        return result(id,dict(supportedVersions=VERSIONS,capabilities=CAPS,ttlMs=0,cacheScope="private",instructions="Read-only preflight tools. No execution authority."),True)
    if method=="initialize":
        chosen=params.get("protocolVersion")
        if chosen not in LEGACY:chosen=LEGACY[0]
        legacy=True
        return result(id,dict(protocolVersion=chosen,capabilities=CAPS,serverInfo=INFO,instructions="Read-only preflight tools. No execution authority."))
    modern=version is not None
    if modern:
        if version!=MODERN:return error(id,-32022,"Unsupported protocol version",{"supported":VERSIONS,"requested":version})
        if not isinstance(meta.get(PREFIX+"clientCapabilities"),dict):return error(id,-32602,"Missing clientCapabilities metadata")
    elif not legacy:return error(id,-32602,"Discover a supported protocol version or initialize a legacy client")
    if method=="ping":return result(id,{},modern)
    if method=="tools/list":
        if params.get("cursor") is not None:return error(id,-32602,"No further pages")
        data={"tools":TOOLS}
        if modern:data.update(ttlMs=0,cacheScope="private")
        return result(id,data,modern)
    if method=="tools/call":
        name=params.get("name");args=params.get("arguments",{})
        if not isinstance(name,str) or name not in DEFS:return error(id,-32602,"Unknown tool")
        expected=set(DEFS[name]["inputSchema"]["required"])
        if not isinstance(args,dict) or set(args)!=expected or any(not isinstance(v,dict) for v in args.values()):return error(id,-32602,"Invalid tool arguments")
        try:
            answer=CALLS[name](args)
            data={"content":[{"type":"text","text":json.dumps(answer,separators=(",",":"))}],"structuredContent":answer,"isError":False}
        except (OminusError,ValueError,KeyError,TypeError,OSError):
            data={"content":[{"type":"text","text":"Native preflight rejected malformed input."}],"isError":True}
        return result(id,data,modern)
    return error(id,-32601,"Method not found")
def main():
    while True:
        line=sys.stdin.buffer.readline(MAX+1)
        if not line:break
        if len(line)>MAX or not line.endswith(b"\n"):
            print(json.dumps(error(None,-32700,"Invalid or oversized JSON frame")),flush=True);break
        try: req=json.loads(line)
        except (ValueError,UnicodeDecodeError):
            reply=error(None,-32700,"Parse error")
        else:reply=handle(req)
        if reply is not None:print(json.dumps(reply,separators=(",",":")),flush=True)
if __name__=="__main__":main()
