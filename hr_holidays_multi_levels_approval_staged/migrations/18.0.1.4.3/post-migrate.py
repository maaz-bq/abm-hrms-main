# -*- coding: utf-8 -*-
"""Force All Time Off menu groups for HR Approver on upgrade."""


def migrate(cr, version):
    cr.execute(
        """
        SELECT res_id FROM ir_model_data
        WHERE module = 'hr_holidays'
          AND name = 'menu_open_department_leave_approve'
          AND model = 'ir.ui.menu'
        """
    )
    row = cr.fetchone()
    if not row:
        return
    menu_id = row[0]

    cr.execute(
        """
        SELECT res_id, module || '.' || name AS xmlid FROM ir_model_data
        WHERE model = 'res.groups'
          AND (
            (module = 'hr_holidays' AND name = 'group_hr_holidays_manager')
            OR (module = 'hr_staged_approval' AND name = 'group_hr_approver')
          )
        """
    )
    group_ids = [r[0] for r in cr.fetchall()]
    if not group_ids:
        return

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

    # Ensure HR Approver implies Time Off Officer (ACL/menu access).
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
        WHERE module = 'hr_holidays' AND name = 'group_hr_holidays_user' AND model = 'res.groups'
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
