import os
from playwright.sync_api import sync_playwright

url = "http://127.0.0.1:8102"
with sync_playwright() as playwright:
    b = playwright.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
    x = b.new_page(viewport=dict(width=1360, height=950))
    x.set_default_timeout(25000)
    x.on("pageerror", lambda e: print("ERROR", e))
    x.goto(url)
    x.click(".demo")
    x.click("a.record")
    x.locator(".labHero").wait_for()
    assert "Thane" in x.locator(".labBody").inner_text()
    x.locator(".signal .refs button").first.click()
    assert "Thane" in x.locator("dialog pre").inner_text()
    x.keyboard.press("Escape")
    x.locator(".switch").get_by_text("Cash flow").click()
    assert "6,000" in x.locator(".labBody").inner_text()
    x.get_by_text("Sources", exact=True).click()
    assert x.locator(".sources button").count() == 8
    x.click(".launcher")
    x.get_by_text("Flags", exact=True).click()
    x.locator(".messages .refs button").first.wait_for()
    assert "Thane" in x.locator(".messages").inner_text()
    x.locator(".messages .refs button").first.click()
    x.locator("dialog[open]").wait_for()
    x.keyboard.press("Escape")
    x.set_viewport_size(dict(width=375, height=820))
    assert x.evaluate("document.documentElement.scrollWidth<=375")
    k = x.url.split("/")[-1]
    y = b.new_page()
    y.request.post(url + "/api/showcase")
    assert y.request.get(url + "/api/evidence/" + k).status == 403
    assert y.request.post(url + "/api/ask/" + k, data=dict(text="Name")).status == 403
    print(
        "PASS: findings, source links, flow, 8 pages and frames, chat citations, mobile width, cross-case denial"
    )
    b.close()
