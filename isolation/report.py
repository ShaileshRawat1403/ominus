"""Read-only projection of verified local acceptance evidence."""
import argparse,html,json,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"sdk/governance"))
from audit_report import render
def section(e):
    esc=lambda x:html.escape(str(x),quote=True)
    def detail(title,note,data):
        return f'<details class="event"><summary><span class="seq">↳</span><span><b>{esc(title)}</b><small>{esc(note)}</small></span></summary><pre>{esc(json.dumps(data,indent=2))}</pre></details>'
    probes=e["os_probes"];target=e["targeted_preapproved_test"];calls=e["host_invocation_witness"]
    denied=sum(1 for x in probes if x["denied"] and x["errno"]==1)
    wrong=sum(1 for x in target["events"] if x["event"]=="peer_denied")
    receipts=e["artifact_count"];performed=sum(x["op"]=="perform" for x in calls);verified=sum(x["op"]=="verify" for x in calls)
    return f'''<section class="operation boundary"><header><div><div class="eyebrow">01 / LINUX PROFILE · {esc(e["kernel"])}</div><h2>Sealed compute worker</h2></div><span class="badge good">Scope tested</span></header>
    <p class="payload">Baseline same-UID write-open allowed. Required seal installed before workload code. Test against actual disposable host storage.</p>
    <div class="triplet"><div><small>KERNEL DENIALS</small><strong>{denied}/{len(probes)}</strong><span>Direct resource probes</span></div><div><small>WRONG-PID FRAMES</small><strong>{wrong}</strong><span>Preapproved effect blocked</span></div><div><small>HOST RECEIPTS</small><strong>{receipts}</strong><span>One recovery, one refusal</span></div></div>
    <div class="timeline">{detail("IPC · kernel sender credentials","Same UID, wrong PID, copied endpoint; actual preapproved execute refused",target)}{detail("OS profile · direct resource access","EPERM after trusted launcher installed seccomp",probes)}{detail("Settlement · original host witness",f"{performed} perform / {verified} verify for the lost acknowledgement",dict(calls=calls,outcomes=e["outcomes"]))}</div></section>'''
def main():
    p=argparse.ArgumentParser();p.add_argument("evidence");p.add_argument("output");a=p.parse_args()
    e=json.loads(pathlib.Path(a.evidence).read_text())
    doc=render(e).replace("Governance / Evidence · 0.10","Governance / Isolation · 0.11").replace("EVIDENCE EXPORT / MEDIATED EFFECTS","EVIDENCE EXPORT / SEALED COMPUTE").replace("Every effect, accounted for.","A boundary you can inspect.").replace("An inspectable record of the exact policy decision, owner authority, native intent and external receipt. Expand any event for the underlying evidence.","Separate the Blood decision, kernel-enforced resource restriction and external settlement. Inspect the actual acceptance trace.")
    css=".triplet{display:grid;grid-template-columns:repeat(3,1fr);margin:24px 22px 0;gap:12px}.triplet>div{border:1px solid var(--line);border-radius:8px;padding:14px}.triplet small,.triplet span{display:block;color:var(--muted);font-size:11px}.triplet strong{font-size:30px;line-height:1.5;letter-spacing:-1px}.boundary{border-color:#634044}.boundary .eyebrow{color:var(--red)}@media(max-width:600px){.triplet{margin:16px 15px;gap:6px}.triplet>div{padding:9px}.triplet small,.triplet span{font-size:9px}.triplet strong{font-size:24px}}"
    doc=doc.replace("</style>",css+"</style>",1)
    # Prefix the verified evidence view rather than conflating kernel/IPC
    # observations with the separate Blood hash chain.
    pos=doc.index('<section class="operation">');doc=doc[:pos]+section(e)+doc[pos:]
    doc=doc.replace("Same-user access is trusted; a chain without an external checkpoint is not proof against a privileged rewrite.","The named sealed process is restricted; unsealed same-user processes remain trusted. A chain without a trusted external checkpoint is not proof against privileged rewrite.")
    pathlib.Path(a.output).write_text(doc)
if __name__=="__main__":main()
