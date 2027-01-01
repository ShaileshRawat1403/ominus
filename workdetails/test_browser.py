"""Actual browser acceptance for generated Work Details, not mock telemetry."""
import os,pathlib,sys
from playwright.sync_api import sync_playwright
def main(root):
    root=pathlib.Path(root).resolve()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"),args=["--no-sandbox"])
        p=b.new_page(viewport={"width":1500,"height":1000},device_scale_factor=1)
        errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto((root/"OMINUS-0.14-Work-Details.html").as_uri())
        assert p.locator(".event-row").count()==12
        assert p.locator(".cp-card").count()==5
        p.screenshot(path=str(root/"OMINUS-0.14-Trajectory.png"))
        p.get_by_role("button",name="Effects",exact=True).click()
        assert p.locator(".event-row").count()==5
        p.locator(".event-row").last.click()
        assert p.get_by_text("Native journal inspected: committed",exact=True).is_visible()
        p.get_by_text("Exact event payload",exact=True).click()
        assert p.locator(".raw").is_visible()
        p.screenshot(path=str(root/"OMINUS-0.14-Inspector.png"))
        p.get_by_role("button",name="See operation history").click()
        assert p.get_by_role("heading",name="artifact@1 / publish").is_visible()
        p.get_by_role("button",name="Git",exact=False).first.click()
        assert p.get_by_text("README.md",exact=True).is_visible()
        assert p.get_by_text("Document stock limit review",exact=True).count()==1
        p.get_by_role("button",name="M README.md",exact=False).first.click()
        assert p.locator(".hunk").is_visible()
        p.screenshot(path=str(root/"OMINUS-0.14-Git.png"))
        with p.expect_download() as d:p.get_by_role("button",name="Open Explain HTML").click()
        assert "OMINUS-Explain-checkpoint-5.html"==d.value.suggested_filename
        with p.expect_download() as d:p.get_by_role("button",name="Export observation").click()
        assert d.value.suggested_filename.startswith("ominus-session-observation-")
        p.set_viewport_size({"width":390,"height":844});p.goto((root/"OMINUS-0.14-Work-Details.html").as_uri())
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.get_by_role("button",name="Open navigation").click()
        p.get_by_role("button",name="Operations",exact=False).first.click()
        assert p.locator(".operation-row").count()==3
        p.screenshot(path=str(root/"OMINUS-0.14-Mobile.png"))
        assert not errors,errors;b.close()
    print("Work Details browser PASS: trajectory interval, filters, native inspector, operation history, Git hunk, Explain download, export, mobile.")
if __name__=="__main__":main(sys.argv[1])
