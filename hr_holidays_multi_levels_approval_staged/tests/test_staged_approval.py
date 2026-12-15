from datetime import date, timedelta
from uuid import uuid4

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestStagedLeaveApproval(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Leave = cls.env['hr.leave']
        cls.ApproverLine = cls.env['hr.employee.holidays.approver']
        cls.uid = uuid4().hex[:8]

        cls.leave_type = cls.env['hr.leave.type'].create({
            'name': f'Staged Test Leave {cls.uid}',
            'requires_allocation': 'no',
            'leave_validation_type': 'manager',
        })

        cls.leave_year_type = cls.env['date.range.type'].create({
            'name': f'Holiday Year {cls.uid}',
            'holiday_year': True,
        })
        today = date.today()
        cls.leave_year = cls.env['date.range'].create({
            'name': f'Leave Year {today.year} {cls.uid}',
            'type_id': cls.leave_year_type.id,
            'date_start': date(today.year, 1, 1),
            'date_end': date(today.year, 12, 31),
        })

        cls.company = cls.env.company

        cls.employee_user = cls._create_user(f'staged.leave.employee.{cls.uid}')
        cls.supervisor_user = cls._create_user(f'staged.leave.supervisor.{cls.uid}')
        cls.supervisor2_user = cls._create_user(f'staged.leave.supervisor2.{cls.uid}')
        cls.hr_user = cls._create_user(f'staged.leave.hr.{cls.uid}')
        cls.audit_user = cls._create_user(f'staged.leave.audit.{cls.uid}')
        cls.hohr_user = cls._create_user(f'staged.leave.hohr.{cls.uid}')
        cls.outsider_user = cls._create_user(f'staged.leave.outsider.{cls.uid}')

        cls.employee = cls._create_employee('Leave Employee', cls.employee_user)
        cls.supervisor = cls._create_employee('Supervisor One', cls.supervisor_user)
        cls.supervisor2 = cls._create_employee('Supervisor Two', cls.supervisor2_user)

        cls.hr_user.groups_id = [(4, cls.env.ref(
            'hr_staged_approval.group_hr_approver'
        ).id)]
        cls.audit_user.groups_id = [(4, cls.env.ref(
            'hr_staged_approval.group_audit_approver'
        ).id)]
        cls.hohr_user.groups_id = [(4, cls.env.ref(
            'hr_staged_approval.group_head_hr_approver'
        ).id)]

    @classmethod
    def _create_user(cls, login):
        return cls.env['res.users'].create({
            'name': login,
            'login': login,
            'email': f'{login}@example.com',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('hr_holidays.group_hr_holidays_user').id,
            ])],
        })

    @classmethod
    def _create_employee(cls, name, user):
        return cls.env['hr.employee'].create({
            'name': name,
            'company_id': cls.company.id,
            'user_id': user.id,
        })

    def _set_supervisor_chain(self, *approvers):
        self.employee.holidays_approvers.unlink()
        for sequence, approver in enumerate(approvers, start=1):
            self.ApproverLine.create({
                'employee': self.employee.id,
                'approver': approver.id,
                'sequence': sequence,
            })

    def _create_leave(self, day_offset=14):
        leave_day = date.today() + timedelta(days=day_offset)
        return self.Leave.create({
            'name': 'Staged leave test',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'request_date_from': leave_day,
            'request_date_to': leave_day,
            'leave_year_id': self.leave_year.id,
        })

    def _confirm_leave(self, leave):
        leave.with_user(self.employee_user).action_confirm()

    def _confirm_hr_bypass(self, record, user, reason='Bypass remaining supervisors', attachment_ids=None):
        result = record.with_user(user).action_approve()
        self.assertIsInstance(result, dict)
        wizard = self.env['hr.staged.approval.bypass.wizard'].with_user(user).create({
            'res_model': record._name,
            'res_id': record.id,
            'reason': reason,
            'attachment_ids': [(6, 0, attachment_ids or [])],
        })
        wizard.action_confirm()

    def _approve_through_hohr(self, record):
        result = record.with_user(self.hr_user).action_approve()
        if isinstance(result, dict):
            self._confirm_hr_bypass(record, self.hr_user)
        else:
            self.assertEqual(record.approval_stage, 'audit')
        record.with_user(self.audit_user).action_approve()
        record.with_user(self.hohr_user).action_approve()

    def test_employee_can_submit_today_leave(self):
        """Employees must submit same-day draft leaves without officer rights."""
        plain_user = self._create_user(f'staged.leave.plain.{self.uid}')
        plain_user.groups_id = [(6, 0, [self.env.ref('base.group_user').id])]
        employee = self._create_employee('Plain Employee', plain_user)
        self._set_supervisor_chain(self.supervisor)
        self.ApproverLine.create({
            'employee': employee.id,
            'approver': self.supervisor.id,
            'sequence': 1,
        })

        leave = self.Leave.create({
            'name': 'Same-day leave',
            'employee_id': employee.id,
            'holiday_status_id': self.leave_type.id,
            'request_date_from': date.today(),
            'request_date_to': date.today(),
            'leave_year_id': self.leave_year.id,
        })
        self.assertEqual(leave.state, 'draft')

        leave.with_user(plain_user).action_confirm()
        self.assertEqual(leave.state, 'confirm')
        self.assertEqual(leave.pending_approver, self.supervisor)

    def test_officer_employee_domain_supervised_and_self(self):
        self._set_supervisor_chain(self.supervisor)
        outsider = self._create_employee('Outsider Employee', self.outsider_user)
        domain = self.Leave.with_user(self.supervisor_user)._get_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertIn(self.supervisor, selectable)
        self.assertNotIn(outsider, selectable)

    def test_staged_approvers_create_for_non_supervised_employee(self):
        outsider = self._create_employee('Non-supervised Leave Employee', self.outsider_user)
        for offset, user in enumerate(
            (self.hr_user, self.audit_user, self.hohr_user),
            start=30,
        ):
            leave = self.Leave.with_user(user).create({
                'name': 'Staged approver leave',
                'employee_id': outsider.id,
                'holiday_status_id': self.leave_type.id,
                'request_date_from': date.today() + timedelta(days=offset),
                'request_date_to': date.today() + timedelta(days=offset),
                'leave_year_id': self.leave_year.id,
            })
            self.assertEqual(leave.employee_id, outsider)

    def test_supervisor_cannot_create_for_non_supervised_employee(self):
        outsider = self._create_employee('Unsupervised Leave Employee', self.outsider_user)
        with self.assertRaises(AccessError):
            self.Leave.with_user(self.supervisor_user).create({
                'name': 'Unsupervised staged leave',
                'employee_id': outsider.id,
                'holiday_status_id': self.leave_type.id,
                'request_date_from': date.today() + timedelta(days=40),
                'request_date_to': date.today() + timedelta(days=40),
                'leave_year_id': self.leave_year.id,
            })

    def test_staged_approver_cannot_create_for_disallowed_company(self):
        company = self.env['res.company'].create({
            'name': f'Staged Leave Outside Company {self.uid}',
            'currency_id': self.env.ref('base.USD').id,
        })
        employee = self.env['hr.employee'].create({
            'name': f'Outside Company Leave Employee {self.uid}',
            'company_id': company.id,
        })
        with self.assertRaises(AccessError):
            self.Leave.with_user(self.hr_user).create({
                'name': 'Outside company staged leave',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'request_date_from': date.today() + timedelta(days=41),
                'request_date_to': date.today() + timedelta(days=41),
                'leave_year_id': self.leave_year.id,
            })

    def test_manager_employee_domain_includes_all_company_employees(self):
        manager_user = self._create_user(f'staged.leave.manager.domain.{self.uid}')
        manager_user.groups_id = [(4, self.env.ref('hr_holidays.group_hr_holidays_manager').id)]
        outsider = self._create_employee('Outsider For Manager', self.outsider_user)
        domain = self.Leave.with_user(manager_user)._get_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertIn(self.supervisor, selectable)
        self.assertIn(outsider, selectable)

    def test_manager_reset_to_draft_restarts_approval_chain(self):
        manager_user = self._create_user(f'staged.leave.manager.{self.uid}')
        manager_user.groups_id = [(4, self.env.ref('hr_holidays.group_hr_holidays_manager').id)]
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        leave = self._create_leave()
        self._confirm_leave(leave)
        self.assertEqual(leave.approval_stage, 'supervisor')
        self.assertEqual(leave.pending_approver, self.supervisor)

        leave.with_user(manager_user).action_draft()
        self.assertEqual(leave.state, 'draft')
        self.assertFalse(leave.pending_approver)
        self.assertFalse(leave.approval_stage)
        self.assertFalse(leave.approbations)

        leave.with_user(self.employee_user).action_confirm()
        self.assertEqual(leave.state, 'confirm')
        self.assertEqual(leave.approval_stage, 'supervisor')
        self.assertEqual(leave.pending_approver, self.supervisor)

    def test_non_manager_cannot_reset_to_draft(self):
        self._set_supervisor_chain(self.supervisor)
        leave = self._create_leave()
        self._confirm_leave(leave)
        with self.assertRaises(AccessError):
            leave.with_user(self.employee_user).action_draft()

    def test_supervisor_chain_then_group_stages(self):
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        leave = self._create_leave()
        self._confirm_leave(leave)

        self.assertEqual(leave.state, 'confirm')
        self.assertEqual(leave.approval_stage, 'supervisor')
        self.assertEqual(leave.pending_approver, self.supervisor)

        leave.with_user(self.supervisor_user).action_approve()
        self.assertEqual(leave.approval_stage, 'supervisor')
        self.assertEqual(leave.pending_approver, self.supervisor2)

        leave.with_user(self.supervisor2_user).action_approve()
        self.assertEqual(leave.approval_stage, 'hr')
        self.assertFalse(leave.pending_approver)

        leave.with_user(self.hr_user).action_approve()
        self.assertEqual(leave.approval_stage, 'audit')

        leave.with_user(self.audit_user).action_approve()
        self.assertEqual(leave.approval_stage, 'hohr')

        leave.with_user(self.hohr_user).action_approve()
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(leave.approval_stage)

    def test_empty_supervisor_chain_starts_at_hr(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)

        self.assertEqual(leave.approval_stage, 'hr')
        self.assertFalse(leave.pending_approver)

        leave.with_user(self.hr_user).action_approve()
        self.assertEqual(leave.approval_stage, 'audit')

    def test_hr_bypass_skips_remaining_supervisors(self):
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        leave = self._create_leave()
        self._confirm_leave(leave)

        leave.with_user(self.supervisor_user).action_approve()
        self.assertEqual(leave.pending_approver, self.supervisor2)

        self._confirm_hr_bypass(leave, self.hr_user)
        self.assertEqual(leave.approval_stage, 'audit')
        self.assertFalse(leave.pending_approver)

        leave.with_user(self.audit_user).action_approve()
        leave.with_user(self.hohr_user).action_approve()
        self.assertEqual(leave.state, 'validate')

    def test_hr_bypass_from_first_supervisor(self):
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        leave = self._create_leave()
        self._confirm_leave(leave)

        self.assertEqual(leave.pending_approver, self.supervisor)

        self._confirm_hr_bypass(leave, self.hr_user)
        self.assertEqual(leave.approval_stage, 'audit')
        self.assertFalse(leave.pending_approver)

    def test_hr_bypass_log_note_can_include_attachments(self):
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        leave = self._create_leave()
        self._confirm_leave(leave)

        attachment = self.env['ir.attachment'].create({
            'name': 'bypass.pdf',
            'type': 'binary',
            'datas': 'dGVzdA==',
        })
        self._confirm_hr_bypass(
            leave,
            self.hr_user,
            reason='Emergency bypass with document',
            attachment_ids=[attachment.id],
        )

        bypass_message = leave.message_ids.filtered(
            lambda message: 'HR bypass' in (message.body or '')
        )
        self.assertTrue(bypass_message)
        self.assertIn(attachment, bypass_message.attachment_ids)

    def test_support_document_required_on_submit(self):
        leave_type = self.env['hr.leave.type'].create({
            'name': f'Support Doc Leave {self.uid}',
            'requires_allocation': 'no',
            'leave_validation_type': 'manager',
            'support_document': True,
        })
        leave_day = date.today() + timedelta(days=16)
        leave = self.Leave.create({
            'name': 'Leave without attachment',
            'employee_id': self.employee.id,
            'holiday_status_id': leave_type.id,
            'request_date_from': leave_day,
            'request_date_to': leave_day,
            'leave_year_id': self.leave_year.id,
        })
        with self.assertRaises(UserError) as error:
            leave.with_user(self.employee_user).action_confirm()
        self.assertEqual(
            str(error.exception),
            'Supporting document is required for this time off type',
        )

        attachment = self.env['ir.attachment'].create({
            'name': 'support.pdf',
            'res_model': 'hr.leave',
            'res_id': leave.id,
            'type': 'binary',
            'datas': 'dGVzdA==',
        })
        leave.write({'supported_attachment_ids': [(6, 0, [attachment.id])]})
        leave.with_user(self.employee_user).action_confirm()
        self.assertEqual(leave.state, 'confirm')

    def test_support_document_form_visible_in_draft(self):
        leave_type = self.env['hr.leave.type'].create({
            'name': f'Support Doc Draft Leave {self.uid}',
            'requires_allocation': 'no',
            'leave_validation_type': 'manager',
            'support_document': True,
        })
        leave_day = date.today() + timedelta(days=17)
        leave = self.Leave.create({
            'name': 'Draft leave with support doc',
            'employee_id': self.employee.id,
            'holiday_status_id': leave_type.id,
            'request_date_from': leave_day,
            'request_date_to': leave_day,
            'leave_year_id': self.leave_year.id,
        })
        self.assertEqual(leave.state, 'draft')

        attachment = self.env['ir.attachment'].create({
            'name': 'draft-support.pdf',
            'res_model': 'hr.leave',
            'res_id': leave.id,
            'type': 'binary',
            'datas': 'dGVzdA==',
        })
        leave.with_user(self.employee_user).write({
            'supported_attachment_ids': [(6, 0, [attachment.id])],
        })
        self.assertIn(attachment, leave.supported_attachment_ids)
        leave.with_user(self.employee_user).action_confirm()
        self.assertEqual(leave.state, 'confirm')

    def test_approbations_log_approval_stages(self):
        self._set_supervisor_chain(self.supervisor)
        leave = self._create_leave()
        self._confirm_leave(leave)

        leave.with_user(self.supervisor_user).action_approve()
        leave.with_user(self.hr_user).action_approve()
        leave.with_user(self.audit_user).action_approve()
        leave.with_user(self.hohr_user).action_approve()

        stages = leave.approbations.filtered('approval_stage').mapped('approval_stage')
        self.assertEqual(stages, ['supervisor', 'hr', 'audit', 'hohr'])
        self.assertEqual(len(leave.approbations), 4)

    def test_wrong_user_cannot_approve_hr_stage(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)

        self.assertEqual(leave.approval_stage, 'hr')
        with self.assertRaises(AccessError):
            leave.with_user(self.supervisor_user).action_approve()

    def test_user_can_approve_at_hr_stage(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)

        self.assertEqual(leave.approval_stage, 'hr')
        self.assertTrue(leave.with_user(self.hr_user)._user_can_approve_staged())
        self.assertFalse(leave.with_user(self.outsider_user)._user_can_approve_staged())

    def test_my_approval_search_finds_hr_stage_request(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)

        found = self.Leave.with_user(self.hr_user).search([
            ('id', '=', leave.id),
            ('current_user_is_approver', '=', True),
        ])
        self.assertIn(leave, found)

        not_found = self.Leave.with_user(self.outsider_user).search([
            ('id', '=', leave.id),
            ('current_user_is_approver', '=', True),
        ])
        self.assertNotIn(leave, not_found)

    def test_hr_bypass_opens_wizard_not_silent_bypass(self):
        self._set_supervisor_chain(self.supervisor)
        leave = self._create_leave()
        self._confirm_leave(leave)

        result = leave.with_user(self.hr_user).action_approve()
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('res_model'), 'hr.staged.approval.bypass.wizard')
        self.assertEqual(leave.approval_stage, 'supervisor')

    def test_hr_bypass_posts_log_note(self):
        self._set_supervisor_chain(self.supervisor)
        leave = self._create_leave()
        self._confirm_leave(leave)

        self._confirm_hr_bypass(leave, self.hr_user, reason='Approved by HR directly')
        note = leave.message_ids.filtered(
            lambda message: 'HR bypass: Approved by HR directly' in (message.body or '')
        )
        self.assertTrue(note)

    def test_hr_bypass_logs_hr_approbation(self):
        self._set_supervisor_chain(self.supervisor)
        leave = self._create_leave()
        self._confirm_leave(leave)

        self._confirm_hr_bypass(leave, self.hr_user)
        hr_approbations = leave.approbations.filtered(lambda row: row.approval_stage == 'hr')
        self.assertEqual(len(hr_approbations), 1)

    def test_hr_bypass_rejects_multiple_records(self):
        self._set_supervisor_chain(self.supervisor)
        leave_one = self._create_leave(day_offset=14)
        leave_two = self._create_leave(day_offset=15)
        self._confirm_leave(leave_one)
        self._confirm_leave(leave_two)

        with self.assertRaises(UserError):
            (leave_one | leave_two).with_user(self.hr_user).action_approve()

    def test_can_edit_staged_fields_supervisor_stage(self):
        self._set_supervisor_chain(self.supervisor)
        leave = self._create_leave()
        self._confirm_leave(leave)

        self.assertTrue(leave.with_user(self.supervisor_user).can_edit_staged_fields)
        self.assertTrue(leave.with_user(self.hr_user).can_edit_staged_fields)
        self.assertFalse(leave.with_user(self.employee_user).can_edit_staged_fields)
        self.assertFalse(leave.with_user(self.audit_user).can_edit_staged_fields)

    def test_can_edit_staged_fields_hr_stage(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)

        self.assertTrue(leave.with_user(self.hr_user).can_edit_staged_fields)
        self.assertFalse(leave.with_user(self.supervisor_user).can_edit_staged_fields)

    def test_can_edit_staged_fields_audit_stage(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)
        leave.with_user(self.hr_user).action_approve()

        self.assertTrue(leave.with_user(self.audit_user).can_edit_staged_fields)
        self.assertFalse(leave.with_user(self.hr_user).can_edit_staged_fields)

    def test_action_validate_clears_staged_approval_fields(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)
        self.assertEqual(leave.approval_stage, 'hr')

        admin = self.env.ref('base.user_admin')
        leave.with_user(admin).action_validate()
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(leave.approval_stage)
        self.assertFalse(leave.pending_approver)

    def test_staged_server_actions_are_deactivated(self):
        manager_action = self.env.ref('hr_holidays.action_manager_approval')
        hr_action = self.env.ref('hr_holidays.action_hr_approval')
        self.assertFalse(manager_action.binding_model_id)
        self.assertFalse(hr_action.binding_model_id)

    def test_pending_time_off_domain_matches_current_approver(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave()
        self._confirm_leave(leave)

        found = self.Leave.with_user(self.hr_user).search([
            ('state', '=', 'confirm'),
            ('current_user_is_approver', '=', True),
        ])
        self.assertIn(leave, found)

        not_found = self.Leave.with_user(self.outsider_user).search([
            ('state', '=', 'confirm'),
            ('current_user_is_approver', '=', True),
        ])
        self.assertNotIn(leave, not_found)

    def test_supervisor_time_off_domain_shows_all_states(self):
        self._set_supervisor_chain(self.supervisor)
        leave = self._create_leave()
        self._confirm_leave(leave)
        self.assertEqual(leave.state, 'confirm')

        validated_day = date.today() + timedelta(days=20)
        validated_leave = self.Leave.create({
            'name': 'Validated supervised leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'request_date_from': validated_day,
            'request_date_to': validated_day,
            'leave_year_id': self.leave_year.id,
        })
        validated_leave.with_user(self.employee_user).action_confirm()
        self._approve_through_hohr(validated_leave)
        self.assertEqual(validated_leave.state, 'validate')

        supervised = self.Leave.with_user(self.supervisor_user).search([
            ('employee_id.holidays_approvers.approver.user_id', '=', self.supervisor_user.id),
        ])
        self.assertIn(leave, supervised)
        self.assertIn(validated_leave, supervised)

    def _create_allocation(self, employee, leave_type=None):
        leave_type = leave_type or self.env['hr.leave.type'].create({
            'name': f'Alloc Type {uuid4().hex[:6]}',
            'requires_allocation': 'yes',
            'leave_validation_type': 'no_validation',
            'allocation_validation_type': 'no_validation',
        })
        vals = {
            'name': f'Allocation {employee.name}',
            'employee_id': employee.id,
            'holiday_status_id': leave_type.id,
            'number_of_days': 5,
            'allocation_type': 'regular',
            'date_from': date.today().replace(month=1, day=1),
        }
        if 'leave_year_id' in self.env['hr.leave.allocation']._fields:
            vals['leave_year_id'] = self.leave_year.id
        return self.env['hr.leave.allocation'].create(vals)

    def test_officer_allocation_read_supervised_only(self):
        self._set_supervisor_chain(self.supervisor)
        outsider = self._create_employee('Alloc Outsider', self.outsider_user)
        supervised_alloc = self._create_allocation(self.employee)
        outsider_alloc = self._create_allocation(outsider)

        visible = self.env['hr.leave.allocation'].with_user(self.supervisor_user).search([])
        self.assertIn(supervised_alloc, visible)
        self.assertNotIn(outsider_alloc, visible)

    def test_hr_approver_allocation_read_all(self):
        self._set_supervisor_chain(self.supervisor)
        outsider = self._create_employee('Alloc Outsider HR', self.outsider_user)
        supervised_alloc = self._create_allocation(self.employee)
        outsider_alloc = self._create_allocation(outsider)

        visible = self.env['hr.leave.allocation'].with_user(self.hr_user).search([])
        self.assertIn(supervised_alloc, visible)
        self.assertIn(outsider_alloc, visible)

    def test_officer_cannot_create_allocation(self):
        self._set_supervisor_chain(self.supervisor)
        leave_type = self.env['hr.leave.type'].create({
            'name': f'Blocked Alloc {uuid4().hex[:6]}',
            'requires_allocation': 'yes',
            'leave_validation_type': 'no_validation',
            'allocation_validation_type': 'no_validation',
        })
        vals = {
            'name': 'Blocked officer allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': leave_type.id,
            'number_of_days': 1,
            'allocation_type': 'regular',
            'date_from': date.today().replace(month=1, day=1),
        }
        if 'leave_year_id' in self.env['hr.leave.allocation']._fields:
            vals['leave_year_id'] = self.leave_year.id
        with self.assertRaises(AccessError):
            self.env['hr.leave.allocation'].with_user(self.supervisor_user).create(vals)

    def test_officer_allocation_acl_create_stripped(self):
        """Core hr_holidays CSV restores create on -u; staged module must strip it."""
        from odoo.addons.hr_holidays_multi_levels_approval_staged.hooks import (
            force_officer_allocation_rules,
        )
        # Simulate what -u hr_holidays does to officer ACL.
        access = self.env.ref('hr_holidays.access_hr_holidays_user_allocation')
        access.write({'perm_create': True})
        force_officer_allocation_rules(self.env)
        self.assertFalse(access.perm_create)
        wizard_access = self.env.ref(
            'hr_holidays.access_hr_leave_allocation_generate_multi_wizard',
            raise_if_not_found=False,
        )
        if wizard_access:
            self.assertFalse(wizard_access.perm_create)

    def test_hr_approver_can_create_allocation(self):
        leave_type = self.env['hr.leave.type'].create({
            'name': f'HR Create Alloc {uuid4().hex[:6]}',
            'requires_allocation': 'yes',
            'leave_validation_type': 'no_validation',
            'allocation_validation_type': 'no_validation',
        })
        vals = {
            'name': 'HR created allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': leave_type.id,
            'number_of_days': 3,
            'allocation_type': 'regular',
            'date_from': date.today().replace(month=1, day=1),
        }
        if 'leave_year_id' in self.env['hr.leave.allocation']._fields:
            vals['leave_year_id'] = self.leave_year.id
        allocation = self.env['hr.leave.allocation'].with_user(self.hr_user).create(vals)
        self.assertTrue(allocation.exists())

    def test_officer_cannot_approve_or_refuse_allocation(self):
        self._set_supervisor_chain(self.supervisor)
        allocation = self._create_allocation(self.employee)
        with self.assertRaises(AccessError):
            allocation.with_user(self.supervisor_user).action_refuse()

    def test_hr_approver_can_refuse_allocation(self):
        self._set_supervisor_chain(self.supervisor)
        allocation = self._create_allocation(self.employee)
        allocation.with_user(self.hr_user).action_refuse()
        self.assertEqual(allocation.state, 'refuse')

    def test_officer_allocation_employee_domain_supervised_and_self(self):
        self._set_supervisor_chain(self.supervisor)
        outsider = self._create_employee('Alloc Domain Outsider', self.outsider_user)
        Allocation = self.env['hr.leave.allocation'].with_user(self.supervisor_user)
        domain = Allocation._domain_employee_id()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertIn(self.supervisor, selectable)
        self.assertNotIn(outsider, selectable)
