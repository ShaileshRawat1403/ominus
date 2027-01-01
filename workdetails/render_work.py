"""Self-contained read-only app for a verified Work Details projection."""
import json,re,pathlib
from session import observation_receipt
from review_render_import import render_explain
HERE=pathlib.Path(__file__).resolve().parent
def render(p):
    if p.get("format")!="ominus.work-details.v1":raise ValueError("invalid Work Details projection")
    # Browser receives only a derivative projection produced by the trusted
    # CLI; the native recheck happens before rendering, not in browser JS.
    payload=dict(p,receipt=observation_receipt(p),explain={str(c["number"]):render_explain(c["review"]) for c in p["checkpoints"]})
    data=json.dumps(payload,ensure_ascii=True,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    parts={"CSS":(HERE/"static/style.css").read_text(),"JS":(HERE/"static/app.js").read_text(),"DATA":data}
    return re.sub(r"/\*OMINUS_(CSS|JS|DATA)\*/",lambda m:parts[m.group(1)],(HERE/"static/index.html").read_text())
