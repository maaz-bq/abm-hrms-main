# -*- coding: utf-8 -*-
#############################################################################

from odoo import models, _
from odoo.exceptions import UserError


class HrPayslipEmployees(models.TransientModel):
    """Extend wizard to include period_id when generating payslips"""
    _inherit = 'hr.payslip.employees'

    def action_compute_sheet(self):
        """Extend to include period_id when generating payslips"""
        payslips = self.env['hr.payslip']
        [data] = self.read()
        active_id = self.env.context.get('active_id')
        period_id = False
        
        if active_id:
            # Read period_id from payslip_run
            [run_data] = self.env['hr.payslip.run'].browse(active_id).read(
                ['date_start', 'date_end', 'credit_note', 'period_id'])
            period_id = run_data.get('period_id') and run_data['period_id'][0]
        else:
            # Fallback: create empty dict if no active_id
            run_data = {}
        
        from_date = run_data.get('date_start')
        to_date = run_data.get('date_end')
        
        if not data['employee_ids']:
            raise UserError(
                _("You must select employee(s) to generate payslip(s)."))
        
        for employee in self.env['hr.employee'].browse(data['employee_ids']):
            # Pass period_id to onchange_employee_id
            slip_data = (
                self.env['hr.payslip'].onchange_employee_id(
                    from_date, to_date, employee.id, contract_id=False, period_id=period_id))
            
            res = {
                'employee_id': employee.id,
                'name': slip_data['value'].get('name'),
                'struct_id': slip_data['value'].get('struct_id'),
                'contract_id': slip_data['value'].get('contract_id'),
                'payslip_run_id': active_id,
                'period_id': period_id,  # Add period_id
                'input_line_ids': [(0, 0, x) for x in
                                   slip_data['value'].get('input_line_ids')],
                'worked_days_line_ids': [(0, 0, x) for x in
                                         slip_data['value'].get(
                                             'worked_days_line_ids')],
                'date_from': from_date,
                'date_to': to_date,
                'credit_note': run_data.get('credit_note'),
                'company_id': employee.company_id.id,
            }
            payslips += self.env['hr.payslip'].create(res)
        payslips.action_compute_sheet()
        return {'type': 'ir.actions.act_window_close'}
