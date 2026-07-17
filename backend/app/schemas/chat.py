from datetime import datetime
from pydantic import BaseModel


class ChatRequestCreate(BaseModel):
    target_user_id: str  # the public user_id being invited to chat


class ChatRequestOut(BaseModel):
    id: str
    sender_user_id: str
    sender_name: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatRequestAction(BaseModel):
    accept: bool


class MessageCreate(BaseModel):
    receiver_user_id: str
    message: str


class MessageOut(BaseModel):
    id: str
    sender_user_id: str
    receiver_user_id: str
    message: str
    status: str
    created_at: datetime


class ReportCreate(BaseModel):
    reported_user_id: str
    reason: str
