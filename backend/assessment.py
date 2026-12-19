"""Deterministic, uncalibrated routing rubric for the demo. No eligibility prediction."""

from statistics import mean, pstdev


def assess(p, r):
    files = p["files"]
    facts = r["facts"]

    def found(slot, key):
        return any(
            f["key"] == key and r["sources"][f["ref"] - 1]["slot"] == slot
            for f in facts
        )

    checks = r["checks"]
    errors = [f for f in checks if f["status"] == "Review"]
    missing = []

    def item(condition, title, value):
        if condition:
            return value
        missing.append(title)
        return 0

    docs = (
        item(
            found("panFile", "panLast4") and found("panFile", "fullName"),
            "Readable PAN",
            10,
        )
        + item(
            found("aadhaarFile", "aadhaarLast4") and found("aadhaarFile", "fullName"),
            "Masked identity proof",
            10,
        )
        + item(
            any(
                found(k, "businessName") and found(k, "businessAddress")
                for k in ["gstFile", "registrationFile", "udyamFile"]
            ),
            "Registration with address",
            10,
        )
    )
    media = sum(
        item(files.get(k, {}).get("capture"), label, pts)
        for k, label, pts in [
            ("businessPhoto", "Geotagged photo", 6),
            ("businessVideo", "Site video", 8),
            ("selfieVideo", "Selfie video", 6),
        ]
    )
    profile = sum(
        item(all(str(p.get(k, "")).strip() for k in fields), label, 5)
        for fields, label in [
            (["fullName", "email", "phone"], "Applicant details"),
            (["businessName", "businessAddress"], "Business details"),
            (["businessType", "businessAge", "turnover"], "Operating history"),
            (["accountHolder", "accountLast4", "bank"], "Account details"),
        ]
    )
    months = list(r["months"].values())
    finance = (
        item(p.get("consent"), "Statement consent", 4)
        + item(p.get("declaredCredits"), "Declared monthly credits", 4)
        + item(len(months) >= 3, "Three statement months", 12)
    )
    conflict = [f for f in errors if f["title"] != "Negative net flow"]
    consistent = max(0, 10 - 3 * len(conflict)) if docs == 30 else 0
    parts = [
        ["Documents", docs, 30],
        ["Site & identity media", media, 20],
        ["Profile", profile, 20],
        ["Financial records", finance, 20],
        ["Consistency", consistent, 10],
    ]
    risk = None
    drivers = []
    if len(months) >= 3 and not any(f["title"] == "Statement format" for f in errors):
        income = [m["credits"] for m in months]
        total = sum(income)
        if total > 0:
            negatives = sum(m["net"] < 0 for m in months)
            margin = sum(m["net"] for m in months) / total
            variation = pstdev(income) / mean(income)
            drivers = [
                [
                    f"{negatives} of {len(months)} months with net outflow",
                    round(40 * negatives / len(months)),
                    40,
                ],
                [
                    f"Net flow / credits {margin:.1%}",
                    round(35 * min(1, max(0, (0.25 - margin) / 0.35))),
                    35,
                ],
                [
                    f"Credit variation {variation:.1%}",
                    round(25 * min(1, variation / 0.5)),
                    25,
                ],
            ]
            risk = sum(x[1] for x in drivers)
    geo = [f for f in errors if "Outside the illustrative" in f["detail"]]
    matched = any(
        f["title"].endswith(" location") and f["status"] == "Match" for f in checks
    )
    if not (geo or matched):
        missing.append("Confirmed site comparison")
    if len(geo) >= 2:
        band = "Red"
        route = "Site review"
        reason = "Both business captures fall outside the site radius."
        nextstep = "Confirm the operating address and request occupancy proof. Consider a visit if the discrepancy persists."
    elif missing or errors or risk is None or risk >= 30:
        band = "Amber"
        route = "Desk review"
        reason = (
            conflict[0]["detail"]
            if conflict
            else (
                "Missing: " + ", ".join(missing)
                if missing
                else "Review the cash-flow pattern and statement coverage."
            )
        )
        nextstep = (
            "Ask for the current operating address and recent premises proof."
            if geo or any("address" in f["title"].lower() for f in conflict)
            else (
                "Confirm conflicting values against the source and request a corrected document."
                if conflict
                else (
                    "Request " + ", ".join(missing) + "."
                    if missing
                    else "Ask about negative months, one-off transfers and repayment commitments."
                )
            )
        )
    else:
        band = "Green"
        route = "Digital review"
        reason = "Core records and site evidence agree. No automated exceptions."
        nextstep = "Review the statement and repayment obligations remotely. No site visit suggested."
    return dict(
        readiness=sum(x[1] for x in parts),
        parts=parts,
        risk=risk,
        drivers=drivers,
        missing=missing,
        route=route,
        band=band,
        reason=reason,
        next=nextstep,
        exceptions=len(errors),
        refs=list(dict.fromkeys(n for f in (geo or errors) for n in f["refs"])),
        net=round(sum(m["net"] for m in months), 2) if months else None,
    )
