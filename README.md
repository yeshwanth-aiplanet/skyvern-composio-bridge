# Skyvern Composio Bridge

A tiny service that lets [Skyvern](https://github.com/skyvern-ai/skyvern) complete
**email-code 2FA logins on its own** — no manual pasting.

Many SaaS apps email a one-time **verification code** during login. Skyvern can't
read an inbox, but it *can* poll a URL for the code (`totp_verification_url`). This
bridge is that URL: it reads the newest login email from a connected Gmail (via
[Composio](https://composio.dev)'s managed OAuth), pulls out the code, and returns it
in the shape Skyvern expects.

> **Scope:** emailed numeric **verification codes** (the 6-digit style). Magic links
> ("click this link to sign in") are intentionally **not** handled — that's a
> different, unreliable flow.

## How it works

```
Skyvern hits a code screen → POSTs to this bridge (/otp)
   → bridge reads the newest login email from Gmail (Composio)
   → extracts the verification code → returns {"verification_code": "123456"}
   → Skyvern types it in → logged in
```

## Quick start

```bash
cp .env.example .env          # add your COMPOSIO_API_KEY
docker compose up -d          # bridge on http://localhost:8099
```

Then open **http://localhost:8099/bridge** and:

1. **Connect Gmail** — authorize the inbox that receives your login codes. The
   status bar shows the connected address.
2. **Copy the endpoint** — `http://host.docker.internal:8099/otp`.
3. **Test** — click *Read latest code* to confirm it's reading the right inbox.

### Wire it into Skyvern

In your Skyvern workflow:

- Set the **2FA Verification URL** to `http://host.docker.internal:8099/otp`
  (use `http://localhost:8099/otp` if the bridge isn't in Docker).
- On the credential, choose **Email** 2FA with the inbox address as the identifier.
- In the workflow's **Agent System Prompt**, tell the model to retrieve the code the
  moment a code screen appears (smaller models otherwise wait):

  > When you reach a verification-code / OTP / "enter the code" screen, treat the
  > code as already sent: set `should_enter_verification_code = true`, retrieve the
  > code, and type it. Never wait, resend, or terminate for a "missing code".

That's it — email-code logins now complete hands-off.

## Group / shared mailboxes

You can't OAuth a Google Group. You don't need to: a group **fans out a copy of
every message to each member's inbox**. Connect the bridge to **one member inbox**
and it sees the codes for every account that emails the group. No forwarding rule.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/otp` | Returns `{"verification_code": "..."}` from the latest login email |
| `GET` | `/gmail/status` | `{connected, email}` — which inbox is attached |
| `POST` | `/gmail/connect` | Starts Gmail OAuth (replaces the current inbox); returns a redirect URL |
| `GET` | `/bridge` | The control UI |
| `GET` | `/health` | Liveness |

## Run without Docker

```bash
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
COMPOSIO_API_KEY=... ./venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8099
```

## Config

| Env var | Default | Notes |
| --- | --- | --- |
| `COMPOSIO_API_KEY` | — | required; from app.composio.dev |
| `COMPOSIO_USER_ID` | `skyvern-bridge` | any stable string; scopes the Gmail connection |

## License

MIT — see [LICENSE](LICENSE).
