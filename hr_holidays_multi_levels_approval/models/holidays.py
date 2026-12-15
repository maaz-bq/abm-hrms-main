import logging

from odoo import models, fields, api, _
from odoo.exceptions import AccessError

_logger = logging.getLogger(__name__)


class Holidays(models.Model):
    _name = "hr.leave"
    _inherit = "hr.leave"

    def _default_employee(self):
        return self.env.context.get('default_employee_id') or self.env['hr.employee'].search(
            [('user_id', '=', self.env.uid)], limit=1)

    def _resolve_employee_id_for_user(self):
        """Return employee id for self-service leave even with company/OU mismatch."""
        ctx_employee = self.env.context.get('default_employee_id')
        if ctx_employee:
            return ctx_employee
        employee = self.env.user.employee_id
        if employee:
            return employee.id
        employee = self.env['hr.employee'].sudo().search(
            [('user_id', '=', self.env.uid)], limit=1
        )
        return employee.id if employee else False

    @api.model
    def default_get(self, fields_list):
        defaults = super().default_get(fields_list)
        if 'employee_id' in fields_list and not defaults.get('employee_id'):
            employee_id = self._resolve_employee_id_for_user()
            if employee_id:
                defaults['employee_id'] = employee_id
        return defaults

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('employee_id'):
                employee_id = self._resolve_employee_id_for_user()
                if employee_id:
                    vals['employee_id'] = employee_id
        return super().create(vals_list)

    def _default_approver(self):
        employee = self._default_employee()
        if employee.holidays_approvers:
            return employee.holidays_approvers[0].approver.id

    pending_approver = fields.Many2one('hr.employee', string="Pending Approver", readonly=True,
                                       default=_default_approver)
    pending_approver_user = fields.Many2one('res.users', string='Pending approver user',
                                            related='pending_approver.user_id', related_sudo=True, store=True,
                                            readonly=True)
    current_user_is_approver = fields.Boolean(string='Current user is approver',
                                              compute='_compute_current_user_is_approver')
    approbations = fields.One2many('hr.employee.holidays.approbation', 'holidays', string='Approvals', readonly=True)
    pending_transfered_approver_user = fields.Many2one('res.users', string='Pending transfered approver user',
                                                       compute="_compute_pending_transfered_approver_user",
                                                       search='_search_pending_transfered_approver_user')
    state = fields.Selection([
        ('draft', 'To Submit'),
        ('confirm', 'To Approve'),
        ('refuse', 'Refused'),
        ('validate1', 'Second Approval'),
        ('validate', 'Approved')
    ], string='Status', default='draft', store=True, tracking=True, copy=False, readonly=False,
        help="The status is set to 'To Submit', when a time off request is created." +
             "\nThe status is 'To Approve', when time off request is confirmed by user." +
             "\nThe status is 'Refused', when time off request is refused by manager." +
             "\nThe status is 'Approved', when time off request is approved by manager.")

    def _compute_state(self):
        for leave in self:
            leave.state = 'draft'

    def write(self, vals):
        # res = super(Holidays, self).write(vals)
        for record in self:
            if 'pending_approver' in vals and record.pending_approver.sudo().user_id.id == self.env.user.id:
                # Add a message to Planned Activities
                record.message_post(
                    body=_('Your %(leave_type)s Time off request approved by %(user)s', leave_type=record.holiday_status_id.display_name, user=record.pending_approver.name),
                    partner_ids=record.employee_id.user_id.partner_id.ids)
        return super(Holidays, self).write(vals)

    # def activity_update(self):
    #     to_clean, to_do = self.env['hr.leave'], self.env['hr.leave']
    #     for holiday in self:
    #         if holiday.state == 'draft':
    #             to_clean |= holiday
    #         elif holiday.pending_approver.id == self.env.user.id and holiday.state == 'confirm':
    #             note = _(
    #                 '%(leave_type)s Time off request approved by %(user)s',
    #                 leave_type=holiday.holiday_status_id.name,
    #                 user=holiday.pending_approver.name,
    #             )
    #             holiday.activity_schedule(
    #                 'hr_holidays.mail_act_leave_approval',
    #                 note=note,
    #                 user_id=holiday.sudo()._get_responsible_for_approval().id or self.env.user.id)
    #         elif holiday.state == 'validate':
    #             to_do |= holiday
    #         elif holiday.state == 'refuse':
    #             to_clean |= holiday
    #     if to_clean:
    #         to_clean.activity_unlink(['hr_holidays.mail_act_leave_approval', 'hr_holidays.mail_act_leave_second_approval'])
    #     if to_do:
    #         to_do.activity_feedback(['hr_holidays.mail_act_leave_approval', 'hr_holidays.mail_act_leave_second_approval'])

    def _check_approval_update(self, state):
        # Odoo 18 treats state=confirm as a reset; skip that for draft submissions.
        if state == 'confirm':
            self = self.filtered(lambda holiday: holiday.state != 'draft')
            if not self:
                return
        return super()._check_approval_update(state)

    def action_draft(self):
        if not self.env.user.has_group('hr_holidays.group_hr_holidays_manager'):
            raise AccessError(_('Only a Time Off Manager can reset a leave request to draft.'))
        to_reset = self.filtered(lambda leave: leave.state != 'draft')
        if not to_reset:
            return True
        to_reset.approbations.unlink()
        to_reset.write({
            'state': 'draft',
            'pending_approver': False,
            'first_approver_id': False,
            'second_approver_id': False,
        })
        return True

    def action_confirm(self):
        # Change state from 'draft' to 'confirm'
        self.write({'state': 'confirm'})
        for holiday in self:
            approvers = holiday.employee_id.sudo().holidays_approvers
            if approvers:
                holiday.pending_approver = approvers[0].approver.id

    def action_approve(self):
        for holiday in self:
            is_last_approbation = False
            sequence = 0
            next_approver = None
            for approver in holiday.employee_id.sudo().holidays_approvers:
                sequence = sequence + 1
                if holiday.pending_approver.id == approver.approver.id:
                    if sequence == len(holiday.employee_id.sudo().holidays_approvers):
                        is_last_approbation = True
                    else:
                        next_approver = holiday.employee_id.sudo().holidays_approvers[sequence].approver
            if is_last_approbation:
                holiday.action_validate()
            else:
                if next_approver is not None:
                    holiday.sudo().write({'state': 'confirm', 'pending_approver': next_approver.id})
                else:
                    holiday.write({'state': 'confirm'})
                self.env['hr.employee.holidays.approbation'].create(
                    {'holidays': holiday.id, 'approver': self.env.uid, 'sequence': sequence,
                     'date': fields.Datetime.now()})

    def action_validate(self, check_state=True):
        self.write({'pending_approver': None})
        if not self.env.context.get('skip_holidays_approbation_log'):
            for holiday in self:
                self.env['hr.employee.holidays.approbation'].create(
                    {'holidays': holiday.id, 'approver': self.env.uid, 'date': fields.Datetime.now()})
        return super(Holidays, self).action_validate(check_state)

    def _compute_current_user_is_approver(self):
        user = self.env.user
        for holiday in self:
            pending = holiday.pending_approver.sudo()
            holiday.current_user_is_approver = bool(
                pending.user_id and pending.user_id.id == user.id
            ) or bool(
                pending.transfer_holidays_approvals_to_user
                and pending.transfer_holidays_approvals_to_user.id == user.id
            )

    @api.onchange('employee_id')
    def _onchange_employee(self):
        employee = self.employee_id.sudo()
        if employee and employee.holidays_approvers:
            self.pending_approver = employee.holidays_approvers[0].approver.id
        else:
            self.pending_approver = False

    def _compute_pending_transfered_approver_user(self):
        self.pending_transfered_approver_user = self.pending_approver.sudo().transfer_holidays_approvals_to_user

    def _search_pending_transfered_approver_user(self, operator, value):
        replaced_employees = self.env['hr.employee'].sudo().search(
            [('transfer_holidays_approvals_to_user', operator, value)])
        employees_ids = []
        for employee in replaced_employees:
            employees_ids.append(employee.id)
        return [('pending_approver', 'in', employees_ids)]
