from datetime import date, datetime, timezone

from sqlalchemy import (ARRAY, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    rank: Mapped[str] = mapped_column(String(80), default="")
    role: Mapped[str] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Raised on sign-out, password change or disable, which ends every old session.
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Batch(Base):
    __tablename__ = "batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued running done failed
    step: Mapped[str] = mapped_column(String(20), default="upload")
    total: Mapped[int] = mapped_column(Integer, default=0)
    done: Mapped[int] = mapped_column(Integer, default=0)
    stats: Mapped[dict] = mapped_column(JSONB, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")


class Complaint(Base):
    __tablename__ = "complaints"
    id: Mapped[int] = mapped_column(primary_key=True)
    ack_no: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("batches.id", ondelete="SET NULL"), index=True)
    category: Mapped[str] = mapped_column(String(160), default="")
    sub_category: Mapped[str] = mapped_column(String(160), default="")
    incident_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reported_on: Mapped[date | None] = mapped_column(Date, index=True)
    district: Mapped[str] = mapped_column(String(80), default="")
    police_station: Mapped[str] = mapped_column(String(120), default="")
    complainant: Mapped[str] = mapped_column(String(120), default="")
    complainant_mobile: Mapped[str] = mapped_column(String(20), default="")
    amount: Mapped[float] = mapped_column(Float, default=0)
    narrative: Mapped[str] = mapped_column(Text, default="")
    suspect: Mapped[dict] = mapped_column(JSONB, default=dict)
    language: Mapped[str] = mapped_column(String(20), default="English")
    embedding: Mapped[list[float] | None] = mapped_column(ARRAY(Float))
    embed_engine: Mapped[str] = mapped_column(String(80), default="")

    links: Mapped[list["ComplaintIndicator"]] = relationship(back_populates="complaint", cascade="all, delete-orphan")
    sites: Mapped[list["Site"]] = relationship(secondary="site_complaints", back_populates="complaints")


class Indicator(Base):
    __tablename__ = "indicators"
    __table_args__ = (UniqueConstraint("kind", "value"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    value: Mapped[str] = mapped_column(String(500), index=True)
    links: Mapped[list["ComplaintIndicator"]] = relationship(back_populates="indicator", cascade="all, delete-orphan")


class ComplaintIndicator(Base):
    __tablename__ = "complaint_indicators"
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), primary_key=True)
    indicator_id: Mapped[int] = mapped_column(ForeignKey("indicators.id", ondelete="CASCADE"), primary_key=True, index=True)
    found_by: Mapped[str] = mapped_column(String(20))  # pattern, field or ai
    snippet: Mapped[str] = mapped_column(String(300), default="")  # the words as the victim wrote them
    complaint: Mapped[Complaint] = relationship(back_populates="links")
    indicator: Mapped[Indicator] = relationship(back_populates="links")


class Network(Base):
    __tablename__ = "networks"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    hunted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sites: Mapped[list["Site"]] = relationship(back_populates="network")


class Site(Base):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(primary_key=True)
    domain: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    url: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(40), default="New")
    source: Mapped[str] = mapped_column(String(20), default="complaint")  # complaint or hunt
    trusted: Mapped[bool] = mapped_column(Boolean, default=False)
    watched: Mapped[bool] = mapped_column(Boolean, default=False)
    intel: Mapped[dict] = mapped_column(JSONB, default=dict)
    page: Mapped[dict] = mapped_column(JSONB, default=dict)
    payment: Mapped[dict] = mapped_column(JSONB, default=dict)
    blacklist: Mapped[dict] = mapped_column(JSONB, default=dict)
    lookalike: Mapped[dict] = mapped_column(JSONB, default=dict)
    ai_answers: Mapped[dict] = mapped_column(JSONB, default=dict)
    dna: Mapped[list] = mapped_column(JSONB, default=list)
    dna_group: Mapped[str] = mapped_column(String(40), default="", index=True)

    risk_score: Mapped[int] = mapped_column(Integer, default=0, index=True)
    payment_score: Mapped[int] = mapped_column(Integer, default=0)
    red_flags: Mapped[int] = mapped_column(Integer, default=0)
    applicable: Mapped[int] = mapped_column(Integer, default=0)
    risk_level: Mapped[str] = mapped_column(String(12), default="Low", index=True)

    website_type: Mapped[str] = mapped_column(String(120), default="")
    fraud_type: Mapped[str] = mapped_column(String(120), default="")
    ai_confidence: Mapped[int] = mapped_column(Integer, default=0)
    ai_unsure: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_reason: Mapped[str] = mapped_column(Text, default="")
    ai_engine: Mapped[str] = mapped_column(String(120), default="rules")
    action: Mapped[str] = mapped_column(String(40), default="Verify")

    verification: Mapped[str] = mapped_column(String(20), default="Pending", index=True)  # Pending Confirmed Rejected Deferred
    verified_type: Mapped[str] = mapped_column(String(120), default="")
    remarks: Mapped[str] = mapped_column(Text, default="")
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_seconds: Mapped[int | None] = mapped_column(Integer)  # how long the officer had the case open

    network_id: Mapped[int | None] = mapped_column(ForeignKey("networks.id", ondelete="SET NULL"), index=True)
    check_no: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    network: Mapped[Network | None] = relationship(back_populates="sites")
    complaints: Mapped[list[Complaint]] = relationship(secondary="site_complaints", back_populates="sites")
    flags: Mapped[list["Flag"]] = relationship(back_populates="site", cascade="all, delete-orphan")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="site", cascade="all, delete-orphan",
                                                      order_by="Evidence.id.desc()")
    verifier: Mapped[User | None] = relationship()


