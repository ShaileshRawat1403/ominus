"""Real graph editing, run snapshot drift, export and independent historical fork."""
import hashlib,json,os,pathlib,subprocess,sys
from playwright.sync_api import sync_playwright,expect
ROOT=pathlib.Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ["CHROMIUM"],args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1440,"height":960},accept_downloads=True)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("http://127.0.0.1:8791")
    expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
    page.get_by_role("tab",name="Workflow").click()
    # A real fork/join DAG: prepare -> validate and archive -> publish.
    page.get_by_role("button",name="Add operation").click()
    page.get_by_label("Operation ID",exact=True).fill("archive")
    page.get_by_label("Input · value",exact=True).fill("archive-event")
    page.locator("#validate-draft").click()
    expect(page.locator("#draft-status")).to_contain_text("Unsaved changes")
    page.locator(".map-node[data-task=publish]").click()
    page.get_by_label("Depends on archive",exact=True).check()
    expect(page.locator(".map-node")).to_have_count(4)
    expect(page.locator(".wire")).to_have_count(4)
    # Explicit cycle rejected by native Blood, not by our frontend projection.
    page.locator(".map-node[data-task=prepare]").click()
    page.get_by_label("Depends on publish",exact=True).check()
    expect(page.get_by_text("Graph unavailable:",exact=False)).to_be_visible()
    page.locator("#validate-draft").click()
    expect(page.locator(".notice.red")).to_be_visible()
    page.get_by_label("Depends on publish",exact=True).uncheck()
    page.locator("#save-draft").click()
    expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
    expect(page.locator(".map-node[data-task=archive] .node-number")).to_have_text("02")
    page.locator(".map-node[data-task=publish]").click()
    page.locator("#view").evaluate("e=>e.scrollTop=0");page.wait_for_timeout(250)
    page.screenshot(path=str(ROOT/"evidence"/"studio-06-map.png"),animations="disabled")
    page.get_by_role("button",name="Zoom in",exact=True).click()
    expect(page.locator(".graph-actions .hint")).to_have_text("110%")
    page.get_by_role("button",name="Fit dependency map").click()
    page.locator("#run-draft").click();page.locator("#test-modes summary").click();page.get_by_label("Lost acknowledgement").check();page.locator("#confirm-run").click()
    expect(page.locator(".run-heading")).to_contain_text("needs reconciliation",timeout=15000)
    page.get_by_role("tab",name="Trajectory").click()
    expect(page.locator(".map-node.uncertain")).to_have_count(1)
    page.locator("#view").evaluate("e=>e.scrollTop=0");page.wait_for_timeout(250)
    page.screenshot(path=str(ROOT/"evidence"/"studio-06-blocked.png"),animations="disabled")
    page.get_by_role("button",name="Verify receipt & resume").click()
    expect(page.locator(".run-heading")).to_contain_text("4 / 4 operations settled",timeout=15000)
    expect(page.locator(".map-node.settled")).to_have_count(4)
    expect(page.get_by_text("Matches current",exact=True)).to_be_visible()
    # Change the original AFTER execution; historical input remains intact.
    page.get_by_role("button",name="Open workflow",exact=True).click()
    expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
    page.get_by_role("tab",name="Workflow").click()
    page.locator(".map-node[data-task=archive]").click()
    page.get_by_label("Input · value",exact=True).fill("new declaration")
    page.locator("#save-draft").click()
    expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
    page.locator("#run-nav").get_by_text("Durable receipt workflow",exact=True).click()
    page.get_by_role("tab",name="Trajectory").click()
    expect(page.get_by_text("Configuration changed",exact=True)).to_be_visible()
    page.get_by_text("1 change since this run",exact=True).click()
    expect(page.locator(".snapshot-change")).to_contain_text("archive")
    expect(page.locator(".snapshot-change")).to_contain_text("payload")
    page.locator("#view").evaluate("e=>e.scrollTop=0");page.wait_for_timeout(250)
    page.screenshot(path=str(ROOT/"evidence"/"studio-06-drift.png"),animations="disabled")
    with page.expect_download() as download:
        page.get_by_role("button",name="Export evidence").click()
    evidence=json.loads(pathlib.Path(download.value.path()).read_text())
    snap=evidence["snapshot"]
    assert snap["hash_verified"] and hashlib.sha256(snap["source_json"].encode()).hexdigest()==snap["sha256"]
    assert "archive-event" in snap["source_json"] and "new declaration" not in snap["source_json"]
    assert len(evidence["journal"]["records"])==9
    page.get_by_role("button",name="Fork snapshot").click()
    expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
    expect(page.locator(".lineage")).to_contain_text(evidence["id"][:8])
    expect(page.locator("#run-nav .navrow")).to_have_count(1)
    page.get_by_role("tab",name="Workflow").click()
    page.locator(".map-node[data-task=archive]").click()
    expect(page.get_by_label("Input · value",exact=True)).to_have_value("archive-event")
    page.locator("#view").evaluate("e=>e.scrollTop=0");page.wait_for_timeout(250)
    page.screenshot(path=str(ROOT/"evidence"/"studio-06-fork.png"),animations="disabled")
    page.reload()
    expect(page.locator("#workflow-nav .navrow")).to_have_count(2)
    # Workflow packs cross application boundaries as data, never install code
    # or import a journal. Export the recovered historical fork and import an
    # independently editable copy, including the exact profile and contracts.
    page.locator("#workflow-nav .navrow").filter(has_text="fork").click()
    expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
    with page.expect_download() as download:
        page.get_by_role("button",name="Export pack").click()
    pack=json.loads(pathlib.Path(download.value.path()).read_text())
    assert pack["format"]=="ominus-workflow-pack-v1" and len(pack["tasks"])==4
    assert set(pack)=={"format","name","profile_name","profile","tasks","contracts"}
    sys.path.insert(0,str(ROOT/"sdk/python"))
    from ominus import Runtime,workflow_from_pack
    python_plan=Runtime(ROOT/"bin/ominus").plan(workflow_from_pack(pack,"portable-proof"))
    js_code="""import {Runtime,workflowFromPack} from './sdk/javascript/ominus.mjs';
        let raw='';for await(const chunk of process.stdin)raw+=chunk;
        console.log(JSON.stringify(new Runtime('./bin/ominus').plan(workflowFromPack(JSON.parse(raw),'portable-proof'))));"""
    js_plan=json.loads(subprocess.check_output(["node","--input-type=module","-e",js_code],cwd=ROOT,input=json.dumps(pack),text=True))
    assert python_plan==js_plan and python_plan["ok"]
    assert [r["task"] for r in python_plan["requests"]]==["prepare","archive","validate","publish"]
    pack["name"]="Portable imported workflow"
    pack["profile_name"]="Imported independent profile"
    page.once("dialog",lambda d:d.accept())
    page.locator("#import-file").set_input_files({"name":"workflow.json","mimeType":"application/json","buffer":json.dumps(pack).encode()})
    expect(page.locator("h1")).to_have_text("Portable imported workflow")
    expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
    expect(page.locator("#workflow-nav .navrow")).to_have_count(3)
    expect(page.locator("#run-nav .navrow")).to_have_count(1)
    expect(page.locator(".map-node")).to_have_count(4)
    page.get_by_role("tab",name="Workflow").click()
    page.locator(".map-node[data-task=archive]").click()
    expect(page.get_by_label("Input · value",exact=True)).to_have_value("archive-event")
    # Malformed native composition never creates any saved records.
    pack["name"]="Invalid pack"
    pack["profile"]["plugins"].append(pack["profile"]["plugins"][0])
    page.once("dialog",lambda d:d.accept())
    page.locator("#import-file").set_input_files({"name":"invalid.json","mimeType":"application/json","buffer":json.dumps(pack).encode()})
    expect(page.locator("#toast")).to_contain_text("native composition rejected")
    expect(page.locator("#workflow-nav .navrow")).to_have_count(3)
    page.reload()
    expect(page.locator("#workflow-nav .navrow")).to_have_count(3)
    assert not errors,errors
    browser.close()
print("Map/snapshot browser PASS: branch/join, native cycle refusal, 4-effect lost-ack recovery, drift, digest-verified export, historical fork, validated portable import/export without effects.")
