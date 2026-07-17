from datetime import datetime
from sqlalchemy import or_, and_, desc
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, HTTPException

from app.database import get_db
from app.models.user import User
from app.models.chat import Message, ChatRequest, RequestStatus, Report
from app.schemas.chat import MessageOut, ReportCreate
from app.services.security import get_current_user

router = APIRouter(prefix="/api/messages", tags=["messages"])


report_router = APIRouter(prefix="/api/reports", tags=["reports"])


@report_router.post("")
def report_user(payload: ReportCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    target = db.query(User).filter(User.user_id == payload.reported_user_id.lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    db.add(Report(reporter_id=current_user.id, reported_id=target.id, reason=payload.reason))
    db.commit()
    return {"message": "Report submitted. Our team will review it."}


def _ensure_can_chat(db: Session, user_a: str, user_b: str):
    accepted = db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == user_a, ChatRequest.receiver_id == user_b),
            and_(ChatRequest.sender_id == user_b, ChatRequest.receiver_id == user_a),
        ),
        ChatRequest.status == RequestStatus.accepted,
    ).first()
    if not accepted:
        raise HTTPException(status_code=403, detail="You can only chat with users who accepted your chat request")


@router.get("/list")
def chat_list(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Returns the list of users the current user has an active (accepted) chat with, plus last message preview."""
    accepted = db.query(ChatRequest).filter(
        or_(ChatRequest.sender_id == current_user.id, ChatRequest.receiver_id == current_user.id),
        ChatRequest.status == RequestStatus.accepted,
    ).all()

    result = []
    for req in accepted:
        other_id = req.receiver_id if req.sender_id == current_user.id else req.sender_id
        other = db.query(User).filter(User.id == other_id).first()
        if not other:
            continue
        last_msg = (
            db.query(Message)
            .filter(
                or_(
                    and_(Message.sender_id == current_user.id, Message.receiver_id == other_id),
                    and_(Message.sender_id == other_id, Message.receiver_id == current_user.id),
                )
            )
            .order_by(desc(Message.created_at))
            .first()
        )
        result.append({
            "user_id": other.user_id,
            "name": other.name,
            "profile_photo_url": other.profile_photo_url,
            "is_online": other.is_online if other.show_online_status else False,
            "last_message": last_msg.message if last_msg else None,
            "last_message_at": last_msg.created_at if last_msg else None,
        })
    result.sort(key=lambda x: x["last_message_at"] or datetime.min, reverse=True)
    return result


@router.get("/{user_id}", response_model=list[MessageOut])
def get_history(user_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    other = db.query(User).filter(User.user_id == user_id.lower()).first()
    if not other:
        raise HTTPException(status_code=404, detail="User not found")
    _ensure_can_chat(db, current_user.id, other.id)

    messages = (
        db.query(Message)
        .filter(
            or_(
                and_(Message.sender_id == current_user.id, Message.receiver_id == other.id),
                and_(Message.sender_id == other.id, Message.receiver_id == current_user.id),
            ),
            Message.is_deleted == False,  # noqa: E712
        )
        .order_by(Message.created_at.asc())
        .all()
    )
    id_to_handle = {current_user.id: current_user.user_id, other.id: other.user_id}
    return [
        MessageOut(
            id=m.id,
            sender_user_id=id_to_handle[m.sender_id],
            receiver_user_id=id_to_handle[m.receiver_id],
            message=m.message,
            status=m.status.value,
            created_at=m.created_at,
        )
        for m in messages
    ]


@router.delete("/{message_id}")
def delete_message(message_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    msg = db.query(Message).filter(Message.id == message_id, Message.sender_id == current_user.id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.is_deleted = True
    db.commit()
    return {"message": "Message deleted"}
