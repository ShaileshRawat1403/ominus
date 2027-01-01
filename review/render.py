"""Offline Explain review workspace. Embedded data only, no remote code."""
import argparse,json,pathlib,re
from snapshot import verify_report,digest
HERE=pathlib.Path(__file__).resolve().parent
def render(r,governance=None):
    if not verify_report(r):raise ValueError("review report digest mismatch")
    # Safe script data; untrusted Git source, titles and patches are rendered
    # exclusively via textContent. Escape '<' to avoid closing script element.
    data=json.dumps(r,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    if governance is not None:
        if governance.get("format")!="ominus.review-governance.v1" or governance.get("reviewed_report")!=r["report_digest"] or governance.get("reviewed_snapshot")!=r["snapshot_id"] or governance.get("receipt_digest")!=digest({k:v for k,v in governance.items() if k!="receipt_digest"}):
            raise ValueError("governance receipt does not match this reviewed snapshot")
    gov_data=json.dumps(governance,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    template=(HERE/"static/index.html").read_text()
    parts={"CSS":(HERE/"static/style.css").read_text(),"JS":(HERE/"static/app.js").read_text(),"GOVERNANCE":gov_data,"DATA":data}
    return re.sub(r"/\*OMINUS_(CSS|JS|GOVERNANCE|DATA)\*/",lambda m:parts[m.group(1)],template)
def main():
    p=argparse.ArgumentParser();p.add_argument("report");p.add_argument("output");p.add_argument("--governance");a=p.parse_args()
    r=json.loads(pathlib.Path(a.report).read_bytes())
    with open(a.output,"x",encoding="utf-8") as f:f.write(render(r,json.loads(pathlib.Path(a.governance).read_bytes()) if a.governance else None))
if __name__=="__main__":main()
