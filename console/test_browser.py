"""Accept the actual multi-source Console with Chromium and two colour themes."""
import json,os,pathlib,sys
from playwright.sync_api import sync_playwright
def main(root):
    root=pathlib.Path(root).resolve()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1512,"height":982},device_scale_factor=1,reduced_motion="reduce")
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto((root/"OMINUS-0.16-Console.html").as_uri())
        assert page.locator(".event-row").count()==12
        assert page.get_by_text("Consumer verified",exact=True).is_visible()
        assert page.locator("#inspector").is_visible()
        page.screenshot(path=str(root/"OMINUS-0.16-Activity-Dark.png"))
        page.get_by_role("button",name="Checkpoint 2: Candidate revision observed").click()
        assert page.locator(".event-row").count()==2
        assert page.get_by_text("Consumer verified",exact=True).count()==0
        page.get_by_role("button",name="Next checkpoint",exact=True).click()
        assert page.locator(".event-row").count()>2
        page.get_by_role("button",name="Checkpoint 5:",exact=False).click()
        page.get_by_role("button",name="Effects",exact=True).click()
        assert page.locator(".event-row").count()==5
        page.locator(".event-row").last.click()
        assert page.get_by_text("Native journal inspected: committed",exact=True).is_visible()
        page.get_by_text("Raw evidence",exact=True).click()
        assert page.locator(".raw").is_visible()
        page.screenshot(path=str(root/"OMINUS-0.16-Inspector.png"))
        page.get_by_role("button",name="Operation history",exact=True).click()
        assert page.get_by_role("heading",name="artifact@1 / publish",exact=True).is_visible()
        page.get_by_role("button",name="Invoice validation",exact=False).click()
        assert page.locator(".event-row").count()==1
        assert page.get_by_role("heading",name="Invoice validation",exact=True).is_visible()
        page.get_by_role("button",name="Switch colour theme").click()
        assert page.locator("html").get_attribute("data-theme")=="light"
        page.get_by_role("button",name="catalog-policy / review",exact=False).click()
        assert page.get_by_text("This review is stale",exact=True).is_visible()
        assert page.locator(".layer-choice").count()==4
        assert page.get_by_text("notify",exact=True).is_visible()
        page.screenshot(path=str(root/"OMINUS-0.16-Explain-Light.png"))
        page.locator(".finding-row .button").first.click()
        assert page.locator(".line.highlight").count()==1 and "shell=True" in page.locator(".line.highlight").inner_text()
        assert page.get_by_text("Source-anchored finding",exact=True).is_visible()
        page.screenshot(path=str(root/"OMINUS-0.16-Finding.png"))
        page.get_by_role("button",name="Control",exact=True).click()
        assert page.get_by_text("Different review evidence",exact=True).is_visible()
        page.get_by_role("button",name="Evidence",exact=True).last.click()
        with page.expect_download() as d:page.get_by_role("button",name="Export review observation").click()
        data=json.loads(d.value.path().read_text());assert data["state"]=="stale_review"
        # Real keyboard search crosses sessions and review files.
        page.keyboard.press("Control+k");page.get_by_role("textbox",name="Search sessions, operations and files").fill("inventory.py");page.screenshot(path=str(root/"OMINUS-0.16-Command.png"))
        assert page.locator(".result").count()==1
        page.keyboard.press("Enter")
        assert page.get_by_role("heading",name="Inventory release / governed work",exact=True).is_visible()
        assert page.locator(".file-row.active").count()==1
        page.get_by_role("button",name="Activity",exact=True).click()
        page.screenshot(path=str(root/"OMINUS-0.16-Activity-Light.png"))
        page.get_by_role("button",name="Consumer verified",exact=True).click()
        assert page.get_by_role("heading",name="Recorded consumer verification",exact=True).is_visible()
        page.screenshot(path=str(root/"OMINUS-0.16-Verification.png"))
        page.reload();assert page.locator("html").get_attribute("data-theme")=="light"
        # New mobile page has no inspector until an event is selected.
        mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,reduced_motion="reduce")
        mobile.on("pageerror",lambda e:errors.append(str(e)));mobile.goto((root/"OMINUS-0.16-Console.html").as_uri())
        assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not mobile.locator("#inspector").is_visible()
        mobile.screenshot(path=str(root/"OMINUS-0.16-Mobile.png"))
        mobile.get_by_role("button",name="Open navigation").click();mobile.get_by_role("button",name="Invoice validation",exact=False).click()
        mobile.locator(".event-row").first.click()
        assert mobile.locator("#inspector").is_visible()
        assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors,errors
        browser.close()
    print("Console browser PASS: scrub, event/operation inspection, multi-session navigation, integrated Explain/control, exact exports, keyboard search, theme persistence and mobile.")
if __name__=="__main__":main(sys.argv[1])
