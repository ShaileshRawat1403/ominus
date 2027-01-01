"""OMINUS reference SDK. Pure stdlib, no mandatory service or model.
Effects are routed through an explicit host registry; handlers remain trusted
application code. The native runtime owns decisions and durable progression.
"""
from __future__ import annotations
import copy,json,pathlib,subprocess,tempfile
from collections.abc import Callable

class OminusError(RuntimeError):
    pass

def workflow_from_pack(pack, run_id):
    """Convert a portable Studio pack to native planner input, never execute it.

    Call Runtime.plan before dispatch. Pack data cannot register host handlers
    or carry journal authority; run IDs are always chosen by the application.
    """
    if not isinstance(pack,dict) or pack.get("format") not in ("ominus-workflow-pack-v1","ominus-workflow-pack-v2") or set(pack)!={"format","name","profile_name","profile","tasks","contracts"}:
        raise OminusError("unsupported workflow pack")
    if not isinstance(run_id,str) or not run_id:raise OminusError("explicit run ID required")
    return copy.deepcopy(dict(schema=2 if pack["format"].endswith("v2") else 1,run_id=run_id,profile=pack["profile"],tasks=pack["tasks"],contracts=pack["contracts"]))

def _key(r):
    return tuple(r.get(k) for k in ("provider","revision","service","verb","effect","contract_id"))

class HostRegistry:
    def __init__(self):
        self._handlers: dict[tuple,Callable] = {}
    def register(self, *, provider, revision, service, verb, effect, contract_id=None, handler):
        key=(provider,revision,service,verb,effect,contract_id)
        if key in self._handlers:raise OminusError("duplicate host method registration")
        if not callable(handler):raise TypeError("handler must be callable")
        self._handlers[key]=handler
    def perform(self,request):
        handler=self._handlers.get(_key(request))
        if handler is None:
            return {"outcome":"failed_unchanged","observed":"no exact registered host method"}
        try:
            result=handler(request.copy())
            if (not isinstance(result,dict) or result.get("outcome") not in ("ok","failed_unchanged","unknown")
                or not isinstance(result.get("observed"),str)):
                return {"outcome":"unknown","observed":"host handler returned malformed settlement"}
            return {"outcome":result["outcome"],"observed":result["observed"]}
        except Exception:
            # A handler can throw AFTER doing work. It is never safe to call it
            # again just because the wrapper caught an exception.
            return {"outcome":"unknown","observed":"host handler raised; effect outcome unknown"}

class Runtime:
    def __init__(self,binary):
        self.binary=str(pathlib.Path(binary).resolve())
    def _call(self,args,body=None):
        p=subprocess.run([self.binary,*map(str,args)],input=None if body is None else json.dumps(body),capture_output=True,text=True,timeout=20)
        try: result=json.loads(p.stdout)
        except (ValueError,TypeError) as e: raise OminusError("native runtime did not return a protocol response") from e
        return result
    def compose(self,manifest):
        return self._call(["request"],dict(version=1,id="python-sdk",op="compose",target=manifest,previous=None))["plan"]
    def reconcile(self,old,target):
        return self._call(["request"],dict(version=1,id="python-sdk",op="reconcile",target=target,previous=old))["change"]
    def _files(self,operation,*objects):
        with tempfile.TemporaryDirectory(prefix="ominus-sdk-") as d:
            paths=[]
            for i,obj in enumerate(objects):
                p=pathlib.Path(d)/f"{i}.json";p.write_text(json.dumps(obj));paths.append(p)
            return self._call([operation,*paths])
    def plan(self,workflow):
        return self._files("work-plan",workflow)
    def contract_diff(self,old,target):
        return self._files("contract-diff",old,target)
    def inspect(self,journal):
        return self._call(["work-inspect",journal])
    def resolve(self,journal,settlement):
        with tempfile.TemporaryDirectory(prefix="ominus-sdk-") as d:
            p=pathlib.Path(d)/"attestation.json";p.write_text(json.dumps(settlement))
            return self._call(["work-resolve",journal,p])
    def _drive(self,args,host,on_frame=None):
        if not isinstance(host,HostRegistry):raise TypeError("explicit HostRegistry required")
        proc=subprocess.Popen([self.binary,*map(str,args)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
        terminal=None
        try:
            for line in proc.stdout:
                frame=json.loads(line)
                if on_frame is not None:on_frame(frame)
                if frame.get("kind")=="terminal":
                    terminal=frame["report"];break
                if frame.get("kind")!="effect":
                    raise OminusError("native preflight rejected workflow or invalid host frame")
                req=frame["request"]
                result=host.perform(req)
                response=dict(run_id=req["run_id"],ticket=req["ticket"],**result)
                proc.stdin.write(json.dumps(response)+"\n");proc.stdin.flush()
            if terminal is None:raise OminusError("no terminal response; inspect journal before resuming")
            rc=proc.wait(timeout=5)
            if (rc==0)!=(terminal["status"]=="committed"):raise OminusError("inconsistent terminal status")
            return terminal
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            if proc.stdin:proc.stdin.close()
            if proc.stdout:proc.stdout.close()
    def start(self,workflow,journal,host,on_frame=None):
        with tempfile.TemporaryDirectory(prefix="ominus-sdk-") as d:
            path=pathlib.Path(d)/"workflow.json";path.write_text(json.dumps(workflow))
            return self._drive(["work-start",path,journal],host,on_frame)
    def resume(self,journal,host,on_frame=None):
        return self._drive(["work-resume",journal],host,on_frame)
