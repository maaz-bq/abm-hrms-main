# -*- coding: utf-8 -*-
"""Force Settings-only standalone menus + All Batches / HR Approver implies."""


def migrate(cr, version):
    # Pending / Supervised Manual Attendance (standalone): Settings only
    cr.execute(
        """
        SELECT res_id FROM ir_model_data
        WHERE module = 'hr_manual_attendance_staged'
          AND name IN (
              'menu_pending_manual_attendance',
              'menu_supervisor_manual_attendance'
          )
          AND model = 'ir.ui.menu'
        """
    )
    menu_ids = [row[0] for row in cr.fetchall()]
    cr.execute(
        """
        SELECT res_id FROM ir_model_data
        WHERE module = 'base' AND name = 'group_system' AND model = 'res.groups'
        """
    )
    system_row = cr.fetchone()
    if menu_ids and system_row:
        group_system = system_row[0]
        cr.execute(
            "DELETE FROM ir_ui_menu_group_rel WHERE menu_id = ANY(%s)",
            (menu_ids,),
        )
        for menu_id in menu_ids:
            cr.execute(
                """
                INSERT INTO ir_ui_menu_group_rel (menu_id, gid)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
                """,
                (menu_id, group_system),
            )

    # All Manual Attendance Batches: manager + HR Approver
    cr.execute(
        """
        SELECT res_id FROM ir_model_data
        WHERE module = 'hr_manual_attendance'
          AND name = 'menu_manual_attendance_batches'
          AND model = 'ir.ui.menu'
        """
    )
    row = cr.fetchone()
    if row:
        menu_id = row[0]
        cr.execute(
            """
            SELECT res_id FROM ir_model_data
            WHERE model = 'res.groups'
              AND (
                (module = 'hr_attendance' AND name = 'group_hr_attendance_manager')
                OR (module = 'hr_staged_approval' AND name = 'group_hr_approver')
              )
            """
        )
        group_ids = [r[0] for r in cr.fetchall()]
        cr.execute("DELETE FROM ir_ui_menu_group_rel WHERE menu_id = %s", (menu_id,))
        for gid in group_ids:
            cr.execute(
                """
                INSERT INTO ir_ui_menu_group_rel (menu_id, gid)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
                """,
                (menu_id, gid),
            )

    # HR Approver implies Attendance Officer
    cr.execute(
        """
        SELECT res_id FROM ir_model_data
        WHERE module = 'hr_staged_approval' AND name = 'group_hr_approver' AND model = 'res.groups'
        """
    )
    hr_approver = cr.fetchone()
    cr.execute(
        """
        SELECT res_id FROM ir_model_data
        WHERE module = 'hr_attendance' AND name = 'group_hr_attendance_officer' AND model = 'res.groups'
        """
    )
    officer = cr.fetchone()
    if hr_approver and officer:
        cr.execute(
            """
            INSERT INTO res_groups_implied_rel (gid, hid)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            """,
            (hr_approver[0], officer[0]),
        )
