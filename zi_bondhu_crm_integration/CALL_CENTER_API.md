# Call Center Integration API

> **CRM team:** For migration notes and removed sale-order APIs, see [`docs/zi-bondhu/12-crm-api-changelog.md`](../../../../docs/zi-bondhu/12-crm-api-changelog.md). Import Insomnia collection [`docs/zi-bondhu/insomnia/ZI-CRM.yaml`](../../../../docs/zi-bondhu/insomnia/ZI-CRM.yaml) for ready-made requests.

**Module:** `zi_bondhu_crm_integration` (v18.0.1.36.0)  
**Related modules:** `zi_bondhu_service_order`, `zi_bondhu_crm_integration`, `zi_bondhu_app`, `helpdesk_mgmt`, `abm_hrms`, `queue_job`  
**Model:** `friend.crm.integration` (abstract — inbound methods via JSON-RPC `execute_kw`; outbound via `friend.crm.outbound` mixin)

---

## Overview

These APIs connect a call center (e.g. iHelpBD / Green Dot) to Odoo helpdesk tickets.

| Method | Direction | Status |
|--------|-----------|--------|
| `create_service_request` | Call center → Odoo | Implemented |
| `get_service_request` | Call center → Odoo | Implemented |
| `list_service_requests` | Call center → Odoo | Implemented |
| `list_customers` | Call center → Odoo | Implemented |
| `get_customer_by_mobile` | Call center → Odoo | Implemented |
| `list_technicians` | Call center → Odoo | Implemented |
| `list_postcodes` | Call center → Odoo | Implemented |
| `list_service_categories` | Call center → Odoo | Implemented |
| `list_products` | Call center → Odoo | Implemented |
| `assign_service_request_technician` | Call center → Odoo | Implemented |
| `remove_service_request_technician` | Call center → Odoo | Implemented |
| `set_service_request_awaiting` | Call center → Odoo | Implemented |
| `set_service_request_done` | Call center → Odoo | Implemented |
| `set_service_request_cancelled` | Call center → Odoo | Implemented |
| `set_service_request_review` | Call center → Odoo | Implemented |
| `get_service_order` | Call center → Odoo | Implemented |
| `list_service_orders_by_ticket` | Call center → Odoo | Implemented |
| `list_service_orders` | Call center → Odoo | Implemented |
| **Outbound — `update-status`** | Odoo → Green Dot / iHelpBD | **Implemented** |
| **Outbound — `update-technician`** | Odoo → Green Dot / iHelpBD | **Implemented** |
| **Outbound — `update-barcode`** | Odoo → Green Dot / iHelpBD | **Implemented** |
| **Outbound — `update-invoice`** | Odoo → Green Dot / iHelpBD | **Implemented** |

Service requests and complaints use the **same payload and endpoint** (`create_service_request`).

Tickets are stored as `helpdesk.ticket`. Odoo generates its own internal `number` (e.g. `HT00003`). The call center reference is stored in `crm_ticket_number`. Outbound sync requires **`crm_ticket_number`** on the ticket (`crm_ext_id` is optional).

---

## Authentication & Setup

### Odoo user requirements

Each call center receives a **dedicated portal user** assigned to the security group:

- **Call Center Integration** (`zi_bondhu_crm_integration.group_friend_crm_integration`)

This group grants access to all `friend.crm.integration` methods and read/write rights on related models (helpdesk tickets, partners, locations, categories, stages).

### JSON-RPC endpoint

```
POST {ODOO_BASE_URL}/jsonrpc
Content-Type: application/json
```

