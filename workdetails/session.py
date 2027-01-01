"""Owner-local session collection: correlate two separately observed sources.

No agent transcripts, filesystem crawling, Git modifications or external effects.
A session uses one explicitly configured gateway and one Git repository.
Checkpoints associate observations, NOT causal attribution of commits to agents.
"""
from __future__ import annotations
import argparse,contextlib,fcntl,os,pathlib,re,stat,subprocess,sys,tempfile,time,uuid
from collections import defaultdict
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/"review"),str(ROOT/"sdk/governance")]
from snapshot import capture,canon,digest,git,identity,revision,verify_report,hashbytes,ReviewError,native_plan
from gateway import Gateway,verify_evidence,strict_json
from ominus import OminusError,Runtime
ZERO="0"*64
MAX_ROWS=512
MAX_STATE=20*1024*1024
MAX_CHECKPOINTS=24

def read(path):
    with open(path,"rb") as f:b=f.read(MAX_STATE+1)
    if len(b)>MAX_STATE:raise ReviewError("session size bound exceeded")
    return strict_json(b)

def file_identity(p):
    p=pathlib.Path(p).resolve(strict=True);s=p.stat()
    return dict(path=str(p),device=s.st_dev,inode=s.st_ino)

def check_directory(ref):
    p=pathlib.Path(ref["path"])
    if file_identity(p)!=ref:raise ReviewError("configured source directory replaced")
    return p

def head(rows):return rows[-1]["hash"] if rows else ZERO

def branch(repo):
    value=git(repo,["symbolic-ref","-q","HEAD"],allowed=(0,1),limit=512).stdout.decode().strip()
    if not value.startswith("refs/heads/"):raise ReviewError("session requires an attached Git branch")
    return value

def source_refs(repo):
    raw=git(repo,["for-each-ref","--count=65","--format=%(refname)%00%(objectname)","refs/heads"],limit=64*1024).stdout
    refs=[]
    for line in raw.splitlines()[:64]:
        n,oid=line.decode().split("\0");refs.append(dict(ref=n,oid=oid))
    return dict(refs=refs,truncated=len(raw.splitlines())>64)

def scope_digest(s):
    return digest({k:s[k] for k in ("id","title","repo","gateway","branch","baseline","created_at","engine_sha256")})

def commit_history(repo,base,target,previous):
    # Bounded immutable history, no commit author or email collection.
    raw=git(repo,["log","--max-count=33","--topo-order","--format=%H%x00%P%x00%ct%x00%s",base+".."+target],limit=64*1024).stdout
    rows=[]
    for line in raw.splitlines()[:32]:
        oid,parents,stamp,subject=line.decode("utf-8","replace").split("\0",3)
        rows.append(dict(oid=oid,parents=parents.split(),committed_at=int(stamp),subject=subject[:300]))
    base_ancestor=git(repo,["merge-base","--is-ancestor",base,target],allowed=(0,1),limit=512).returncode==0
    last_ancestor=git(repo,["merge-base","--is-ancestor",previous,target],allowed=(0,1),limit=512).returncode==0
    return dict(commits=rows,truncated=len(raw.splitlines())>32,base_is_ancestor=base_ancestor,previous_is_ancestor=last_ancestor)

def checkpoint_hash(cp):
    return digest({k:v for k,v in cp.items() if k!="checkpoint_hash"})

def verify_session(s,expected_head=None):
    if s.get("format")!="ominus.work-session.v1" or s.get("digest")!=digest({k:v for k,v in s.items() if k!="digest"}):raise ReviewError("session digest mismatch")
    rows=s["gateway_events"]
    if len(rows)>MAX_ROWS or not verify_evidence(rows,s["gateway_head"]):raise ReviewError("gateway chain mismatch")
    cps=s["checkpoints"];prior=ZERO;seq=-1
    if not 1<=len(cps)<=MAX_CHECKPOINTS:raise ReviewError("checkpoint count invalid")
    for i,cp in enumerate(cps):
        n=cp["gateway_seq"]
        if cp["number"]!=i+1 or cp["scope_digest"]!=scope_digest(s) or cp["prior"]!=prior or cp["checkpoint_hash"]!=checkpoint_hash(cp) or type(n) is not int or not 0<=n<=len(rows) or n<seq or head(rows[:n])!=cp["gateway_head"]:
            raise ReviewError("checkpoint chain or gateway anchor mismatch")
        r=cp["review"]
        if not verify_report(r) or r["snapshot"]["base"]!=s["baseline"] or r["snapshot"]["head"]!=cp["git_head"] or r["snapshot"]["head_ref"]!=s["branch"] or r["snapshot"]["mode"]!="committed":
            raise ReviewError("checkpoint review mismatch")
        if any(x["ref"]==s["branch"] and x["oid"]!=cp["git_head"] for x in cp["branches"]["refs"]):
            raise ReviewError("checkpoint branch identity mismatch")
        prior=cp["checkpoint_hash"];seq=n
    if seq!=len(rows) or (expected_head is not None and prior!=expected_head):raise ReviewError("session chain head mismatch")
    return True

