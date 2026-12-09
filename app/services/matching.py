"""Hybrid item scoring and candidate ranking."""
from __future__ import annotations

import math
from datetime import datetime, timezone

from app.models.schemas import Item, ItemKind, Match


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between coordinates."""
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Return cosine similarity mapped into the [0, 1] range."""
    if not a or len(a) != len(b):
        return 0.0
    denom = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return max(0.0, (sum(x * y for x, y in zip(a, b)) / denom + 1) / 2) if denom else 0.0


def time_decay(lost_at: datetime, found_at: datetime, half_life_days: float = 30) -> float:
    """Return a plausible time score with exponential decay."""
    delta = (found_at - lost_at).total_seconds() / 86400
    if delta < 0:
        return 0.0
    return 2 ** (-delta / half_life_days)


def hybrid_score(lost: Item, found: Item) -> tuple[float, list[str]]:
    """Combine semantic, attribute, temporal, and geographic signals."""
    attrs_a, attrs_b = lost.attributes, found.attributes
    signals = [
        ("category", attrs_a.category, attrs_b.category, 0.28),
        ("color", attrs_a.color, attrs_b.color, 0.12),
        ("brand", attrs_a.brand, attrs_b.brand, 0.16),
    ]
    attribute = sum(w for _, x, y, w in signals if x.lower() != "unknown" and x.casefold() == y.casefold()) / 0.56
    semantic = cosine_similarity(lost.embedding, found.embedding)
    temporal = time_decay(lost.occurred_at, found.occurred_at)
    distance = haversine_km(lost.latitude, lost.longitude, found.latitude, found.longitude)
    geographic = math.exp(-distance / 25)
    score = 0.4 * semantic + 0.25 * attribute + 0.2 * temporal + 0.15 * geographic
    why = []
    if semantic >= 0.7: why.append("Descriptions are semantically similar")
    if attribute > 0: why.append("Some item attributes match")
    if temporal >= 0.5: why.append("Reported within a plausible time window")
    if distance < 10: why.append(f"Reported about {distance:.1f} km apart")
    return round(score, 4), why


def find_matches(item: Item, items: list[Item], threshold: float, limit: int) -> list[Match]:
    """Pre-filter opposite report types by category and time, then rank."""
    target_kind = ItemKind.FOUND if item.kind == ItemKind.LOST else ItemKind.LOST
    results = []
    for candidate in items:
        if candidate.kind != target_kind or candidate.id == item.id:
            continue
        lost, found = (item, candidate) if item.kind == ItemKind.LOST else (candidate, item)
        if (found.occurred_at - lost.occurred_at).total_seconds() < 0:
            continue
        if lost.attributes.category != "unknown" and found.attributes.category != "unknown" and lost.attributes.category.casefold() != found.attributes.category.casefold():
            continue
        score, why = hybrid_score(lost, found)
        if score >= threshold:
            results.append(Match(item_id=item.id, candidate_id=candidate.id, score=score, explanation=why))
    return sorted(results, key=lambda m: m.score, reverse=True)[:limit]
