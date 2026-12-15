import math
from odoo import models, fields


class PayslipReportWizard(models.TransientModel):
    _name = "payslip.report.wizard"
    _description = "Payslip Report Wizard"

    def process_cash_salary_print(self):
        data = {'active_id': self.env.context.get('active_id'),
                'report_type': 'cash'
                }
        return self.env.ref('bquick_hr_payroll.action_report_individual_paslips').report_action(None, data=data)

    def process_payslip_summary_print(self):
        data = {'active_id': self.env.context.get('active_id'),
                'report_type': 'all'
                }
        return self.env.ref('bquick_hr_payroll.action_report_individual_paslips').report_action(None, data=data)

    def process_enhanced_monthly_salary_sheet_print(self):
        data = {'active_id': self.env.context.get('active_id'),
                'report_type': 'all'
                }
        return self.env.ref('bquick_hr_payroll.action_report_enhanced_monthly_salary_sheet').report_action(None, data=data)

    def process_monthly_salary_sheet_xlsx(self):
        data = {'active_id': self.env.context.get('active_id'),
                'report_type': 'all'
                }
        return self.env.ref('bquick_hr_payroll.action_report_monthly_salary_sheet_xlsx').report_action(None, data=data)

    def process_pf_report(self):
        data = {'active_id': self.env.context.get('active_id')}
        return self.env.ref('bquick_hr_payroll.action_provident_fund_unit_wise').report_action(None, data=data)

    def process_loan_deduction_print(self):
        data = {'active_id': self.env.context.get('active_id')}
        return self.env.ref('bquick_hr_payroll.action_monthly_loan_deduction').report_action(None, data=data)

    def process_bank_payment_xlsx(self):
        active_id = self.env.context.get('active_id')
        if not active_id:
            return

        payslip_batch = self.env['hr.payslip.run'].browse(active_id)
        bank_account_ids = payslip_batch.slip_ids.employee_id.bank_account_id

        data = {
            'date': fields.Date.today(),
            'month_year': payslip_batch.date_end.strftime('%B-%Y'),
            'banks': {}
        }

        # Prepare bank dicts
        for bank_id in bank_account_ids.bank_id:
            data['banks'][bank_id.id] = {
                'name': bank_id.name,
                'branch': bank_id.street,
                'account_no': '4038-11100000756',
                'total_amount': 0.0,
                'amount_words': 'sdfsdfsd',
                'employees': []
            }

        # Fill employees and calculate total
        for slip in payslip_batch.slip_ids:
            bank_acc = slip.employee_id.bank_account_id
            if not bank_acc:
                continue

            # Get BNET line amount (only when BNET exists and value > 0)
            bnet_amount = sum(math.ceil(line.total) for line in slip.line_ids.filtered(lambda l: l.code == 'BNET'))
            if bnet_amount < 0:
                bnet_amount = 0

            # Add employee info (include amount for "Amount (BDT)" column)
            bank_data = data['banks'][bank_acc.bank_id.id]
            bank_data['employees'].append({
                'id': slip.employee_id.identification_id,
                'name': slip.employee_id.name,
                'account_no': bank_acc.acc_number,
                'amount': bnet_amount,
            })

            # Sum total amount for this bank
            bank_data['total_amount'] += bnet_amount

        # Convert total_amount to formatted string and words
        for bank_id, bank_data in data['banks'].items():
            amount = bank_data['total_amount']

            if isinstance(amount, str):
                amount = float(amount.replace(',', ''))
                
            bank_data['total_amount'] = '{:,.0f}'.format(amount)
            bank_data['amount_words'] = self.env.company.currency_id.amount_to_text(amount)

        return self.env.ref('bquick_hr_payroll.action_report_bank_payment_xlsx').report_action(self, data=data)

    # def process_top_sheet_print(self):
    #     data = {}
    #     data['active_id'] = self.env.context.get('active_id')
    #     return self.env.ref('hr_payroll_top_sheet.action_report_top_sheets').report_action(None, data=data)
