# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json
import logging

import requests
from markupsafe import Markup

from odoo import api, models
from odoo.tools import html_escape
from odoo.tools.translate import _

from odoo.addons.zi_bondhu_app.friend_constants import (
    EXTERNAL_CRM_PATH_UPDATE_BARCODE,
    EXTERNAL_CRM_PATH_UPDATE_INVOICE,
    EXTERNAL_CRM_PATH_UPDATE_STATUS,
    EXTERNAL_CRM_PATH_UPDATE_TECHNICIAN,
    EXTERNAL_CRM_STAGE_STATUS_XMLIDS,
    ICP_EXTERNAL_CRM_AUTHORIZATION,
    ICP_EXTERNAL_CRM_BASE_URL,
    ICP_EXTERNAL_CRM_OUTBOUND_ENABLED,
    ICP_EXTERNAL_CRM_SYNC_SEND,
)

_logger = logging.getLogger(__name__)

class FriendCrmIntegrationOutbound(models.AbstractModel):
    _inherit = "friend.crm.integration"

    @api.model
    def _external_crm_config_param(self, key):
        return self.env["ir.config_parameter"].sudo().get_param(key) or ""

    @api.model
    def _external_crm_outbound_enabled(self):
        return self._external_crm_config_param(ICP_EXTERNAL_CRM_OUTBOUND_ENABLED) == "True"

    @api.model
    def _external_crm_use_sync_send(self):
        return self._external_crm_config_param(ICP_EXTERNAL_CRM_SYNC_SEND) == "True"

    @api.model
    def _external_crm_outbound_config(self):
        base_url = (
            self._external_crm_config_param(ICP_EXTERNAL_CRM_BASE_URL).strip().rstrip("/")
        )
        authorization = self._external_crm_config_param(
            ICP_EXTERNAL_CRM_AUTHORIZATION
        ).strip()
        return {
            "enabled": self._external_crm_outbound_enabled(),
            "base_url": base_url,
            "authorization": authorization,
        }

    @api.model
    def _external_crm_parse_response_body(self, response_text):
        if not response_text:
            return {}
        try:
            payload = json.loads(response_text)
        except (TypeError, ValueError):
            return {"raw": response_text}
        return payload if isinstance(payload, dict) else {"raw": response_text}

    @api.model
    def _external_crm_format_user_error(self, error_text):
        if not error_text:
            return False
        text = str(error_text)
        if "CERTIFICATE_VERIFY_FAILED" in text or "SSLError" in text:
            return _(
                "Could not reach external CRM (SSL certificate verification failed)."
            )
        if "HTTPSConnectionPool" in text or "ConnectionError" in text:
            return _("Could not reach external CRM (connection failed).")
        if "Timeout" in text or "timed out" in text.lower():
            return _("External CRM request timed out.")
        return _("External CRM request failed.")

    @api.model
    def _external_crm_format_skip_reason(self, reason):
        reasons = {
            "not_configured": _("External CRM outbound is not configured."),
            "no_crm_ext_id": _("CRM External ID is missing on this ticket."),
            "no_crm_ticket_number": _("CRM Ticket Number is missing on this ticket."),
            "no_serial_number": _("Product serial number is missing on this ticket."),
            "unmapped_stage": _("Ticket stage is not mapped for external CRM."),
            "no_crm_ticket_linked": _(
                "No CRM-linked ticket is associated with this sale order."
            ),
        }
        return reasons.get(reason, False)

    @api.model
    def _external_crm_format_log_body(self, operation_label, result):
        parts = [
            "<p><strong>External CRM %s</strong></p>"
            % html_escape(operation_label)
        ]
        if result.get("success"):
            parts.append("<p>Status: <strong>Success</strong></p>")
        else:
            parts.append("<p>Status: <strong>Failed</strong></p>")
        if result.get("status_code"):
            parts.append("<p>HTTP %s</p>" % result["status_code"])

        payload = result.get("response_json")
        if not payload and result.get("response"):
            payload = self._external_crm_parse_response_body(result["response"])

        if isinstance(payload, dict):
            message = payload.get("message")
            if message:
                parts.append("<p>%s</p>" % html_escape(str(message)))
            errors = payload.get("errors")
            if isinstance(errors, dict):
                for field_name, messages in errors.items():
                    for error_message in messages or []:
                        parts.append(
                            "<p>%s: %s</p>"
                            % (
                                html_escape(str(field_name)),
                                html_escape(str(error_message)),
                            )
                        )
            elif errors:
                parts.append("<p>%s</p>" % html_escape(str(errors)))

        if result.get("error"):
            user_error = self._external_crm_format_user_error(result["error"])
            if user_error:
                parts.append("<p>%s</p>" % html_escape(user_error))
        elif result.get("reason"):
            skip_reason = self._external_crm_format_skip_reason(result["reason"])
            if skip_reason:
                parts.append("<p>%s</p>" % html_escape(skip_reason))

        return Markup("".join(parts))

    @api.model
    def _external_crm_message_post(self, record, operation_label, result):
        """Post CRM result as an internal note without touching followers.

        Concurrent queue jobs on the same ticket can race on
        mail_followers unique (res_model, res_id, partner_id) when
        message_post auto-subscribes the author. That UniqueViolation
        must not fail the outbound job after the HTTP call already ran.
        """
        if not record:
            return
        try:
            record.sudo().with_context(mail_create_nosubscribe=True).message_post(
                body=self._external_crm_format_log_body(operation_label, result),
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )
        except Exception:
            _logger.exception(
                "friend_crm failed to post chatter note op=%s model=%s id=%s",
                operation_label,
                record._name,
                record.id,
            )

    @api.model
    def _external_crm_log_on_ticket(self, ticket, operation_label, result):
        self._external_crm_message_post(ticket, operation_label, result)

    @api.model
    def _external_crm_log_on_service_order(self, charge, operation_label, result):
        self._external_crm_message_post(charge, operation_label, result)

    @api.model
    def _external_crm_log_on_order(self, order, operation_label, result):
        """Deprecated alias — invoice push now logs on service orders."""
        return self._external_crm_log_on_service_order(
            order, operation_label, result
        )

    @api.model
    def _external_crm_build_url(self, base_url, path):
        return "%s%s" % (base_url.rstrip("/"), path)

    @api.model
    def _external_crm_post(self, url, body, config):
        headers = {"Content-Type": "application/json"}
        if config["authorization"]:
            headers["Authorization"] = config["authorization"]
        try:
            response = requests.post(
                url,
                data=json.dumps(body),
                headers=headers,
                timeout=30,
            )
            if not response.ok:
                _logger.warning(
                    "friend_crm external CRM push failed (%s): %s",
                    response.status_code,
                    response.text[:500],
                )
            response_json = self._external_crm_parse_response_body(response.text[:5000])
            api_success = response_json.get("success")
            if api_success is not None:
                success = bool(api_success)
            else:
                success = response.ok
            return {
                "success": success,
                "status_code": response.status_code,
                "response": response.text[:500],
                "response_json": response_json,
            }
        except requests.RequestException as exc:
            _logger.warning("friend_crm external CRM push error: %s", exc)
            return {"success": False, "error": str(exc)}

    @api.model
    def _external_crm_push_and_log_ticket(self, ticket, operation_label, url, body, config):
        result = self._external_crm_post(url, body, config)
        result["ticket_number"] = ticket.crm_ticket_number
        result["url"] = url
        self._external_crm_log_on_ticket(ticket, operation_label, result)
        return result

    @api.model
    def _format_external_crm_status(self, ticket):
        if not ticket.stage_id:
            return False
        for xmlid, status in EXTERNAL_CRM_STAGE_STATUS_XMLIDS:
            stage = self.env.ref(xmlid, raise_if_not_found=False)
            if stage and ticket.stage_id == stage:
                return status
        return False

    @api.model
    def _ticket_has_external_crm_status(self, ticket):
        return bool(self._format_external_crm_status(ticket))

    @api.model
    def _serialize_external_crm_invoice_details(self, charge):
        items = [
            line.product_id.display_name
            for line in charge.line_ids
            if line.product_id
        ]
        return json.dumps(
            {
                "invoice_number": charge.name,
                "invoice_total": charge.amount_total,
                "invoice_items": items,
                "payer_type": charge.payer_type,
            }
        )

    @api.model
    def _serialize_external_crm_barcode_info(self, ticket):
        return json.dumps(
            {
                "barcode": ticket.product_serial_number or "",
                "product_code": ticket.model_name or ticket.product_type or "",
                "batch_no": "",
                "manufacture_date": "",
                "expiry_date": "",
            }
        )

    @api.model
    def push_ticket_status_to_external_crm(self, ticket):
        config = self._external_crm_outbound_config()
        if not config["enabled"] or not config["base_url"]:
            return {"success": False, "reason": "not_configured"}
        if not ticket.crm_ticket_number:
            return {"success": False, "reason": "no_crm_ticket_number"}
        status = self._format_external_crm_status(ticket)
        if not status:
            return {"success": False, "reason": "unmapped_stage"}
        body = {
            "ticket_number": ticket.crm_ticket_number,
            "status": status,
        }
        url = self._external_crm_build_url(
            config["base_url"], EXTERNAL_CRM_PATH_UPDATE_STATUS
        )
        return self._external_crm_push_and_log_ticket(
            ticket, "Status update", url, body, config
        )

    @api.model
    def push_ticket_technician_to_external_crm(self, ticket):
        config = self._external_crm_outbound_config()
        if not config["enabled"] or not config["base_url"]:
            return {"success": False, "reason": "not_configured"}
        if not ticket.crm_ticket_number:
            return {"success": False, "reason": "no_crm_ticket_number"}
        body = {
            "ticket_number": ticket.crm_ticket_number,
            "technician_id": str(ticket.user_id.id) if ticket.user_id else None,
        }
        url = self._external_crm_build_url(
            config["base_url"], EXTERNAL_CRM_PATH_UPDATE_TECHNICIAN
        )
        return self._external_crm_push_and_log_ticket(
            ticket, "Technician update", url, body, config
        )

    @api.model
    def push_ticket_barcode_to_external_crm(self, ticket):
        config = self._external_crm_outbound_config()
        if not config["enabled"] or not config["base_url"]:
            return {"success": False, "reason": "not_configured"}
        if not ticket.crm_ticket_number:
            return {"success": False, "reason": "no_crm_ticket_number"}
        if not ticket.product_serial_number:
            return {"success": False, "reason": "no_serial_number"}
        body = {
            "ticket_number": ticket.crm_ticket_number,
            "product_barcode_info": self._serialize_external_crm_barcode_info(ticket),
        }
        url = self._external_crm_build_url(
            config["base_url"], EXTERNAL_CRM_PATH_UPDATE_BARCODE
        )
        return self._external_crm_push_and_log_ticket(
            ticket, "Barcode update", url, body, config
        )

    @api.model
    def push_invoice_to_external_crm(self, charge):
        config = self._external_crm_outbound_config()
        if not config["enabled"] or not config["base_url"]:
            return {"success": False, "reason": "not_configured"}
        tickets = self._get_linked_crm_tickets_for_service_order(charge)
        if not tickets:
            return {"success": False, "reason": "no_crm_ticket_linked"}

        url = self._external_crm_build_url(
            config["base_url"], EXTERNAL_CRM_PATH_UPDATE_INVOICE
        )
        results = []
        details = self._serialize_external_crm_invoice_details(charge)
        for ticket in tickets:
            body = {
                "ticket_number": ticket.crm_ticket_number,
                "details": details,
            }
            result = self._external_crm_post(url, body, config)
            result["ticket_number"] = ticket.crm_ticket_number
            result["url"] = url
            self._external_crm_log_on_ticket(
                ticket,
                "Invoice update (service order %s)" % charge.name,
                result,
            )
            results.append(result)
        success_count = sum(1 for item in results if item.get("success"))
        overall = {
            "success": success_count == len(results),
            "results": results,
            "url": url,
            "response_json": {
                "message": (
                    "Invoice synced to external CRM for %s linked ticket(s)."
                    % len(results)
                    if success_count == len(results)
                    else "Invoice sync failed for %s of %s linked ticket(s)."
                    % (len(results) - success_count, len(results))
                )
            },
        }
        if results:
            overall["status_code"] = results[-1].get("status_code")
        self._external_crm_log_on_service_order(charge, "Invoice update", overall)
        return overall

    @api.model
    def _call_center_push_enabled(self):
        return self._external_crm_outbound_enabled()
