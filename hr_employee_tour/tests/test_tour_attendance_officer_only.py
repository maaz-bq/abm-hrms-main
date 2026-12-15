from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestTourAttendanceOfficerOnly(TransactionCase):
    """Approve/Refuse stay on Attendance Officer; the Employee Tour menu is
    limited to staged approvers / Attendance Administrator.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.officer_group = cls.env.ref('hr_attendance.group_hr_attendance_officer')

        cls.employee_user = cls._create_user('tour.employee')
        cls.officer_user = cls._create_user('tour.officer', cls.officer_group)

        cls.employee = cls.env['hr.employee'].create({
            'name': f'Tour Employee {cls.uid}',
            'company_id': cls.env.company.id,
            'user_id': cls.employee_user.id,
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
        """The officer record rule scopes on assigned operating units."""
        if 'operating.unit' not in cls.env:
            return
        partner = cls.env['res.partner'].create({'name': f'Tour OU Partner {cls.uid}'})
        ou = cls.env['operating.unit'].create({
            'name': f'Tour OU {cls.uid}',
            'code': f'TR{cls.uid[:4]}',
            'company_id': cls.env.company.id,
            'partner_id': partner.id,
        })
        cls.employee.write({
            'default_operating_unit_id': ou.id,
            'operating_unit_ids': [(6, 0, [ou.id])],
        })
        for user in (cls.employee_user, cls.officer_user):
            user.write({
                'default_operating_unit_id': ou.id,
                'operating_unit_ids': [(6, 0, [ou.id])],
            })

    def _create_tour(self):
        return self.env['hr.employee.tour'].with_user(self.employee_user).create({
            'employee_id': self.employee.id,
            'reason': 'Client visit',
        })

    def test_employee_tour_menu_hidden_from_officer_only(self):
        menu = self.env.ref('hr_employee_tour.menu_hr_employee_tour')
        visible = self.env['ir.ui.menu'].with_user(self.officer_user).search_count([
            ('id', '=', menu.id),
        ])
        self.assertFalse(visible, 'Attendance Officer alone must not see Employee Tour menu')

    def test_employee_tour_menu_visible_to_hr_approver(self):
        hr_group = self.env.ref('hr_staged_approval.group_hr_approver', raise_if_not_found=False)
        if not hr_group:
            self.skipTest('hr_staged_approval not installed')
        hr_user = self._create_user('tour.hr', hr_group)
        menu = self.env.ref('hr_employee_tour.menu_hr_employee_tour')
        visible = self.env['ir.ui.menu'].with_user(hr_user).search_count([
            ('id', '=', menu.id),
        ])
        self.assertTrue(visible, 'HR Approver must see Employee Tour menu')

    def test_attendance_officer_alone_can_read_and_approve(self):
        tour = self._create_tour()
        tour.with_user(self.employee_user).action_confirm()

        officer_view = tour.with_user(self.officer_user)
        self.assertTrue(
            officer_view.search_count([('id', '=', tour.id)]),
            'An Attendance Officer must see tours in their operating unit',
        )
        officer_view.action_approve()
        self.assertEqual(tour.state, 'validate')

    def test_employee_cannot_approve_own_tour(self):
        tour = self._create_tour()
        tour.with_user(self.employee_user).action_confirm()
        with self.assertRaises(AccessError):
            tour.with_user(self.employee_user).action_approve()

    def test_attendance_officer_alone_can_refuse(self):
        tour = self._create_tour()
        tour.with_user(self.employee_user).action_confirm()
        tour.with_user(self.officer_user).action_refuse()
        self.assertEqual(tour.state, 'refuse')
