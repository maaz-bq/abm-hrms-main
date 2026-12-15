# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import models


class SmsSms(models.Model):
    _inherit = "sms.sms"

    def _split_by_api(self):
        batches = {}
        for sms in self:
            company = sms._get_sms_company()
            batches.setdefault(company, self.env["sms.sms"])
            batches[company] |= sms
        for company, company_sms in batches.items():
            sms_api = company._get_sms_api_class()(self.env)
            sms_api._set_company(company)
            yield sms_api, company_sms
