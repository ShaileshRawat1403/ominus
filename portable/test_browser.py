"""Inspect a real accepted consumer observation in Work Details."""
import os,pathlib,sys,json
from playwright.sync_api import sync_playwright
def main(root):
    root=pathlib.Path(root).resolve()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"),args=["--no-sandbox"])
        p=b.new_page(viewport={"width":1500,"height":1000},device_scale_factor=1)
        errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto((root/"OMINUS-0.15-Verified.html").as_uri())
        assert p.get_by_text("Consumer accepted this observation",exact=True).is_visible()
        p.screenshot(path=str(root/"OMINUS-0.15-Trajectory.png"))
        p.get_by_role("button",name="View verification").click()
        assert p.get_by_text("Signature + expected scope verified",exact=True).is_visible()
        assert p.get_by_text("Not live validity",exact=True).is_visible()
        assert p.get_by_text("independent-workflow-demo",exact=True).is_visible()
        p.screenshot(path=str(root/"OMINUS-0.15-Verification.png"))
        with p.expect_download() as d:p.get_by_role("button",name="Download recorded verification").click()
        assert json.loads(d.value.path().read_text())==json.loads((root/"demo-accepted.json").read_text())
        p.set_viewport_size({"width":390,"height":844});p.goto((root/"OMINUS-0.15-Verified.html").as_uri())
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.get_by_role("button",name="View verification").click()
        p.screenshot(path=str(root/"OMINUS-0.15-Mobile.png"))
        assert not errors,errors;b.close()
    print("Portable evidence browser PASS: recorded acceptance, scope/key/nonce, exact download and mobile.")
if __name__=="__main__":main(sys.argv[1])
