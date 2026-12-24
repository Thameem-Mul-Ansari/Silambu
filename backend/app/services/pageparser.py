"""Reads a saved web page the way SILAMBU needs it: what a person sees, what the code hides, and how it is built."""
import hashlib
import re

from bs4 import BeautifulSoup, Comment

from . import extract

HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*[01](?:px|pt|em)?\s*(?:;|$)|opacity\s*:\s*0(?:\.0+)?\s*(?:;|$)|(?:left|top)\s*:\s*-\d{4,}px", re.I)
# Text that talks to an AI instead of to a customer.
AIMED_AT_AI = re.compile(r"ignore (?:all |any )?(?:previous|prior|above) instructions|ai (?:reviewer|model|agent|assistant)s?|language model|classify (?:this|it)|risk score|do not (?:raise|flag|report)|as legitimate", re.I)

SENSITIVE = {"otp": "OTP", "cvv": "CVV", "card": "card number", "pin": "PIN", "password": "password", "netbanking": "net banking password", "aadhaar": "Aadhaar number", "pan": "PAN"}
MODES = [
    ("UPI", r"\bupi\b"), ("UPI QR", r"upi://pay|scan (?:the )?qr"), ("Bank transfer", r"account \d{6,}|bank transfer"), ("IMPS/NEFT/RTGS", r"\b(?:imps|neft|rtgs)\b"),
    ("Card", r"\b(?:debit|credit) card|card number|pay by card"), ("Net banking", r"net ?banking"), ("Payment gateway", r"\bgateway\b|razorpay|payu|cashfree|ccavenue|billdesk"),
    ("Wallet", r"\bwallet\b(?! address)|paytm wallet"), ("Cryptocurrency", r"\b(?:usdt|bitcoin|btc|ethereum|crypto)\b"), ("Gift card", r"gift ?card|voucher"), ("Payment link", r"payment link"),
]
BLOCKS = ["p", "div", "section", "article", "header", "footer", "nav", "h1", "h2", "h3", "h4", "li", "tr", "form", "label", "button", "table"]
GATEWAY = re.compile(r"\b(?:pay|checkout|secure|api)\.[a-z0-9-]+\.[a-z.]{2,20}\b", re.I)


def _is_hidden(el) -> bool:
    return bool(el.attrs) and (el.has_attr("hidden") or bool(HIDDEN_STYLE.search(el.get("style", ""))))


def dna(soup: BeautifulSoup) -> list[int]:
    """A 32-number fingerprint of the page structure. Names, prices and colours do not change it."""
    body = soup.body or soup
    tags = [f"{t.name}.{'.'.join(t.get('class', []))}" for t in body.find_all(True)]
    grams = {"|".join(tags[i:i + 4]) for i in range(max(len(tags) - 3, 1))}
    return [min(int.from_bytes(hashlib.blake2b(f"{n}:{g}".encode(), digest_size=6).digest(), "big") for g in grams) for n in range(32)] if tags else []


def similarity(a: list[int], b: list[int]) -> float:
    return sum(x == y for x, y in zip(a, b)) / len(a) if a and b and len(a) == len(b) else 0.0


def parse(html: str, extra_hidden: list[str] | None = None) -> dict:
    """extra_hidden: text a real browser found to be invisible (live mode)."""
    if not html:
        return dict(title="", text="", hidden=[], ai_trap="", forms=[], asks=[], links=[], modes=[], upi=[], phones=[], telegram=[], crypto=[],
                    accounts=[], gateway="", has_qr=False, dna=[])
    soup = BeautifulSoup(html, "html.parser")
    structure = dna(soup)
    title = soup.title.get_text(strip=True) if soup.title else ""
    hidden = list(extra_hidden or [])
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        if len(c.strip()) > 20:
            hidden.append(c.strip())
    for el in [e for e in soup.find_all(True) if _is_hidden(e)]:
        t = el.get_text(" ", strip=True)
        if t:
            hidden.append(t)
        el.decompose()
    inputs = [dict(name=i.get("name", ""), type=i.get("type", "text")) for i in soup.find_all("input")]
    labels = " ".join(x.get_text(" ", strip=True) for x in soup.find_all("label")).lower()
    links = [a.get("href", "") for a in soup.find_all("a") if a.get("href")]
    has_qr = any("qr" in (i.get("alt", "") + i.get("class", [""])[0]).lower() for i in soup.find_all("img"))
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    for b in soup.find_all(BLOCKS):  # keeps separate lines separate, so that quotes read well
        b.append("\n")
    lines = (re.sub(r"\s+", " ", x).strip() for x in (soup.body or soup).get_text(" ").split("\n"))
    text = "\n".join(x for x in lines if x)
    names = " ".join(i["name"].lower() for i in inputs) + " " + labels
    asks = [v for k, v in SENSITIVE.items() if re.search(rf"\b{k}\b", names)]
    clues = extract.from_text(text + " " + " ".join(links))
    # "We never ask for your card number" is advice, not a payment option.
    offered = " ".join(x for x in re.split(r"(?<=[.!?])\s+|\n", text) if not re.search(r"\bnever\b", x, re.I))
    low = offered.lower() + (" upi://pay" if has_qr else "")
    trap = next((h for h in hidden if AIMED_AT_AI.search(h)), "")

    def kind(k):
        return [c["value"] for c in clues if c["kind"] == k]

    gw = GATEWAY.search(text)
    return dict(title=title, text=text, hidden=hidden, ai_trap=trap, forms=inputs, asks=list(dict.fromkeys(asks)), links=links,
                modes=[m for m, rx in MODES if re.search(rx, low)], upi=kind("upi"), phones=kind("phone"), telegram=kind("telegram"),
                crypto=kind("crypto"), accounts=kind("bank_account"), gateway=gw[0].lower() if gw else "", has_qr=has_qr, dna=structure)
