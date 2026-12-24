"""Real internet access, used only when DATA_MODE=live.

Safety: only GET requests leave this machine, forms are never sent, downloads are blocked, and addresses
inside the police network are refused.
"""
import ipaddress
import json
import socket
import ssl
from datetime import datetime, timezone

import dns.resolver
import httpx

# Tests set this to reach a local page. Never enable it in use.
ALLOW_PRIVATE = False

PHONE_UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
_FIND_HIDDEN = """() => { const out = []; for (const e of document.querySelectorAll('body *')) {
  const t = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(' ').trim(); if (t.length < 20) continue;
  const s = getComputedStyle(e), r = e.getBoundingClientRect(); const same = s.color === s.backgroundColor && s.backgroundColor !== 'rgba(0, 0, 0, 0)';
  if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .05 || parseFloat(s.fontSize) < 2 || same || r.right < 0 || r.bottom < 0) out.push(t.slice(0, 600)); }
  return out.slice(0, 30); }"""


# A redirect does not pass through the request guard, so the browser itself also refuses to connect to these.
_INSIDE = ["localhost", "*.localhost", "*.local", "*.internal", "127.*", "10.*", "192.168.*", "169.254.*", "0.*", *(f"172.{n}.*" for n in range(16, 32)), *(f"100.{n}.*" for n in range(64, 128)), "[*]"]


def _launch_args() -> list[str]:
    return [] if ALLOW_PRIVATE else ["--host-resolver-rules=" + ", ".join(f"MAP {h} ~NOTFOUND" for h in _INSIDE)]


def is_public(host: str) -> bool:
    if ALLOW_PRIVATE:
        return True
    try:
        return all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(host, None))
    except (OSError, ValueError):
        return False


def _reason(status: int | None, text: str) -> str:
    low = text.lower()[:3000]
    if status in (404, 410) or (status or 0) >= 500:
        return "Page unavailable"
    if "captcha" in low or "checking your browser" in low or "verify you are human" in low:
        return "CAPTCHA or bot protection"
    if "account suspended" in low or "account has been suspended" in low:
        return "Account suspended"
    if "domain has expired" in low or "domain expired" in low:
        return "Domain expired"
    if status == 451 or "not available in your" in low:
        return "Geo-blocked"
    if status in (401, 403):
        return "Access denied"
    return "Opened"


def open_page(url: str, view: str = "phone") -> dict:
    """Opens a page in a throw-away browser and takes a picture. Returns the same shape as mockworld.page."""
    from urllib.parse import urlparse

    from playwright.sync_api import Error, TimeoutError as Timeout, sync_playwright

    host = urlparse(url).hostname or ""
    blank = dict(status=None, final_url=url, redirects=[], html="", shot=None, hidden=[])
    try:
        socket.getaddrinfo(host, None)
    except OSError:
        return dict(blank, result="DNS resolution failure")
    if not is_public(host):
        return dict(blank, result="Access denied")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=_launch_args())
        size = {"width": 390, "height": 844} if view == "phone" else {"width": 1280, "height": 800}
        ctx = browser.new_context(viewport=size, user_agent=PHONE_UA if view == "phone" else None, is_mobile=view == "phone", locale="en-IN",
                                  timezone_id="Asia/Kolkata", accept_downloads=False, service_workers="block")

        def guard(route):
            r = route.request
            h = urlparse(r.url).hostname or ""
            ok = r.method == "GET" and (r.url.startswith(("data:", "blob:")) or is_public(h))
            return route.continue_() if ok else route.abort()

        ctx.route("**/*", guard)
        page = ctx.new_page()
        try:
            resp = page.goto(url, timeout=25_000, wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            hops, req = [], resp.request if resp else None
            while req and req.redirected_from:
                req = req.redirected_from
                hops.insert(0, req.url)
            if not all(is_public(urlparse(u).hostname or "") for u in [*hops, page.url]):
                return dict(blank, result="Access denied")
            html, status = page.content(), resp.status if resp else None
            return dict(result=_reason(status, page.inner_text("body")), status=status, final_url=page.url, redirects=hops, html=html[:2_000_000],
                        shot=page.screenshot(full_page=False), hidden=page.evaluate(_FIND_HIDDEN))
        except Timeout:
            return dict(blank, result="Timeout")
        except Error as e:
            return dict(blank, result="DNS resolution failure" if "NAME_NOT_RESOLVED" in str(e) else "Page unavailable")
        finally:
            browser.close()


def _dns(domain: str, kind: str) -> list[str]:
    try:
        return sorted(r.to_text().rstrip(".") for r in dns.resolver.resolve(domain, kind, lifetime=6))
    except Exception:  # dnspython raises many kinds; any of them means "not available"
        return []


def _rdap(path: str) -> dict:
    try:
        with httpx.Client(timeout=12, follow_redirects=True) as c:
            r = c.get(f"https://rdap.org/{path}")
            return r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, json.JSONDecodeError):
        return {}


