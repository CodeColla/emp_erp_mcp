from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: str
    content: str
    tools_used: Optional[str] = None
    created_at: datetime


class ChatThreadSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ChatThreadDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessageOut] = []


class ChatThreadRename(BaseModel):
    title: str


class ChatSendRequest(BaseModel):
    thread_id: Optional[int] = None
    message: str
