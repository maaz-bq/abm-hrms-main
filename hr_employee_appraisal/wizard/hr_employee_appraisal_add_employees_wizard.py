# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrEmployeeAppraisalAddEmployeesWizard(models.TransientModel):
    _name = "hr.employee.appraisal.add.employees.wizard"
    _description = "Add Employees to Employee Appraisal"

    appraisal_id = fields.Many2one(
        "hr.employee.appraisal",
        string="Appraisal",
        required=True,
        ondelete="cascade",
        default=lambda self: self.env.context.get("active_id"),
    )
    company_id = fields.Many2one(
        "res.company",
        related="appraisal_id.company_id",
        readonly=True,
    )
    employee_ids = fields.Many2many(
        "hr.employee",
        string="Employees",
        required=True,
        domain="[('company_id', '=', company_id), ('id', 'not in', existing_employee_ids)]",
    )
    existing_employee_ids = fields.Many2many(
        "hr.employee",
        compute="_compute_existing_employee_ids",
        readonly=True,
    )

    @api.depends("appraisal_id", "appraisal_id.contract_line_ids", "appraisal_id.contract_line_ids.employee_id")
    def _compute_existing_employee_ids(self):
        for wiz in self:
            wiz.existing_employee_ids = wiz.appraisal_id.contract_line_ids.mapped("employee_id")

    def action_process(self):
        self.ensure_one()
        appraisal = self.appraisal_id
        if not appraisal:
            raise UserError(_("No appraisal was provided. Please reopen the wizard from an appraisal."))
        if appraisal.state not in ("draft", "contract_generated"):
            raise UserError(_("You can only add employees when the appraisal is in Draft or Contract Generated state."))

        existing_emp_ids = set(appraisal.contract_line_ids.mapped("employee_id").ids)

        Contract = self.env["hr.contract"]
        to_create = []
        skipped_no_contract = []
        skipped_duplicates = []

        for emp in self.employee_ids:
            if emp.id in existing_emp_ids:
                skipped_duplicates.append(emp.name)
                continue

            running_contract = Contract.search(
                [
                    ("employee_id", "=", emp.id),
                    ("state", "=", "open"),
                    ("company_id", "=", appraisal.company_id.id),
                ],
                limit=1,
                order="date_start desc",
            )
            if not running_contract:
                skipped_no_contract.append(emp.name)
                continue

            to_create.append(
                {
                    "appraisal_id": appraisal.id,
                    "employee_id": emp.id,
                }
            )

        if to_create:
            self.env["hr.employee.appraisal.line"].create(to_create)

        # Log skipped employees in chatter (non-blocking)
        if skipped_duplicates or skipped_no_contract:
            parts = []
            if skipped_duplicates:
                parts.append(
                    _("Skipped (already added): %s") % ", ".join(sorted(set(skipped_duplicates)))
                )
            if skipped_no_contract:
                parts.append(
                    _("Skipped (no running contract): %s") % ", ".join(sorted(set(skipped_no_contract)))
                )
            appraisal.message_post(body="\n".join(parts))

        # Close the wizard dialog (ir.actions.act_window_close as in Odoo 18)
        return {"type": "ir.actions.act_window_close"}

