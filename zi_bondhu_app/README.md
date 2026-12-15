# Zi Bondhu App — Mobile API Guide

API reference for the **Zi Bondhu** mobile app (Odoo module `zi_bondhu_app`).

Technicians and plumbers register via JSON-RPC, the **web registration portal**, or the Android app, then sign in after an administrator approves the account. All Friend methods use **`POST /jsonrpc`** only.

**Auth (18.0.3.4.0+):**

| Kind | Methods | Credential |
|------|---------|------------|
| Public | `signup_friend`, location lists | `db` only (no session) |
| Login | `login_friend` | `db` + login/phone + **password** + Firebase → sets **`session_id` cookie** |
| Session | All other Friend methods | **`Cookie: session_id=…`** only — **do not** send `uid` / `password` in `args` |

**Billing:** install **`zi_bondhu_service_order`** — see that module's README and `/odoo/docs/zi-bondhu/09-service-order-records.md`. This module covers signup, login, profile, locations, tickets, and product catalog.

Session lifetime follows Odoo `sessions.max_inactivity_seconds`. On expiry, call `login_friend` again.

**Web portal:** `GET /bondhu/register` — public multi-step registration form (same backend as `signup_friend`).

**Module version:** `18.0.3.7.0` (requires `abm_hrms`, `bquick_firebase`, `bquick_helpdesk_fcm`, `bquick_helpdesk_sms`, `helpdesk_mgmt`, `product`, `web`; install `zi_bondhu_service_order` for billing / dashboard income)

---

## Web registration portal

Public browser registration — no Odoo login required.

| Item | Detail |
|------|--------|
| Register | `GET /bondhu/register` |
| Success | `GET /bondhu/register/success` |
| Submit | `POST /bondhu/register/submit` (multipart form) |
| Location APIs | `GET /bondhu/register/data/divisions` · `districts` · `upazilas` · `postcodes` · `companies` (optional `lang=bn` or `en`; legacy `/api/` paths still work) |
| Languages | Bangla (default UI) and English — client-side i18n |

On successful submit, the JSON response includes a **signed registration PDF**:

| Field | Meaning |
|-------|---------|
| `application_pdf_url` | Relative signed URL (`/friend/media/portal/signup/...`) — `GET` for PDF bytes |
| `application_pdf_filename` | e.g. `ZI-Bondhu-Application-Karim-Ahmed.pdf` |
| `application_pdf_expires_at` | ISO-8601 UTC expiry |
| `application_pdf_expires_in` | Seconds (default TTL **86400** — `friend_app.portal_signup_pdf_ttl`) |

Same PDF template as **ZI Bondhu → Friend users → Registration PDF**. Report uses fixed **ZI Bondhu** and **ZI Group** header logos (`static/img/`), English labels (`en_US`), single A4 page.

Functional detail: `/odoo/docs/zi-bondhu/08-registration.md`.

## Base URL

| Item | Example |
|------|---------|
| Server | `http://<host>:8099` |
| Endpoint | `POST /jsonrpc` |
| Content-Type | `application/json` |
| Database (`db`) | `HRMS` — **must be identical** for signup and login |

---

## JSON-RPC envelope

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "<friend_method>",
    "args": []
  },
  "id": 1
}
```

### Success

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": { }
}
```

### Error