Standard Odoo JSON-RPC envelope:

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "DATABASE_NAME",
      USER_ID,
      "PASSWORD",
      "friend.crm.integration",
      "METHOD_NAME",
      [PAYLOAD]
    ]
  }
}
```

| Argument | Description |
|----------|-------------|
| `DATABASE_NAME` | Odoo database name (e.g. `HRMS`) |
| `USER_ID` | Integer uid of the call center portal user |
| `PASSWORD` | Portal user password or API key |
| `METHOD_NAME` | One of the API methods below |
| `PAYLOAD` | Single JSON object (dict) passed to the method |

### Success / error responses

**Success** — methods return a JSON object with `"success": true` (plus method-specific fields).

**Error** — Odoo returns a JSON-RPC error:

```json
{
  "jsonrpc": "2.0",
  "error": {
    "code": 200,
    "message": "Odoo Server Error",
    "data": {
      "name": "odoo.exceptions.UserError",
      "message": "mobile_number is required."
    }
  }
}
```

Common error types:

| Exception | Typical cause |
|-----------|---------------|
| `AccessError` | User not in Call Center Integration group |
| `UserError` | Invalid or missing payload fields |
| `ValidationError` | Odoo field validation failure |

---

## Service Request Payload Schema

Shared field definitions used by create, get, and list responses.

### Inbound fields (create / update)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | integer / string | No | Call center external id → stored as `crm_ext_id` |
| `ticket_number` | string | **Yes** | Call center ticket reference → `crm_ticket_number` |
| `customer_name` | string | No | Used only when **creating** a new customer; ignored for lookup |
| `mobile_number` | string | **Yes** | Customer lookup key → `res.partner.mobile` |
| `contact_person_number` | string | No | Stored on ticket |
| `product_type` | string | No | Free-text product label |
| `model_name` | string | No | Free-text model name |
| `product_serial_number` | string | No | Serial number |
| `service_type` | integer | No | `helpdesk.ticket.category` **id** (skipped silently if not found) |
| `problem_details` | string | **Yes** | Ticket title + description body |
| `priority_level` | string / int | No | `low`, `medium`, `high`, `very high` (or `0`–`3`) |
| `service_status` | string | No | Stored as `crm_service_status` |
| `division` | string | No | Exact name match against `division`; text fallback if no match |
| `division_id` | integer | No | `division` record id (preferred over `division`) |
| `district` | string | No | Exact name match against `district`; text fallback if no match |
| `district_id` | integer | No | `district` record id (preferred over `district`) |
| `upozila` | string | No | Exact name match against `district.thana`; text fallback if no match |
| `upazila_id` | integer | No | `district.thana` record id (preferred over `upozila`; alias: `upozila_id`) |
| `full_address` | string | No | Stored on `res.partner.street` |
| `customer_remarks` | string | No | Appended to ticket description (HTML) |
| `ticket_status` | integer | No | `helpdesk.ticket.stage` **id** |
| `customer_type` | string | No | `new` or `existing` |
| `status_from_crm` | string | No | Stored as `crm_status` |
| `default_service_lead_time` | integer | No | Lead time in hours |
| `created_at` | string | No | CRM creation timestamp → `crm_ticket_created_at` |

**Datetime formats accepted:** `YYYY-MM-DD HH:MM:SS`, `YYYY-MM-DDTHH:MM:SS`, `YYYY-MM-DD`

### Outbound fields (get / list responses)

Same shape as inbound, with these differences:

| Field | Outbound format |
|-------|-----------------|
| `service_type` | Category **name** (string), not id — e.g. `"Repair"` |
| `ticket_status` | Stage **name** (string), not id — e.g. `"New"` |
| `ticket_number` | `crm_ticket_number`, or Odoo `number` if CRM number is empty |
| `created_at` | `crm_ticket_created_at`, or Odoo `create_date` as fallback |

Additional response-only fields:

| Field | Description |
|-------|-------------|
| `success` | Always `true` on success |
| `ticket_id` | Odoo internal id (`helpdesk.ticket.id`) |
| `number` | Odoo-generated ticket number (e.g. `HT00003`) |

---

## API 1 — Create or Update Service Request

**Method:** `create_service_request`

Creates a new helpdesk ticket or updates an existing one.

### Business rules

- **Customer lookup** by `mobile_number`. Creates `res.partner` if not found.
- **`customer_name`** is only used when creating a new partner (not for lookup).
- **`full_address`** is written to `res.partner.street` on create/update.
- **New customers** also receive the same resolved location as the ticket:
  `division_id`, `district_id`, `upazila_id` (from payload ids or names).
  Existing partners matched by mobile are **not** overwritten for these fields.
- **Duplicate handling:** same `ticket_number` + same API user (`create_uid`) → **update** existing ticket.
- **`service_type`:** invalid category id is skipped (no error).
- **`user_id`** is explicitly set to empty on create (no auto-assignment to the API user).
- Complaints and service requests use the **same endpoint**.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "create_service_request",
      [
        {
          "id": 1,
          "ticket_number": "SR-202406040001",
          "customer_name": "John Doe",
          "mobile_number": "01810033495",
          "contact_person_number": "01810033495",
          "product_type": "Laptop",
          "model_name": "HP Pavilion",
          "product_serial_number": "SN123456",
          "service_type": 3,
          "problem_details": "Screen not working",
          "priority_level": "high",
          "service_status": "pending",
          "division_id": 18,
          "district_id": 128,
          "upazila_id": 1350,
          "full_address": "House#123, Road#5",
          "customer_remarks": "Urgent please",
          "ticket_status": 1,
          "customer_type": "new",
          "status_from_crm": "pending",
          "default_service_lead_time": 24,
          "created_at": "2024-06-04 10:00:00"
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "action": "created",
  "ticket_id": 3,
  "number": "HT00003",
  "crm_ticket_number": "SR-202406040001"
}
```

| Field | Description |
|-------|-------------|
| `action` | `"created"` or `"updated"` |
| `ticket_id` | Odoo helpdesk ticket id |
| `number` | Odoo-generated ticket number |
| `crm_ticket_number` | Call center ticket reference |

---

## API 2 — Get Single Service Request

**Method:** `get_service_request`

Returns one ticket in call center payload format.

### Lookup

Provide at least one of:

| Field | Description |
|-------|-------------|
| `ticket_number` | Matches `crm_ticket_number` |
| `id` | Matches `crm_ext_id` (call center external id) |

Both may be supplied together for a stricter match.

Returns tickets from **all creators** visible to the call center user (not limited to tickets created by the API user).

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "get_service_request",
      [
        {
          "ticket_number": "SR-202406040001"
        }
      ]
    ]
  }
}
```

Alternative lookup by CRM external id:

```json
{
  "id": 1,
  "ticket_number": "SR-202406040001"
}
```

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "number": "HT00003",
  "id": 1,
  "ticket_number": "SR-202406040001",
  "customer_name": "John Doe",
  "mobile_number": "01810033495",
  "contact_person_number": "01810033495",
  "product_type": "Laptop",
  "model_name": "HP Pavilion",
  "product_serial_number": "SN123456",
  "service_type": "Repair",
  "problem_details": "Screen not working",
  "priority_level": "high",
  "service_status": "pending",
  "division": "Dhaka",
  "district": "Dhaka",
  "upozila": "Mohammadpur",
  "full_address": "House#123, Road#5",
  "customer_remarks": "Urgent please",
  "ticket_status": "New",
  "customer_type": "new",
  "status_from_crm": "pending",
  "default_service_lead_time": 24,
  "created_at": "2024-06-04 10:00:00"
}
```

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number or id is required.` | Neither lookup field provided |
| `Service request not found.` | No matching ticket |

---

## API 3 — List Service Requests (Date Range)

**Method:** `list_service_requests`

Returns all helpdesk tickets within a date range, in call center payload format.

### Date filtering

A ticket is included if **either**:

1. `crm_ticket_created_at` is set and falls within the range, **or**
2. `crm_ticket_created_at` is empty and Odoo `create_date` falls within the range.

This ensures both CRM-synced tickets and manually created Odoo tickets can appear in results.

**Date-only values** (e.g. `"2024-06-30"`) for `date_to` are treated as end-of-day (`23:59:59`).

Tickets are ordered by `create_date desc, id desc`.

### Request parameters

| Field | Required | Aliases | Description |
|-------|----------|---------|-------------|
| `date_from` | **Yes** | `created_from` | Range start |
| `date_to` | **Yes** | `created_to` | Range end |
| `limit` | No | — | Max records to return |
| `offset` | No | — | Pagination offset (default `0`) |

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_service_requests",
      [
        {
          "date_from": "2024-05-01",
          "date_to": "2024-06-30",
          "limit": 100,
          "offset": 0
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "count": 1,
  "date_from": "2024-05-01 00:00:00",
  "date_to": "2024-06-30 23:59:59",
  "tickets": [
    {
      "ticket_id": 3,
      "number": "HT00003",
      "id": 1,
      "ticket_number": "SR-202406040001",
      "customer_name": "John Doe",
      "mobile_number": "01810033495",
      "contact_person_number": "01810033495",
      "product_type": "Laptop",
      "model_name": "HP Pavilion",
      "product_serial_number": "SN123456",
      "service_type": false,
      "problem_details": "Screen not working",
      "priority_level": "high",
      "service_status": "pending",
      "division": "Dhaka",
      "district": "Dhaka",
      "upozila": "Mohammadpur",
      "full_address": "House#123, Road#5",
      "customer_remarks": "Urgent please",
      "ticket_status": "New",
      "customer_type": "new",
      "status_from_crm": "pending",
      "default_service_lead_time": 24,
      "created_at": "2024-06-04 10:00:00"
    }
  ]
}
```

