from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from app.database import get_db
from app.config import settings
from app.models.admin import Admin
from app.models.user import User, UserStatus
from app.models.chat import Message, Report
from app.services.security import verify_value, create_access_token

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/admin/login")


def get_current_admin(token: str = Depends(admin_oauth2_scheme), db: Session = Depends(get_db)) -> Admin:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        admin_id = payload.get("sub")
        scope = payload.get("scope")
        if scope != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid admin token")
    admin = db.query(Admin).filter(Admin.id == admin_id).first()
    if not admin:
        raise HTTPException(status_code=401, detail="Invalid admin token")
    return admin


@router.post("/login")
def admin_login(username: str, password: str, db: Session = Depends(get_db)):
    admin = db.query(Admin).filter(Admin.username == username).first()
    if not admin or not verify_value(password, admin.password_hash):
        raise HTTPException(status_code=401, detail="Invalid admin credentials")
    from datetime import datetime, timedelta, timezone
    from app.services.security import pwd_context  # noqa
    token = jwt.encode(
        {"sub": admin.id, "scope": "admin",
         "exp": datetime.now(timezone.utc) + timedelta(hours=8)},
        settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM,
    )
    return {"access_token": token, "token_type": "bearer"}


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)):
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.status == UserStatus.active).count()
    blocked_users = db.query(User).filter(User.status == UserStatus.blocked).count()
    total_messages = db.query(Message).count()
    open_reports = db.query(Report).filter(Report.resolved == False).count()  # noqa: E712
    return {
        "total_users": total_users,
        "active_users": active_users,
        "blocked_users": blocked_users,
        "total_messages": total_messages,
        "open_reports": open_reports,
    }


@router.get("/users")
def list_users(skip: int = 0, limit: int = 50, db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)):
    users = db.query(User).offset(skip).limit(limit).all()
    return [
        {
            "user_id": u.user_id, "name": u.name, "status": u.status.value,
            "created_at": u.created_at, "otp_verified": u.otp_verified,
        }
        for u in users
    ]


@router.post("/users/{user_id}/block")
def admin_block_user(user_id: str, db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)):
    user = db.query(User).filter(User.user_id == user_id.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.status = UserStatus.blocked
    db.commit()
    return {"message": f"{user_id} has been blocked"}


@router.post("/users/{user_id}/unblock")
def admin_unblock_user(user_id: str, db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)):
    user = db.query(User).filter(User.user_id == user_id.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.status = UserStatus.active
    db.commit()
    return {"message": f"{user_id} has been unblocked"}


@router.get("/reports")
def list_reports(db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)):
    reports = db.query(Report).filter(Report.resolved == False).all()  # noqa: E712
    out = []
    for r in reports:
        reporter = db.query(User).filter(User.id == r.reporter_id).first()
        reported = db.query(User).filter(User.id == r.reported_id).first()
        out.append({
            "id": r.id,
            "reporter": reporter.user_id if reporter else "unknown",
            "reported": reported.user_id if reported else "unknown",
            "reason": r.reason,
            "created_at": r.created_at,
        })
    return out


@router.post("/reports/{report_id}/resolve")
def resolve_report(report_id: str, db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    report.resolved = True
    db.commit()
    return {"message": "Report resolved"}
