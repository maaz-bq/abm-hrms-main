# -*- coding: utf-8 -*-
"""Ensure OT employee_id is not model-readonly after field definition change."""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    field = env['ir.model.fields'].search([
        ('model', '=', 'hr.ot.requisition'),
        ('name', '=', 'employee_id'),
    ], limit=1)
    if field and field.readonly:
        field.sudo().write({'readonly': False})
        _logger.info(
            'hr_overtime_requisition: cleared ir.model.fields.readonly on '
            'hr.ot.requisition.employee_id'
        )