### Date range tips

- Use the **CRM `created_at` year** when filtering API-created tickets (e.g. `2024-05-01` to `2024-06-30`).
- Use the **Odoo creation year** when including manually created tickets (e.g. `2026-01-01` to `2026-12-31`).
- A ticket created in Odoo in 2026 with no `crm_ticket_created_at` will **not** appear in a 2024 range.

---

## API 4 — List Customers

**Method:** `list_customers`

Returns active Odoo customers only: partners with **`customer_rank > 0`** (including those created via `create_service_request`, which sets `customer_rank` to `1`).

### Request parameters

| Field | Required | Description |
|-------|----------|-------------|
| `search` | No | Filter by name, mobile, or phone (case-insensitive) |
| `q` | No | Alias for `search` |
| `limit` | No | Max records to return |
| `offset` | No | Pagination offset (default `0`) |

Pass an empty object `{}` to list all matching customers.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_customers",
      [
        {
          "search": "John",
          "limit": 50,
          "offset": 0
        }
      ]
    ]
  }
}
```

List all (no filter):

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_customers",
      [{}]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "count": 1,
  "customers": [
    {
      "partner_id": 12,
      "customer_name": "John Doe",
      "mobile_number": "01810033495",
      "phone": false,
      "email": "john@example.com",
      "full_address": "House#123, Road#5",
      "street": "House#123, Road#5",
      "street2": false,
      "city": false,
      "zip": false,
      "country": "Bangladesh",
      "division_id": 18,
      "division": "Dhaka",
      "district_id": 128,
      "district": "Dhaka",
      "upazila_id": 1210,
      "upazila": "Gulshan",
      "upozila": "Gulshan"
    }
  ]
}
```

---

## API 5 — Get Customer by Mobile

**Method:** `get_customer_by_mobile`

Returns one customer matched by **mobile** or **phone** (exact match). Only partners with **`customer_rank > 0`** are returned.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "get_customer_by_mobile",
      [
        {
          "mobile_number": "01810033495"
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "partner_id": 12,
  "customer_name": "John Doe",
  "mobile_number": "01810033495",
  "phone": false,
  "email": "john@example.com",
  "full_address": "House#123, Road#5",
  "street": "House#123, Road#5",
  "street2": false,
  "city": false,
  "zip": false,
  "country": "Bangladesh",
  "division_id": 18,
  "division": "Dhaka",
  "district_id": 128,
  "district": "Dhaka",
  "upazila_id": 1210,
  "upazila": "Gulshan",
  "upozila": "Gulshan"
}
```

### Errors

| Message | Cause |
|---------|-------|
| `mobile_number is required.` | Missing mobile in payload |
| `Customer not found.` | No partner with that mobile or phone |

---

## API 6 — List Technicians

**Method:** `list_technicians`

Returns approved ZI Bondhu **technicians** and **plumbers** (`friend_type` + `is_approved`).

### Request parameters

| Field | Required | Description |
|-------|----------|-------------|
| `search` | No | Filter by name or `friend_phone` |
| `q` | No | Alias for `search` |
| `friend_type` | No | `technician` or `plumber` |
| `division` | No | Exact division name |
| `district` | No | Exact district name |
| `upozila` | No | Exact upazila/thana name |
| `limit` | No | Max records to return |
| `offset` | No | Pagination offset (default `0`) |

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_technicians",
      [
        {
          "friend_type": "technician",
          "division": "Dhaka",
          "limit": 100
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "count": 1,
  "technicians": [
    {
      "user_id": 461,
      "name": "Karim Ahmed",
      "mobile_number": "017XXXXXXXX",
      "friend_type": "technician",
      "division": "Dhaka",
      "district": "Dhaka",
      "upozila": "Mohammadpur",
      "is_approved": true
    }
  ]
}
```

---

## API 6b — List Postcodes

**Method:** `list_postcodes`

Returns postcodes from the `postcode` model with linked **thana**, **district**, and **division** data.

Use this instead of calling `postcode.search_read` directly — it runs under the **Call Center Integration** group and uses elevated read access (`sudo`) so portal integration users do not need internal user rights on location models.

### Request parameters

| Field | Required | Description |
|-------|----------|-------------|
| `search` | No | Filter by postcode name (partial match) |
| `q` | No | Alias for `search` |
| `division` | No | Exact division name |
| `district` | No | Exact district name |
| `thana` | No | Exact thana/upazila name |
| `upozila` | No | Alias for `thana` |
| `division_id` | No | Filter by division id |
| `district_id` | No | Filter by district id |
| `thana_id` | No | Filter by thana id |
| `limit` | No | Max records to return |
| `offset` | No | Pagination offset (default `0`) |
| `order` | No | Sort order (default `id desc`) |

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      461,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_postcodes",
      [
        {
          "thana_id": 1350,
          "limit": 50,
          "offset": 0
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "count": 1,
  "postcodes": [
    {
      "postcode_id": 5856,
      "name": "1000",
      "thana_id": 1350,
      "thana": "Dhaka GPO",
      "district_id": 128,
      "district": "Dhaka",
      "division_id": 18,
      "division": "Dhaka"
    }
  ]
}
```

### Errors

| Message | Cause |
|---------|-------|
| `division not found: …` | Unknown division name |
| `district not found: …` | Unknown district name |
| `thana not found: …` | Unknown thana/upazila name |
| `division_id must be an integer id.` | Invalid id filter |
| `district_id must be an integer id.` | Invalid id filter |
| `thana_id must be an integer id.` | Invalid id filter |

---

## API 6c — List Service Categories

**Method:** `list_service_categories`

Returns active **`helpdesk.ticket.category`** records for CRM `service_type` lookup.

Use the returned `category_id` as `service_type` in `create_service_request`.

### Request parameters

| Field | Required | Description |
|-------|----------|-------------|
| `search` | No | Filter by category name (partial match) |
| `q` | No | Alias for `search` |
| `parent_id` | No | Filter child categories of a parent category |
| `limit` | No | Max records to return |
| `offset` | No | Pagination offset (default `0`) |
| `order` | No | Sort order (default `sequence asc, name asc, id asc`) |

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      461,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_service_categories",
      [{}]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "count": 2,
  "categories": [
    {
      "category_id": 3,
      "category_name": "Service",
      "sequence": 10,
      "service_fee_applicable": true,
      "service_fee_product_id": 42
    },
    {
      "category_id": 4,
      "category_name": "Re-Installation",
      "sequence": 15,
      "service_fee_applicable": false,
      "service_fee_product_id": false
    }
  ]
}
```

---

## API 6d — List Products

**Method:** `list_products`

Returns active **sellable ZI Bondhu service products** (`service_ok` and `sale_ok`) for reference when interpreting service order line `product_id` values on `friend.service.order` records.

### Request parameters

| Field | Required | Description |
|-------|----------|-------------|
| `search` | No | Filter by product name or internal reference (`default_code`) |
| `q` | No | Alias for `search` |
| `category_id` | No | Filter by `product.category` id (`categ_id` alias) |
| `limit` | No | Max records to return |
| `offset` | No | Pagination offset (default `0`) |
| `order` | No | Sort order (default `name asc, id asc`) |

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      461,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_products",
      [{}]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "count": 2,
  "products": [
    {
      "product_id": 7,
      "product_tmpl_id": 7,
      "name": "Technician Service Order",
      "default_code": false,
      "list_price": 500.0,
      "currency": "BDT",
      "uom_id": 1,
      "uom": "Units",
      "category_id": 12,
      "category_name": "ZI Bondhu Services",
      "type": "service",
      "service_ok": true
    }
  ]
}
```

Use `product_id` to match products on service order `lines` returned by the service order APIs (API 8–10).

---

## API 7 — Assign Technician to Service Request

**Method:** `assign_service_request_technician`

Sets `helpdesk.ticket.user_id` for a ticket identified by CRM `ticket_number`.

Only **approved** Friend technicians/plumbers can be assigned.

**Stage side effect:** assigning or clearing `user_id` (via this API, Odoo UI, or ZI Bondhu) automatically sets the ticket stage — **Assigned** when a user is set, **Awaiting** when cleared. This API uses `skip_friend_crm_outbound` to avoid echoing the assignment back to the CRM, but the stage change still occurs.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "assign_service_request_technician",
      [
        {
          "ticket_number": "SR-202406040001",
          "technician_id": 461
        }
      ]
    ]
  }
}
```

`user_id` is accepted as an alias for `technician_id`.

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "number": "HT00003",
  "ticket_number": "SR-202406040001",
  "technician_id": 461,
  "technician_name": "Karim Ahmed"
}
```

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number is required.` | Missing ticket reference |
| `technician_id is required.` | Missing technician user id |
| `Service request not found.` | No ticket with that `crm_ticket_number` |
| `Technician not found.` | Invalid/inactive user id |
| `Invalid technician id` | User is not an approved Friend technician/plumber |

