# Bquick Firebase

Generic Firebase Cloud Messaging (FCM) for Odoo 18.

## Credential security

Service account keys are **never** stored in plain text in `ir.config_parameter`.

| Mode | Description |
|------|-------------|
| **File on server** (recommended) | Path to JSON on disk (`chmod 600`). Optional env: `BQUICK_FIREBASE_SERVICE_ACCOUNT_PATH` |
| **Encrypted in database** | JSON encrypted with Fernet using Odoo `database.secret`; only admins see/upload |

- **Settings → Firebase** is only visible to **Firebase / FCM configuration**; other users can open Settings normally (same pattern as Inventory).
- Push sending uses the server config with `sudo()` so helpdesk agents do not need Firebase admin rights.
- Upload field is **write-only**: saved JSON is not shown again after save.
- Logs never print private keys or full JSON.

## Configuration

**Settings → Firebase** (sidebar icon uses official Firebase logomark from brand assets)

Brand icons live in the module under `static/description/` and `static/img/` (sourced from `/odoo/firebase-brand-assets`).

Legacy HR settings blocks (e.g. Payroll) from other addons are hidden on unrelated tabs via `static/src/js/settings_legacy_blocks.js` in this module only.

1. Enable Firebase
2. Project ID
3. Choose storage mode and set file path **or** paste JSON once (encrypted)

```bash
pip install google-auth requests cryptography
```

## API

Delivery only — callers prepare `title`, `body`, and `data`:

```python
firebase = self.env["bquick.firebase.service"]
if firebase.is_enabled():
    firebase.send_notification(
        token, title="...", body="...", data={...}, data_only=True
    )
    firebase.send_notifications_to_users(
        users, title="...", body="...", data={...}, data_only=True
    )
```

When `data_only=True`, FCM sends only the `data` block (plus `android.priority=high`).
`title` and `body` are copied into `data` for the mobile app to show a local notification.

`send_push` / `send_push_to_users` remain as aliases for older code.

Device tokens: `res.users.firebase_device_token`

### Mobile: register FCM token (after login)

Call `res.users.set_firebase_device_token` once the session is authenticated (standard
`object` / `execute_kw` RPC). The token is optional; omit it or pass an empty string to clear.

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "YOUR_DB",
      2,
      "YOUR_PASSWORD_OR_API_KEY",
      "res.users",
      "set_firebase_device_token",
      ["FCM_DEVICE_TOKEN_HERE"]
    ]
  },
  "id": null
}
```

Login (`common.login`) is unchanged — three arguments only.

## Debug logging (temporary)

Enable **Settings → Firebase → Verbose trace logs**. Server log lines are prefixed with:

- `bquick_firebase: [trace] …` — config, token, HTTP request/response
- `helpdesk_fcm [trace] …` — ticket stage, schedule, job, recipients

Also grep `bquick_firebase:` and `helpdesk_fcm:` for non-trace messages. Set the option to **off** when finished.

Example (trace on, ticket moved to Awaiting):

```
helpdesk_fcm [trace] write.awaiting | ticket='HD-001', ...
helpdesk_fcm [trace] schedule.start | helpdesk_fcm_enabled=True, ...
bquick_firebase: [trace] send_push.http_response | status_code=200, ...
```

## Production checklist

- Prefer **file on server** outside the web root and git  
- `chmod 600` on the JSON file  
- Do not paste production keys into chat or tickets  
- Rotate keys in Firebase Console if exposed  