Show `error.data.message` to the user:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "error": {
    "code": 200,
    "message": "Odoo Server Error",
    "data": {
      "name": "odoo.exceptions.UserError",
      "message": "Your ZI Bondhu account is pending administrator approval. Please try again later."
    }
  }
}
```

---

## Quick start flows

### Registration

1. `list_friend_companies` → `list_friend_divisions` → `list_friend_districts` → `list_friend_upazilas` → (optional) `list_friend_postcodes`
2. `signup_friend` with profile, NID, location ids, **`company_id`**, role flags (`is_technician` / `is_plumber` or legacy `friend_type`), Firebase fields
3. Show `message` from response; user **cannot log in** until `is_approved` is `true`

### Login

1. Email **or** phone + password + Firebase credentials
2. `login_friend`
3. Persist **`session_id` cookie** from the response (and optionally `session_info`: `uid`, `username`, `is_technician`, `is_plumber`, `is_approved`, location fields, etc.)
4. Send that cookie on every later Friend call; **omit** `uid` / `password` from `args`

---

## Firebase fields

Stored on `res.users` (from `bquick_firebase`):

| Field | Purpose |
|-------|---------|
| `firebase_device_token` | FCM registration token (push notifications) |
| `firebase_device_id` | Stable device / installation id from the mobile app |

**Rules**

- At least one of `firebase_device_token` or `firebase_device_id` is required on signup and login.
- **Recommended:** send **both** when the app has them.
- If only `firebase_device_id` is sent, it is copied into `firebase_device_token` as well (legacy fallback).

---

## Location & company APIs (no auth)

Companies from **Settings → Companies**. Locations from **Settings → Location Master** (`abm_hrms`). Call companies once for signup; locations in order: division → district → upazila → postcode.

### `list_friend_companies`

`args`: `["HRMS"]`

**Response:**

```json
[
  { "id": 1, "name": "Green Dot Limited" },
  { "id": 2, "name": "ZI Bondhu" }
]
```

### `list_friend_divisions`

`args`: `["HRMS"]`

**Response:**

```json
[
  { "id": 1, "name": "Dhaka" },
  { "id": 2, "name": "Chattogram" }
]
```

### `list_friend_districts`

`args`: `["HRMS", division_id]`

**Response:**

```json
[
  { "id": 10, "name": "Dhaka", "division_id": 1 }
]
```

### `list_friend_upazilas`

`args`: `["HRMS", district_id]`

**Response:**

```json
[
  { "id": 100, "name": "Dhanmondi", "district_id": 10 }
]
```

### `list_friend_postcodes` (optional)

`args`: `["HRMS", thana_id]` — `thana_id` = upazila id from previous step.

**Response:**

```json
[
  { "id": 1000, "name": "1209", "thana_id": 100 }
]
```

---

## Signup — `signup_friend`

`args`: `["HRMS", { ...values }]`

Creates a portal user with `is_approved: false`.

### Request fields (`args[1]`)

| Field | Required | Description |
|-------|----------|-------------|
| Role | Yes | At least one role — see [Role fields](#role-fields-signup) below |
| `password` | Yes | Minimum 8 characters |
| `name` | Yes | Full name |
| `firebase_device_token` | Yes* | FCM token |
| `firebase_device_id` | Yes* | Device / installation id |
| `nid_number` | Yes | 10, 13, or 17 digits |
| `nid_front` | Yes | User NID front — base64 (raw or `data:image/jpeg;base64,...`) |
| `nid_back` | Yes | User NID back — base64 |
| `nominee_name` | Yes | Nominee full name (aliases: `friend_nominee_name`) |
| `nominee_phone` | No | Nominee mobile (aliases: `friend_nominee_phone`) |
| `nominee_relation` | No | Relationship (aliases: `friend_nominee_relation`, `nominee_relationship`) |
| `nominee_nid_number` | No | Nominee NID — 10, 13, or 17 digits when provided |
| `nominee_nid_front` | Yes | Nominee NID front — base64 |
| `nominee_nid_back` | Yes | Nominee NID back — base64 |
| `image_1920` | No | User profile photo — base64 (aliases: `image`, `profile_image`, `profile_photo`, `avatar`) |
| `division_id` | Yes | Location API |
| `district_id` | Yes | Location API |
| `upazila_id` | Yes | Location API (alias: `thana_id`) |
| `postcode_id` | No | Location API |
| `company_id` | Yes | From `list_friend_companies` (alias: `friend_company_id`) |
| `login` / `email` | No** | Email address |
| `phone` | No** | Mobile number |

\* At least one Firebase field required. Prefer **both**.

\** Provide **either** email (`login`/`email`) **or** `phone`. If only `phone` is sent, it becomes Odoo `login` and `email`.

### Role fields (signup)

At least **one** of technician or plumber must be selected.

| Style | Fields | Example |
|-------|--------|---------|
| **Preferred (mobile + web)** | `is_technician`, `is_plumber` booleans | `"is_technician": true, "is_plumber": true` |
| List | `friend_types` array | `["technician", "plumber"]` |
| Legacy single | `friend_type` (alias: `type`) | `"technician"` or `"plumber"` |
| Legacy combined | `friend_type` comma-separated | `"technician,plumber"` |

| Payload | `is_technician` | `is_plumber` |
|---------|-----------------|--------------|
| Technician only | `true` | `false` |
| Plumber only | `false` | `true` |
| Both | `true` | `true` |

**Mobile app:** should send boolean flags and support dual-role signup. Legacy single `friend_type` remains accepted.

Functional overview: `/odoo/docs/zi-bondhu/08-registration.md`.

### Example — dual role (technician + plumber)

```json
{
  "login": "dual.role@example.com",
  "password": "SecurePass123",
  "name": "Dual Role User",
  "is_technician": true,
  "is_plumber": true,
  "firebase_device_token": "dK3f8xYzQ1:APA91bH...",
  "firebase_device_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "nid_number": "1234567890123",
  "company_id": 1,
  "division_id": 18,
  "district_id": 128,
  "upazila_id": 1215,
  "nid_front": "<BASE64_STRING>",
  "nid_back": "<BASE64_STRING>",
  "nominee_name": "Nominee Name",
  "nominee_phone": "01710000000",
  "nominee_relation": "Spouse",
  "nominee_nid_number": "1999999999999",
  "nominee_nid_front": "<BASE64_STRING>",
  "nominee_nid_back": "<BASE64_STRING>"
}
```

Response includes `is_technician: true` and `is_plumber: true` (no single `friend_type` when both roles are set).

### Example — email + both Firebase fields (technician)

**Request:**

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "signup_friend",
    "args": [
      "HRMS",
      {
        "login": "karim.ahmed@example.com",
        "password": "SecurePass123",
        "name": "Karim Ahmed",
        "friend_type": "technician",
        "firebase_device_token": "dK3f8xYzQ1:APA91bH...",
        "firebase_device_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "phone": "+8801712345678",
        "nid_number": "1234567890123",
        "company_id": 1,
        "division_id": 18,
        "district_id": 128,
        "upazila_id": 1215,
        "postcode_id": 5852,
        "nid_front": "<BASE64_STRING>",
        "nid_back": "<BASE64_STRING>",
        "nominee_name": "Nominee Name",
        "nominee_phone": "01710000000",
        "nominee_relation": "Spouse",
        "nominee_nid_number": "1999999999999",
        "nominee_nid_front": "<BASE64_STRING>",
        "nominee_nid_back": "<BASE64_STRING>",
        "image_1920": "<BASE64_STRING>"
      }
    ]
  },
  "id": 10
}
```

