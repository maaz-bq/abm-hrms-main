# -*- coding: utf-8 -*-
from odoo import fields, models

from odoo.addons.hr_staged_approval.models.staged_approval_mixin import (
    APPROVAL_STAGE_SELECTION,
)


class EmployeeOtApprobation(models.Model):
    _inherit = 'hr.employee.ot.approbation'

    approval_stage = fields.Selection(
        selection=APPROVAL_STAGE_SELECTION,
        string='Approval Stage',
    )
