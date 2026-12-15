# -*- coding: utf-8 -*-
"""Regression: OT employee picker for supervisors vs regular users.

Today's failure: field stayed readonly for Attendance Officers after upgrade;
supervisors must pick self + Holidays Approvers chain (same as Supervised MA
Batches); regular users stay locked to self.
"""
from datetime import datetime, timedelta
from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestOtEmployeePickerRegression(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.officer_group = cls.env.ref('hr_attendance.group_hr_attendance_officer')
        ApproverLine = cls.env['hr.employee.holidays.approver']

        cls.employee_user = cls._create_user('ot.reg.emp')
        cls.officer_user = cls._create_user('ot.reg.officer', cls.officer_group)

        cls.employee = cls.env['hr.employee'].create({
            'name': f'OT Reg Employee {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.employee_user.id,
        })
        cls.officer_emp = cls.env['hr.employee'].create({
            'name': f'OT Reg Officer Emp {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.officer_user.id,
        })
        ApproverLine.create({
            'employee': cls.employee.id,
            'approver': cls.officer_emp.id,
            'sequence': 1,
        })

        cls.outsider_user = cls._create_user('ot.reg.outsider')
        cls.outsider = cls.env['hr.employee'].create({
            'name': f'OT Reg Outsider {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.outsider_user.id,
        })
        cls._align_operating_units()

    @classmethod
    def _create_user(cls, prefix, *groups):
        login = f'{prefix}.{cls.uid}'
        return cls.env['res.users'].create({
            'name': login,
            'login': login,
            'email': f'{login}@example.com',
            'groups_id': [
                (6, 0, [cls.env.ref('base.group_user').id]),
            ] + [(4, group.id) for group in groups],
        })

    @classmethod
    def _align_operating_units(cls):
        if 'operating.unit' not in cls.env:
            return
        partner = cls.env['res.partner'].create({'name': f'OT Reg OU Partner {cls.uid}'})
        ou = cls.env['operating.unit'].create({
            'name': f'OT Reg OU {cls.uid}',
            'code': f'OR{cls.uid[:4]}',
            'company_id': cls.env.company.id,
            'partner_id': partner.id,
        })
        for emp in (cls.employee, cls.officer_emp, cls.outsider):
            emp.write({
                'default_operating_unit_id': ou.id,
                'operating_unit_ids': [(6, 0, [ou.id])],
            })
        for user in (cls.employee_user, cls.officer_user, cls.outsider_user):
            user.write({
                'default_operating_unit_id': ou.id,
                'operating_unit_ids': [(6, 0, [ou.id])],
            })

    def test_employee_id_field_not_model_readonly(self):
        """Model-level readonly=True locks the UI even when the view says otherwise."""
        field = self.env['ir.model.fields'].search([
            ('model', '=', 'hr.ot.requisition'),
            ('name', '=', 'employee_id'),
        ], limit=1)
        self.assertTrue(field)
        self.assertFalse(
            field.readonly,
            'hr.ot.requisition.employee_id must not be model-readonly '
            '(supervisors need to change it in draft)',
        )
        self.assertFalse(
            self.env['hr.ot.requisition']._fields['employee_id'].readonly,
        )

    def test_form_view_officer_editable_regular_locked(self):
        """Form must expose an officer-editable field and a regular-user readonly one."""
        view = self.env.ref('hr_overtime_requisition.hr_ot_requisition_form_view')
        arch = view.arch_db or ''
        self.assertIn(
            'hr_attendance.group_hr_attendance_officer',
            arch,
            'Officer group must unlock employee_id on the OT form',
        )
        self.assertIn(
            '!hr_attendance.group_hr_attendance_officer',
            arch,
            'Non-officers must get a readonly employee_id on the OT form',
        )
        self.assertIn('readonly="state != \'to_submit\'"', arch)
        self.assertIn('force_save="1"', arch)

    def test_officer_domain_matches_supervised_manual_attendance(self):
        """OT picker domain must match Supervised Manual Attendance Batches."""
        Ot = self.env['hr.ot.requisition'].with_user(self.officer_user)
        expected = [
            ('active', '=', True),
            ('company_id', 'in', Ot.env.companies.ids),
            '|',
            ('user_id', '=', self.officer_user.id),
            ('holidays_approvers.approver.user_id', '=', self.officer_user.id),
        ]
        self.assertEqual(Ot._get_ot_employee_domain(), expected)

        if 'hr.manual.attendance.batches' in self.env and hasattr(
            self.env['hr.manual.attendance.batches'],
            '_get_manual_attendance_employee_domain',
        ):
            Ma = self.env['hr.manual.attendance.batches'].with_user(self.officer_user)
            self.assertEqual(
                Ot._get_ot_employee_domain(),
                Ma._get_manual_attendance_employee_domain(),
            )

    def test_supervisor_can_create_for_supervised_not_outsider(self):
        start = datetime(2024, 6, 1, 18, 0, 0)
        Ot = self.env['hr.ot.requisition'].with_user(self.officer_user)

        self.assertTrue(Ot.new({}).can_select_employee)

        ot = Ot.create({
            'employee_id': self.employee.id,
            'from_datetime': start,
            'to_datetime': start + timedelta(hours=2),
            'ot_reason': 'Supervisor OT for report',
        })
        self.assertEqual(ot.employee_id, self.employee)

        own = Ot.create({
            'employee_id': self.officer_emp.id,
            'from_datetime': start + timedelta(days=1),
            'to_datetime': start + timedelta(days=1, hours=2),
            'ot_reason': 'Supervisor own OT',
        })
        self.assertEqual(own.employee_id, self.officer_emp)

        with self.assertRaises(AccessError):
            Ot.create({
                'employee_id': self.outsider.id,
                'from_datetime': start + timedelta(days=2),
                'to_datetime': start + timedelta(days=2, hours=2),
                'ot_reason': 'Blocked outsider',
            })

    def test_regular_user_locked_to_self(self):
        Ot = self.env['hr.ot.requisition'].with_user(self.employee_user)
        self.assertFalse(Ot.new({}).can_select_employee)

        domain = Ot._get_ot_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertNotIn(self.outsider, selectable)
        self.assertNotIn(self.officer_emp, selectable)

        start = datetime(2024, 6, 2, 18, 0, 0)
        with self.assertRaises(AccessError):
            Ot.create({
                'employee_id': self.outsider.id,
                'from_datetime': start,
                'to_datetime': start + timedelta(hours=2),
                'ot_reason': 'Spoof other employee',
            })
