import json,pathlib,subprocess as sp,sys,selectors
ROOT=pathlib.Path(__file__).resolve().parents[2]
server=ROOT/"sdk/mcp/server.py"
profile=json.loads((ROOT/"examples/local.json").read_text())
workflow=json.loads((ROOT/"examples/typed-workflow.json").read_text())
meta={"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}
def session(modern):
    p=sp.Popen([sys.executable,server],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,text=True,bufsize=1)
    i=0
    def rpc(method,params=None,notification=False):
        nonlocal i
        i+=1;req={"jsonrpc":"2.0","method":method}
        if not notification:req["id"]=i
        if params is not None:req["params"]=params
        p.stdin.write(json.dumps(req)+"\n");p.stdin.flush()
        if notification:return
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ);assert sel.select(8)
        r=json.loads(p.stdout.readline());assert r["jsonrpc"]=="2.0" and r["id"]==i
        return r
    try:
        if modern:
            d=rpc("server/discover")["result"];assert "2026-07-28" in d["supportedVersions"]
            wrong=rpc("tools/list",{"_meta":{**meta,"io.modelcontextprotocol/protocolVersion":"1900-01-01"}});assert wrong["error"]["code"]==-32022
        else:
            d=rpc("initialize",{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}})["result"];assert d["protocolVersion"]=="2025-11-25"
            rpc("notifications/initialized",notification=True)
        def call(method,params=None):return rpc(method,{**(params or {}),**({"_meta":meta} if modern else {})})
        tools=call("tools/list")["result"]["tools"];assert len(tools)==4 and all(t["annotations"]["readOnlyHint"] for t in tools)
        r=call("tools/call",{"name":"ominus_compose","arguments":{"manifest":profile}})["result"];assert r["structuredContent"]["ok"]
        r=call("tools/call",{"name":"ominus_plan","arguments":{"workflow":workflow}})["result"];assert r["structuredContent"]["ok"] and len(r["structuredContent"]["requests"])==3
        # A client cannot call an arbitrary runner, supply paths or forge a
        # settlement through the planning-only adapter.
        r=call("tools/call",{"name":"ominus_execute","arguments":{"command":"anything"}});assert r["error"]["code"]==-32602
        r=call("tools/call",{"name":"ominus_plan","arguments":{"workflow":workflow,"path":"/etc/passwd"}});assert r["error"]["code"]==-32602
    finally:p.stdin.close();p.wait(timeout=5)
session(True);session(False)
print("MCP wire conformance smoke PASS: modern discovery/version rejection, legacy initialize, four read-only tools, native preflight, unregistered tool/path rejection.")
