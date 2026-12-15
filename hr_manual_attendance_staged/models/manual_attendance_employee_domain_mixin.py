from odoo import api, fields, models


class HrManualAttendanceEmployeeDomainMixin(models.AbstractModel):
    _name = 'hr.manual.attendance.employee.domain.mixin'
    _description = 'Employee picker domain for manual attendance'

    employee_id = fields.Many2one(
        domain=lambda self: self._get_manual_attendance_employee_domain(),
    )

    @api.model
    def _get_manual_attendance_employee_domain(self):
        """Officers: supervised employees + self. Managers: all in allowed companies."""
        user = self.env.user
        domain = [
            ('active', '=', True),
            ('company_id', 'in', self.env.companies.ids),
        ]
        if user.has_group('hr_attendance.group_hr_attendance_manager'):
            return domain
        if user.is_staged_approver():
            return domain
        if user.has_group('hr_attendance.group_hr_attendance_officer'):
            return domain + [
                '|',
                ('user_id', '=', user.id),
                ('holidays_approvers.approver.user_id', '=', user.id),
            ]
        return domain + [('user_id', '=', user.id)]
