"""Compare the native job verdict with an independently written oracle."""
import itertools,json,pathlib,random,sys
from concurrent.futures import ThreadPoolExecutor
HERE=pathlib.Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/"python")]
from ominus import Runtime
A,B="a"*64,"b"*64
SCOPE=dict(job="matrix",max_steps=3,reads=["a","b"],writes=["a"])
def step(verb,path="",outcome="ok",changed=(),tested="",passed=False):return dict(verb=verb,path=path,outcome=outcome,changed=list(changed),tree=A,tested=tested,passed=passed)
MOVES=[step("read","a"),step("read","b"),step("read","c"),step("write","a",changed=["a"]),step("write","a"),step("write","a",changed=["a","b"]),step("write","b",outcome="stopped"),step("write","a",outcome="unknown"),step("write","a",outcome="refused"),step("write","a",outcome="refused",changed=["a"]),
    step("check",tested=A,passed=True),step("check",tested=A),step("check",tested=B,passed=True),step("check",passed=True),step("check",outcome="refused",tested=A,passed=True),step("check",changed=["a"],tested=A,passed=True),step("claim"),step("claim","a"),step("read","a",outcome="odd"),step("shell","a")]
NEXT=[None,dict(verb="read",path="a"),dict(verb="write",path="b"),dict(verb="check",path="")]
def kind(s):
    """What one step alone means: bad record, a stop reason, finish, or carry on."""
    allowed={("read","a"),("read","b"),("write","a"),("check",""),("claim","")}
    if (s["verb"],s["path"]) not in allowed:return "outside_approval"
    if s["outcome"]=="unknown":return "outcome_unknown"
    if s["outcome"] not in ("ok","refused"):return "bad"
    if set(s["changed"])-({"a"} if s["verb"]=="write" and s["outcome"]=="ok" else set()):return "unapproved_change"
    return "checks_passed" if s["verb"]=="check" and s["outcome"]=="ok" and s["passed"] and s["tested"]==A else None
def oracle(steps,nxt,left):
    kinds=[kind(s) for s in steps[:3]];first=next((i for i,k in enumerate(kinds) if k),None)
    if first is not None:
        k=kinds[first];good=first+1 if k=="checks_passed" else first
        if k=="bad" or first!=len(steps)-1:return ("stopped","invalid_job_record",first+1,good,False)
        return ("finished" if k=="checks_passed" else "stopped",k,first+1,good,False)
    n=len(steps)
    if n>3:return ("stopped","invalid_job_record",3,3,False)
    if n==3:return ("stopped","step_limit",3,3,False)
    if left:return ("stopped","agent_left",n,n,False)
    if nxt and nxt["verb"]=="write":return ("stopped","outside_approval",n+1,n,False)
    return ("open","",n,n,bool(nxt))
def main():
    r=Runtime(HERE.parents[1]/"bin/ominus");rng=random.Random(17)
    cases=[(s,n,l) for k in range(2) for s in itertools.product(MOVES,repeat=k) for n in NEXT for l in (False,True)]
    cases+=[([rng.choice(MOVES[:2]+MOVES[3:5]+MOVES[8:9]+MOVES[11:14]+MOVES if rng.random()<.5 else MOVES) for _ in range(rng.randint(2,5))],rng.choice(NEXT),rng.random()<.2) for _ in range(1500)]
    def one(c):
        steps,nxt,left=c;got=r._call(["job"],dict(schema=1,scope=SCOPE,steps=[dict(s,number=i+1) for i,s in enumerate(steps)],next=nxt,left=left))
        want=oracle(steps,nxt,left);have=tuple(got[k] for k in ("status","reason","step","last_good","admitted"))
        assert have==want,(json.dumps(steps),nxt,left,have,want)
        return want[1] or want[0]
    with ThreadPoolExecutor(4) as pool:seen=list(pool.map(one,cases))
    assert set(seen)=={"open","checks_passed","outside_approval","outcome_unknown","unapproved_change","step_limit","agent_left","invalid_job_record"}
    print(f"Native job verdict PASS: {len(cases)} cases agree with an independent oracle; every outcome was reached.")
if __name__=="__main__":main()
