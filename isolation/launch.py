"""Owner-configured, required sealed worker launcher. Stdio must be pipes."""
import argparse,pathlib,subprocess,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent;ROOT=HERE.parent
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",required=True);p.add_argument("--principal",required=True);p.add_argument("--workload",required=True)
    p.add_argument("args",nargs="*");a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="ominus-sealed-") as run:
        cmd=[str(ROOT/"bin/ominus-broker"),run,sys.executable,str(ROOT/"sdk/governance/mcp_gateway.py"),str(pathlib.Path(a.data).resolve()),a.principal,"--",sys.executable,"-I","-B",str(HERE/"sealed_entry.py"),"--seal",str(ROOT/"bin/libominus_seal.so"),"--workload",str(pathlib.Path(a.workload).resolve()),*a.args]
        return subprocess.run(cmd,check=False).returncode
if __name__=="__main__":sys.exit(main())
