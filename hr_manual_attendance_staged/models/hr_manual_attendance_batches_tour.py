from odoo import api, fields, models, _
from odoo.exceptions import UserError

from odoo.addons.hr_staged_approval.models.staged_approval_mixin import (
    APPROVAL_STAGE_SELECTION,
)


class HrManualAttendanceBatchesTour(models.Model):
    _name = 'hr.manual.attendance.batches.tour'
    _inherit = [
        'hr.manual.attendance.batches.tour',
        'hr.staged.approval.mixin',
    ]

    approval_stage = fields.Selection(
        selection=APPROVAL_STAGE_SELECTION,
        string='Approval Stage',
        default='hr',
        tracking=True,
        copy=False,
        readonly=True,
    )

    pending_approver = fields.Many2one(
        'hr.employee',
        string='Pending Approver',
        readonly=True,
    )
    pending_approver_user = fields.Many2one(
        'res.users',
        string='Pending Approver User',
        related='pending_approver.user_id',
        related_sudo=True,
        store=True,
        readonly=True,
    )
    current_user_is_approver = fields.Boolean(
        string='Current User Is Approver',
        compute='_compute_current_user_is_approver',
        search='_search_staged_current_user_is_approver',
    )
    approbations_ids = fields.One2many(
        'hr.employee.manual.att.approbation',
        'manual_attandance_batches_tour_id',
        string='Approvals',
        readonly=True,
    )

    # Tour batches span several employees, so the company is taken from the
    # requesting manager. Stored so the search panel can count on it.
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='manager_id.company_id',
        store=True,
        index=True,
        readonly=True,
    )

    def _staged_request_label(self):
        return 'tour attendance batch request'

    def _staged_should_skip_supervisor_on_submit(self):
        """Tour batches cover multiple employees — skip per-employee supervisor chain."""
        return True

    def _staged_has_supervisor_chain(self):
        return False

    def _staged_get_employee(self):
        self.ensure_one()
        return self.manager_id

    def _staged_log_approbation(self, stage, sequence=10):
        self.ensure_one()
        self.env['hr.employee.manual.att.approbation'].create({
            'manual_attandance_batches_tour_id': self.id,
            'approver': self.env.uid,
            'sequence': sequence,
            'date': fields.Datetime.now(),
            'approval_stage': stage,
        })

    def _staged_next_approbation_sequence(self):
        self.ensure_one()
        last = self.approbations_ids.sorted('sequence', reverse=True)[:1]
        return (last.sequence + 1) if last else 1

    def _staged_final_validate(self):
        self._clear_staged_approval_on_validate()
        self._generate_attendance_lines()
        return super(HrManualAttendanceBatchesTour, self).action_validate()

    @api.depends('pending_approver', 'state', 'approval_stage')
    def _compute_current_user_is_approver(self):
        for tour in self:
            if tour.state == tour._staged_approval_confirm_state() and tour.approval_stage:
                tour.current_user_is_approver = tour._user_can_approve_staged()
            else:
                tour.current_user_is_approver = False

    def action_confirm(self):
        if self.filtered(lambda tour: tour.state != 'draft'):
            raise UserError(
                _('Tour attendance request must be in Draft state in order to confirm it.')
            )
        self.write({'state': 'confirm'})
        self._setup_staged_confirm()
        return True

    def action_approve(self):
        result = self._run_staged_action_approve()
        return result if isinstance(result, dict) else True

    def action_validate(self):
        self._clear_staged_approval_on_validate()
        return super(HrManualAttendanceBatchesTour, self).action_validate()

    def action_refuse(self):
        result = super(HrManualAttendanceBatchesTour, self).action_refuse()
        self._clear_staged_approval_on_validate()
        return result

    def action_draft(self):
        result = super(HrManualAttendanceBatchesTour, self).action_draft()
        self.sudo().write({'approval_stage': 'hr', 'pending_approver': False})
        return result
