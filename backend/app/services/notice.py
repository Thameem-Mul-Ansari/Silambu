"""Draft intimations under Section 79(3)(b) of the IT Act, as DOCX and PDF.

Since 15 November 2025, Rule 3(1)(d) of the IT Rules, 2021 needs a reasoned intimation from a police officer not
below the rank of Deputy Inspector General, naming the legal basis, the provision, the unlawful act and the exact URL.
SILAMBU therefore only prepares a draft. Have the wording checked by the legal section before use.
"""
import io
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Category, Notice, Site, now
from .engine import setting

BASIS = ("Section 79(3)(b) of the Information Technology Act, 2000, read with Rule 3(1)(d) of the Information Technology (Intermediary Guidelines and Digital Media "
         "Ethics Code) Rules, 2021, as amended with effect from 15 November 2025.")


def recipients(s: Site) -> list[dict]:
    i = s.intel
    out = [dict(role="Hosting provider", name=i.get("host", ""), email=i.get("host_abuse", "")), dict(role="Domain registrar", name=i.get("registrar", ""), email=i.get("registrar_abuse", ""))]
    return [r for r in out if r["name"]]


def compose(db: Session, s: Site, recipient: dict) -> dict:
    office = setting(db, "office")
    cat = db.scalar(select(Category).where(Category.website_type == s.verified_type))
    ev = next((e for e in s.evidence if e.result == "Opened"), s.evidence[0] if s.evidence else None)
    # Use what the officer confirmed. If no flag was confirmed one by one, use every flag that was not rejected.
    red = [f for f in s.flags if f.points > 0 and f.review != "Rejected"]
    red = [f for f in red if f.review == "Confirmed"] or sorted(red, key=lambda f: -f.points)[:8]
    lost = sum(c.amount for c in s.complaints)
    n = len(s.complaints)
    facts = (f"{n} complaint{'s' if n != 1 else ''} on the National Cyber Crime Reporting Portal name{'' if n != 1 else 's'} this website, with a reported loss of Rs {lost:,.0f}. " if n else
             "This website was found while tracing a network of websites already named in complaints. ")
    facts += f"An authorised officer examined the website on {s.verified_at:%d %B %Y} and classified it as: {s.verified_type}."
    return dict(unit=office["unit"], address=office["address"], state=office["state"], subject=f"Intimation of unlawful information hosted at {s.domain}", facts=facts, basis=BASIS,
                provisions=cat.provisions if cat else "", act=cat.justification if cat else "", findings=[f"{f.title}: {f.reason}" for f in red],
                urls=list(dict.fromkeys(u for u in [s.url, ev.final_url if ev else ""] if u)), ip=s.intel.get("ip", ""), payment=", ".join(s.page.get("upi", [])),
                evidence=dict(captured=f"{ev.captured_at:%d %B %Y, %H:%M} UTC" if ev else "", sha256=ev.sha256 if ev else "", title=ev.title if ev else ""),
                request="You are requested to remove or disable access to the information at the URL(s) above within 36 hours of receiving this intimation, without destroying the evidence, "
                        "and to preserve the related records, including registration, login and payment details.",
                acks=[c.ack_no for c in s.complaints])


def next_ref(db: Session) -> str:
    prefix = f"{setting(db, 'office')['ref_prefix']}/{now().year}/"
    used = [int(r.rsplit("/", 1)[1]) for r in db.scalars(select(Notice.ref_no).where(Notice.ref_no.like(prefix + "%")))]
    return f"{prefix}{max(used, default=0) + 1:04d}"


def _parts(n: Notice) -> list[tuple[str, str | list[str]]]:
    b, e = n.body, n.body.get("evidence", {})
    return [("1. Specific URL or identifier", b["urls"] + ([f"Server IP address: {b['ip']}"] if b.get("ip") else [])), ("2. Facts", b["facts"]), ("3. Nature of the unlawful act", b["act"]),
            ("4. Reasons", b["findings"]), ("5. Legal basis", b["basis"]), ("6. Statutory provisions", b["provisions"]),
            ("7. Evidence", [f"Page title: {e.get('title') or 'not available'}", f"Captured: {e.get('captured') or 'not available'}", f"SHA-256 of screenshot: {e.get('sha256') or 'not available'}"]
             + ([f"Payment ID shown on the page: {b['payment']}"] if b.get("payment") else []) + ([f"NCRP acknowledgement numbers: {', '.join(b['acks'])}"] if b.get("acks") else [])),
            ("8. Action requested", b["request"])]


