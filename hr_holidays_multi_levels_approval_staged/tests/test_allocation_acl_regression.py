# -*- coding: utf-8 -*-
"""Regression: allocation create rights after ``-u all`` / ``-u hr_holidays``.

Today's failure: core hr_holidays ACL CSV restores officer ``perm_create`` on
upgrade; supervisors saw New on Allocations again. Force hook + Python create
gate must keep create/approve/refuse to staged approvers / administrator only.
"""
from datetime import date
from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.hr_holidays_multi_levels_approval_staged.hooks import (
    OFFICER_READ_DOMAIN,
    OFFICER_UPDATE_DOMAIN,
    force_officer_allocation_rules,
)


@tagged('post_install', '-at_install')
class TestAllocationAclRegression(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.officer_group = cls.env.ref('hr_holidays.group_hr_holidays_user')
        cls.hr_group = cls.env.ref(
            'hr_staged_approval.group_hr_approver',
            raise_if_not_found=False,
        )
        if not cls.hr_group:
            raise AssertionError(
                'hr_staged_approval.group_hr_approver required for allocation ACL tests'
            )

        cls.supervisor_user = cls.env['res.users'].create({
            'name': f'Alloc Reg Supervisor {cls.uid}',
            'login': f'alloc.reg.supervisor.{cls.uid}',
            'email': f'alloc.reg.supervisor.{cls.uid}@example.com',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.officer_group.id,
            ])],
        })
        cls.hr_user = cls.env['res.users'].create({
            'name': f'Alloc Reg HR {cls.uid}',
            'login': f'alloc.reg.hr.{cls.uid}',
            'email': f'alloc.reg.hr.{cls.uid}@example.com',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.officer_group.id,
                cls.hr_group.id,
            ])],
        })
        cls.supervisor = cls.env['hr.employee'].create({
            'name': f'Alloc Reg Supervisor Emp {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.supervisor_user.id,
        })
        cls.employee_user = cls.env['res.users'].create({
            'name': f'Alloc Reg Emp User {cls.uid}',
            'login': f'alloc.reg.emp.{cls.uid}',
            'email': f'alloc.reg.emp.{cls.uid}@example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': f'Alloc Reg Employee {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.employee_user.id,
        })
        cls.env['hr.employee.holidays.approver'].create({
            'employee': cls.employee.id,
            'approver': cls.supervisor.id,
            'sequence': 1,
        })

        if 'leave_year_id' in cls.env['hr.leave.allocation']._fields:
            leave_year_type = cls.env['date.range.type'].create({
                'name': f'Alloc Reg Holiday Year {cls.uid}',
                'holiday_year': True,
            })
            today = date.today()
            cls.leave_year = cls.env['date.range'].create({
                'name': f'Alloc Reg Leave Year {today.year} {cls.uid}',
                'type_id': leave_year_type.id,
                'date_start': date(today.year, 1, 1),
                'date_end': date(today.year, 12, 31),
            })
        else:
            cls.leave_year = False

    def _allocation_vals(self):
        leave_type = self.env['hr.leave.type'].create({
            'name': f'Alloc Reg Type {uuid4().hex[:6]}',
            'requires_allocation': 'yes',
            'leave_validation_type': 'no_validation',
            'allocation_validation_type': 'no_validation',
        })
        vals = {
            'name': f'Alloc Reg {uuid4().hex[:6]}',
            'employee_id': self.employee.id,
            'holiday_status_id': leave_type.id,
            'number_of_days': 2,
            'allocation_type': 'regular',
            'date_from': date.today().replace(month=1, day=1),
        }
        if self.leave_year:
            vals['leave_year_id'] = self.leave_year.id
        return vals

    def _simulate_core_hr_holidays_upgrade(self):
        """Restore the create rights / open domains core ships on -u hr_holidays."""
        for xmlid in (
            'hr_holidays.access_hr_holidays_user_allocation',
            'hr_holidays.access_hr_holidays_employee_allocation',
            'hr_holidays.access_hr_leave_allocation_generate_multi_wizard',
        ):
            access = self.env.ref(xmlid, raise_if_not_found=False)
            if access:
                access.write({'perm_create': True})

        officer_update = self.env.ref(
            'hr_holidays.hr_leave_allocation_rule_officer_update',
            raise_if_not_found=False,
        )
        if officer_update:
            officer_update.write({
                'perm_create': True,
                'domain_force': '[(1, "=", 1)]',
            })
        officer_read = self.env.ref(
            'hr_holidays.hr_leave_allocation_rule_officer_read',
            raise_if_not_found=False,
        )
        if officer_read:
            officer_read.write({
                'perm_create': True,
                'domain_force': '[(1, "=", 1)]',
            })

    def test_force_strips_create_after_simulated_core_upgrade(self):
        self._simulate_core_hr_holidays_upgrade()
        access = self.env.ref('hr_holidays.access_hr_holidays_user_allocation')
        self.assertTrue(access.perm_create)

        force_officer_allocation_rules(self.env)

        self.assertFalse(access.perm_create)
        employee_access = self.env.ref(
            'hr_holidays.access_hr_holidays_employee_allocation',
            raise_if_not_found=False,
        )
        if employee_access:
            self.assertFalse(employee_access.perm_create)
        wizard_access = self.env.ref(
            'hr_holidays.access_hr_leave_allocation_generate_multi_wizard',
            raise_if_not_found=False,
        )
        if wizard_access:
            self.assertFalse(wizard_access.perm_create)

        officer_update = self.env.ref(
            'hr_holidays.hr_leave_allocation_rule_officer_update',
        )
        self.assertFalse(officer_update.perm_create)
        normalize = lambda text: (text or '').replace(' ', '').replace('\n', '')
        self.assertEqual(
            normalize(officer_update.domain_force),
            normalize(OFFICER_UPDATE_DOMAIN),
        )
        officer_read = self.env.ref(
            'hr_holidays.hr_leave_allocation_rule_officer_read',
        )
        self.assertFalse(officer_read.perm_create)
        self.assertEqual(
            normalize(officer_read.domain_force),
            normalize(OFFICER_READ_DOMAIN),
        )

    def test_officer_check_access_rights_create_denied_after_force(self):
        self._simulate_core_hr_holidays_upgrade()
        force_officer_allocation_rules(self.env)
        Allocation = self.env['hr.leave.allocation'].with_user(self.supervisor_user)
        with self.assertRaises(AccessError):
            Allocation.check_access_rights('create')

    def test_python_create_gate_blocks_officer_even_if_acl_restored(self):
        """Defence in depth: create() must fail even before force re-runs."""
        self._simulate_core_hr_holidays_upgrade()
        with self.assertRaises(AccessError):
            self.env['hr.leave.allocation'].with_user(self.supervisor_user).create(
                self._allocation_vals(),
            )

    def test_hr_approver_still_creates_after_force(self):
        self._simulate_core_hr_holidays_upgrade()
        force_officer_allocation_rules(self.env)
        allocation = self.env['hr.leave.allocation'].with_user(self.hr_user).create(
            self._allocation_vals(),
        )
        self.assertTrue(allocation.exists())

    def test_officer_cannot_refuse_after_force(self):
        self._simulate_core_hr_holidays_upgrade()
        force_officer_allocation_rules(self.env)
        allocation = self.env['hr.leave.allocation'].with_user(self.hr_user).create(
            self._allocation_vals(),
        )
        with self.assertRaises(AccessError):
            allocation.with_user(self.supervisor_user).action_refuse()
