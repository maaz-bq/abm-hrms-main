from odoo import models, fields, api


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    approval_hierarchy = fields.Selection(
        [('organization', 'Organization Hierarchy'),
         ('reporting', 'Reporting Manager & HR Manager')], string="Default Approval Hierarchy")

    @api.model
    def get_values(self):
        """get values from the fields"""
        res = super(ResConfigSettings, self).get_values()
        params = self.env['ir.config_parameter'].sudo().get_param
        approval_hierarchy = params('hr_holidays_multi_levels_approval.approval_hierarchy')
        res.update(
            approval_hierarchy=approval_hierarchy,
        )
        return res

    def set_values(self):
        """Set values in the fields"""
        super(ResConfigSettings, self).set_values()
        self.env['ir.config_parameter'].sudo().set_param(
            'hr_holidays_multi_levels_approval.approval_hierarchy', self.approval_hierarchy)