**Response `result`:**

```json
{
  "success": true,
  "uid": 417,
  "login": "karim.ahmed@example.com",
  "name": "Karim Ahmed",
  "friend_phone": "+8801712345678",
  "firebase_device_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "friend_nid_number": "1234567890123",
  "company_id": 1,
  "company": "Green Dot Limited",
  "division_id": 18,
  "division": "Dhaka",
  "district_id": 128,
  "district": "Dhaka",
  "upazila_id": 1215,
  "upazila": "Shahbagh",
  "postcode_id": 5852,
  "postcode": "1000",
  "friend_type": "technician",
  "is_technician": true,
  "is_plumber": false,
  "is_approved": false,
  "message": "Account created successfully. An administrator must approve your account before you can sign in."
}
```

### Example — phone only (plumber)

Omit `login` / `email`; include Firebase fields:

```json
{
  "phone": "01798765432",
  "password": "SecurePass123",
  "name": "Rahim Uddin",
  "friend_type": "plumber",
  "firebase_device_token": "dK3f8xYzQ1:APA91bH...",
  "firebase_device_id": "device-install-id-99",
  "nid_number": "1987654321098",
  "company_id": 1,
  "division_id": 18,
  "district_id": 128,
  "upazila_id": 1215,
  "nid_front": "<BASE64_STRING>",
  "nid_back": "<BASE64_STRING>",
  "nominee_name": "Nominee Name",
  "nominee_phone": "01710000000",
  "nominee_relation": "Spouse",
  "nominee_nid_number": "1999999999999",
  "nominee_nid_front": "<BASE64_STRING>",
  "nominee_nid_back": "<BASE64_STRING>",
  "image_1920": "<BASE64_STRING>"
}
```

