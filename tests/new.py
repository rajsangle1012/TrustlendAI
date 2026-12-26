from pathlib import Path
from playwright.sync_api import sync_playwright
import time

url = "http://127.0.0.1:8102"


def check(p):
    b = p.chromium.launch(
        args=["--use-fake-device-for-media-stream"],
        executable_path=__import__("os").getenv("CHROME_BIN"),
    )

    def page(name):
        x = b.new_page(
            permissions=["camera", "geolocation"],
            geolocation=dict(latitude=19.2183, longitude=72.9781, accuracy=12),
        )
        x.set_default_timeout(10000)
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
        x.get_by_text("I'm a " + ("Borrower" if name.startswith("Asha") else "Lender")).click()
        x.wait_for_selector("[name=phone]")
        assert x.evaluate("fetch('/api/state').then(r=>r.json())")["profile"] == {}
        for field in ["phone","businessName","businessAddress","businessAge"]:
            assert not x.locator('[name='+field+']').input_value()
        assert not x.get_by_text("Fill sample details",exact=False).is_visible()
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
    for i, name in enumerate(["Identity.jpg", "Aadhaar.pdf"]):
        pick=x.locator("[type=file]").nth(i)
        assert pick.is_visible()
        pick.set_input_files(str(Path.cwd() / "samples" / name))
        x.locator(".upload").nth(i).locator("a").wait_for()
    x.locator("section.assessment strong").first.wait_for(timeout=30000)
    print("AFTER KYC",x.locator("section.assessment strong").first.inner_text())
    nextstep("Business KYC")
    x.locator("[type=file]").nth(0).set_input_files(
        str(Path(__file__).resolve().parents[1] / "samples/Address.jpg")
    )
    x.locator(".upload").nth(0).locator("a").wait_for()
    nextstep("Bank")
    for s in x.locator("select").all():
        s.select_option(index=1)
    fill("accountHolder", "Asha")
    fill("accountLast4", "1234")
    x.check("input[type=checkbox]")

    x.locator("[type=file]").first.set_input_files(str(Path.cwd()/"samples/Statement.pdf"))
    x.locator(".upload a").first.wait_for()
    x.locator("section.assessment").filter(has_text="/100").first.wait_for(timeout=20000)
    print("BANK",x.locator("section.assessment").first.inner_text())
    nextstep("Video")
    assert x.locator("[type=file]").count() == 0
    x.set_default_timeout(60000)
    # Simulated video source, real browser JPEG/MediaRecorder encoding.
    x.evaluate("""() => {
      navigator.mediaDevices.getUserMedia=async()=>{
        const canvas=document.createElement('canvas')
        canvas.width=640;canvas.height=360
        const ctx=canvas.getContext('2d')
        function draw(){ctx.fillStyle='white';ctx.fillRect(0,0,640,360);ctx.fillStyle='black';ctx.font='38px Arial';ctx.fillText("Sample Tools",80,150);ctx.fillRect(Date.now()%500,240,40,40)}
        draw();setInterval(draw,100)
        return canvas.captureStream(10)
      }
    }""")
    x.check("input[type=checkbox]")
    for mode in ["Business photo", "Business video", "Selfie video"]:
        x.get_by_text(mode, exact=True).click()
        x.get_by_text("Open camera").click()
        if mode == "Business photo":
            x.get_by_text("Take photo").click()
        else:
            x.get_by_text("Record clip").click()
            x.get_by_text("Stop & save").wait_for()
            x.wait_for_timeout(1300)
            x.get_by_text("Stop & save").click()
        x.get_by_text("Saved. Continue", exact=False).wait_for()
    x.click("form .primary")
    x.wait_for_url("**/borrower-dashboard")
    x.locator(".labHero").wait_for()
    res = x.evaluate("fetch('/api/evidence/profile').then(r=>r.json())")
    print([f for f in res["checks"] if "location" in f["title"].lower()])
    print([f for f in res["facts"] if f["key"] == "businessAddress"])
    assert (
        len(
            [
                v
                for v in res["checks"]
                if "location" in v["title"] and v["status"] == "Match"
            ]
        )
        == 2
    )
    assert any(f["key"]=="panLast4" and f["value"]=="111A" for f in res['facts'])
    profile=x.evaluate("fetch('/api/state').then(r=>r.json())")["profile"]
    assert len(profile["files"])==7
    assert x.evaluate("data=>fetch('/api/loans',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}).then(r=>r.ok)",{"amount":450000,"months":12,"rate":10,"purpose":"Equipment","lenders":["TrustLend Demo Bank"]})
    assert len(x.evaluate("fetch('/api/state').then(r=>r.json())")["loans"])==1
    x.reload()
    x.wait_for_selector("a.line")
    x.get_by_text("Private case code",exact=False).first.click()
    code=x.locator("details code").first.inner_text()
    loan=x.evaluate("fetch('/api/state').then(r=>r.json())")["loans"][0]
    key=loan["id"]
    print("Submitted",key,loan["assessment"]["readiness"],loan["assessment"]["risk"])
    def signout(t):
        t.get_by_text("Sign out").click()
        t.wait_for_selector("[name=email]")
    def login(t,n):
        t.fill("[name=email]",f"lender{n}@trustlend.test")
        t.fill("[name=password]","ReviewDemo8!")
        t.click("form .primary")
        t.wait_for_selector(".record")
    signout(x)
    for n in [2,3,4,1]:
        login(x,n)
        assert x.locator(".record").count()==(16 if n==1 else 15)
        assert (key in x.locator('body').inner_text())==(n==1)
        if n!=1:signout(x)
    x.locator(".record").filter(has_text=key).click()
    x.get_by_role("button", name="Evidence", exact=True).click()
    x.wait_for_selector(".labHero")
    x.get_by_role("button", name="Overview", exact=True).click()
    print("Lender 1",x.locator(".assessment").first.inner_text()[:240])
    y=b.new_page()
    y.goto(url+"/login")
    login(y,1)
    assert y.locator(".record").count()==15
    assert y.evaluate("key=>fetch('/api/evidence/'+key).then(r=>r.status)",key)==403
    assert y.evaluate("id=>fetch('/api/file/'+id).then(r=>r.status)",profile["files"]["panFile"]["id"])==403
    y.fill('[aria-label="Case code"]',code)
    y.get_by_text("Open in queue").click()
    y.locator(".record").filter(has_text=key).wait_for(timeout=5000)
    print("PASS live scores, submission, isolation, lender dashboard and case code")
    b.close()
with sync_playwright() as p:check(p)
