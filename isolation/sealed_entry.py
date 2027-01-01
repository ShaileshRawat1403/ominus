"""Trusted preloader; workload code runs only after kernel filter succeeds.

The owner chooses the source and broker. No profile downgrade. This narrow
compute-only profile cannot run a normal file-using agent or interpreter
startup. Workload imports must already be loaded. The actual broker socket is
the sole application effect channel. Stdout/stderr are intentional outputs.
"""
import argparse,ctypes,json,os,pathlib,socket,struct,sys,time
MAX=65536

class Channel:
    """Single request/reply JSON-RPC transport over the already-open socket."""
    def __init__(self,fd):
        self.fd=fd;self.seq=0;self.buffer=b""
    def rpc(self,method,params=None):
        self.seq+=1
        body=json.dumps(dict(jsonrpc="2.0",id=self.seq,method=method,params=params or {}),separators=(",",":"),allow_nan=False).encode()+b"\n"
        if len(body)>MAX:raise ValueError("request too large")
        if os.write(self.fd,body)!=len(body):raise EOFError("partial broker packet")
        packet=os.read(self.fd,MAX+1)
        if not packet or len(packet)>MAX or not packet.endswith(b"\n") or b"\n" in packet[:-1]:raise ValueError("invalid broker packet")
        line=packet[:-1]
        r=json.loads(line);assert r["id"]==self.seq
        if "error" in r:raise ValueError("gateway rejected RPC")
        return r["result"]
    def initialize(self):
        return self.rpc("initialize",{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"ominus-sealed-worker","version":"1"}})
    def tool(self,name,**args):
        return self.rpc("tools/call",dict(name="ominus_"+name,arguments=args))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--seal",required=True);p.add_argument("--workload",required=True)
    p.add_argument("--wait-start",action="store_true",help="disposable acceptance test only: wait for owner start before connecting")
    p.add_argument("workload_args",nargs="*");a=p.parse_args()
    # Read bounded source bytes; compile and execute only AFTER restrictions.
    with pathlib.Path(a.workload).open("rb") as f:source=f.read(256*1024+1)
    if len(source)>256*1024:raise SystemExit("workload source exceeds limit")
    # The owner-supplied shared library is part of TCB; never select it from
    # client data or untrusted code. Load all imports before filtering.
    lib=ctypes.CDLL(a.seal,use_errno=True);seal=lib.ominus_seal
    seal.argtypes=[ctypes.c_int];seal.restype=ctypes.c_int
    if a.wait_start and sys.stdin.readline().strip()!="start":raise SystemExit("owner start required")
    sock=socket.socket(fileno=int(os.environ["OMINUS_SOCKET_FD"]))
    if sock.family!=socket.AF_UNIX or sock.type!=socket.SOCK_SEQPACKET:raise SystemExit("unexpected inherited IPC type")
    pid,uid,gid=struct.unpack("3i",sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
    if pid!=int(os.environ["OMINUS_BROKER_PID"]) or uid!=os.getuid() or gid!=os.getgid():raise SystemExit("broker peer credential mismatch")
    fd=sock.detach();err=seal(fd)
    if err:
        os.close(fd);raise SystemExit(f"required sealed-compute-v1 unavailable (errno={err}); workload not started")
    # This is trusted-launch evidence, not remote attestation. The real direct
    # access probes are performed in the workload after this point.
    print(json.dumps(dict(event="seal_installed",profile="sealed-compute-v1",pid=os.getpid(),broker_pid=pid)),file=sys.stderr,flush=True)
    try:
        exec(compile(source,a.workload,"exec"),{"__name__":"__main__","channel":Channel(fd),"workload_args":tuple(a.workload_args)})
    finally:os.close(fd)
if __name__=="__main__":main()
