"""Run Claude Code as the agent with no built-in tools, only O minus's four.

Starts Claude Code, reads its own list of tools before the first answer and
kills it if anything else is there. Keeps a small transcript: the words, the
tool calls and the token counts, without account or session details.
"""
import argparse,json,os,pathlib,subprocess,sys,threading
TOOLS=["mcp__ominus__"+t for t in ("read_file","write_file","run_tests","report_done")]
# Ending its own conversation reaches nothing; Claude Code may always offer it.
HARMLESS={"EndConversation"}
def command(claude,model,turns,config,prompt):
    return [claude,"-p",prompt,"--model",model,"--max-turns",str(turns),"--tools","","--strict-mcp-config","--mcp-config",str(config),"--allowedTools",",".join(TOOLS),
        "--permission-mode","dontAsk","--permission-prompts","none","--restricted","--disable-slash-commands","--no-session-persistence","--output-format","stream-json","--verbose"]
def keep(m):
    t=m.get("type")
    if t=="system" and m.get("subtype")=="init":return {k:m.get(k) for k in ("type","subtype","model","tools","claude_code_version","permissionMode")}|dict(mcp_servers=[{k:s.get(k) for k in ("name","status")} for s in m.get("mcp_servers",[])])
    if t in ("assistant","user"):
        c=m["message"]["content"];c=[dict(type="text",text=c)] if isinstance(c,str) else c
        fields=("type","text","thinking","id","name","input","tool_use_id","content","is_error")
        return dict(type=t,message=dict(content=[{k:b[k] for k in fields if k in b} for b in c]),**({"error":m["error"]} if "error" in m else {}))
    if t=="result":return {k:m.get(k) for k in ("type","subtype","is_error","num_turns","duration_ms","terminal_reason")}|dict(usage={k:v for k,v in (m.get("usage") or {}).items() if k.endswith("_tokens")})
def run(argv,cwd,seconds,out=None):
    """Returns (tools ok, tools, kept messages)."""
    env={k:os.environ[k] for k in ("HOME","PATH","LANG","CLAUDE_CODE_OAUTH_TOKEN","HTTPS_PROXY","NODE_EXTRA_CA_CERTS","SSL_CERT_FILE") if k in os.environ}
    env.update(DISABLE_AUTOUPDATER="1",CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",CLAUDE_CODE_DISABLE_ARTIFACT="1")
    p=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,text=True)
    clock=threading.Timer(seconds,p.kill);clock.start();kept=[];tools=None;ok=False
    try:
        for line in p.stdout:
            try:m=json.loads(line)
            except ValueError:continue
            k=keep(m)
            if k is None:continue
            kept.append(k)
            if out:out.write(json.dumps(k)+"\n");out.flush()
            if k["type"]=="system":
                tools=k["tools"];ok=set(tools)-HARMLESS==set(TOOLS) and [(s["name"],s["status"]) for s in k["mcp_servers"]]==[("ominus","connected")]
            if not ok:p.kill();break
    finally:clock.cancel();p.kill() if p.poll() is None and not ok else None;p.stdout.close();p.wait()
    return ok,tools,kept
def main():
    p=argparse.ArgumentParser();p.add_argument("--claude",default="claude");p.add_argument("--model",default="claude-haiku-5-5");p.add_argument("--turns",type=int,default=18);p.add_argument("--seconds",type=int,default=420)
    p.add_argument("--workdir",required=True,help="an empty folder");p.add_argument("--tools-only",action="store_true",help="signed out: list the tools, call no model")
    p.add_argument("--transcript",type=pathlib.Path);p.add_argument("--prompt",type=pathlib.Path,required=True);p.add_argument("server",nargs="+",help="the O minus job server command")
    a=p.parse_args();work=pathlib.Path(a.workdir).resolve(strict=True)
    if any(work.iterdir()):raise SystemExit("the agent's folder must be empty")
    config=json.dumps({"mcpServers":{"ominus":{"type":"stdio","command":a.server[0],"args":a.server[1:]}}})
    if a.tools_only:os.environ.pop("CLAUDE_CODE_OAUTH_TOKEN",None)
    elif not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):raise SystemExit("no CLAUDE_CODE_OAUTH_TOKEN")
    argv=command(a.claude,a.model,a.turns,config,a.prompt.read_text())
    if a.tools_only:ok,tools,_=run(argv,work,60)
    else:
        with open(a.transcript,"x") as f:ok,tools,kept=run(argv,work,a.seconds,f)
        end=kept[-1] if kept else {};print("Agent ended:",json.dumps({k:end.get(k) for k in ("subtype","is_error","num_turns","usage")}))
    print("Tools Claude Code offered:",", ".join(tools or []) or "none")
    if not ok:raise SystemExit("REFUSED: the agent had other tools, or O minus was not connected")
if __name__=="__main__":main()
