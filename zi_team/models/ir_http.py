# -*- coding: utf-8 -*-
from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        """Include ZI Team ERP mapping and app flags on authenticate / get_session_info."""
        info = super().session_info()
        if info.get('uid'):
            user = self.env.user
            info['ael_user_id'] = int(user.ael_user_id or 0)
            info['wbl_user_id'] = int(user.wbl_user_id or 0)
            info['gdl_user_id'] = int(user.gdl_user_id or 0)
            info['allow_sales'] = bool(user.allow_sales)
            info['track_location'] = bool(user.track_location)
            info['erp_backends'] = self.env['hrms.erp.backend'].sudo().list_allowed_for_user(user)
        else:
            info['ael_user_id'] = 0
            info['wbl_user_id'] = 0
            info['gdl_user_id'] = 0
            info['allow_sales'] = False
            info['track_location'] = False
            info['erp_backends'] = []
        return info
