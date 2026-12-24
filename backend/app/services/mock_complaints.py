"""Sample complaints in the layout of an NCRP daily export. All names and numbers are invented."""
import random
from datetime import date, datetime, time, timedelta

from . import mockworld as mw

COLUMNS = ["Acknowledgement No.", "Category of Complaint", "Sub Category of Complaint", "Incident Date & Time", "Complaint Date",
           "State", "District", "Police Station", "Complainant Name", "Complainant Mobile", "Amount Lost (INR)",
           "Crime Additional Information", "Suspect Website / URL", "Suspect Mobile No.", "Suspect UPI ID", "Suspect Bank A/c No.",
           "Suspect Email", "Suspect Social Media ID", "Transaction ID / UTR", "Status"]

NAMES = ["Selvi R", "Murugan K", "Anitha S", "Karthik P", "Meena V", "Arul J", "Lakshmi N", "Dinesh M", "Kavitha T", "Prabhu A", "Revathi G",
         "Senthil B", "Divya C", "Ganesh L", "Nithya D", "Vignesh E", "Priya H", "Saravanan O", "Banu F", "Joseph X", "Fathima Z", "Ravi Q"]
PLACES = [("Chennai", "Adyar"), ("Madurai", "Anna Nagar"), ("Coimbatore", "Peelamedu"), ("Salem", "Hasthampatti"), ("Tiruchirappalli", "Cantonment"),
          ("Tirunelveli", "Palayamkottai"), ("Vellore", "Katpadi"), ("Erode", "Surampatti"), ("Thanjavur", "Medical College"), ("Chennai", "T Nagar")]

FRAUD, FIN = "Online Financial Fraud", "Internet Banking Related Fraud"

T = {
    "bill": (FRAUD, "UPI Related Frauds", [
        "I got an SMS that my electricity will be cut tonight. It had a link {u}. I called {p} and he told me to pay Rs {a} to {upi}. After that more money was debited from my account.",
        "மின்சாரம் இன்று இரவு துண்டிக்கப்படும் என்று SMS வந்தது. {u} என்ற இணையதளத்தில் {upi} க்கு ரூ {a} பணம் அனுப்பினேன். பிறகு தான் மோசடி என்று தெரிந்தது.",
        "EB bill update pannala, current cut aagum nu msg vandhuchu. {o} link la poi GPay la {upi} ku {a} panam anuppinen. Ippo {p} number switch off.",
        "Received WhatsApp message from {p} in the name of Kaveri Power Board. Site {u} looked same as original. Entered debit card and OTP. Rs {a} lost.",
        "Unknown caller {p} said my bill is pending and sent {o}. I scanned the QR code and paid Rs {a}. UPI id shown was {upi}.",
    ]),
    "loan": (FIN, "Loan App / Instant Loan Fraud", [
        "Saw an advertisement for instant loan. Website {u} asked processing fee Rs {a}. Paid to {upi}. Loan not received and {p} is asking for more money.",
        "Instant loan kedaikum nu {o} la apply panninen. Processing fee {a} rupees {upi} ku anuppinen. Loan varala, innum panam kekuraanga. Contact {p}",
        "கடன் தருவதாக கூறி {u} இணையதளத்தில் ஆதார் மற்றும் OTP கேட்டார்கள். ரூ {a} கட்டணமாக {upi} க்கு செலுத்தினேன். கடன் வரவில்லை.",
        "I received a KYC update link {u} in the name of Marudham Bank. I entered my net banking password and Rs {a} was debited.",
    ]),
    "invest": (FRAUD, "Investment / Trading / Task Fraud", [
        "Added to Telegram group {t}. They promised to double money through {u}. I invested Rs {a} by UPI to {upi}. Now withdrawal is blocked.",
        "Trading la daily 20% return nu solli {o} la invest panna sonnaanga. {upi} ku {a} panam potten. Telegram {t}. Ippo withdraw panna mudiyala.",
        "Lost Rs {a} in fake share trading site {u}. The admin of {t} gave UPI id {upi} and said SEBI approved.",
        "பங்குச்சந்தை முதலீடு என்று {t} டெலிகிராம் குழுவில் சேர்த்தார்கள். {u} தளத்தில் ரூ {a} முதலீடு செய்தேன். {upi} க்கு அனுப்பினேன். பணம் திரும்ப வரவில்லை.",
    ]),
    "shop": (FRAUD, "Fake Online Shopping Website", [
        "Ordered a mixer from {u} after seeing an ad on Instagram. Paid Rs {a} to {upi}. No delivery and WhatsApp {p} blocked me.",
        "Festival offer nu {o} la TV order panninen. {upi} ku {a} panam katten. Product varala, {p} call edukkala.",
        "95% offer என்று {u} தளத்தில் பொருள் வாங்கினேன். ரூ {a} செலுத்தினேன். பொருள் வரவில்லை.",
    ]),
    "parcel": (FRAUD, "Courier / Parcel Scam", [
        "Got a message that my parcel is held by customs. Opened {u} and paid Rs {a} to {upi}. The caller {p} then asked for more.",
        "Parcel customs la maatikichu nu {p} call panninaanga. {o} la {a} rupees {upi} ku katten. Parcel eh illa.",
        "பார்சல் சுங்கத்தில் உள்ளது என்று {u} இணைப்பை அனுப்பினார்கள். ரூ {a} {upi} க்கு செலுத்தினேன்.",
    ]),
}

