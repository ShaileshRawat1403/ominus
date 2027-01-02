"""Stdio MCP adapter for one approved job. The owner opens the job first."""
import argparse,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"governance")]
from job import JobGateway
from gateway import GateError
from mcp_gateway import definition,serve
INSTRUCTIONS="These tools are the only way to reach the project. O minus checks every call against the owner's approval and counts it. Once it says the job is finished or stopped, end your turn."
TEXT={"type":"string"}
def tools(files):
    return [
        definition("read_file","Read one project file. The project's files are: "+", ".join(files)+".",{"path":TEXT},True),
        definition("write_file","Replace the whole content of one project file.",{"path":TEXT,"content":TEXT},False,True),
        definition("run_tests","Run the project's tests and read the result.",{},False),
        definition("report_done","Say that the work is done, with a short summary.",{"summary":TEXT},False),
    ]
SHAPES={"read_file":("read",{"path"}),"write_file":("write",{"path","content"}),"run_tests":("check",set()),"report_done":("claim",{"summary"})}
def dispatch(g,principal,name,a):
    if name not in SHAPES or set(a)!=SHAPES[name][1] or any(not isinstance(v,str) for v in a.values()):raise GateError("unknown tool or invalid arguments")
    if "summary" in a:a=dict(summary=a["summary"][:1000])
    return g.act(principal,SHAPES[name][0],**a)
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);a=p.parse_args()
    g=JobGateway(a.data)
    with g._job() as s:job=s["approved"]["job"]
    serve(g,job["principal"],tools=tools(job["reads"]),dispatch=dispatch,instructions=INSTRUCTIONS)
if __name__=="__main__":main()
