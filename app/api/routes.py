"""HTTP endpoints for item reports, claims, and the dashboard."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.core.security import current_user
from app.models.schemas import ClaimAnswer, ClaimRecord, Item, ItemKind, ItemStatus, Notification, ReportRequest
from app.services.agent import run_agent
from app.services.repository import Repository, get_repository

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    """Render the public landing page."""
    return templates.TemplateResponse(request=request, name="index.html", context={"maps_key": request.app.state.settings.google_maps_api_key, "firebase": request.app.state.settings})


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request) -> HTMLResponse:
    """Render the user dashboard shell."""
    return templates.TemplateResponse(request=request, name="dashboard.html", context={"firebase": request.app.state.settings})


@router.post("/api/items", response_model=Item, status_code=201)
async def report_item(
    request: Request,
    kind: ItemKind = Form(...),
    description: str = Form(...),
    occurred_at: datetime = Form(...),
    location_name: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    hidden_detail: str = Form(""),
    photo: UploadFile | None = File(None),
    user: str = Depends(current_user),
    repo: Repository = Depends(get_repository),
) -> Item:
    """Validate a report, analyze it once, persist it, and start matching."""
    content: bytes | None = None
    if photo and photo.filename:
        content = await photo.read(request.app.state.settings.max_upload_bytes + 1)
        if len(content) > request.app.state.settings.max_upload_bytes:
            raise HTTPException(413, "Image must be 5 MB or smaller.")
        if photo.content_type not in {"image/jpeg", "image/png", "image/webp"}:
            raise HTTPException(415, "Use a JPEG, PNG, or WebP image.")
    if kind == ItemKind.FOUND and not hidden_detail.strip():
        raise HTTPException(422, "Found reports need a private identifying detail.")
    report = ReportRequest(kind=kind, description=description, occurred_at=occurred_at, location_name=location_name,
                           latitude=latitude, longitude=longitude, hidden_detail=hidden_detail)
    ai = request.app.state.ai
    attrs = await ai.analyze(report.description, content)
    embedding = await ai.embed(report.description)
    item = Item(**report.model_dump(), owner_id=user, attributes=attrs, embedding=embedding,
                photo_data=content.hex() if content else None)
    await repo.save_item(item)
    await run_agent(item, repo, ai, request.app.state.notifier, request.app.state.settings)
    return item


@router.get("/api/items", response_model=list[Item])
async def my_items(user: str = Depends(current_user), repo: Repository = Depends(get_repository)) -> list[Item]:
    """Return only the authenticated user's reports."""
    return await repo.items_for_owner(user)


@router.get("/api/matches", response_model=list[dict])
async def my_matches(user: str = Depends(current_user), repo: Repository = Depends(get_repository)) -> list[dict]:
    """Return candidate matches attached to the user's reports."""
    return await repo.matches_for_owner(user)


@router.get("/api/notifications", response_model=list[Notification])
async def notifications(user: str = Depends(current_user), repo: Repository = Depends(get_repository)) -> list[Notification]:
    """Return the authenticated user's in-app notifications."""
    return await repo.notifications_for(user)


@router.post("/api/claims/{item_id}", response_model=ClaimRecord)
async def submit_claim(item_id: str, payload: ClaimAnswer, request: Request,
                       user: str = Depends(current_user), repo: Repository = Depends(get_repository)) -> ClaimRecord:
    """Submit an ownership claim with attempt limits and a cooldown."""
    item = await repo.get_item(item_id)
    if not item or item.kind != ItemKind.FOUND or item.owner_id == user:
        raise HTTPException(404, "Found item not available for claiming.")
    claim = await repo.get_or_create_claim(item_id, user)
    config = request.app.state.settings
    now = datetime.now(timezone.utc)
    if claim.attempts >= config.verification_max_attempts:
        raise HTTPException(429, "Maximum verification attempts reached.")
    if claim.last_attempt_at and (now - claim.last_attempt_at).total_seconds() < config.verification_cooldown_seconds:
        raise HTTPException(429, "Please wait before trying again.")
    if not claim.questions:
        claim.questions = await request.app.state.ai.questions(item.hidden_detail, item.description)
    result = await request.app.state.ai.evaluate(claim.questions, payload.answers, item.hidden_detail)
    claim.attempts += 1
    claim.last_attempt_at = now
    claim.status = ItemStatus.VERIFIED if result >= 0.8 else ItemStatus.REJECTED
    claim.confidence = result
    await repo.save_claim(claim)
    if claim.status == ItemStatus.VERIFIED:
        item.status = ItemStatus.VERIFIED
        await repo.save_item(item)
        await request.app.state.notifier.send(item.owner_id, "Ownership verified", "A claimant passed verification. Arrange a safe handover.")
    return claim


@router.get("/api/claims/{item_id}/questions", response_model=list[str])
async def claim_questions(item_id: str, request: Request, user: str = Depends(current_user),
                          repo: Repository = Depends(get_repository)) -> list[str]:
    """Create or return claim questions without exposing their private answers."""
    item = await repo.get_item(item_id)
    if not item or item.kind != ItemKind.FOUND or item.owner_id == user:
        raise HTTPException(404, "Found item not available for claiming.")
    claim = await repo.get_or_create_claim(item_id, user)
    if not claim.questions:
        claim.questions = await request.app.state.ai.questions(item.hidden_detail, item.description)
        await repo.save_claim(claim)
    return claim.questions


@router.post("/api/items/{item_id}/handover", response_model=Item)
async def schedule_handover(item_id: str, request: Request, user: str = Depends(current_user),
                           repo: Repository = Depends(get_repository)) -> Item:
    """Start a safe handover after the claim has passed verification."""
    item = await repo.get_item(item_id)
    if not item or item.owner_id != user:
        raise HTTPException(404, "Item not found.")
    claims = await repo.claims_for_item(item_id)
    if not any(c.status == ItemStatus.VERIFIED for c in claims):
        raise HTTPException(409, "Ownership must be verified before arranging handover.")
    item.status = ItemStatus.NOTIFIED
    await repo.save_item(item)
    await request.app.state.notifier.send(user, "Handover suggestion", f"Meet at a public place near {item.location_name}.")
    return item