Response sets `login` to the phone number (e.g. `"01798765432"`).

### Common signup errors

| Message | Cause |
|---------|--------|
| `friend_type must be technician or plumber.` / `Select at least one role` | Invalid or missing role fields |
| `firebase_device_token or firebase_device_id is required.` | No Firebase fields |
| `company is required.` / `Invalid company.` | Missing or bad `company_id` |
| `An account with this login already exists.` | Duplicate email / phone login |
| `An account with this phone number already exists.` | Duplicate phone |
| `An account with this NID number already exists.` | Duplicate NID |

---

## Login — `login_friend`

`args`:

```
[db, login, password, firebase_device_token, phone?, firebase_device_id?]
```

| Pos | Field | Notes |
|-----|--------|------|
| 0 | `db` | Same database as signup (`HRMS`) |
| 1 | `login` | Email, phone number, or `""` if using `phone` arg |
| 2 | `password` | Account password |
| 3 | `firebase_device_token` | FCM token (or use `firebase_device_id` only — see Firebase rules) |
| 4 | `phone` | Optional when `login` is empty |
| 5 | `firebase_device_id` | Optional; updated on login when provided |

**Requirements:** approved account (`is_approved: true`), valid password, Firebase credential(s).

Phone formats `017…`, `+88017…`, `88017…` are normalized for lookup.

