# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class HREmployeeAppraisalConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    appraisal_default_value_percentage = fields.Float(
        string='Default Value for Appraisal (%)',
        digits='Payroll',
        related='company_id.appraisal_default_value_percentage',
        readonly=False,
        help="Default percentage value for new appraisal lines (e.g. 10 for 10%).",
    )

    def set_values(self):
        super(HREmployeeAppraisalConfigSettings, self).set_values()
        # The related field automatically syncs to company, but we also save to config_parameter for consistency
        self.env['ir.config_parameter'].sudo().set_param(
            'hr_employee_appraisal.appraisal_default_value_percentage',
            self.appraisal_default_value_percentage or 0.0
        )


class ResCompany(models.Model):
    _inherit = 'res.company'

    appraisal_default_value_percentage = fields.Float(
        string='Default Value for Appraisal (%)',
        digits='Payroll',
        help="Default percentage value for new appraisal lines (e.g. 10 for 10%).",
    )
