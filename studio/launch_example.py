"""Opt-in launcher for the two-application demo, separate from personal workspace."""
import argparse,json,os,pathlib,re,sys,uuid
ROOT=pathlib.Path(__file__).resolve().parents[1]
def private_dir(p):
    if p.is_symlink():raise SystemExit("refusing symlink demo directory")
    p.mkdir(mode=0o700,parents=True,exist_ok=True)
    if p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077:raise SystemExit("demo directory must be owner-only")
    return p
def read_private(p):
    if p.is_symlink() or not p.is_file() or p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077:raise SystemExit("demo identity/registry must be private")
    return p.read_text()
def exclusive(p,text):
    try:
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:return read_private(p)
    with os.fdopen(fd,"w") as f:f.write(text);f.flush();os.fsync(f.fileno())
    return text
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",type=pathlib.Path,default=pathlib.Path.home()/".ominus"/"studio-example");p.add_argument("--port",type=int,default=8791);a=p.parse_args()
    root=private_dir(a.data.expanduser().absolute());notebook=private_dir(root/"artifacts");space=private_dir(root/"workspace")
    instance=exclusive(notebook/"instance-id",uuid.uuid4().hex).strip()
    if not re.fullmatch(r"[a-f0-9]{32}",instance):raise SystemExit("invalid notebook identity")
    cfg={"schema":1,"hosts":[{"id":"notebook","name":"Artifact notebook","instance":instance,"argv":[sys.executable,str(ROOT/"sdk/host_bridge/artifact_host.py"),"--data",str(notebook)],"bindings":[{"provider":"artifact-notebook","revision":"1","service":"artifact@1","verb":"publish","effect":"artifact.write","contract_id":"artifact-pack@1"}]}]}
    registry=root/"hosts.json"
    if json.loads(exclusive(registry,json.dumps(cfg,indent=2)))!=cfg:raise SystemExit("existing registry differs; use its explicitly approved configuration or a new demo directory")
    os.execv(sys.executable,[sys.executable,str(ROOT/"studio/server.py"),"--port",str(a.port),"--data",str(space),"--host-registry",str(registry)])
if __name__=="__main__":main()
