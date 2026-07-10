"""Extract the latest email **verification code** and serve it to Skyvern.

Skyvern's email-2FA flow POSTs to a `totp_verification_url` and expects a JSON
response `{"verification_code": "<code>"}`. This module reads the newest login
email from the connected inbox (via Composio) and returns the code.

Scope: emailed numeric **verification codes** (the 6-digit style). Magic links
("click this link to sign in") are intentionally NOT handled — that is a
separate, unreliable flow.
"""
from __future__ import annotations

import re

from app import composio_gmail
from app.config import settings

# Strip dates/times/hex-colors first so their digits can't be mistaken for a code.
_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[ tT]\d{2}:\d{2}(?::\d{2})?)?\b")
_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b")
# A code sitting right after a keyword is the strongest signal.
_CODE_CTX_RE = re.compile(
    r"(?:code|otp|passcode|one[- ]?time|verification|pin|token)\D{0,25}(\d{3}[ -]?\d{3}|\d{4,8})",
    re.I,
)
_SPACED_RE = re.compile(r"\b(\d{3})[ -](\d{3})\b")   # "123 456"
_SIX_RE = re.compile(r"\b(\d{6})\b")                 # the common OTP length
_ANY_RE = re.compile(r"\b(\d{4,8})\b")
_YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")           # reject bare years

_HINTS = ("code", "verify", "verification", "sign in", "sign-in", "log in",
          "login", "one-time", "otp", "authenticate", "confirm", "passcode", "token")


def _msg_text(m: dict) -> str:
    return " ".join(str(m.get(k, "")) for k in ("subject", "messageText", "preview", "snippet"))


def _is_junk(code: str) -> bool:
    """Reject non-codes: bare years and all-identical runs like 000000/111111."""
    return bool(_YEAR_RE.match(code)) or len(set(code)) == 1


def _extract_code(text: str) -> str | None:
    t = _HEX_RE.sub(" ", text)
    t = _TIME_RE.sub(" ", _DATE_RE.sub(" ", t))
    m = _CODE_CTX_RE.search(t)                        # 1. code next to a keyword
    if m and not _is_junk(re.sub(r"[ -]", "", m.group(1))):
        return re.sub(r"[ -]", "", m.group(1))
    m = _SPACED_RE.search(t)                          # 2. "123 456"
    if m and not _is_junk(m.group(1) + m.group(2)):
        return m.group(1) + m.group(2)
    for m in _SIX_RE.finditer(t):                    # 3. standalone 6-digit
        if not _is_junk(m.group(1)):
            return m.group(1)
    for m in _ANY_RE.finditer(t):                    # 4. any 4-8 digit, non-junk
        if not _is_junk(m.group(1)):
            return m.group(1)
    return None


def latest_code(identifier: str | None = None) -> dict:
    """Return {"verification_code": <code|None>} from the freshest login email."""
    try:
        result = composio_gmail.fetch_emails(settings.otp_window, settings.otp_max_results)
        msgs = composio_gmail.messages(result)
    except Exception as e:  # noqa: BLE001
        return {"verification_code": None, "error": str(e)}

    # newest first, preferring auth-looking mail
    ranked = sorted(
        msgs,
        key=lambda m: (any(h in _msg_text(m).lower() for h in _HINTS), m.get("messageTimestamp", "")),
        reverse=True,
    )
    for m in ranked:
        code = _extract_code(_msg_text(m))
        if code:
            return {"verification_code": code}
    return {"verification_code": None}
