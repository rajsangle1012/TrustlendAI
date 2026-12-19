"""Recreate the bundled synthetic demo in a disposable database only."""

from pathlib import Path
import os, tempfile, secrets, csv, json, datetime as dt, shutil
import cv2, numpy as np, pymupdf
from assessment import assess
from intelligence import report
from extract import extract


def pdf(title, lines):
    doc = pymupdf.open()
    page = doc.new_page(width=620, height=570)
    page.draw_rect((0, 0, 620, 100), fill=(0.04, 0.17, 0.22))
    page.insert_text(
        (32, 38),
        "TRUSTLEND    /    FICTIONAL RECORD    /    TRAINING ONLY",
        fontsize=11,
        color=(0.45, 0.9, 0.83),
    )
    page.insert_text((32, 77), title, fontsize=22, color=(1, 1, 1))
    for i, line in enumerate(lines):
        page.insert_text((32, 148 + i * 39), line, fontsize=14)
    page.insert_text(
        (32, 536),
        "SAMPLE ONLY     /     No official, legal or financial validity",
        fontsize=12,
    )
    return doc.tobytes(deflate=True)


def frame(title, i):
    x = np.full((270, 480, 3), (60, 43, 14), dtype=np.uint8)
    cv2.putText(x, "SIMULATION", (30, 62), 0, 0.72, (171, 222, 72), 2)
    cv2.putText(x, title, (30, 140), 0, 0.85, (240, 240, 240), 2)
    cv2.rectangle(x, (30, 210), (65 + i * 14, 218), (171, 222, 72), -1)
    return x


