from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class Credentials(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=254)
    password: str = Field(min_length=12, max_length=128)


class NewUser(Credentials):
    role: Literal["admin", "analyst", "viewer"] = "viewer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    role: str
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    filename: str
    rows: int
    status: str
    error: str | None = None
    summary: dict | None = None
    created_at: datetime


class SchemaOut(BaseModel):
    columns: list[str]
    mapping: dict[str, str]
    missing_required: list[str]


class MappingIn(BaseModel):
    mapping: dict[str, str]


class UploadOut(DatasetOut):
    mapping: dict[str, str]
    missing_required: list[str]


class DetectorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    dataset_id: int
    status: str
    error: str | None = None
    params: dict | None = None
    metrics: dict | None = None
    created_at: datetime
