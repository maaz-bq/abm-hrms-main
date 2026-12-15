# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrPayslipRun(models.Model):
    _inherit = 'hr.payslip.run'

    zi_sj_package_ids = fields.One2many(
        'zi.salary.journal.package',
        'payslip_run_id',
        string='Salary journal packages',
    )
    zi_sj_package_count = fields.Integer(
        compute='_compute_zi_sj_package_count',
        string='Journal packages',
    )

    @api.depends('zi_sj_package_ids')
    def _compute_zi_sj_package_count(self):
        for run in self:
            run.zi_sj_package_count = len(run.zi_sj_package_ids)

    def action_payslip_run(self):
        """Block Set to Draft while journal packages still exist."""
        blocked = self.filtered('zi_sj_package_ids')
        if blocked:
            names = ', '.join(blocked.mapped('name')[:5])
            raise UserError(_(
                'Cannot set payslip batch to draft while Journal Packages exist '
                '(%s). Delete draft packages first (or leave Sent packages and '
                'do not reset this batch).'
            ) % names)
        return super().action_payslip_run()

    def action_zi_salary_journal_prepare(self):
        self.ensure_one()
        self.env['zi.salary.journal.package'].prepare_for_run(self)
        return self.action_zi_salary_journal_open_packages()

    def action_zi_salary_journal_open_packages(self):
        self.ensure_one()
        packages = self.zi_sj_package_ids
        if not packages:
            return self.action_zi_salary_journal_prepare()
        action = {
            'type': 'ir.actions.act_window',
            'name': 'Journal Packages',
            'res_model': 'zi.salary.journal.package',
            'domain': [('payslip_run_id', '=', self.id)],
            'context': {'default_payslip_run_id': self.id},
            'target': 'current',
        }
        if len(packages) == 1:
            action['res_id'] = packages.id
            action['view_mode'] = 'form'
        else:
            action['view_mode'] = 'list,form'
        return action