def build(folder):
    os.environ["TL_DB"] = str(Path(folder) / "temp.db")
    import main

    db = main.connect()
    credentials = []

    def account(email, name, role, bank, p, case):
        salt = secrets.token_hex(12)
        pwd = "ReviewDemo8!" if role == "lender" else "BorrowDemo8!"
        credentials.append([role, email, pwd, name, bank or p["businessName"], case])
        return db.execute(
            "INSERT INTO users(email,secret,name,role,bank,profile) VALUES(?,?,?,?,?,?)",
            (
                email,
                salt + ":" + main.digest(pwd, salt),
                name,
                role,
                bank,
                json.dumps(p),
            ),
        ).lastrowid

    media = {
        "businessPhoto": (
            "image/jpeg",
            cv2.imencode(".jpg", frame("Premises photo", 9))[1].tobytes(),
        )
    }
    for kind, name in [
        ("businessVideo", "Site clip"),
        ("selfieVideo", "Selfie placeholder"),
    ]:
        path = str(Path(folder) / (kind + ".webm"))
        v = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"VP80"), 12, (480, 270))
        for n in range(26):
            v.write(frame(name, n))
        v.release()
        media[kind] = ("video/webm", Path(path).read_bytes())
    cached = {k: json.dumps(extract(data, m)) for k, (m, data) in media.items()}
    first = "Asha Neel Riya Kabir Kavya Raj Isha Sahil Priya Dev Aditi Nisha Ravi Arjun Maya".split()
    last = ["Kulkarni", "Mehta", "Joshi", "Naik"]
    companies = [
        "Loom",
        "Forge",
        "Grain",
        "Leaf",
        "Alloy",
        "Thread",
        "Spice",
        "River",
        "Stone",
        "Copper",
        "Bloom",
        "Ink",
        "Glass",
        "Cedar",
        "Flour",
    ]
    industries = [
        "Textiles",
        "Tools",
        "Foods",
        "Papers",
        "Metals",
        "Apparel",
        "Exports",
        "Logistics",
        "Ceramics",
        "Components",
        "Florals",
        "Printworks",
        "Packaging",
        "Furniture",
        "Bakery",
    ]
    for b, bank in enumerate(main.banks):
        manager = ["Mira Nair", "Arun Patil", "Tanvi Shah", "Nikhil Rao"][b]
        email = f"lender{b+1}@trustlend.test"
        account(
            email,
            manager,
            "lender",
            bank,
            dict(
                bankName=bank,
                employeeId="CR-10" + str(b),
                email=email,
                fullName=manager,
                phone="0000000000",
                designation="Credit manager",
                department="Credit",
                branchName="Mumbai",
                branchAddress="Demo branch",
                completed=True,
            ),
            "15 requests",
        )
        for j in range(15):
            i = 15 * b + j + 1
            key = f"TL-{1000+i}"
            name = first[j] + " " + last[b]
            biz = (
                ["Indigo", "Malabar", "Konkan", "Deccan"][b]
                + " "
                + companies[j]
                + " "
                + industries[j]
            )
            email = f"borrower{i:02}@trustlend.test"
            city = ["Thane", "Pune", "Mumbai", "Nashik", "Nagpur"][i % 5]
            address = f"Unit {i}, Demo Estate, {city}"
            credit = 105000 + 5100 * i
            ratios = (
                [0.76, 0.73, 0.75]
                if j in [1, 5, 7, 11]
                else [0.65 + j * 0.022, 0.78 + j * 0.013, 0.85 + j * 0.024]
            )
            if j in [3, 8, 13]:
                ratios = [1.25, 1.1, 1.05]
            credits = [
                credit,
                round(credit * (1 - 0.04 * (j % 5))),
                round(credit * (1 + 0.035 * (j % 4))),
            ]
            p = dict(
                fullName=name,
                email=email,
                phone=f"000000{i:04}",
                businessName=biz,
                businessType="Proprietorship",
                businessAddress=address,
                businessAge=str(2 + i % 12),
                turnover="₹10–25 lakh" if credit < 200000 else "₹25–50 lakh",
                panLast4=f"{300+i}K",
                aadhaarLast4=str(2300 + i),
                registrationNumber="DEMO-" + str(i),
                gstin="TEST-GST-" + str(i),
                udyam="TEST-UDYAM-" + str(i),
                accountLast4=str(7800 + i),
                accountHolder=name,
                bank=bank,
                accountType="Current",
                declaredCredits=str(
                    round(sum(credits) / 3) + (25000 if j in [0, 8] else 0)
                ),
                consent=True,
                completed=True,
                step=5,
                files={},
                location="Simulated capture locations",
                synthetic=True,
            )
            uid = account(email, name, "borrower", None, p, key)
            when = dt.datetime(
                2026, 12, 17, 9, 30, tzinfo=dt.timezone.utc
            ) - dt.timedelta(hours=16 * j + b)

            def add(slot, title, lines):
                fid = secrets.token_hex(16)
                mime, data = (
                    media[slot]
                    if slot in media
                    else ("application/pdf", pdf(title, lines))
                )
                filename = key + "-" + slot + "." + mime.split("/")[-1]
                db.execute(
                    "INSERT INTO files VALUES(?,?,?,?,?)",
                    (fid, uid, filename, mime, data),
                )
                f = dict(id=fid, name=filename, mime=mime)
                if slot in media:
                    meta = dict(
                        slot=slot,
                        lat=19.25 if j == 2 and slot != "selfieVideo" else 19.2185,
                        lon=72.9782,
                        accuracy=300 if j == 10 else 14,
                        captured=when.timestamp() * 1000,
                        simulated=True,
                    )
                    f["capture"] = meta
                    db.execute(
                        "INSERT INTO captures VALUES(?,?,?)",
                        (fid, slot, json.dumps(meta)),
                    )
                    db.execute("INSERT INTO analysis VALUES(?,?)", (fid, cached[slot]))
                p["files"][slot] = f

            add(
                "panFile",
                "PAN sample",
                ["Name: " + name, "PAN ending: " + p["panLast4"]],
            )
            add(
                "aadhaarFile",
                "Masked identity",
                [
                    "Name: " + (first[j] + " Roy" if j == 6 else name),
                    "Masked ending: " + p["aadhaarLast4"],
                ],
            )
            common = ["Business name: " + biz, "Owner: " + name]
            add(
                "registrationFile",
                "Registration",
                common
                + [
                    "Registered address: " + address,
                    "Registration: " + p["registrationNumber"],
                    "Site GPS: 19.2183, 72.9781",
                ],
            )
            add(
                "gstFile",
                "GST sample",
                common
                + [
                    "Registered address: "
                    + ("Other Unit, Demo Park" if j in [0, 12] else address),
                    "GSTIN: " + p["gstin"],
                ],
            )
            add("udyamFile", "Udyam sample", common + ["Udyam: " + p["udyam"]])
            lines = ["Account holder: " + name, "Account ending: " + p["accountLast4"]]
            for m in range(3):
                lines.extend(
                    [
                        f"2026-{9+m:02}-04 | CR | {credits[m]} | Receipts",
                        f"2026-{9+m:02}-19 | DR | {round(credit*ratios[m])} | Expenses",
                    ]
                )
            if j != 4:
                add("statement", "Bank statement", lines)
            for slot in media:
                if j == 9 or (slot == "selfieVideo" and j == 12):
                    continue
                add(slot, "", [])
            db.execute("UPDATE users SET profile=? WHERE id=?", (json.dumps(p), uid))
            db.commit()
            status = {
                4: "Request documents",
                5: "Under review",
                7: "Approved",
                8: "Under review",
                11: "Approved",
                12: "Return for correction",
                13: "Rejected",
            }.get(j, "Submitted")
            stamps = [
                dict(status="Submitted", note="Sample application", at=when.isoformat())
            ]
            if status != "Submitted":
                stamps.append(
                    dict(
                        status=status,
                        note={
                            "Approved": "Reviewed records and obligations. Demo approval.",
                            "Rejected": "Cash shortfall remains unresolved.",
                            "Request documents": "Please supply September to November bank statements.",
                            "Return for correction": "Confirm the operating site and registered address.",
                        }.get(status, "Checking records remotely."),
                        at=(when + dt.timedelta(hours=3)).isoformat(),
                    )
                )
            result = assess(p, report(db, p, uid))
            body = dict(
                snapshot=p,
                amount=200000 + i * 22500,
                rate=10 + i % 6,
                months=[12, 24, 36][i % 3],
                purpose=["Working capital", "Equipment", "Inventory", "Expansion"][
                    j % 4
                ],
                assessment=result,
            )
            db.execute(
                "INSERT INTO loans VALUES(?,?,?,?,?,?)",
                (key, uid, bank, json.dumps(body), status, json.dumps(stamps)),
            )
            print(key, result["route"], result["risk"], result["readiness"], flush=True)
    db.commit()
    db.execute("VACUUM")
    db.close()
    shutil.copyfile(main.db_path, main.root / "portfolio.seed")
    with open(
        main.root.parent / "DEMO-ACCOUNTS.csv", "w", newline="", encoding="utf-8-sig"
    ) as file:
        w = csv.writer(file)
        w.writerow(
            [
                "Role",
                "Email",
                "Password",
                "Name",
                "Institution or business",
                "Application",
            ]
        )
        w.writerows(credentials)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        build(tmp)
