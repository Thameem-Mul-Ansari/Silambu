import hashlib

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import views
from ..config import get_settings
from ..db import get_db
from ..models import Batch, Complaint, ComplaintIndicator, Indicator, User
from ..security import need
from ..services import audit, intake, mock_complaints, pipeline

router = APIRouter(prefix="/api", tags=["Complaints"])
LOAD = (selectinload(Complaint.links).joinedload(ComplaintIndicator.indicator), selectinload(Complaint.sites))


@router.get("/complaints")
def listing(q: str = "", language: str = "", batch: int | None = None, page: int = 1, user: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    f = []
    if q := q.strip():
        like = f"%{q.replace('%', '')}%"
        found = select(ComplaintIndicator.complaint_id).join(Indicator).where(Indicator.value.ilike(like))
        f.append(or_(Complaint.ack_no.ilike(like), Complaint.narrative.ilike(like), Complaint.district.ilike(like), Complaint.id.in_(found)))
    if language:
        f.append(Complaint.language == language)
    if batch:
        f.append(Complaint.batch_id == batch)
    total = db.scalar(select(func.count(Complaint.id)).where(*f))
    rows = db.scalars(select(Complaint).where(*f).options(*LOAD).order_by(Complaint.reported_on.desc().nulls_last(), Complaint.id.desc()).limit(20).offset(20 * (max(page, 1) - 1)))
    return dict(total=total, items=[views.complaint(c, user) for c in rows], languages=dict(db.execute(select(Complaint.language, func.count()).group_by(Complaint.language)).all()))


@router.get("/complaints/{id}")
def one(id: int, user: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    c = db.scalar(select(Complaint).where(Complaint.id == id).options(*LOAD))
    if not c:
        raise HTTPException(404, "This complaint was not found.")
    return dict(views.complaint(c, user), similar=[dict(views.complaint(o, user), similarity=round(100 * max(0, s))) for o, s in pipeline.similar_complaints(db, c, 4)])


@router.get("/batches")
def batches(_: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    return [views.batch(b) for b in db.scalars(select(Batch).order_by(Batch.id.desc()).limit(10))]


@router.get("/batches/{id}")
def batch(id: int, _: User = Depends(need("case.read")), db: Session = Depends(get_db)):
    if b := db.get(Batch, id):
        return views.batch(b)
    raise HTTPException(404, "This file was not found.")


def _start(name: str, data: bytes, user: User, db: Session) -> dict:
    sha = hashlib.sha256(data).hexdigest()
    if db.scalar(select(Batch.id).where(Batch.sha256 == sha, Batch.status != "failed")):
        raise HTTPException(409, "This file was uploaded before, so nothing new was added.")
    try:
        rows = intake.read(name, data)
    except intake.BadFile as e:
        raise HTTPException(422, str(e))
    b = Batch(filename=name[:255], sha256=sha, uploaded_by=user.id, total=len(rows), stats={})
    db.add(b)
    audit.log(db, user, "File uploaded", name, f"{len(rows)} complaints, SHA-256 {sha}")
    db.commit()
    pipeline.start(b.id, rows)
    return views.batch(b)


@router.post("/batches", status_code=202)
def upload(file: UploadFile = File(), user: User = Depends(need("complaint.upload")), db: Session = Depends(get_db)):
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"The file is larger than {get_settings().max_upload_mb} MB.")
    return _start(file.filename or "upload.xlsx", data, user, db)


@router.post("/batches/sample", status_code=202)
def sample(user: User = Depends(need("complaint.upload")), db: Session = Depends(get_db)):
    """Today's sample file, so that a demo needs no file on the laptop."""
    if not get_settings().is_mock:
        raise HTTPException(404, "Sample data is only available in mock mode.")
    rows = mock_complaints.today_rows()
    if db.scalar(select(Complaint.id).where(Complaint.ack_no == rows[0]["Acknowledgement No."])):
        raise HTTPException(409, "Today's sample file is already loaded. An administrator can reset the sample data in Settings.")
    return _start("ncrp_today.xlsx", mock_complaints.to_xlsx(rows), user, db)


@router.get("/sample-file")
def sample_file(_: User = Depends(need("complaint.upload"))):
    return Response(mock_complaints.to_xlsx(mock_complaints.today_rows()), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="ncrp_today.xlsx"'})
