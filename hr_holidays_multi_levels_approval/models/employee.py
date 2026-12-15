from odoo import models, fields, api


class HrEmployeeBase(models.AbstractModel):
    _inherit = 'hr.employee.base'

    holidays_approvers = fields.One2many('hr.employee.holidays.approver', 'employee', string='Approves chain')


class Employee(models.Model):
    _name = 'hr.employee'
    _inherit = 'hr.employee'

    holidays_approver_for_ids = fields.One2many(
        'hr.employee.holidays.approver',
        'approver',
        string='Employees requesting approval from me',
    )
    transfer_holidays_approvals_to = fields.Many2one('hr.employee', string='Transfer approval rights to',
                                                     groups="hr.group_hr_user")
    transfer_holidays_approvals_to_user = fields.Many2one('res.users', string='Transfer approval rights to user',
                                                          related='transfer_holidays_approvals_to.user_id',
                                                          related_sudo=True, store=True, readonly=True,
                                                          groups="hr.group_hr_user")

    def set_default_validation_chain(self):
        approval_hierarchy = self.env['ir.config_parameter'].sudo().get_param(
            'hr_holidays_multi_levels_approval.approval_hierarchy', 'organization')

        for employee in self:
            employee.holidays_approvers.unlink()

            approver = employee.parent_id
            sequence = 1

            if approval_hierarchy and approval_hierarchy == 'organization':
                while approver:
                    self.env['hr.employee.holidays.approver'].create({
                        'employee': employee.id,
                        'approver': approver.id,
                        'sequence': sequence
                    })
                    approver = approver.parent_id
                    sequence += 1

            if approval_hierarchy and approval_hierarchy == 'reporting':
                if approver:
                    self.env['hr.employee.holidays.approver'].create({
                        'employee': employee.id,
                        'approver': approver.id,
                        'sequence': sequence
                    })
                    sequence += 1

                if employee.coach_id:
                    self.env['hr.employee.holidays.approver'].create({
                        'employee': employee.id,
                        'approver': employee.coach_id.id,
                        'sequence': sequence
                    })
                    sequence += 1

    def _get_employee_manager(self):
        manager = []
        for emp in self:
            if emp.holidays_approvers:
                for holidays_approver in emp.holidays_approvers:
                    manager.append(holidays_approver.approver)
            return manager
