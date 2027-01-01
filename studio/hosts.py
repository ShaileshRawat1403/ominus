"""Owner-configured local application bindings. Native Blood owns plan/journal.

A config file is an explicit trust decision outside the web UI. Packs are
data-only and cannot change this registry. No workflow-controlled executable is launched.
"""
import json,os,pathlib,re,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"sdk"/"host_bridge"))
sys.path.insert(0,str(ROOT/"sdk"/"python"))
from protocol import binding_key,binding_dict,call,validate_argv
from ominus import HostRegistry,Runtime
from server import db_at,load,BIN

LEDGER=[("ledger","1","ledger@1","append","ledger.write",c) for c in (None,"ledger-spec@1","artifact-pack@1")]
ID=re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
class Hosts:
    def __init__(self,config=None):
        self.hosts={"ledger":dict(id="ledger",name="Local receipt store",instance="builtin-ledger-v1",bindings=LEDGER,argv=None)}
        self.by_key={k:self.hosts["ledger"] for k in LEDGER}
        if config is None:return
        p=pathlib.Path(config)
        if p.is_symlink() or not p.is_file() or p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077:raise ValueError("host registry must be owner-only")
        obj=load(p)
        if set(obj)!={"schema","hosts"} or obj["schema"]!=1 or not isinstance(obj["hosts"],list) or len(obj["hosts"])>16:raise ValueError("invalid host registry")
        for item in obj["hosts"]:
            if set(item)!={"id","name","instance","argv","bindings"} or not ID.fullmatch(item["id"]) or item["id"] in self.hosts or not isinstance(item["name"],str) or not 0<len(item["name"])<=100 or not re.fullmatch(r"[a-f0-9]{32}",item["instance"]):raise ValueError("invalid host definition")
            if not isinstance(item["bindings"],list) or not 0<len(item["bindings"])<=64:raise ValueError("invalid host bindings")
            validate_argv(item["argv"])
            keys=[binding_key(b) for b in item["bindings"]]
            if len(set(keys))!=len(keys) or any(k in self.by_key for k in keys):raise ValueError("duplicate exact host binding")
            host={**item,"bindings":keys};self.hosts[item["id"]]=host
            self.by_key.update({k:host for k in keys})
    def probe(self,host):
        if host["argv"] is None:return "ready",None
        try:
            r=call(host["argv"],host["instance"],"ping")
            keys=[binding_key(b) for b in r.get("bindings",[])]
            if r.get("status")!="ready" or any(k not in keys for k in host["bindings"]):return "unavailable","Host identity or advertised methods differ"
            return "ready",None
        except Exception:return "unavailable","Host is not reachable or did not confirm its identity"
    def catalog(self):
        out=[]
        for h in self.hosts.values():
            status,detail=self.probe(h)
            out.append(dict(id=h["id"],name=h["name"],transport="built-in" if h["argv"] is None else "trusted stdio",bindings=[binding_dict(k) for k in h["bindings"]],status=status,detail=detail))
        return out
    def routes(self,plan):
        if not plan.get("ok"):return []
        health={h["id"]:h for h in self.catalog()}
        result=[]
        for req in plan["requests"]:
            h=self.by_key.get(binding_key(req))
            result.append(dict(task=req["task"],ticket=req["ticket"],binding=binding_dict(binding_key(req)),host_id=h["id"] if h else None,host_name=h["name"] if h else None,instance=h["instance"] if h else None,status=health[h["id"]]["status"] if h else "unregistered"))
        return result
    def ready(self,plan):
        return bool(plan.get("ok")) and all(x["status"]=="ready" for x in self.routes(plan))
    def matching(self,req,pins):
        key=binding_key(req);h=self.by_key.get(key)
        if h is None:return None
        if pins is None:return h if h["id"]=="ledger" else None # 0.6 legacy runs
        prev=next((p for p in pins if p["ticket"]==req["ticket"]),None)
        if prev and prev["host_id"]==h["id"] and prev["instance"]==h["instance"] and binding_key(prev["binding"])==key:return h
        return None
    def check_pins(self,pins):
        if pins is None:return True
        for r in pins:
            h=self.by_key.get(binding_key(r["binding"]))
            if not h or h["id"]!=r["host_id"] or h["instance"]!=r["instance"] or self.probe(h)[0]!="ready":return False
        return True
    def effect(self,root,req,pins,verify=False):
        h=self.matching(req,pins)
        if h is None:return dict(outcome="unknown",observed="pinned host identity or binding unavailable")
        if h["argv"] is None:
            with db_at(root) as db:
                if verify:
                    row=db.execute("select payload from receipts where run=? and ticket=?",(req["run_id"],req["ticket"])).fetchone()
                    if row!=(req["payload"],):return dict(outcome="unknown",observed="no matching external receipt")
                else:
                    db.execute("insert into receipts values(?,?,?)",(req["run_id"],req["ticket"],req["payload"]));db.commit()
            return dict(outcome="ok",observed=json.dumps({"receipt":f"sqlite:{req['ticket']}"}) if req.get("contract_id") else f"Verified SQLite receipt for ticket {req['ticket']}")
        try:
            response=call(h["argv"],h["instance"],"verify" if verify else "perform",req)
            if response.get("run_id")!=req["run_id"] or response.get("ticket")!=req["ticket"] or response.get("outcome") not in ("ok","unknown","failed_unchanged") or not isinstance(response.get("observed"),str):raise ValueError("invalid host receipt")
            return dict(outcome=response["outcome"],observed=response["observed"])
        except Exception:return dict(outcome="unknown",observed="host response lost or invalid; do not retry the effect")
    def driver(self,root,resume=False,mode="normal"):
        pins=load(root/"meta.json").get("routes");h=HostRegistry();injected=False
        def handle(req):
            nonlocal injected
            response=self.effect(root,req,pins)
            if response["outcome"]=="ok" and not resume and not injected and mode!="normal":
                injected=True
                if mode=="lost":return dict(outcome="unknown",observed="lost acknowledgement injected AFTER host commit")
                if mode=="bad-output":return dict(outcome="ok",observed='{"receipt":123}')
            return response
        for k in self.by_key:h.register(**binding_dict(k),handler=handle)
        rt=Runtime(BIN)
        return rt.resume(root/"run.journal",h) if resume else rt.start(load(root/"workflow.json"),root/"run.journal",h)
