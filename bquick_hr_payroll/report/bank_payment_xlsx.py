from odoo import models
from io import BytesIO
import xlsxwriter
import base64

class BankPaymentXlsx(models.AbstractModel):
    _name = 'report.bquick_hr_payroll.bank_payment_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    _description = 'Bank Payment Excel Report'

    def generate_xlsx_report(self, workbook, data, objs):
        # Formats
        bold = workbook.add_format({'bold': True})
        border = workbook.add_format({'border': 1})
        border_bold = workbook.add_format({'bold': True, 'border': 1})
        wrap = workbook.add_format({'text_wrap': True, 'valign': 'top'})

        # Convert banks dict to list if needed
        banks = list(data.get('banks', {}).values()) if isinstance(data.get('banks'), dict) else data.get('banks', [])

        for bank in banks:
            sheet_name = bank.get('name', 'Bank')[:31]  # Excel sheet name limit
            sheet = workbook.add_worksheet(sheet_name)
            row = 0

            # Header Date
            sheet.write(row, 0, f"Date:- {data.get('date', '')}", bold)
            row += 2

            # Recipient
            sheet.write(row, 0, "To", bold); row += 1
            sheet.write(row, 0, "The Manager", bold); row += 1
            sheet.write(row, 0, bank.get('name', ''), bold); row += 1
            sheet.write(row, 0, bank.get('branch', ''), bold); row += 2

            # Subject
            sheet.write(row, 0, f"Sub : Transfer of Salary for the Month of {data.get('month_year', '')}.", bold)
            row += 2

            # Body
            amount = bank.get('total_amount', '0')
            amount_words = bank.get('amount_words', '')
            account_no = bank.get('account_no', '#')
            month_year = data.get('month_year', '')
            body_text = (
                f"Dear Sir,\n"
                f"Please debit our account number {account_no} as amount of taka {amount}/- "
                f"(In Word : {amount_words}) and transfer the salary for the month of {month_year} "
                "following employee salary account in your branch."
            )
            sheet.merge_range(row, 0, row, 3, body_text, wrap)
            row += 2

            # Table headers (with Amount (BDT) column)
            headers = ["SI No", "ID No.", "Name of Employees", "Payroll A/C Number", "Amount (BDT)"]
            for col, header in enumerate(headers):
                sheet.write(row, col, header, border_bold)
            row += 1

            # Employee rows
            employees = bank.get('employees', [])
            num_format = workbook.add_format({'border': 1, 'num_format': '#,##0'})
            for i, emp in enumerate(employees, 1):
                sheet.write(row, 0, i, border)
                sheet.write(row, 1, emp.get('id', ''), border)
                sheet.write(row, 2, emp.get('name', ''), border)
                sheet.write(row, 3, emp.get('account_no', ''), border)
                amount = emp.get('amount', 0)
                if amount > 0:
                    sheet.write(row, 4, amount, num_format)
                else:
                    sheet.write(row, 4, '', border)
                row += 1

            # Auto-adjust column widths based on content
            sheet.set_column(0, 0, 6)   # SI No
            sheet.set_column(1, 1, 10)  # ID No.
            sheet.set_column(2, 2, 25)  # Name of Employees
            sheet.set_column(3, 3, 20)  # Payroll A/C Number
            sheet.set_column(4, 4, 14)  # Amount (BDT)
