# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import models
from odoo.exceptions import UserError
from odoo.tools.translate import _

from ..friend_constants import user_is_friend
from ..friend_portal_signup_pdf import PORTAL_SIGNUP_PDF_REPORT_NAME
from ..friend_portal_validation import portal_pdf_render_lang


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _render_qweb_pdf(self, report_ref, res_ids=None, data=None):
        report = self._get_report(report_ref)
        if report.report_name == PORTAL_SIGNUP_PDF_REPORT_NAME:
            users = self.env["res.users"].browse(res_ids or [])
            non_friend = users.filtered(lambda user: not user_is_friend(user))
            if non_friend:
                raise UserError(
                    _("This PDF is only available for ZI Bondhu users.")
                )
            lang = portal_pdf_render_lang(self.env)
            return super(
                IrActionsReport, self.with_context(lang=lang)
            )._render_qweb_pdf(report_ref, res_ids=res_ids, data=data)
        return super()._render_qweb_pdf(report_ref, res_ids=res_ids, data=data)
