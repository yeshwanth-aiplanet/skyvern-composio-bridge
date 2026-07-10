from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config import settings

app = FastAPI(title="Skyvern Composio OTP Bridge")


@app.get("/health")
def health():
    return {"ok": True, "user_id": settings.composio_user_id}


@app.post("/otp")
async def otp(request: Request):
    """Skyvern polls this as its `totp_verification_url`; returns the latest email code."""
    from app import otp_bridge
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        body = {}
    identifier = body.get("totp_identifier") if isinstance(body, dict) else None
    return otp_bridge.latest_code(identifier)


@app.get("/gmail/status")
def gmail_status():
    from app import composio_gmail
    try:
        acct = composio_gmail.active_account()
        email = composio_gmail.connected_email() if acct else None
        return {"connected": acct is not None, "email": email}
    except Exception as e:  # noqa: BLE001
        return {"connected": False, "error": str(e)}


@app.post("/gmail/connect")
def gmail_connect():
    """Start Gmail OAuth (replacing any existing connection); returns a redirect URL."""
    from app import composio_gmail
    try:
        return composio_gmail.start_connection()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"could not start Gmail connection: {e}")


@app.get("/bridge", response_class=HTMLResponse)
def bridge_page():
    return HTMLResponse((Path(__file__).parent / "templates" / "bridge.html").read_text())


@app.get("/", response_class=HTMLResponse)
def index():
    return RedirectResponse("/bridge")
