from uuid import uuid4

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestHrStagedApprovalBypassWizard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Wizard = cls.env['hr.staged.approval.bypass.wizard']
        cls.uid = uuid4().hex[:8]
        cls.hr_user = cls.env['res.users'].create({
            'name': f'staged.wizard.hr.{cls.uid}',
            'login': f'staged.wizard.hr.{cls.uid}',
            'email': f'staged.wizard.hr.{cls.uid}@example.com',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('hr_staged_approval.group_hr_approver').id,
            ])],
        })

    def test_wizard_closes_when_target_record_missing(self):
        wizard = self.Wizard.create({
            'res_model': 'hr.leave',
            'res_id': 999999999,
            'reason': 'Record no longer exists',
        })
        result = wizard.action_confirm()
        self.assertEqual(result, {'type': 'ir.actions.act_window_close'})

    def test_wizard_posts_note_without_attachments(self):
        employee = self.env['hr.employee'].create({
            'name': f'Wizard Employee {self.uid}',
            'company_id': self.env.company.id,
        })
        wizard = self.Wizard.create({
            'res_model': 'hr.employee',
            'res_id': employee.id,
            'reason': 'Bypass reason only',
        })
        wizard.action_confirm()

        note = employee.message_ids.filtered(
            lambda message: 'HR bypass: Bypass reason only' in (message.body or '')
        )
        self.assertTrue(note)
        self.assertFalse(note.attachment_ids)

    def test_wizard_posts_note_with_attachments(self):
        employee = self.env['hr.employee'].create({
            'name': f'Wizard Employee Attach {self.uid}',
            'company_id': self.env.company.id,
        })
        attachment = self.env['ir.attachment'].create({
            'name': 'wizard-evidence.pdf',
            'type': 'binary',
            'datas': 'dGVzdA==',
        })
        wizard = self.Wizard.create({
            'res_model': 'hr.employee',
            'res_id': employee.id,
            'reason': 'Bypass with file',
            'attachment_ids': [(6, 0, [attachment.id])],
        })
        wizard.action_confirm()

        note = employee.message_ids.filtered(
            lambda message: 'HR bypass: Bypass with file' in (message.body or '')
        )
        self.assertTrue(note)
        self.assertIn(attachment, note.attachment_ids)
