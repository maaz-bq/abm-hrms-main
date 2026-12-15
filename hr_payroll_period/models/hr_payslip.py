# -*- coding: utf-8 -*-
#############################################################################

from datetime import datetime, time
from odoo import api, fields, models, tools, _
import babel


class HrPayslip(models.Model):
    """Extends hr.payslip to add period_id field and update name generation"""
    _inherit = 'hr.payslip'

    period_id = fields.Many2one(
        'date.range',
        string='Period',
        domain=[('type_id.holiday_month', '=', True)],
        help="Select a monthly period. Dates will be automatically updated."
    )

    date_from = fields.Date(readonly=True)
    date_to = fields.Date(readonly=True)

    @api.onchange('period_id')
    def _onchange_period_id(self):
        """Update date_from and date_to when period_id changes"""
        if self.period_id:
            self.date_from = self.period_id.date_start
            self.date_to = self.period_id.date_end

    @api.onchange('employee_id', 'period_id', 'payslip_run_id')
    def onchange_employee(self):
        """Update payslip name to use period name when available"""
        # Call parent method first (sets name using month-year format)
        super().onchange_employee()
        
        # Override name with period name if available
        if self.employee_id:
            employee = self.employee_id
            
            # Priority: period_id > payslip_run_id.period_id > parent's month-year format
            period_name = None
            if self.period_id:
                period_name = self.period_id.name
            elif self.payslip_run_id and self.payslip_run_id.period_id:
                period_name = self.payslip_run_id.period_id.name
            
            if period_name:
                self.name = _('Salary Slip of %s for %s') % (employee.name, period_name)

    def onchange_employee_id(self, date_from, date_to, employee_id=False,
                             contract_id=False, period_id=False):
        """Extend to accept period_id and use period name in payslip name"""
        # Call parent method first
        res = super().onchange_employee_id(date_from, date_to, employee_id, contract_id)
        
        # Update name if period_id is provided
        if period_id and employee_id:
            period = self.env['date.range'].browse(period_id)
            employee = self.env['hr.employee'].browse(employee_id)
            if period.exists() and employee.exists():
                period_name = period.name
                res['value'].update({
                    'name': _('Salary Slip of %s for %s') % (employee.name, period_name),
                    'period_id': period_id,
                })
        
        return res

    @api.model_create_multi
    def create(self, vals_list):
        """Set dates from period if period_id is provided"""
        for vals in vals_list:
            if vals.get('period_id'):
                period = self.env['date.range'].browse(vals['period_id'])
                vals['date_from'] = period.date_start
                vals['date_to'] = period.date_end
        return super().create(vals_list)

    def write(self, vals):
        """Update dates when period_id changes"""
        if vals.get('period_id'):
            period = self.env['date.range'].browse(vals['period_id'])
            vals['date_from'] = period.date_start
            vals['date_to'] = period.date_end
        return super().write(vals)