---

## API 7a — Remove Technician from Service Request

**Method:** `remove_service_request_technician`

Clears `helpdesk.ticket.user_id` for a ticket identified by CRM `ticket_number`. A **removal note is required** and is posted as an internal log note on the ticket chatter.

**Stage side effect:** clearing `user_id` automatically sets the ticket stage to **Awaiting** (same as assign/unassign elsewhere). This API uses `skip_friend_crm_outbound` to avoid echoing the change back to the CRM.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "remove_service_request_technician",
      [
        {
          "ticket_number": "SR-202406040001",
          "removal_note": "Technician unavailable; re-dispatching."
        }
      ]
    ]
  }
}
```

| Field | Required | Aliases | Description |
|-------|----------|---------|-------------|
| `ticket_number` | Yes | — | CRM service request number (`crm_ticket_number`) |
| `removal_note` | Yes | `note`, `reason`, `message` | Reason for removal (chatter log) |

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "number": "HT00003",
  "ticket_number": "SR-202406040001",
  "previous_technician_id": 461,
  "previous_technician_name": "Karim Ahmed",
  "technician_id": false,
  "technician_name": false,
  "previous_stage": "Assigned",
  "ticket_status": "Awaiting",
  "stage_id": 2,
  "removal_note": "Technician unavailable; re-dispatching."
}
```

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number is required.` | Missing ticket reference |
| `removal_note is required.` | Missing removal reason |
| `Service request not found.` | No ticket with that `crm_ticket_number` |
| `Service request has no assigned technician.` | Ticket already unassigned |

---

## API 7b — Set Service Request to Awaiting

**Method:** `set_service_request_awaiting`

Moves a helpdesk ticket to the **Awaiting** stage (`helpdesk_mgmt.helpdesk_ticket_stage_awaiting`).

Use this when the call center is ready to release a ticket to the mobile app (Firebase push is sent if helpdesk FCM is configured for the Awaiting stage).

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "set_service_request_awaiting",
      [
        {
          "ticket_number": "SR-202406040001"
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "number": "HT00003",
  "ticket_number": "SR-202406040001",
  "previous_stage": "New",
  "ticket_status": "Awaiting",
  "stage_id": 5
}
```

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number is required.` | Missing ticket reference |
| `Service request not found.` | No ticket with that `crm_ticket_number` |
| `Helpdesk Awaiting stage is not configured.` | Awaiting stage record missing in database |

---

## API 7c — Close Service Request (Done)

**Method:** `set_service_request_done`

Moves a helpdesk ticket to the **Done** stage (`helpdesk_mgmt.helpdesk_ticket_stage_done`).

Use this when the call center closes or completes a service request.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "set_service_request_done",
      [
        {
          "ticket_number": "SR-202406040001"
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "number": "HT00003",
  "ticket_number": "SR-202406040001",
  "previous_stage": "In Progress",
  "ticket_status": "Done",
  "stage_id": 6
}
```

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number is required.` | Missing ticket reference |
| `Service request not found.` | No ticket with that `crm_ticket_number` |
| `Helpdesk Done stage is not configured.` | Done stage record missing in database |

---

## API 7d — Cancel Service Request (Cancelled)

**Method:** `set_service_request_cancelled`

Moves a helpdesk ticket to the **Cancelled** stage (`helpdesk_mgmt.helpdesk_ticket_stage_cancelled`).

Use this when the call center cancels a service request. A **cancellation note is required** and is posted as an internal log note on the ticket chatter.

### Request

| Field | Required | Aliases | Description |
|-------|----------|---------|-------------|
| `ticket_number` | Yes | — | Call center ticket reference (`crm_ticket_number`) |
| `cancellation_note` | Yes | `note`, `cancel_note`, `reason` | Reason for cancellation (stored on ticket chatter) |

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "set_service_request_cancelled",
      [
        {
          "ticket_number": "SR-202406040001",
          "cancellation_note": "Customer withdrew the request."
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "number": "HT00003",
  "ticket_number": "SR-202406040001",
  "previous_stage": "Awaiting",
  "ticket_status": "Cancelled",
  "stage_id": 7,
  "cancellation_note": "Customer withdrew the request."
}
```

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number is required.` | Missing ticket reference |
| `cancellation_note is required.` | Missing or empty cancellation reason |
| `Service request not found.` | No ticket with that `crm_ticket_number` |
| `Helpdesk Cancelled stage is not configured.` | Cancelled stage record missing in database |

---

## API 7e — Set Service Request to Review

**Method:** `set_service_request_review`

Moves a helpdesk ticket to the **Review** stage (`zi_bondhu_app.helpdesk_ticket_stage_review`).

Use when the call center sends a ticket back for internal review. An optional **message** is posted as an internal log note on the ticket chatter.

### Request

| Field | Required | Aliases | Description |
|-------|----------|---------|-------------|
| `ticket_number` | Yes | — | Call center ticket reference (`crm_ticket_number`) |
| `message` | No | `note`, `review_message`, `review_note` | Optional review note (chatter log) |

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "set_service_request_review",
      [
        {
          "ticket_number": "SR-202406040001",
          "message": "Please verify parts replaced before closing."
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "number": "HT00003",
  "ticket_number": "SR-202406040001",
  "previous_stage": "In Progress",
  "ticket_status": "Review",
  "stage_id": 8,
  "message": "Please verify parts replaced before closing."
}
```