def atomic(path,value):
    value=dict(value);value["digest"]=digest({k:v for k,v in value.items() if k!="digest"})
    raw=canon(value).encode()
    if len(raw)>MAX_STATE:raise ReviewError("session size bound exceeded")
    fd,tmp=tempfile.mkstemp(prefix=".session-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
        dirfd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(dirfd)
        finally:os.close(dirfd)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return value

class Session:
    def __init__(self,root,binary=ROOT/"bin/ominus"):
        self.root=pathlib.Path(root).absolute();self.binary=pathlib.Path(binary).resolve()
        s=self.root.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:raise ReviewError("owner-private session directory required (0700)")
        self.file=self.root/"session.json"
    @contextlib.contextmanager
    def locked(self):
        fd=os.open(self.root/"session.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"r+b") as f:
            fcntl.flock(f,fcntl.LOCK_EX);yield
    @classmethod
    def start(cls,root,repo,gateway,label,binary=ROOT/"bin/ominus"):
        if not isinstance(label,str) or not 1<=len(label)<=100:raise ReviewError("bounded session title required")
        r=pathlib.Path(repo).resolve(strict=True);g=pathlib.Path(gateway).resolve(strict=True)
        if pathlib.Path(git(r,["rev-parse","--show-toplevel"],limit=4096).stdout.decode().strip()).resolve()!=r:raise ReviewError("provide repository root")
        state=pathlib.Path(root).absolute()
        if r in state.parents or state==r or g in state.parents or state==g:raise ReviewError("session state must be outside observed sources")
        b=branch(r);base=revision(r,b)
        state.mkdir(mode=0o700)
        obj=cls(state,binary)
        with obj.locked():
            s=dict(format="ominus.work-session.v1",id=uuid.uuid4().hex,title=label,repo=file_identity(r),gateway=file_identity(g),branch=b,baseline=base,created_at=int(time.time()),engine_sha256=hashbytes(obj.binary.read_bytes()),checkpoints=[],gateway_events=[],gateway_head=ZERO)
            obj._capture(s,"Session opened",initial=True)
        return obj
    def _snapshot(self):
        s=self.file.lstat()
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:raise ReviewError("private session record required")
        x=read(self.file);verify_session(x);return x
    def _capture(self,s,label,initial=False):
        if not isinstance(label,str) or not 1<=len(label)<=100:raise ReviewError("bounded checkpoint label required")
        if len(s["checkpoints"])>=MAX_CHECKPOINTS:raise ReviewError("checkpoint bound reached; open another session")
        repo=check_directory(s["repo"]);groot=check_directory(s["gateway"])
        if hashbytes(self.binary.read_bytes())!=s["engine_sha256"]:raise ReviewError("session native engine changed")
        if branch(repo)!=s["branch"]:raise ReviewError("session Git branch changed; open a separate session")
        # Gateway lock serializes observations against *mediated* writes.
        # Git can still change independently; capture and reobserve exact refs.
        g=Gateway(groot,self.binary)
        with g._locked() as db:
            count,bytes_=db.execute("SELECT COUNT(*),COALESCE(SUM(length(body)),0) FROM evidence").fetchone()
            if count>MAX_ROWS or bytes_>MAX_STATE//2:raise ReviewError("gateway evidence exceeds session bound")
            rows=[dict(r) for r in db.execute("SELECT * FROM evidence ORDER BY seq")]
            if not verify_evidence(rows):raise ReviewError("gateway evidence chain invalid")
            old=s["gateway_events"]
            if len(rows)<len(old) or rows[:len(old)]!=old:raise ReviewError("gateway evidence rollback or divergent prefix")
            now=int(time.time())
            r=capture(repo,"committed",s["baseline"],s["branch"],self.binary)
            if initial and r["snapshot"]["head"]!=s["baseline"]:raise ReviewError("Git changed during session start")
            refs=source_refs(repo)
            history=commit_history(repo,s["baseline"],r["snapshot"]["head"],s["checkpoints"][-1]["git_head"] if s["checkpoints"] else s["baseline"])
            if branch(repo)!=s["branch"] or revision(repo,s["branch"])!=r["snapshot"]["head"]:raise ReviewError("Git changed during checkpoint")
            if not any(x["ref"]==s["branch"] for x in refs["refs"]):
                # The current branch is always displayed even if branch list is truncated.
                refs["refs"].append(dict(ref=s["branch"],oid=r["snapshot"]["head"]))
            cp=dict(number=len(s["checkpoints"])+1,label=label,observed_at=now,completed_at=int(time.time()),
                prior=s["checkpoints"][-1]["checkpoint_hash"] if s["checkpoints"] else ZERO,scope_digest=scope_digest(s),
                gateway_seq=len(rows),gateway_head=head(rows),git_head=r["snapshot"]["head"],branches=refs,history=history,review=r)
            cp["checkpoint_hash"]=checkpoint_hash(cp)
        s["checkpoints"].append(cp);s["gateway_events"]=rows;s["gateway_head"]=head(rows)
        return atomic(self.file,s)
    def checkpoint(self,label):
        with self.locked():return self._capture(self._snapshot(),label)
    def export(self):
        with self.locked():return self._snapshot()

def project(s,binary=ROOT/"bin/ominus",expected_head=None):
    """Verify retained hashes and re-run native *pure/read-only* inspection.
    No effect dispatch, model or workflow resume is available here.
    """
    verify_session(s,expected_head)
    events=[];ops={};cp=s["checkpoints"];rows=s["gateway_events"];start=cp[0]["gateway_seq"]
    runtime=Runtime(binary);cache={};admissions={}
    if hashbytes(pathlib.Path(binary).read_bytes())!=s["engine_sha256"]:raise ReviewError("session native engine mismatch")
    plans={}
    for checkpoint in cp:
        r=checkpoint["review"];key=digest(r["native_input"])
        if key not in plans:plans[key]=native_plan(r["native_input"],binary)
        if plans[key]!=r["native"]:raise ReviewError("recorded Blood review plan does not replay")
    for row in rows:
        e=strict_json(row["body"]);op=e["operation"];d=e["data"];kind=e["kind"]
        if not re.fullmatch(r"[0-9a-f]{32}",op):raise ReviewError("invalid operation identity")
        rec=ops.setdefault(op,dict(id=op,principal="unknown",service="unknown",verb="unknown",state="unknown",events=[],started_before_session=row["seq"]<=start))
        v=None;label=kind.replace("_"," ").capitalize();detail="Recorded gateway observation"
        if kind=="decision":
            g=d["input"];decision=d["decision"];task=g["workflow"]["tasks"][0]
            if g["workflow"]["run_id"]!=op or task["caller"]!=g["principal"]:raise ReviewError("native decision operation mismatch")
            k=digest(g)
            if k not in cache:cache[k]=runtime._call(["gate"],g)
            if cache[k]!=decision:raise ReviewError("recorded Blood decision does not replay")
            rec.update(principal=g["principal"],service=task["service"],verb=task["verb"],state=decision["status"])
            v="Blood decision replay matched";label=decision["status"].replace("_"," ").capitalize();detail=decision["reason"].replace("_"," ")
        elif kind=="owner_approval":rec["state"]="owner_approved";label="Owner approved";detail="Request and policy digest recorded"
        elif kind=="owner_revocation":rec["state"]="approval_required";label="Owner revoked"
        elif kind=="dispatch_intent":
            rec["state"]="uncertain";label="Durable dispatch intent";detail="Recorded before external effect"
            g=d["input"];k=digest(g)
            if k not in cache:cache[k]=runtime._call(["gate"],g)
            if g["workflow"]["run_id"]!=op or cache[k]!=d["decision"] or d["decision"]["status"]!="admitted":raise ReviewError("dispatch admission does not replay")
            admissions[op]=d["decision"]["request"]
            v="Blood admission replay matched"
        elif kind=="settlement":
            report=d["report"];journal=d["journal"];status=report["status"];rec["state"]=status
            label="Settlement · "+status.replace("_"," ");detail="Recorded host outcome; no effect re-executed"
            if journal is not None:
                if digest(journal)!=d["journal_digest"]:raise ReviewError("journal digest mismatch")
                # Native inspection reads a private temporary snapshot, not
                # the live journal. It validates native typed execution history.
                with tempfile.TemporaryDirectory(prefix="ominus-session-") as t:
                    p=pathlib.Path(t)/"journal.json";p.write_text(canon(journal));observed=runtime.inspect(p)
                # A process interruption may leave a pending journal while
                # gateway status is uncertain; do not invent a definitive match.
                if journal["workflow"]["run_id"]!=op or not journal["records"] or journal["records"][0]["kind"]!="intent" or journal["records"][0]["request"]!=admissions.get(op) or observed.get("status") not in ("committed","failed","needs_reconciliation","ready","blocked_input"):
                    raise ReviewError("native journal inspection refused")
                if status!="uncertain" and observed!=report:
                    raise ReviewError("recorded terminal status does not match native inspection")
                v="Native journal inspected: "+observed["status"]
            elif status in ("committed","failed"):raise ReviewError("terminal settlement missing native journal")
            else:v="No native journal available; outcome remains uncertain"
        # Only events after the starting anchor are attributed to the
        # session observation interval. Prior decisions remain available as
        # chain context in private export, not as in-session activity.
        if row["seq"]<=start:continue
        observed_in=next(c["number"] for c in cp if row["seq"]<=c["gateway_seq"])
        projected=dict(seq=row["seq"],operation=op,at=e["at"],kind=kind,label=label,detail=detail,verification=v,checkpoint=observed_in,hash=row["hash"],data=d)
        events.append(projected);rec["events"].append(row["seq"])
    active=[r for r in ops.values() if r["events"]]
    latest=cp[-1]
    return dict(format="ominus.work-details.v1",session_digest=s["digest"],session_id=s["id"],title=s["title"],repo_label=pathlib.Path(s["repo"]["path"]).name,branch=s["branch"],baseline=s["baseline"],head=latest["git_head"],created_at=s["created_at"],
        checkpoint_head=latest["checkpoint_hash"],gateway_head=s["gateway_head"],engine_sha256=s["engine_sha256"],external_checkpoint_matched=expected_head is not None,events=events,operations=active,
        checkpoints=[dict(number=c["number"],label=c["label"],observed_at=c["observed_at"],gateway_seq=c["gateway_seq"],gateway_head=c["gateway_head"],checkpoint_hash=c["checkpoint_hash"],git_head=c["git_head"],branches=c["branches"],history=c["history"],review=c["review"]) for c in cp],
        limitations=["Only mediated gateway events in the observed interval. Other agent activity is not captured.","Git revisions and gateway events were observed together, not proven causally related.","Hash chains are locally consistent, not remote attestation; a separately protected checkpoint is required for rollback detection.","Recorded native decisions, review plans and journal structure are rechecked, not external effects. No merge, checkout, or execution authority."])

def observation_receipt(r):
    cp=r["checkpoints"][-1]
    result=dict(format="ominus.work-observation.v1",authority="session_evidence_only",session_id=r["session_id"],
        checkpoint_head=r["checkpoint_head"],gateway_head=r["gateway_head"],engine_sha256=r["engine_sha256"],gateway_seq=cp["gateway_seq"],git_head=r["head"],baseline=r["baseline"],branch=r["branch"],
        review_snapshot=cp["review"]["snapshot_id"],review_report=cp["review"]["report_digest"],operations=[dict(id=x["id"],state=x["state"],principal=x["principal"]) for x in r["operations"]],
        external_checkpoint_matched=r["external_checkpoint_matched"],limitations=r["limitations"])
    result["receipt_digest"]=digest(result);return result

def receipt(s,binary=ROOT/"bin/ominus",expected_head=None):
    return observation_receipt(project(s,binary,expected_head))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--state",required=True);p.add_argument("--binary",default=str(ROOT/"bin/ominus"))
    sub=p.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("start");q.add_argument("--repo",required=True);q.add_argument("--gateway",required=True);q.add_argument("--title",required=True)
    q=sub.add_parser("checkpoint");q.add_argument("label")
    for name in ("export","receipt","render"):
        q=sub.add_parser(name);q.add_argument("--out",required=True);q.add_argument("--checkpoint-head")
    a=p.parse_args()
    try:
        if a.cmd=="start":s=Session.start(a.state,a.repo,a.gateway,a.title,a.binary).export()
        else:
            owner=Session(a.state,a.binary)
            s=owner.checkpoint(a.label) if a.cmd=="checkpoint" else owner.export()
        if a.cmd in ("export","receipt","render"):
            if a.cmd=="render":
                from render_work import render
                value=render(project(s,a.binary,a.checkpoint_head))
            elif a.cmd=="receipt":value=canon(receipt(s,a.binary,a.checkpoint_head))
            else:verify_session(s,a.checkpoint_head);value=canon(s)
            with open(a.out,"x",encoding="utf-8") as f:f.write(value)
        print(s["checkpoints"][-1]["checkpoint_hash"]);return 0
    except (ReviewError,ValueError,KeyError,OSError,OminusError,subprocess.SubprocessError) as e:
        print("Work Details refused: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
