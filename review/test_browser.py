"""Browser acceptance for actual captured review data. Optional Playwright."""
import argparse,os,pathlib
from playwright.sync_api import sync_playwright

def main():
    p=argparse.ArgumentParser();p.add_argument("actual");p.add_argument("fixture");p.add_argument("--screenshots");a=p.parse_args()
    output=pathlib.Path(a.screenshots).resolve() if a.screenshots else None
    def shot(page,name):
        if output:page.screenshot(path=str(output/name),full_page=False)
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"),args=["--no-sandbox"])
        page=b.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(pathlib.Path(a.actual).resolve().as_uri())
        assert page.locator(".layer-row").count()==4 and page.locator(".diff-line").count()==0
        shot(page,"OMINUS-0.12-Explain.png")
        page.get_by_role("button",name="02 Connect independent callers to the boundary",exact=False).first.click()
        assert page.get_by_role("heading",name="Connect independent callers to the boundary").count()==1
        assert page.locator(".file-card").count()==4 and page.locator(".diff-line").count()==0
        shot(page,"OMINUS-0.12-Layer.png")
        page.get_by_role("button",name="Read diff").first.click()
        assert page.locator(".diff-line").count()>0
        page.get_by_role("button",name="Evidence",exact=False).first.click()
        assert page.get_by_role("heading",name="What the review actually knows.").is_visible()
        page.keyboard.press("Control+k");page.locator("#search-input").fill("broker.rs")
        page.locator(".search-hit").first.click();assert page.locator(".diff-line").count()>0
        with page.expect_download() as d:page.get_by_role("button",name="Export receipt").click()
        assert "ominus-review-receipt-" in d.value.suggested_filename
        page.goto(pathlib.Path(a.fixture).resolve().as_uri())
        assert page.get_by_text("Checks blocked",exact=True).is_visible()
        page.get_by_role("button",name="Findings",exact=False).first.click()
        page.get_by_role("button",name="Inspect",exact=True).nth(1).click()
        assert page.locator(".diff-line.highlight").count()==1 and "shell=True" in page.locator(".diff-line.highlight").inner_text()
        assert page.locator(".finding-anchor").count()>=1
        shot(page,"OMINUS-0.12-Finding.png")
        page.set_viewport_size({"width":390,"height":844});page.goto(pathlib.Path(a.actual).resolve().as_uri())
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.get_by_role("button",name="Toggle review navigation").click();assert page.locator(".rail.open").count()==1
        page.get_by_role("button",name="01 Establish the protected execution boundary",exact=False).first.click()
        assert not page.locator(".rail.open").count()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.get_by_role("button",name="Toggle review navigation").click();page.get_by_role("button",name="Overview",exact=False).first.click()
        shot(page,"OMINUS-0.12-Mobile.png")
        assert not errors,errors
        b.close()
    print("Explain browser PASS: actual layers, on-demand hunks, exact finding anchor, search, receipt export, mobile.")
if __name__=="__main__":main()
