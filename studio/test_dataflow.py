"""Exercise an independent application host through Studio's actual browser UI."""
import json,os,pathlib,sqlite3,subprocess as sp,sys,tempfile,time,uuid
from playwright.sync_api import sync_playwright,expect
ROOT=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="ominus08-") as tmp:
    root=pathlib.Path(tmp);instance=uuid.uuid4().hex
    artifact_data=root/"artifacts";studio_data=root/"studio";config=root/"hosts.json"
    cfg={"schema":1,"hosts":[{"id":"notebook","name":"Artifact notebook","instance":instance,"argv":[sys.executable,str(ROOT/"sdk/host_bridge/artifact_host.py"),"--data",str(artifact_data),"--test-drop-ticket-one"],"bindings":[{"provider":"artifact-notebook","revision":"1","service":"artifact@1","verb":"publish","effect":"artifact.write","contract_id":"artifact-pack@1"}]}]}
    config.write_text(json.dumps(cfg));config.chmod(0o600)
    processes=[];artifact_data.mkdir(mode=0o700);identity=artifact_data/"instance-id";identity.write_text(instance)
    unavailable=root/"offline"
    server=sp.Popen([sys.executable,str(ROOT/"studio/server.py"),"--data",str(studio_data),"--port","8791","--host-registry",str(config)],stdout=sp.PIPE,stderr=sp.PIPE,text=True);processes.append(server)
    try:
        assert "OMINUS Studio" in server.stdout.readline(),server.stderr.read()
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ["CHROMIUM"],args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1440,"height":980})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto("http://127.0.0.1:8791")
            expect(page.locator("#draft-status")).to_contain_text("Preflight passed")
            page.locator("button[data-nav=settings]").click()
            page.locator("button[data-nav=hosts]").click()
            expect(page.get_by_text("2 ready hosts",exact=True)).to_be_visible()
            page.get_by_role("button",name="Artifact notebook",exact=False).click()
            expect(page.locator("#inspect-content")).to_contain_text("artifact@1 / publish")
            page.screenshot(path=str(ROOT/"evidence/studio-08-hosts.png"),animations="disabled")
            page.get_by_role("button",name="Import receipt chain").click()
            expect(page.locator("h1")).to_have_text("Verified receipt chain")
            expect(page.locator("#draft-status")).to_contain_text("all hosts ready")
            expect(page.locator("#run-draft")).to_be_enabled()
            expect(page.get_by_role("tab",name="Session")).to_have_attribute("aria-selected","true")
            expect(page.locator(".session-intro")).to_contain_text("Prepare your run")
            expect(page.locator("#main-grid")).to_have_class("main-grid inspector-closed")
            page.wait_for_timeout(4000)
            page.screenshot(path=str(ROOT/"evidence/studio-08-session.png"),animations="disabled")
            page.get_by_role("tab",name="Host bindings").click()
            expect(page.get_by_text("3 of 3 operations ready")).to_be_visible()
            expect(page.locator(".binding-row")).to_have_count(3)
            page.locator(".binding-row").first.click()
            expect(page.locator("#inspect-content")).to_contain_text("Artifact notebook")
            page.wait_for_timeout(4000);page.screenshot(path=str(ROOT/"evidence/studio-08-bindings.png"),animations="disabled")
            page.get_by_role("tab",name="Host bindings").focus();page.keyboard.press("ArrowLeft")
            expect(page.get_by_role("tab",name="Workflow")).to_have_attribute("aria-selected","true")
            expect(page.locator(".map-node")).to_have_count(3)
            # Keyboard-resize persists; graph remains accessible.
            old=int(page.locator("#resize-nav").get_attribute("aria-valuenow"))
            page.locator("#resize-nav").focus();page.keyboard.press("ArrowRight")
            expect(page.locator("#resize-nav")).to_have_attribute("aria-valuenow",str(old+12))
            page.keyboard.press("ArrowLeft")
            page.locator(".map-node[data-task=audit-publication]").click()
            expect(page.get_by_label("Source · value")).to_have_value('["publish-note","receipt"]')
            # Switch to a literal, then back to the typed upstream receipt.
            page.get_by_label("Source · value").select_option("literal")
            expect(page.get_by_label("Input · value")).to_be_visible()
            page.get_by_label("Source · value").select_option('["publish-note","receipt"]')
            page.locator("#save-draft").click()
            expect(page.locator("#draft-status")).to_contain_text("all hosts ready")
            expect(page.locator(".data-wire")).to_have_count(2)
            page.locator("#view").evaluate("el=>el.scrollTop=0")
            page.screenshot(path=str(ROOT/"evidence/studio-08-workflow.png"),animations="disabled")
            # Offline is not falsely ready; no launch until a real health probe passes.
            artifact_data.rename(unavailable);page.locator("#validate-draft").click()
            expect(page.locator("#draft-status")).to_contain_text("host unavailable")
            expect(page.locator("#run-draft")).to_be_disabled()
            unavailable.rename(artifact_data);page.locator("#validate-draft").click()
            expect(page.locator("#draft-status")).to_contain_text("all hosts ready")
            page.locator("#run-draft").click();page.get_by_label("Normal execution").check();page.locator("#confirm-run").click()
            expect(page.locator(".run-heading")).to_contain_text("needs reconciliation",timeout=15000)
            expect(page.get_by_role("tab",name="Outcome")).to_have_attribute("aria-selected","true")
            expect(page.locator(".outcome-title")).to_contain_text("Waiting for verification")
            page.wait_for_timeout(4000)
            page.screenshot(path=str(ROOT/"evidence/studio-08-session-blocked.png"),animations="disabled")
            page.get_by_role("tab",name="Trajectory").click()
            expect(page.locator(".map-node.uncertain")).to_have_count(1)
            expect(page.locator(".timeline")).to_contain_text("host response lost or invalid; do not retry the effect")
            records=list(artifact_data.glob("*.json"));assert len(records)==1
            record=json.loads(records[0].read_text());assert record["artifact"]["content"].startswith("This notebook entry")
            runid=record["request"]["run_id"];run_dir=studio_data/"runs"/runid
            assert not (run_dir/"receipt.sqlite").exists()
            # Restart with wrong instance: verification cannot substitute host.
            identity.write_text(uuid.uuid4().hex)
            page.get_by_role("button",name="Verify receipt & resume").click()
            expect(page.locator("#toast")).to_contain_text("pinned hosts unavailable")
            assert len(list(artifact_data.glob("*.json")))==1
            identity.write_text(instance)
            page.get_by_role("button",name="Verify receipt & resume").click()
            expect(page.locator(".run-heading")).to_contain_text("3 / 3 operations settled",timeout=15000)
            expect(page.locator(".map-node.settled")).to_have_count(3)
            all_artifacts=[json.loads(x.read_text()) for x in artifact_data.glob("*.json")]
            assert len(all_artifacts)==2 and {r["request"]["ticket"] for r in all_artifacts}=={1,3}
            journal=json.loads((run_dir/"run.journal").read_text())
            by_ticket={rec["request"]["ticket"]:rec for rec in journal["records"] if rec.get("settlement") and rec["settlement"]["outcome"]=="ok"}
            first_receipt=json.loads(by_ticket[1]["settlement"]["observed"])["receipt"]
            with sqlite3.connect(run_dir/"receipt.sqlite") as db:
                rows=db.execute("select ticket,payload from receipts").fetchall()
                assert len(rows)==1 and rows[0][0]==2 and json.loads(rows[0][1])=={"value":first_receipt}
            archived=next(a for a in all_artifacts if a["request"]["ticket"]==3)
            assert archived["artifact"]["content"]=="sqlite:2"
            assert json.loads(by_ticket[2]["request"]["payload"])=={"value":first_receipt}
            assert json.loads(by_ticket[3]["request"]["payload"])=={"value":"sqlite:2"}
            page.locator(".map-node[data-task=audit-publication]").click()
            expect(page.locator("#inspect-content")).to_contain_text("Resolved input")
            expect(page.locator("#inspect-content")).to_contain_text(first_receipt)
            expect(page.locator(".source-link")).to_have_count(1)
            page.locator("#view").evaluate("el=>el.scrollTop=0")
            page.wait_for_timeout(4000)
            page.screenshot(path=str(ROOT/"evidence/studio-08-provenance.png"),animations="disabled")
            page.locator(".source-link").click()
            expect(page.locator("#inspect-content h3")).to_have_text("publish-note")
            page.get_by_role("tab",name="Outcome").click()
            expect(page.locator(".outcome-title")).to_contain_text("Run completed")
            expect(page.locator(".outcome-row")).to_have_count(3)
            expect(page.locator(".outcome-row").nth(1)).to_contain_text("sqlite:2")
            page.wait_for_timeout(4000)
            page.screenshot(path=str(ROOT/"evidence/studio-08-outcome.png"),animations="disabled")
            page.get_by_role("tab",name="Trajectory").click()
            page.locator(".map-node[data-task=publish-note]").click()
            expect(page.locator("#inspect-content")).to_contain_text("Pinned application host")
            expect(page.locator("#inspect-content")).to_contain_text("Artifact notebook")
            page.locator("#view").evaluate("el=>el.scrollTop=0")
            page.wait_for_timeout(4000)
            page.screenshot(path=str(ROOT/"evidence/studio-08-recovered.png"),animations="disabled")
            # Mobile layout uses top-to-bottom graph rather than clipped desktop canvas.
            mobile=browser.new_page(viewport={"width":390,"height":900},is_mobile=True,device_scale_factor=1)
            mobile.goto("http://127.0.0.1:8791")
            expect(mobile.locator("#draft-status")).to_contain_text("Preflight passed")
            mobile.locator("#open-side").click()
            mobile.locator("#workflow-nav").get_by_text("Verified receipt chain",exact=True).click()
            expect(mobile.locator("#draft-status")).to_contain_text("all hosts ready")
            mobile.get_by_role("tab",name="Workflow").click()
            points=mobile.locator(".map-node").evaluate_all("ns=>ns.map(n=>({x:n.offsetLeft,y:n.offsetTop}))")
            assert len(set(p["x"] for p in points))==1 and len(set(p["y"] for p in points))==3
            assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
            mobile.screenshot(path=str(ROOT/"evidence/studio-08-mobile.png"),animations="disabled")
            assert not errors,errors
            browser.close()
    finally:
        for proc in reversed(processes):
            if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
print("Studio dataflow PASS: native typed links, real adapter exits after commit, verified artifact receipt becomes exact SQLite input; SQLite receipt becomes notebook content; provenance inspection and mobile graph.")
