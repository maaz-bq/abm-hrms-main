# -*- coding: utf-8 -*-
"""Re-strip officer allocation create after -u all restores core hr_holidays ACLs."""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.hr_holidays_multi_levels_approval_staged.hooks import (
        force_officer_allocation_rules,
    )
    force_officer_allocation_rules(env)
    _logger.info(
        'hr_holidays_multi_levels_approval_staged: re-forced allocation '
        'create rights to staged approvers / administrator only'
    )
