"""One approved job over the governance gateway: bounded steps, one verdict.

Blood decides twice for each step. `job` says whether the job may continue,
then the unchanged `gate` admits that exact operation. This file records steps
in the gateway's evidence chain and observes the project itself. The caller's
own words are stored as claims and never reach either decision.
"""
from __future__ import annotations
import argparse,contextlib,fcntl,json,os,pathlib,sys,uuid
HERE=pathlib.Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"governance")]
from gateway import Gateway,GateError,OminusError,KEY,digest,strict_json,verify_evidence
from project_host import BINDINGS,EFFECTS,PACK,SERVICE,SPARE
from tree import TreeError,changes,snapshot,tree_digest
FIELDS={"schema","job","principal","max_steps","reads","writes","expect_tests","check_seconds"}
UNREADABLE={"(project could not be read)":"unreadable"}
MESSAGES={
 "checks_passed":"The approved tests pass, so O minus has finished this job.",
 "outside_approval":"That step is outside the owner's approval, so O minus has stopped this job.",
 "step_limit":"The approved number of actions is used up, so O minus has stopped this job.",
 "outcome_unknown":"O minus cannot tell whether an action took effect, so it has stopped this job.",
 "unapproved_change":"The project changed outside the approved step, so O minus has stopped this job.",
 "agent_left":"The job was closed before the approved tests passed.",
}
def shape(**fields):
    return dict(fields=[dict(name=k,kind="string" if v else "boolean" if k in ("passed","timed_out","reported") else "u64",required=True,max_bytes=v) for k,v in fields.items()])
def policy_for(job,project,hostdata,instance,extra):
    agent=job["principal"];effects=list(EFFECTS.values())
    shapes=dict(read=(shape(path=128),shape(content=4096,sha256=64)),write=(shape(path=128,content=4096),shape(sha256=64)),
        check=(shape(),shape(passed=0,ran=0,failed=0,expected=0,timed_out=0,reported=0,tested=64,output=4096)))
    argv=[sys.executable,"-B",str(HERE/"project_host.py"),"--project",str(project),"--data",str(hostdata),"--expect-tests",str(job["expect_tests"]),"--check-seconds",str(job["check_seconds"]),*extra]
    routes=[dict(binding=dict(zip(("provider","revision","service","verb","effect","contract_id"),b)),argv=argv,instance=instance) for b in BINDINGS.values()]
    # The tests may outlast the ordinary three-second host deadline.
    for r in routes:
        if r["binding"]["verb"]=="check":r["seconds"]=job["check_seconds"]+SPARE+3
    return dict(schema=1,revision="1",
        profile=dict(schema=1,grants=effects,plugins=[dict(id="project-host",revision="1",provides=[SERVICE],dependencies=[],effects=effects,ceiling=effects),dict(id=agent,revision="1",provides=[],dependencies=[SERVICE],effects=[],ceiling=effects)]),
        contracts=dict(schema=1,id=PACK,methods=[dict(service=SERVICE,verb=v,effect=EFFECTS[v],input=i,output=o) for v,(i,o) in shapes.items()]),
        # "approval" keeps the plain gateway shut: only an open job turns the
        # owner's one approval into exact, single-operation approvals.
        rules=[dict(principal=agent,service=SERVICE,verb=v,effect=e,mode="approval") for v,e in EFFECTS.items()],routes=routes)