def _entity(rdap: dict, role: str) -> dict:
    stack = list(rdap.get("entities", []))
    while stack:
        e = stack.pop(0)
        if role in e.get("roles", []):
            card = {f[0]: f[3] for f in e.get("vcardArray", [None, []])[1] if len(f) > 3}
            return dict(name=card.get("fn") or card.get("org") or e.get("handle", ""), email=card.get("email", ""))
        stack += e.get("entities", [])
    return {}


def _certificate(domain: str) -> dict:
    try:
        with socket.create_connection((domain, 443), timeout=8) as s, ssl.create_default_context().wrap_socket(s, server_hostname=domain) as t:
            c = t.getpeercert()
        day = lambda k: datetime.fromtimestamp(ssl.cert_time_to_seconds(c[k]), timezone.utc).date().isoformat()  # noqa: E731
        issuer = dict(x[0] for x in c["issuer"]).get("organizationName", "")
        return dict(issuer=issuer, serial=c["serialNumber"], shared=False, valid_from=day("notBefore"), valid_to=day("notAfter"),
                    free=issuer in ("Let's Encrypt", "ZeroSSL", "Google Trust Services"), names=[v for _, v in c.get("subjectAltName", [])][:50])
    except (OSError, KeyError, ValueError):
        return {}


def intel(domain: str) -> dict | None:
    ips = _dns(domain, "A")
    reg = _rdap(f"domain/{domain}")
    when = {e["eventAction"]: e["eventDate"][:10] for e in reg.get("events", []) if "eventDate" in e}
    net = _rdap(f"ip/{ips[0]}") if ips else {}
    registrar, owner, abuse = _entity(reg, "registrar"), _entity(reg, "registrant"), _entity(reg, "abuse")
    out = dict(registrar=registrar.get("name", ""), registrar_abuse=abuse.get("email", ""), registrant=owner.get("name", ""), expires=when.get("expiration", ""),
               domain_status=", ".join(reg.get("status", [])), legal_email=owner.get("email", ""), ip=ips[0] if ips else "", asn="", host=net.get("name", ""),
               host_abuse=_entity(net, "abuse").get("email", ""), cdn="Cloudflare" if "cloudflare" in net.get("name", "").lower() else "None seen",
               ns=_dns(domain, "NS"), mx=_dns(domain, "MX"), ssl=_certificate(domain), history=[], source="RDAP, DNS and TLS lookups")
    if reg:
        out["privacy"] = not owner.get("name") or "privacy" in owner["name"].lower() or "redacted" in owner["name"].lower()
    if when.get("registration"):
        out["created"] = when["registration"]
    return out


def certificate_search(words: list[str]) -> list[dict]:
    """Public certificate logs through crt.sh. Only the search word is sent."""
    out: dict[str, dict] = {}
    with httpx.Client(timeout=40, follow_redirects=True) as c:
        for w in words[:4]:
            try:
                rows = c.get("https://crt.sh/", params={"q": f"%{w}%", "output": "json", "exclude": "expired"}).json()
            except (httpx.HTTPError, ValueError):
                continue
            for r in rows[:400]:
                for name in r.get("name_value", "").splitlines():
                    d = name.lower().removeprefix("*.").removeprefix("www.")
                    if "." in d and " " not in d:
                        out.setdefault(d, dict(domain=d, serial=r.get("serial_number"), seen=str(r.get("not_before", ""))[:10]))
    return list(out.values())[:200]
