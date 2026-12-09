"""Validated API and domain models."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ItemKind(StrEnum):
    LOST = "lost"
    FOUND = "found"


class ItemStatus(StrEnum):
    REPORTED = "REPORTED"
    MATCH_FOUND = "MATCH_FOUND"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    VERIFIED = "VERIFIED"
    NOTIFIED = "NOTIFIED"
    RECOVERED = "RECOVERED"
    REJECTED = "REJECTED"


class ItemAttributes(BaseModel):
    category: str = "unknown"
    color: str = "unknown"
    brand: str = "unknown"
    distinguishing_marks: list[str] = Field(default_factory=list, max_length=12)
    condition: str = "unknown"


class ReportRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    kind: ItemKind
    description: Annotated[str, Field(min_length=8, max_length=1500)]
    occurred_at: datetime
    location_name: Annotated[str, Field(min_length=2, max_length=160)]
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    hidden_detail: Annotated[str, Field(max_length=500)] = ""

    @field_validator("occurred_at")
    @classmethod
    def add_timezone(cls, value: datetime) -> datetime:
        """Normalize naive timestamps to UTC."""
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class Item(ReportRequest):
    hidden_detail: str = Field(default="", exclude=True)
    id: str = Field(default_factory=lambda: str(uuid4()))
    owner_id: str
    status: ItemStatus = ItemStatus.REPORTED
    attributes: ItemAttributes = Field(default_factory=ItemAttributes)
    embedding: list[float] = Field(default_factory=list, exclude=True)
    photo_data: str | None = Field(default=None, exclude=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Match(BaseModel):
    item_id: str
    candidate_id: str
    score: float = Field(ge=0, le=1)
    explanation: list[str]


class ClaimAnswer(BaseModel):
    answers: list[Annotated[str, Field(min_length=1, max_length=300)]] = Field(min_length=3, max_length=5)


class ClaimRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    item_id: str
    claimant_id: str
    status: ItemStatus = ItemStatus.VERIFICATION_PENDING
    attempts: int = 0
    questions: list[str] = Field(default_factory=list, exclude=True)
    confidence: float | None = None
    last_attempt_at: datetime | None = None


class Notification(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    title: str
    message: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
