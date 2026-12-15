from odoo import api, fields, models


class InheritedHrPayslip(models.Model):
    """
    Inherit HR Payslip models and add onchange functionality on 
    employee_id
    """
    _inherit = "hr.payslip"

    remaining_loan = fields.Float(string='Remaining Loan', default=0.00, required=True)

    def action_compute_sheet(self):
        for rec in self:
            rec._update_other_input_loan_lines()
        
        super(InheritedHrPayslip, self).action_compute_sheet()

    def _update_other_input_loan_lines(self):
        if not self.employee_id:
            return

        # Total remaining loan (sudo: payslip users may not hold Loan Manager)
        emp_loan = self.env['hr.employee.loan'].sudo().search([
            ('employee_id', '=', self.employee_id.id),
            ('state', '=', 'disbursed')
        ])
        self.remaining_loan = sum(loan.remaining_loan_amount or 0.0 for loan in emp_loan)

        # Pending loan lines in payslip period
        loan_lines = self.env['hr.employee.loan.line'].sudo().search([
            ('employee_id', '=', self.employee_id.id),
            ('schedule_date', '>=', self.date_from),
            ('schedule_date', '<=', self.date_to),
            ('state', '=', 'pending')
        ])

        # Segregate dynamically by loan type
        loans_by_type = {}
        for line in loan_lines:
            if line.parent_id.state != 'disbursed':
                continue
            loan_type = line.parent_id.loan_type_id
            if not loan_type:
                continue
            loans_by_type.setdefault(loan_type, 0.0)
            loans_by_type[loan_type] += line.installment

        # Preserve non-loan input lines (e.g. FBONUS, ADVS); only replace lines for loan types we are adding
        loan_codes = [lt.code for lt in loans_by_type.keys()]
        keep_lines = self.input_line_ids.filtered(lambda l: l.code not in loan_codes)
        other_line_ids = keep_lines

        # Add one input line per loan type
        for loan_type, amount in loans_by_type.items():
            if amount > 0 and self.contract_id:
                other_line_ids += other_line_ids.new({
                    'name': loan_type.name,
                    'code': loan_type.code,
                    'amount': amount,
                    'contract_id': self.contract_id.id,
                })

        self.input_line_ids = other_line_ids

    def action_payslip_done(self):
        res = super(InheritedHrPayslip, self).action_payslip_done()
        for slip in self:
            loan_data = self.env['hr.employee.loan.line'].sudo().search([
                ('employee_id', '=', slip.employee_id.id),
                ('schedule_date', '>=', slip.date_from),
                ('schedule_date', '<=', slip.date_to),
                ('state', '=', 'pending'),
            ])
            for line_state in loan_data:
                if slip.contract_id.id and line_state.parent_id.state == 'disbursed':
                    line_state.write({'state': 'done'})
                    values = {}
                    if line_state.parent_id.check_pending_installment() is True:
                        values['state'] = 'closed'
                    if values:
                        line_state.parent_id.write(values)
        return res
