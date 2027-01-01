"""Optional browser acceptance against outputs of governance_demo.py."""
import os,pathlib,sys
from playwright.sync_api import sync_playwright
def main(root):
    root=pathlib.Path(root).resolve()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"),args=["--no-sandbox"])
        page=b.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto((root/"OMINUS-0.13-Approved.html").as_uri())
        page.get_by_role("button",name="View decision").first.click()
        assert page.get_by_text("Approved at observation",exact=True).is_visible()
        assert page.get_by_text("bound owner approval",exact=True).is_visible()
        page.screenshot(path=str(root/"OMINUS-0.13-Approved.png"))
        page.goto((root/"OMINUS-0.13-Stale.html").as_uri())
        page.get_by_role("button",name="View decision").first.click()
        assert page.get_by_text("Reviewed revision is stale",exact=True).is_visible()
        assert page.get_by_text("Reviewed evidence differs from current",exact=True).is_visible()
        assert page.get_by_text("HISTORICAL APPROVAL · NOT VALID FOR CURRENT REVISION",exact=True).count()==1
        assert page.get_by_text("Carried observations",exact=True).count()==1
        page.screenshot(path=str(root/"OMINUS-0.13-Stale.png"))
        page.get_by_text("Evidence since review",exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(root/"OMINUS-0.13-Incremental.png"))
        with page.expect_download() as d:page.get_by_role("button",name="Download observation").click()
        assert "ominus-review-observation-" in d.value.suggested_filename
        page.set_viewport_size({"width":390,"height":844});page.goto((root/"OMINUS-0.13-Stale.html").as_uri())
        page.get_by_role("button",name="View decision").first.click()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=str(root/"OMINUS-0.13-Mobile.png"))
        assert not errors,errors
        b.close()
    print("Review control browser PASS: exact observations, historical approval, evidence comparison, export and mobile.")
if __name__=="__main__":main(sys.argv[1])
