# -*- coding: utf-8 -*-
#############################################################################

from odoo import api, fields, models


class HrPayslipRun(models.Model):
    """Extends hr.payslip.run to add period_id field"""
    _inherit = 'hr.payslip.run'

    period_id = fields.Many2one(
        'date.range',
        string='Period',
        domain=[('type_id.holiday_month', '=', True)],
        help="Select a monthly period. Dates will be automatically updated."
    )

    date_start = fields.Date(readonly=True)
    date_end = fields.Date(readonly=True)

    @api.onchange('period_id')
    def _onchange_period_id(self):
        """Update date_start and date_end when period_id changes"""
        if self.period_id:
            self.date_start = self.period_id.date_start
            self.date_end = self.period_id.date_end

    @api.model_create_multi
    def create(self, vals_list):
        """Set dates from period if period_id is provided"""
        for vals in vals_list:
            if vals.get('period_id'):
                period = self.env['date.range'].browse(vals['period_id'])
                vals['date_start'] = period.date_start
                vals['date_end'] = period.date_end
        return super().create(vals_list)

    def write(self, vals):
        """Update dates when period_id changes"""
        if vals.get('period_id'):
            period = self.env['date.range'].browse(vals['period_id'])
            vals['date_start'] = period.date_start
            vals['date_end'] = period.date_end
        return super().write(vals)
