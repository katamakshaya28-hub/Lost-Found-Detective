import pytest
from datetime import datetime, timezone

from app.models.schemas import Item, ItemAttributes, ItemKind, ItemStatus
from app.services.agent import run_agent
from app.services.repository import MemoryRepository


class AI: pass
class Notifier:
    def __init__(self): self.sent=[]
    async def send(self,*args): self.sent.append(args)
class Settings: match_threshold=.2; match_limit=5


@pytest.mark.asyncio
async def test_agent_transitions_found_item_and_notifies():
    repo=MemoryRepository()
    common=dict(description="blue wallet",occurred_at=datetime.now(timezone.utc),location_name="park",latitude=1,longitude=1,attributes=ItemAttributes(category="wallet"),embedding=[1,0])
    lost=Item(kind=ItemKind.LOST,owner_id="owner",**common)
    found=Item(kind=ItemKind.FOUND,owner_id="finder",hidden_detail="secret inside",**common)
    await repo.save_item(lost);await repo.save_item(found)
    notifier=Notifier();await run_agent(found,repo,AI(),notifier,Settings)
    assert (await repo.get_item(found.id)).status==ItemStatus.VERIFICATION_PENDING
    assert len(notifier.sent)>=2
