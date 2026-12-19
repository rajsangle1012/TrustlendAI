import re


def queue_reply(rows, text):
    active = [r for r in rows if r["status"] not in ("Approved", "Rejected")]
    if re.search("visit|physical|field|site", text):
        label = "Site review"
        items = [
            r
            for r in active
            if r["assessment"]["band"] == "Red"
            or r["status"] == "Physical underwriting"
        ]
    elif "flag" in text:
        label = "Open flags"
        items = [r for r in active if r.get("flags")]
    elif re.search("digital|remote|green", text):
        label = "Digital review"
        items = [
            r
            for r in active
            if r["assessment"]["band"] == "Green"
            and not r.get("flags")
            and r["status"]
            not in (
                "Request documents",
                "Return for correction",
                "Physical underwriting",
            )
        ]
    elif re.search("missing|waiting|document", text):
        label = "Waiting on borrower"
        items = [
            r
            for r in active
            if r["status"] in ["Request documents", "Return for correction"]
        ]
    elif re.search("risk|cash|highest", text):
        label = "Cash-flow risk, highest first"
        items = sorted(
            [r for r in active if r["assessment"]["risk"] is not None],
            key=lambda a: -a["assessment"]["risk"],
        )
    else:
        label = "Open requests"
        items = sorted(
            active,
            key=lambda r: (
                not r.get("flags"),
                r["assessment"]["band"] != "Red",
                r["history"][0]["at"],
            ),
        )
    lines = []
    for a in items[:5]:
        score = a["assessment"]["risk"]
        lines.append(
            f"{a['id']} · {a['snapshot']['businessName']} · {a['assessment']['route']} · "
            + (str(score) + "/100" if score != None else "no risk estimate")
        )
    return dict(
        text=f"{label}: {len(items)} of {len(active)} active. "
        + ("Select a file below for its evidence." if items else "No matching cases.")
        + "\n"
        + "\n".join(lines),
        links=[a["id"] for a in items[:5]],
        mode="Your live queue",
        refs=[],
    )


def guide(text, loan, private, lender):
    a = loan["assessment"]
    p = loan["snapshot"]
    name = p["businessName"]
    refs = a["refs"]

    def response(content, ids=refs):
        return dict(
            text=name + " · " + content,
            refs=ids,
            mode="Application rules · " + loan["id"],
        )

    if re.search(
        r"predict|odds|chance|probability|eligible|eligibility|should i approve|should i reject",
        text,
    ):
        return response(
            "Approval likelihood is unavailable. " + a["reason"] + " " + a["next"]
        )
    if re.search(r"\b(flags?|flagged|issues?|concerns?)\b", text):
        notes = ""
        if lender:
            notes = (
                f"{len(private)} open staff flags. "
                + " ".join(v["note"] for v in private[:3])
                + "\n"
            )
        return response(
            notes
            + f"{a['exceptions']} evidence checks need review. "
            + a["reason"]
            + " "
            + a["next"]
        )
    if re.search("risk|score|readiness|points|deduct", text):
        risk = a["risk"]
        return response(
            "Readiness "
            + str(a["readiness"])
            + "/100. "
            + ", ".join(f"{k} {v}/{m}" for k, v, m in a["parts"])
            + ".\n"
            + (
                "Cash-flow risk is unassessed. Supply three readable months with positive total credits."
                if risk is None
                else f"Cash-flow risk {risk}/100. "
                + " · ".join(f"{k} (+{v})" for k, v, _ in a["drivers"])
                + "."
            )
            + "\n"
            + a["next"]
        )
    if re.search("draft|write|compose", text) and lender:
        return response(
            f"Draft for {p['fullName']}: "
            + (
                "Please confirm your trading address and provide a recent utility bill or lease. We need to reconcile the submitted site details."
                if a["band"] == "Red" or "address" in a["reason"].lower()
                else (
                    "Please provide " + ", ".join(a["missing"]) + "."
                    if a["missing"]
                    else (
                        "Please explain the net outflows and send the latest statement."
                        if a["risk"] and a["risk"] >= 30
                        else "Please confirm the submitted details and current monthly repayments so we can finish the desk review."
                    )
                )
            )
        )
    if re.search(
        "next|visit|physical|route|proceed|recommend|what should|priority|why red|why amber|why green|what do i do",
        text,
    ):
        last = loan["history"][-1]
        if loan["status"] in ("Approved", "Rejected"):
            return response("Closed as " + loan["status"] + ". " + last["note"], [])
        if loan["status"] in ("Return for correction", "Request documents"):
            return response(
                (
                    "Waiting for the borrower. "
                    if lender
                    else "Reply in this request with a note and any requested document. "
                )
                + "Latest instruction: "
                + last["note"],
                [],
            )
        hint = ""
        if lender and private:
            hint = "First resolve: " + private[-1]["note"] + ". "
        if loan["status"] == "Physical underwriting":
            hint += "A field review was requested. Confirm visit arrangements with the lender. "
        return response(hint + a["route"] + ". " + a["reason"] + " " + a["next"])
    if re.search("summary|summari[sz]e|overview|brief", text):
        return response(
            f"INR {loan['amount']:,} for {loan['purpose'].lower()}, {loan['months']} months. Status: {loan['status']}.\n{a['route']} · readiness {a['readiness']}/100. "
            + (
                f"Net movement INR {a['net']:,}. "
                if a["net"] is not None
                else "Statement analysis unavailable. "
            )
            + a["reason"]
            + " "
            + a["next"]
        )
    if re.search("missing|incomplete", text):
        return response(
            (
                "Outstanding evidence: " + ", ".join(a["missing"])
                if a["missing"]
                else "Checklist complete. " + a["reason"]
            ),
            [],
        )
    if (
        "how much" in text
        or "emi" in text
        or "instalment" in text
        or "installment" in text
    ):
        if "cash" in text or "credit" in text or "debit" in text:
            return None
        i = loan["rate"] / 1200
        return response(
            f"Requested INR {loan['amount']:,}. At {loan['rate']}% for {loan['months']} months the indicative monthly payment is INR {loan['amount']*i/(1-(1+i)**(-loan['months'])):,.0f}. Excludes fees. This is not an offer.",
            [],
        )
