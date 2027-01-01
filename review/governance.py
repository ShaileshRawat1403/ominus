"""Owner-side review preflight. No project execution or Git write capability.

The trusted local owner configures the repository, refs, analyzer and policy.
A client-provided report (even a rehashed one) is never a check authority:
the gateway recaptures Git and re-runs native readiness and the Blood gate.
The output is a point-in-time evidence receipt, NOT a merge token.
"""
from __future__ import annotations
import argparse,contextlib,json,os,pathlib,re,sqlite3,stat,subprocess,time,sys
from collections import Counter
from snapshot import ROOT,ReviewError,canon,digest,hashbytes,git,identity,capture,verify_report,native_plan

CHECKS=("capture","diff-check","syntax","tests")
MANDATORY=CHECKS[:3]
REF=re.compile(r"refs/heads/[A-Za-z0-9._/-]+")
HEX=re.compile(r"[0-9a-f]{64}")
LIMIT=24*1024*1024

def read_json(path):
    with open(path,"rb") as f:
        raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ReviewError("review input exceeds bound")
    return json.loads(raw)

def policy(repo,mode,base,head,principal,required,epoch=1):
    repo=pathlib.Path(repo).resolve(strict=True)
    if mode not in ("committed","staged") or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",principal):
        raise ReviewError("invalid configured scope or principal")
    if mode=="staged":
        if (base,head)!=("HEAD","HEAD"):raise ReviewError("staged scope requires HEAD")
    elif not (isinstance(base,str) and REF.fullmatch(base) and (REF.fullmatch(head) or head=="HEAD")):
        raise ReviewError("committed governance requires live refs/heads/* (or HEAD for head); no pinned SHAs")
    if not isinstance(required,list) or len(set(required))!=len(required) or not set(MANDATORY)<=set(required)<=set(CHECKS):
        raise ReviewError("mandatory capture, diff-check and syntax checks cannot be removed")
    branch=git(repo,["symbolic-ref","-q","HEAD"],allowed=(0,1),limit=512).stdout.decode().strip()
    if (head=="HEAD") and not branch:raise ReviewError("HEAD must be attached to a branch")
    if pathlib.Path(git(repo,["rev-parse","--show-toplevel"],limit=4096).stdout.decode().strip()).resolve()!=repo:
        raise ReviewError("provide repository root")
    identity(repo,mode,base,head)
    s=repo.stat()
    return dict(format="ominus.review-policy.v1",repo=str(repo),repo_device=s.st_dev,repo_inode=s.st_ino,
        mode=mode,base_ref=base,head_ref=head,head_branch=branch if head=="HEAD" else None,
        principal=principal,required=sorted(required),epoch=epoch,analyzer="builtin-static-v1")

def native_gate(p,request,approval,now,binary):
    # Reuse the *existing* Blood capability, contract and approval kernel.
    service="review@1";effect="review.attest";principal=p["principal"]
    if principal=="review-provider":raise ReviewError("principal conflicts with provider")
    plugins=[dict(id="review-provider",revision="1",provides=[service],dependencies=[],effects=[effect],ceiling=[effect]),
             dict(id=principal,revision="1",provides=[],dependencies=[service],effects=[],ceiling=[effect])]
    field=dict(name="value",kind="string",required=True,max_bytes=64)
    contract=dict(schema=1,id="review-receipt@1",methods=[dict(service=service,verb="attest",effect=effect,input=dict(fields=[field]),output=dict(fields=[dict(field,name="receipt")]))])
    task=dict(id="attest",caller=principal,service=service,verb="attest",effect=effect,payload=canon(dict(value=request)),after=[])
    g=dict(schema=1,principal=principal,request_digest=request,policy_digest=digest(p),now=now,
           workflow=dict(schema=1,run_id="review-preflight",profile=dict(schema=1,grants=[effect],plugins=plugins),tasks=[task],contracts=contract),
           rules=[dict(principal=principal,service=service,verb="attest",effect=effect,mode="approval")],approval=approval)
    r=subprocess.run([str(binary),"gate"],input=canon(g),capture_output=True,text=True,timeout=25)
    if r.returncode:raise ReviewError("native approval gate unavailable")
    d=json.loads(r.stdout)
    if d.get("status") not in ("denied","approval_required","admitted"):raise ReviewError("invalid native approval response")
    return dict(status=d["status"],reason=d["reason"])