def _label(n: Notice) -> str:
    return "APPROVED DRAFT - NOT ISSUED UNTIL SIGNED BY THE AUTHORISED OFFICER" if n.status == "Approved" else "DRAFT - NOT FOR ISSUE"


SIGN = ["Signature: ______________________", "Name and rank of the authorised officer", "(police: not below Deputy Inspector General, specially authorised)", "Date and seal"]


def docx(n: Notice) -> bytes:
    d, b = Document(), n.body
    d.styles["Normal"].font.name, d.styles["Normal"].font.size = "Calibri", Pt(11)
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(_label(n))
    r.bold, r.font.color.rgb = True, RGBColor(0xB0, 0x12, 0x3B)
    for i, line in enumerate((b["unit"], f"{b['address']}, {b['state']}")):
        p = d.add_paragraph()
        p.alignment, p.paragraph_format.space_after = WD_ALIGN_PARAGRAPH.CENTER, Pt(0)
        r = p.add_run(line)
        r.bold, r.font.size = i == 0, Pt(15 if i == 0 else 10)
    d.add_paragraph(f"\nReference: {n.ref_no}\nDate: {n.created_at:%d %B %Y}")
    d.add_paragraph(f"To\n{n.recipient} ({n.recipient_role})\n{n.recipient_email}")
    d.add_paragraph().add_run(f"Subject: {b['subject']}").bold = True
    for head, body in _parts(n):
        d.add_heading(head, 3)
        for line in body if isinstance(body, list) else [body]:
            d.add_paragraph(line, style="List Bullet" if isinstance(body, list) else None)
    d.add_paragraph("\n" + "\n".join(SIGN))
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def _plain(s: str) -> str:
    """The built-in PDF fonts cover Latin letters only."""
    return escape(s.encode("cp1252", "replace").decode("cp1252"))


def pdf(n: Notice) -> bytes:
    b, ink, red = n.body, HexColor("#17324d"), HexColor("#b0123b")
    st = lambda name, **k: ParagraphStyle(name, fontName=k.pop("font", "Helvetica"), fontSize=k.pop("size", 10), leading=k.pop("lead", 14), **k)  # noqa: E731
    body, h, mid = st("b", spaceAfter=3), st("h", font="Helvetica-Bold", size=11, textColor=ink, spaceBefore=8, spaceAfter=3), st("c", alignment=TA_CENTER)
    flow = [Paragraph(_label(n), st("l", font="Helvetica-Bold", size=9, textColor=red, alignment=TA_CENTER, spaceAfter=8)),
            Paragraph(_plain(b["unit"]), st("u", font="Helvetica-Bold", size=15, lead=19, alignment=TA_CENTER, textColor=ink)), Paragraph(_plain(f"{b['address']}, {b['state']}"), mid), Spacer(1, 10),
            Table([[Paragraph(f"Reference: {_plain(n.ref_no)}", body), Paragraph(f"Date: {n.created_at:%d %B %Y}", body)]], colWidths=[110 * mm, 60 * mm], style=TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, ink), ("TOPPADDING", (0, 0), (-1, -1), 6)])),
            Paragraph(f"To<br/>{_plain(n.recipient)} ({_plain(n.recipient_role)})<br/>{_plain(n.recipient_email)}", body), Spacer(1, 6), Paragraph(f"<b>Subject: {_plain(b['subject'])}</b>", body)]
    for head, content in _parts(n):
        flow.append(Paragraph(head, h))
        flow += [Paragraph(_plain(x), body, bulletText="\u2022") if isinstance(content, list) else Paragraph(_plain(x), body) for x in (content if isinstance(content, list) else [content])]
    flow += [Spacer(1, 22), Paragraph("<br/>".join(SIGN), body)]

    def paint(c, doc):
        c.saveState()
        c.setFillColor(Color(0.69, 0.07, 0.23, alpha=0.07))
        c.setFont("Helvetica-Bold", 88)
        c.translate(A4[0] / 2, A4[1] / 2)
        c.rotate(50)
        c.drawCentredString(0, 0, "NOT ISSUED" if n.status == "Approved" else "DRAFT")
        c.restoreState()
        c.setFont("Helvetica", 8)
        c.drawString(20 * mm, 11 * mm, f"{n.ref_no}   Prepared with SILAMBU. AI findings support the officer's decision and are not proof by themselves.")
        c.drawRightString(A4[0] - 20 * mm, 11 * mm, f"Page {doc.page}")

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm, bottomMargin=18 * mm, title=b["subject"], author=b["unit"]).build(flow, onFirstPage=paint, onLaterPages=paint)
    return out.getvalue()
