from typing import Optional
from pydantic import BaseModel, ConfigDict


class DesignationBase(BaseModel):
    title: str
    level_band: str
    department_id: Optional[int] = None
    is_active: bool = True


class DesignationCreate(DesignationBase):
    pass


class DesignationUpdate(BaseModel):
    title: Optional[str] = None
    level_band: Optional[str] = None
    department_id: Optional[int] = None
    is_active: Optional[bool] = None


class DesignationResponse(DesignationBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
