# -*- coding: utf-8 -*-
"""Regression: manual attendance access after ``-u all`` restores legacy ACLs.

Supervised batches stay Holidays Approvers chain only (not whole OU). Officer
tour-batch ACL must stay stripped so supervisors cannot open Tour Attendance.
"""
from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.hr_manual_attendance_staged.hooks import force_manual_attendance_access


@tagged('post_install', '-at_install')
class TestManualAttendanceAccessForceRegression(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.officer_group = cls.env.ref('hr_attendance.group_hr_attendance_officer')
        cls.officer_user = cls.env['res.users'].create({
            'name': f'MA Force Officer {cls.uid}',
            'login': f'ma.force.officer.{cls.uid}',
            'email': f'ma.force.officer.{cls.uid}@example.com',
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.officer_group.id,
            ])],
        })
        cls.officer = cls.env['hr.employee'].create({
            'name': f'MA Force Officer Emp {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.officer_user.id,
        })
        cls.report_user = cls.env['res.users'].create({
            'name': f'MA Force Report {cls.uid}',
            'login': f'ma.force.report.{cls.uid}',
            'email': f'ma.force.report.{cls.uid}@example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.report = cls.env['hr.employee'].create({
            'name': f'MA Force Report Emp {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.report_user.id,
        })
        cls.env['hr.employee.holidays.approver'].create({
            'employee': cls.report.id,
            'approver': cls.officer.id,
            'sequence': 1,
        })
        cls.peer_user = cls.env['res.users'].create({
            'name': f'MA Force Peer {cls.uid}',
            'login': f'ma.force.peer.{cls.uid}',
            'email': f'ma.force.peer.{cls.uid}@example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.peer = cls.env['hr.employee'].create({
            'name': f'MA Force Peer Emp {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.peer_user.id,
        })

    def test_force_strips_officer_tour_acl_after_restore(self):
        officer_tour = self.env.ref(
            'hr_manual_attendance.access_hr_manual_attendance_batches_tour_user',
            raise_if_not_found=False,
        )
        if not officer_tour:
            self.skipTest('Tour batch officer ACL xmlid not present')

        # Simulate what a core/legacy module upgrade can restore.
        officer_tour.write({
            'perm_read': True,
            'perm_write': True,
            'perm_create': True,
            'perm_unlink': True,
        })
        force_manual_attendance_access(self.env)
        self.assertFalse(officer_tour.perm_read)
        self.assertFalse(officer_tour.perm_write)
        self.assertFalse(officer_tour.perm_create)
        self.assertFalse(officer_tour.perm_unlink)

    def test_officer_cannot_create_tour_batch_after_force(self):
        if 'hr.manual.attendance.batches.tour' not in self.env:
            self.skipTest('Tour batch model not installed')
        force_manual_attendance_access(self.env)
        Tour = self.env['hr.manual.attendance.batches.tour']
        with self.assertRaises(AccessError):
            Tour.with_user(self.officer_user).check_access_rights('create')

    def test_officer_employee_domain_supervised_not_ou_peer(self):
        """Same scoping supervisors expect on OT / supervised batches."""
        force_manual_attendance_access(self.env)
        domain = self.env['hr.manual.attendance.batches'].with_user(
            self.officer_user,
        )._get_manual_attendance_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.officer, selectable)
        self.assertIn(self.report, selectable)
        self.assertNotIn(self.peer, selectable)

    def test_legacy_ou_officer_rules_deactivated(self):
        force_manual_attendance_access(self.env)
        for xmlid in (
            'hr_manual_attendance.hr_manual_attendance_batches_officer',
            'hr_manual_attendance.hr_manual_attendance_holidays_officer',
        ):
            rule = self.env.ref(xmlid, raise_if_not_found=False)
            if rule:
                self.assertFalse(
                    rule.active,
                    f'{xmlid} must stay inactive so officers do not see whole OU',
                )
