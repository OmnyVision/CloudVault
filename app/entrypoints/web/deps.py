import hmac

from fastapi import Request

from app.business_logic.auth import AuthService
from app.business_logic.seal import hash_sha256, seal_state
from app.models.identity import Identity

COOKIE_NAME = "cv_token"


def identity_from_token(token: str) -> Identity | None:
    """Resolve an identity from a raw token (root token or JWT)."""
    if seal_state.root_token_hash and hmac.compare_digest(
        hash_sha256(token),
        seal_state.root_token_hash,
    ):
        return Identity(subject="root", kind="root", policies=["root"], is_admin=True)
    try:
        return AuthService.verify_token(token)
    except Exception:
        return None


def get_identity(request: Request) -> Identity | None:
    """Read the identity from the auth cookie."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    return identity_from_token(token)
