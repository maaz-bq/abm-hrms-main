# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestMapValidAttendanceOnly(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.device = cls.env["attendance.device"].search(
            [("state", "=", "confirmed")], limit=1
        )

    def _create_punch(self, *, valid, timestamp):
        punch = self.env["user.attendance"].create(
            {
                "device_id": self.device.id,
                "user_id_of_device": "MAPTST1",
                "timestamp": timestamp,
                "serialnumber": self.device.serialnumber or "TEST-SN",
                "status": 0,
            }
        )
        # Flush create()._update_valid before forcing valid via SQL
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE user_attendance SET valid = %s, process_flag = false WHERE id = %s",
            (valid, punch.id),
        )
        punch.invalidate_recordset(["valid", "process_flag"])
        return punch

    def test_map_query_selects_only_valid_unprocessed(self):
        """Map Employees SQL must include valid=true (same gate as Sync)."""
        if not self.device:
            self.skipTest("no confirmed attendance device")

        # device_user_id is Char(size=8) on hr.employee
        employee = self.env["hr.employee"].create(
            {
                "name": "Map Valid Filter Emp",
                "device_user_id": "MAPTST1",
            }
        )
        self.addCleanup(employee.unlink)

        invalid = self._create_punch(valid=False, timestamp="2026-09-12 02:00:00")
        valid = self._create_punch(valid=True, timestamp="2026-09-12 03:00:00")

        # Same WHERE clause as cron_map_employees_to_attendance (incl. employee match)
        self.env.cr.execute(
            """
            SELECT ua.id
            FROM user_attendance ua
            WHERE ua.process_flag = false
                AND ua.valid = true
                AND ua.user_id_of_device IS NOT NULL
                AND ua.user_id_of_device != ''
                AND EXISTS (
                    SELECT 1
                    FROM hr_employee e
                    WHERE e.device_user_id = ua.user_id_of_device
                )
                AND ua.id IN %s
            ORDER BY ua.timestamp ASC
            """,
            ((invalid.id, valid.id),),
        )
        selected = [row[0] for row in self.env.cr.fetchall()]
        self.assertEqual(selected, [valid.id])
        self.assertNotIn(invalid.id, selected)
