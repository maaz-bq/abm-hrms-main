# Warranty Service (HRMS)

Hosts **zi.warranty.record** — one row per product serial. Applies delivery and return events from ERP S2S pushes.

- **origin_erp** and **warranty_provider** come from the event payload (policy), not the S2S caller alone.
- **delivering_erp** is the ERP that validated the latest delivery/return.
- On serial redelivery (`is_serial_redelivery` / `hrms_merge_rules.preserve_on_update`), origin and warranty provider are not overwritten.

Install **warranty_sync_receive** for the HTTP endpoint. Bondhu activation is a future extension on these records.
