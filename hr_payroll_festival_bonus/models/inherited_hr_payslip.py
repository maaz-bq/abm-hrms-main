# -*- coding: utf-8 -*-

from dateutil.relativedelta import relativedelta
from odoo import api, fields, models
from datetime import timedelta

# Input code used for injected festival bonus
FBONUS_INPUT_CODE = 'FBONUS'


class InheritHRPayslipsBatches(models.Model):
    _inherit = 'hr.payslip.run'

    type = fields.Selection([
        ("0", "Regular Salary"),
        ("1", "Festival Bonus"),
        ("2", "Salary With Bonus"),
    ], "Type", required=True, default="0")
    festival_date = fields.Date('Festival Date')
    festival_type_id = fields.Many2one(
        'hr.festival.type',
        string='Festival Type',
        domain="[('active', '=', True), ('state', '=', 'approved')]",
        help='Select festival for bonus rules (Eid-ul-Fitr, Eid-ul-Adha, etc.)',
    )


class InheritHRPayslip(models.Model):
    _inherit = 'hr.payslip'

    def _get_default_type(self):
        if self.payslip_run_id:
            self.type = self.payslip_run_id.type
            return self.type
        return "0"

    type = fields.Selection([
        ("0", "Regular Salary"),
        ("1", "Festival Bonus"),
        ("2", "Salary With Bonus"),
    ], "Type", required=True, default=_get_default_type)

    festival_date = fields.Date(
        'Festival Date',
        related='payslip_run_id.festival_date',
        store=True,
        readonly=False,
    )
    festival_type_id = fields.Many2one(
        'hr.festival.type',
        string='Festival Type',
        related='payslip_run_id.festival_type_id',
        store=True,
        readonly=False,
    )
    festival_bonus_percentage = fields.Float(
        string='Bonus %',
        digits='Payroll',
        help='Festival bonus percentage applied (from matching rule). Set on compute.',
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Set type and festival_type_id from batch when creating from wizard"""
        for vals in vals_list:
            if vals.get('payslip_run_id'):
                batch = self.env['hr.payslip.run'].browse(vals['payslip_run_id'])
                if batch.exists():
                    if 'type' not in vals and hasattr(batch, 'type'):
                        vals['type'] = batch.type
                    if 'festival_type_id' not in vals and hasattr(batch, 'festival_type_id'):
                        vals['festival_type_id'] = batch.festival_type_id.id
        return super().create(vals_list)

    def action_compute_sheet(self):
        """Inject festival bonus into inputs before standard compute when type is Festival or Salary+Bonus"""
        for payslip in self:
            if payslip.type in ('1', '2'):
                payslip._inject_festival_bonus_input()
        return super().action_compute_sheet()

    def _inject_festival_bonus_input(self):
        """
        Inject festival bonus amount into input_line_ids when type is Festival Bonus or Salary with Bonus.
        Amount is computed from festival type rules based on length_of_service (percentage of wage only).
        """
        self.ensure_one()
        if self.type not in ('1', '2'):
            return
        self.festival_bonus_percentage = 0.0
        if not self.employee_id or not self.contract_id:
            return

        festival_type = self.festival_type_id
        if not festival_type or not festival_type.rule_ids:
            return

        # Length of service in months as of the festival date, if available.
        # Fall back to precomputed employee seniority fields when festival_date
        # or employment start date are not available.
        length_months = 0

        # Prefer calculating from employee join date to festival_date
        if self.festival_date:
            start_date = getattr(self.employee_id, 'initial_employment_date', False) or self.contract_id.date_start
            if start_date:
                effective_date = self.festival_date + timedelta(days=1)
                delta = relativedelta(effective_date, start_date)
                length_months = (delta.years or 0) * 12 + (delta.months or 0)

        # Find matching rule by length of service (non-overlapping, first by sequence if multiple)
        # max_months == -1 means unlimited (no upper limit)
        matching_rules = festival_type.rule_ids.filtered(
            lambda r: r.min_months <= length_months
            and (r.max_months == -1 or length_months <= r.max_months)
        )
        if not matching_rules:
            return

        rule = matching_rules.sorted('sequence')[0]
        self.festival_bonus_percentage = rule.amount_value

        # Amount type is percentage only: amount = wage * (percentage / 100)
        wage = self.contract_id.wage or 0
        amount = wage * (rule.amount_value / 100.0)

        # Remove existing FBONUS input if any; add new one; preserve other inputs.
        # Always use (6, 0, ids) first so the relation is set explicitly; when only FBONUS
        # exists, keep_lines is empty and (6, 0, []) clears it, so we get exactly one FBONUS.
        keep_lines = self.input_line_ids.filtered(lambda l: l.code != FBONUS_INPUT_CODE)
        new_vals = {
            'name': festival_type.name,
            'code': FBONUS_INPUT_CODE,
            'amount': amount,
            'contract_id': self.contract_id.id,
            'date_from': self.date_from,
            'date_to': self.date_to,
        }
        commands = [(6, 0, keep_lines.ids), (0, 0, new_vals)]
        self.input_line_ids = commands
