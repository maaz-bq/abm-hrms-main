# ZI Bondhu Service Order (`zi_bondhu_service_order`)

Operational **service orders** for field billing. Field billing for the Friend app and CRM (no sale.order).

## Model

- `friend.service.order` — up to **two per ticket** (`unique(ticket_id, payer_type)`): customer bill, and a company fee order when the category service fee is paid by the company
- `friend.service.order.line` — product lines

### States

`draft` → `confirmed` → `pending_verification` → `paid_to_portal` → `paid_to_technician`

Zero-total path: `confirmed` → `paid_to_technician`

## Friend JSON-RPC (`common`) — session auth (18.0.1.1.0+)

After `login_friend`, send the **`session_id` cookie**. Do **not** pass `db` / `uid` / `password` in `args`.

| Method | Args |
| --- | --- |
| `list_friend_service_order_lines` | service_order_id, [lang \| `{lang}`] (default `bn_IN`) |
| `get_friend_service_order` | service_order_id, [lang \| `{lang}`] (default `bn_IN`) |
| `get_or_create_friend_service_order` | ticket_id, [lang \| `{lang}`] (default `bn_IN`) — customer bill |
| `get_friend_company_service_order` | ticket_ids — Done tickets, read-only company fee |
| `add_friend_service_order_line` | service_order_id, product_id, [qty, price_unit] |
| `remove_friend_service_order_line` | service_order_id, line_id |
| `confirm_friend_ticket_billing` | ticket_id |
| `mark_friend_service_order_paid_via_portal` | service_order_id, reference, [payment_date] |
| `mark_friend_service_order_paid_to_technician` | service_order_id |
| `download_friend_service_order_invoice_pdf` | service_order_id → signed `pdf_url` |

## Invoice PDF

- Backend form: **Print** (ZI Bondhu Invoice report).
- Friend app: `download_friend_service_order_invoice_pdf` returns a short-lived signed URL (`pdf_url`). `GET` that URL for PDF bytes (same pattern as profile images).

Layout matches the ZI Bondhu invoice sample (logo, ticket/customer/lines, total, helpline image).

Form lines mirror sale order lines: product, qty, unit price, **Taxes**, amount, with untaxed / tax / total footer (`account.tax` computation).

## Feature defaults

- **One customer and, when the category says so, one company** service order per ticket
- Portal reference **unique globally**
- `get_or_create` / `confirm` responses use `service_order`

See `/odoo/docs/zi-bondhu/09-service-order-records.md`.
