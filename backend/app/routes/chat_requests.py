from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.chat import ChatRequest, RequestStatus, BlockedUser
from app.schemas.chat import ChatRequestCreate, ChatRequestOut, ChatRequestAction
from app.services.security import get_current_user

router = APIRouter(prefix="/api/chat-requests", tags=["chat-requests"])


@router.post("", response_model=ChatRequestOut)
def send_chat_request(payload: ChatRequestCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    target = db.query(User).filter(User.user_id == payload.target_user_id.lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target.id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot send a chat request to yourself")
    if not target.allow_chat_requests:
        raise HTTPException(status_code=403, detail="This user is not accepting chat requests")

    blocked = db.query(BlockedUser).filter(
        or_(
            and_(BlockedUser.blocker_id == target.id, BlockedUser.blocked_id == current_user.id),
            and_(BlockedUser.blocker_id == current_user.id, BlockedUser.blocked_id == target.id),
        )
    ).first()
    if blocked:
        raise HTTPException(status_code=403, detail="Unable to send chat request")

    existing = db.query(ChatRequest).filter(
        ChatRequest.sender_id == current_user.id,
        ChatRequest.receiver_id == target.id,
        ChatRequest.status == RequestStatus.pending,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="A pending request already exists")

    req = ChatRequest(sender_id=current_user.id, receiver_id=target.id)
    db.add(req)
    db.commit()
    db.refresh(req)

    return ChatRequestOut(
        id=req.id, sender_user_id=current_user.user_id, sender_name=current_user.name,
        status=req.status.value, created_at=req.created_at,
    )


@router.get("/incoming", response_model=list[ChatRequestOut])
def list_incoming(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    reqs = db.query(ChatRequest).filter(
        ChatRequest.receiver_id == current_user.id, ChatRequest.status == RequestStatus.pending
    ).all()
    out = []
    for r in reqs:
        sender = db.query(User).filter(User.id == r.sender_id).first()
        out.append(ChatRequestOut(
            id=r.id, sender_user_id=sender.user_id, sender_name=sender.name,
            status=r.status.value, created_at=r.created_at,
        ))
    return out


@router.post("/{request_id}/respond")
def respond_to_request(request_id: str, payload: ChatRequestAction, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    req = db.query(ChatRequest).filter(ChatRequest.id == request_id, ChatRequest.receiver_id == current_user.id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Chat request not found")
    if req.status != RequestStatus.pending:
        raise HTTPException(status_code=400, detail="This request has already been responded to")

    req.status = RequestStatus.accepted if payload.accept else RequestStatus.rejected
    req.responded_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": f"Request {req.status.value}"}