### Example — login with email

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "login_friend",
    "args": [
      "HRMS",
      "karim.ahmed@example.com",
      "SecurePass123",
      "dK3f8xYzQ1:APA91bH_new_token",
      null,
      "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
    ]
  },
  "id": 20
}
```

Omit optional args instead of `null` if your client does not send them:

```json
"args": ["HRMS", "karim.ahmed@example.com", "SecurePass123", "dK3f8xYzQ1:APA91bH_new_token"]
```

### Example — login with phone in `login` position

```json
"args": [
  "HRMS",
  "+8801712345678",
  "SecurePass123",
  "dK3f8xYzQ1:APA91bH_new_token",
  null,
  "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
]
```

### Example — empty `login`, phone in arg 4

```json
"args": [
  "HRMS",
  "",
  "SecurePass123",
  "dK3f8xYzQ1:APA91bH_new_token",
  "01798765432"
]
```

### Response `result` (Friend fields highlighted)

Full Odoo `session_info` object. Important Friend keys:

```json
{
  "uid": 417,
  "db": "HRMS",
  "name": "Karim Ahmed",
  "username": "karim.ahmed@example.com",
  "friend_type": "technician",
  "firebase_device_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "is_technician": true,
  "is_plumber": false,
  "is_approved": true,
  "friend_phone": "+8801712345678",
  "friend_nid_number": "1234567890123",
  "division_id": 18,
  "division": "Dhaka",
  "district_id": 128,
  "district": "Dhaka",
  "upazila_id": 1215,
  "upazila": "Shahbagh",
  "postcode_id": 5852,
  "postcode": "1000"
}
```

Other Odoo keys (`user_context`, `cache_hashes`, etc.) may also be present.

### Login errors

| Situation | What you get |
|-----------|----------------|
| Not approved | `UserError` — pending approval message |
| Wrong password | `AccessDenied` — `Invalid login or password.` |
| Wrong `db` | `AccessError` — database not found |
| Unknown phone | `UserError` — no account for this phone number |

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| No `result.uid` / empty response | Use correct **`db`** (e.g. `HRMS`, not `DB`) |
| Pending approval | Approve in **ZI Bondhu → Friend users** |
| `firebase_device_token is required` | Pass token and/or `firebase_device_id` in args |
| Postman looks empty | Open **Response → Body**, not Preview |

---

## bKash number

bKash set/update goes through **pending requests**; admins approve in **ZI Bondhu → bKash Requests**. One approved bKash per Friend user.

**Account type** (`friend_bkash_account_type`) is required on set/update:

| Value | Meaning |
|-------|---------|
| `personal` | Personal bKash wallet |
| `merchant` | Merchant bKash wallet |
| `agent` | Agent bKash wallet |

| Method | When | Args |
|--------|------|------|
| `request_friend_bkash_number_set` | First-time link (no approved number yet) | `[friend_bkash_number, friend_bkash_account_type] (+ session cookie)` |
| `request_friend_bkash_number_update` | Change an existing approved number/type | `[friend_bkash_number, friend_bkash_account_type] (+ session cookie)` |
| `list_friend_pending_bkash_requests` | List own pending requests | `[]` + session cookie |

Read approved number, account type, and pending summary via **`get_friend_profile`**.

---

## Helpdesk ticket workflow

Technicians see tickets assigned to them (`user_id` = logged-in user). Ticket stages follow this flow:

| Step | Action | Stage |
|------|--------|-------|
| 1 | Ticket released to field (no assignee) | **Awaiting** (`helpdesk_mgmt.helpdesk_ticket_stage_awaiting`) |
| 2 | Technician assigned (`assign_to_me`, Odoo UI, or CRM API) | **Assigned** (`zi_bondhu_app.helpdesk_ticket_stage_assigned`) |
| 3 | Technician submits product serial (starts service) | **In Progress** (`helpdesk_mgmt.helpdesk_ticket_stage_in_progress`) |
| 4 | Technician closes ticket | **Done** (`helpdesk_mgmt.helpdesk_ticket_stage_done`) |
| — | Assignee removed (`user_id` cleared) | **Awaiting** |

**Assignment rules**

- Any change to **Assigned to** (`user_id`) — from the mobile app, Odoo back office, or CRM integration — sets the stage as above.
- Approved Friend technicians and plumbers appear in the assignee list; internal users can also be assigned.

**Authenticated helpdesk APIs** require the ticket to be **assigned to the logged-in user**.

`args` pattern for all authenticated methods below:

```
[ticket_id, ...] (+ session cookie)
```

---

## Update product serial — `update_friend_ticket_product_serial_number`

Stores `product_serial_number` on the ticket and moves it to **In Progress** (service start).

`args`: `[ticket_id, product_serial_number]` (+ session cookie)

### Example request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "update_friend_ticket_product_serial_number",
    "args": [
      "HRMS",
      468,
      "01615757519",
      17,
      "SN-ABC-123456"
    ]
  },
  "id": 30
}
```

### Response `result`

```json
{
  "success": true,
  "ticket_id": 17,
  "number": "HT00017",
  "product_serial_number": "SN-ABC-123456",
  "stage_id": 2,
  "stage_name": "In Progress"
}
```

---

## Update product broken flag — `update_friend_ticket_is_product_broken`

`args`: `[ticket_id, is_product_broken]` (+ session cookie)

`is_product_broken` accepts `true`/`false`, `1`/`0`, or `"yes"`/`"no"`.

### Response `result`

```json
{
  "success": true,
  "ticket_id": 17,
  "number": "HT00017",
  "is_product_broken": true
}
```

---

## Close ticket — `close_friend_ticket`

Moves the ticket to **Done**. Idempotent if already closed (`action`: `"already_closed"`).

`args`: `[ticket_id]` (+ session cookie)

### Response `result`

```json
{
  "success": true,
  "action": "closed",
  "ticket_id": 17,
  "number": "HT00017",
  "stage_id": 5,
  "stage_name": "Done",
  "closed": true
}
```

---

## Payment requested — `set_friend_ticket_payment_requested`

