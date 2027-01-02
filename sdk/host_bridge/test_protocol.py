"""Transport refuses malformed/oversized/multiple messages and enforces deadlines."""
import json,sys,time
from protocol import call,VERSION,validate_argv
instance="a"*32
good={"version":VERSION,"instance":instance,"status":"ready"}
def adapter(script):
    return [sys.executable,"-c","import sys,json,time; sys.stdin.buffer.readline(); "+script]
assert call(adapter("print("+repr(json.dumps(good))+")"),instance,"ping")==good
cases=[
 ("print('{}')","identity"),
 ("print('not-json')","malformed"),
 ("print('x'*70000)","oversized"),
 ("print('{}');print('{}')","multiple"),
 ("sys.exit(73)","lost response"),
 ("time.sleep(4)","timeout"),
]
for script,label in cases:
    t=time.monotonic()
    try:call(adapter(script),instance,"ping")
    except (ValueError,TimeoutError, OSError, __import__("subprocess").TimeoutExpired):pass
    else:raise AssertionError("accepted "+label)
    assert time.monotonic()-t<3.8,label
for a in ["python3 -c x", ["python3","-c","x"],[sys.executable,"\0"]]:
    try:validate_argv(a)
    except ValueError:pass
    else:raise AssertionError("accepted invalid argv")
slow=adapter("time.sleep(3.3);print("+repr(json.dumps(good))+")")
assert call(slow,instance,"ping",seconds=6)==good
for bad in (0,-1,121,2.5,True,"5",None):
    try:call(slow,instance,"ping",seconds=bad)
    except ValueError:pass
    else:raise AssertionError("accepted an unbounded deadline")
print("Host transport PASS: explicit argv, one bounded JSON response, wrong identity, malformed, oversized, multiple frames, exit and deadline refusal.")
