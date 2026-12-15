from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestAttendanceOfficerGroup(TransactionCase):

    def test_attendance_officer_group_visible_under_attendances(self):
        officer = self.env.ref('hr_attendance.group_hr_attendance_officer')
        manager = self.env.ref('hr_attendance.group_hr_attendance_manager')
        attendances = self.env.ref('base.module_category_human_resources_attendances')
        self.assertEqual(officer.name, 'Attendance Officer')
        self.assertEqual(officer.category_id, attendances)
        self.assertIn(officer, manager.implied_ids)