When no message is sent, `message` is omitted from the response.

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number is required.` | Missing ticket reference |
| `Service request not found.` | No ticket with that `crm_ticket_number` |
| `Helpdesk Review stage is not configured.` | Review stage record missing in database |

---

## API 8 — Get Service Order

**Method:** `get_service_order`

Returns one **`friend.service.order`** (SOR) record linked to helpdesk service requests. **No payment / accounting fields** are included.

### Lookup

Provide one of:

| Field | Aliases | Description |
|-------|---------|-------------|
| `service_order_id` | `order_id` | Odoo service order id |
| `service_order_number` | `charge_number`, `name` | SOR reference (e.g. `SOR/2026/00001`) |

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "get_service_order",
      [
        {
          "service_order_id": 15
        }
      ]
    ]
  }
}
```

Alternative lookup by SOR number:

```json
{
  "service_order_number": "SOR/2026/00001"
}
```

### Response

Each SOR is serialized by `_serialize_service_order` in `friend_crm_integration.py`:

```json
{
  "success": true,
  "service_order_id": 15,
  "service_order_number": "SOR/2026/00001",
  "payer_type": "customer",
  "state": "draft",
  "date": "2024-06-04 14:30:00",
  "amount_untaxed": 200.0,
  "amount_tax": 0.0,
  "amount_total": 200.0,
  "partner_id": 12,
  "customer_name": "John Doe",
  "mobile_number": "01810033495",
  "technician_id": 461,
  "technician_name": "Karim Ahmed",
  "ticket_id": 3,
  "ticket_number": "SR-202406040001",
  "ticket_numbers": ["SR-202406040001"],
  "lines": [
    {
      "line_id": 28,
      "product_id": 5,
      "product_name": "Repair Service",
      "quantity": 2.0,
      "price_unit": 100.0,
      "price_subtotal": 200.0,
      "price_tax": 0.0,
      "price_total": 200.0,
      "tax_ids": [],
      "line_type": "paid_spare_part",
      "is_service_fee": false
    }
  ]
}
```

| Field | Description |
|-------|-------------|
| `payer_type` | `customer` or `company` |
| `state` | `draft`, `confirmed`, `pending_verification`, `paid_to_portal`, `paid_to_technician` |
| `date` | SOR `create_date` (formatted) |
| `ticket_number` | CRM ticket number on the linked ticket (`crm_ticket_number`), if set |
| `ticket_numbers` | All linked tickets that have `crm_ticket_number` |
| `lines` | Product lines from `_serialize_service_order_line` |

### Errors

| Message | Cause |
|---------|-------|
| `service_order_id or service_order_number is required.` | No lookup field provided |
| `service_order_id must be an integer.` | Invalid id |
| `Service Order not found.` | No matching SOR |

---

## API 9 — List Service Orders by Ticket

**Method:** `list_service_orders_by_ticket`

