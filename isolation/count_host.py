"""Owner-only test instrument; record independent host invocations then relay."""
import json,os,subprocess,sys
frame=sys.stdin.buffer.readline(65537)
if not frame.endswith(b"\n") or len(frame)>65536:raise SystemExit(2)
q=json.loads(frame)
with open(sys.argv[1],"a") as f:
    f.write(json.dumps({"op":q["op"],"run_id":q.get("request",{}).get("run_id")})+"\n");f.flush();os.fsync(f.fileno())
p=subprocess.run(sys.argv[2:],input=frame,stdout=subprocess.PIPE)
sys.stdout.buffer.write(p.stdout);sys.exit(p.returncode)
