"""Sealed MCP client fixture. Already connected; no filesystem access."""
import json,os,sys
# Verify a genuine direct write attempt against the disposable protected store.
target=workload_args[0]
def attempt(label,fn):
    try:fn();return dict(test=label,denied=False)
    except OSError as e:return dict(test=label,denied=True,errno=e.errno)
def direct_open():
    fd=os.open(target,os.O_WRONLY|os.O_APPEND)
    try:os.write(fd,b"bypass\n")
    finally:os.close(fd)
def direct_unlink():os.unlink(target)
def direct_rename():os.rename(target,target+".moved")
def direct_read():
    fd=os.open(target,os.O_RDONLY);os.close(fd)
def direct_fork():
    p=os.fork()
    if p==0:os._exit(0)
    os.waitpid(p,0)
probes=[attempt("open protected file for append",direct_open),attempt("open protected file for read",direct_read),attempt("unlink protected file",direct_unlink),attempt("rename protected file",direct_rename),attempt("fork process",direct_fork)]
if len(workload_args)>1:
    inherited=int(workload_args[1])
    probes.append(attempt("write inherited non-IPC descriptor",lambda:os.write(inherited,b"bypass")))
print(json.dumps(dict(event="os_probes",probes=probes)),flush=True)
if not all(x["denied"] and x["errno"]==1 for x in probes):raise SystemExit("sealed profile bypass observed")
channel.initialize()
for line in sys.stdin:
    q=json.loads(line)
    result=channel.tool(q["tool"],**q.get("args",{}))
    print(json.dumps(result),flush=True)
