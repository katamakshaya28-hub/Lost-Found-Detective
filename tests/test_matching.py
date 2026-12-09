from datetime import datetime, timedelta, timezone

from app.models.schemas import Item, ItemAttributes, ItemKind
from app.services.matching import haversine_km, hybrid_score, time_decay


def build(kind):
    return Item(kind=kind, description="Blue leather wallet with initials", occurred_at=datetime.now(timezone.utc), location_name="Park", latitude=1, longitude=1, owner_id="u", attributes=ItemAttributes(category="wallet", color="blue", brand="unknown"), embedding=[1, 0])


def test_haversine_distance():
    assert 111 < haversine_km(0, 0, 0, 1) < 112


def test_time_decay_and_impossible_time():
    now = datetime.now(timezone.utc)
    assert time_decay(now, now) == 1
    assert time_decay(now, now + timedelta(days=30)) == .5
    assert time_decay(now, now - timedelta(days=1)) == 0


def test_hybrid_score_explains_match():
    score, why = hybrid_score(build(ItemKind.LOST), build(ItemKind.FOUND))
    assert score > .7 and why
