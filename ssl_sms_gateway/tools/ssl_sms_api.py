# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json
import logging
import re
import uuid
from datetime import datetime

import requests

from odoo import _
from odoo.addons.sms.tools.sms_api import SmsApiBase
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class SslWirelessSmsApi(SmsApiBase):
    """SSL Wireless Push SMS API v3 provider for Odoo 18 sms module."""

    PROVIDER_TO_SMS_FAILURE_TYPE = SmsApiBase.PROVIDER_TO_SMS_FAILURE_TYPE | {
        "wrong_number_format": "sms_number_format",
    }

    def _normalize_msisdn(self, number):
        """Normalize mobile to Bangladesh format 880XXXXXXXXXX (13 digits)."""
        if not number:
            return None
        digits = re.sub(r"\D", "", str(number))
        if len(digits) == 11 and digits[0] in ("0", "1"):
            return "88" + digits
        if len(digits) >= 11:
            return "88" + digits[-11:]
        return None

    def _generate_csms_id(self):
        part = datetime.utcnow().strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:4]
        return part[:20]

    def _get_config(self):
        return self.env["ssl.sms.config"].sudo().get_config()

    def _send_single(self, msisdn, message):
        """Send one SMS. Returns SSL reference_id or raises UserError."""
        config = self._get_config()
        path = (config.api_path or "/api/v3/send-sms").strip() or "/api/v3/send-sms"
        if not path.startswith("/"):
            path = "/" + path
        url = (config.base_url or "").rstrip("/") + path
        payload = {
            "api_token": config.api_token,
            "sid": (config.sid or "")[:20],
            "msisdn": msisdn,
            "sms": (message or "")[:1000],
            "csms_id": self._generate_csms_id(),
        }

        try:
            response = requests.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=30,
            )
        except requests.RequestException as exc:
            _logger.exception("SSL SMS Gateway request failed: %s", exc)
            raise UserError(
                _("Failed to connect to SSL SMS Gateway: %s") % str(exc)
            ) from exc

        text = (response.text or "").strip()

        if response.status_code == 404:
            raise UserError(
                _(
                    "SSL SMS Gateway returned 404 Not Found. The endpoint path may be "
                    "wrong. Current URL: %(url)s. Try changing API Path in config "
                    "(e.g. to /v3/send-sms). Response: %(body)s"
                )
                % {"url": url, "body": text[:150] if text else _("(empty)")}
            )

        if not text:
            raise UserError(
                _(
                    "SSL SMS Gateway returned an empty response. Check the Base URL "
                    "(e.g. https://api.sslwireless.com)."
                )
            )

        if text.lower().startswith("<"):
            _logger.warning(
                "SSL SMS Gateway returned HTML (status=%s): %s",
                response.status_code,
                text[:500],
            )
            raise UserError(
                _(
                    "SSL SMS Gateway returned a web page instead of JSON. Check that "
                    "Base URL is the API domain, not a login or portal page. "
                    "Response starts with: %s"
                )
                % text[:80]
            )

        try:
            data = json.loads(text)
        except ValueError as exc:
            _logger.exception("SSL SMS Gateway invalid response: %s", response.text)
            snippet = text[:200].replace("\n", " ")
            raise UserError(
                _(
                    "Invalid response from SSL SMS Gateway: %(error)s. "
                    "Server replied: %(snippet)s"
                )
                % {"error": str(exc), "snippet": snippet or _("(empty)")}
            ) from exc

        status = data.get("status", "")
        status_code = data.get("status_code", 0)
        error_message = data.get("error_message", "") or _("Unknown error")
        smsinfo = data.get("smsinfo") or []

        if status != "SUCCESS" or status_code != 200:
            raise UserError(
                _("SSL SMS Gateway error (code %s): %s")
                % (status_code, error_message)
            )

        if smsinfo and smsinfo[0].get("sms_status") != "SUCCESS":
            msg = smsinfo[0].get("status_message") or error_message
            raise UserError(_("SMS delivery failed: %s") % msg)

        return smsinfo[0].get("reference_id", "") if smsinfo else ""

    def send_ssl_sms(self, numbers, message):
        """
        Programmatic single-SMS send.

        :return: 'success:' + reference_id on success.
        """
        mobile = numbers[0] if isinstance(numbers, (list, tuple)) else numbers
        msisdn = self._normalize_msisdn(mobile)
        if not msisdn:
            raise UserError(_("Invalid or missing mobile number: %s") % mobile)
        ref = self._send_single(msisdn, message)
        return "success:" + ref

    def _send_sms_batch(self, messages, delivery_reports_url=False):
        """Send SMS batch for Odoo 18 sms.sms queue."""
        results = []
        for message_group in messages:
            content = message_group["content"]
            for number_info in message_group["numbers"]:
                sms_uuid = number_info["uuid"]
                number = number_info["number"]
                msisdn = self._normalize_msisdn(number)
                if not msisdn:
                    results.append(
                        {"uuid": sms_uuid, "state": "wrong_number_format"}
                    )
                    continue
                try:
                    self._send_single(msisdn, content)
                    results.append({"uuid": sms_uuid, "state": "success"})
                except UserError as exc:
                    _logger.warning(
                        "SSL SMS failed for %s: %s", number, exc.args[0]
                    )
                    results.append(
                        {
                            "uuid": sms_uuid,
                            "state": "server_error",
                            "failure_reason": exc.args[0],
                        }
                    )
                except Exception as exc:
                    _logger.exception("SSL SMS unexpected error for %s", number)
                    results.append(
                        {
                            "uuid": sms_uuid,
                            "state": "server_error",
                            "failure_reason": str(exc),
                        }
                    )
        return results
