# -*- coding: utf-8 -*-
from odoo import api, fields, models

from .layouts import (
    AEL_BANK_DUTCH_BANGLA,
    AEL_BANK_SHAHJALAL,
    AEL_CASH_FACTORY,
    AEL_CASH_FACTORY_LOCATION,
    CASH_HEAD_OFFICE,
    GDL_BANK_ARAFAH,
    GDL_BANK_DUTCH_BANGLA,
    GDL_BANK_SHAHJALAL,
    GDL_CASH_BANANI,
    GDL_CASH_CHITTAGONG,
    GDL_CASH_FACTORY,
    GDL_CASH_HEAD_OFFICE,
    GDL_CASH_KHULNA,
    GDL_CASH_MIRPUR,
    GDL_CASH_UTTARA,
    GDL_BKASH,
    GDL_NAGAD,
    company_profile,
)

# Location Code → cash (or Nagad) GL. Anyone else uses Head Office cash.
_GDL_CASH_BOXES = (
    ('WBL001', GDL_CASH_FACTORY),
    ('WBL102', GDL_CASH_FACTORY),
    ('GDL001', GDL_CASH_BANANI),
    ('AEL079', GDL_CASH_BANANI),
    ('GDL003', GDL_CASH_MIRPUR),
    ('AEL117', GDL_CASH_MIRPUR),
    ('GDL002', GDL_CASH_CHITTAGONG),
    ('GDL186', GDL_CASH_UTTARA),
    ('GDL384', GDL_CASH_UTTARA),
    ('GDL184', GDL_CASH_KHULNA),
    ('GDL195', GDL_NAGAD),
    ('GDL032', GDL_BKASH),
)

# GDL cash net: these locations post on their own cash voucher. Every other
# location shares the second voucher.
GDL_CASH_VOUCHER_GROUP = 'GDL228-GDL004'
_GDL_CASH_GROUPED = (
    ('GDL228', GDL_CASH_HEAD_OFFICE, GDL_CASH_VOUCHER_GROUP),
    ('GDL004', GDL_CASH_HEAD_OFFICE, GDL_CASH_VOUCHER_GROUP),
)


class ResCompany(models.Model):
    _inherit = 'res.company'

    zi_sj_cash_account_code = fields.Char(
        string='Salary journal cash account',
        default=CASH_HEAD_OFFICE,
        help='Company ERP cash account code for Cash net (CPV) credit. '
             'Default WBL Head Office cash.',
    )