def _check_repo(p):
    repo=pathlib.Path(p["repo"])
    s=repo.stat()
    if (s.st_dev,s.st_ino)!=(p["repo_device"],p["repo_inode"]):
        raise ReviewError("configured repository identity changed")
    if p["head_branch"] is not None:
        branch=git(repo,["symbolic-ref","-q","HEAD"],allowed=(0,1),limit=512).stdout.decode().strip()
        if branch!=p["head_branch"]:raise ReviewError("configured HEAD branch changed")
    return repo

def _file_keys(r):
    return {f["path"]:(f["old_oid"],f["new_oid"],f["old_mode"],f["new_mode"],f["analysis"]) for f in r["files"]}

def compare(previous,current):
    """Only carry findings across when the exact path, old/new blobs,
    analysis and finding match uniquely. No absent finding is called resolved.
    Both inputs must be independently trusted or labelled historical display.
    """
    if not verify_report(previous) or not verify_report(current):raise ReviewError("invalid comparison report")
    a,b=_file_keys(previous),_file_keys(current)
    stable=set(k for k in a.keys() & b.keys() if a[k]==b[k])
    comparable=(previous["snapshot"]["base"]==current["snapshot"]["base"] and
                previous["snapshot"]["mode"]==current["snapshot"]["mode"] and
                current["rea_evidence"] is None and previous["rea_evidence"] is None)
    old=Counter(canon(f) for f in previous["findings"]);new=Counter(canon(f) for f in current["findings"])
    carried=[];observed=[];unmatched=[]
    for f in current["findings"]:
        k=canon(f)
        (carried if comparable and f["path"] in stable and old[k]==new[k]==1 else observed).append(f)
    for f in previous["findings"]:
        k=canon(f)
        if not(comparable and f["path"] in stable and old[k]==new[k]==1):unmatched.append(f)
    return dict(exact_unchanged_paths=sorted(stable),changed_or_new_paths=sorted(set(b)-stable),
                no_longer_in_diff=sorted(set(a)-set(b)),carried=carried,observed=observed,unmatched_prior=unmatched,
                limitation="Unmatched historical observations are not resolved findings. No carry across changed blobs, changed baseline or optional analyzer evidence.")