Returns all **`friend.service.order`** records linked to a CRM service request (via `ticket_id` on the SOR).

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_service_orders_by_ticket",
      [
        {
          "ticket_number": "SR-202406040001"
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "ticket_id": 3,
  "ticket_number": "SR-202406040001",
  "count": 1,
  "service_orders": [
    {
      "service_order_id": 15,
      "service_order_number": "SOR/2026/00001",
      "payer_type": "customer",
      "state": "draft",
      "date": "2024-06-04 14:30:00",
      "amount_untaxed": 200.0,
      "amount_tax": 0.0,
      "amount_total": 200.0,
      "partner_id": 12,
      "customer_name": "John Doe",
      "mobile_number": "01810033495",
      "technician_id": 461,
      "technician_name": "Karim Ahmed",
      "ticket_id": 3,
      "ticket_number": "SR-202406040001",
      "ticket_numbers": ["SR-202406040001"],
      "lines": []
    }
  ]
}
```

### Errors

| Message | Cause |
|---------|-------|
| `ticket_number is required.` | Missing ticket reference |
| `Service request not found.` | No ticket with that `crm_ticket_number` |

---

## API 10 — List Service Orders (Date Range)

**Method:** `list_service_orders`

Returns **`friend.service.order`** records filtered by **`create_date`** within a date range. Optionally filter by CRM `ticket_number`.

### Request parameters

| Field | Required | Aliases | Description |
|-------|----------|---------|-------------|
| `date_from` | **Yes** | `created_from` | Range start |
| `date_to` | **Yes** | `created_to` | Range end |
| `ticket_number` | No | — | Limit to SORs linked to this CRM ticket |
| `limit` | No | — | Max records |
| `offset` | No | — | Pagination offset (default `0`) |

**Date-only values** (e.g. `"2024-06-30"`) for `date_to` are treated as end-of-day (`23:59:59`).

Records are ordered by `create_date desc, id desc`.

### Request

```json
{
  "jsonrpc": "2.0",
  "method": "call",
  "params": {
    "service": "object",
    "method": "execute_kw",
    "args": [
      "HRMS",
      418,
      "YOUR_PASSWORD",
      "friend.crm.integration",
      "list_service_orders",
      [
        {
          "date_from": "2024-06-01",
          "date_to": "2024-06-30",
          "limit": 100
        }
      ]
    ]
  }
}
```

### Response

```json
{
  "success": true,
  "count": 1,
  "date_from": "2024-06-01 00:00:00",
  "date_to": "2024-06-30 23:59:59",
  "service_orders": []
}
```

Each item in `service_orders` uses the same shape as **API 8** (without top-level `success`).

---

## Reference Data

Coordinate these ids with your Odoo administrator before go-live.

### Helpdesk stages (`ticket_status` on create)

Query available stages (as admin):

```json
{
  "service": "object",
  "method": "execute_kw",
  "args": [
    "HRMS",
    ADMIN_UID,
    "ADMIN_PASSWORD",
    "helpdesk.ticket.stage",
    "search_read",
    [[]],
    {"fields": ["id", "name"]}
  ]
}
```

### Helpdesk categories (`service_type` on create)

```json
{
  "service": "object",
  "method": "execute_kw",
  "args": [
    "HRMS",
    ADMIN_UID,
    "ADMIN_PASSWORD",
    "helpdesk.ticket.category",
    "search_read",
    [[]],
    {"fields": ["id", "name"]}
  ]
}
```

---

## Odoo Field Mapping Reference

### Customer & partner

| Call center | Odoo | Notes |
|-------------|------|-------|
| `mobile_number` | `res.partner.mobile` | Lookup key |
| `customer_name` | `res.partner.name` | Set on create only |
| `full_address` | `res.partner.street` | Updated on each sync |
| `division_id` / `district_id` / `upazila_id` | Ticket + **new** `res.partner` | Same resolved location on create |

### Ticket core

| Call center | Odoo | Notes |
|-------------|------|-------|
| `ticket_number` | `crm_ticket_number` | Duplicate key per API user |
| `problem_details` | `name` + `description` | HTML description includes remarks |
| `customer_remarks` | `description` | Parsed back out on read |
| `ticket_status` | `stage_id` | Inbound: id / Outbound: name |
| `service_type` | `category_id` | Inbound: id / Outbound: name |
| `priority_level` | `priority` | `low`→0, `medium`→1, `high`→2, `very high`→3 |
| `created_at` | `crm_ticket_created_at` | Outbound falls back to `create_date` |
| `id` | `crm_ext_id` | Call center record id |
| `status_from_crm` | `crm_status` | |
| `service_status` | `crm_service_status` | |

### Location

| Call center | Odoo (matched) | Odoo (fallback text) |
|-------------|----------------|----------------------|
| `division_id` | `division_id` | — |
| `division` | `division_id` | `crm_division_name` |
| `district_id` | `district_id` | — |
| `district` | `district_id` | `crm_district_name` |
| `upazila_id` / `upozila_id` | `upazila_id` | — |
| `upozila` | `upazila_id` | `crm_upazila_name` |

Use **`list_postcodes`** (API 6b) or your own master-data sync to obtain ids. When an id field is sent, Odoo validates the record exists and that division → district → upazila hierarchy is consistent. Invalid ids return an error instead of storing fallback text. Name matching remains supported for backward compatibility when ids are omitted.

### Product (free text — `zi_bondhu_app`)

| Call center | Odoo |
|-------------|------|
| `product_type` | `product_type` |
| `model_name` | `model_name` |
| `product_serial_number` | `product_serial_number` |

### Other ticket fields (`zi_bondhu_app`)

| Call center | Odoo |
|-------------|------|
| `contact_person_number` | `contact_person_number` |
| `customer_type` | `customer_type` |
| `default_service_lead_time` | `default_service_lead_time` |

### Helpdesk stages (`zi_bondhu_app`)

| Odoo stage | XML id | External CRM `status` |
|------------|--------|------------------------|
| Awaiting | `helpdesk_mgmt.helpdesk_ticket_stage_awaiting` | `pending` |
| Assigned | `zi_bondhu_app.helpdesk_ticket_stage_assigned` | `assigned` |
| In Progress | `helpdesk_mgmt.helpdesk_ticket_stage_in_progress` | `in_progress` |
| Review | `zi_bondhu_app.helpdesk_ticket_stage_review` | `review` |
| Done | `helpdesk_mgmt.helpdesk_ticket_stage_done` | `completed` |
| Cancelled | `helpdesk_mgmt.helpdesk_ticket_stage_cancelled` | `cancelled` |

Unmapped stages do not trigger an outbound `update-status` push.

**Automatic stage changes on assignee change** (Odoo UI, ZI Bondhu, or CRM):

| `user_id` change | Resulting stage |
|------------------|-----------------|
| User assigned | Assigned |
| User cleared | Awaiting |

ZI Bondhu **serial number** submission moves the ticket to **In Progress**. **Close ticket** moves it to **Done**.

---

## Security Summary

| Item | Value |
|------|-------|
| Security group | Call Center Integration |
| XML id | `zi_bondhu_crm_integration.group_friend_crm_integration` |
| User type | Portal user |
| Ticket access | Read all helpdesk tickets |
| Create/update | Via API methods; duplicate update scoped to same `create_uid` + `crm_ticket_number` |
| Customer access | Read customers via `list_customers` / `get_customer_by_mobile` |
| Technician access | Read approved Friend users via `list_technicians` |
| Postcode access | Read postcodes via `list_postcodes` |
| Service category access | Read categories via `list_service_categories` |
| Service order access | Read all `friend.service.order` records and lines via service order APIs |

---

## Outbound Integrations (Odoo → External CRM)

Odoo pushes updates to the external CRM (Green Dot / iHelpBD) over HTTPS when outbound sync is enabled. Configuration lives in **Helpdesk → Configuration → Settings → External CRM outbound** (`zi_bondhu_app`).

### Configuration

| UI setting | System parameter | Description |
|------------|------------------|-------------|
| Push updates to external CRM | `friend_app.external_crm_outbound_enabled` | Master switch (`True` / `False`) |
| Base URL | `friend_app.external_crm_base_url` | e.g. `https://greendot.ihelpbd.com` |
| Authorization | `friend_app.external_crm_authorization` | Sent as `Authorization` HTTP header |
| Send immediately (skip queue) | `friend_app.external_crm_sync_send` | If `True`, POST synchronously; else `queue_job` |

### Eligibility

Outbound calls are made only when:

1. Outbound is **enabled** and **base URL** is set
2. The ticket has **`crm_ticket_number`**
3. The write is **not** flagged with context `skip_friend_crm_outbound=True` (used for inbound CRM writes to prevent loops)

Results and errors are logged on the ticket and **`friend.service.order`** record **chatter** (for invoice pushes).

### Endpoints

All requests:

```
POST {base_url}/api/v1/service-request/{endpoint}
Content-Type: application/json
Authorization: {friend_app.external_crm_authorization}
```

---

#### 1 — `update-status`

**Trigger:** `helpdesk.ticket.stage_id` changes.

**Body:**

```json
{
  "ticket_number": "SR2026060006",
  "status": "assigned"
}
```

**Status values:** `pending`, `assigned`, `in_progress`, `completed`, `cancelled` (mapped from Odoo stages — see table above). Unmapped stages are skipped.

---

#### 2 — `update-technician`

**Trigger:** `helpdesk.ticket.user_id` changes.

**Body (assigned):**

```json
{
  "ticket_number": "SR2026060001",
  "technician_id": "461"
}
```

**Body (unassigned):**

```json
{
  "ticket_number": "SR2026060001",
  "technician_id": null
}
```

`technician_id` is the Odoo `res.users` id as a string, or `null` when the assignee is removed.

---

#### 3 — `update-barcode`

**Trigger:** `helpdesk.ticket.product_serial_number` changes (non-empty).

**Body:**

```json
{
  "ticket_number": "SR2026060001",
  "product_barcode_info": "{\"barcode\":\"8901234567890\",\"product_code\":\"AC-2024-001\",\"batch_no\":\"\",\"manufacture_date\":\"\",\"expiry_date\":\"\"}"
}
```

`product_barcode_info` is a **JSON string** (not a nested object):

| Key | Odoo source |
|-----|-------------|
| `barcode` | `product_serial_number` |
| `product_code` | `model_name`, or `product_type` if model is empty |
| `batch_no` | Empty (not stored in Odoo) |
| `manufacture_date` | Empty |
| `expiry_date` | Empty |

---

#### 4 — `update-invoice`

**Trigger:** `friend.service.order` **create** or **write** when any of these fields change: `state`, `line_ids`, `partner_id`, `technician_id`, `ticket_id`, `amount_total`.

Only SORs linked to tickets with **`crm_ticket_number`** are pushed. One POST per linked ticket.

Configuration uses **`friend_app.external_crm_*`** system parameters only (see table above). Legacy `friend_crm.sale_order_push_*` keys are not used.

**Body:**

```json
{
  "ticket_number": "SR2026060001",
  "details": "{\"invoice_number\":\"SOR/2026/00001\",\"invoice_total\":180.0,\"invoice_items\":[\"AC Repair\",\"Technician Service Order\"]}"
}
```

`details` is a **JSON string**:

| Key | Odoo source |
|-----|-------------|
| `invoice_number` | `friend.service.order.name` (e.g. `SOR/2026/00001`) |
| `invoice_total` | `friend.service.order.amount_total` |
| `invoice_items` | Product display names from SOR lines (`line_ids` with a product) |
| `payer_type` | `customer` or `company`. One ticket can push two invoices; store them by `invoice_number` and `payer_type`, not by ticket number alone. |

Pushes on **draft** SORs as well as confirmed/paid states. Payment / accounting invoice fields are not sent.

---

### Outbound trigger summary

| Odoo event | Endpoint | Notes |
|------------|----------|-------|
| Stage change | `update-status` | Skipped if stage unmapped |
| Assignee change | `update-technician` | Also fires when stage auto-changes on assign |
| Serial number saved | `update-barcode` | ZI Bondhu RPC or any write to `product_serial_number` |
| Service order create/update | `update-invoice` | Requires linked ticket with `crm_ticket_number` |

Assigning a technician from the call center triggers **stage → Assigned** but **does not** echo `update-technician` / `update-status` back (inbound uses `skip_friend_crm_outbound`).

---

## Multi-actor interactions and chain reactions

Three actor types share the same `helpdesk.ticket` records:

| Actor | Access | Create | Update | Delete |
|-------|--------|--------|--------|--------|
| **ZI Bondhu** (portal technicians) | Assigned + unassigned tickets (record rule) | No | Yes (assigned tickets via API; `assign_to_me`) | No |
| **External CRM** (portal integration users) | All tickets (record rule) | Via `create_service_request` | Via API methods | No |
| **Odoo internal users** | Standard helpdesk ACL | Yes | Yes | Per helpdesk groups |

Automations that can fire on ticket / service order changes:

| Automation | Module | Trigger |
|------------|--------|---------|
| Stage → Assigned / Awaiting on `user_id` change | `zi_bondhu_app` | Any actor writes `user_id` |
| FCM push on notify stages | `bquick_helpdesk_fcm` | `stage_id` moves to configured stages (default: Awaiting) |
| Outbound `update-status` | `zi_bondhu_crm_integration` | `stage_id` in write `vals` and stage value changed |
| Outbound `update-technician` | `zi_bondhu_crm_integration` | `user_id` in write `vals` and value changed |
| Outbound `update-barcode` | `zi_bondhu_crm_integration` | `product_serial_number` in `vals` and changed |
| Outbound `update-invoice` | `zi_bondhu_crm_integration` | `friend.service.order` create/write (linked CRM ticket) |

### Loop prevention (inbound CRM → Odoo → CRM)

**Safe — no ping-pong loop today.** All inbound CRM writes use `skip_friend_crm_outbound=True`:

- `create_service_request` (create + update)
- `assign_service_request_technician`
- `set_service_request_awaiting`
- `set_service_request_done`
- `set_service_request_cancelled`
- `set_service_request_review`

Odoo will not POST back to Green Dot for those operations.

### Intentional chain reactions (not loops, but multiple side effects)

| Actor action | Odoo side effects | Outbound to CRM (if enabled + `crm_ticket_number`) |
|--------------|-------------------|---------------------------------------------|
| Friend submits serial | Stage → In Progress | `update-barcode` + `update-status` (`in_progress`) |
| Friend closes ticket | Stage → Done | `update-status` (`completed`) |
| Internal / Friend assigns user | Stage → Assigned (auto) | `update-technician` only* |
| Internal / Friend clears assignee | Stage → Awaiting (auto) | `update-technician` (`null`) only* |
| Internal changes stage manually | Stage updated | `update-status` |
| Friend creates / edits SOR | Lines or totals change | `update-invoice` on create/write |

\* **Known gap:** when `user_id` alone is written, `zi_bondhu_app` injects `stage_id` inside the write stack **after** outbound hooks read `vals`. So auto stage changes from assign/unassign do **not** currently trigger `update-status`. CRM learns the assignment via `update-technician` but may not receive `assigned` / `pending` status unless stage is written explicitly or changed by ZI Bondhu / internal UI on the stage field.

### Conflict risks (state can surprise actors)

| Risk | What happens | Mitigation |
|------|----------------|------------|
| **CRM update overwrites field progress** | `create_service_request` update can reset `ticket_status`, `product_serial_number`, etc. while ZI Bondhu moved the ticket forward — **no outbound** (skip context) | CRM should avoid pushing stale `ticket_status` on sync; or Odoo could ignore inbound stage when ticket is past Awaiting |
| **Duplicate `ticket_number` across CRM users** | Updates are scoped to `create_uid` + `crm_ticket_number`. Two CRM portal users with the same `ticket_number` create **two Odoo tickets** | One CRM service account per environment, or shared integration user |
| **Assign from CRM vs Friend `assign_to_me`** | Both set `user_id`; stage becomes Assigned; CRM assign skips outbound | Expected; mobile assign **does** push `update-technician` |
| **Concurrent edits** | Last write wins on shared fields (`user_id`, `stage_id`, serial) | Operational coordination; Odoo has no field-level merge |
| **FCM on Awaiting** | CRM `set_service_request_awaiting` or unassign → Awaiting may notify all matching technicians | Intended for dispatch; can notify even when CRM skipped outbound |
| **Invoice push on every SOR line edit** | Friend editing a draft SOR triggers repeated `update-invoice` | Expected; CRM should tolerate duplicate invoice syncs |

### Simulation tests

See `zi_bondhu_crm_integration/tests/test_multi_actor_chain_reactions.py` for automated scenarios covering loop prevention, outbound fan-out, stage regression, and duplicate CRM tickets.

---

## Quick Test Checklist

### Inbound (Call center → Odoo)

- [ ] Portal user has **Call Center Integration** group
- [ ] `create_service_request` creates ticket and returns `ticket_id` + `number`
- [ ] Second call with same `ticket_number` returns `"action": "updated"`
- [ ] Inbound `id` is stored as `crm_ext_id` (optional for outbound)
- [ ] `get_service_request` returns full payload by `ticket_number`
- [ ] `list_service_requests` returns tickets for the correct date range
- [ ] `list_customers` returns customers with `customer_rank > 0`; `search` filters by name/mobile
- [ ] `get_customer_by_mobile` returns customer or `Customer not found.`
- [ ] `list_technicians` returns approved technicians only
- [ ] `list_postcodes` returns postcodes with thana/district/division
- [ ] `list_service_categories` returns category_id and category_name
- [ ] `list_products` returns service_ok sale products with price and uom
- [ ] `assign_service_request_technician` sets ticket assignee and stage **Assigned**
- [ ] `remove_service_request_technician` clears assignee, posts chatter note, stage **Awaiting**
- [ ] `set_service_request_awaiting` moves ticket to Awaiting stage
- [ ] `set_service_request_done` moves ticket to Done stage
- [ ] `set_service_request_cancelled` moves ticket to Cancelled stage and posts chatter note
- [ ] `set_service_request_review` moves ticket to Review stage and posts optional chatter note
- [ ] `get_service_order` returns SOR by id or number
- [ ] `list_service_orders_by_ticket` returns SORs for CRM ticket
- [ ] `list_service_orders` returns SORs in date range
- [ ] Invalid category id on create does not fail (category skipped)
- [ ] Location names match master data or store as text fallback

### Outbound (Odoo → External CRM)

- [ ] **External CRM outbound** enabled in Helpdesk settings
- [ ] Base URL and Authorization configured (`greendot.ihelpbd.com` in production)
- [ ] Ticket has `crm_ticket_number`
- [ ] Stage change posts `update-status` with mapped status
- [ ] Assign / unassign posts `update-technician` (`technician_id` or `null`)
- [ ] Serial number update posts `update-barcode`
- [ ] Service order linked to CRM ticket posts `update-invoice` on create/write
- [ ] Chatter shows success or user-friendly error on ticket / service order
- [ ] Inbound CRM assign does **not** loop outbound (skip context)
- [ ] Queue jobs process when sync send is disabled (`queue_job` channel `root`)
