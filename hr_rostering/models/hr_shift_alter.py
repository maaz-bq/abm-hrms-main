from odoo import models, fields,_,SUPERUSER_ID
from odoo import api
from odoo.exceptions import UserError, ValidationError


class HRShiftAlter(models.Model):
    _name = 'hr.shift.alter'
    _description = "HR Shift Alter"
    _inherit = ['mail.thread']
    _rec_name = 'employee_id'

    def _default_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    def _default_approver(self):
        employee = self._default_employee()
        if isinstance(employee, int):
            employee = self.env['hr.employee'].browse(employee)
        approvers = employee.sudo().holidays_approvers
        return approvers[0].approver.id if approvers else False

    employee_id = fields.Many2one('hr.employee', string="Employee", required=True, default=_default_employee, ondelete="cascade")
    department_id = fields.Many2one('hr.department', related='employee_id.department_id', string='Department', store=True, ondelete="cascade")
    alter_date = fields.Date(string='Alter Date', required=True)
    duty_start = fields.Datetime(string='Duty Start',required=True)
    duty_end = fields.Datetime(string='Duty End',required=True)
    is_included_ot = fields.Boolean(string='Is OT')
    my_menu_check = fields.Boolean(string='Check',readonly=True)
    ot_start = fields.Datetime(string='OT Start')
    ot_end = fields.Datetime(string='OT End')
    grace_time = fields.Float(string='Grace Time', default='1.5')
    user_id = fields.Many2one('res.users', string='User', related_sudo=True, store=True,
                              default=lambda self: self.env.uid, readonly=True, ondelete="cascade")

    pending_approver = fields.Many2one('hr.employee', string="Pending Approver", readonly=True,
                                       default=_default_approver)
    pending_approver_user = fields.Many2one('res.users', string='Pending approver user',
                                            related='pending_approver.user_id', related_sudo=True, store=True,
                                            readonly=True)
    current_user_is_approver = fields.Boolean(string='Current user is approver',
                                              compute='_compute_current_user_is_approver')
    approbations = fields.One2many('hr.employee.alter.approbation', 'alter_ids', string='Approvals', readonly=True)

    state = fields.Selection([
        ('draft', "Draft"),
        ('confirmed', "Confirmed"),
        ('approved', "Approved"),
        ('refuse', 'Refused'),
    ], default='draft')

    ####################################################
    # Business methods
    ####################################################

    @api.onchange('is_included_ot')
    def _onchange_is_included_ot(self):
        if not self.is_included_ot:
            self.ot_start = None
            self.ot_end = None

    @api.onchange('employee_id')
    def _onchange_employee(self):
        approvers = self.employee_id.sudo().holidays_approvers
        self.pending_approver = approvers[0].approver.id if approvers else False

    @api.depends(
        'pending_approver',
        'pending_approver.user_id',
        'pending_approver.transfer_holidays_approvals_to_user',
    )
    def _compute_current_user_is_approver(self):
        user = self.env.user
        for alter in self:
            pending = alter.pending_approver.sudo()
            alter.current_user_is_approver = bool(
                pending.user_id and pending.user_id.id == user.id
            ) or bool(
                pending.transfer_holidays_approvals_to_user
                and pending.transfer_holidays_approvals_to_user.id == user.id
            )

    def action_confirm(self):
        self.state = 'confirmed'

    def action_approve(self):
        for alter in self:
            is_last_approbation = False
            sequence = 0
            next_approver = None
            for approver in alter.employee_id.sudo().holidays_approvers:
                sequence = sequence + 1
                if alter.pending_approver.id == approver.approver.id:
                    if sequence == len(alter.employee_id.sudo().holidays_approvers):
                        is_last_approbation = True
                    else:
                        next_approver = alter.employee_id.sudo().holidays_approvers[sequence].approver
            if is_last_approbation:
                alter.action_validate()
            else:
                vals = {'state': 'confirmed'}
                if next_approver and next_approver.id:
                    vals['pending_approver'] = next_approver.id
                alter.write(vals)
                self.env['hr.employee.alter.approbation'].create({'alter_ids': alter.id, 'approver': self.env.uid, 'sequence': sequence, 'date': fields.Datetime.now()})

    def action_validate(self):
        for ot in self:
            ot.write({'state': 'approved'})

    def action_refuse(self):
        self.write({'state': 'refuse'})

    def action_draft(self):
        self.state = 'draft'

    def add_follower(self, employee_id):
        employee = self.env['hr.employee'].browse(employee_id)
        if employee.user_id:
            self.message_subscribe_users(user_ids=employee.user_id.ids)

    ####################################################
    # Override methods
    ####################################################

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('pending_approver') == 0:
                vals['pending_approver'] = False
            if vals.get('employee_id'):
                employee = self.env['hr.employee'].browse(vals['employee_id'])
                approvers = employee.sudo().holidays_approvers
                vals['pending_approver'] = approvers[0].approver.id if approvers else False
        res = super(HRShiftAlter, self).create(vals_list)
        # res._notify_approvers()
        return res

    def write(self, values):
        employee_id = values.get('employee_id')
        if employee_id:
            employee = self.env['hr.employee'].browse(employee_id)
            approvers = employee.sudo().holidays_approvers
            values['pending_approver'] = approvers[0].approver.id if approvers else False
        return super(HRShiftAlter, self).write(values)

    def unlink(self):
        for a in self:
            if a.state != 'draft':
                raise UserError(_('You can not delete this.'))
        return super(HRShiftAlter, self).unlink()

    ### mail notification
    def _notify_approvers(self):
        approvers = self.employee_id.sudo()._get_employee_manager()
        if not approvers:
            return True
        for approver in approvers:
            self.with_user(SUPERUSER_ID).add_follower(approver.id)
            if approver.with_user(SUPERUSER_ID).user_id:
                self.with_user(SUPERUSER_ID)._message_auto_subscribe_notify(
                    [approver.with_user(SUPERUSER_ID).user_id.partner_id.id])
        return True