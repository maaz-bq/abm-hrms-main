# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import models

from odoo.addons.ssl_sms_gateway.tools.ssl_sms_api import SslWirelessSmsApi


class ResCompany(models.Model):
    _inherit = "res.company"

    def _get_sms_api_class(self):
        self.ensure_one()
        if self.env["ssl.sms.config"].sudo().search_count([("active", "=", True)]):
            return SslWirelessSmsApi
        return super()._get_sms_api_class()
