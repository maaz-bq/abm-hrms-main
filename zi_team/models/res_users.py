# -*- coding: utf-8 -*-
from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    ael_user_id = fields.Integer(
        string='AEL user id',
        help='res.users.id on the AEL Odoo 13 database. Manual. Leave 0 if this user cannot use AEL.',
    )
    wbl_user_id = fields.Integer(
        string='WBL user id',
        help='res.users.id on the WBL Odoo 13 database. Manual. Leave 0 if this user cannot use WBL.',
    )
    gdl_user_id = fields.Integer(
        string='GDL user id',
        help='res.users.id on the GDL Odoo 13 database. Manual. Leave 0 if this user cannot use GDL.',
    )
    allow_sales = fields.Boolean(
        string='Allow sales',
        default=False,
        help='When set, the ZI Team app may show sales features for this user.',
    )
    track_location = fields.Boolean(
        string='Track location',
        default=False,
        help='When set, the ZI Team app may track this user’s location.',
    )

    @property
    def SELF_READABLE_FIELDS(self):
        return super().SELF_READABLE_FIELDS + [
            'allow_sales',
            'track_location',
        ]
