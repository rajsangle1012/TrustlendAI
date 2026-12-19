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
        x.set_default_timeout(3500)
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

    nextstep("Video")
    assert x.locator("[type=file]").count() == 0
    x.set_default_timeout(15000)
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
    res = x.request.get(url + "/api/evidence/profile").json()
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
    b.close()
    print("PASS simulated device and OCR location")


with sync_playwright() as p:
    check(p)
