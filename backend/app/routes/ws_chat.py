import json
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.user import User
from app.models.chat import Message, ChatRequest, RequestStatus, MessageStatus
from app.services.security import get_user_from_token
from app.websocket.manager import manager
from sqlalchemy import or_, and_

router = APIRouter()


def _can_chat(db: Session, user_a: str, user_b: str) -> bool:
    return db.query(ChatRequest).filter(
        or_(
            and_(ChatRequest.sender_id == user_a, ChatRequest.receiver_id == user_b),
            and_(ChatRequest.sender_id == user_b, ChatRequest.receiver_id == user_a),
        ),
        ChatRequest.status == RequestStatus.accepted,
    ).first() is not None


@router.websocket("/ws/chat")
async def chat_ws(websocket: WebSocket, token: str = Query(...)):
    db = SessionLocal()
    try:
        try:
            user = get_user_from_token(db, token)
        except Exception:
            await websocket.close(code=4001)
            return

        await manager.connect(user.id, websocket)
        user.is_online = True
        db.commit()
        await manager.broadcast_presence(user.id, True)

        try:
            while True:
                raw = await websocket.receive_text()
                data = json.loads(raw)
                event_type = data.get("type")

                if event_type == "message":
                    receiver_user_id = data.get("receiver_user_id")
                    text = (data.get("message") or "").strip()
                    if not text:
                        continue
                    receiver = db.query(User).filter(User.user_id == receiver_user_id).first()
                    if not receiver or not _can_chat(db, user.id, receiver.id):
                        await websocket.send_text(json.dumps({"type": "error", "detail": "Cannot message this user"}))
                        continue

                    msg = Message(sender_id=user.id, receiver_id=receiver.id, message=text)
                    db.add(msg)
                    db.commit()
                    db.refresh(msg)

                    payload = {
                        "type": "message",
                        "id": msg.id,
                        "sender_user_id": user.user_id,
                        "receiver_user_id": receiver.user_id,
                        "message": msg.message,
                        "created_at": msg.created_at.isoformat(),
                        "status": msg.status.value,
                    }
                    await manager.send_to_user(receiver.id, payload)
                    await websocket.send_text(json.dumps({**payload, "type": "message_ack"}))

                elif event_type == "typing":
                    receiver_user_id = data.get("receiver_user_id")
                    receiver = db.query(User).filter(User.user_id == receiver_user_id).first()
                    if receiver:
                        await manager.send_to_user(receiver.id, {
                            "type": "typing", "sender_user_id": user.user_id, "is_typing": bool(data.get("is_typing")),
                        })

                elif event_type == "seen":
                    message_id = data.get("message_id")
                    msg = db.query(Message).filter(Message.id == message_id, Message.receiver_id == user.id).first()
                    if msg:
                        msg.status = MessageStatus.seen
                        db.commit()
                        await manager.send_to_user(msg.sender_id, {
                            "type": "seen", "message_id": msg.id,
                        })

        except WebSocketDisconnect:
            pass
        finally:
            manager.disconnect(user.id)
            user.is_online = False
            user.last_seen = datetime.now(timezone.utc)
            db.commit()
            await manager.broadcast_presence(user.id, False)
    finally:
        db.close()