class SiteComplaint(Base):
    __tablename__ = "site_complaints"
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), primary_key=True)
    complaint_id: Mapped[int] = mapped_column(ForeignKey("complaints.id", ondelete="CASCADE"), primary_key=True, index=True)


class Flag(Base):
    """One reason for (red) or against (pearl) a site being a scam."""
    __tablename__ = "flags"
    __table_args__ = (UniqueConstraint("site_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    group: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    points: Mapped[int] = mapped_column(Integer)  # negative for signs of a genuine site
    reason: Mapped[str] = mapped_column(Text)
    found_by: Mapped[str] = mapped_column(String(80), default="rule")
    review: Mapped[str] = mapped_column(String(12), default="Pending")  # Pending Confirmed Rejected
    site: Mapped[Site] = relationship(back_populates="flags")


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    url: Mapped[str] = mapped_column(String(1000))
    final_url: Mapped[str] = mapped_column(String(1000), default="")
    result: Mapped[str] = mapped_column(String(60), default="Opened")
    http_status: Mapped[int | None] = mapped_column(Integer)
    redirects: Mapped[list] = mapped_column(JSONB, default=list)
    title: Mapped[str] = mapped_column(String(300), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    view: Mapped[str] = mapped_column(String(20), default="phone")
    path: Mapped[str] = mapped_column(String(400), default="")
    sha256: Mapped[str] = mapped_column(String(64), default="")
    text_sha256: Mapped[str] = mapped_column(String(64), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    site: Mapped[Site] = relationship(back_populates="evidence")


class HuntCandidate(Base):
    __tablename__ = "hunt_candidates"
    __table_args__ = (UniqueConstraint("network_id", "domain"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    network_id: Mapped[int] = mapped_column(ForeignKey("networks.id", ondelete="CASCADE"), index=True)
    domain: Mapped[str] = mapped_column(String(255))
    clues: Mapped[list] = mapped_column(JSONB, default=list)
    status: Mapped[str] = mapped_column(String(20), default="proposed")  # proposed confirmed rejected weak
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Rule(Base):
    __tablename__ = "rules"
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    group: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    points: Mapped[int] = mapped_column(Integer)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # Officers can add rules that look for words on the page, one phrase per line.
    keywords: Mapped[str] = mapped_column(Text, default="")
    custom: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer, default=0)


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    website_type: Mapped[str] = mapped_column(String(120), unique=True)
    fraud_type: Mapped[str] = mapped_column(String(120), default="")
    keywords: Mapped[str] = mapped_column(Text, default="")
    justification: Mapped[str] = mapped_column(Text, default="")
    provisions: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class BlacklistSource(Base):
    __tablename__ = "blacklist_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True)
    reliability: Mapped[int] = mapped_column(Integer, default=50)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    entries: Mapped[list["BlacklistEntry"]] = relationship(back_populates="source", cascade="all, delete-orphan")


class BlacklistEntry(Base):
    __tablename__ = "blacklist_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("blacklist_sources.id", ondelete="CASCADE"))
    domain: Mapped[str] = mapped_column(String(255), index=True)
    reason: Mapped[str] = mapped_column(String(300), default="")
    listed_on: Mapped[date | None] = mapped_column(Date)
    action_taken: Mapped[str] = mapped_column(String(200), default="")
    source: Mapped[BlacklistSource] = relationship(back_populates="entries")


class Brand(Base):
    """Genuine organisations that scammers copy. Also acts as the whitelist."""
    __tablename__ = "brands"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    domain: Mapped[str] = mapped_column(String(255), unique=True)
    kind: Mapped[str] = mapped_column(String(60), default="")
    aliases: Mapped[str] = mapped_column(Text, default="")  # one per line


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB)


class Notice(Base):
    __tablename__ = "notices"
    id: Mapped[int] = mapped_column(primary_key=True)
    ref_no: Mapped[str] = mapped_column(String(60), unique=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), index=True)
    recipient: Mapped[str] = mapped_column(String(200))
    recipient_email: Mapped[str] = mapped_column(String(200), default="")
    recipient_role: Mapped[str] = mapped_column(String(60), default="Hosting provider")
    body: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="Draft")  # Draft Sent for approval Approved Returned
    comment: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    site: Mapped[Site] = relationship()
    author: Mapped[User] = relationship(foreign_keys=[created_by])
    decider: Mapped[User | None] = relationship(foreign_keys=[decided_by])


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    field: Mapped[str] = mapped_column(String(60))
    old: Mapped[str] = mapped_column(Text, default="")
    new: Mapped[str] = mapped_column(Text, default="")
    important: Mapped[bool] = mapped_column(Boolean, default=False)
    seen: Mapped[bool] = mapped_column(Boolean, default=False)
    site: Mapped[Site] = relationship()


class AuditLog(Base):
    """Every row holds the hash of the row before it, so a later edit breaks the chain."""
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    who: Mapped[str] = mapped_column(String(200))
    action: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(String(300), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class AiRun(Base):
    """One question to a local model and its answer, so that officers can see what the AI did."""
    __tablename__ = "ai_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    task: Mapped[str] = mapped_column(String(20), index=True)  # clues type second flags similar chat explain
    model: Mapped[str] = mapped_column(String(80))
    subject: Mapped[str] = mapped_column(String(300), default="")
    link: Mapped[str] = mapped_column(String(300), default="")
    read: Mapped[str] = mapped_column(Text, default="")
    answer: Mapped[dict] = mapped_column(JSONB, default=dict)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    ms: Mapped[int] = mapped_column(Integer, default=0)
