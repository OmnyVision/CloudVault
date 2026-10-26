from datetime import datetime

from pydantic import BaseModel, ConfigDict


class User(BaseModel):
    id: int
    username: str
    is_active: bool
    is_admin: bool
    policies: list[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
