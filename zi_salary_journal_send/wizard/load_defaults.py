# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import UserError


class ZiSalaryJournalLoadDefaults(models.TransientModel):
    """Admin-only seed of Accrual / layout / bank defaults for selected companies."""

    _name = 'zi.salary.journal.load.defaults'
    _description = 'Load salary journal defaults'

    company_ids = fields.Many2many(
        'res.company',
        string='Companies',
        required=True,
        default=lambda self: self.env.company,
        help='Defaults are created only when missing. Existing rows are never '
             'updated or duplicated.',
    )

    def action_load(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise UserError(_('Only Settings administrators can load defaults.'))
        if not self.company_ids:
            raise UserError(_('Select at least one company.'))

        # Seed as sudo: Settings admins may not have Payroll ACL on salary rules /
        # structures / banks, but they own this technical wizard.
        MapDefaults = self.env['zi.salary.journal.account.map.defaults'].sudo()
        Layout = self.env['zi.salary.journal.layout.config'].sudo()
        BankMap = self.env['zi.salary.journal.bank.map'].sudo()
        CashMap = self.env['zi.salary.journal.cash.map'].sudo()

        map_count = layout_count = bank_count = cash_count = 0
        for company in self.company_ids:
            map_count += len(MapDefaults.ensure_defaults(company))
            layout_count += len(Layout.ensure_defaults(company))
            bank_count += len(BankMap.ensure_defaults(company))
            cash_count += len(CashMap.ensure_defaults(company))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Salary journal defaults'),
                'message': _(
                    'Created %(maps)s account map, %(layouts)s layout, '
                    '%(banks)s bank map, %(cash)s cash box row(s) for '
                    '%(companies)s. Existing rows were left unchanged.'
                ) % {
                    'maps': map_count,
                    'layouts': layout_count,
                    'banks': bank_count,
                    'cash': cash_count,
                    'companies': len(self.company_ids),
                },
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
