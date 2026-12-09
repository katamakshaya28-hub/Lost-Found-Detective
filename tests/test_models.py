import pytest
from pydantic import ValidationError

from app.models.schemas import ClaimAnswer, ReportRequest


def test_invalid_coordinates_rejected():
    with pytest.raises(ValidationError):
        ReportRequest(kind="lost", description="A blue leather wallet", occurred_at="2025-01-01", location_name="Park", latitude=95, longitude=0)


def test_claim_answer_length_is_bounded():
    with pytest.raises(ValidationError):
        ClaimAnswer(answers=["a"] * 6)
