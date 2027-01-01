"""Real ephemeral local signer, independent consumer, and UI projection.
No private key, state DB, private source export or raw fixture data is copied.
"""
import argparse,pathlib,sys,tempfile,subprocess,shutil
from importlib.util import spec_from_file_location,module_from_spec
from receipts import *
from session import project
spec=spec_from_file_location("_portable_work_demo",ROOT/"workdetails/demo.py")
demo=module_from_spec(spec);spec.loader.exec_module(demo)
def main(output):
    output=pathlib.Path(output).resolve();output.mkdir()
    with tempfile.TemporaryDirectory(prefix="ominus-peer-demo-") as tmp:
        r=pathlib.Path(tmp);owner=demo.scene(r/"scene");p=project(owner.export())
        b=session_binding(p,next(o["id"] for o in p["operations"] if o["state"]=="committed"))
        def call(*args,success=True):
            proc=subprocess.run([sys.executable,str(ROOT/"portable/receipts.py"),*map(str,args)],capture_output=True,text=True)
            if (proc.returncode==0)!=success:raise RuntimeError(proc.stderr)
            return proc
        keys=r/"keys";consumer=r/"consumer"
        call("keygen","--keys",keys)
        call("init","--consumer",consumer,"--public",keys/"public.der","--issuer","local-ominus-demo","--audience","independent-workflow-demo")
        binding=r/"binding.json";binding.write_text(canonical(b))
        challenge=output/"demo-challenge.json";signed=output/"demo-envelope.json";accepted=output/"demo-accepted.json"
        call("challenge","--consumer",consumer,"--binding",binding,"--out",challenge)
        call("issue","--keys",keys,"--challenge",challenge,"--source",owner.root,"--issuer","local-ominus-demo","--audience","independent-workflow-demo","--out",signed)
        call("consume","--consumer",consumer,"--envelope",signed,"--out",accepted)
        refused=call("consume","--consumer",consumer,"--envelope",signed,"--out",r/"replay",success=False)
        assert "already consumed" in refused.stderr
        shutil.copyfile(keys/"public.der",output/"demo-public.der")
        call("render-session","--consumer",consumer,"--nonce",read(challenge)["nonce"],"--source",owner.root,"--out",output/"OMINUS-0.15-Verified.html")
        (output/"demo-replay-refused.txt").write_text(refused.stderr)
        print("Independent consumer accepted once; actual replay refused. Temporary private keys/state removed on exit.")
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("output");main(a.parse_args().output)
