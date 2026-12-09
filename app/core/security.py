"""Firebase token validation and demo identity handling."""
from fastapi import Header, HTTPException, Request


async def current_user(request: Request, authorization: str | None = Header(default=None)) -> str:
    """Validate Firebase ID token, or accept explicit local demo identity."""
    settings = request.app.state.settings
    if not authorization:
        if settings.firebase_auth_disabled:
            return "demo-user"
        raise HTTPException(401, "Sign in with Google to continue.")
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Invalid authorization header.")
    if settings.firebase_auth_disabled:
        return authorization[7:]
    try:
        import firebase_admin
        from firebase_admin import auth
        if not firebase_admin._apps:
            firebase_admin.initialize_app(options={"projectId": settings.firebase_project_id})
        decoded = auth.verify_id_token(authorization[7:])
        return str(decoded["uid"])
    except Exception as exc:
        raise HTTPException(401, "Invalid Firebase ID token.") from exc