Moves the ticket to **Payment Requested**. Idempotent if already there (`action`: `"already_payment_requested"`). Returns the SMS payment link from `bquick_helpdesk_sms`.

`args`: `[ticket_id]` (+ session cookie)

### Response `result`

```json
{
  "success": true,
  "action": "payment_requested",
  "ticket_id": 17,
  "number": "HT00017",
  "stage_id": 8,
  "stage_name": "Payment Requested",
  "sms_payment_link": "https://invoice.sslcommerz.com/invoice-form?refer=...",
  "sms_payment_amount": 1500.0
}
```

### Helpdesk API errors

| Message | Cause |
|---------|--------|
| `Only ZI Bondhu users can update helpdesk tickets.` | Not a Friend technician/plumber |
| `You are not allowed to update this helpdesk ticket.` | Ticket not assigned to this user |
| `Helpdesk ticket not found.` | Invalid `ticket_id` |
| `Done helpdesk stage is not configured.` | Done stage missing in database |
| `Payment Requested helpdesk stage is not configured.` | Payment Requested stage missing |
| `note is required.` | Empty log note text |

---

## Post technician note — `post_friend_ticket_log_note`

Stores **rich-text HTML** on the ticket field **`technician_note`** (same type as ticket `description`). Replaces the previous chatter log-note behavior.

Only the **assigned** Friend technician/plumber can update this field. Each call **overwrites** the current value.

`args`: `[ticket_id, note]` (+ session cookie)

The `note` argument must be **HTML** (e.g. `<p>…</p>`). Plain text is also accepted if non-empty. Empty HTML such as `<p></p>` is rejected.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "post_friend_ticket_log_note",
    "args": [
      "HRMS",
      417,
      "SecurePass123",
      17,
      "<p>Replaced faulty valve; <strong>customer confirmed</strong>.</p>"
    ]
  },
  "id": 1
}
```

### Response `result`

```json
{
  "success": true,
  "ticket_id": 17,
  "number": "HT00017",
  "technician_note": "<p>Replaced faulty valve; <strong>customer confirmed</strong>.</p>"
}
```

---

## Billing (service orders)

Field billing is handled by **`zi_bondhu_service_order`**, not this module. See **`zi_bondhu_service_order/README.md`** and `/odoo/docs/zi-bondhu/09-service-order-records.md` for Friend JSON-RPC methods (create/list/confirm lines, invoice PDF, payment states).

When a ticket's **service category** has **Service fee applicable** enabled, the configured **service order product** is added automatically on billing record creation (default: **Technician Service Order** on Service and Maintenance categories). **Re-Installation** tickets do not get a service order line.

Standard categories (sequence): **Service** (10), **Re-Installation** (15), **Maintenance** (20). Configure per category under **Helpdesk → Configuration → Ticket Categories**.

Use **`list_friend_products`** / **`list_friend_product_categories`** (below) for the product catalog when building billing lines.

---

## External CRM outbound (settings)

Configured under **Helpdesk → Configuration → Settings → External CRM outbound**:

| Setting | System parameter |
|---------|------------------|
| Push updates to external CRM | `friend_app.external_crm_outbound_enabled` |
| Base URL | `friend_app.external_crm_base_url` (e.g. `https://greendot.ihelpbd.com`) |
| Authorization header | `friend_app.external_crm_authorization` |
| Send immediately (skip queue) | `friend_app.external_crm_sync_send` |

Outbound HTTP calls are implemented in `zi_bondhu_crm_integration`. See **`CALL_CENTER_API.md`** for endpoint details (`update-status`, `update-technician`, `update-barcode`, `update-invoice`) and the **Multi-actor interactions** section (loop prevention, conflict risks, outbound fan-out).

### Multi-actor note

Tickets are also created/updated by **External CRM** portal users and **Odoo internal** staff. Inbound CRM writes do not echo outbound (no sync loop). ZI Bondhu actions on assigned tickets **do** push to the CRM when outbound is enabled. See `zi_bondhu_crm_integration/CALL_CENTER_API.md` for the full interaction matrix.

---

