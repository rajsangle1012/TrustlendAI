from playwright.sync_api import sync_playwright
import time

url = "http://127.0.0.1:8102"


def check(p):
    b = p.chromium.launch(executable_path=__import__("os").getenv("CHROME_BIN"))

    def page(name):
        x = b.new_page()
        x.set_default_timeout(18000)
        x.on("pageerror", lambda e: print("err", e))
        x.on(
            "response",
            lambda r: (
                print(r.status, r.url) if r.status >= 400 and r.status != 401 else None
            ),
        )
        x.goto(url + "/register")
        for k, v in dict(
            name=name, email=name + "@demo.test", password="testing123"
        ).items():
            x.fill("[name=" + k + "]", v)
        x.click("form button")
        x.get_by_text("I'm a " + ("Borrower" if name == "Asha" else "Lender")).click()
        x.wait_for_selector("[name=phone]")
        x.fill("[name=phone]", "9876543210")
        return x

    x = page("Asha")

    def fill(k, v):
        x.fill("[name=" + k + "]", v)

    def nextstep(title):
        x.click("form .primary")
        x.locator("form h2").filter(has_text=title).wait_for()

    def file(i):
        x.locator("[type=file]").nth(i).set_input_files(
            dict(name="doc.pdf", mimeType="application/pdf", buffer=b"%PDF-1.4 dummy")
        )
        x.locator(".upload").nth(i).locator("a").wait_for()

    fill("businessName", "Sample Tools")
    fill("businessAddress", "Mumbai")
    fill("businessAge", "4")
    for s in x.locator("select").all():
        s.select_option(index=1)
    nextstep("Identity")
    x.reload()
    fill("panLast4", "111A")
    fill("aadhaarLast4", "1234")
    file(0)
    file(1)
    nextstep("Business KYC")
    file(0)
    nextstep("Bank")
    for s in x.locator("select").all():
        s.select_option(index=1)
    fill("accountHolder", "Asha")
    fill("accountLast4", "1234")
    x.check("input[type=checkbox]")
    nextstep("Video")
    x.click("form .primary")
    x.click('a[href="/new-application"]')
    fill("amount", "450000")
    fill("rate", "11")
    for s in x.locator("select").all():
        s.select_option(index=1)
    for s in x.locator("input[type=checkbox]").all()[:2]:
        s.check()
    x.click("form .primary")
    x.get_by_text("Submit application").click()
    x.wait_for_selector("a.line")
    print("Requests", x.locator("a.line").count())

    def officer(n):
        y = b.new_page()
        y.set_default_timeout(16000)
        y.on("dialog", lambda d: d.accept())
        y.goto(url + "/login")
        y.fill("[name=email]", f"lender{n}@trustlend.test")
        y.fill("[name=password]", "ReviewDemo8!")
        y.click("form .primary")
        y.wait_for_selector(".record")
        y.set_viewport_size(dict(width=375, height=812))
        assert y.evaluate("document.documentElement.scrollWidth<=375")
        y.set_viewport_size(dict(width=1360, height=910))
        y.fill("[aria-label=Search]", "Sample Tools")
        return y

    y = officer(1)
    y.click("a.record")
    y.select_option("[name=status]", label="Request documents")
    y.fill("[name=note]", "Need a statement")
    y.get_by_text("Save decision").click()
    y.get_by_text("Need a statement").wait_for()
    x.reload()
    x.locator("a.line").filter(has_text="Request documents").click()
    x.fill("textarea", "Here it is")
    file(0)
    x.get_by_text("Resubmit", exact=True).click()
    x.get_by_text("Here it is").wait_for()
    y.reload()
    y.select_option("[name=status]", label="Approved")
    y.fill("[name=note]", "Reviewed")
    y.get_by_text("Save decision").click()
    y.get_by_text("Reviewed", exact=True).wait_for()
    z = officer(2)
    z.locator("a.record").filter(has_text="Submitted").wait_for()
    w = officer(3)
    f = y.locator('a[href^="/api/file"]').first.get_attribute("href")
    assert w.request.get(url + f).status == 403
    assert y.request.get(url + f).status == 200
    assert w.locator("a.record").count() == 0
    x.reload()
    x.get_by_text("Reviewed", exact=True).wait_for()
    x.click(".launcher")
    x.get_by_text("Next steps", exact=True).click()
    x.click(".launcher")
    x.get_by_text("Sign out").click()
    x.wait_for_url("**/login")
    fill("email", "Asha@demo.test")
    fill("password", "testing123")
    x.click("form button")
    x.wait_for_url("**/borrower-dashboard")
    x.locator("a.line").filter(has_text="Approved").wait_for()
    print("PASS")
    b.close()


with sync_playwright() as p:
    check(p)
