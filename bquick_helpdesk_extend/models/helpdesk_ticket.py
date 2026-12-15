# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import models
from odoo.exceptions import UserError
from odoo.tools.translate import _


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    def unlink(self):
        raise UserError(
            _("Helpdesk tickets cannot be deleted.")
        )
