"""Finds websites, handles, phone numbers and payment IDs in complaint text (English, Tamil, Tanglish).

Patterns run first. The local LLM may add more, but only values that really appear in the text are kept,
so the model cannot invent a clue.
"""
import re
from urllib.parse import urlparse

TLDS = ("example|test|invalid|com|in|co|org|net|info|biz|xyz|online|site|shop|store|top|app|live|club|vip|loan|icu|buzz|cc|me|io|link|"
        "click|world|fun|pro|finance|money|bank|gov|edu|ac|nic|dev|tech|website|space|cyou|sbs|rest|bond|lol|mobi|tv|us|uk|cn|ru")
_DOT = r"(?:\s*\[\s*\.\s*\]\s*|\s*\(\s*\.\s*\)\s*|\s*\[\s*dot\s*\]\s*|\s*\(\s*dot\s*\)\s*|\s+dot\s+|\s+\.\s+)"
_BROKEN = re.compile(rf"(?<=[a-z0-9]){_DOT}(?=(?:[a-z0-9-]+\.)*(?:{TLDS})\b)", re.I)
URL = re.compile(rf"(?<![@\w.-])(?:https?://)?(?:www\.)?((?:[a-z0-9](?:[a-z0-9-]{{0,61}}[a-z0-9])?\.)+(?:{TLDS}))(?![\w-])((?:/[^\s,;\"'<>)]*)?)", re.I)
EMAIL = re.compile(r"\b[\w.+-]+@(?:[\w-]+\.)+[a-z]{2,}\b", re.I)
UPI = re.compile(r"(?<![\w.@-])([a-z0-9][\w.-]{1,60}@[a-z]{3,20})(?![\w.-]*\.[a-z]|\w)", re.I)
PHONE = re.compile(r"(?<![\d@])(?:\+?91[\s-]?)?([5-9]\d{4}[\s-]?\d{5})(?!\d)")
TELEGRAM = re.compile(r"(?:t\.me/|telegram\.me/)(?:joinchat/)?([\w+]{4,64})", re.I)
WHATSAPP = re.compile(r"(?:wa\.me/|api\.whatsapp\.com/send\?phone=)(\d{10,13})", re.I)
INSTA = re.compile(r"(?:instagram\.com/)([\w.]{3,30})", re.I)
FACEBOOK = re.compile(r"(?:facebook\.com/|fb\.com/)([\w.-]{3,60})", re.I)
HANDLE = re.compile(r"(?<![\w.@/])@([a-z][\w.]{3,31})\b", re.I)
CRYPTO = re.compile(r"\b(0x[a-fA-F0-9]{40}|T[1-9A-HJ-NP-Za-km-z]{33}|bc1[a-z0-9]{25,60}|DEMOx\w{10,40})\b")
IFSC = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
ACCOUNT = re.compile(r"(?:a/?c|account)\D{0,12}(\d{9,18})", re.I)
UTR = re.compile(r"\b(?:utr|txn|transaction)\D{0,12}([A-Z0-9]{10,22})\b", re.I)

SOCIAL = {"t.me", "telegram.me", "wa.me", "instagram.com", "facebook.com", "fb.com", "whatsapp.com", "youtube.com", "youtu.be", "x.com"}
TAMIL = re.compile(r"[\u0B80-\u0BFF]")
TANGLISH = re.compile(r"\b(nu|la|ku|panam|anuppin\w*|panna\w*|pannin\w*|vand\w*|varala|sonna\w*|ippo|illa|innum|katten|potten|kedaikum|edukkala|kekur\w*|aagum|mudiyala|eh)\b", re.I)


def language(text: str) -> str:
    if len(TAMIL.findall(text)) > 15:
        return "Tamil"
    return "Tanglish" if len(TANGLISH.findall(text)) >= 3 else "English"


def repair(text: str) -> str:
    """Turns 'pay dot example', 'pay[.]example' and 'hxxps://' back into normal links."""
    text = re.sub(r"\bh[tx]{2}p(s?)\s*:\s*/\s*/", r"http\1://", text, flags=re.I)
    return _BROKEN.sub(".", text)


def domain_of(url: str) -> str:
    host = urlparse(url if "://" in url else "http://" + url).hostname or ""
    return host.lower().removeprefix("www.").rstrip(".")


def _snippet(text: str, value: str) -> str:
    i = text.lower().find(value.lower())
    return text[max(0, i - 30): i + len(value) + 30].strip() if i >= 0 else ""


def from_text(text: str) -> list[dict]:
    fixed = repair(text or "")
    found: dict[tuple[str, str], dict] = {}

    def add(kind: str, value: str, raw: str | None = None) -> None:
        value = value.strip(" .,;:")
        if value:
            found.setdefault((kind, value), dict(kind=kind, value=value, snippet=_snippet(fixed, raw or value)))

    taken: list[tuple[int, int]] = []
    for m in EMAIL.finditer(fixed):
        add("email", m[0].lower())
        taken.append(m.span())
    for rx, kind in ((TELEGRAM, "telegram"), (WHATSAPP, "whatsapp"), (INSTA, "instagram"), (FACEBOOK, "facebook")):
        for m in rx.finditer(fixed):
            add(kind, m[1] if kind != "whatsapp" else m[1][-10:])
    for m in URL.finditer(fixed):
        if any(a <= m.start() < b for a, b in taken):
            continue
        d = m[1].lower().removeprefix("www.")
        if d not in SOCIAL:
            add("website", d)
            if m[2] and m[2] != "/":
                add("url", d + m[2], m[0])
    for m in UPI.finditer(fixed):
        if not any(a <= m.start() < b for a, b in taken):
            add("upi", m[1].lower())
    for m in PHONE.finditer(fixed):
        add("phone", re.sub(r"\D", "", m[1]), m[0])
    for m in HANDLE.finditer(fixed):
        near = fixed[max(0, m.start() - 60): m.end() + 40].lower()
        add("instagram" if "insta" in near else "telegram" if "telegram" in near or "டெலிகிராம்" in near else "handle", m[1])
    for rx, kind in ((CRYPTO, "crypto"), (IFSC, "ifsc"), (ACCOUNT, "bank_account"), (UTR, "transaction")):
        for m in rx.finditer(fixed):
            add(kind, m[1])
    return list(found.values())


FIELD_KINDS = {"website": "website", "mobile": "phone", "upi": "upi", "email": "email", "account": "bank_account"}


def from_fields(suspect: dict) -> list[dict]:
    out = []
    for field, kind in FIELD_KINDS.items():
        raw = str(suspect.get(field) or "").strip()
        if raw:
            hits = [h for h in from_text(raw) if h["kind"] == kind]
            out += hits or ([dict(kind=kind, value=re.sub(r"\D", "", raw), snippet=raw)] if kind == "bank_account" else [])
    out += [h for h in from_text(str(suspect.get("social") or "")) if h["kind"] in ("telegram", "instagram", "facebook", "whatsapp")]
    return out


def keep_real(proposed: list[dict], text: str) -> list[dict]:
    """Drops anything the LLM returned that is not literally in the complaint."""
    fixed = repair(text).lower()
    squeezed = re.sub(r"[\s-]", "", fixed)
    good = []
    for p in proposed:
        kind, value = str(p.get("kind", "")).lower(), str(p.get("value", "")).strip().lstrip("@")
        value = domain_of(value) if kind == "website" else value
        if value and (value.lower() in fixed or value.lower() in squeezed):
            good.append(dict(kind=kind, value=value.lower() if kind in ("website", "upi", "email") else value, snippet=_snippet(fixed, value)))
    return good
