# -*- coding: utf-8 -*-
"""Force officer allocation record-rule domains (core rules are noupdate=1)."""

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.hr_holidays_multi_levels_approval_staged.hooks import (
        force_officer_allocation_rules,
    )
    force_officer_allocation_rules(env)
    _logger.info(
        'hr_holidays_multi_levels_approval_staged: forced supervised '
        'allocation officer record rules'
    )
