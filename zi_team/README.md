# ZI Team (Odoo 18)

HRMS-side identity for the unified Team app: ERP mapping on session login and `/api/v4/erp/backends`.

`/web/session/authenticate` (and `/web/session/get_session_info`) return `ael_user_id` /
`wbl_user_id` / `gdl_user_id`, `allow_sales`, `track_location`, and `erp_backends` via
`ir.http.session_info` — **no** `custom_all_api` required. `/api/v4/erp/backends` remains
for token-based refresh when employee `access_token` is used (same flags on that response).

Team ERP calls use a **long-lived access token** configured on each AEL/WBL/GDL
(`zi_team_bridge`), plus `user_id` from that list. HRMS does **not** mint
short-lived ERP JWTs anymore (`/api/v4/erp/token` returns 410).

Leave / attendance may still use other HRMS APIs depending on the installed modules.

API + Insomnia: `/odoo/docs/abm-hrms/04-team-v4-odoo-api.md` · collection `/odoo/docs/abm-hrms/insomnia/Team-v4.yaml`
