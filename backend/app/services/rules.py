"""The red-flag rules. Each function returns None (cannot be checked), False (checked, clear) or a reason.

Points, titles and on/off switches live in the database, so officers can change them without touching code.
Negative points are signs that a site is genuine. That is the site's defence.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from ..models import Site

RULES: dict[str, tuple[str, str, int, Callable]] = {}


def rule(code: str, group: str, title: str, points: int):
    def add(fn):
        RULES[code] = (group, title, points, fn)
        return fn
    return add


@dataclass
class World:
    """Everything already known about other sites, prepared once per scoring run."""
    by_ip: dict[str, set[str]] = field(default_factory=dict)
    by_upi: dict[str, set[str]] = field(default_factory=dict)
    by_dna: dict[str, set[str]] = field(default_factory=dict)
    by_ns: dict[str, set[str]] = field(default_factory=dict)
    bad: set[str] = field(default_factory=set)        # confirmed by an officer or blacklisted
    actioned: set[str] = field(default_factory=set)
    trusted: set[str] = field(default_factory=set)
    suspicious: set[str] = field(default_factory=set)
    shared: set[str] = field(default_factory=set)     # services that genuine sites also use


@dataclass
class Case:
    site: Site
    world: World
    complaints: int

    def __post_init__(self):
        s = self.site
        self.d, self.intel, self.page, self.like, self.bl = s.domain, s.intel or {}, s.page or {}, s.lookalike or {}, s.blacklist or {}
        self.text = self.page.get("text", "")
        self.low = self.text.lower()
        created = self.intel.get("created")
        self.age = (date.today() - date.fromisoformat(created)).days if created else None
        self.upi, self.modes = self.page.get("upi", []), self.page.get("modes", [])
        self.ai = (s.ai_answers or {}).get("flags", {})
        self.money = bool(self.modes or self.upi)

    def others(self, index: dict[str, set[str]], keys) -> set[str]:
        return set().union(*(index.get(k, set()) for k in keys if k)) - {self.d} - self.world.trusted

    def says(self, pattern: str) -> str:
        """The first sentence that matches, unless the sentence is a warning such as 'we never ask'."""
        for s in re.split(r"(?<=[.!?])\s+|\n", self.text):
            if re.search(pattern, s, re.I) and not re.search(r"\b(?:never|no one can|subject to)\b", s, re.I):
                return s.strip()[:160]
        return ""


def _names(items, n=3) -> str:
    items = sorted(items)
    return ", ".join(items[:n]) + (f" and {len(items) - n} more" if len(items) > n else "")


# ---------------------------------------------------------------- domain and hosting
@rule("D_NEW", "domain", "Domain registered recently", 8)
def _(c): return None if c.age is None else c.age < 90 and f"Registered only {c.age} days ago."

@rule("D_PRIVACY", "domain", "Owner details hidden", 3)
def _(c): return None if "privacy" not in c.intel else c.intel["privacy"] and "The registration hides who owns the domain."

@rule("D_MOVING", "domain", "Server changes often", 5)
def _(c):
    h = c.intel.get("history")
    return None if h is None else len(h) >= 2 and f"Moved between {len(h) + 1} servers in the last few weeks: {', '.join([x['ip'] for x in h] + [c.intel['ip']])}."

@rule("D_BADHOST", "domain", "Server used by known scam sites", 8)
def _(c):
    ip = c.intel.get("ip")
    if not ip: return None
    bad = c.others(c.world.by_ip, [ip]) & c.world.bad
    return bool(bad) and ip not in c.world.shared and f"Server {ip} also runs {_names(bad)}."

@rule("D_CLUSTER", "domain", "Many suspicious sites on the same server", 6)
def _(c):
    ip = c.intel.get("ip")
    if not ip: return None
    n = c.others(c.world.by_ip, [ip]) & c.world.suspicious
    return len(n) >= 2 and f"{len(n)} other suspicious sites share server {ip}."

@rule("D_LOOKALIKE", "domain", "Copies a known name", 10)
def _(c): return bool(c.like.get("in_domain")) and f"{c.like['how']}. The genuine site is {c.like['domain']}."

@rule("D_BLACKLIST", "domain", "Found on a blacklist", 12)
def _(c):
    if c.bl.get("status", "Unknown") == "Unknown": return None
    return bool(c.bl["hits"]) and f"{c.bl['status']} by {c.bl['hits'][0]['source']} (reliability {c.bl['hits'][0]['reliability']}%)."

@rule("D_SSL", "domain", "Weak or shared certificate", 3)
def _(c):
    ssl = c.intel.get("ssl")
    if not ssl: return None
    if ssl.get("shared"): return f"Certificate {ssl['serial']} is shared with other sites."
    return bool(ssl.get("free")) and c.age is not None and c.age < 30 and "Uses a free certificate issued a few days ago."

@rule("D_DNS", "domain", "Name server used by many scam sites", 4)
def _(c):
    ns = [n for n in c.intel.get("ns", []) if n not in c.world.shared]
    if not c.intel.get("ns"): return None
    x = c.others(c.world.by_ns, ns) & c.world.suspicious
    return len(x) >= 3 and f"{ns[0]} also serves {len(x)} other suspicious sites and no genuine ones."


# ---------------------------------------------------------------- page content
@rule("C_MISLEAD", "content", "False or misleading claims", 5)
def _(c):
    if not c.text: return None
    m = c.says(r"sebi approved|no cibil|no documents|zero risk|police case|bill not updated|held at customs|approved in \d")
    return bool(m) and f"The page says: \u201c{m}\u201d"

@rule("C_IDENTITY", "content", "Pretends to be an official body", 10)
def _(c): return None if not c.text else bool(c.like.get("on_page")) and c.like.get("kind") in ("Government", "Bank", "Investment", "Courier") and f"Presents itself as {c.like['brand']}, but the genuine site is {c.like['domain']}."

@rule("C_RETURNS", "content", "Unrealistic offer or return", 9)
def _(c):
    if not c.text: return None
    m = c.says(r"double your money|guaranteed (?:\d+%|return|approval)|100% guaranteed|\d+% daily|9\d% off")
    return bool(m) and f"The page says: \u201c{m}\u201d"

@rule("C_URGENT", "content", "Pushes people to pay fast", 7)
def _(c):
    if not c.text: return None
    m = c.says(r"tonight|immediately|last \d+ hours|before midnight|only today|closes today|seats left|disconnect")
    return bool(m) and f"The page says: \u201c{m}\u201d"

@rule("C_SENSITIVE", "content", "Asks for secret details", 10)
def _(c): return None if not c.text else bool(c.page.get("asks")) and f"The form asks for {', '.join(c.page['asks'])}."

@rule("C_SUPPORT", "content", "Only a mobile number for support", 4)
def _(c): return None if not c.text else bool(c.page.get("phones") or c.page.get("telegram")) and not re.search(r"office line|\b0\d{2,4}-\d{6,8}\b", c.low) and "No office address or landline. Only a personal mobile number or Telegram."

@rule("C_LOGIN", "content", "Fake login page", 6)
def _(c): return None if not c.text else any("password" in a or a == "OTP" for a in c.page.get("asks", [])) and bool(c.like) and f"Collects login details in the name of {c.like.get('brand')}."

@rule("C_BRAND", "content", "Name on the page does not match the address", 7)
def _(c): return None if not c.text else bool(c.like.get("on_page")) and f"The page says {c.like['brand']}, but the address is {c.d}."

@rule("C_REDIRECT", "content", "Suspicious redirect", 4)
def _(c):
    e = c.site.page.get("redirects")
    return None if e is None else bool(e) and c.age is not None and c.age < 180 and "The link sends visitors to another page before it opens."

@rule("C_NEWRISK", "content", "New site with high-risk content", 4)
def _(c): return None if not c.text or c.age is None else c.age < 60 and bool(c.page.get("asks") or c.says(r"guaranteed|double your money|9\d% off")) and "The site is new and already asks for money or secret details."

@rule("C_COPY", "content", "Same page design as a known scam", 9)
def _(c):
    if not c.site.dna_group: return None
    same = c.others(c.world.by_dna, [c.site.dna_group]) & c.world.bad
    return bool(same) and f"Scam DNA matches {_names(same)}."

@rule("C_TRAP", "content", "Hidden text written to fool AI", 12)
def _(c): return None if not c.text else bool(c.page.get("ai_trap")) and f"Hidden in the code: \u201c{c.page['ai_trap'][:140]}\u201d"

@rule("C_CLOAK", "content", "Shows different pages to different visitors", 8)
def _(c): return None if "cloaked" not in c.page else c.page["cloaked"] and "A phone sees the scam page. A computer sees a harmless one."


# ---------------------------------------------------------------- payment (the 16 payment red flags in PS2)
_PERSONAL = "The payment goes to a personal-style UPI ID, not a registered business"

@rule("P_ANON", "payment", "Anonymous money transfer", 8)
def _(c): return None if not c.money else bool(c.page.get("crypto")) and "Accepts crypto, which hides who receives the money."

@rule("P_PERSONAL", "payment", "Pay into a personal account", 8)
def _(c): return None if not c.money else bool(c.upi or c.page.get("accounts")) and not c.page.get("gateway") and f"{_PERSONAL}: {', '.join(c.upi[:2]) or c.page['accounts'][0]}."

@rule("P_THIRD", "payment", "Pay an unrelated person or company", 6)
def _(c): return None if not c.money else bool(c.page.get("accounts")) and bool(c.like) and f"Bank account {c.page['accounts'][0]} is not in the name of {c.like['brand']}."

@rule("P_MISMATCH", "payment", "UPI ID does not match the business", 7)
def _(c):
    if not c.upi: return None
    from .correlate import plain
    name = plain((c.like.get("domain") or c.d).split(".")[0])
    odd = [u for u in c.upi if plain(u.split("@")[0]) not in name and name not in plain(u.split("@")[0])]
    return bool(odd) and bool(c.like) and f"{odd[0]} does not belong to {c.like['brand']}."

@rule("P_MULTI", "payment", "Several unrelated payment IDs", 5)
def _(c): return None if not c.money else len(c.upi) + len(c.page.get("accounts", [])) + len(c.page.get("crypto", [])) > 1 and "Offers more than one unrelated place to send money."

@rule("P_LINK", "payment", "Payment link goes to an unknown site", 6)
def _(c): return None if "Payment link" not in c.modes else not c.page.get("gateway") and "The payment link does not go to a known gateway."

@rule("P_GATEWAY", "payment", "No recognised payment gateway", 5)
def _(c): return None if not c.money else not c.page.get("gateway") and "Takes payments without any recognised gateway."

@rule("P_ILLEGAL", "payment", "Unauthorised gateway", 8)
def _(c): return None if not c.page.get("gateway") else c.page["gateway"] in c.world.bad and f"{c.page['gateway']} is on the blocked gateway list."

@rule("P_GWMISMATCH", "payment", "Gateway does not match the site", 5)
def _(c): return None if not c.page.get("gateway") else bool(c.like) and "The gateway account is not in the brand's name."

@rule("P_OFFSITE", "payment", "Payment page on another suspicious site", 6)
def _(c): return None if not c.money else any(x.split("/")[2] in c.world.suspicious for x in c.page.get("links", []) if x.startswith("http") and x.count("/") >= 2) and "The payment page is on another suspicious site."

@rule("P_CRYPTO", "payment", "Asks for crypto", 10)
def _(c): return None if not c.money else "Cryptocurrency" in c.modes and "Asks people to pay in cryptocurrency."

@rule("P_GIFT", "payment", "Asks for gift cards", 10)
def _(c): return None if not c.money else "Gift card" in c.modes and "Asks people to pay with gift cards or vouchers."

@rule("P_QR", "payment", "QR code does not show who gets paid", 5)
def _(c): return None if not c.page.get("has_qr") else not re.search(r"payee name|beneficiary", c.low) and "The QR code gives no receiver name."

@rule("P_METHOD", "payment", "Payment method does not suit the business", 4)
def _(c): return None if not c.money else bool(c.like.get("on_page")) and c.like.get("kind") in ("Government", "Bank", "Investment", "Courier") and bool(c.upi) and f"A {c.like['kind'].lower()} service would not collect money on a private UPI ID."

@rule("P_CHANGED", "payment", "Payment ID keeps changing", 6)
def _(c): return None if not c.money or not c.site.check_no else bool((c.site.payment or {}).get("changed")) and f"The payment ID changed from {c.site.payment['changed']}."

@rule("P_IMAGE", "payment", "Payment details given as text or image", 4)
def _(c): return None if not c.money else bool(c.upi) and not c.page.get("gateway") and "Payment details are typed on the page instead of a proper payment form."


# ---------------------------------------------------------------- earlier cases
@rule("I_NCRP", "history", "Named in several complaints", 6)
def _(c): return c.complaints >= 2 and f"{c.complaints} victims named this site."

@rule("I_REPORT", "history", "Earlier internal report", 4)
def _(c): return any("internal" in h["source"].lower() for h in c.bl.get("hits", [])) and "Already in the Cyber Crime Wing's own records."

@rule("I_ACTION", "history", "Blocked or taken down before", 6)
def _(c): return any(h["action"] for h in c.bl.get("hits", [])) and next(h["action"] for h in c.bl["hits"] if h["action"]) + "."

@rule("I_BLASSOC", "history", "Linked to a blacklisted site", 5)
def _(c):
    x = (c.others(c.world.by_upi, c.upi) | (c.others(c.world.by_dna, [c.site.dna_group]))) & c.world.bad
    return bool(x) and f"Shares a payment ID or page design with {_names(x)}."

@rule("I_REPEATPAY", "history", "Same payment ID on other sites", 8)
def _(c):
    if not c.upi: return None
    x = c.others(c.world.by_upi, c.upi)
    return bool(x) and f"{c.upi[0]} is also used by {_names(x)}."

@rule("I_SIMILAR", "history", "Looks like other reported sites", 5)
def _(c):
    if not c.site.dna_group: return None
    x = c.others(c.world.by_dna, [c.site.dna_group])
    return len(x) >= 2 and f"{len(x)} other sites use the same page design."


# ---------------------------------------------------------------- signs of a genuine site
@rule("T_OLD", "genuine", "Domain has existed for years", -20)
def _(c): return None if c.age is None else c.age > 700 and f"Registered {c.age // 365} years ago."

@rule("T_LISTED", "genuine", "On the genuine sites list", -60)
def _(c): return c.site.trusted and "This is the official site of a known organisation."

@rule("T_GATEWAY", "genuine", "Uses a recognised payment gateway", -10)
def _(c): return None if not c.money else bool(c.page.get("gateway")) and c.page["gateway"] not in c.world.bad and f"Payments go through {c.page['gateway']}."

@rule("T_OWNER", "genuine", "Owner details are public", -8)
def _(c): return None if "privacy" not in c.intel else not c.intel["privacy"] and f"Registered to {c.intel.get('registrant') or 'a named owner'}."

@rule("T_CONTACT", "genuine", "Gives an address and office line", -5)
def _(c): return None if not c.text else bool(re.search(r"office line 0\d|\b0\d{2,4}-\d{6,8}\b", c.low)) and "Shows a street address and a landline number."
