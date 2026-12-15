from datetime import datetime
from uuid import uuid4

from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestStagedManualAttendanceMultiCompany(TransactionCase):
    """Manual attendance workflow across different company assignments."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ManualAttendance = cls.env['hr.manual.attendance']
        cls.ApproverLine = cls.env['hr.employee.holidays.approver']
        cls.uid = uuid4().hex[:8]
        cls._day_offset = 0

        cls.company_a = cls.env.company
        cls.company_b = cls.env['res.company'].create({
            'name': f'MC MA Company B {cls.uid}',
            'currency_id': cls.env.ref('base.USD').id,
        })
        cls.company_c = cls.env['res.company'].create({
            'name': f'MC MA Company C {cls.uid}',
            'currency_id': cls.env.ref('base.USD').id,
        })
        cls.all_companies = cls.company_a | cls.company_b | cls.company_c

        cls.employee_user = cls._create_user(f'mc.ma.employee.{cls.uid}')
        cls.supervisor_user = cls._create_user(f'mc.ma.supervisor.{cls.uid}')
        cls.hr_user = cls._create_user(f'mc.ma.hr.{cls.uid}')
        cls.audit_user = cls._create_user(f'mc.ma.audit.{cls.uid}')
        cls.hohr_user = cls._create_user(f'mc.ma.hohr.{cls.uid}')

        cls._assign_companies(cls.employee_user, cls.company_a, cls.company_a)
        cls._assign_companies(cls.supervisor_user, cls.all_companies, cls.company_b)
        cls._assign_companies(cls.hr_user, cls.all_companies, cls.company_b)
        cls._assign_companies(cls.audit_user, cls.all_companies, cls.company_c)
        cls._assign_companies(cls.hohr_user, cls.all_companies, cls.company_c)

        cls.hr_user.groups_id = [
            (4, cls.env.ref('hr_staged_approval.group_hr_approver').id),
            (4, cls.env.ref('hr_attendance.group_hr_attendance_manager').id),
        ]
        cls.audit_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_audit_approver').id)]
        cls.hohr_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_head_hr_approver').id)]
        cls.supervisor_user.groups_id = [(4, cls.env.ref('hr_attendance.group_hr_attendance_manager').id)]

        cls.employee = cls._create_employee('MC MA Employee', cls.employee_user, cls.company_a)
        cls.supervisor = cls._create_employee('MC MA Supervisor', cls.supervisor_user, cls.company_b)
        cls._set_supervisor_chain(cls.employee, cls.supervisor)
        cls._align_operating_units()

    @classmethod
    def _create_user(cls, login):
        return cls.env['res.users'].create({
            'name': login,
            'login': login,
            'email': f'{login}@example.com',
            'groups_id': [Command.set([cls.env.ref('base.group_user').id])],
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

    @classmethod
    def _align_operating_units(cls):
        if 'operating.unit' not in cls.env:
            return
        partner = cls.env['res.partner'].create({'name': f'MC MA OU {cls.uid}'})
        ou = cls.env['operating.unit'].create({
            'name': f'MC MA OU {cls.uid}',
            'code': f'MMA{cls.uid[:4]}',
            'company_id': cls.company_a.id,
            'partner_id': partner.id,
        })
        cls.employee.write({
            'default_operating_unit_id': ou.id,
            'operating_unit_ids': [Command.set([ou.id])],
        })
        for user in (
            cls.employee_user,
            cls.supervisor_user,
            cls.hr_user,
            cls.audit_user,
            cls.hohr_user,
        ):
            user.write({
                'assigned_operating_unit_ids': [Command.set([ou.id])],
                'default_operating_unit_id': ou.id,
            })

    def _attendance_times(self):
        cls = self.__class__
        cls._day_offset += 1
        base_day = 1 + (int(self.uid[:4], 16) % 28)
        day = base_day + cls._day_offset
        return (
            datetime(2024, 4, day, 8, 0, 0),
            datetime(2024, 4, day, 17, 0, 0),
        )

    def _create_manual_attendance(self):
        check_in, check_out = self._attendance_times()
        return self.ManualAttendance.create({
            'employee_id': self.employee.id,
            'sign_type': 'both',
            'check_in': check_in,
            'check_out': check_out,
            'reason': 'Cross-company manual attendance',
        })

    def test_cross_company_manual_attendance_staged_workflow(self):
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertEqual(request.employee_id.company_id, self.company_a)
        self.assertEqual(request.pending_approver.company_id, self.company_b)

        request.with_user(self.supervisor_user).action_approve()
        self.assertEqual(request.approval_stage, 'hr')

        request.with_user(self.hr_user).action_approve()
        self.assertEqual(request.approval_stage, 'audit')

        request.with_user(self.audit_user).action_approve()
        self.assertEqual(request.approval_stage, 'hohr')

        request.with_user(self.hohr_user).action_approve()
        self.assertEqual(request.state, 'validate')
