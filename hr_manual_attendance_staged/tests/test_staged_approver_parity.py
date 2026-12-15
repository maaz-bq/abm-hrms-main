from uuid import uuid4

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestStagedApproverParity(TransactionCase):
    """Audit and Head of HR sign off after HR, so they need HR Approver's reach.

    Each stage has to read a request before it can act on it; without the
    implied Officer/Time Off rights an Audit approver opens the menus and sees
    an empty list.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.hr_group = cls.env.ref('hr_staged_approval.group_hr_approver')
        cls.audit_group = cls.env.ref('hr_staged_approval.group_audit_approver')
        cls.hohr_group = cls.env.ref('hr_staged_approval.group_head_hr_approver')

        cls.hr_user = cls._create_user('parity.hr', cls.hr_group)
        cls.audit_user = cls._create_user('parity.audit', cls.audit_group)
        cls.hohr_user = cls._create_user('parity.hohr', cls.hohr_group)

    @classmethod
    def _create_user(cls, prefix, group):
        login = f'{prefix}.{cls.uid}'
        return cls.env['res.users'].create({
            'name': login,
            'login': login,
            'email': f'{login}@example.com',
            'groups_id': [
                (6, 0, [cls.env.ref('base.group_user').id]),
                (4, group.id),
            ],
        })

    def test_all_stages_imply_the_same_operational_groups(self):
        for group in (self.audit_group, self.hohr_group):
            self.assertEqual(
                self.hr_group.trans_implied_ids,
                group.trans_implied_ids,
                f'{group.name} must inherit the same rights as HR Approver',
            )

    def test_all_stages_get_officer_and_time_off_rights(self):
        for user in (self.audit_user, self.hohr_user):
            self.assertTrue(
                user.has_group('hr_attendance.group_hr_attendance_officer'),
                f'{user.login} needs Attendance Officer to open the batch menus',
            )
            self.assertTrue(
                user.has_group('hr_holidays.group_hr_holidays_user'),
                f'{user.login} needs Time Off Officer to open the leave menus',
            )

    def test_all_stages_read_the_same_manual_attendance_batches(self):
        batches = self.env['hr.manual.attendance.batches']
        expected = batches.with_user(self.hr_user).search_count([])
        for user in (self.audit_user, self.hohr_user):
            self.assertEqual(
                batches.with_user(user).search_count([]),
                expected,
                f'{user.login} must see every batch the HR Approver sees',
            )

    def test_all_stages_see_the_same_menus(self):
        menus = self.env['ir.ui.menu']
        menu_xmlids = (
            'hr_manual_attendance.menu_manual_attendance_batches',
            'hr_manual_attendance.menu_hr_manual_attendance_batches_tour',
            'hr_holidays.menu_open_department_leave_approve',
        )
        for xmlid in menu_xmlids:
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if not menu:
                continue
            visible_to_hr = bool(
                menus.with_user(self.hr_user).search_count([('id', '=', menu.id)]))
            for user in (self.audit_user, self.hohr_user):
                self.assertEqual(
                    bool(menus.with_user(user).search_count([('id', '=', menu.id)])),
                    visible_to_hr,
                    f'{xmlid} visibility must match HR Approver for {user.login}',
                )

    def test_all_stages_see_company_hr_attendance(self):
        """Staged approvers must see all company attendances, not only attendance_manager_id."""
        Attendance = self.env['hr.attendance']
        outsider_user = self.env['res.users'].create({
            'name': f'parity.att.outsider.{self.uid}',
            'login': f'parity.att.outsider.{self.uid}',
            'email': f'parity.att.outsider.{self.uid}@example.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        outsider = self.env['hr.employee'].create({
            'name': f'Parity Att Outsider {self.uid}',
            'company_id': self.env.company.id,
            'user_id': outsider_user.id,
            # Not managed by any staged approver as attendance_manager_id.
            'attendance_manager_id': False,
        })
        attendance = Attendance.create({
            'employee_id': outsider.id,
            'check_in': '2024-08-01 09:00:00',
            'check_out': '2024-08-01 17:00:00',
        })

        for user in (self.hr_user, self.audit_user, self.hohr_user):
            visible = Attendance.with_user(user).search([('id', '=', attendance.id)])
            self.assertIn(
                attendance,
                visible,
                f'{user.login} must read hr.attendance for company employees',
            )

    def test_approver_sees_batch_lines_for_unsupervised_employee(self):
        """Batch is company-wide for approvers; lines must be too or the tab is empty."""
        from datetime import datetime

        employee_user = self.env['res.users'].create({
            'name': f'parity.line.emp.{self.uid}',
            'login': f'parity.line.emp.{self.uid}',
            'email': f'parity.line.emp.{self.uid}@example.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        employee = self.env['hr.employee'].create({
            'name': f'Parity Line Emp {self.uid}',
            'company_id': self.env.company.id,
            'user_id': employee_user.id,
        })
        check_in = datetime(2024, 8, 2, 9, 0, 0)
        check_out = datetime(2024, 8, 2, 18, 0, 0)
        batch = self.env['hr.manual.attendance.batches'].create({
            'employee_id': employee.id,
            'reason': 'Approver line visibility',
            'line_ids': [(0, 0, {
                'employee_id': employee.id,
                'sign_type': 'both',
                'check_in': check_in,
                'check_out': check_out,
                'reason': 'Line',
            })],
        })
        self.assertTrue(batch.line_ids)

        for user in (self.hr_user, self.audit_user, self.hohr_user):
            seen = self.env['hr.manual.attendance.batches'].with_user(user).browse(batch.id)
            self.assertTrue(seen.exists(), f'{user.login} must see the batch')
            self.assertEqual(
                len(seen.line_ids),
                1,
                f'{user.login} must see batch line_ids (Manual Attendance tab)',
            )
            lines = self.env['hr.manual.attendance'].with_user(user).search([
                ('id', 'in', batch.line_ids.ids),
            ])
            self.assertEqual(len(lines), 1, f'{user.login} must search the line records')
