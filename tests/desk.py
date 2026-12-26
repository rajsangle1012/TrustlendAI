from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=__import__("os").getenv("CHROME_BIN"))
    x = b.new_page(viewport={"width": 1380, "height": 960}, device_scale_factor=0.7)
    x.set_default_timeout(8000)
    x.on("pageerror", lambda e: print("JS", e, flush=True))
    x.goto("http://127.0.0.1:8102/login")
    x.wait_for_selector(".try")
    x.get_by_text("Lender", exact=True).click()
    x.click("form .primary")
    x.wait_for_selector(".record")
    assert x.locator(".record").count() == 15
    x.locator(".routecell.Red").click()
    assert x.locator(".record").count() == 1
    x.click(".launcher")
    x.get_by_text("Site visits", exact=True).click()
    x.get_by_text("TL-1003 ↗", exact=True).click()
    x.get_by_role("button",name="Evidence",exact=True).click()
    x.wait_for_selector(".labHero")
    x.get_by_role("button",name="Staff notes",exact=True).click()
    x.select_option('[aria-label="Staff action"]', "Flag")
    x.fill('[aria-label="Private note"]', "Confirm whether address changed")
    x.get_by_text("Save staff entry").click()
    x.get_by_text("Resolve all open staff flags before approval.").wait_for()
    assert x.locator("select[name=status]").evaluate(
        "s=>[...s.options].find(o=>o.value==='Approved').disabled"
    )
    x.select_option('[aria-label="Staff action"]', index=2)
    x.fill('[aria-label="Private note"]', "Clarified")
    x.get_by_text("Save staff entry").click()
    x.get_by_text("Clarified", exact=True).wait_for()
    x.click(".launcher")
    x.get_by_text("Scores", exact=True).click()
    x.locator(".messages").get_by_text("Cash-flow risk", exact=False).wait_for()
    x.click(".launcher")
    x.set_viewport_size({"width": 375, "height": 812})
    assert x.evaluate("document.documentElement.scrollWidth<=375")
    print("PASS STAFF UI")
