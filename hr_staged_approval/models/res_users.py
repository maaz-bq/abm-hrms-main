from odoo import api, models


STAGED_APPROVER_GROUPS = (
    'hr_staged_approval.group_hr_approver',
    'hr_staged_approval.group_audit_approver',
    'hr_staged_approval.group_head_hr_approver',
)


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def is_staged_approver(self):
        user = self.env.user
        return any(user.has_group(group) for group in STAGED_APPROVER_GROUPS)
