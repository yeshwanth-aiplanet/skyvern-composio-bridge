"""Composio-backed Gmail access: connect an inbox and read its latest messages.

Used by the OTP bridge to fetch login codes. Auth is delegated to Composio's
managed OAuth, so no Google Cloud project or token juggling is needed.
"""
from __future__ import annotations

from functools import lru_cache

from app.config import settings


@lru_cache
def _client():
    from composio import Composio

    if not settings.composio_api_key:
        raise RuntimeError("COMPOSIO_API_KEY not set")
    return Composio(api_key=settings.composio_api_key)


def _remove_existing_gmail() -> int:
    """Delete Gmail connections for our user so a fresh connect is unambiguous."""
    c = _client()
    accts = c.connected_accounts.list()
    removed = 0
    for a in getattr(accts, "items", accts):
        slug = getattr(getattr(a, "toolkit", None), "slug", None)
        if slug == "gmail" and getattr(a, "user_id", None) == settings.composio_user_id:
            try:
                c.connected_accounts.delete(a.id)
                removed += 1
            except Exception:  # noqa: BLE001
                pass
    return removed


def start_connection(replace: bool = True) -> dict:
    """Kick off Gmail OAuth; returns a redirect URL for the user to authorize.

    With replace=True (default) it clears any existing Gmail connection first, so
    the newly authorized inbox is the single one the bridge reads.
    """
    if replace:
        _remove_existing_gmail()
    req = _client().toolkits.authorize(user_id=settings.composio_user_id, toolkit="gmail")
    return {"connection_id": req.id, "redirect_url": req.redirect_url, "status": str(req.status)}


def active_account() -> dict | None:
    """Return the active Gmail connected account for our user, if any."""
    accts = _client().connected_accounts.list()
    for a in getattr(accts, "items", accts):
        slug = getattr(getattr(a, "toolkit", None), "slug", None)
        if (slug == "gmail" and str(getattr(a, "status", "")) == "ACTIVE"
                and getattr(a, "user_id", None) == settings.composio_user_id):
            return {"id": a.id, "status": "ACTIVE"}
    return None


def connected_email() -> str | None:
    """The Gmail address of the connected inbox (via GMAIL_GET_PROFILE)."""
    try:
        res = _client().tools.execute(
            "GMAIL_GET_PROFILE", {}, user_id=settings.composio_user_id,
            dangerously_skip_version_check=True,
        )
        d = res.get("data", res) if isinstance(res, dict) else {}
        return d.get("emailAddress") or d.get("email")
    except Exception:  # noqa: BLE001
        return None


def fetch_emails(query: str, max_results: int) -> dict:
    """Raw GMAIL_FETCH_EMAILS — returns the Composio result payload."""
    return _client().tools.execute(
        "GMAIL_FETCH_EMAILS",
        {"query": query, "max_results": max_results, "include_payload": True, "verbose": True},
        user_id=settings.composio_user_id,
        dangerously_skip_version_check=True,
    )


def messages(result) -> list[dict]:
    """Pull the message list out of a fetch result (shapes vary)."""
    d = result.get("data", result) if isinstance(result, dict) else getattr(result, "data", {}) or {}
    for key in ("messages", "response_data", "emails", "items"):
        v = d.get(key)
        if isinstance(v, list):
            return v
    return []
