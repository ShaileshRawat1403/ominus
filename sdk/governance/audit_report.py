"""Render an offline report from a real evidence export (no backend, no mutation).
All untrusted text is escaped; the chain is checked, not magically authenticated.
"""
import argparse,html,json,pathlib
from collections import defaultdict
from gateway import strict_json,verify_evidence

def render(export,checkpoint=None):
    rows=export["events"]
    if not verify_evidence(rows,checkpoint):raise ValueError("evidence chain or supplied checkpoint does not match")
    groups=defaultdict(list)
    for row in rows:
        event=strict_json(row["body"]);groups[event["operation"]].append((event,row))
    esc=lambda x:html.escape(str(x),quote=True)
    def raw(x):return esc(json.dumps(x,indent=2,ensure_ascii=False))
    sections=[]
    for op,events in groups.items():
        first=next((e["data"]["input"] for e,_ in events if e["kind"]=="decision"),None)
        if not first:continue
        caller=first["principal"];task=first["workflow"]["tasks"][0]
        last=events[-1][0];status=last["data"].get("report",{}).get("status",last["data"].get("decision",{}).get("status",last["kind"]))
        label={"committed":"Committed","denied":"Denied","approval_required":"Awaiting approval","needs_reconciliation":"Uncertain","owner_revocation":"Revoked"}.get(status,status.replace("_"," ").capitalize())
        cls="good" if status=="committed" else "stop" if status=="denied" else "wait"
        history=[]
        for event,row in events:
            data=event["data"];kind=event["kind"]
            if kind=="decision":
                title=data["decision"]["status"].replace("_"," ").title()
                note=data["decision"]["reason"].replace("_"," ")
            elif kind=="dispatch_intent":title="Dispatch intent recorded";note="Durable admission precedes host call"
            elif kind=="owner_approval":title="Owner approved";note="Bound to exact request and policy"
            elif kind=="settlement":
                title="Settlement · "+data["report"]["status"].replace("_"," ").title()
                note=data["report"].get("detail","Inspect recorded receipt")
            else:title=kind.replace("_"," ").title();note="Recorded by governance boundary"
            history.append(f'<details class="event"><summary><span class="seq">{event["seq"]:02d}</span><span><b>{esc(title)}</b><small>{esc(note)}</small></span><span class="hash">{esc(row["hash"][:10])}</span></summary><pre>{raw(data)}</pre><p class="mono">SHA-256 {esc(row["hash"])}</p></details>')
        sections.append(f'<section class="operation"><header><div><div class="eyebrow">{esc(caller.upper())} · {esc(op[:12])}</div><h2>{esc(task["service"])} / {esc(task["verb"])}</h2></div><span class="badge {cls}">{esc(label)}</span></header><p class="payload"><code>{esc(task["payload"])}</code></p><div class="timeline">{"".join(history)}</div></section>')
    head=rows[-1]["hash"] if rows else "0"*64
    check="Matches externally supplied checkpoint" if checkpoint else "Internally consistent · no external checkpoint supplied"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>O− Governance / Evidence</title>
