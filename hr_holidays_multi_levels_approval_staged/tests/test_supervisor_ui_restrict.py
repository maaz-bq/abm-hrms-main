# -*- coding: utf-8 -*-
from uuid import uuid4

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestSupervisorEmployeeUiRestrict(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.officer = cls.env.ref('hr_holidays.group_hr_holidays_user')
        cls.hr_group = cls.env.ref('hr_staged_approval.group_hr_approver')

        cls.supervisor = cls.env['res.users'].create({
            'name': f'sup.ui.{cls.uid}',
            'login': f'sup.ui.{cls.uid}',
            'email': f'sup.ui.{cls.uid}@example.com',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.officer.id,
            ])],
        })
        cls.approver = cls.env['res.users'].create({
            'name': f'hr.ui.{cls.uid}',
            'login': f'hr.ui.{cls.uid}',
            'email': f'hr.ui.{cls.uid}@example.com',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.hr_group.id,
            ])],
        })
        cls.sup_emp = cls.env['hr.employee'].create({
            'name': f'Sup Emp {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.supervisor.id,
        })
        cls.other_emp = cls.env['hr.employee'].create({
            'name': f'Other Emp {cls.uid}',
            'company_id': cls.env.company.id,
        })

    def test_supervisor_full_profile_only_on_own_employee(self):
        self.assertTrue(
            self.sup_emp.with_user(self.supervisor).show_full_profile_details
        )
        self.assertFalse(
            self.other_emp.with_user(self.supervisor).show_full_profile_details
        )

    def test_approver_full_profile_on_any_employee(self):
        self.assertTrue(
            self.other_emp.with_user(self.approver).show_full_profile_details
        )

    def test_time_off_reporting_menu_groups(self):
        menu = self.env.ref('hr_holidays.menu_hr_holidays_report')
        self.assertNotIn(
            self.env.ref('hr_holidays.group_hr_holidays_user'),
            menu.groups_id,
        )
        self.assertIn(
            self.env.ref('hr_staged_approval.group_hr_approver'),
            menu.groups_id,
        )

    def test_employees_config_menu_groups(self):
        menu = self.env.ref('hr.menu_human_resources_configuration')
        self.assertNotIn(self.env.ref('hr.group_hr_user'), menu.groups_id)
        self.assertIn(
            self.env.ref('hr_staged_approval.group_hr_approver'),
            menu.groups_id,
        )

    def test_supervisor_blacklists_employee_admin_menus(self):
        blacklisted = set(
            self.env['ir.ui.menu'].with_user(self.supervisor)._load_menus_blacklist()
        )
        for xmlid in (
            'hr.menu_human_resources_configuration',
            'hr.menu_hr_department_kanban',
            'hr.hr_menu_hr_reports',
        ):
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if menu:
                self.assertIn(menu.id, blacklisted)
        approver_blacklisted = set(
            self.env['ir.ui.menu'].with_user(self.approver)._load_menus_blacklist()
        )
        config = self.env.ref('hr.menu_human_resources_configuration')
        self.assertNotIn(config.id, approver_blacklisted)