## Profile images (`get_friend_profile`)

Image fields no longer return base64. When an image exists, each field is an object:

```json
{
  "image_256": {
    "url": "https://odoo.example.com/friend/media/profile/image_256?db=HRMS&token=...",
    "expires_at": "2026-07-19T05:40:00+00:00",
    "expires_in": 900,
    "refresh": "get_friend_profile"
  },
  "friend_nid_front": false
}
```

Profile photo is returned as **`image_256`** (Odoo 256px variant — lighter for mobile). Signup still accepts `image_1920` / aliases; Odoo stores the original and exposes resized variants.

| Field | Meaning |
|-------|---------|
| `url` | `GET` raw image bytes |
| `expires_at` / `expires_in` | Token lifetime |
| `refresh` | Call `get_friend_profile` again to mint fresh URLs |

Missing images remain `false`.

---

## Product catalog (`list_friend_products` / `search_friend_products` / `list_friend_product_categories`)

Use these Friend `common` methods instead of raw `execute_kw` on `product.product` / `product.category`.

**Domain:** active products with `service_ok = true`, ordered by `sequence, name, id`. Drag-and-drop the handle on **Products** list in Odoo to change Friend app order (`product.template.sequence`).

**Images:** `image_128` is a permanent signed URL object (no `expires_at` / `refresh`):

```json
{
  "image_128": {
    "url": "https://odoo.example.com/friend/media/product/12/image_128?db=HRMS&token=..."
  }
}
```

`GET` the URL to download raw image bytes. Category images use `/friend/media/category/<id>/image_128`.

### List products

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "list_friend_products",
    "args": ["HRMS", 497, "password", {"category_id": 12, "lang": "bn_IN"}]
  },
  "id": 1
}
```

Optional 4th argument is an **options object** (not positional pagination):

| Field | Type | Description |
|-------|------|-------------|
| `category_id` | integer | Filter products by category |
| `lang` | string | Translation, e.g. `bn_IN`, `en_US` |

Omit the options object or pass `{}` to list all matching products.

### Search products

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "search_friend_products",
    "args": ["HRMS", 497, "password", "১০ ইঞ্চি হিরন মি", {"category_id": 12, "lang": "bn_IN"}]
  },
  "id": 1
}
```