<style>
:root{{color-scheme:dark;--bg:#0e0f11;--surface:#151719;--line:#292c30;--text:#eff0f1;--muted:#92969e;--red:#e85258}}
*{{box-sizing:border-box}}body{{background:var(--bg);color:var(--text);font:14px/1.5 Inter,system-ui,sans-serif;margin:0}}nav{{position:sticky;top:0;background:#111214f5;backdrop-filter:blur(12px);border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;padding:18px max(24px,calc((100% - 960px)/2));z-index:1}}.logo{{font-size:20px;font-weight:700;letter-spacing:-1px;white-space:nowrap}}.logo em{{color:var(--red);font-style:normal}}.nav-label{{font-size:12px;color:var(--muted)}}main{{max-width:1020px;margin:auto;padding:40px 28px}}h1{{font-size:34px;letter-spacing:-1.4px;margin:7px 0 6px}}.eyebrow,.mono,.seq,.hash,code{{font-family:ui-monospace,monospace}}.eyebrow{{font-size:11px;letter-spacing:1.1px;color:#a9a9af}}.subtitle{{color:var(--muted);margin:0 0 24px;max-width:620px}}.verification{{border:1px solid var(--line);padding:16px 18px;border-radius:12px;display:flex;gap:14px;align-items:flex-start;margin:24px 0}}.dot{{width:10px;height:10px;margin-top:6px;border:1px solid #ddd;border-radius:50%;flex-shrink:0}}.verification small{{display:block;color:var(--muted);overflow-wrap:anywhere;margin-top:5px}}.operation{{background:var(--surface);border:1px solid var(--line);border-radius:14px;overflow:hidden;margin:18px 0}}header{{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:21px 22px 0}}h2{{font-size:18px;margin:5px 0 0;letter-spacing:-.2px}}.badge{{border:1px solid var(--line);font-size:11px;padding:5px 10px;border-radius:999px;white-space:nowrap}}.badge.good{{color:#e9e9ea}}.badge.stop{{color:#ff777b;background:#341c20;border-color:#55292e}}.badge.wait{{color:#f6c2c4;border-color:#633338}}.payload{{margin:12px 22px;color:#b9bac0;overflow-wrap:anywhere}}.timeline{{margin:20px 22px 8px;border-top:1px solid var(--line)}}details{{border-bottom:1px solid var(--line)}}details:last-child{{border-bottom:0}}summary{{display:flex;align-items:center;gap:14px;padding:13px 6px;cursor:pointer;list-style:none}}summary::-webkit-details-marker{{display:none}}summary:after{{content:'+';color:var(--muted);font-size:16px}}details[open] summary:after{{content:'−'}}summary:hover{{background:#202226}}summary b{{font-weight:550}}summary small{{display:block;font-size:12px;color:var(--muted)}}.seq{{color:#aaa;font-size:12px;min-width:24px}}.hash{{color:#70767e;font-size:11px;margin-left:auto}}pre{{background:#0c0d0e;border:1px solid #232528;padding:16px;overflow:auto;font-size:11px;border-radius:8px;max-height:420px;line-height:1.5}}.mono{{font-size:10px;color:var(--muted);overflow-wrap:anywhere}}footer{{color:var(--muted);font-size:12px;padding:18px 0}}@media(max-width:600px){{main{{padding:28px 15px}}h1{{font-size:28px}}nav{{padding:14px 16px}}header{{padding:18px 15px 0}}.payload,.timeline{{margin-left:15px;margin-right:15px}}.hash{{display:none}}summary span:nth-child(2){{flex:1}}h2{{font-size:15px}}}}
</style>
<nav><div class="logo"><em>O−</em> OMINUS</div><div class="nav-label">Governance / Evidence · 0.10</div></nav>
<main><div class="eyebrow">EVIDENCE EXPORT / MEDIATED EFFECTS</div><h1>Every effect, accounted for.</h1><p class="subtitle">An inspectable record of the exact policy decision, owner authority, native intent and external receipt. Expand any event for the underlying evidence.</p><div class="verification"><i class="dot"></i><div><b>{esc(check)}</b><small>{len(groups)} operations · {len(rows)} recorded events · SHA-256 chain head {esc(head)}</small></div></div>{"".join(sections)}<footer>This is a projection of recorded events, not an independent enforcement surface. Same-user access is trusted; a chain without an external checkpoint is not proof against a privileged rewrite.</footer></main></html>"""
def main():
    p=argparse.ArgumentParser();p.add_argument("evidence");p.add_argument("output");p.add_argument("--checkpoint");a=p.parse_args()
    data=strict_json(pathlib.Path(a.evidence).read_bytes())
    pathlib.Path(a.output).write_text(render(data,a.checkpoint))
if __name__=="__main__":main()
