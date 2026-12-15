# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_salary_journal_send.models.account_map import normalize_account_code


@tagged('post_install', '-at_install', 'zi_salary_journal_send')
class TestSalaryJournalAccountMap(TransactionCase):

    def setUp(self):
        super().setUp()
        # Prefer live HRMS masters on the duplicate DB when present.
        self.pay_rule = self.env['hr.salary.rule'].search(
            [('code', '=', 'PAY')], limit=1,
        )
        if not self.pay_rule:
            category = self.env['hr.salary.rule.category'].search([], limit=1)
            if not category:
                category = self.env['hr.salary.rule.category'].create({
                    'name': 'Payable',
                    'code': 'PAYABLE',
                })
            self.pay_rule = self.env['hr.salary.rule'].create({
                'name': 'Salary Payable',
                'code': 'PAY',
                'category_id': category.id,
                'sequence': 200,
                'amount_select': 'fix',
                'amount_fix': 0.0,
            })

        self.company = self.env['res.company'].search(
            [('name', 'ilike', 'Water Bird')], limit=1,
        )
        if not self.company:
            self.company = self.env['res.company'].create({'name': 'Water Birds Test'})

        Structure = self.env['hr.payroll.structure']
        self.struct_admin = Structure.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Administrative'),
        ], limit=1)
        self.struct_factory = Structure.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Factory'),
        ], limit=1)
        self.struct_project = Structure.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Project'),
        ], limit=1)
        if not self.struct_admin:
            self.struct_admin = Structure.create({
                'name': 'Administrative',
                'code': 'ADMIN-TEST',
                'company_id': self.company.id,
            })
        if not self.struct_factory:
            self.struct_factory = Structure.create({
                'name': 'Factory',
                'code': 'FACT-TEST',
                'company_id': self.company.id,
            })
        if not self.struct_project:
            self.struct_project = Structure.create({
                'name': 'Project',
                'code': 'PROJ-TEST',
                'company_id': self.company.id,
            })

        Location = self.env['hr.work.location']
        self.membrane = Location.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Membrane'),
            ('location_code', '!=', False),
        ], limit=1)
        if not self.membrane and 'location_code' in Location._fields:
            address = self.env['res.partner'].create({'name': 'Membrane address'})
            self.membrane = Location.create({
                'name': 'WBL Membrane Factory',
                'address_id': address.id,
                'company_id': self.company.id,
                'location_code': 'MEM-01',
            })

    def test_normalize_account_code(self):
        self.assertEqual(normalize_account_code(' 22410000.007 '), '22410000-007')
        self.assertEqual(
            self.env['zi.salary.journal.account.map'].normalize_code('52170000.001'),
            '52170000-001',
        )

    def test_create_normalizes_codes(self):
        row = self.env['zi.salary.journal.account.map'].create({
            'company_id': self.company.id,
            'structure_id': self.struct_admin.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'structure',
            'debit_account_code': '52170000.001',
            'credit_account_code': '22410000.007',
        })
        self.assertEqual(row.debit_account_code, '52170000-001')
        self.assertEqual(row.credit_account_code, '22410000-007')

    def test_location_code_required_for_exact_scope(self):
        with self.assertRaises(ValidationError):
            self.env['zi.salary.journal.account.map'].create({
                'company_id': self.company.id,
                'structure_id': self.struct_factory.id,
                'salary_rule_id': self.pay_rule.id,
                'location_scope': 'location_code',
                'debit_account_code': '53000000-093',
                'credit_account_code': '22410000-007',
            })

    def test_find_for_employee_prefers_exact_then_structure(self):
        Map = self.env['zi.salary.journal.account.map']
        Map.search([
            ('company_id', '=', self.company.id),
            ('structure_id', '=', self.struct_factory.id),
            ('salary_rule_id', '=', self.pay_rule.id),
        ]).unlink()
        default = Map.create({
            'company_id': self.company.id,
            'structure_id': self.struct_factory.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'structure',
            'debit_account_code': '53000000-035',
            'credit_account_code': '22410000-007',
        })
        membrane_code = (self.membrane.location_code if self.membrane else 'MEM-01')
        membrane = Map.create({
            'company_id': self.company.id,
            'structure_id': self.struct_factory.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'location_code',
            'location_code': membrane_code,
            'debit_account_code': '53000000-093',
            'credit_account_code': '22410000-007',
        })
        found_mem = Map.find_for_employee(
            self.company, self.struct_factory, self.pay_rule, membrane_code,
        )
        found_other = Map.find_for_employee(
            self.company, self.struct_factory, self.pay_rule, 'FAC-OTHER',
        )
        self.assertEqual(found_mem, membrane)
        self.assertEqual(found_other, default)

    def test_find_for_employee_prefers_department(self):
        Map = self.env['zi.salary.journal.account.map']
        Map.search([
            ('company_id', '=', self.company.id),
            ('structure_id', '=', self.struct_admin.id),
            ('salary_rule_id', '=', self.pay_rule.id),
        ]).unlink()
        default = Map.create({
            'company_id': self.company.id,
            'structure_id': self.struct_admin.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'structure',
            'debit_account_code': '5211103-001',
            'credit_account_code': '2220000-005',
        })
        sales = self.env['hr.department'].create({
            'name': 'Sales Office map test',
            'company_id': self.company.id,
        })
        sales_row = Map.create({
            'company_id': self.company.id,
            'structure_id': self.struct_admin.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'structure',
            'department_id': sales.id,
            'debit_account_code': '5231000-041',
            'credit_account_code': '2220000-005',
        })
        found_sales = Map.find_for_employee(
            self.company, self.struct_admin, self.pay_rule, 'AEL079',
            department=sales,
        )
        found_other = Map.find_for_employee(
            self.company, self.struct_admin, self.pay_rule, 'AEL079',
        )
        self.assertEqual(found_sales, sales_row)
        self.assertEqual(found_other, default)

    def test_find_project_each_work_location(self):
        Map = self.env['zi.salary.journal.account.map']
        Map.search([
            ('company_id', '=', self.company.id),
            ('structure_id', '=', self.struct_project.id),
            ('salary_rule_id', '=', self.pay_rule.id),
        ]).unlink()
        project = Map.create({
            'company_id': self.company.id,
            'structure_id': self.struct_project.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'each_work_location',
            'debit_account_code': '51120000-002',
            'credit_account_code': '22410000-007',
            'set_expense_location': True,
        })
        found = Map.find_for_employee(
            self.company, self.struct_project, self.pay_rule, 'SITE-A',
        )
        self.assertEqual(found, project)
        self.assertTrue(found.set_expense_location)
        empty = Map.find_for_employee(
            self.company, self.struct_project, self.pay_rule, '',
        )
        self.assertFalse(empty)

    def test_ensure_accrual_defaults(self):
        Structure = self.env['hr.payroll.structure']
        if not Structure.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Sales'),
        ], limit=1):
            Structure.create({
                'name': 'Sales & MKT',
                'code': 'MKT-TEST',
                'company_id': self.company.id,
            })
        if not Structure.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Electro'),
        ], limit=1):
            Structure.create({
                'name': 'Electro Mechanical',
                'code': 'EM-TEST',
                'company_id': self.company.id,
            })
        # Clear prior maps for a clean count on this company.
        self.env['zi.salary.journal.account.map'].search([
            ('company_id', '=', self.company.id),
        ]).unlink()
        created = self.env['zi.salary.journal.account.map.defaults'].ensure_defaults(
            self.company,
        )
        # Admin, MKT, Factory default, Membrane (if code), EM, Project
        self.assertGreaterEqual(len(created), 5)
        again = self.env['zi.salary.journal.account.map.defaults'].ensure_defaults(
            self.company,
        )
        self.assertEqual(len(again), 0)
        factory_default = self.env['zi.salary.journal.account.map'].search([
            ('company_id', '=', self.company.id),
            ('structure_id', '=', self.struct_factory.id),
            ('location_scope', '=', 'structure'),
        ])
        self.assertEqual(factory_default.debit_account_code, '53000000-035')
        project = self.env['zi.salary.journal.account.map'].search([
            ('company_id', '=', self.company.id),
            ('structure_id', '=', self.struct_project.id),
            ('location_scope', '=', 'each_work_location'),
        ])
        self.assertTrue(project)
        self.assertTrue(project.set_expense_location)

    def test_load_defaults_wizard_idempotent(self):
        wiz = self.env['zi.salary.journal.load.defaults'].create({
            'company_ids': [(6, 0, self.company.ids)],
        })
        # First run may create rows; second must report zeros via re-call
        self.env['zi.salary.journal.account.map'].search([
            ('company_id', '=', self.company.id),
        ]).unlink()
        self.env['zi.salary.journal.layout.config'].search([
            ('company_id', '=', self.company.id),
        ]).unlink()
        self.env['zi.salary.journal.bank.map'].search([
            ('company_id', '=', self.company.id),
        ]).unlink()
        wiz.action_load()
        map_n = self.env['zi.salary.journal.account.map'].search_count([
            ('company_id', '=', self.company.id),
        ])
        layout_n = self.env['zi.salary.journal.layout.config'].search_count([
            ('company_id', '=', self.company.id),
        ])
        self.assertGreater(map_n, 0)
        self.assertEqual(layout_n, 7)
        wiz.action_load()
        self.assertEqual(
            self.env['zi.salary.journal.account.map'].search_count([
                ('company_id', '=', self.company.id),
            ]),
            map_n,
        )
        self.assertEqual(
            self.env['zi.salary.journal.layout.config'].search_count([
                ('company_id', '=', self.company.id),
            ]),
            layout_n,
        )

    def test_ael_defaults_use_ael_chart(self):
        company = self.env['res.company'].create({
            'name': 'ABM Engineering Defaults',
        })
        Structure = self.env['hr.payroll.structure']
        structs = {}
        for name in ('Factory', 'Administrative', 'Sales & MKT'):
            structs[name] = Structure.create({
                'name': name,
                'code': 'AEL-%s' % name[:3],
                'company_id': company.id,
            })
        Department = self.env['hr.department']
        sales = Department.create({
            'name': 'Sales Office AEL',
            'company_id': company.id,
        })
        factory_admin = Department.create({
            'name': 'Administration Factory AEL',
            'company_id': company.id,
        })
        jahangir = self.env['hr.employee'].create({
            'name': 'Jahangir Alam',
            'identification_id': '1013',
            'company_id': company.id,
        })
        Map = self.env['zi.salary.journal.account.map']
        created = self.env['zi.salary.journal.account.map.defaults'].ensure_defaults(
            company,
        )
        self.assertEqual(len(created), 6)
        self.assertEqual(
            self.env['zi.salary.journal.account.map.defaults'].ensure_defaults(company),
            Map.browse(),
        )
        office = Map.search([
            ('company_id', '=', company.id),
            ('structure_id', '=', structs['Administrative'].id),
            ('department_id', '=', False),
            ('employee_id', '=', False),
        ])
        self.assertEqual(office.debit_account_code, '5211103-001')
        self.assertEqual(office.credit_account_code, '2220000-005')
        self.assertEqual(office.journal_code, 'JRVR1')
        self.assertEqual(Map.search([
            ('company_id', '=', company.id),
            ('department_id', '=', sales.id),
        ]).debit_account_code, '5231000-041')
        self.assertEqual(Map.search([
            ('company_id', '=', company.id),
            ('department_id', '=', factory_admin.id),
        ]).debit_account_code, '5114000-015')
        self.assertEqual(Map.search([
            ('company_id', '=', company.id),
            ('employee_id', '=', jahangir.id),
        ]).debit_account_code, '5114000-015')

        layouts = self.env['zi.salary.journal.layout.config'].ensure_defaults(company)
        self.assertEqual(len(layouts), 7)
        cnet = self.env['zi.salary.journal.layout.config'].get_for_layout(company, 'cnet')
        self.assertEqual(cnet.journal_code, 'CPVR1')
        self.assertTrue(cnet.stamp_separate)
        self.assertEqual(cnet.stamp_journal_code, 'JRVR1')
        self.assertFalse(cnet.cash_by_employee)
        self.assertFalse(cnet.one_cash_voucher)
        self.assertEqual(company.zi_sj_cash_account_code, '1221000-001')
        cash = self.env['zi.salary.journal.cash.map'].ensure_defaults(company)
        self.assertEqual(cash.location_code, 'AEL006')
        self.assertEqual(cash.account_code, '1221000-002')
        self.assertFalse(
            self.env['zi.salary.journal.cash.map'].ensure_defaults(company),
        )

    def test_gdl_defaults_use_gdl_chart(self):
        company = self.env['res.company'].create({
            'name': 'Green Dot Defaults',
        })
        Structure = self.env['hr.payroll.structure']
        structs = {}
        for name in ('Administrative', 'Factory', 'Sales & MKT', 'Project'):
            structs[name] = Structure.create({
                'name': 'Salary Structure - %s' % name,
                'code': 'GDL-%s' % name[:3],
                'company_id': company.id,
            })
        Bank = self.env['res.bank']
        shahjalal = Bank.create({'name': 'Shahjalal GDL Test'})
        dbbl = Bank.create({'name': 'Dutch Bangla GDL Test'})
        arafah = Bank.create({'name': 'Al-Arafah GDL Test'})

        Map = self.env['zi.salary.journal.account.map']
        created = self.env['zi.salary.journal.account.map.defaults'].ensure_defaults(
            company,
        )
        self.assertEqual(len(created), 4)
        self.assertEqual(
            self.env['zi.salary.journal.account.map.defaults'].ensure_defaults(company),
            Map.browse(),
        )
        office = Map.search([
            ('company_id', '=', company.id),
            ('structure_id', '=', structs['Administrative'].id),
        ])
        self.assertEqual(office.debit_account_code, '52113000-017')
        self.assertEqual(office.credit_account_code, '21420000-001')
        self.assertEqual(office.journal_code, 'JRV')
        self.assertEqual(Map.search([
            ('company_id', '=', company.id),
            ('structure_id', '=', structs['Sales & MKT'].id),
        ]).debit_account_code, '52220000-001')
        self.assertEqual(Map.search([
            ('company_id', '=', company.id),
            ('structure_id', '=', structs['Factory'].id),
        ]).debit_account_code, '51140000-034')
        project = Map.search([
            ('company_id', '=', company.id),
            ('structure_id', '=', structs['Project'].id),
        ])
        self.assertEqual(project.debit_account_code, '51120000-022')
        self.assertEqual(project.location_scope, 'each_work_location')
        self.assertTrue(project.set_expense_location)

        layouts = self.env['zi.salary.journal.layout.config'].ensure_defaults(company)
        self.assertEqual(len(layouts), 6)
        self.assertFalse(self.env['zi.salary.journal.layout.config'].get_for_layout(
            company, 'advance',
        ))
        self.assertEqual(
            self.env['zi.salary.journal.layout.config'].ensure_defaults(company),
            self.env['zi.salary.journal.layout.config'].browse(),
        )
        loan = self.env['zi.salary.journal.layout.config'].get_for_layout(company, 'loan')
        self.assertEqual(loan.credit_account_code, '12500000-120')
        self.assertEqual(loan.journal_code, 'JRV')
        pf_company = self.env['zi.salary.journal.layout.config'].get_for_layout(
            company, 'pf_company',
        )
        self.assertEqual(pf_company.debit_account_code, '52310000-036')
        self.assertEqual(pf_company.credit_account_code, '21430000-021')
        self.assertTrue(pf_company.drop_fraction)
        self.assertTrue(pf_company.post_reverse)
        pf_employee = self.env['zi.salary.journal.layout.config'].get_for_layout(
            company, 'pf_employee',
        )
        self.assertTrue(pf_employee.post_reverse)
        cnet = self.env['zi.salary.journal.layout.config'].get_for_layout(company, 'cnet')
        self.assertEqual(cnet.journal_code, 'CPV')
        self.assertTrue(cnet.stamp_separate)
        self.assertEqual(cnet.stamp_journal_code, 'JRV')
        self.assertEqual(cnet.stamp_account_code, '12221000-007')
        self.assertFalse(cnet.cash_by_employee)
        self.assertTrue(cnet.one_cash_voucher)
        self.assertEqual(company.zi_sj_cash_account_code, '12221000-003')
        bnet = self.env['zi.salary.journal.layout.config'].get_for_layout(company, 'bnet')
        self.assertEqual(bnet.journal_code, 'BPV')

        banks = self.env['zi.salary.journal.bank.map'].ensure_defaults(company)
        self.assertTrue(banks)
        self.assertEqual(
            self.env['zi.salary.journal.bank.map'].find_account_code(company, shahjalal),
            '12210000-036',
        )
        self.assertEqual(
            self.env['zi.salary.journal.bank.map'].find_account_code(company, dbbl),
            '12210000-013',
        )
        self.assertEqual(
            self.env['zi.salary.journal.bank.map'].find_account_code(company, arafah),
            '12210000-022',
        )
        self.assertFalse(
            self.env['zi.salary.journal.bank.map'].ensure_defaults(company),
        )

        cash = self.env['zi.salary.journal.cash.map'].ensure_defaults(company)
        self.assertEqual(len(cash), 12)
        self.assertEqual(
            self.env['zi.salary.journal.cash.map'].find_account_code(company, 'WBL001'),
            '12221000-006',
        )
        self.assertEqual(
            self.env['zi.salary.journal.cash.map'].find_account_code(company, 'GDL195'),
            '12210000-033',
        )
        self.assertEqual(
            self.env['zi.salary.journal.cash.map'].find_account_code(company, 'GDL002'),
            '12221000-001',
        )
        self.assertEqual(
            self.env['zi.salary.journal.cash.map'].find_account_code(company, 'GDL184'),
            '12221000-009',
        )
        self.assertEqual(
            self.env['zi.salary.journal.cash.map'].find_account_code(company, 'GDL384'),
            '12221000-010',
        )
        self.assertEqual(
            self.env['zi.salary.journal.cash.map'].find_account_code(company, 'GDL032'),
            '12210000-032',
        )
        self.assertFalse(
            self.env['zi.salary.journal.cash.map'].find_account_code(company, 'GDL006'),
        )
        self.assertFalse(
            self.env['zi.salary.journal.cash.map'].ensure_defaults(company),
        )
