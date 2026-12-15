# -*- coding: utf-8 -*-
"""OT staged approval mirrors Manual Attendance: supervisors → HR → Audit → HOHR."""
from datetime import datetime, timedelta
from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestOtStagedApproval(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'approval_stage' not in cls.env['hr.ot.requisition']._fields:
            raise AssertionError('hr_overtime_requisition_staged must be installed')

        cls.uid = uuid4().hex[:8]
        cls.Ot = cls.env['hr.ot.requisition']
        cls.ApproverLine = cls.env['hr.employee.holidays.approver']

        cls.employee_user = cls._create_user('ot.staged.emp')
        cls.supervisor_user = cls._create_user(
            'ot.staged.sup',
            'hr_attendance.group_hr_attendance_officer',
        )
        cls.officer_only_user = cls._create_user(
            'ot.staged.officer',
            'hr_attendance.group_hr_attendance_officer',
        )
        cls.outsider_user = cls._create_user('ot.staged.outsider')
        cls.hr_user = cls._create_user(
            'ot.staged.hr',
            'hr_attendance.group_hr_attendance_officer',
            'hr_staged_approval.group_hr_approver',
        )
        cls.audit_user = cls._create_user(
            'ot.staged.audit',
            'hr_attendance.group_hr_attendance_officer',
            'hr_staged_approval.group_audit_approver',
        )
        cls.hohr_user = cls._create_user(
            'ot.staged.hohr',
            'hr_attendance.group_hr_attendance_officer',
            'hr_staged_approval.group_head_hr_approver',
        )

        cls.employee = cls._create_employee('OT Staged Emp', cls.employee_user)
        cls.supervisor = cls._create_employee('OT Staged Sup', cls.supervisor_user)
        cls._create_employee('OT Staged Officer', cls.officer_only_user)
        cls.outsider = cls._create_employee('OT Staged Outsider', cls.outsider_user)
        cls._create_employee('OT Staged HR Emp', cls.hr_user)
        cls._create_employee('OT Staged Audit Emp', cls.audit_user)
        cls._create_employee('OT Staged HOHR Emp', cls.hohr_user)

        cls.ApproverLine.create({
            'employee': cls.employee.id,
            'approver': cls.supervisor.id,
            'sequence': 1,
        })

    @classmethod
    def _create_user(cls, prefix, *group_xmlids):
        login = f'{prefix}.{cls.uid}'
        group_ids = [cls.env.ref('base.group_user').id]
        for xmlid in group_xmlids:
            group_ids.append(cls.env.ref(xmlid).id)
        return cls.env['res.users'].create({
            'name': login,
            'login': login,
            'email': f'{login}@example.com',
            'groups_id': [(6, 0, group_ids)],
        })

    @classmethod
    def _create_employee(cls, name, user):
        return cls.env['hr.employee'].create({
            'name': f'{name} {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': user.id,
        })

    def _create_ot(self, day_offset=0):
        start = datetime(2024, 7, 1, 18, 0, 0) + timedelta(days=day_offset)
        return self.Ot.with_user(self.employee_user).create({
            'employee_id': self.employee.id,
            'from_datetime': start,
            'to_datetime': start + timedelta(hours=2),
            'ot_reason': 'Staged OT test',
        })

    def _create_ot_for(self, user, employee, day_offset):
        start = datetime(2024, 8, 1, 18, 0, 0) + timedelta(days=day_offset)
        return self.Ot.with_user(user).create({
            'employee_id': employee.id,
            'from_datetime': start,
            'to_datetime': start + timedelta(hours=2),
            'ot_reason': 'Staged approver OT test',
        })

    def _approve_through_hohr(self, ot):
        ot.with_user(self.supervisor_user).action_approve()
        self.assertEqual(ot.approval_stage, 'hr')
        ot.with_user(self.hr_user).action_approve()
        self.assertEqual(ot.approval_stage, 'audit')
        ot.with_user(self.audit_user).action_approve()
        self.assertEqual(ot.approval_stage, 'hohr')
        ot.with_user(self.hohr_user).action_approve()
        self.assertEqual(ot.state, 'approved')

    def test_submit_starts_at_supervisor(self):
        ot = self._create_ot()
        ot.with_user(self.employee_user).action_submit()
        self.assertEqual(ot.state, 'to_approve')
        self.assertEqual(ot.approval_stage, 'supervisor')
        self.assertEqual(ot.pending_approver, self.supervisor)

    def test_empty_chain_starts_at_hr(self):
        self.employee.holidays_approvers.unlink()
        ot = self._create_ot(day_offset=8)
        ot.with_user(self.employee_user).action_submit()
        self.assertEqual(ot.approval_stage, 'hr')
        self.assertFalse(ot.pending_approver)

    def test_hr_submit_for_other_skips_supervisor(self):
        """Same as MA: when HR submits another employee's request, start at HR."""
        ot = self._create_ot(day_offset=1)
        ot.with_user(self.hr_user).action_submit()
        self.assertEqual(ot.approval_stage, 'hr')
        self.assertFalse(ot.pending_approver)

    def test_staged_approvers_create_for_non_supervised_employee_and_can_read_ot(self):
        for offset, user in enumerate(
            (self.hr_user, self.audit_user, self.hohr_user),
            start=1,
        ):
            ot = self._create_ot_for(user, self.outsider, offset)
            found = self.Ot.with_user(user).search([('id', '=', ot.id)])
            self.assertIn(ot, found)
            self.assertEqual(found.employee_id, self.outsider)

    def test_supervisor_only_cannot_create_for_non_supervised_employee(self):
        with self.assertRaises(AccessError):
            self._create_ot_for(self.officer_only_user, self.outsider, 10)

    def test_staged_approver_cannot_create_for_disallowed_company(self):
        company = self.env['res.company'].create({
            'name': f'OT Outside Company {self.uid}',
            'currency_id': self.env.ref('base.USD').id,
        })
        employee = self.env['hr.employee'].create({
            'name': f'OT Outside Company Employee {self.uid}',
            'company_id': company.id,
        })
        with self.assertRaises(AccessError):
            self._create_ot_for(self.hr_user, employee, 11)

    def test_full_chain_supervisor_hr_audit_hohr(self):
        ot = self._create_ot(day_offset=2)
        ot.with_user(self.employee_user).action_submit()
        self._approve_through_hohr(ot)
        self.assertTrue(ot.approbations.filtered(lambda a: a.approval_stage == 'supervisor'))
        self.assertTrue(ot.approbations.filtered(lambda a: a.approval_stage == 'hr'))
        self.assertTrue(ot.approbations.filtered(lambda a: a.approval_stage == 'audit'))
        self.assertTrue(ot.approbations.filtered(lambda a: a.approval_stage == 'hohr'))

    def test_officer_alone_cannot_approve(self):
        """Same as Manual Attendance: Attendance Officer alone is not enough."""
        ot = self._create_ot(day_offset=3)
        ot.with_user(self.employee_user).action_submit()
        self.assertFalse(ot.with_user(self.officer_only_user).current_user_is_approver)
        with self.assertRaises(AccessError):
            ot.with_user(self.officer_only_user).action_approve()

    def test_hr_on_supervisor_stage_opens_bypass(self):
        ot = self._create_ot(day_offset=4)
        ot.with_user(self.employee_user).action_submit()
        result = ot.with_user(self.hr_user).action_approve()
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('res_model'), 'hr.staged.approval.bypass.wizard')

    def test_supervisor_can_refuse(self):
        ot = self._create_ot(day_offset=5)
        ot.with_user(self.employee_user).action_submit()
        ot.with_user(self.supervisor_user).action_refuse()
        self.assertEqual(ot.state, 'refuse')

    def test_officer_alone_cannot_refuse(self):
        ot = self._create_ot(day_offset=6)
        ot.with_user(self.employee_user).action_submit()
        with self.assertRaises(AccessError):
            ot.with_user(self.officer_only_user).action_refuse()

    def test_officer_can_reset_to_draft(self):
        ot = self._create_ot(day_offset=7)
        ot.with_user(self.employee_user).action_submit()
        ot.with_user(self.officer_only_user).action_reset()
        self.assertEqual(ot.state, 'to_submit')
        self.assertFalse(ot.approval_stage)
