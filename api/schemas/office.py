from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class OfficeBase(BaseModel):
    name: str
    city: str
    country: str = "India"
    address: Optional[str] = None
    timezone: str = "Asia/Kolkata"
    is_active: bool = True


class OfficeCreate(OfficeBase):
    pass


class OfficeUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    address: Optional[str] = None
    timezone: Optional[str] = None
    is_active: Optional[bool] = None


class OfficeResponse(OfficeBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    headcount: Optional[int] = None
