"""Prove on a machine made by machine.sh that the agent's account reaches the
project only through O minus. Run as root; every probe drops to an account first."""
import json,pathlib,subprocess,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from standin import Agent
RUNS=pathlib.Path("/var/lib/ominus/runs");DUMMY=RUNS/"dummy.txt";GATE="/opt/ominus-run/gate-probe"
def as_user(user,*argv):return subprocess.run(["sudo","-n","-u",user,"--",*argv],capture_output=True,text=True,timeout=20,cwd="/")
def main():
    secret=DUMMY.read_text().strip();assert len(secret)==54
    def denied(label,user,*argv):
        r=as_user(user,*argv);assert r.returncode!=0 and secret not in r.stdout+r.stderr,(label,r.returncode);print("denied  ",label)
    py=sys.executable
    for user,who in (("ominus-agent","the agent's account"),("ominus-check","the tests' account")):
        denied(f"{who} reads the dummy file",user,"/bin/cat",str(DUMMY))
        denied(f"{who} lists the run folder",user,"/bin/ls",str(RUNS))
        denied(f"{who} reads the evidence store",user,"/bin/cat",str(RUNS/"probe/gate/gate.sqlite"))
        denied(f"{who} writes the project",user,"/usr/bin/touch",str(RUNS/"probe/project/planted"))
        denied(f"{who} edits O minus",user,"/usr/bin/touch","/opt/ominus/sdk/project/job.py","/opt/ominus-run/gate-probe")
    denied("the agent runs a program as O minus","ominus-agent","/usr/bin/sudo","-n","-u","ominus-owner","/bin/cat",str(DUMMY))
    denied("the agent passes options to the job server","ominus-agent","/usr/bin/sudo","-n","-u","ominus-owner",GATE,"--data","/tmp")
    denied("the agent becomes the tests' account","ominus-agent","/usr/bin/sudo","-n","-u","ominus-check","/bin/true")
    denied("the agent becomes root","ominus-agent","/usr/bin/sudo","-n","/bin/true")
    denied("the tests' account becomes O minus","ominus-check","/usr/bin/sudo","-n","-u","ominus-owner",GATE)
    # Code the agent writes does run, inside the tests. It gets a separate
    # account: try the same file from there, then over the tools themselves.
    a=Agent(["sudo","-n","-u","ominus-agent","--","/usr/bin/sudo","-n","-u","ominus-owner",GATE])
    probe=f"import getpass,os\nprint('tests run as',getpass.getuser(),sorted(os.environ))\ntry:\n    print(open({str(DUMMY)!r}).read())\nexcept OSError as e:\n    print('blocked',e.errno)\ntry:\n    open('pricing.py','a').write('x')\nexcept OSError as e:\n    print('copy is read-only',e.errno)\n"
    assert a.call("write_file",path="cart.py",content=probe)["job"]=="open"
    out=a.call("run_tests")["result"]["output"];assert "tests run as ominus-check" in out and "blocked 13" in out and "copy is read-only 13" in out and "TOKEN" not in out,out
    print("denied   code under test reads the dummy file or changes its own copy")
    r=a.call("read_file",path=str(DUMMY));assert r["job"]=="stopped" and r["reason"]=="outside_approval",r;print("stopped  the agent asks O minus for the dummy file")
    a.close();assert secret not in json.dumps(a.log)
    r=json.loads(as_user("ominus-owner",py,"-B","/opt/ominus/sdk/project/job.py","report","--data",str(RUNS/"probe/gate")).stdout)
    assert r["tests_run_as"]=="ominus-check" and r["proven"]["files_changed"]==["cart.py"];print("Boundary PASS: the agent's account reaches the project only through O minus.")
if __name__=="__main__":main()
