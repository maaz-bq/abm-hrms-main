# -*- coding: utf-8 -*-
"""Re-apply access force after upgrades that restore legacy/tour officer ACLs."""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.hr_manual_attendance_staged.hooks import (
        force_manual_attendance_access,
    )
    force_manual_attendance_access(env)
    _logger.info(
        'hr_manual_attendance_staged: re-forced supervised/tour access rights'
    )
