"""Checks watched sites again and raises an alert for each change (PS2 item p)."""
import threading
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import SessionLocal
from ..models import Alert, Site
from . import audit, engine, network, pageparser, pipeline

IMPORTANT = {"Payment ID", "Server (IP)", "Availability", "Blacklist", "Payment gateway", "Related site"}


def snapshot(s: Site) -> dict[str, str]:
    i, p, ssl = s.intel, s.page, s.intel.get("ssl") or {}
    return {"Server (IP)": i.get("ip", ""), "DNS": ", ".join(i.get("ns", []) + i.get("mx", [])), "Hosting": i.get("host", ""), "Registrar": i.get("registrar", ""),
            "Certificate": f"{ssl.get('issuer', '')} {ssl.get('serial', '')}".strip(), "Payment gateway": p.get("gateway", ""), "Payment ID": ", ".join(sorted(p.get("upi", []))),
            "Availability": p.get("result", ""), "Blacklist": s.blacklist.get("status", "")}


def run(db: Session, who, only: list[int] | None = None) -> dict:
    with pipeline.busy:
        q = select(Site).where(Site.id.in_(only)) if only else select(Site).where(Site.watched)
        sites = list(db.scalars(q.order_by(Site.id)))
        before = {s.id: (snapshot(s), s.dna, s.network_id) for s in sites}
        members = {s.id for s in db.scalars(select(Site).where(Site.network_id.is_not(None)))}
        for s in sites:
            s.check_no += 1
            engine.inspect(db, s)
        engine.score_all(db)
        network.rebuild(db)
        engine.score_all(db)
        alerts = []
        for s in sites:
            old, dna, net = before[s.id]
            new = snapshot(s)
            down = new["Availability"] != "Opened"
            for field, value in new.items():
                # A page that is offline has no payment ID, which is not a change of payment ID.
                if value != old[field] and not (down and field in ("Payment ID", "Payment gateway")):
                    alerts.append(Alert(site=s, field=field, old=old[field] or "none", new=value or "none", important=field in IMPORTANT))
            if dna and s.dna and pageparser.similarity(dna, s.dna) < 0.75:
                alerts.append(Alert(site=s, field="Page content", old="Earlier design", new="The page looks different now", important=True))
            if s.network_id and not net and s.id not in members:
                alerts.append(Alert(site=s, field="Related site", old="Not linked", new=f"Now linked to {s.network.name}", important=True))
        db.add_all(alerts)
        audit.log(db, who, "Watch list checked", f"{len(sites)} sites", f"{len(alerts)} changes")
        db.commit()
        return dict(checked=len(sites), changes=len(alerts), important=sum(a.important for a in alerts))


def start_timer() -> None:
    minutes = get_settings().monitor_minutes
    if minutes <= 0:
        return

    def loop():
        while True:
            time.sleep(minutes * 60)
            try:
                with SessionLocal() as db:
                    run(db, "SILAMBU timer")
            except Exception:
                pipeline.log.exception("Timed check failed")

    threading.Thread(target=loop, daemon=True).start()
