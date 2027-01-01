"""Offline Explain review workspace. Embedded data only, no remote code."""
import argparse,json,pathlib
from snapshot import verify_report
HERE=pathlib.Path(__file__).resolve().parent
def render(r):
    if not verify_report(r):raise ValueError("review report digest mismatch")
    # Safe script data; untrusted Git source, titles and patches are rendered
    # exclusively via textContent. Escape '<' to avoid closing script element.
    data=json.dumps(r,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    template=(HERE/"static/index.html").read_text()
    return template.replace("/*OMINUS_CSS*/",(HERE/"static/style.css").read_text()).replace("/*OMINUS_JS*/",(HERE/"static/app.js").read_text()).replace("/*OMINUS_DATA*/",data)
def main():
    p=argparse.ArgumentParser();p.add_argument("report");p.add_argument("output");a=p.parse_args()
    r=json.loads(pathlib.Path(a.report).read_bytes())
    with open(a.output,"x",encoding="utf-8") as f:f.write(render(r))
if __name__=="__main__":main()
