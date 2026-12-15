# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import fields, models


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    _rec_names_search = ["number", "name", "crm_ticket_number", "crm_ext_id"]

    crm_ext_id = fields.Char(
        string="CRM External ID", index=True, tracking=True
    )
    crm_ticket_number = fields.Char(
        string="CRM Ticket Number", index=True, tracking=True
    )
    crm_ticket_created_at = fields.Datetime(
        string="CRM Ticket Created At", tracking=True
    )
    crm_status = fields.Char(string="CRM Status", tracking=True)
    crm_service_status = fields.Char(
        string="CRM Service Status", tracking=True
    )
    crm_division_name = fields.Char(
        string="CRM Division (text)", tracking=True
    )
    crm_district_name = fields.Char(
        string="CRM District (text)", tracking=True
    )
    crm_upazila_name = fields.Char(
        string="CRM Upazila (text)", tracking=True
    )

    def _friend_crm_outbound_eligible(self):
        return self.filtered("crm_ticket_number")

    def _friend_crm_should_schedule_outbound(self):
        if self.env.context.get("skip_friend_crm_outbound"):
            return False
        integration = self.env["friend.crm.integration"].sudo()
        return integration._external_crm_outbound_enabled()

    def _friend_crm_schedule_outbound(self, method_name, description):
        tickets = self._friend_crm_outbound_eligible()
        if not tickets or not tickets._friend_crm_should_schedule_outbound():
            return
        integration = self.env["friend.crm.integration"].sudo()
        if integration._external_crm_use_sync_send():
            getattr(tickets, method_name)()
            return
        for ticket in tickets:
            getattr(
                ticket.with_delay(
                    priority=10,
                    channel="root.helpdesk",
                    description=description % ticket.crm_ticket_number,
                ),
                method_name,
            )()

    def job_friend_crm_push_status(self):
        integration = self.env["friend.crm.integration"].sudo()
        for ticket in self._friend_crm_outbound_eligible():
            if integration._ticket_has_external_crm_status(ticket):
                integration.push_ticket_status_to_external_crm(ticket)

    def job_friend_crm_push_technician(self):
        integration = self.env["friend.crm.integration"].sudo()
        for ticket in self._friend_crm_outbound_eligible():
            integration.push_ticket_technician_to_external_crm(ticket)

    def job_friend_crm_push_barcode(self):
        integration = self.env["friend.crm.integration"].sudo()
        for ticket in self._friend_crm_outbound_eligible().filtered(
            "product_serial_number"
        ):
            integration.push_ticket_barcode_to_external_crm(ticket)

    def write(self, vals):
        skip_outbound = self.env.context.get("skip_friend_crm_outbound")
        track_stage = "stage_id" in vals and not skip_outbound
        track_technician = "user_id" in vals and not skip_outbound
        track_serial = "product_serial_number" in vals and not skip_outbound

        previous = {}
        if track_stage or track_technician or track_serial:
            for ticket in self:
                previous[ticket.id] = {
                    "stage_id": ticket.stage_id,
                    "user_id": ticket.user_id,
                    "product_serial_number": ticket.product_serial_number,
                }

        res = super().write(vals)

        if skip_outbound or not previous:
            return res

        status_tickets = self.env["helpdesk.ticket"]
        technician_tickets = self.env["helpdesk.ticket"]
        barcode_tickets = self.env["helpdesk.ticket"]
        integration = self.env["friend.crm.integration"].sudo()

        for ticket in self:
            old = previous.get(ticket.id, {})
            if (
                track_stage
                and ticket.stage_id != old.get("stage_id")
                and integration._ticket_has_external_crm_status(ticket)
            ):
                status_tickets |= ticket
            if track_technician and ticket.user_id != old.get("user_id"):
                technician_tickets |= ticket
            if (
                track_serial
                and ticket.product_serial_number != old.get("product_serial_number")
            ):
                barcode_tickets |= ticket

        if status_tickets:
            status_tickets._friend_crm_schedule_outbound(
                "job_friend_crm_push_status",
                "external CRM status %s",
            )
        if technician_tickets:
            technician_tickets._friend_crm_schedule_outbound(
                "job_friend_crm_push_technician",
                "external CRM technician %s",
            )
        if barcode_tickets:
            barcode_tickets._friend_crm_schedule_outbound(
                "job_friend_crm_push_barcode",
                "external CRM barcode %s",
            )
        return res
