# SSL SMS Gateway

Odoo 18 module integrating **SSL Wireless Push SMS Connectivity API v3.0.0** with the native `sms` stack (`SmsApiBase` / `sms.sms` queue).

## Configuration

1. Install the module.
2. Go to **Phone / SMS → SSL SMS Gateway**.
3. Create a record with:
   - **Base URL**: e.g. `https://smsplus.sslwireless.com` (no trailing slash)
   - **API Path**: default `/api/v3/send-sms` (change if SSL gave another path)
   - **API Token**: token provided by SSL Wireless
   - **Sender ID (SID)**: brand/masking name from SSL (max 20 chars)
4. Use **Test Connection** to send a test SMS.

When an active configuration exists, all Odoo SMS (composer, queue, notifications) are routed through SSL instead of Odoo IAP.

## Usage from code

Replaces Odoo 13 `env['sms.api'].custom_send_ssl_sms_api(mobile, msg)`:

```python
self.env['ssl.sms.config'].send_ssl_sms(mobile, msg_text)
```

- **mobile**: recipient number (string or single-element list); normalized to Bangladesh format `880XXXXXXXXXX`.
- **msg_text**: SMS body (max 1000 chars; Unicode supported).

On success the method returns `'success:' + reference_id`. On failure it raises `UserError`.

## API reference

- Single SMS: `POST {base_url}{api_path}` with JSON: `api_token`, `sid`, `msisdn`, `sms`, `csms_id`.
- Config supplies `api_token`, `sid`, `base_url`, `api_path`; caller supplies mobile and message; `csms_id` is generated per request.
