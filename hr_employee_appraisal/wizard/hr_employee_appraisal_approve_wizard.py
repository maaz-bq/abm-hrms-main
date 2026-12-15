# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrEmployeeAppraisalApproveWizard(models.TransientModel):
    _name = "hr.employee.appraisal.approve.wizard"
    _description = "Approve Employee Appraisal"

    appraisal_id = fields.Many2one(
        "hr.employee.appraisal",
        string="Appraisal",
        required=True,
        ondelete="cascade",
        default=lambda self: self.env.context.get("active_id"),
    )
    total_employees = fields.Integer(
        string="Total Employees",
        compute="_compute_summary",
        readonly=True,
    )
    total_job_changes = fields.Integer(
        string="Total Job Changes",
        compute="_compute_summary",
        readonly=True,
    )
    total_delta_wage = fields.Float(
        string="Total Δ Wage",
        compute="_compute_summary",
        readonly=True,
        digits="Payroll",
    )
    effective_date = fields.Date(
        string="Effective Date",
        required=True,
        help="When the new contracts will start.",
    )

    @api.depends("appraisal_id")
    def _compute_summary(self):
        for wiz in self:
            if wiz.appraisal_id:
                wiz.total_employees = wiz.appraisal_id.line_count
                wiz.total_job_changes = wiz.appraisal_id.job_change_count
                wiz.total_delta_wage = wiz.appraisal_id.total_wage_diff
            else:
                wiz.total_employees = 0
                wiz.total_job_changes = 0
                wiz.total_delta_wage = 0.0

    def action_apply(self):
        self.ensure_one()
        appraisal = self.appraisal_id
        if not appraisal:
            raise UserError(_("No appraisal was provided."))
        if not self.effective_date:
            raise UserError(_("Please set the Effective Date."))

        appraisal.write({"effective_date": self.effective_date})
        appraisal.action_approve()
        return {"type": "ir.actions.act_window_close"}
