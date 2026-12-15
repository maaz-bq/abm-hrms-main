from datetime import datetime, timedelta
from uuid import uuid4

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

STAGED_GROUP_XMLIDS = (
    'hr_staged_approval.group_hr_approver',
    'hr_staged_approval.group_audit_approver',
    'hr_staged_approval.group_head_hr_approver',
)


@tagged('post_install', '-at_install')
class TestOtAttendanceOfficerOnly(TransactionCase):
    """Base overtime module: Attendance Officer can act when staged is NOT installed.

    With ``hr_overtime_requisition_staged`` (same chain as Manual Attendance),
    Approve/Refuse follow Holidays Approvers → HR → Audit → HOHR instead.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.officer_group = cls.env.ref('hr_attendance.group_hr_attendance_officer')
        cls.staged_installed = 'approval_stage' in cls.env['hr.ot.requisition']._fields

        cls.employee_user = cls._create_user('ot.employee')
        cls.officer_user = cls._create_user('ot.officer', cls.officer_group)

        cls.employee = cls.env['hr.employee'].create({
            'name': f'OT Employee {cls.uid}',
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
        partner = cls.env['res.partner'].create({'name': f'OT OU Partner {cls.uid}'})
        ou = cls.env['operating.unit'].create({
            'name': f'OT OU {cls.uid}',
            'code': f'OT{cls.uid[:4]}',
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

    def _create_requisition(self):
        start = datetime(2024, 3, 4, 18, 0, 0)
        return self.env['hr.ot.requisition'].with_user(self.employee_user).create({
            'employee_id': self.employee.id,
            'from_datetime': start,
            'to_datetime': start + timedelta(hours=3),
            'ot_reason': 'Month end closing',
        })

    def test_module_does_not_reference_staged_approver_groups(self):
        module = self.env['ir.module.module'].search(
            [('name', '=', 'hr_overtime_requisition')], limit=1)
        self.assertNotIn('hr_staged_approval', module.dependencies_id.mapped('name'))

        staged_groups = self.env['res.groups'].browse([
            self.env.ref(xmlid).id for xmlid in STAGED_GROUP_XMLIDS
            if self.env.ref(xmlid, raise_if_not_found=False)
        ])
        if not staged_groups:
            return
        rules = self.env['ir.rule'].search([('model_id.model', '=', 'hr.ot.requisition')])
        self.assertFalse(
            rules.groups & staged_groups,
            'OT record rules must be granted on Attendance groups only',
        )
        accesses = self.env['ir.model.access'].search(
            [('model_id.model', '=', 'hr.ot.requisition')])
        self.assertFalse(
            accesses.group_id & staged_groups,
            'OT ACLs must be granted on Attendance groups only',
        )

    def test_attendance_officer_alone_can_read_and_approve(self):
        if self.staged_installed:
            self.skipTest('Staged OT uses Holidays Approvers → HR → Audit → HOHR')
        ot = self._create_requisition()
        ot.with_user(self.employee_user).action_submit()
        self.assertEqual(ot.state, 'to_approve')

        officer_view = ot.with_user(self.officer_user)
        self.assertTrue(
            officer_view.search_count([('id', '=', ot.id)]),
            'An Attendance Officer must see requisitions in their operating unit',
        )
        self.assertTrue(officer_view.can_approve)
        officer_view.action_approve()
        self.assertEqual(ot.state, 'approved')

    def test_employee_cannot_approve_own_requisition(self):
        if self.staged_installed:
            self.skipTest('Staged OT uses Holidays Approvers → HR → Audit → HOHR')
        ot = self._create_requisition()
        ot.with_user(self.employee_user).action_submit()
        self.assertFalse(ot.with_user(self.employee_user).can_approve)
        with self.assertRaises(AccessError):
            ot.with_user(self.employee_user).action_approve()

    def test_attendance_officer_alone_can_refuse(self):
        if self.staged_installed:
            self.skipTest('Staged OT uses Holidays Approvers → HR → Audit → HOHR')
        ot = self._create_requisition()
        ot.with_user(self.employee_user).action_submit()
        ot.with_user(self.officer_user).action_refuse()
        self.assertEqual(ot.state, 'refuse')

    def test_officer_employee_domain_includes_supervised(self):
        ApproverLine = self.env['hr.employee.holidays.approver']
        officer_emp = self.env['hr.employee'].create({
            'name': f'OT Officer Emp {self.uid}',
            'company_id': self.env.company.id,
            'user_id': self.officer_user.id,
        })
        ApproverLine.create({
            'employee': self.employee.id,
            'approver': officer_emp.id,
            'sequence': 1,
        })
        outsider_user = self._create_user('ot.outsider')
        outsider = self.env['hr.employee'].create({
            'name': f'OT Outsider {self.uid}',
            'company_id': self.env.company.id,
            'user_id': outsider_user.id,
        })

        domain = self.env['hr.ot.requisition'].with_user(
            self.officer_user,
        )._get_ot_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertIn(officer_emp, selectable)
        self.assertNotIn(outsider, selectable)

        start = datetime(2024, 3, 5, 18, 0, 0)
        ot = self.env['hr.ot.requisition'].with_user(self.officer_user).create({
            'employee_id': self.employee.id,
            'from_datetime': start,
            'to_datetime': start + timedelta(hours=2),
            'ot_reason': 'Supervisor created OT',
        })
        self.assertEqual(ot.employee_id, self.employee)
        self.assertTrue(ot.with_user(self.officer_user).can_select_employee)

        with self.assertRaises(AccessError):
            self.env['hr.ot.requisition'].with_user(self.officer_user).create({
                'employee_id': outsider.id,
                'from_datetime': start + timedelta(days=1),
                'to_datetime': start + timedelta(days=1, hours=2),
                'ot_reason': 'Blocked outsider',
            })

    def test_regular_user_cannot_select_other_employee(self):
        self.assertFalse(
            self.env['hr.ot.requisition'].with_user(self.employee_user).new({}).can_select_employee
        )
        outsider_user = self._create_user('ot.outsider2')
        outsider = self.env['hr.employee'].create({
            'name': f'OT Outsider2 {self.uid}',
            'company_id': self.env.company.id,
            'user_id': outsider_user.id,
        })
        start = datetime(2024, 3, 6, 18, 0, 0)
        with self.assertRaises(AccessError):
            self.env['hr.ot.requisition'].with_user(self.employee_user).create({
                'employee_id': outsider.id,
                'from_datetime': start,
                'to_datetime': start + timedelta(hours=2),
                'ot_reason': 'Employee spoof',
            })
