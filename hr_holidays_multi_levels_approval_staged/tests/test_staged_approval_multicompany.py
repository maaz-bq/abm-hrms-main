from datetime import date, timedelta
from uuid import uuid4

from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestStagedLeaveApprovalMultiCompany(TransactionCase):
    """Leave workflow when employee, supervisor, and staged approvers sit in different companies."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Leave = cls.env['hr.leave']
        cls.ApproverLine = cls.env['hr.employee.holidays.approver']
        cls.uid = uuid4().hex[:8]

        cls.company_a = cls.env.company
        cls.company_b = cls.env['res.company'].create({
            'name': f'Staged Leave Company B {cls.uid}',
            'currency_id': cls.env.ref('base.USD').id,
        })
        cls.company_c = cls.env['res.company'].create({
            'name': f'Staged Leave Company C {cls.uid}',
            'currency_id': cls.env.ref('base.USD').id,
        })
        cls.all_companies = cls.company_a | cls.company_b | cls.company_c

        cls.leave_type = cls.env['hr.leave.type'].create({
            'name': f'MC Staged Leave {cls.uid}',
            'requires_allocation': 'no',
            'leave_validation_type': 'manager',
        })
        cls.leave_year_type = cls.env['date.range.type'].create({
            'name': f'MC Holiday Year {cls.uid}',
            'holiday_year': True,
        })
        today = date.today()
        cls.leave_year = cls.env['date.range'].create({
            'name': f'MC Leave Year {today.year} {cls.uid}',
            'type_id': cls.leave_year_type.id,
            'date_start': date(today.year, 1, 1),
            'date_end': date(today.year, 12, 31),
        })

        cls.employee_user = cls._create_officer_user(f'mc.leave.employee.{cls.uid}')
        cls.supervisor_user = cls._create_officer_user(f'mc.leave.supervisor.{cls.uid}')
        cls.hr_user = cls._create_officer_user(f'mc.leave.hr.{cls.uid}')
        cls.audit_user = cls._create_officer_user(f'mc.leave.audit.{cls.uid}')
        cls.hohr_user = cls._create_officer_user(f'mc.leave.hohr.{cls.uid}')

        cls._assign_companies(cls.employee_user, cls.company_a, cls.company_a)
        cls._assign_companies(cls.supervisor_user, cls.all_companies, cls.company_b)
        cls._assign_companies(cls.hr_user, cls.all_companies, cls.company_b)
        cls._assign_companies(cls.audit_user, cls.all_companies, cls.company_c)
        cls._assign_companies(cls.hohr_user, cls.all_companies, cls.company_c)

        cls.hr_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_hr_approver').id)]
        cls.audit_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_audit_approver').id)]
        cls.hohr_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_head_hr_approver').id)]

        cls.employee = cls._create_employee('MC Leave Employee', cls.employee_user, cls.company_a)
        cls.supervisor = cls._create_employee('MC Supervisor', cls.supervisor_user, cls.company_b)
        cls._set_supervisor_chain(cls.employee, cls.supervisor)

    @classmethod
    def _create_officer_user(cls, login):
        return cls.env['res.users'].create({
            'name': login,
            'login': login,
            'email': f'{login}@example.com',
            'groups_id': [Command.set([
                cls.env.ref('base.group_user').id,
                cls.env.ref('hr_holidays.group_hr_holidays_user').id,
            ])],
        })

    @classmethod
    def _assign_companies(cls, user, companies, default_company):
        user.write({
            'company_ids': [Command.set(companies.ids)],
            'company_id': default_company.id,
        })

    @classmethod
    def _create_employee(cls, name, user, company):
        return cls.env['hr.employee'].create({
            'name': name,
            'company_id': company.id,
            'user_id': user.id,
        })

    @classmethod
    def _set_supervisor_chain(cls, employee, *approvers):
        employee.holidays_approvers.unlink()
        for sequence, approver in enumerate(approvers, start=1):
            cls.ApproverLine.create({
                'employee': employee.id,
                'approver': approver.id,
                'sequence': sequence,
            })

    def _create_leave(self, day_offset=21):
        leave_day = date.today() + timedelta(days=day_offset)
        return self.Leave.create({
            'name': 'MC staged leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'request_date_from': leave_day,
            'request_date_to': leave_day,
            'leave_year_id': self.leave_year.id,
        })

    def _confirm_hr_bypass(self, leave, user):
        result = leave.with_user(user).action_approve()
        self.assertIsInstance(result, dict)
        wizard = self.env['hr.staged.approval.bypass.wizard'].with_user(user).create({
            'res_model': leave._name,
            'res_id': leave.id,
            'reason': 'Cross-company HR bypass',
        })
        wizard.action_confirm()

    def test_cross_company_participants_complete_staged_workflow(self):
        """Employee (A), supervisor (B), HR (B), audit (C), HOHR (C) — full approval path."""
        leave = self._create_leave()
        self.assertEqual(leave.company_id, self.company_a)

        leave.with_user(self.employee_user).action_confirm()
        self.assertEqual(leave.state, 'confirm')
        self.assertEqual(leave.pending_approver, self.supervisor)
        self.assertEqual(leave.approval_stage, 'supervisor')

        leave.with_user(self.supervisor_user).action_approve()
        self.assertEqual(leave.approval_stage, 'hr')

        leave.with_user(self.hr_user).action_approve()
        self.assertEqual(leave.approval_stage, 'audit')

        leave.with_user(self.audit_user).action_approve()
        self.assertEqual(leave.approval_stage, 'hohr')

        leave.with_user(self.hohr_user).action_approve()
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(leave.approval_stage)

    def test_employee_can_submit_with_cross_company_supervisor(self):
        leave = self._create_leave(day_offset=22)
        leave.with_user(self.employee_user).action_confirm()

        self.assertEqual(leave.state, 'confirm')
        self.assertEqual(leave.pending_approver, self.supervisor)
        self.assertEqual(leave.employee_id.company_id, self.company_a)
        self.assertEqual(leave.pending_approver.company_id, self.company_b)
        self.assertTrue(leave.with_user(self.employee_user).pending_approver_user)

    def test_cross_company_supervisor_can_approve_pending_leave(self):
        leave = self._create_leave(day_offset=23)
        leave.with_user(self.employee_user).action_confirm()

        leave.with_user(self.supervisor_user).action_approve()
        self.assertEqual(leave.approval_stage, 'hr')

    def test_cross_company_hr_bypass_from_supervisor_stage(self):
        self._set_supervisor_chain(self.employee, self.supervisor)
        leave = self._create_leave(day_offset=24)
        leave.with_user(self.employee_user).action_confirm()

        self._confirm_hr_bypass(leave, self.hr_user)
        self.assertEqual(leave.approval_stage, 'audit')
        self.assertFalse(leave.pending_approver)

        leave.with_user(self.audit_user).action_approve()
        leave.with_user(self.hohr_user).action_approve()
        self.assertEqual(leave.state, 'validate')

    def test_cross_company_pending_time_off_domain(self):
        self.employee.holidays_approvers.unlink()
        leave = self._create_leave(day_offset=25)
        leave.with_user(self.employee_user).action_confirm()

        found = self.Leave.with_user(self.hr_user).search([
            ('id', '=', leave.id),
            ('state', '=', 'confirm'),
            ('current_user_is_approver', '=', True),
        ])
        self.assertIn(leave, found)

    def test_cross_company_supervised_time_off_domain(self):
        leave = self._create_leave(day_offset=26)
        leave.with_user(self.employee_user).action_confirm()

        supervised = self.Leave.with_user(self.supervisor_user).search([
            ('employee_id.holidays_approvers.approver.user_id', '=', self.supervisor_user.id),
        ])
        self.assertIn(leave, supervised)

    def test_cross_company_supervisor_with_only_leave_company_access(self):
        """Supervisor home company is B but can act when leave company A is allowed."""
        supervisor_only_a = self._create_officer_user(f'mc.leave.supervisor.a.{self.uid}')
        self._assign_companies(supervisor_only_a, self.company_a, self.company_a)
        supervisor_a = self._create_employee(
            'MC Supervisor Home A', supervisor_only_a, self.company_b,
        )
        self._set_supervisor_chain(self.employee, supervisor_a)

        leave = self._create_leave(day_offset=27)
        leave.with_user(self.employee_user).action_confirm()

        leave.with_user(supervisor_only_a).action_approve()
        self.assertEqual(leave.approval_stage, 'hr')
