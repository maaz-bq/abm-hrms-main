# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import logging

from odoo import api, models

from .res_config_settings import DEFAULT_AWAITING_XMLID, ICP_FCM_STAGE_IDS

_logger = logging.getLogger(__name__)

TRACE_ICP = "bquick_firebase.debug_trace"


def _trace_enabled(env):
    return env["ir.config_parameter"].sudo().get_param(TRACE_ICP, "True") == "True"


def _trace(env, step, **details):
    if not _trace_enabled(env):
        return
    if details:
        parts = ["%s=%r" % (key, value) for key, value in details.items()]
        _logger.info("helpdesk_fcm [trace] %s | %s", step, ", ".join(parts))
    else:
        _logger.info("helpdesk_fcm [trace] %s", step)


def _stage_label(stage):
    if not stage:
        return "<none>"
    return "%s (id=%s)" % (stage.name, stage.id)


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    @api.model
    def _get_fcm_notify_stage_ids(self):
        """Stage record ids configured for push (from Settings)."""
        icp = self.env["ir.config_parameter"].sudo()
        raw = icp.get_param(ICP_FCM_STAGE_IDS, "")
        if raw:
            return [
                int(part)
                for part in raw.split(",")
                if part.strip().isdigit()
            ]
        awaiting = self.env.ref(DEFAULT_AWAITING_XMLID, raise_if_not_found=False)
        return awaiting.ids if awaiting else []

    @api.model
    def _get_fcm_notify_stages(self):
        stage_ids = self._get_fcm_notify_stage_ids()
        if not stage_ids:
            return self.env["helpdesk.ticket.stage"]
        return self.env["helpdesk.ticket.stage"].browse(stage_ids).exists()

    def _moved_to_notify_stage(self, previous_stage):
        self.ensure_one()
        notify_ids = self._get_fcm_notify_stage_ids()
        if not notify_ids or not self.stage_id:
            return False
        if self.stage_id.id not in notify_ids:
            return False
        return not previous_stage or previous_stage.id != self.stage_id.id

    def _is_on_notify_stage(self):
        self.ensure_one()
        return self.stage_id.id in self._get_fcm_notify_stage_ids()

    def _helpdesk_fcm_enabled(self):
        icp = self.env["ir.config_parameter"].sudo()
        return icp.get_param("helpdesk_fcm.enabled", "False") == "True"

    def _fcm_use_sync_send(self):
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("helpdesk_fcm.sync_send", "False")
            == "True"
        )

    def _schedule_fcm_stage_push(self):
        notify_stages = self._get_fcm_notify_stages()
        _trace(
            self.env,
            "schedule.start",
            tickets=", ".join(self.mapped("number")),
            helpdesk_fcm_enabled=self._helpdesk_fcm_enabled(),
            sync_send=self._fcm_use_sync_send(),
            queue_job_installed="queue.job" in self.env,
            notify_stages=", ".join(notify_stages.mapped("name")) or "<none>",
        )
        if not self._helpdesk_fcm_enabled():
            _logger.info(
                "helpdesk_fcm: not sending for %s — helpdesk FCM disabled",
                ", ".join(self.mapped("number")),
            )
            return
        if not notify_stages:
            _logger.warning(
                "helpdesk_fcm: not sending for %s — no notify stages configured",
                ", ".join(self.mapped("number")),
            )
            return
        firebase = self.env["bquick.firebase.service"]
        if not firebase.is_enabled():
            _trace(self.env, "schedule.firebase_check", enabled=False)
            _logger.info(
                "helpdesk_fcm: not sending for %s — Bquick Firebase disabled",
                ", ".join(self.mapped("number")),
            )
            return
        _trace(self.env, "schedule.firebase_check", enabled=True)
        use_queue = (
            not self._fcm_use_sync_send()
            and "queue.job" in self.env
            and hasattr(type(self), "with_delay")
        )
        if not use_queue:
            _trace(self.env, "schedule.mode", mode="immediate")
            _logger.info(
                "helpdesk_fcm: sending immediately for %s",
                ", ".join(self.mapped("number")),
            )
            self.job_send_fcm_awaiting_push()
            return
        _trace(self.env, "schedule.mode", mode="queue_job")
        for ticket in self:
            _trace(
                self.env,
                "schedule.enqueue",
                ticket=ticket.number,
                ticket_id=ticket.id,
            )
            _logger.info(
                "helpdesk_fcm: queuing job for ticket %s (id=%s)",
                ticket.number,
                ticket.id,
            )
            ticket.with_delay(
                priority=15,
                channel="root.helpdesk",
                description="Helpdesk FCM %s" % ticket.number,
            ).job_send_fcm_awaiting_push()

    def job_send_fcm_awaiting_push(self):
        """Queue job entry point (name kept for existing queue_job records)."""
        notify_ids = self._get_fcm_notify_stage_ids()
        _trace(
            self.env,
            "job.start",
            tickets=", ".join(self.mapped("number")) or "<none>",
            ticket_ids=list(self.ids),
            notify_stage_ids=notify_ids,
        )
        _logger.info(
            "helpdesk_fcm: job started for ticket(s) %s",
            ", ".join(self.mapped("number")) or "<none>",
        )
        if not notify_ids:
            _trace(self.env, "job.stop", reason="no_notify_stages_configured")
            _logger.warning("helpdesk_fcm: no notify stages configured; skip job")
            return
        self.env["helpdesk.fcm.service"].send_ticket_stage_notifications(self)

    @api.model_create_multi
    def create(self, vals_list):
        tickets = super().create(vals_list)
        notify_ids = tickets._get_fcm_notify_stage_ids()
        if notify_ids:
            to_notify = tickets.filtered(
                lambda t: t.stage_id.id in notify_ids
            )
            if to_notify:
                _logger.info(
                    "helpdesk_fcm: created on notify stage: %s",
                    ", ".join(to_notify.mapped("number")),
                )
                to_notify._schedule_fcm_stage_push()
        return tickets

    def write(self, vals):
        track_stage = "stage_id" in vals
        previous_stages = (
            {ticket.id: ticket.stage_id for ticket in self} if track_stage else {}
        )
        res = super().write(vals)
        if not track_stage:
            return res
        to_notify = self.env["helpdesk.ticket"]
        for ticket in self:
            previous = previous_stages.get(ticket.id)
            if ticket._moved_to_notify_stage(previous):
                _trace(
                    self.env,
                    "write.notify_stage",
                    ticket=ticket.number,
                    previous=_stage_label(previous),
                    current=_stage_label(ticket.stage_id),
                )
                _logger.info(
                    "helpdesk_fcm: ticket %s moved to notify stage (%s -> %s)",
                    ticket.number,
                    _stage_label(previous),
                    _stage_label(ticket.stage_id),
                )
                to_notify |= ticket
            else:
                _trace(
                    self.env,
                    "write.skip",
                    ticket=ticket.number,
                    previous=_stage_label(previous),
                    current=_stage_label(ticket.stage_id),
                )
        if to_notify:
            to_notify._schedule_fcm_stage_push()
        return res
