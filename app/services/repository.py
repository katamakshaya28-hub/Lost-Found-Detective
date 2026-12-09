"""Repository abstraction with memory and Firestore implementations."""
from __future__ import annotations

from typing import Protocol
from fastapi import Request

from app.models.schemas import ClaimRecord, Item, Notification


class Repository(Protocol):
    async def save_item(self, item: Item) -> None: ...
    async def get_item(self, item_id: str) -> Item | None: ...
    async def all_items(self) -> list[Item]: ...
    async def items_for_owner(self, owner: str) -> list[Item]: ...
    async def save_claim(self, claim: ClaimRecord) -> None: ...
    async def get_or_create_claim(self, item_id: str, user: str) -> ClaimRecord: ...
    async def claims_for_item(self, item_id: str) -> list[ClaimRecord]: ...
    async def add_notification(self, note: Notification) -> None: ...
    async def notifications_for(self, user: str) -> list[Notification]: ...
    async def matches_for_owner(self, owner: str) -> list[dict]: ...
    async def save_match(self, match: dict) -> None: ...
    async def get_or_create_claim(self, item_id: str, user: str) -> ClaimRecord: ...


class MemoryRepository:
    """Small in-memory repository used by local demo and tests."""
    def __init__(self) -> None:
        self.items: dict[str, Item] = {}
        self.claims: dict[str, ClaimRecord] = {}
        self.notifications: list[Notification] = []
        self.matches: list[dict] = []

    async def save_item(self, item: Item) -> None: self.items[item.id] = item
    async def get_item(self, item_id: str) -> Item | None: return self.items.get(item_id)
    async def all_items(self) -> list[Item]: return list(self.items.values())
    async def items_for_owner(self, owner: str) -> list[Item]: return [x for x in self.items.values() if x.owner_id == owner]
    async def save_claim(self, claim: ClaimRecord) -> None: self.claims[claim.id] = claim
    async def get_or_create_claim(self, item_id: str, user: str) -> ClaimRecord:
        claim = next((c for c in self.claims.values() if c.item_id == item_id and c.claimant_id == user), None)
        if not claim:
            claim = ClaimRecord(item_id=item_id, claimant_id=user)
            await self.save_claim(claim)
        return claim
    async def claims_for_item(self, item_id: str) -> list[ClaimRecord]: return [c for c in self.claims.values() if c.item_id == item_id]
    async def add_notification(self, note: Notification) -> None: self.notifications.append(note)
    async def notifications_for(self, user: str) -> list[Notification]: return [n for n in self.notifications if n.user_id == user]
    async def matches_for_owner(self, owner: str) -> list[dict]:
        ids = {i.id for i in self.items.values() if i.owner_id == owner}
        return [m for m in self.matches if m["item_id"] in ids or m["candidate_id"] in ids]
    async def save_match(self, match: dict) -> None: self.matches.append(match)


class FirestoreRepository(MemoryRepository):
    """Firestore-backed persistence; same public methods as the local repository."""
    def __init__(self, project: str) -> None:
        super().__init__()
        from google.cloud import firestore
        self.client = firestore.AsyncClient(project=project)

    async def save_item(self, item: Item) -> None:
        payload = item.model_dump(mode="json")
        payload["hidden_detail"] = item.hidden_detail
        await self.client.collection("items").document(item.id).set(payload)
    async def all_items(self) -> list[Item]:
        docs = self.client.collection("items").stream()
        return [Item.model_validate({**doc.to_dict(), "id": doc.id}) async for doc in docs]
    async def get_item(self, item_id: str) -> Item | None:
        doc = await self.client.collection("items").document(item_id).get()
        return Item.model_validate({**doc.to_dict(), "id": doc.id}) if doc.exists else None
    async def items_for_owner(self, owner: str) -> list[Item]:
        docs = self.client.collection("items").where("owner_id", "==", owner).stream()
        return [Item.model_validate({**doc.to_dict(), "id": doc.id}) async for doc in docs]
    async def save_claim(self, claim: ClaimRecord) -> None:
        payload = claim.model_dump(mode="json")
        payload["questions"] = claim.questions
        await self.client.collection("claims").document(claim.id).set(payload)
    async def get_or_create_claim(self, item_id: str, user: str) -> ClaimRecord:
        docs = self.client.collection("claims").where("item_id", "==", item_id).where("claimant_id", "==", user).limit(1).stream()
        async for doc in docs:
            return ClaimRecord.model_validate({**doc.to_dict(), "id": doc.id})
        claim = ClaimRecord(item_id=item_id, claimant_id=user)
        await self.save_claim(claim)
        return claim
    async def claims_for_item(self, item_id: str) -> list[ClaimRecord]:
        docs = self.client.collection("claims").where("item_id", "==", item_id).stream()
        return [ClaimRecord.model_validate({**doc.to_dict(), "id": doc.id}) async for doc in docs]
    async def notifications_for(self, user: str) -> list[Notification]:
        docs = self.client.collection("notifications").where("user_id", "==", user).stream()
        return [Notification.model_validate({**doc.to_dict(), "id": doc.id}) async for doc in docs]
    async def matches_for_owner(self, owner: str) -> list[dict]:
        item_ids = {x.id for x in await self.items_for_owner(owner)}
        docs = self.client.collection("matches").stream()
        return [doc.to_dict() async for doc in docs if doc.to_dict().get("item_id") in item_ids or doc.to_dict().get("candidate_id") in item_ids]
    async def add_notification(self, note: Notification) -> None:
        await self.client.collection("notifications").document(note.id).set(note.model_dump(mode="json"))
    async def save_match(self, match: dict) -> None:
        await self.client.collection("matches").add(match)


def get_repository(request: Request) -> Repository:
    """Resolve repository from application state for FastAPI dependency injection."""
    return request.app.state.repository
