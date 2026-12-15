# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.queue_job.tests.common import trap_jobs

from .test_send import TestSalaryJournalSendSlices


@tagged('post_install', '-at_install', 'zi_salary_journal_send')
class TestSalaryJournalPackage(TestSalaryJournalSendSlices):

    def setUp(self):
        super().setUp()
        self.Package = self.env['zi.salary.journal.package']
        self.finance_group = self.env.ref(
            'zi_salary_journal_send.group_zi_salary_journal_finance',
        )
        self.payroll_group = self.env.ref(
            'hr_payroll_community.group_hr_payroll_community_manager',
        )
        self.finance_user = self.env['res.users'].create({
            'name': 'SJ Finance',
            'login': 'sj_finance_test',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.finance_group.id,
            ])],
        })
        self.payroll_user = self.env['res.users'].create({
            'name': 'SJ Payroll',
            'login': 'sj_payroll_test',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.payroll_group.id,
            ])],
        })

    def _accrual(self, packages=None):
        packages = packages if packages is not None else self.Package.prepare_for_run(self.batch)
        return packages.filtered(lambda p: p.layout == 'accrual')[:1]

    def test_prepare_matches_wbl_jrv_shape(self):
        packages = self.Package.prepare_for_run(self.batch)
        self.assertTrue(packages)
        pkg = self._accrual(packages)
        self.assertEqual(pkg.state, 'draft')
        self.assertEqual(len(pkg.entry_ids), 2)
        admin = pkg.entry_ids.filtered(
            lambda e: e.structure_id == self.struct_admin
        )
        self.assertEqual(len(admin), 1)
        lines = admin.line_ids
        self.assertEqual(len(lines), 2)
        debit = lines.filtered(lambda l: l.debit > 0)
        credit = lines.filtered(lambda l: l.credit > 0)
        self.assertEqual(len(debit), 1)
        self.assertEqual(len(credit), 1)
        self.assertAlmostEqual(debit.debit, 50000.0)
        self.assertEqual(debit.partner_name, self.company.name)
        self.assertEqual(debit.account_code, '52170000-001')
        self.assertAlmostEqual(credit.credit, 50000.0)
        self.assertEqual(credit.account_code, '22410000-007')
        self.assertEqual(credit.id_card_no, 'SJ-ADM-1')

    def test_rebuild_wipes_and_regenerates(self):
        pkg = self._accrual()
        first_ids = set(pkg.entry_ids.ids)
        pkg.action_rebuild()
        self.assertEqual(pkg.state, 'draft')
        self.assertFalse(set(pkg.entry_ids.ids) & first_ids)
        self.assertEqual(len(pkg.entry_ids), 2)

    def test_approve_gates_send_and_finance_only(self):
        pkg = self._accrual()
        with self.assertRaises(UserError):
            pkg.action_send()
        pkg.action_submit()
        self.assertEqual(pkg.state, 'submitted')
        with self.assertRaises(UserError):
            pkg.with_user(self.payroll_user).action_approve()
        pkg.with_user(self.finance_user).action_approve()
        self.assertEqual(pkg.state, 'approved')
        with self.assertRaises(UserError):
            pkg.with_user(self.finance_user).action_send()

    def test_send_from_frozen_package_and_lock(self):
        pkg = self._accrual()
        pkg.action_submit()
        pkg.with_user(self.finance_user).action_approve()
        with trap_jobs() as trap:
            pkg.with_user(self.payroll_user).action_send()
            self.assertEqual(len(trap.enqueued_jobs), 2)
        entry = pkg.entry_ids[0]
        self.assertEqual(entry.send_outcome, 'pending')
        slice_dict = entry.to_slice_dict()
        with patch.object(
            type(self.env['s2s.bridge']),
            'call',
            return_value={
                'outcome': 'created',
                'move_name': 'JRV/2026/PKG1',
                'move_id': 9,
            },
        ):
            self.Send.job_send_slice(slice_dict, entry.id)
        self.assertEqual(entry.send_outcome, 'created')
        self.assertEqual(entry.erp_move_name, 'JRV/2026/PKG1')
        self.assertEqual(pkg.state, 'partial_sent')
        with self.assertRaises(UserError):
            pkg.action_rebuild()
        with self.assertRaises(UserError):
            pkg.action_send()
        other = pkg.entry_ids.filtered(lambda row: row.id != entry.id)[:1]
        with patch.object(
            type(self.env['s2s.bridge']),
            'call',
            return_value={
                'outcome': 'created',
                'move_name': 'JRV/2026/PKG2',
                'move_id': 10,
            },
        ):
            self.Send.job_send_slice(other.to_slice_dict(), other.id)
        self.assertEqual(pkg.state, 'sent')

    def test_rebuild_blocked_while_submitted(self):
        pkg = self._accrual()
        pkg.action_submit()
        with self.assertRaises(UserError):
            pkg.action_rebuild()

    def test_reset_to_draft_and_delete_draft(self):
        pkg = self._accrual()
        pkg.action_submit()
        pkg.action_reset_to_draft()
        self.assertEqual(pkg.state, 'draft')
        pkg.action_submit()
        pkg.with_user(self.finance_user).action_approve()
        pkg.action_reset_to_draft()
        self.assertEqual(pkg.state, 'draft')
        run = self.batch
        pkg.unlink()
        self.assertFalse(self.Package.search([
            ('payslip_run_id', '=', run.id),
            ('layout', '=', 'accrual'),
        ]))
        again = self._accrual(self.Package.prepare_for_run(run))
        self.assertEqual(again.state, 'draft')
        self.assertTrue(again.entry_ids)

    def test_sent_blocks_delete_and_reset(self):
        pkg = self._accrual()
        pkg.action_submit()
        pkg.with_user(self.finance_user).action_approve()
        pkg.write({'state': 'sent'})
        with self.assertRaises(UserError):
            pkg.action_reset_to_draft()
        with self.assertRaises(UserError):
            pkg.unlink()

    def test_batch_set_to_draft_blocked_while_packages_exist(self):
        packages = self.Package.prepare_for_run(self.batch)
        self.assertTrue(packages)
        with self.assertRaises(UserError) as err:
            self.batch.action_payslip_run()
        self.assertIn('journal packages', str(err.exception).lower())
        packages.filtered(lambda p: p.state == 'draft').unlink()
        remaining = self.Package.search([('payslip_run_id', '=', self.batch.id)])
        if remaining:
            # Leave non-draft alone — still blocks
            with self.assertRaises(UserError):
                self.batch.action_payslip_run()
        else:
            self.batch.action_payslip_run()
            self.assertEqual(self.batch.state, 'draft')

    def test_layout_config_drives_prepare(self):
        Config = self.env['zi.salary.journal.layout.config']
        Config.ensure_defaults(self.company)
        tds = Config.get_for_layout(self.company, 'tds')
        self.assertTrue(tds)
        self.assertEqual(tds.rule_code, 'TDS')
        tds.write({'active': False})
        layouts = Config.active_layouts(self.company)
        self.assertNotIn('tds', layouts)
        self.assertIn('accrual', layouts)
        tds.write({'active': True})