class ZiSalaryJournalCashMap(models.Model):
    """Location Code → cash GL. Empty means the company cash account."""

    _name = 'zi.salary.journal.cash.map'
    _description = 'Salary journal cash box by location'
    _order = 'company_id, location_code'

    company_id = fields.Many2one(
        'res.company', required=True, index=True,
        default=lambda self: self.env.company,
    )
    location_code = fields.Char(
        string='Location Code',
        required=True,
        help='HRMS work location Location Code. Employees here are paid from '
             'this cash account. Everyone else uses the company cash account.',
    )
    account_code = fields.Char(
        string='ERP cash account code',
        required=True,
    )
    voucher_group = fields.Char(
        string='Voucher group',
        help='Locations with the same voucher group are paid on one cash '
             'voucher. When any row of a company has a group, every location '
             'without a group shares one other cash voucher. Leave empty on '
             'every row to keep one cash voucher per cash account.',
    )
    active = fields.Boolean(default=True)

    _sql_constraints = [
        (
            'uniq_company_location',
            'unique(company_id, location_code)',
            'A cash box is already mapped for this company and location.',
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('location_code'):
                vals['location_code'] = vals['location_code'].strip()
            if vals.get('account_code'):
                vals['account_code'] = vals['account_code'].strip()
            if vals.get('voucher_group'):
                vals['voucher_group'] = vals['voucher_group'].strip()
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('voucher_group'):
            vals = dict(vals, voucher_group=vals['voucher_group'].strip())
        return super().write(vals)

    @api.model
    def uses_voucher_groups(self, company):
        if not company:
            return False
        return bool(self.search_count([
            ('company_id', '=', company.id),
            ('active', '=', True),
            ('voucher_group', '!=', False),
            ('voucher_group', '!=', ''),
        ]))

    @api.model
    def find_voucher_group(self, company, location_code):
        code = (location_code or '').strip()
        if not company or not code:
            return ''
        row = self.search([
            ('company_id', '=', company.id),
            ('location_code', '=', code),
            ('active', '=', True),
        ], limit=1)
        return (row.voucher_group or '').strip()

    @api.model
    def find_account_code(self, company, location_code):
        code = (location_code or '').strip()
        if not company or not code:
            return False
        row = self.search([
            ('company_id', '=', company.id),
            ('location_code', '=', code),
            ('active', '=', True),
        ], limit=1)
        return (row.account_code or '').strip() or False

    @api.model
    def ensure_defaults(self, company):
        """Factory cash box for ABM Engineering. Location boxes for Green Dot."""
        profile = company_profile(company)
        if profile == 'gdl':
            return self._ensure_gdl_defaults(company)
        if profile != 'ael':
            return self.browse()
        existing = self.search([
            ('company_id', '=', company.id),
            ('location_code', '=', AEL_CASH_FACTORY_LOCATION),
        ], limit=1)
        if existing:
            return self.browse()
        return self.create({
            'company_id': company.id,
            'location_code': AEL_CASH_FACTORY_LOCATION,
            'account_code': AEL_CASH_FACTORY,
        })

    @api.model
    def _ensure_gdl_defaults(self, company):
        created = self.browse()
        for location_code, account_code in _GDL_CASH_BOXES:
            existing = self.search([
                ('company_id', '=', company.id),
                ('location_code', '=', location_code),
            ], limit=1)
            if existing:
                continue
            created |= self.create({
                'company_id': company.id,
                'location_code': location_code,
                'account_code': account_code,
            })
        for location_code, account_code, group in _GDL_CASH_GROUPED:
            existing = self.search([
                ('company_id', '=', company.id),
                ('location_code', '=', location_code),
            ], limit=1)
            if existing:
                continue
            created |= self.create({
                'company_id': company.id,
                'location_code': location_code,
                'account_code': account_code,
                'voucher_group': group,
            })
        return created


class ZiSalaryJournalBankMap(models.Model):
    _name = 'zi.salary.journal.bank.map'
    _description = 'Salary journal bank → ERP account map'
    _order = 'company_id, bank_id'

    company_id = fields.Many2one(
        'res.company', required=True, index=True,
        default=lambda self: self.env.company,
    )
    bank_id = fields.Many2one('res.bank', string='HRMS bank', required=True, ondelete='restrict')
    account_code = fields.Char(
        string='ERP bank account code',
        required=True,
        help='Company ERP bank GL code credited on Bank net (BPV).',
    )
    active = fields.Boolean(default=True)

    _sql_constraints = [
        (
            'uniq_company_bank',
            'unique(company_id, bank_id)',
            'A bank map row already exists for this company and bank.',
        ),
    ]

    @api.model
    def find_account_code(self, company, bank):
        if not company or not bank:
            return False
        row = self.search([
            ('company_id', '=', company.id),
            ('bank_id', '=', bank.id),
            ('active', '=', True),
        ], limit=1)
        return (row.account_code or '').strip() or False

    @api.model
    def ensure_wbl_defaults(self, company):
        """Create Shahjalal / DBBL / Al-Arafah map rows when matching HRMS banks exist.

        Al-Arafah salary is paid from the same WBL Shahjalal account as
        Sahajalal Islami Bank (11222000-007).
        """
        if not company:
            return self.browse()
        defaults = (
            ('Shahjalal', '11222000-007'),
            ('Sahajalal', '11222000-007'),
            ('Arafah', '11222000-007'),
            ('Dutch Bangla', '11260000-051'),
            ('DBBL', '11260000-051'),
        )
        Bank = self.env['res.bank']
        created = self.browse()
        seen_banks = self.env['res.bank']
        for needle, code in defaults:
            banks = Bank.search([('name', 'ilike', needle)])
            for bank in banks:
                if bank in seen_banks:
                    continue
                seen_banks |= bank
                existing = self.search([
                    ('company_id', '=', company.id),
                    ('bank_id', '=', bank.id),
                ], limit=1)
                if existing:
                    continue
                created |= self.create({
                    'company_id': company.id,
                    'bank_id': bank.id,
                    'account_code': code,
                })
        if not (company.zi_sj_cash_account_code or '').strip():
            company.zi_sj_cash_account_code = CASH_HEAD_OFFICE
        return created

    @api.model
    def ensure_defaults(self, company):
        """Seed the bank chart for Water Birds or ABM Engineering."""
        profile = company_profile(company)
        if profile == 'wbl':
            return self.ensure_wbl_defaults(company)
        if profile == 'ael':
            return self._ensure_ael_defaults(company)
        if profile == 'gdl':
            return self._ensure_gdl_defaults(company)
        return self.browse()

    @api.model
    def _ensure_ael_defaults(self, company):
        """Shahjalal and Jamuna share one GL. Dutch Bangla has its own.

        Al-Arafah is not seeded. Those employees are paid from cash in the
        posted books, so a bank row would send them to the wrong voucher.
        """
        defaults = (
            ('Shahjalal', AEL_BANK_SHAHJALAL),
            ('Sahajalal', AEL_BANK_SHAHJALAL),
            ('Jamuna', AEL_BANK_SHAHJALAL),
            ('Dutch Bangla', AEL_BANK_DUTCH_BANGLA),
            ('DBBL', AEL_BANK_DUTCH_BANGLA),
        )
        return self._create_bank_rows(company, defaults)

    @api.model
    def _ensure_gdl_defaults(self, company):
        """Shahjalal, Dutch Bangla, and Al-Arafah each have their own GL.

        Al-Arafah is not folded into Shahjalal. September paid it from
        12210000-022.
        """
        defaults = (
            ('Shahjalal', GDL_BANK_SHAHJALAL),
            ('Sahajalal', GDL_BANK_SHAHJALAL),
            ('Dutch Bangla', GDL_BANK_DUTCH_BANGLA),
            ('DBBL', GDL_BANK_DUTCH_BANGLA),
            ('Arafah', GDL_BANK_ARAFAH),
        )
        return self._create_bank_rows(company, defaults)

    @api.model
    def _create_bank_rows(self, company, defaults):
        Bank = self.env['res.bank']
        created = self.browse()
        seen_banks = self.env['res.bank']
        for needle, code in defaults:
            for bank in Bank.search([('name', 'ilike', needle)]):
                if bank in seen_banks:
                    continue
                seen_banks |= bank
                existing = self.search([
                    ('company_id', '=', company.id),
                    ('bank_id', '=', bank.id),
                ], limit=1)
                if existing:
                    continue
                created |= self.create({
                    'company_id': company.id,
                    'bank_id': bank.id,
                    'account_code': code,
                })
        return created
