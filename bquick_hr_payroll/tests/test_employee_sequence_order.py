from odoo import fields
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestEmployeeSequenceOrder(TransactionCase):

    def test_search_follows_employee_sequence(self):
        Employee = self.env['hr.employee']
        second = Employee.create({
            'name': 'Sequence Order B',
            'employee_sequence': 2,
        })
        first = Employee.create({
            'name': 'Sequence Order A',
            'employee_sequence': 1,
        })
        ordered = Employee.search([
            ('id', 'in', (first | second).ids),
        ])
        self.assertEqual(ordered.ids, [first.id, second.id])

    def test_payslip_follows_employee_sequence(self):
        contract = self.env['hr.contract'].search([
            ('employee_id', '!=', False),
            ('state', '=', 'open'),
        ], limit=1)
        if not contract:
            self.skipTest('No open contract for payslip order test')
        employee = contract.employee_id
        other = self.env['hr.employee'].search(
            [('id', '!=', employee.id), ('contract_ids.state', '=', 'open')],
            limit=1,
        )
        if not other:
            self.skipTest('Need two employees with open contracts')
        employee.write({'employee_sequence': 2})
        other.write({'employee_sequence': 1})
        date_from = fields.Date.today().replace(day=1)
        date_to = fields.Date.today()
        slip_high = self.env['hr.payslip'].create({
            'name': 'Order test high',
            'employee_id': employee.id,
            'contract_id': contract.id,
            'date_from': date_from,
            'date_to': date_to,
        })
        contract_other = other.contract_ids.filtered(lambda c: c.state == 'open')[:1]
        slip_low = self.env['hr.payslip'].create({
            'name': 'Order test low',
            'employee_id': other.id,
            'contract_id': contract_other.id,
            'date_from': date_from,
            'date_to': date_to,
        })
        ordered = self.env['hr.payslip'].search([
            ('id', 'in', (slip_high | slip_low).ids),
        ])
        self.assertEqual(ordered.ids, [slip_low.id, slip_high.id])