# Site -> number of complaints. The bill network matches the abstract: 14 complaints, 9 sites (6 once, 2 twice, 1 four times).
SEED = {"bill": [("kpb-bill-pay.example", 4), ("kpb-billpay.test", 2), ("kaveripower-bill.example", 2), ("kaveri-power.test", 1), ("kpb-dues.example", 1),
                 ("kpb-powerbill.invalid", 1), ("kaverip0wer.example", 1), ("kpb-disconnection.test", 1), ("kaveripower.test", 1)],
        "loan": [("marudham-loan.example", 2), ("marudham-instantloan.test", 2), ("marudhambank-kyc.example", 2), ("quickrupee-loan.example", 1), ("marudham-bank.test", 1)],
        "invest": [("velgrow-trade.example", 2), ("velgrow-invest.test", 2), ("velgrowpro.example", 1), ("vaigai-securities.test", 1), ("velgrow-vip.example", 1),
                   ("vaigaisecurities-app.example", 1)],
        "shop": [("pothigai-offers.example", 2), ("pothigaistores-sale.test", 2), ("thiruvizha-deals.example", 1), ("pothigai-outlet.invalid", 1)]}
TODAY = {"parcel": [("nila-courier-customs.example", 2), ("nilacourier-track.test", 1), ("nila-parcel-fee.example", 1)],
         "bill": [("kpb-bill-pay.example", 1), ("kaveripower-bill.example", 1)], "invest": [("velgrow-trade.example", 1)], "loan": [("marudham-loan.example", 1)]}
GENUINE = [
    ("Any Other Cyber Crime", "Other", "Ordered jasmine flowers from https://madurai-malli.example for a function. Delivery came one day late and they are not refunding Rs 850. Shop number 5555590001.", 850),
    ("Any Other Cyber Crime", "Other", "While paying semester fees at https://sangamcollege.example the amount Rs 12500 was debited two times. Please help to get the refund.", 12500),
    ("Any Other Cyber Crime", "Other", "I paid my bill on the official site https://kaveripower.example but the receipt has not come. Amount Rs 1320.", 1320),
]


def _hide(domain: str, r: random.Random) -> str:
    """Victims often write links in a broken way. The extractor has to repair them."""
    return r.choice([domain.replace(".", " dot "), domain.replace(".", "[.]"), "hxxps://" + domain, domain.replace(".", " . ")])


def _rows(plan: dict, genuine: list, start: int, first: date, last: date, seed: int) -> list[dict]:
    r = random.Random(seed)
    jobs = []
    for net, sites in plan.items():
        for d, n in sites:
            jobs += [(net, d)] * n
    r.shuffle(jobs)
    used: dict[str, int] = {}
    out, span = [], (last - first).days
    total = len(jobs) + len(genuine)
    for i in range(total):
        day = first + timedelta(days=round(i * span / max(total - 1, 1)))
        dist, ps = r.choice(PLACES)
        row = dict.fromkeys(COLUMNS, "")
        if i < len(jobs):
            net, d = jobs[i]
            s = mw.SITES[d]
            cat, sub, texts = T[net]
            k = used[net] = used.get(net, -1) + 1
            amount = r.choice([1498, 2999, 5000, 7600, 12400, 25000, 48000, 99000])
            tele = f"@{s['telegram']}" if s["telegram"] else ""
            row["_site"] = d  # the right answer, read only by the scoreboard and never exported
            row["Crime Additional Information"] = texts[k % len(texts)].format(
                u=r.choice([f"https://{d}/", d, f"www.{d}", f"http://{d}"]), o=_hide(d, r), p=s["phone"], a=amount, upi=s["upi"][0], t=tele)
            # Suspect columns are often left empty in the real export.
            if r.random() < 0.5:
                row["Suspect Website / URL"] = d
            if s["phone"] and (r.random() < 0.6 or s["result"] != "Opened"):
                row["Suspect Mobile No."] = s["phone"]
            if r.random() < 0.6 or s["result"] != "Opened":
                row["Suspect UPI ID"] = s["upi"][0]
            if tele and r.random() < 0.5:
                row["Suspect Social Media ID"] = "https://t.me/" + s["telegram"]
        else:
            cat, sub, text, amount = genuine[i - len(jobs)]
            row["Crime Additional Information"] = text
        row.update({
            "Acknowledgement No.": f"2{day:%y}{start + i:011d}", "Category of Complaint": cat, "Sub Category of Complaint": sub,
            "Incident Date & Time": datetime.combine(day - timedelta(days=r.randrange(0, 2)), time(r.randrange(7, 23), r.randrange(60))),
            "Complaint Date": day, "State": "Tamil Nadu", "District": dist, "Police Station": f"{ps} Cyber Crime PS",
            "Complainant Name": NAMES[(start + i * 7) % len(NAMES)], "Complainant Mobile": f"55555{start % 10}{i:04d}", "Amount Lost (INR)": amount,
            "Transaction ID / UTR": f"DEMO{r.randrange(10**8):08d}", "Status": "Under process"})
        out.append(row)
    return out


def seed_rows() -> list[dict]:
    t = date.today()
    return _rows(SEED, GENUINE, 7_100_000, t - timedelta(days=26), t - timedelta(days=1), 11)


def today_rows() -> list[dict]:
    t = date.today()
    return _rows(TODAY, [], 7_200_000, t, t, 5)


def to_xlsx(rows: list[dict]) -> bytes:
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "NCRP Daily Report"
    ws.append(COLUMNS)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
    for row in rows:
        ws.append([row[c] for c in COLUMNS])
    for i, c in enumerate(COLUMNS):
        ws.column_dimensions[ws.cell(1, i + 1).column_letter].width = 60 if c.startswith("Crime") else 20
    ws.freeze_panes = "B2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
