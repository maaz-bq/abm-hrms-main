# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def _sync_user(self, user, employee_has_image=False):
        vals = super()._sync_user(user, employee_has_image)
        if not user:
            return vals
        # The operating unit fields default to the *acting* user's units, which
        # is wrong whenever the employee is derived from another user (the
        # "Create Employee" button, or picking a user on the employee form).
        # Read through sudo: the acting user may not be allowed to see the
        # units of the user they are creating the employee for.
        user_sudo = user.sudo()
        operating_units = (
            user_sudo.assigned_operating_unit_ids or user_sudo.default_operating_unit_id
        )
        vals["operating_unit_ids"] = [Command.set(operating_units.ids)]
        vals["default_operating_unit_id"] = user_sudo.default_operating_unit_id.id
        return vals
