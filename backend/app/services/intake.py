"""Reads an NCRP daily export (.xlsx or .csv). Column names may vary, so they are matched loosely."""
import csv
import io
import re
from datetime import date, datetime

from openpyxl import load_workbook

FIELDS = {
    "ack_no": ("acknowledgement no", "acknowledgement number", "ack no", "complaint id", "complaint no", "ncrp id"),
    "category": ("category of complaint", "category", "complaint category"),
    "sub_category": ("sub category of complaint", "sub category", "subcategory"),
    "incident_at": ("incident date time", "incident date", "date of incident"),
    "reported_on": ("complaint date", "reported date", "date of complaint", "reporting date"),
    "district": ("district",),
    "police_station": ("police station", "ps"),
    "complainant": ("complainant name", "name of complainant", "victim name"),
    "complainant_mobile": ("complainant mobile", "complainant mobile no", "victim mobile"),
    "amount": ("amount lost inr", "amount lost", "fraud amount", "amount"),
    "narrative": ("crime additional information", "additional information", "complaint description", "description"),
    "website": ("suspect website url", "suspect website", "suspect url", "website url", "url"),
    "mobile": ("suspect mobile no", "suspect mobile", "suspect phone"),
    "upi": ("suspect upi id", "suspect upi", "upi id"),
    "account": ("suspect bank a c no", "suspect bank account", "suspect account no"),
    "email": ("suspect email", "suspect email id"),
    "social": ("suspect social media id", "suspect social media", "social media id", "suspect social media url"),
}
SUSPECT = ("website", "mobile", "upi", "account", "email", "social")


class BadFile(ValueError):
    pass


def _norm(h) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(h or "").lower()).strip()


def _when(v) -> datetime | None:
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d-%m-%Y %H:%M", "%d-%m-%Y", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(str(v or "").strip(), f)
        except ValueError:
            continue
    return None


def _money(v) -> float:
    s = re.sub(r"[^\d.]", "", str(v or ""))
    try:
        return float(s or 0)
    except ValueError:
        return 0.0


def _table(name: str, data: bytes) -> list[list]:
    low = name.lower()
    try:
        if low.endswith(".xlsx"):
            ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
            return [list(r) for r in ws.iter_rows(values_only=True)]
        if low.endswith(".csv"):
            for enc in ("utf-8-sig", "utf-16", "cp1252"):
                try:
                    return list(csv.reader(io.StringIO(data.decode(enc))))
                except UnicodeError:
                    continue
    except Exception as e:
        raise BadFile("This file could not be read. Open it in Excel, save it again as .xlsx, and upload that copy.") from e
    raise BadFile("Upload an .xlsx or .csv file.")


def read(name: str, data: bytes) -> list[dict]:
    rows = _table(name, data)
    names = {alias: f for f, aliases in FIELDS.items() for alias in aliases}
    for start, header in enumerate(rows[:15]):  # some exports have title rows above the header
        cols = {names[_norm(h)]: i for i, h in reversed(list(enumerate(header))) if _norm(h) in names}
        if "ack_no" in cols and "narrative" in cols:
            break
    else:
        raise BadFile("The file needs the columns \u201cAcknowledgement No.\u201d and \u201cCrime Additional Information\u201d.")
    out = []
    for r in rows[start + 1:]:
        g = {f: r[i] if i < len(r) else None for f, i in cols.items()}
        ack = str(g.get("ack_no") or "").strip().removesuffix(".0")
        text = str(g.get("narrative") or "").strip()
        if not ack or not (text or any(g.get(k) for k in SUSPECT)):
            continue
        reported = _when(g.get("reported_on"))
        out.append(dict(ack_no=ack[:40], narrative=text, amount=_money(g.get("amount")), incident_at=_when(g.get("incident_at")), reported_on=reported.date() if reported else None,
                        suspect={k: str(g[k]).strip() for k in SUSPECT if g.get(k)},
                        **{k: str(g.get(k) or "").strip()[:120] for k in ("category", "sub_category", "district", "police_station", "complainant")},
                        complainant_mobile=str(g.get("complainant_mobile") or "").strip().removesuffix(".0")[:20]))
    if not out:
        raise BadFile("No complaints were found in this file.")
    return out