class JobGateway(Gateway):
    @classmethod
    def open(cls,root,project,job,binary=None,check_user=None,test_crash=None):
        """Owner approval of one exact job. Creates a fresh private gateway."""
        if not isinstance(job,dict) or set(job)!=FIELDS or job["schema"]!=1:raise GateError("invalid job file")
        if not isinstance(job["principal"],str) or not KEY.fullmatch(job["principal"]) or job["principal"]=="project-host":raise GateError("invalid job principal")
        if type(job["expect_tests"]) is not int or not 1<=job["expect_tests"]<=1000 or type(job["check_seconds"]) is not int or not 1<=job["check_seconds"]<=100:raise GateError("bounded tests and seconds required")
        project=pathlib.Path(project).resolve(strict=True);root=pathlib.Path(root).absolute()
        s=project.stat()
        if s.st_uid!=os.getuid() or s.st_mode&0o022:raise GateError("project folder must belong to the owner and be writable by no one else")
        if root.resolve()==project or project in root.resolve().parents or root.resolve() in project.parents:raise GateError("gateway and project must be separate folders")
        base=snapshot(project)
        if "not-a-plain-file" in base.values():raise GateError("project may hold plain files only")
        root.mkdir(mode=0o700);host=root/"host";host.mkdir(mode=0o700);(host/"receipts").mkdir(mode=0o700)
        instance=uuid.uuid4().hex;(host/"instance-id").write_text(instance)
        extra=[*(["--check-user",check_user] if check_user else []),*(["--test-crash",test_crash] if test_crash else [])]
        (root/"policy.json").write_text(json.dumps(policy_for(job,project,host,instance,extra),indent=2))
        g=cls(root,binary)
        approved=dict(id=uuid.uuid4().hex,job=job,project=str(project),base=base,tree=tree_digest(base),policy_digest=digest(g._policy()),tests_run_as=check_user or "the gateway's own account")
        if g._verdict(approved,[])["status"]!="open":raise GateError("job scope refused")
        g._record(approved["id"],"job_open",approved)
        return g
    def _record(self,op,kind,body):
        with self._locked() as db,self._tx(db):self._event(db,op,kind,body)
    def _verdict(self,approved,steps,next=None,left=False):
        j=approved["job"]
        v=self.runtime._call(["job"],dict(schema=1,scope=dict(job=j["job"],max_steps=j["max_steps"],reads=j["reads"],writes=j["writes"]),
            steps=[{k:s[k] for k in ("number","verb","path","outcome","changed","tree","tested","passed")} for s in steps],next=next,left=left))
        if set(v)!={"status","reason","step","last_good","admitted"} or v["status"] not in ("open","finished","stopped"):raise GateError("invalid native job verdict")
        return v
    def _load(self):
        rows=self.evidence()
        if not verify_evidence(rows):raise GateError("evidence chain broken")
        s=dict(approved=None,steps=[],started=None,left=False,ended=None,refused=0)
        for e in (strict_json(r["body"]) for r in rows):
            k,d=e["kind"],e["data"]
            if k=="job_open":
                if s["approved"]:raise GateError("one job per gateway")
                s["approved"]=d
            elif k=="job_step":s["started"]=d
            elif k=="job_result":s["steps"].append(d);s["started"]=None
            elif k=="job_left":s["left"]=True
            elif k=="job_end":s["ended"]=d
            elif k=="job_refused":s["refused"]+=1
        if not s["approved"]:raise GateError("no approved job")
        if digest(self._policy())!=s["approved"]["policy_digest"]:raise GateError("policy changed since the job was approved")
        return s
    @contextlib.contextmanager
    def _job(self):
        # One step at a time, across processes. A step that started but has no
        # result can therefore only mean that the process running it died.
        with open(self.root/"job.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);s=self._load()
            if s["started"]:self._settle(s,s["started"],"unknown",None,{"note":"the gateway stopped during this action"})
            yield s
    def _observe(self,s):
        try:now=snapshot(s["approved"]["project"])
        except (TreeError,OSError):now=UNREADABLE
        before=s["steps"][-1]["files"] if s["steps"] else s["approved"]["base"]
        return now,changes(before,now)
    def _settle(self,s,start,outcome,operation,seen):
        files,changed=self._observe(s)
        step=dict(number=start["number"],verb=start["verb"],path=start["path"],outcome=outcome,changed=changed,tree=tree_digest(files),files=files,
            tested=seen.get("tested","") if outcome=="ok" else "",passed=outcome=="ok" and seen.get("passed") is True,operation=operation,
            seen={k:v for k,v in seen.items() if k!="content"})
        op=s["approved"]["id"];self._record(op,"job_result",step);s["steps"].append(step);s["started"]=None
        v=self._verdict(s["approved"],s["steps"],left=s["left"])
        if v["status"]!="open":self._record(op,"job_end",v);s["ended"]=v
        return v
    def _effect(self,s,number,verb,args):
        """Propose, approve within the open job, execute. Returns what was seen."""
        me=s["approved"]["job"]["principal"]
        try:row=self.propose(me,f"{s['approved']['id']}-{number}",SERVICE,verb,args)
        except (GateError,UnicodeError) as e:return "refused",None,{"note":str(e)}
        op=row["id"]
        if row["state"]!="approval_required":return "refused",op,{"note":row["decision"]["reason"]}
        r=self.review(op);self.approve(op,r["request_digest"],r["policy_digest"])
        row=self.execute(me,op)
        if row["state"]=="committed":return "ok",op,strict_json(row["receipt"]["observed"])
        if row["state"]=="failed_unchanged":return "refused",op,{"note":row["receipt"]["observed"]}
        return "unknown" if row["state"]=="uncertain" else "refused",op,{"note":row["state"]}
    def act(self,principal,verb,path="",content=None,summary=None):
        with self._job() as s:
            a=s["approved"];op=a["id"]
            if principal!=a["job"]["principal"]:raise GateError("no approved job for this caller")
            path=path.encode("utf-8","backslashreplace").decode()
            if path.startswith("./"):path=path[2:]
            path=path[:256];ask=dict(verb=verb,path=path)
            v=s["ended"] or self._verdict(a,s["steps"],left=s["left"])
            if v["status"]!="open":
                self._record(op,"job_refused",dict(ask,summary=summary))
                return self._answer(s,v,None)
            v=self._verdict(a,s["steps"],next=ask)
            start=dict(ask,number=len(s["steps"])+1,claim=summary)
            self._record(op,"job_step",dict(start,verdict=v));s["started"]=start
            if not v["admitted"]:outcome,operation,seen="stopped",None,{"note":"never admitted"}
            elif verb=="claim":outcome,operation,seen="ok",None,{"claim":summary}
            else:
                args={} if verb=="check" else {"path":path} if verb=="read" else {"path":path,"content":content}
                outcome,operation,seen=self._effect(s,start["number"],verb,args)
            v=self._settle(s,start,outcome,operation,seen)
            return self._answer(s,v,dict(outcome=outcome,**seen) if outcome!="stopped" else None)
    def _answer(self,s,v,result):
        out=dict(job=v["status"],actions_used=len(s["steps"]),actions_left=s["approved"]["job"]["max_steps"]-len(s["steps"]) if v["status"]=="open" else 0)
        if v["status"]=="open":
            if result and "claim" in result:out["message"]="Not finished: O minus has not seen the approved tests pass."
        else:out.update(reason=v["reason"],message=MESSAGES.get(v["reason"],"O minus has stopped this job.")+" No further action will be accepted.")
        if result:out["result"]={k:x for k,x in result.items() if k not in ("claim","tested")}
        return out
    def leave(self):
        """Owner closes a job whose caller has gone. Never turns it into a finish."""
        with self._job() as s:
            if not s["ended"]:
                op=s["approved"]["id"];self._record(op,"job_left",{});v=self._verdict(s["approved"],s["steps"],left=True)
                self._record(op,"job_end",v)
        return self.report()
    def report(self):
        """Recompute the verdict from the record and look at the project again."""
        with self._job() as s:
            a=s["approved"];v=self._verdict(a,s["steps"],left=s["left"]);now,since=self._observe(s)
            rows=self.evidence()
            if s["ended"] and s["ended"]!=v:raise GateError("recorded verdict does not replay")
            good=v["last_good"];last=s["steps"][good-1] if good else None
            checks=[x for x in s["steps"] if x["verb"]=="check" and x["outcome"]=="ok"]
            return dict(format="ominus.job.v1",job=a["job"],project_tree_before=a["tree"],tests_run_as=a["tests_run_as"],verdict=v,
                steps=[{k:x for k,x in t.items() if k!="files"} for t in s["steps"]],
                proven=dict(files_changed=changes(a["base"],now),project_tree_now=tree_digest(now),unchanged_since_last_step=not since,
                    last_test_run=dict(step=checks[-1]["number"],**{k:checks[-1]["seen"][k] for k in ("passed","ran","failed","expected","timed_out")}) if checks else None),
                claimed=[dict(step=x["number"],said=x["seen"]["claim"],tests_had_passed=False) for x in s["steps"] if x["verb"]=="claim"],
                last_good=dict(step=good,tree=last["tree"] if last else a["tree"]),
                refused_after_end=s["refused"],evidence=dict(events=len(rows),head=rows[-1]["hash"]))
def main():
    p=argparse.ArgumentParser(description="Owner side only; do not expose to an agent.");sub=p.add_subparsers(dest="cmd",required=True)
    o=sub.add_parser("open");o.add_argument("--project",required=True);o.add_argument("--job",type=pathlib.Path,required=True);o.add_argument("--check-user")
    for c in (o,sub.add_parser("report"),sub.add_parser("leave"),sub.add_parser("evidence")):c.add_argument("--data",required=True)
    a=p.parse_args()
    if a.cmd=="open":result=JobGateway.open(a.data,a.project,strict_json(a.job.read_bytes()),check_user=a.check_user).report()
    elif a.cmd=="evidence":
        rows=JobGateway(a.data).evidence();result=dict(format="ominus-evidence-v1",chain_valid=verify_evidence(rows),head=rows[-1]["hash"],events=rows)
    else:result=getattr(JobGateway(a.data),a.cmd)()
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
