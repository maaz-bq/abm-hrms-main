# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.queue_job.tests.common import trap_jobs


@tagged('post_install', '-at_install', 'zi_salary_journal_send')
class TestSalaryJournalSendSlices(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Send = self.env['zi.salary.journal.send']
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

        Instance = self.env['s2s.instance']
        self.peer = Instance.search([('code', '=', 'WBL')], limit=1)
        if not self.peer:
            self.peer = Instance.create({
                'name': 'Water Birds',
                'code': 'WBL',
                'domain': 'http://127.0.0.1:8089',
            })
        if not self.company.s2s_instance_id:
            self.company.s2s_instance_id = self.peer
        outbound = self.env['s2s.outbound'].search([
            ('instance_id', '=', self.peer.id),
        ], limit=1)
        if outbound:
            outbound.sudo().with_context(s2s_password_confirmed=True).write({
                'active': True,
            })
        else:
            self.env['s2s.outbound'].create({
                'instance_id': self.peer.id,
                'token_input': 'test-token-sj',
                'active': True,
            })

        Structure = self.env['hr.payroll.structure']
        self.struct_admin = Structure.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Administrative'),
        ], limit=1)
        self.struct_project = Structure.search([
            ('company_id', '=', self.company.id),
            ('name', 'ilike', 'Project'),
        ], limit=1)
        if not self.struct_admin:
            self.struct_admin = Structure.create({
                'name': 'Administrative',
                'code': 'ADMIN-SJ',
                'company_id': self.company.id,
            })
        if not self.struct_project:
            self.struct_project = Structure.create({
                'name': 'Project',
                'code': 'PROJ-SJ',
                'company_id': self.company.id,
            })

        Location = self.env['hr.work.location']
        address = self.env['res.partner'].create({'name': 'Loc addr'})
        self.loc_hq = Location.create({
            'name': 'HQ',
            'address_id': address.id,
            'company_id': self.company.id,
            'location_code': 'HQ-01',
        })
        self.loc_site = Location.create({
            'name': 'Site A',
            'address_id': address.id,
            'company_id': self.company.id,
            'location_code': 'SITE-A',
        })

        Map = self.env['zi.salary.journal.account.map']
        Map.search([
            ('company_id', '=', self.company.id),
            ('salary_rule_id', '=', self.pay_rule.id),
        ]).unlink()
        self.map_admin = Map.create({
            'company_id': self.company.id,
            'structure_id': self.struct_admin.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'structure',
            'debit_account_code': '52170000-001',
            'credit_account_code': '22410000-007',
        })
        self.map_project = Map.create({
            'company_id': self.company.id,
            'structure_id': self.struct_project.id,
            'salary_rule_id': self.pay_rule.id,
            'location_scope': 'each_work_location',
            'debit_account_code': '51120000-002',
            'credit_account_code': '22410000-007',
            'set_expense_location': True,
        })

        self.emp_admin = self._employee('Admin Emp', 'SJ-ADM-1', self.loc_hq)
        self.emp_site = self._employee('Site Emp', 'SJ-SITE-1', self.loc_site)

        self.batch = self.env['hr.payslip.run'].create({
            'name': 'SJ_Test_Batch',
            'date_start': '2026-06-26',
            'date_end': '2026-07-25',
        })
        self.slip_admin = self._payslip(self.emp_admin, self.struct_admin, 50000)
        self.slip_site = self._payslip(self.emp_site, self.struct_project, 30000)
        self.slip_admin.payslip_run_id = self.batch
        self.slip_site.payslip_run_id = self.batch
        self.batch.write({'state': 'confirm'})

    def _employee(self, name, card, location):
        return self.env['hr.employee'].create({
            'name': name,
            'identification_id': card,
            'company_id': self.company.id,
            'work_location_id': location.id,
        })

    def _payslip(self, employee, structure, pay_amount):
        contract = self.env['hr.contract'].search([
            ('employee_id', '=', employee.id),
            ('state', '=', 'open'),
        ], limit=1)
        if not contract:
            contract = self.env['hr.contract'].create({
                'name': 'Contract %s' % employee.name,
                'employee_id': employee.id,
                'company_id': self.company.id,
                'wage': pay_amount,
                'state': 'open',
                'struct_id': structure.id,
                'date_start': '2026-01-01',
            })
        slip = self.env['hr.payslip'].create({
            'name': 'Slip %s' % employee.name,
            'employee_id': employee.id,
            'company_id': self.company.id,
            'struct_id': structure.id,
            'contract_id': contract.id,
            'date_from': '2026-06-26',
            'date_to': '2026-07-25',
        })
        self.env['hr.payslip.line'].create({
            'slip_id': slip.id,
            'salary_rule_id': self.pay_rule.id,
            'name': 'Salary Payable',
            'code': 'PAY',
            'category_id': self.pay_rule.category_id.id,
            'sequence': 200,
            'amount': pay_amount,
            'quantity': 1.0,
            'rate': 100.0,
            'employee_id': employee.id,
            'contract_id': contract.id,
        })
        slip.write({'state': 'done'})
        return slip

    def test_gates_require_computed_and_single_company(self):
        empty = self.env['hr.payslip'].create({
            'name': 'Empty',
            'employee_id': self.emp_admin.id,
            'company_id': self.company.id,
            'struct_id': self.struct_admin.id,
            'contract_id': self.slip_admin.contract_id.id,
            'date_from': '2026-06-26',
            'date_to': '2026-07-25',
            'payslip_run_id': self.batch.id,
            'state': 'done',
        })
        with self.assertRaises(UserError) as err:
            self.Send.get_sendable_payslips(payslip_run=self.batch)
        self.assertIn('computed', str(err.exception).lower())
        empty.unlink()

        with self.assertRaises(UserError) as err:
            self.slip_admin.payslip_run_id = False
            self.Send.get_sendable_payslips(payslips=self.slip_admin)
        self.assertIn('batch', str(err.exception).lower())
        self.slip_admin.payslip_run_id = self.batch
        with self.assertRaises(UserError) as err:
            self.env['zi.salary.journal.package'].prepare_for_payslip(self.slip_admin)
        self.assertIn('batch', str(err.exception).lower())

    def test_gates_require_confirmed(self):
        self.slip_admin.write({'state': 'draft'})
        with self.assertRaises(UserError) as err:
            self.Send.get_sendable_payslips(payslip_run=self.batch)
        self.assertIn('confirmed', str(err.exception).lower())
        self.slip_admin.write({'state': 'done'})
        self.batch.write({'state': 'draft'})
        with self.assertRaises(UserError) as err:
            self.Send.get_sendable_payslips(payslip_run=self.batch)
        self.assertIn('confirm the payslip batch', str(err.exception).lower())
        self.batch.write({'state': 'confirm'})
        self.Send.get_sendable_payslips(payslip_run=self.batch)

    def test_build_slices_splits_admin_and_project_site(self):
        slices = self.Send.build_slices(payslip_run=self.batch)
        self.assertEqual(len(slices), 2)
        by_struct = {s['structure_id']: s for s in slices}
        admin = by_struct[self.struct_admin.id]
        project = by_struct[self.struct_project.id]
        self.assertEqual(admin['location_code'], '')
        self.assertEqual(admin['total'], 50000)
        self.assertFalse(admin['set_expense_location'])
        self.assertEqual(project['location_code'], 'SITE-A')
        self.assertEqual(project['total'], 30000)
        self.assertTrue(project['set_expense_location'])
        self.assertIn('run:%s' % self.batch.id, admin['idempotency_key'])
        self.assertEqual(admin['date'], '2026-07-31')
        payload = self.Send.payload_for_slice(project)
        self.assertEqual(payload['expense_location_code'], 'SITE-A')
        self.assertEqual(payload['employees'][0]['id_card_no'], 'SJ-SITE-1')
        self.loc_site.write({'name': 'Site A (GDL228)'})
        slices = self.Send.build_slices(payslip_run=self.batch)
        project = {s['structure_id']: s for s in slices}[self.struct_project.id]
        self.assertEqual(project['location_code'], 'SITE-A')
        self.assertEqual(project['expense_location_code'], 'GDL228')
        payload = self.Send.payload_for_slice(project)
        self.assertEqual(payload['expense_location_code'], 'GDL228')

    def _rule(self, code, name):
        rule = self.env['hr.salary.rule'].search([('code', '=', code)], limit=1)
        if rule:
            return rule
        return self.env['hr.salary.rule'].create({
            'name': name,
            'code': code,
            'category_id': self.pay_rule.category_id.id,
            'sequence': 210,
            'amount_select': 'fix',
            'amount_fix': 0.0,
        })

    def _payslip_line(self, slip, rule, amount):
        self.env['hr.payslip.line'].create({
            'slip_id': slip.id,
            'salary_rule_id': rule.id,
            'name': rule.name,
            'code': rule.code,
            'category_id': rule.category_id.id,
            'sequence': rule.sequence,
            'amount': amount,
            'quantity': 1.0,
            'rate': 100.0,
            'employee_id': slip.employee_id.id,
            'contract_id': slip.contract_id.id,
        })

    def test_deduction_journal_amounts_are_positive(self):
        """Negative payslip totals become positive debit/credit magnitudes."""
        loan = self._rule('LOAN', 'Loan')
        pf = self._rule('PF', 'PF')
        cnet = self._rule('CNET', 'Cash net')
        stamp = self._rule('STMP', 'Revenue stamp')
        self._payslip_line(self.slip_admin, loan, -1500)
        self._payslip_line(self.slip_admin, pf, -189.8)
        self._payslip_line(self.slip_admin, cnet, -1000)
        self._payslip_line(self.slip_site, cnet, 4000)
        self._payslip_line(self.slip_admin, stamp, -10)
        Config = self.env['zi.salary.journal.layout.config']
        Config.ensure_defaults(self.company)

        loan_slices = self.Send.build_layout_slices('loan', payslip_run=self.batch)
        self.assertEqual(len(loan_slices), 1)
        self.assertEqual(loan_slices[0]['total'], 1500)
        self.assertEqual(loan_slices[0]['employees'][0]['amount'], 1500)

        pf_rows = self.Send._collect_rule_rows(
            self.slip_admin, 'PF', drop_fraction=True,
        )
        self.assertEqual(pf_rows[0]['amount'], 190.0)

        cnet_slices = self.Send.build_layout_slices('cnet', payslip_run=self.batch)
        self.assertEqual(len(cnet_slices), 1)
        self.assertEqual(cnet_slices[0]['total'], 5000)
        self.assertEqual(cnet_slices[0]['stamp_total'], 10)
        amounts = sorted(row['amount'] for row in cnet_slices[0]['employees'])
        self.assertEqual(amounts, [1000, 4000])
        stamps = {
            row['amount']: row['stamp'] for row in cnet_slices[0]['employees']
        }
        self.assertEqual(stamps[1000], 10)
        self.assertEqual(stamps[4000], 0)

    def test_cash_net_voucher_groups(self):
        """Grouped locations share one cash voucher; the rest share another."""
        cnet = self._rule('CNET', 'Cash net')
        address = self.env['res.partner'].create({'name': 'Other addr'})
        loc_other = self.env['hr.work.location'].create({
            'name': 'Other',
            'address_id': address.id,
            'company_id': self.company.id,
            'location_code': 'OTHER-01',
        })
        emp_other = self._employee('Other Emp', 'SJ-OTH-1', loc_other)
        slip_other = self._payslip(emp_other, self.struct_admin, 20000)
        slip_other.payslip_run_id = self.batch
        self._payslip_line(self.slip_admin, cnet, -1000)
        self._payslip_line(self.slip_site, cnet, 4000)
        self._payslip_line(slip_other, cnet, 700)

        Config = self.env['zi.salary.journal.layout.config']
        Config.ensure_defaults(self.company)
        Config.get_for_layout(self.company, 'cnet').write({'stamp_separate': True})
        head_office = '12221000-003'
        self.company.zi_sj_cash_account_code = head_office
        CashMap = self.env['zi.salary.journal.cash.map']
        CashMap.search([('company_id', '=', self.company.id)]).unlink()
        CashMap.create([
            {
                'company_id': self.company.id,
                'location_code': 'HQ-01',
                'account_code': '12221000-901',
            },
            {
                'company_id': self.company.id,
                'location_code': 'SITE-A',
                'account_code': head_office,
                'voucher_group': 'GDL228-GDL004',
            },
        ])

        slices = self.Send.build_layout_slices('cnet', payslip_run=self.batch)
        self.assertEqual(len(slices), 2)
        by_group = {s['location_code']: s for s in slices}
        grouped = by_group['GDL228-GDL004']
        rest = by_group['']
        self.assertEqual(grouped['total'], 4000)
        self.assertEqual(grouped['cash_account_code'], head_office)
        self.assertEqual(
            [r['id_card_no'] for r in grouped['employees']], ['SJ-SITE-1'],
        )
        self.assertNotIn('cash_account_code', grouped['employees'][0])
        self.assertEqual(rest['total'], 1700)
        self.assertEqual(rest['cash_account_code'], '')
        self.assertEqual(
            {r['id_card_no']: r['cash_account_code'] for r in rest['employees']},
            {'SJ-ADM-1': '12221000-901', 'SJ-OTH-1': head_office},
        )
        self.assertNotEqual(grouped['idempotency_key'], rest['idempotency_key'])

        payload = self.Send.payload_for_slice(rest)
        self.assertEqual(
            {e['id_card_no']: e['cash_account_code'] for e in payload['employees']},
            {'SJ-ADM-1': '12221000-901', 'SJ-OTH-1': head_office},
        )

        self.env['zi.salary.journal.package'].prepare_for_run(self.batch)
        entries = self.env['zi.salary.journal.entry'].search([
            ('package_id.payslip_run_id', '=', self.batch.id),
            ('package_id.layout', '=', 'cnet'),
        ])
        self.assertEqual(len(entries), 2)
        rest_entry = entries.filtered(lambda e: not e.location_code)
        cash_lines = rest_entry.line_ids.filtered(lambda l: l.credit)
        self.assertEqual(
            {l.account_code: l.credit for l in cash_lines},
            {'12221000-901': 1000, head_office: 700},
        )
        frozen = rest_entry.to_slice_dict()
        self.assertEqual(
            {r['id_card_no']: r['cash_account_code'] for r in frozen['employees']},
            {'SJ-ADM-1': '12221000-901', 'SJ-OTH-1': head_office},
        )

    def test_gdl_cash_net_one_cpv_plus_stamp(self):
        """Green Dot merges voucher-group CPVs into one CPV; stamp stays JRV."""
        gdl = self.env['res.company'].search(
            [('name', 'ilike', 'Green Dot')], limit=1,
        )
        if not gdl:
            gdl = self.env['res.company'].create({'name': 'Green Dot Limited'})
        peer = self.env['s2s.instance'].search([('code', '=', 'GDL')], limit=1)
        if not peer:
            peer = self.env['s2s.instance'].create({
                'name': 'Green Dot',
                'code': 'GDL',
                'domain': 'http://127.0.0.1:8090',
            })
        gdl.s2s_instance_id = peer
        outbound = self.env['s2s.outbound'].search([
            ('instance_id', '=', peer.id),
        ], limit=1)
        if outbound:
            outbound.sudo().with_context(s2s_password_confirmed=True).write({
                'active': True,
            })
        else:
            self.env['s2s.outbound'].create({
                'instance_id': peer.id,
                'token_input': 'test-token-gdl-cnet',
                'active': True,
            })

        cnet = self._rule('CNET', 'Cash net')
        stamp = self._rule('STMP', 'Revenue stamp')
        address = self.env['res.partner'].create({'name': 'GDL addr'})
        loc_hq = self.env['hr.work.location'].create({
            'name': 'GDL HQ',
            'address_id': address.id,
            'company_id': gdl.id,
            'location_code': 'HQ-01',
        })
        loc_site = self.env['hr.work.location'].create({
            'name': 'GDL Site',
            'address_id': address.id,
            'company_id': gdl.id,
            'location_code': 'SITE-A',
        })
        emp_hq = self._employee('GDL HQ Emp', 'GDL-HQ-1', loc_hq)
        emp_site = self._employee('GDL Site Emp', 'GDL-SITE-1', loc_site)
        emp_hq.company_id = gdl
        emp_site.company_id = gdl
        batch = self.env['hr.payslip.run'].create({
            'name': 'GDL cnet consolidate',
            'date_start': self.batch.date_start,
            'date_end': self.batch.date_end,
        })
        # Create slips on GDL company (helpers default to WBL self.company).
        slip_hq = self._payslip(emp_hq, self.struct_admin, 20000)
        slip_site = self._payslip(emp_site, self.struct_admin, 20000)
        (slip_hq | slip_site).write({'company_id': gdl.id, 'payslip_run_id': batch.id})
        self._payslip_line(slip_hq, cnet, 1000)
        self._payslip_line(slip_site, cnet, 4000)
        self._payslip_line(slip_hq, stamp, -10)
        batch.write({'state': 'confirm'})

        Config = self.env['zi.salary.journal.layout.config']
        Config.ensure_defaults(gdl)
        Config.get_for_layout(gdl, 'cnet').write({
            'stamp_separate': True,
            'one_cash_voucher': True,
        })
        head_office = '12221000-003'
        gdl.zi_sj_cash_account_code = head_office
        CashMap = self.env['zi.salary.journal.cash.map']
        CashMap.search([('company_id', '=', gdl.id)]).unlink()
        CashMap.create([
            {
                'company_id': gdl.id,
                'location_code': 'HQ-01',
                'account_code': '12221000-901',
            },
            {
                'company_id': gdl.id,
                'location_code': 'SITE-A',
                'account_code': head_office,
                'voucher_group': 'GDL228-GDL004',
            },
        ])

        slices = self.Send.build_layout_slices('cnet', payslip_run=batch)
        self.assertEqual(len(slices), 2)
        by_loc = {s['location_code']: s for s in slices}
        self.assertIn('', by_loc)
        self.assertIn('stamp', by_loc)
        self.assertEqual(by_loc['']['total'], 5000)
        self.assertEqual(by_loc['']['journal_code'], 'CPV')
        self.assertEqual(by_loc['stamp']['journal_code'], 'JRV')
        self.assertEqual(
            {r['id_card_no']: r.get('cash_account_code') for r in by_loc['']['employees']},
            {'GDL-HQ-1': '12221000-901', 'GDL-SITE-1': head_office},
        )

    def test_pf_post_reverse_adds_second_slice(self):
        """PF packages carry forward + reverse when post_reverse is on."""
        pf = self._rule('PF', 'PF')
        self._payslip_line(self.slip_admin, pf, -500)
        Config = self.env['zi.salary.journal.layout.config']
        Config.ensure_defaults(self.company)
        emp_cfg = Config.get_for_layout(self.company, 'pf_employee')
        co_cfg = Config.get_for_layout(self.company, 'pf_company')
        emp_cfg.post_reverse = True
        co_cfg.post_reverse = True

        emp_slices = self.Send.build_layout_slices(
            'pf_employee', payslip_run=self.batch,
        )
        self.assertEqual(len(emp_slices), 2)
        self.assertFalse(emp_slices[0]['is_reverse'])
        self.assertTrue(emp_slices[1]['is_reverse'])
        self.assertTrue(emp_slices[1]['idempotency_key'].endswith('|reverse'))
        self.assertIn('PF Loan Account', emp_slices[1]['narration'])
        self.assertIn('Employee Portion', emp_slices[1]['narration'])
        self.assertEqual(
            emp_slices[0]['debit_account_code'],
            emp_slices[1]['debit_account_code'],
        )
        payload = self.Send.payload_for_slice(emp_slices[1])
        self.assertTrue(payload['reverse'])

        co_slices = self.Send.build_layout_slices(
            'pf_company', payslip_run=self.batch,
        )
        self.assertEqual(len(co_slices), 2)
        self.assertIn('Company Portion', co_slices[1]['narration'])

        self.env['zi.salary.journal.package'].prepare_for_run(self.batch)
        pkg = self.env['zi.salary.journal.package'].search([
            ('payslip_run_id', '=', self.batch.id),
            ('layout', '=', 'pf_employee'),
        ], limit=1)
        self.assertEqual(len(pkg.entry_ids), 2)
        rev = pkg.entry_ids.filtered('is_reverse')
        self.assertEqual(len(rev), 1)
        # Same accounts: first line credits accrued, second debits PF payable.
        debit_code = emp_cfg.debit_account_code
        credit_code = emp_cfg.credit_account_code
        left = rev.line_ids.filtered(lambda l: l.account_code == debit_code)[:1]
        right = rev.line_ids.filtered(lambda l: l.account_code == credit_code)[:1]
        self.assertAlmostEqual(left.credit, 500.0)
        self.assertAlmostEqual(right.debit, 500.0)

    def test_zero_pay_skipped(self):
        self.slip_admin.line_ids.write({'amount': 0.0})
        slices = self.Send.build_slices(payslip_run=self.batch)
        self.assertEqual(len(slices), 1)
        self.assertEqual(slices[0]['structure_id'], self.struct_project.id)

    def test_enqueue_and_job_writes_entry_outcome(self):
        packages = self.env['zi.salary.journal.package'].prepare_for_run(self.batch)
        pkg = packages.filtered(lambda p: p.layout == 'accrual')[:1]
        pkg.action_submit()
        self.env.user.groups_id = [(4, self.env.ref(
            'zi_salary_journal_send.group_zi_salary_journal_finance'
        ).id)]
        pkg.action_approve()
        with trap_jobs() as trap:
            jobs = self.Send.enqueue_package_entries(pkg, pkg.entry_ids)
            self.assertEqual(len(jobs), 2)
            self.assertEqual(len(trap.enqueued_jobs), 2)
        self.assertTrue(all(e.send_outcome == 'pending' for e in pkg.entry_ids))

        entry = pkg.entry_ids[0]
        slice_dict = entry.to_slice_dict()
        with patch.object(
            type(self.env['s2s.bridge']),
            'call',
            return_value={'outcome': 'created', 'move_name': 'JRV/2026/TEST1', 'move_id': 1},
        ), patch.object(
            type(self.env['bus.bus']),
            '_sendone',
        ) as notify:
            result = self.Send.job_send_slice(slice_dict, entry.id)
        self.assertEqual(result['outcome'], 'created')
        self.assertTrue(notify.called)
        payload = notify.call_args[0][2]
        self.assertEqual(payload['type'], 'success')
        self.assertFalse(payload['sticky'])
        self.assertEqual(payload['autocloseDelay'], 5000)
        self.assertIn('JRV/2026/TEST1', payload['message'])
        self.assertEqual(entry.send_outcome, 'created')
        self.assertEqual(entry.erp_move_name, 'JRV/2026/TEST1')
        self.assertEqual(pkg.state, 'partial_sent')

    def test_send_failed_marks_stuck_partial_sent_package_sent(self):
        packages = self.env['zi.salary.journal.package'].prepare_for_run(self.batch)
        pkg = packages.filtered(lambda p: p.layout == 'accrual')[:1]
        pkg.action_submit()
        self.env.user.groups_id = [(4, self.env.ref(
            'zi_salary_journal_send.group_zi_salary_journal_finance'
        ).id)]
        pkg.action_approve()
        self.assertGreater(len(pkg.entry_ids), 1)
        pkg.entry_ids.write({'send_outcome': 'created'})
        pkg.state = 'partial_sent'

        with trap_jobs() as trap:
            pkg.action_send_failed()
            self.assertFalse(trap.enqueued_jobs)
        self.assertEqual(pkg.state, 'sent')

        pkg.state = 'partial_sent'
        pkg.entry_ids[0].send_outcome = 'pending'
        with self.assertRaises(UserError):
            pkg.action_send_failed()
        self.assertEqual(pkg.state, 'partial_sent')

    def _accrual_row(self, line_mode):
        return self.env['zi.salary.journal.layout.config'].create({
            'company_id': self.company.id,
            'layout': 'accrual',
            'rule_code': 'PAY',
            'journal_code': 'JRV',
            'line_mode': line_mode,
        })

    def test_accrual_one_voucher_follows_layout_configuration(self):
        Config = self.env['zi.salary.journal.layout.config']
        Config.search([
            ('company_id', '=', self.company.id), ('layout', '=', 'accrual'),
        ]).unlink()
        split = self.Send.build_layout_slices('accrual', payslip_run=self.batch)
        self.assertEqual(len(split), 2)
        self.assertNotIn('accrual', Config.active_layouts(self.company)[1:])

        row = self._accrual_row('accrual')
        self.assertEqual(
            len(self.Send.build_layout_slices('accrual', payslip_run=self.batch)), 2,
        )

        row.line_mode = 'accrual_consolidated'
        merged = self.Send.build_layout_slices('accrual', payslip_run=self.batch)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]['line_mode'], 'accrual_consolidated')
        self.assertEqual(len(merged[0]['debits']), 2)
        self.assertEqual(Config.active_layouts(self.company).count('accrual'), 1)

        row.active = False
        self.assertEqual(
            len(self.Send.build_layout_slices('accrual', payslip_run=self.batch)), 2,
        )

    def test_accrual_row_rejects_wrong_line_mode(self):
        Config = self.env['zi.salary.journal.layout.config']
        Config.search([
            ('company_id', '=', self.company.id),
            ('layout', 'in', ('accrual', 'advance')),
        ]).unlink()
        with self.assertRaises(ValidationError):
            self._accrual_row('employee_both')
        with self.assertRaises(ValidationError):
            Config.create({
                'company_id': self.company.id,
                'layout': 'advance',
                'rule_code': 'ADVS',
                'journal_code': 'JRV',
                'line_mode': 'accrual_consolidated',
                'debit_account_code': '22410000-007',
            })
        with self.assertRaises(ValidationError):
            Config.create({
                'company_id': self.company.id,
                'layout': 'advance',
                'rule_code': 'ADVS',
                'journal_code': 'JRV',
                'line_mode': 'employee_both',
            })

    def test_consolidate_accrual_slices(self):
        base = {
            'peer': 'GDL',
            'payslip_run_id': 73,
            'period_start': '2026-09-26',
            'period_end': '2026-10-25',
            'date': '2026-10-31',
            'rule_code': 'PAY',
            'credit_account_code': '21420000-001',
            'batch_label': 'GDL_OCT_2026',
            'company_id': self.company.id,
        }
        slices = [
            dict(base, **{
                'structure_id': 1,
                'structure_name': 'Admin',
                'location_code': '',
                'debit_account_code': '52113000-017',
                'set_expense_location': False,
                'total': 100.0,
                'employees': [{'id_card_no': 'A1', 'amount': 100.0, 'label': 'A1'}],
                'narration': 'admin',
            }),
            dict(base, **{
                'structure_id': 9,
                'structure_name': 'Project',
                'location_code': 'GDL017',
                'debit_account_code': '51120000-022',
                'set_expense_location': True,
                'expense_location_code': 'GDL017',
                'total': 50.0,
                'employees': [{'id_card_no': 'B1', 'amount': 50.0, 'label': 'B1'}],
                'narration': 'site',
            }),
        ]
        merged = self.Send.consolidate_accrual_slices(slices)
        self.assertEqual(len(merged), 1)
        one = merged[0]
        self.assertEqual(one['line_mode'], 'accrual_consolidated')
        self.assertEqual(len(one['debits']), 2)
        self.assertEqual(len(one['employees']), 2)
        self.assertEqual(one['total'], 150.0)
        self.assertIn('consolidated', one['idempotency_key'])
        payload = self.Send.payload_for_slice(one)
        self.assertEqual(payload['line_mode'], 'accrual_consolidated')
        self.assertEqual(len(payload['debits']), 2)
        self.assertEqual(len(one['debits'][0]['employees']), 1)
        self.assertEqual(len(one['debits'][1]['employees']), 1)
        self.assertEqual(payload['debits'][0]['employees'][0]['id_card_no'], 'A1')