class Store:
    def __init__(self,root,binary=ROOT/"bin/ominus"):
        self.root=pathlib.Path(root).absolute();self.binary=pathlib.Path(binary).resolve()
        s=self.root.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
            raise ReviewError("private owner state directory required (0700)")
        self.path=self.root/"review.sqlite"
        f=self.path.lstat()
        if not stat.S_ISREG(f.st_mode) or f.st_uid!=os.getuid() or f.st_mode&0o077:
            raise ReviewError("private owner state database required (0600)")
    @classmethod
    def initialize(cls,root,p,binary=ROOT/"bin/ominus"):
        root=pathlib.Path(root).absolute()
        if pathlib.Path(p["repo"]) in root.parents or root==pathlib.Path(p["repo"]):
            raise ReviewError("owner state must be outside reviewed repository")
        root.mkdir(mode=0o700)
        dbpath=root/"review.sqlite";fd=os.open(dbpath,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with sqlite3.connect(dbpath) as db:
            db.executescript("CREATE TABLE policy(body TEXT NOT NULL); CREATE TABLE approvals(request TEXT PRIMARY KEY,body TEXT NOT NULL,revoked INTEGER NOT NULL,report TEXT NOT NULL,epoch INTEGER NOT NULL); CREATE TABLE events(seq INTEGER PRIMARY KEY,body TEXT NOT NULL);")
            db.execute("INSERT INTO policy VALUES(?)",(canon(p),))
            db.execute("INSERT INTO events(body) VALUES(?)",(canon(dict(event="initialize",policy_digest=digest(p))),))
        return cls(root,binary)
    @contextlib.contextmanager
    def locked(self):
        db=sqlite3.connect(self.path,timeout=30)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback();raise
        finally:db.close()
    def _policy(self,db):return json.loads(db.execute("SELECT body FROM policy").fetchone()[0])
    def _event(self,db,event,**data):
        db.execute("INSERT INTO events(body) VALUES(?)",(canon(dict(event=event,at=int(time.time()),**data)),))
    def revise(self,required):
        with self.locked() as db:
            p=self._policy(db)
            q=policy(p["repo"],p["mode"],p["base_ref"],p["head_ref"],p["principal"],required,p["epoch"]+1)
            if q["head_branch"]!=p["head_branch"] or (q["repo_device"],q["repo_inode"])!=(p["repo_device"],p["repo_inode"]):
                raise ReviewError("cannot revise repository or branch identity")
            db.execute("UPDATE policy SET body=?",(canon(q),))
            db.execute("UPDATE approvals SET revoked=1 WHERE revoked=0")
            self._event(db,"policy_revised",policy_digest=digest(q),epoch=q["epoch"])
            return q
    def revoke(self,request):
        if not HEX.fullmatch(request):raise ReviewError("exact request digest required")
        with self.locked() as db:
            cur=db.execute("UPDATE approvals SET revoked=1 WHERE request=?",(request,))
            if not cur.rowcount:raise ReviewError("approval does not exist")
            self._event(db,"revoked",request_digest=request)
    def _refresh(self,p):
        repo=_check_repo(p)
        return capture(repo,p["mode"],p["base_ref"],p["head_ref"],self.binary)
    def assess(self,report,approval_digests=None,ttl=300):
        """Optional explicit owner approval; this never dispatches an effect."""
        if not verify_report(report):raise ReviewError("review report digest mismatch")
        if approval_digests is not None and (type(ttl) is not int or not 1<=ttl<=3600):
            raise ReviewError("TTL must be 1–3600 seconds")
        with self.locked() as db:
            p=self._policy(db);pd=digest(p);current=self._refresh(p);now=int(time.time())
            observed=current["report_digest"]==report["report_digest"]
            # Required check statuses are reconstructed from the host's capture,
            # including unknown tests, never taken from the caller's report.
            plan=dict(current["native_input"],required=p["required"])
            readiness=native_plan(plan,self.binary)
            bound=dict(snapshot_id=current["snapshot_id"],report_digest=current["report_digest"],
                       checks=current["checks"],principal=p["principal"],scope=dict(mode=p["mode"],base_ref=p["base_ref"],head_ref=p["head_ref"],head_branch=p["head_branch"]),
                       policy_digest=pd,engine_sha256=hashbytes(self.binary.read_bytes()),
                       analyzer=dict(snapshot_sha256=hashbytes((ROOT/"review/snapshot.py").read_bytes()),governance_sha256=hashbytes(pathlib.Path(__file__).read_bytes()),python=sys.version.split()[0],git=git(p["repo"],["--version"],limit=512).stdout.decode().strip()))
            request=digest(bound)
            # An observed change invalidates earlier approvals even if a Git
            # branch later returns to its old SHA. We cannot detect intervening
            # changes that were never observed; this is not a watch service.
            invalidated=db.execute("UPDATE approvals SET revoked=1 WHERE request<>? AND revoked=0",(request,)).rowcount
            if invalidated:self._event(db,"prior_approvals_invalidated",observed_request=request,count=invalidated)
            row=db.execute("SELECT body,revoked FROM approvals WHERE request=?",(request,)).fetchone()
            a=json.loads(row[0]) if row and not row[1] else None
            decision=native_gate(p,request,a,now,self.binary)
            state="stale_review" if not observed else "checks_blocked" if readiness["readiness"]=="blocked" else "coverage_incomplete" if readiness["readiness"]!="ready_for_review" else "approved_at_observation" if decision["status"]=="admitted" else "approval_required" if decision["status"]=="approval_required" else "denied"
            if approval_digests is not None:
                if state!="approval_required" or tuple(approval_digests)!=(request,pd):
                    raise ReviewError("review, required checks or policy changed; exact current owner approval required")
                # Revoked approval cannot be resurrected for this exact request.
                if row and row[1]:raise ReviewError("approval was revoked; a new policy epoch or revision is required")
                now=int(time.time())
                a=dict(principal=p["principal"],request_digest=request,policy_digest=pd,expires=now+ttl)
                decision=native_gate(p,request,a,now,self.binary)
                if decision["status"]!="admitted":raise ReviewError("native gate refused approval")
                state="approved_at_observation"
                db.execute("INSERT OR REPLACE INTO approvals VALUES(?,?,0,?,?)",(request,canon(a),current["report_digest"],p["epoch"]))
                self._event(db,"approved",request_digest=request,policy_digest=pd,expires=a["expires"])
            # Re-observe the selected refs/index after the decisions. No effect
            # follows this check; an external caller MUST revalidate, not cache.
            end,_,_=identity(_check_repo(p),p["mode"],p["base_ref"],p["head_ref"])
            if digest(end)!=current["snapshot_id"]:raise ReviewError("Git changed during preflight")
            if a and a["expires"]<=int(time.time()) and state=="approved_at_observation":
                raise ReviewError("approval expired during preflight")
            history=db.execute("SELECT body,revoked,epoch FROM approvals WHERE report=? ORDER BY epoch DESC,rowid DESC LIMIT 1",(report["report_digest"],)).fetchone()
            historic=dict(approval=json.loads(history[0]),revoked=bool(history[1]),policy_epoch=history[2]) if history else None
            result=dict(format="ominus.review-governance.v1",authority="point_in_time_review_evidence_only",
                state=state,observed_at=int(time.time()),reviewed_snapshot=report["snapshot_id"],reviewed_report=report["report_digest"],
                current_snapshot=current["snapshot_id"],current_report=current["report_digest"],
                reviewed_head=report["snapshot"]["head"],current_head=current["snapshot"]["head"],
                request_digest=request,policy_digest=pd,policy_epoch=p["epoch"],principal=p["principal"],
                scope=bound["scope"],engine_sha256=bound["engine_sha256"],analyzer=bound["analyzer"],required=p["required"],checks=current["checks"],native_readiness=readiness["readiness"],native_gate=decision,
                approval=a,revoked=bool(row and row[1]),historical_approval=historic,comparison=compare(report,current),
                limitations=["Owner-local state, not signed or independently authenticated. Same-UID owner and installed engine are trusted.",
                             "Only built-in reproducible static analyzer is accepted here; no tests run, and optional REA/layout reports are inspection only.",
                             "Observed drift permanently invalidates earlier approvals; intervening unobserved changes are not detected.",
                             "A positive observation is not Git merge, release or execution authority. Recheck current refs, policy and approval before any mediated action."])
            result["receipt_digest"]=digest(result)
            self._event(db,"observed",state=state,request_digest=request,receipt_digest=result["receipt_digest"])
            return result,current

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--state",required=True);parser.add_argument("--binary",default=str(ROOT/"bin/ominus"))
    sub=parser.add_subparsers(dest="cmd",required=True)
    init=sub.add_parser("init");init.add_argument("--repo",required=True);init.add_argument("--base");init.add_argument("--head",default="HEAD");init.add_argument("--staged",action="store_true");init.add_argument("--principal",default="reviewer");init.add_argument("--require-tests",action="store_true")
    for name in ("capture","inspect","approve"):
        c=sub.add_parser(name)
        if name!="capture":c.add_argument("report")
        if name=="approve":c.add_argument("--request",required=True);c.add_argument("--policy",required=True);c.add_argument("--ttl",type=int,default=300)
        c.add_argument("--out",required=True)
    rv=sub.add_parser("revoke");rv.add_argument("request")
    rev=sub.add_parser("revise");rev.add_argument("--require-tests",action="store_true")
    a=parser.parse_args()
    try:
        if a.cmd=="init":
            if a.staged and (a.base or a.head!="HEAD"):raise ReviewError("staged requires HEAD")
            p=policy(a.repo,"staged" if a.staged else "committed","HEAD" if a.staged else a.base,a.head,a.principal,list(CHECKS if a.require_tests else MANDATORY))
            Store.initialize(a.state,p,a.binary);print(digest(p));return 0
        s=Store(a.state,a.binary)
        if a.cmd=="revoke":s.revoke(a.request);return 0
        if a.cmd=="revise":print(digest(s.revise(list(CHECKS if a.require_tests else MANDATORY))));return 0
        # Refuse existing output before owner state changes.
        if pathlib.Path(a.out).exists():raise ReviewError("choose a new output file")
        if a.cmd=="capture":
            with s.locked() as db:r=s._refresh(s._policy(db))
        else:r,_=s.assess(read_json(a.report), (a.request,a.policy) if a.cmd=="approve" else None,getattr(a,"ttl",300))
        with open(a.out,"x",encoding="utf-8") as f:json.dump(r,f,indent=2,ensure_ascii=True)
        print(r.get("state",r.get("snapshot_id")));return 0
    except (ReviewError,ValueError,OSError,TypeError,KeyError,sqlite3.Error,subprocess.SubprocessError) as e:
        print("Review preflight refused: "+str(e),file=__import__("sys").stderr);return 1
if __name__=="__main__":raise SystemExit(main())
