from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class EventBase(BaseModel):
    title: str
    description: Optional[str] = ""
    start_datetime: datetime
    end_datetime: Optional[datetime] = None
    all_day: bool = False
    event_type: str = "event"  # "event" o "task"
    priority: str = "medium"   # "low", "medium", "high"
    location: Optional[str] = ""
    metadata: dict = {}
    created_by_lumine: bool = False

class EventCreate(EventBase):
    pass

class EventUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    start_datetime: Optional[datetime] = None
    end_datetime: Optional[datetime] = None
    all_day: Optional[bool] = None
    event_type: Optional[str] = None
    priority: Optional[str] = None
    location: Optional[str] = None
    metadata: Optional[dict] = None

class EventOut(EventBase):
    id: str
    user_id: str
    created_at: datetime

    class Config:
        from_attributes = True


