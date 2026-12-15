# Bquick Helpdesk FCM Push

Push when a helpdesk ticket moves into **configured stages**.

- **`helpdesk.fcm.service`** — prepares title/body/data and recipient users
- **`bquick.firebase.service`** — delivers FCM (`send_notification`)

## Dependencies (required)

| Module | Path | Role |
|--------|------|------|
| `helpdesk_mgmt` | `custom/18.0/helpdesk` | OCA helpdesk |
| `bquick_firebase` | `custom/18.0/abm-hrms` | FCM API + credentials |

**Not required:** `custom_all_api`, `queue_job`, Enterprise helpdesk, HR/payroll modules.

`queue_job` is optional: if installed and sync mode is off, sends are queued; otherwise sends run immediately.

### Jobs stuck in **Pending**

The OCA jobrunner must be loaded at server startup:

```ini
# odoo.conf (e.g. /odoo/confs/abm-hrms.conf)
server_wide_modules = web,queue_job
```

Restart Odoo after changing that. In the log you should see:
`queue_job.jobrunner.runner: queue job runner ready for db …`

**If you do not use the runner:** enable **Send immediately (skip queue)** under Helpdesk settings, or run **Run pending helpdesk FCM jobs** for jobs already in Pending.

## Configuration

1. **Settings → Firebase** — enable, project ID, credentials (file or encrypted)
2. **Settings → Helpdesk → Mobile push** — enable notifications and pick **Stages to notify** (default: Awaiting)
3. **Users → Preferences → Firebase push** — `firebase_device_token` per agent

Push is sent when a ticket **enters** a selected stage (not when leaving or moving between two selected stages without a real stage change).

**Data-only (default for ZI Bondhu):** enable **Data-only FCM payload** under Helpdesk settings so Flutter receives `ticket_id` and other fields when the app is terminated. The mobile app must show a local notification from `data.title` / `data.body`.

## Install order

```
helpdesk_mgmt → bquick_firebase → bquick_helpdesk_fcm
```

## Upgrade (fix stale settings view)

If startup fails with `Field "bquick_firebase_service_account_json" does not exist` on
`res.config.settings`, the database still has an old Helpdesk settings view from before
Firebase was split into `bquick_firebase`. Upgrade **both** modules:

```bash
./odoo-18/odoo-bin -c /odoo/confs/abm-hrms.conf -d YOUR_DB \
  -u bquick_firebase,bquick_helpdesk_fcm --stop-after-init
```

Then restart Odoo normally.
