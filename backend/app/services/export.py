"""The consolidated record from PS2 section C, plus an evidence pack."""
import csv
import hashlib
import io
import json
import zipfile

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from ..config import get_settings
from ..models import Site

HEAD = ["Complaint ID", "URL", "Final URL", "Domain", "Domain Status", "Website Type", "Fraud Type", "Blacklist Status", "Blacklist Source", "Domain Age (days)", "Hosting / IP", "Payment Mode",
        "Payment Gateway", "Anonymous Transfer", "Suspicious Payment Indicator", "Payment Red Flags", "Payment Risk %", "Website Red Flags", "Red-Flag Percentage", "Risk Score", "Risk Level", "AI Confidence",
        "Evidence Available", "Human Verification", "Verified Type", "Reviewer Remarks", "Action Recommended", "Date/Time"]


def _safe(v):
    """Stops spreadsheet programs from running text that starts like a formula."""
    return "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" else v


def record(s: Site) -> list:
    from datetime import date

    ev = s.evidence[0] if s.evidence else None
    yes = lambda b: "Yes" if b else "No"  # noqa: E731
    red = [f for f in s.flags if f.points > 0 and f.review != "Rejected"]
    pay = [f.title for f in red if f.group == "payment"]
    web = [f.title for f in red if f.group != "payment"]
    hits = s.blacklist.get("hits", [])
    age = (date.today() - date.fromisoformat(s.intel["created"])).days if s.intel.get("created") else "Not available"
    return [_safe(v) for v in ["; ".join(c.ack_no for c in s.complaints) or "Found by hunt", s.url, ev.final_url if ev else "", s.domain, s.status, s.website_type, s.fraud_type,
            {"Unknown": "Unknown", "Not Found": "No"}.get(s.blacklist.get("status", "Unknown"), "Yes"), "; ".join(h["source"] for h in hits), age, f"{s.intel.get('host', '')} / {s.intel.get('ip', '')}",
            ", ".join(s.payment.get("modes", [])) or "None seen", s.payment.get("gateway_domain") or s.payment.get("gateway", ""), yes(s.payment.get("anonymous")), yes(s.payment.get("suspicious")),
            f"{len(pay)}: {'; '.join(pay)}" if pay else "0", s.payment_score, f"{len(web)}: {'; '.join(web)}" if web else "0", round(100 * s.red_flags / s.applicable) if s.applicable else 0, s.risk_score, s.risk_level,
            f"{s.ai_confidence}%", yes(ev and ev.sha256), s.verification, s.verified_type, s.remarks, s.action, ev.captured_at.strftime("%Y-%m-%d %H:%M UTC") if ev else ""]]


def to_csv(head: list[str], rows: list[list]) -> bytes:
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(head)
    w.writerows(rows)
    return f.getvalue().encode("utf-8-sig")


def to_xlsx(head: list[str], rows: list[list], title: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(head)
    for r in rows:
        ws.append(r)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0E6E79")
        ws.column_dimensions[c.column_letter].width = 22
    ws.freeze_panes, ws.auto_filter.ref = "A2", ws.dimensions
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def check_file(e) -> bool | None:
    """True when the stored picture still matches the hash taken at capture."""
    if not e.path:
        return None
    p = get_settings().storage_dir / e.path
    return p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == e.sha256


def evidence_pack(s: Site) -> bytes:
    out = io.BytesIO()
    files = {}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for e in s.evidence:
            base = f"{e.captured_at:%Y%m%d-%H%M%S}-{e.view}"
            if e.path and (p := get_settings().storage_dir / e.path).exists():
                z.write(p, f"{base}.png")
                files[f"{base}.png"] = e.sha256
            if e.text:
                z.writestr(f"{base}.txt", e.text)
                files[f"{base}.txt"] = e.text_sha256
        z.writestr("record.json", json.dumps(dict(domain=s.domain, record=dict(zip(HEAD, record(s))), registration=s.intel, page={k: v for k, v in s.page.items() if k != "text"},
                                                  reasons=[dict(title=f.title, points=f.points, reason=f.reason, review=f.review) for f in s.flags]), indent=2, ensure_ascii=False, default=str))
        z.writestr("sha256.txt", "\n".join(f"{h}  {n}" for n, h in files.items()) + "\n")
        z.writestr("READ-ME.txt", "Evidence pack from SILAMBU. sha256.txt lists the hash taken when each item was captured.\n"
                                  "A certificate under Section 63(4) of the Bharatiya Sakshya Adhiniyam, 2023 must be completed and signed by the responsible person and an expert.\n")
    return out.getvalue()
