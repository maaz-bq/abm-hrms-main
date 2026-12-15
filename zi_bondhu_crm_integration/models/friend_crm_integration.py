# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import html
import logging
import re
from datetime import datetime

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import html_escape
from odoo.tools.translate import _

from odoo.addons.zi_bondhu_app.friend_constants import (
    FRIEND_TYPE_PLUMBER,
    FRIEND_TYPE_TECHNICIAN,
    FRIEND_TYPES,
    FRIEND_USER_DOMAIN,
    HELPDESK_STAGE_DONE_XMLID,
    user_is_friend,
)

PRIORITY_MAP = {
    "low": "0",
    "medium": "1",
    "high": "2",
    "very high": "3",
    "very_high": "3",
}

PRIORITY_REVERSE = {value: key.replace("_", " ") for key, value in PRIORITY_MAP.items()}

_logger = logging.getLogger(__name__)

CUSTOMER_REMARKS_RE = re.compile(
    r"<strong>Customer remarks:</strong>\s*(.*?)\s*</p>",
    re.IGNORECASE | re.DOTALL,
)


class FriendCrmIntegration(models.AbstractModel):
    _name = "friend.crm.integration"
    _description = "Friend CRM Integration API"

    @api.model
    def _check_integration_access(self):
        if not self.env.user.has_group(
            "zi_bondhu_crm_integration.group_friend_crm_integration"
        ):
            raise AccessError(_("You are not allowed to use CRM integration APIs."))

    @api.model
    def _parse_customer_type(self, customer_type):
        if customer_type in (None, "", False):
            return False
        key = str(customer_type).strip().lower()
        if key in {"new", "existing"}:
            return key
        raise UserError(_("Invalid customer_type: %s") % customer_type)

    @api.model
    def _parse_priority(self, priority_level):
        if priority_level is None or priority_level == "":
            return False
        if isinstance(priority_level, int) or (
            isinstance(priority_level, str) and priority_level.isdigit()
        ):
            value = str(priority_level)
            if value in {"0", "1", "2", "3"}:
                return value
        key = str(priority_level).strip().lower()
        if key in PRIORITY_MAP:
            return PRIORITY_MAP[key]
        raise UserError(_("Invalid priority_level: %s") % priority_level)

    @api.model
    def _parse_datetime(self, value, field_name):
        if not value:
            return False
        if isinstance(value, datetime):
            return value
        text = str(value).strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
        raise UserError(_("Invalid datetime for %s: %s") % (field_name, value))

    @api.model
    def _build_description(self, problem_details, customer_remarks):
        parts = []
        if problem_details:
            parts.append("<p>%s</p>" % html_escape(str(problem_details)))
        if customer_remarks:
            parts.append(
                "<p><strong>Customer remarks:</strong> %s</p>"
                % html_escape(str(customer_remarks))
            )
        return "".join(parts) if parts else "<p>/</p>"

    @api.model
    def _parse_location_id(self, payload, field_names, label):
        for name in field_names:
            value = payload.get(name)
            if value in (None, "", False):
                continue
            try:
                record_id = int(value)
            except (TypeError, ValueError) as exc:
                raise UserError(_("%s must be an integer id.") % label) from exc
            if record_id <= 0:
                raise UserError(_("%s must be a positive integer id.") % label)
            return record_id
        return False

    @api.model
    def _resolve_location_fields(self, payload):
        """Resolve division/district/upozila by id or exact name."""
        result = {
            "division_id": False,
            "district_id": False,
            "upazila_id": False,
            "crm_division_name": False,
            "crm_district_name": False,
            "crm_upazila_name": False,
        }

        division_id = self._parse_location_id(payload, ("division_id",), "division_id")
        district_id = self._parse_location_id(payload, ("district_id",), "district_id")
        upazila_id = self._parse_location_id(
            payload,
            ("upazila_id", "upozila_id"),
            "upazila_id",
        )

        division_rec = False
        if division_id:
            division_rec = self.env["division"].browse(division_id)
            if not division_rec.exists():
                raise UserError(_("Division not found: %s") % division_id)
            result["division_id"] = division_rec.id

        district_rec = False
        if district_id:
            district_rec = self.env["district"].browse(district_id)
            if not district_rec.exists():
                raise UserError(_("District not found: %s") % district_id)
            if division_rec and district_rec.division_id != division_rec:
                raise UserError(
                    _("District does not belong to the selected division.")
                )
            result["district_id"] = district_rec.id
            if not division_rec and district_rec.division_id:
                division_rec = district_rec.division_id
                result["division_id"] = division_rec.id

        if upazila_id:
            upazila_rec = self.env["district.thana"].browse(upazila_id)
            if not upazila_rec.exists():
                raise UserError(_("Upazila not found: %s") % upazila_id)
            if district_rec and upazila_rec.district_id != district_rec:
                raise UserError(
                    _("Upazila does not belong to the selected district.")
                )
            if (
                division_rec
                and upazila_rec.division_id
                and upazila_rec.division_id != division_rec
            ):
                raise UserError(
                    _("Upazila does not belong to the selected division.")
                )
            result["upazila_id"] = upazila_rec.id
            if not district_rec and upazila_rec.district_id:
                district_rec = upazila_rec.district_id
                result["district_id"] = district_rec.id
            if not division_rec and upazila_rec.division_id:
                division_rec = upazila_rec.division_id
                result["division_id"] = division_rec.id

        if not division_rec:
            division_name = payload.get("division")
            if division_name:
                name = str(division_name).strip()
                division_rec = self.env["division"].search(
                    [("name", "=", name)], limit=1
                )
                if division_rec:
                    result["division_id"] = division_rec.id
                else:
                    result["crm_division_name"] = name

        if not district_rec:
            district_name = payload.get("district")
            if district_name:
                name = str(district_name).strip()
                domain = [("name", "=", name)]
                if division_rec:
                    domain.append(("division_id", "=", division_rec.id))
                district_rec = self.env["district"].search(domain, limit=1)
                if district_rec:
                    result["district_id"] = district_rec.id
                else:
                    result["crm_district_name"] = name

        if not result["upazila_id"]:
            upozila_name = payload.get("upozila")
            if upozila_name:
                name = str(upozila_name).strip()
                domain = [("name", "=", name)]
                if district_rec:
                    domain.append(("district_id", "=", district_rec.id))
                elif division_rec:
                    domain.append(("division_id", "=", division_rec.id))
                upazila_rec = self.env["district.thana"].search(domain, limit=1)
                if upazila_rec:
                    result["upazila_id"] = upazila_rec.id
                else:
                    result["crm_upazila_name"] = name

        return result

    @api.model
    def _get_or_create_partner(
        self, mobile_number, customer_name, full_address, location_vals=None
    ):
        mobile = str(mobile_number).strip()
        if not mobile:
            raise UserError(_("mobile_number is required."))

        # sudo: portal users lack ir.actions.report access required by
        # account's res.partner default_get during create
        partner_env = self.env["res.partner"].sudo()
        partner = partner_env.search([("mobile", "=", mobile)], limit=1)
        partner_vals = {}
        if full_address:
            partner_vals["street"] = str(full_address).strip()

        if partner:
            if partner_vals:
                partner.write(partner_vals)
            return partner

        create_vals = {
            "name": (customer_name or mobile).strip(),
            "mobile": mobile,
            "customer_rank": 1,
        }
        create_vals.update(partner_vals)
        location_vals = location_vals or {}
        for field_name in ("division_id", "district_id", "upazila_id"):
            value = location_vals.get(field_name)
            if value:
                create_vals[field_name] = value
        return partner_env.create(create_vals)

    @api.model
    def _resolve_stage_id(self, ticket_status):
        if ticket_status in (None, "", False):
            return False
        try:
            stage_id = int(ticket_status)
        except (TypeError, ValueError) as exc:
            raise UserError(_("ticket_status must be a helpdesk stage id.")) from exc
        stage = self.env["helpdesk.ticket.stage"].browse(stage_id)
        if not stage.exists():
            raise UserError(_("Invalid ticket_status stage id: %s") % stage_id)
        return stage.id

    @api.model
    def _resolve_category_id(self, service_type):
        if service_type in (None, "", False):
            return False
        try:
            category_id = int(service_type)
        except (TypeError, ValueError) as exc:
            raise UserError(_("service_type must be a helpdesk category id.")) from exc
        category = self.env["helpdesk.ticket.category"].sudo().browse(category_id)
        if not category.exists():
            return False
        return category.id

    @api.model
    def _prepare_ticket_vals(self, payload, partner):
        ticket_number = payload.get("ticket_number")
        if not ticket_number:
            raise UserError(_("ticket_number is required."))

        problem_details = payload.get("problem_details")
        if not problem_details:
            raise UserError(_("problem_details is required."))

        vals = {
            "crm_ticket_number": str(ticket_number).strip(),
            "name": str(problem_details).strip(),
            "description": self._build_description(
                problem_details, payload.get("customer_remarks")
            ),
            "partner_id": partner.id,
            "partner_name": partner.name,
            "contact_person_number": payload.get("contact_person_number") or False,
            "crm_status": payload.get("status_from_crm")
            or payload.get("crm_status")
            or False,
            "crm_service_status": payload.get("service_status") or False,
            "crm_ticket_created_at": self._parse_datetime(
                payload.get("created_at"), "created_at"
            ),
        }

        crm_ext_id = payload.get("id")
        if crm_ext_id not in (None, "", False):
            vals["crm_ext_id"] = str(crm_ext_id).strip()

        customer_type = self._parse_customer_type(payload.get("customer_type"))
        if customer_type:
            vals["customer_type"] = customer_type

        priority = self._parse_priority(payload.get("priority_level"))
        if priority:
            vals["priority"] = priority

        lead_time = payload.get("default_service_lead_time")
        if lead_time not in (None, "", False):
            try:
                vals["default_service_lead_time"] = int(lead_time)
            except (TypeError, ValueError) as exc:
                raise UserError(
                    _("default_service_lead_time must be an integer.")
                ) from exc

        stage_id = self._resolve_stage_id(payload.get("ticket_status"))
        if stage_id:
            vals["stage_id"] = stage_id

        category_id = self._resolve_category_id(payload.get("service_type"))
        if category_id:
            vals["category_id"] = category_id

        vals.update(self._resolve_location_fields(payload))
        vals.update(self._resolve_product_text_fields(payload))
        return vals

    @api.model
    def _resolve_product_text_fields(self, payload):
        """Map call-center product text fields stored on helpdesk.ticket."""
        result = {}
        for field_name in ("product_type", "model_name", "product_serial_number"):
            if field_name not in payload:
                continue
            value = payload[field_name]
            result[field_name] = (
                str(value).strip() if value not in (None, "", False) else False
            )
        return result

    @api.model
    def create_service_request(self, payload):
        """Create or update a helpdesk ticket from call center payload."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        mobile_number = payload.get("mobile_number")
        if not mobile_number:
            raise UserError(_("mobile_number is required."))

        location_vals = self._resolve_location_fields(payload)
        partner = self._get_or_create_partner(
            mobile_number,
            payload.get("customer_name"),
            payload.get("full_address"),
            location_vals=location_vals,
        )
        ticket_vals = self._prepare_ticket_vals(payload, partner)
        done = self.env.ref(HELPDESK_STAGE_DONE_XMLID, raise_if_not_found=False)
        if done and ticket_vals.get("stage_id") == done.id:
            raise UserError(
                _(
                    "Create the service request in an open stage. "
                    "Mark it Done with set_service_request_done after a "
                    "technician is assigned."
                )
            )
        crm_ticket_number = ticket_vals["crm_ticket_number"]

        ticket_model = self.env["helpdesk.ticket"]
        existing = ticket_model.search(
            [
                ("crm_ticket_number", "=", crm_ticket_number),
                ("create_uid", "=", self.env.uid),
            ],
            limit=1,
        )

        outbound_ctx = {"skip_friend_crm_outbound": True}
        if existing:
            existing.with_context(**outbound_ctx).write(ticket_vals)
            ticket = existing
            action = "updated"
        else:
            # Prevent helpdesk_mgmt auto-assign (default_get) from setting create user
            ticket_vals["user_id"] = False
            ticket = ticket_model.with_context(**outbound_ctx).create(ticket_vals)
            action = "created"

        return {
            "success": True,
            "action": action,
            "ticket_id": ticket.id,
            "number": ticket.number,
            "crm_ticket_number": ticket.crm_ticket_number,
        }

    @api.model
    def _format_crm_ext_id(self, value):
        if value in (None, "", False):
            return False
        text = str(value).strip()
        if text.isdigit():
            return int(text)
        return text

    @api.model
    def _format_datetime_out(self, value):
        if not value:
            return False
        return fields.Datetime.to_string(value)

    @api.model
    def _format_priority_out(self, priority):
        if priority in (None, "", False):
            return False
        return PRIORITY_REVERSE.get(str(priority), False)

    @api.model
    def _extract_customer_remarks(self, description):
        if not description:
            return False
        match = CUSTOMER_REMARKS_RE.search(description)
        if not match:
            return False
        return html.unescape(match.group(1).strip())

    @api.model
    def _format_location_out(self, ticket):
        # sudo: portal CRM users can hit company/record rules on geo masters
        division_rec = (
            self.env["division"].sudo().browse(ticket.division_id.id)
            if ticket.division_id
            else self.env["division"]
        )
        district_rec = (
            self.env["district"].sudo().browse(ticket.district_id.id)
            if ticket.district_id
            else self.env["district"]
        )
        upazila_rec = (
            self.env["district.thana"].sudo().browse(ticket.upazila_id.id)
            if ticket.upazila_id
            else self.env["district.thana"]
        )
        division = (
            division_rec.name
            if division_rec
            else ticket.crm_division_name or False
        )
        district = (
            district_rec.name
            if district_rec
            else ticket.crm_district_name or False
        )
        upozila = (
            upazila_rec.name
            if upazila_rec
            else ticket.crm_upazila_name or False
        )
        return division, district, upozila

    @api.model
    def _build_list_date_domain(self, date_from, date_to):
        """Match CRM created_at when set, otherwise Odoo create_date."""
        return [
            "|",
            "&",
            "&",
            ("crm_ticket_created_at", "!=", False),
            ("crm_ticket_created_at", ">=", date_from),
            ("crm_ticket_created_at", "<=", date_to),
            "&",
            "&",
            ("crm_ticket_created_at", "=", False),
            ("create_date", ">=", date_from),
            ("create_date", "<=", date_to),
        ]

    @api.model
    def _find_service_request_ticket(self, payload):
        domain = []
        ticket_number = payload.get("ticket_number")
        crm_ext_id = payload.get("id")

        if ticket_number not in (None, "", False):
            domain.append(("crm_ticket_number", "=", str(ticket_number).strip()))
        if crm_ext_id not in (None, "", False):
            domain.append(("crm_ext_id", "=", str(crm_ext_id).strip()))

        if len(domain) == 0:
            raise UserError(_("ticket_number or id is required."))

        ticket = self.env["helpdesk.ticket"].search(domain, limit=1)
        if not ticket:
            raise UserError(_("Service request not found."))
        return ticket

    @api.model
    def _serialize_service_request(self, ticket):
        # sudo: portal integration users hit company / portal record rules on read
        partner = (
            self.env["res.partner"].sudo().browse(ticket.partner_id.id)
            if ticket.partner_id
            else self.env["res.partner"]
        )
        category = (
            self._category_env_sudo().browse(ticket.category_id.id)
            if ticket.category_id
            else self.env["helpdesk.ticket.category"]
        )
        stage = (
            self.env["helpdesk.ticket.stage"].sudo().browse(ticket.stage_id.id)
            if ticket.stage_id
            else self.env["helpdesk.ticket.stage"]
        )
        division, district, upozila = self._format_location_out(ticket)
        return {
            "id": self._format_crm_ext_id(ticket.crm_ext_id),
            "ticket_number": ticket.crm_ticket_number or ticket.number or False,
            "customer_name": partner.name if partner else ticket.partner_name or False,
            "mobile_number": partner.mobile if partner else False,
            "contact_person_number": ticket.contact_person_number or False,
            "product_type": ticket.product_type or False,
            "model_name": ticket.model_name or False,
            "product_serial_number": ticket.product_serial_number or False,
            "category_id": category.id if category else False,
            "service_type": category.name if category else False,
            "problem_details": ticket.name or False,
            "priority_level": self._format_priority_out(ticket.priority),
            "service_status": ticket.crm_service_status or False,
            "division": division,
            "district": district,
            "upozila": upozila,
            "division_id": ticket.division_id.id if ticket.division_id else False,
            "district_id": ticket.district_id.id if ticket.district_id else False,
            "upazila_id": ticket.upazila_id.id if ticket.upazila_id else False,
            "full_address": partner.street if partner else False,
            "customer_remarks": self._extract_customer_remarks(ticket.description),
            "technician_note": ticket.technician_note or False,
            "ticket_status": stage.name if stage else False,
            "customer_type": ticket.customer_type or False,
            "status_from_crm": ticket.crm_status or False,
            "default_service_lead_time": ticket.default_service_lead_time or False,
            "created_at": self._format_datetime_out(
                ticket.crm_ticket_created_at or ticket.create_date
            ),
        }

    @api.model
    def get_service_request(self, payload):
        """Return a helpdesk ticket in call center payload format."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket = self._find_service_request_ticket(payload)
        result = self._serialize_service_request(ticket)
        result["success"] = True
        result["ticket_id"] = ticket.id
        result["number"] = ticket.number
        return result

    @api.model
    def _parse_date_range(self, payload):
        date_from = payload.get("date_from") or payload.get("created_from")
        date_to = payload.get("date_to") or payload.get("created_to")
        if not date_from or not date_to:
            raise UserError(_("date_from and date_to are required."))

        dt_from = self._parse_datetime(date_from, "date_from")
        dt_to = self._parse_datetime(date_to, "date_to")

        if isinstance(date_to, str) and len(date_to.strip()) == 10:
            dt_to = dt_to.replace(hour=23, minute=59, second=59)

        if dt_from > dt_to:
            raise UserError(_("date_from must be before or equal to date_to."))
        return dt_from, dt_to

    @api.model
    def _serialize_service_request_with_meta(self, ticket):
        result = self._serialize_service_request(ticket)
        result["ticket_id"] = ticket.id
        result["number"] = ticket.number
        return result

    @api.model
    def list_service_requests(self, payload):
        """Return helpdesk tickets within a date range for the call center."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        date_from, date_to = self._parse_date_range(payload)
        ticket_model = self.env["helpdesk.ticket"]
        domain = self._build_list_date_domain(date_from, date_to)

        limit = payload.get("limit")
        offset = payload.get("offset") or 0
        search_kwargs = {
            "order": "create_date desc, id desc",
            "offset": int(offset),
        }
        if limit not in (None, "", False):
            search_kwargs["limit"] = int(limit)

        tickets = ticket_model.search(domain, **search_kwargs)

        return {
            "success": True,
            "count": len(tickets),
            "date_from": self._format_datetime_out(date_from),
            "date_to": self._format_datetime_out(date_to),
            "tickets": [
                self._serialize_service_request_with_meta(ticket) for ticket in tickets
            ],
        }

    @api.model
    def _partner_env_sudo(self):
        return self.env["res.partner"].sudo()

    @api.model
    def _normalize_mobile(self, mobile_number):
        if mobile_number in (None, "", False):
            return False
        return str(mobile_number).strip()

    @api.model
    def _build_customer_domain(self, payload):
        domain = [
            ("active", "=", True),
            ("customer_rank", ">", 0),
        ]
        search = payload.get("search") or payload.get("q")
        if search not in (None, "", False):
            term = str(search).strip()
            domain.extend(
                [
                    "|",
                    "|",
                    ("name", "ilike", term),
                    ("mobile", "ilike", term),
                    ("phone", "ilike", term),
                ]
            )
        return domain

    @api.model
    def _serialize_customer(self, partner):
        return {
            "partner_id": partner.id,
            "customer_name": partner.name or False,
            "mobile_number": partner.mobile or partner.phone or False,
            "phone": partner.phone or False,
            "email": partner.email or False,
            "full_address": partner.street or False,
            "street": partner.street or False,
            "street2": partner.street2 or False,
            "city": partner.city or False,
            "zip": partner.zip or False,
            "country": partner.country_id.name if partner.country_id else False,
            "division_id": partner.division_id.id if partner.division_id else False,
            "division": partner.division_id.name if partner.division_id else False,
            "district_id": partner.district_id.id if partner.district_id else False,
            "district": partner.district_id.name if partner.district_id else False,
            "upazila_id": partner.upazila_id.id if partner.upazila_id else False,
            "upazila": partner.upazila_id.name if partner.upazila_id else False,
            "upozila": partner.upazila_id.name if partner.upazila_id else False,
        }

    @api.model
    def _find_customer_by_mobile(self, mobile_number):
        mobile = self._normalize_mobile(mobile_number)
        if not mobile:
            raise UserError(_("mobile_number is required."))

        partner = self._partner_env_sudo().search(
            [
                ("customer_rank", ">", 0),
                "|",
                ("mobile", "=", mobile),
                ("phone", "=", mobile),
            ],
            limit=1,
        )
        if not partner:
            raise UserError(_("Customer not found."))
        return partner

    @api.model
    def list_customers(self, payload=None):
        """Return customers for the call center."""
        self._check_integration_access()
        payload = payload or {}
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        domain = self._build_customer_domain(payload)
        limit = payload.get("limit")
        offset = payload.get("offset") or 0
        search_kwargs = {
            "order": "name asc, id asc",
            "offset": int(offset),
        }
        if limit not in (None, "", False):
            search_kwargs["limit"] = int(limit)

        partners = self._partner_env_sudo().search(domain, **search_kwargs)
        return {
            "success": True,
            "count": len(partners),
            "customers": [self._serialize_customer(partner) for partner in partners],
        }

    @api.model
    def get_customer_by_mobile(self, payload):
        """Return one customer matched by mobile or phone."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        partner = self._find_customer_by_mobile(payload.get("mobile_number"))
        result = self._serialize_customer(partner)
        result["success"] = True
        return result

    @api.model
    def _users_env_sudo(self):
        return self.env["res.users"].sudo()

    @api.model
    def _build_technician_domain(self, payload):
        domain = [
            ("active", "=", True),
            ("is_approved", "=", True),
        ] + list(FRIEND_USER_DOMAIN)
        friend_type = payload.get("friend_type")
        if friend_type not in (None, "", False):
            key = str(friend_type).strip().lower()
            if key not in FRIEND_TYPES:
                raise UserError(_("Invalid friend_type: %s") % friend_type)
            if key == FRIEND_TYPE_TECHNICIAN:
                domain.append(("is_technician", "=", True))
            elif key == FRIEND_TYPE_PLUMBER:
                domain.append(("is_plumber", "=", True))

        for field_name, m2o_field, model_name in (
            ("division", "division_id", "division"),
            ("district", "district_id", "district"),
            ("upozila", "upazila_id", "district.thana"),
        ):
            value = payload.get(field_name)
            if value in (None, "", False):
                continue
            name = str(value).strip()
            record = self.env[model_name].search([("name", "=", name)], limit=1)
            if not record:
                raise UserError(
                    _("%(field)s not found: %(value)s")
                    % {"field": field_name, "value": name}
                )
            domain.append((m2o_field, "=", record.id))

        search = payload.get("search") or payload.get("q")
        if search not in (None, "", False):
            term = str(search).strip()
            domain.extend(
                [
                    "|",
                    ("name", "ilike", term),
                    ("friend_phone", "ilike", term),
                ]
            )
        return domain

    @api.model
    def _serialize_technician(self, user):
        return {
            "user_id": user.id,
            "name": user.name or False,
            "mobile_number": user.friend_phone or False,
            "is_technician": user.is_technician,
            "is_plumber": user.is_plumber,
            "division": user.division_id.name if user.division_id else False,
            "district": user.district_id.name if user.district_id else False,
            "upozila": user.upazila_id.name if user.upazila_id else False,
            "is_approved": user.is_approved,
        }

    @api.model
    def _find_assignable_technician(self, technician_id):
        if technician_id in (None, "", False):
            raise UserError(_("technician_id is required."))
        try:
            user_id = int(technician_id)
        except (TypeError, ValueError) as exc:
            raise UserError(_("technician_id must be a user id.")) from exc

        user = self._users_env_sudo().browse(user_id)
        if not user.exists() or not user.active:
            raise UserError(_("Technician not found."))
        if not user_is_friend(user) or not user.is_approved:
            raise UserError(_("Invalid technician id: %s") % user_id)
        return user

    @api.model
    def list_technicians(self, payload=None):
        """Return approved Friend technicians/plumbers for the call center."""
        self._check_integration_access()
        payload = payload or {}
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        domain = self._build_technician_domain(payload)
        limit = payload.get("limit")
        offset = payload.get("offset") or 0
        search_kwargs = {
            "order": "name asc, id asc",
            "offset": int(offset),
        }
        if limit not in (None, "", False):
            search_kwargs["limit"] = int(limit)

        users = self._users_env_sudo().search(domain, **search_kwargs)
        return {
            "success": True,
            "count": len(users),
            "technicians": [self._serialize_technician(user) for user in users],
        }

    @api.model
    def _postcode_env_sudo(self):
        return self.env["postcode"].sudo()

    @api.model
    def _build_postcode_domain(self, payload):
        domain = []
        search = payload.get("search") or payload.get("q")
        if search not in (None, "", False):
            domain.append(("name", "ilike", str(search).strip()))

        for field_name, m2o_field, model_name in (
            ("division", "division_id", "division"),
            ("district", "district_id", "district"),
        ):
            value = payload.get(field_name)
            if value in (None, "", False):
                continue
            name = str(value).strip()
            record = self.env[model_name].search([("name", "=", name)], limit=1)
            if not record:
                raise UserError(
                    _("%(field)s not found: %(value)s")
                    % {"field": field_name, "value": name}
                )
            domain.append((m2o_field, "=", record.id))

        thana_name = payload.get("thana") or payload.get("upozila")
        if thana_name not in (None, "", False):
            name = str(thana_name).strip()
            thana = self.env["district.thana"].search([("name", "=", name)], limit=1)
            if not thana:
                raise UserError(_("thana not found: %s") % name)
            domain.append(("thana_id", "=", thana.id))

        for field_name, m2o_field in (
            ("division_id", "division_id"),
            ("district_id", "district_id"),
            ("thana_id", "thana_id"),
        ):
            value = payload.get(field_name)
            if value in (None, "", False):
                continue
            try:
                record_id = int(value)
            except (TypeError, ValueError) as exc:
                raise UserError(_("%s must be an integer id.") % field_name) from exc
            domain.append((m2o_field, "=", record_id))

        return domain

    @api.model
    def _serialize_postcode(self, postcode):
        return {
            "postcode_id": postcode.id,
            "name": postcode.name or False,
            "thana_id": postcode.thana_id.id if postcode.thana_id else False,
            "thana": postcode.thana_id.name if postcode.thana_id else False,
            "district_id": postcode.district_id.id if postcode.district_id else False,
            "district": postcode.district_id.name if postcode.district_id else False,
            "division_id": postcode.division_id.id if postcode.division_id else False,
            "division": postcode.division_id.name if postcode.division_id else False,
        }

    @api.model
    def list_postcodes(self, payload=None):
        """Return postcodes for the call center."""
        self._check_integration_access()
        payload = payload or {}
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        domain = self._build_postcode_domain(payload)
        limit = payload.get("limit")
        offset = payload.get("offset") or 0
        order = payload.get("order") or "id desc"
        search_kwargs = {
            "order": str(order),
            "offset": int(offset),
        }
        if limit not in (None, "", False):
            search_kwargs["limit"] = int(limit)

        postcodes = self._postcode_env_sudo().search(domain, **search_kwargs)
        return {
            "success": True,
            "count": len(postcodes),
            "postcodes": [
                self._serialize_postcode(postcode) for postcode in postcodes
            ],
        }

    @api.model
    def _category_env_sudo(self):
        return self.env["helpdesk.ticket.category"].sudo()

    @api.model
    def _serialize_service_category(self, category):
        return {
            "category_id": category.id,
            "category_name": category.name or False,
            "sequence": category.sequence,
            "service_fee_applicable": bool(category.service_fee_applicable),
            "service_fee_paid_by_company": bool(
                category.service_fee_applicable
                and category.service_fee_paid_by_company
            ),
            "service_fee_product_id": category.service_fee_product_id.id
            if category.service_fee_applicable
            and category.service_fee_product_id
            else False,
        }

    @api.model
    def _build_service_category_domain(self, payload):
        domain = [("active", "=", True)]
        search = payload.get("search") or payload.get("q")
        if search not in (None, "", False):
            domain.append(("name", "ilike", str(search).strip()))
        parent_id = payload.get("parent_id")
        if parent_id not in (None, "", False):
            try:
                domain.append(("parent_id", "=", int(parent_id)))
            except (TypeError, ValueError) as exc:
                raise UserError(_("parent_id must be an integer id.")) from exc
        return domain

    @api.model
    def list_service_categories(self, payload=None):
        """Return helpdesk ticket categories for the call center."""
        self._check_integration_access()
        payload = payload or {}
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        domain = self._build_service_category_domain(payload)
        limit = payload.get("limit")
        offset = payload.get("offset") or 0
        order = payload.get("order") or "sequence asc, name asc, id asc"
        search_kwargs = {
            "order": str(order),
            "offset": int(offset),
        }
        if limit not in (None, "", False):
            search_kwargs["limit"] = int(limit)

        categories = self._category_env_sudo().search(domain, **search_kwargs)
        return {
            "success": True,
            "count": len(categories),
            "categories": [
                self._serialize_service_category(category)
                for category in categories
            ],
        }

    @api.model
    def _product_env_sudo(self):
        return self.env["product.product"].sudo()

    @api.model
    def _serialize_product(self, product):
        category = product.categ_id
        uom = product.uom_id
        currency = product.currency_id or product.company_id.currency_id
        return {
            "product_id": product.id,
            "product_tmpl_id": product.product_tmpl_id.id,
            "name": product.display_name or False,
            "default_code": product.default_code or False,
            "list_price": product.lst_price,
            "currency": currency.name if currency else False,
            "uom_id": uom.id if uom else False,
            "uom": uom.name if uom else False,
            "category_id": category.id if category else False,
            "category_name": category.name if category else False,
            "type": product.type or False,
            "service_ok": bool(product.service_ok),
        }

    @api.model
    def _build_product_domain(self, payload):
        domain = [
            ("active", "=", True),
            ("service_ok", "=", True),
            ("sale_ok", "=", True),
        ]
        search = payload.get("search") or payload.get("q")
        if search not in (None, "", False):
            term = str(search).strip()
            domain.extend(
                [
                    "|",
                    ("name", "ilike", term),
                    ("default_code", "ilike", term),
                ]
            )
        category_id = payload.get("category_id") or payload.get("categ_id")
        if category_id not in (None, "", False):
            try:
                domain.append(("categ_id", "=", int(category_id)))
            except (TypeError, ValueError) as exc:
                raise UserError(_("category_id must be an integer id.")) from exc
        return domain

    @api.model
    def list_products(self, payload=None):
        """Return ZI Bondhu service products for sale order line selection."""
        self._check_integration_access()
        payload = payload or {}
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        domain = self._build_product_domain(payload)
        limit = payload.get("limit")
        offset = payload.get("offset") or 0
        order = payload.get("order") or "name asc, id asc"
        search_kwargs = {
            "order": str(order),
            "offset": int(offset),
        }
        if limit not in (None, "", False):
            search_kwargs["limit"] = int(limit)

        products = self._product_env_sudo().search(domain, **search_kwargs)
        return {
            "success": True,
            "count": len(products),
            "products": [self._serialize_product(product) for product in products],
        }

    @api.model
    def assign_service_request_technician(self, payload):
        """Assign an approved Friend user to a helpdesk ticket."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket_number = payload.get("ticket_number")
        if ticket_number in (None, "", False):
            raise UserError(_("ticket_number is required."))

        ticket = self.env["helpdesk.ticket"].search(
            [("crm_ticket_number", "=", str(ticket_number).strip())],
            limit=1,
        )
        if not ticket:
            raise UserError(_("Service request not found."))

        technician = self._find_assignable_technician(
            payload.get("technician_id") or payload.get("user_id")
        )
        ticket.check_access("write")
        # sudo + no notify: portal users lack mail.alias.domain access on assign notify
        ticket.sudo().with_context(
            mail_auto_subscribe_no_notify=True,
            skip_friend_crm_outbound=True,
        ).write({"user_id": technician.id})
        return {
            "success": True,
            "ticket_id": ticket.id,
            "number": ticket.number,
            "ticket_number": ticket.crm_ticket_number,
            "technician_id": technician.id,
            "technician_name": technician.name,
        }

    @api.model
    def remove_service_request_technician(self, payload):
        """Clear ticket assignee and post a CRM removal note on chatter."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket = self._find_ticket_by_number(payload.get("ticket_number"))
        if not ticket.user_id:
            raise UserError(_("Service request has no assigned technician."))

        removal_note = self._get_required_payload_text(
            payload,
            ("removal_note", "note", "reason", "message"),
            _("removal_note is required."),
        )
        previous_technician = ticket.user_id
        previous_stage = ticket.stage_id

        ticket.check_access("write")
        ctx = {
            "mail_auto_subscribe_no_notify": True,
            "skip_friend_crm_outbound": True,
        }
        ticket_sudo = ticket.sudo().with_context(**ctx)
        ticket_sudo.message_post(
            body=Markup(
                "<p><strong>CRM technician removal:</strong> %s</p>"
                "<p>Removed assignee: %s</p>"
            )
            % (
                html_escape(removal_note),
                html_escape(previous_technician.display_name),
            ),
            message_type="comment",
            subtype_xmlid="mail.mt_note",
        )
        ticket_sudo.write({"user_id": False})
        return {
            "success": True,
            "ticket_id": ticket.id,
            "number": ticket.number,
            "ticket_number": ticket.crm_ticket_number,
            "previous_technician_id": previous_technician.id,
            "previous_technician_name": previous_technician.name,
            "technician_id": False,
            "technician_name": False,
            "previous_stage": previous_stage.name if previous_stage else False,
            "ticket_status": ticket.stage_id.name if ticket.stage_id else False,
            "stage_id": ticket.stage_id.id if ticket.stage_id else False,
            "removal_note": removal_note,
        }

    @api.model
    def set_service_request_awaiting(self, payload):
        """Move a helpdesk ticket to the Awaiting stage."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket = self._find_ticket_by_number(payload.get("ticket_number"))
        awaiting = self.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_awaiting",
            raise_if_not_found=False,
        )
        if not awaiting:
            raise UserError(_("Helpdesk Awaiting stage is not configured."))

        ticket.check_access("write")
        previous_stage = ticket.stage_id
        ticket.sudo().with_context(
            mail_auto_subscribe_no_notify=True,
            skip_friend_crm_outbound=True,
        ).write({"stage_id": awaiting.id})
        return {
            "success": True,
            "ticket_id": ticket.id,
            "number": ticket.number,
            "ticket_number": ticket.crm_ticket_number,
            "previous_stage": previous_stage.name if previous_stage else False,
            "ticket_status": awaiting.name,
            "stage_id": awaiting.id,
        }

    @api.model
    def set_service_request_done(self, payload):
        """Move a helpdesk ticket to the Done (closed) stage."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket = self._find_ticket_by_number(payload.get("ticket_number"))
        done = self.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_done",
            raise_if_not_found=False,
        )
        if not done:
            raise UserError(_("Helpdesk Done stage is not configured."))

        ticket.check_access("write")
        previous_stage = ticket.stage_id
        ticket.sudo().with_context(
            mail_auto_subscribe_no_notify=True,
            skip_friend_crm_outbound=True,
        ).write({"stage_id": done.id})
        return {
            "success": True,
            "ticket_id": ticket.id,
            "number": ticket.number,
            "ticket_number": ticket.crm_ticket_number,
            "previous_stage": previous_stage.name if previous_stage else False,
            "ticket_status": done.name,
            "stage_id": done.id,
        }

    @api.model
    def set_service_request_cancelled(self, payload):
        """Move a helpdesk ticket to the Cancelled stage with a chatter note."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket = self._find_ticket_by_number(payload.get("ticket_number"))
        cancellation_note = self._get_required_payload_text(
            payload,
            ("cancellation_note", "note", "cancel_note", "reason"),
            _("cancellation_note is required."),
        )
        cancelled = self.env.ref(
            "helpdesk_mgmt.helpdesk_ticket_stage_cancelled",
            raise_if_not_found=False,
        )
        if not cancelled:
            raise UserError(_("Helpdesk Cancelled stage is not configured."))

        ticket.check_access("write")
        previous_stage = ticket.stage_id
        ctx = {
            "mail_auto_subscribe_no_notify": True,
            "skip_friend_crm_outbound": True,
        }
        ticket_sudo = ticket.sudo().with_context(**ctx)
        ticket_sudo.message_post(
            body=Markup("<p><strong>CRM cancellation:</strong> %s</p>")
            % html_escape(cancellation_note),
            message_type="comment",
            subtype_xmlid="mail.mt_note",
        )
        ticket_sudo.write({"stage_id": cancelled.id})
        return {
            "success": True,
            "ticket_id": ticket.id,
            "number": ticket.number,
            "ticket_number": ticket.crm_ticket_number,
            "previous_stage": previous_stage.name if previous_stage else False,
            "ticket_status": cancelled.name,
            "stage_id": cancelled.id,
            "cancellation_note": cancellation_note,
        }

    @api.model
    def set_service_request_review(self, payload):
        """Move a helpdesk ticket to the Review stage with an optional chatter note."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket = self._find_ticket_by_number(payload.get("ticket_number"))
        review_message = self._get_optional_payload_text(
            payload,
            ("message", "note", "review_message", "review_note"),
        )
        review = self.env.ref(
            "zi_bondhu_app.helpdesk_ticket_stage_review",
            raise_if_not_found=False,
        )
        if not review:
            raise UserError(_("Helpdesk Review stage is not configured."))

        ticket.check_access("write")
        previous_stage = ticket.stage_id
        ctx = {
            "mail_auto_subscribe_no_notify": True,
            "skip_friend_crm_outbound": True,
        }
        ticket_sudo = ticket.sudo().with_context(**ctx)
        if review_message:
            ticket_sudo.message_post(
                body=Markup("<p><strong>CRM review:</strong> %s</p>")
                % html_escape(review_message),
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )
        ticket_sudo.write({"stage_id": review.id})
        result = {
            "success": True,
            "ticket_id": ticket.id,
            "number": ticket.number,
            "ticket_number": ticket.crm_ticket_number,
            "previous_stage": previous_stage.name if previous_stage else False,
            "ticket_status": review.name,
            "stage_id": review.id,
        }
        if review_message:
            result["message"] = review_message
        return result

    @api.model
    def _get_required_payload_text(self, payload, field_names, error_message):
        for name in field_names:
            value = payload.get(name)
            if value not in (None, "", False):
                text = str(value).strip()
                if text:
                    return text
        raise UserError(error_message)

    @api.model
    def _get_optional_payload_text(self, payload, field_names):
        for name in field_names:
            value = payload.get(name)
            if value not in (None, "", False):
                text = str(value).strip()
                if text:
                    return text
        return False

    @api.model
    def _service_order_env_sudo(self):
        return self.env["friend.service.order"].sudo()

    @api.model
    def _find_ticket_by_number(self, ticket_number):
        if ticket_number in (None, "", False):
            raise UserError(_("ticket_number is required."))
        ticket = self.env["helpdesk.ticket"].search(
            [("crm_ticket_number", "=", str(ticket_number).strip())],
            limit=1,
        )
        if not ticket:
            raise UserError(_("Service request not found."))
        return ticket

    @api.model
    def _get_service_orders_for_ticket(self, ticket):
        return self._service_order_env_sudo().search(
            [("ticket_id", "=", ticket.id)],
            order="id asc",
        )

    @api.model
    def _get_linked_crm_tickets_for_service_order(self, charge):
        ticket = charge.ticket_id.sudo() if charge.ticket_id else self.env["helpdesk.ticket"]
        return ticket.filtered("crm_ticket_number")

    @api.model
    def _serialize_service_order_line(self, line):
        product = line.product_id
        return {
            "line_id": line.id,
            "product_id": product.id if product else False,
            "product_name": product.display_name if product else line.name or False,
            "quantity": line.quantity,
            "price_unit": line.price_unit,
            "price_subtotal": line.price_subtotal,
            "price_tax": line.price_tax,
            "price_total": line.price_total,
            "tax_ids": line.tax_ids.ids,
            "line_type": line.line_type,
            "is_service_fee": bool(line.is_service_fee),
        }

    @api.model
    def _serialize_service_order(self, charge):
        partner = (
            self._partner_env_sudo().browse(charge.partner_id.id)
            if charge.partner_id
            else self.env["res.partner"]
        )
        technician = (
            charge.technician_id.sudo()
            if charge.technician_id
            else self.env["res.users"]
        )
        tickets = self._get_linked_crm_tickets_for_service_order(charge)
        ticket_number = False
        if charge.ticket_id and "crm_ticket_number" in charge.ticket_id._fields:
            ticket_number = charge.ticket_id.crm_ticket_number or False
        return {
            "service_order_id": charge.id,
            "service_order_number": charge.name,
            "payer_type": charge.payer_type,
            "state": charge.state,
            "date": self._format_datetime_out(charge.create_date),
            "amount_untaxed": charge.amount_untaxed,
            "amount_tax": charge.amount_tax,
            "amount_total": charge.amount_total,
            "partner_id": partner.id if partner else False,
            "customer_name": partner.name if partner else False,
            "mobile_number": partner.mobile or partner.phone or False,
            "technician_id": technician.id if technician else False,
            "technician_name": technician.name if technician else False,
            "ticket_id": charge.ticket_id.id if charge.ticket_id else False,
            "ticket_number": ticket_number,
            "ticket_numbers": tickets.mapped("crm_ticket_number"),
            "lines": [
                self._serialize_service_order_line(line)
                for line in charge.line_ids.sorted(key=lambda rec: (rec.sequence, rec.id))
            ],
        }

    @api.model
    def _build_service_order_date_domain(self, date_from, date_to):
        return [
            ("create_date", ">=", date_from),
            ("create_date", "<=", date_to),
        ]

    @api.model
    def get_service_order(self, payload):
        """Return one service order in call center format."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        order_id = payload.get("service_order_id")
        charge_name = (
            payload.get("service_order_number")
            or payload.get("charge_number")
            or payload.get("name")
        )
        if order_id in (None, "", False) and charge_name in (None, "", False):
            raise UserError(
                _("service_order_id or service_order_number is required.")
            )

        domain = []
        if order_id not in (None, "", False):
            try:
                domain = [("id", "=", int(order_id))]
            except (TypeError, ValueError) as exc:
                raise UserError(_("service_order_id must be an integer.")) from exc
        else:
            domain = [("name", "=", str(charge_name).strip())]

        charge = self._service_order_env_sudo().search(domain, limit=1)
        if not charge:
            raise UserError(_("Service Order not found."))

        result = self._serialize_service_order(charge)
        result["success"] = True
        return result

    @api.model
    def list_service_orders_by_ticket(self, payload):
        """Return service orders linked to a CRM service request."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        ticket = self._find_ticket_by_number(payload.get("ticket_number"))
        charges = self._get_service_orders_for_ticket(ticket)
        return {
            "success": True,
            "ticket_id": ticket.id,
            "ticket_number": ticket.crm_ticket_number,
            "count": len(charges),
            "service_orders": [
                self._serialize_service_order(charge) for charge in charges
            ],
        }

    @api.model
    def list_service_orders(self, payload):
        """Return service orders within a create-date range."""
        self._check_integration_access()
        if not isinstance(payload, dict):
            raise UserError(_("Payload must be a JSON object."))

        date_from, date_to = self._parse_date_range(payload)

        ticket_number = payload.get("ticket_number")
        if ticket_number not in (None, "", False):
            ticket = self._find_ticket_by_number(ticket_number)
            charges = self._get_service_orders_for_ticket(ticket)
            charges = charges.filtered(
                lambda charge: charge.create_date
                and date_from <= charge.create_date <= date_to
            )
        else:
            domain = self._build_service_order_date_domain(date_from, date_to)
            limit = payload.get("limit")
            offset = payload.get("offset") or 0
            search_kwargs = {
                "order": "create_date desc, id desc",
                "offset": int(offset),
            }
            if limit not in (None, "", False):
                search_kwargs["limit"] = int(limit)
            charges = self._service_order_env_sudo().search(domain, **search_kwargs)

        return {
            "success": True,
            "count": len(charges),
            "date_from": self._format_datetime_out(date_from),
            "date_to": self._format_datetime_out(date_to),
            "service_orders": [
                self._serialize_service_order(charge) for charge in charges
            ],
        }