### List categories

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "common",
    "method": "list_friend_product_categories",
    "args": ["HRMS", 497, "password", {"lang": "bn_IN"}]
  },
  "id": 1
}
```

Categories are ordered by `sequence` when module `product_category_sequence` is installed.

---

## Field aliases (signup request)

| API key | Aliases |
|---------|---------|
| `friend_type` | `type` |
| `phone` | `friend_phone` |
| `nid_number` | `friend_nid_number` |
| `nid_front` | `friend_nid_front`, `nid_image_front`, `nid_photo_front`, `nid_image` (legacy front) |
| `nid_back` | `friend_nid_back`, `nid_image_back`, `nid_photo_back` |
| `nominee_name` | `friend_nominee_name` |
| `nominee_phone` | `friend_nominee_phone` |
| `nominee_relation` | `friend_nominee_relation`, `nominee_relationship` |
| `nominee_nid_number` | `friend_nominee_nid_number` |
| `nominee_nid_front` | `friend_nominee_nid_front`, `nominee_nid_image_front`, `nominee_nid_photo_front` |
| `nominee_nid_back` | `friend_nominee_nid_back`, `nominee_nid_image_back`, `nominee_nid_photo_back` |
| `image_1920` | `image`, `profile_image`, `profile_photo`, `avatar` |
| `upazila_id` | `thana_id` |
| `postcode_id` | `post_code_id` |
| `login` | `email` |

---

## API summary

| Method | Args | Returns |
|--------|------|---------|
| `list_friend_companies` | `[db]` | `[{id, name}]` |
| `list_friend_divisions` | `[db]` | `[{id, name}]` |
| `list_friend_districts` | `[db, division_id]` | `[{id, name, division_id}]` |
| `list_friend_upazilas` | `[db, district_id]` | `[{id, name, district_id}]` |
| `list_friend_postcodes` | `[db, thana_id]` | `[{id, name, thana_id}]` |
| `signup_friend` | `[db, values]` | Signup result (see above) |
| `login_friend` | `[db, login, password, fcm_token, phone?, device_id?]` | `session_info` |
| `get_friend_profile` | `[]` + session cookie | Profile object; `image_256` + NID fields are `{url, expires_at, expires_in, refresh}` or `false` |
| `list_friend_products` | `[options?]` + session | All service products; `options`: `{category_id?, lang?}`; `image_128` is `{url}` or `false` (no expiry) |
| `search_friend_products` | `[search, options?]` + session | Filtered service products; same `options` and image shape |
| `list_friend_product_categories` | `[options?]` + session | All categories ordered by `sequence`; `options`: `{lang?}`; `image_128` is `{url}` or `false` |
| `request_friend_bkash_number_set` | `[friend_bkash_number, friend_bkash_account_type] (+ session cookie)` | Pending set request (`personal` / `merchant` / `agent`) |
| `request_friend_bkash_number_update` | `[friend_bkash_number, friend_bkash_account_type] (+ session cookie)` | Pending update request |
| `list_friend_pending_bkash_requests` | `[]` + session cookie | Pending bKash requests |
| `assign_friend_ticket_to_me` | `[ticket_id]` + session | Claim ticket |
| `update_friend_ticket_product_serial_number` | `[ticket_id, serial]` + session | Serial + stage (In Progress) |
| `update_friend_ticket_is_product_broken` | `[ticket_id, bool]` + session | `{success, is_product_broken, ...}` |
| `close_friend_ticket` | `[ticket_id]` + session | `{success, closed, stage_id, ...}` |
| `set_friend_ticket_payment_requested` | `[ticket_id]` + session | `{success, stage_id, sms_payment_link, ...}` |
| `post_friend_ticket_log_note` | `[ticket_id, note]` + session | `{success, technician_note, ...}` |
| `get_friend_dashboard` | `[]` + session | Dashboard counts |

Billing Friend methods (`get_or_create_friend_service_order`, line add/remove, confirm, invoice PDF, etc.) live in **`zi_bondhu_service_order`** — see that module's README.

---

## Mobile checklist

- [ ] Same `db` string for every call (signup + login + locations)
- [ ] `POST /jsonrpc` only
- [ ] Send `firebase_device_token` and `firebase_device_id` on signup when available
- [ ] Refresh FCM token on each login; pass `firebase_device_id` when it changes
- [ ] Location pickers: division → district → upazila → (optional) postcode
- [ ] NID image as base64
- [ ] Block login UI until `is_approved` is `true`
- [ ] Support login by email or phone
- [ ] Parse errors from `error.data.message`
- [ ] Helpdesk: only update tickets assigned to the logged-in user
- [ ] Submit serial number to start service (moves ticket to In Progress)
- [ ] Close ticket when job is complete (moves to Done)
- [ ] Billing: use **`zi_bondhu_service_order`** Friend APIs (not this module)

---

## Server setup

```bash
./odoo-18/odoo-bin -c /odoo/confs/abm-hrms.conf -d HRMS -u bquick_firebase,zi_bondhu_app,zi_bondhu_crm_integration --stop-after-init
```

| Task | Where in Odoo |
|------|----------------|
| Approve users | **ZI Bondhu → Friend users → Approve** |
| Location data | **Settings → Location Master** |
| Firebase config | **Settings → Firebase** (FCM credentials) |
| External CRM outbound | **Helpdesk → Configuration → Settings → External CRM outbound** |
| View device token / id | User form → **Firebase push** or **ZI Bondhu** tab |

---

## Support checklist (new environments)

1. Confirm database name (`HRMS` or other) with backend team  
2. Confirm public URL and port (`8099` in default conf)  
3. Location Master populated before testing signup  
4. Modules installed: `bquick_firebase`, `zi_bondhu_app`, `zi_bondhu_crm_integration`, `abm_hrms`
