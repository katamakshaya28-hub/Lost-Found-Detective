"""Autonomous candidate-search and notification workflow."""
from app.models.schemas import Item, ItemKind, ItemStatus
from app.services.matching import find_matches


async def run_agent(item: Item, repo, ai, notifier, settings) -> None:
    """Find candidates and transition the report to a notified match state."""
    candidates = await repo.all_items()
    matches = find_matches(item, candidates, settings.match_threshold, settings.match_limit)
    for match in matches:
        await repo.save_match(match.model_dump())
        candidate = await repo.get_item(match.candidate_id)
        item.status = ItemStatus.MATCH_FOUND
        if candidate:
            candidate.status = ItemStatus.MATCH_FOUND
            await repo.save_item(candidate)
            await notifier.send(candidate.owner_id, "Possible item match", "A new report may match your item. Review it in Matches.")
        await notifier.send(item.owner_id, "Possible item match", "A new report may match your item. Review it in Matches.")
        if item.kind == ItemKind.FOUND:
            item.status = ItemStatus.VERIFICATION_PENDING
    if matches:
        await repo.save_item(item)
