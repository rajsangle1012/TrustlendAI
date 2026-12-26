"""Parse a single immutable OCR page. Never infer a missing character."""

import re
from datetime import datetime

PAN = r"[A-Z]{5}[0-9]{4}[A-Z]"
GST = rf"[0-9]{{2}}{PAN}[A-Z0-9]Z[A-Z0-9]"
UDYAM = r"UDYAM-?[A-Z]{2}-?[0-9]{2}-?[0-9]{7}"
BUSINESS = {"gstFile", "registrationFile", "udyamFile"}
LABELS = {
    "fullName": r"name|owner|applicant name|full name|name of proprietor|proprietor name|name of entrepreneur",
    "businessName": r"business name|legal name|name of (?:the )?enterprise|enterprise name|legal name of business",
    "tradeName": r"trade name(?:,? if any)?",
    "businessAddress": r"registered address|business address|operating site|address of principal place of business|principal place of business|official address of (?:the )?enterprise",
    "panLast4": r"pan(?: card)?(?: ending| number| no\.?)?|permanent account number(?: card)?",
    "aadhaarLast4": r"masked ending|aadhaar(?: ending| number| no\.?)?",
    "gstin": r"gstin(?: number| no\.?)?|gst number|gst identification number",
    "udyam": r"udyam(?: registration)?(?: number| no\.?)?",
    "registrationNumber": r"registration|registration number",
    "accountHolder": r"account holder(?: name)?",
    "accountLast4": r"account ending|account number",
    "dob": r"dob|date of birth",
    "site": r"site gps",
}


def parse_page(text, slot):
    out = []

    def add(key, value, label):
        value = value.strip()
        if key.endswith("Last4"):
            value = re.sub("[^A-Z0-9]", "", value.upper())[-4:]
            if not re.fullmatch(
                r"[0-9]{3}[A-Z]" if key == "panLast4" else r"[0-9]{4}", value
            ):
                return
        if key == "dob":
            for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
                try:
                    value = datetime.strptime(value, fmt).date().isoformat()
                    break
                except ValueError:
                    pass
        if value and not any(
            k == key and v.casefold() == value.casefold() for k, v, _ in out
        ):
            out.append([key, value, label])

    lines = [
        re.sub(r"^\d{1,2}[.)]\s+", "", s.strip()).strip()
        for s in text.splitlines()
        if s.strip()
    ]
    patterns = [
        (k, re.compile(r"(?:" + v.replace(" ", r"\s*") + r")", re.I))
        for k, v in LABELS.items()
    ]
    for i, line in enumerate(lines):
        compact = re.sub(r"\s", "", line.upper())
        if slot in BUSINESS or slot == "panFile":
            for token in re.findall(GST, compact):
                add("gstin", token, "GSTIN")
            for token in re.findall(PAN, re.sub(GST, "", compact)):
                add("panFull", token, "PAN")
                add("panLast4", token, "PAN ending")
            for token in re.findall(UDYAM, compact):
                code = token.replace("-", "")
                add("udyam", f"UDYAM-{code[5:7]}-{code[7:9]}-{code[9:]}", "Udyam")
        if slot == "aadhaarFile" and re.fullmatch(r"(?:[X*•0-9]{8})[0-9]{4}", compact):
            add("aadhaarLast4", compact, "Aadhaar ending")
        for key, pat in patterns:
            m = pat.match(line)
            if not m:
                continue
            rest = line[m.end() :]
            if rest and rest[0] not in " :=-\t":
                continue
            value = rest.lstrip(" :=-\t")
            if not value and i + 1 < len(lines):
                value = lines[i + 1]
                if any(p.fullmatch(value.split(":")[0].strip()) for _, p in patterns):
                    break
            if not value or len(value) > 220:
                break
            if key == "registrationNumber" and re.fullmatch(
                GST, re.sub(r"\s", "", value.upper())
            ):
                break
            if key == "gstin" and re.fullmatch(GST, re.sub(r"\s", "", value.upper())):
                break
            if key == "udyam" and re.fullmatch(UDYAM, compact):
                break
            if key == "udyam" and value.lower() in (
                "sample",
                "certificate",
                "registration certificate",
            ):
                break
            if key == "udyam" and re.fullmatch(UDYAM, re.sub(r"\s", "", value.upper())):
                break
            if key == "businessAddress" and slot not in BUSINESS:
                break
            if key == "tradeName" and value.upper() in ("NA", "N/A", "NONE"):
                break
            if key == "fullName" and (
                re.search(r"\d", value) or value.lower().startswith("of ")
            ):
                continue
            if key == "panLast4" and not re.fullmatch(
                r"(?:[A-Z]{5}\d|[X*]{6})?\d{3}[A-Z]", re.sub(r"\s", "", value.upper())
            ):
                break
            add(key, value, m.group().strip())
            break
    if (
        slot == "panFile"
        and any(k == "panFull" for k, _, _ in out)
        and not any(k == "fullName" for k, _, _ in out)
    ):
        for line in lines:
            if re.fullmatch(
                r"[A-Za-z]{2,}(?: [A-Za-z.]+){1,5}", line
            ) and not re.search(
                r"india|department|income tax|permanent|account|signature|father|card|govt|government|sample|date of|birth|name",
                line,
                re.I,
            ):
                add("fullName", line, "Possible name")
                break
    return out
