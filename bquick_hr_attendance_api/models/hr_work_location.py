# -*- coding: utf-8 -*-
from odoo import fields, models


class HrWorkLocation(models.Model):
    _name = 'hr.work.location'
    _inherit = ['hr.work.location', 'mail.thread']

    latitude = fields.Float(string='Latitude', digits=(10, 7), tracking=True)
    longitude = fields.Float(string='Longitude', digits=(10, 7), tracking=True)
