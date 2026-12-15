# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    attendance_checkin_radius = fields.Float(
        string='Check-in Radius',
        help='Meters from an allowed work location. '
             'Used only when the employee has Limit Check-in Location turned on. '
             'Zero means check-in is not limited by location.',
    )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    attendance_checkin_radius = fields.Float(
        related='company_id.attendance_checkin_radius',
        readonly=False,
        string='Check-in Radius',
    )
