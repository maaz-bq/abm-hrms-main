# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .layouts import (
    ACCRUED_SALARY,
    ADVANCE_SALARY,
    AEL_ACCRUED_SALARY,
    AEL_ADVANCE_SALARY,
    AEL_CASH_HEAD_OFFICE,
    AEL_EMPLOYEE_LOAN,
    AEL_JOURNAL_BPV,
    AEL_JOURNAL_CPV,
    AEL_JOURNAL_JRV,
    AEL_PF_EXPENSE,
    AEL_PF_PAYABLE,
    AEL_STAMP,
    AEL_TDS_PAYABLE,
    CASH_HEAD_OFFICE,
    GDL_ACCRUED_SALARY,
    GDL_CASH_HEAD_OFFICE,
    GDL_EMPLOYEE_LOAN,
    GDL_PF_EXPENSE,
    GDL_PF_PAYABLE,
    GDL_STAMP,
    GDL_TDS_PAYABLE,
    EMPLOYEE_LOAN,
    JOURNAL_BPV,
    JOURNAL_CPV,
    JOURNAL_JRV,
    LAYOUT_ADVANCE,
    LAYOUT_BNET,
    LAYOUT_CNET,
    LAYOUT_LABELS,
    LAYOUT_LOAN,
    LAYOUT_ORDER,
    LAYOUT_PF_COMPANY,
    LAYOUT_PF_EMPLOYEE,
    LAYOUT_TDS,
    PF_EXPENSE,
    PF_PAYABLE,
    REVENUE_STAMP,
    TDS_PAYABLE,
    company_profile,
)
from .account_map import normalize_account_code


class ZiSalaryJournalLayoutConfig(models.Model):
    """Per-company settings for each salary-journal layout (non-structure map)."""

    _name = 'zi.salary.journal.layout.config'
    _description = 'Salary journal layout configuration'
    _order = 'company_id, sequence, layout'

    name = fields.Char(compute='_compute_name', store=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', required=True, index=True,
        default=lambda self: self.env.company,
    )
    layout = fields.Selection(
        [
            ('accrual', 'Accrual'),
            ('tds', 'TDS'),
            ('pf_employee', 'PF employee'),
            ('pf_company', 'PF company'),
            ('loan', 'Loan'),
            ('advance', 'Advance salary'),
            ('bnet', 'Bank net'),
            ('cnet', 'Cash net'),
        ],
        required=True,
        index=True,
    )
    sequence = fields.Integer(default=10)
    rule_code = fields.Char(
        string='Payslip rule code',
        required=True,
        help='HRMS salary rule code whose payslip lines feed this layout '
             '(e.g. TDS, PF, LOAN, ADVS, BNET, CNET).',
    )
    journal_code = fields.Char(
        string='ERP journal code',
        required=True,
        help='Company ERP journal code (JRV, BPV, CPV, …).',
    )
    line_mode = fields.Selection(
        [
            ('accrual', 'Accrual: one voucher per structure or site'),
            ('accrual_consolidated', 'Accrual: one voucher for all structures and sites'),
            ('employee_both', 'Employee both sides'),
            ('pf_company', 'Company debit + employee credits'),
            ('bnet', 'Employee debits + company bank credit'),
            ('cnet', 'Employee debits + cash + stamp credits'),
        ],
        required=True,
    )
    debit_account_code = fields.Char(
        string='Debit account code',
        help='ERP account on the debit side (often Accrued Salary). '
             'Not used on Accrual: expense accounts come from Account mapping.',
    )
    credit_account_code = fields.Char(
        string='Credit account code',
        help='ERP credit account. Leave empty for Bank net (uses bank map) '
             'and Cash net (uses company cash account).',
    )
    stamp_account_code = fields.Char(
        string='Stamp account code',
        help='Revenue stamp credit account for Cash net. Ignored otherwise.',
    )
    stamp_rule_code = fields.Char(
        string='Stamp rule code',
        default='STMP',
        help='Payslip rule code for stamp amounts (Cash net).',
    )
    cash_by_employee = fields.Boolean(
        string='Cash line per employee',
        help='Credit the cash account once per employee. Leave this off when '
             'the cash voucher has one company credit for the whole box.',
    )
    one_cash_voucher = fields.Boolean(
        string='One cash voucher',
        default=False,
        help='Merge all Cash net cash boxes into one CPV. Employees keep their '
             'mapped cash accounts on the lines. Stamp stays on its own voucher '
             'when that is enabled. Leave this off to keep per-box or '
             'voucher-group splits. Set per company; no company name hardcode.',
    )
    stamp_separate = fields.Boolean(
        string='Stamp on its own voucher',
        help='Post the stamp rule as its own journal voucher. '
             'Leave this off when the stamp is a line on the cash voucher.',
    )
    stamp_journal_code = fields.Char(
        string='Stamp journal code',
        help='ERP journal for the separate stamp voucher. '
             'Used only when stamp is on its own voucher.',
    )
    drop_fraction = fields.Boolean(
        string='Drop fraction',
        help='Floor amounts (PF employee / PF company on WBL).',
    )
    post_reverse = fields.Boolean(
        string='Post reverse voucher',
        default=False,
        help='When set on PF employee or PF company, prepare also posts a '
             'second voucher in the same package with debit and credit '
             'amounts swapped (same accounts and partners). Used for the '
             'PF loan-account transfer. Enable per company; no code change '
             'needed for AEL or WBL later.',
    )

    _sql_constraints = [
        (
            'uniq_company_layout',
            'unique(company_id, layout)',
            'A layout configuration already exists for this company and layout.',
        ),
    ]

    @api.depends('layout', 'company_id', 'rule_code')
    def _compute_name(self):
        for row in self:
            label = LAYOUT_LABELS.get(row.layout, row.layout or '')
            row.name = '%s / %s' % (row.company_id.name or '', label)

    @api.constrains('layout', 'line_mode', 'debit_account_code')
    def _check_layout_line_mode(self):
        accrual_modes = ('accrual', 'accrual_consolidated')
        for row in self:
            if row.layout == 'accrual':
                if row.line_mode not in accrual_modes:
                    raise ValidationError(_(
                        'The Accrual layout needs an Accrual line mode.'
                    ))
                continue
            if row.line_mode in accrual_modes:
                raise ValidationError(_(
                    'Accrual line modes are only for the Accrual layout.'
                ))
            if not (row.debit_account_code or '').strip():
                raise ValidationError(_(
                    'Set the debit account code for layout %s.'
                ) % LAYOUT_LABELS.get(row.layout, row.layout))

    @api.onchange('layout')
    def _onchange_layout_accrual(self):
        if self.layout == 'accrual':
            self.rule_code = 'PAY'
            self.journal_code = self.journal_code or 'JRV'
            if self.line_mode not in ('accrual', 'accrual_consolidated'):
                self.line_mode = 'accrual_consolidated'

    @api.model
    def accrual_one_voucher(self, company):
        """True when the company's Accrual row asks for one voucher."""
        config = self.get_for_layout(company, 'accrual')
        return bool(config) and config.line_mode == 'accrual_consolidated'

    @api.model
    def cnet_one_voucher(self, company):
        """True when the company's Cash net row asks for one CPV."""
        config = self.get_for_layout(company, LAYOUT_CNET)
        return bool(config) and config.one_cash_voucher

    @api.onchange('debit_account_code', 'credit_account_code', 'stamp_account_code')
    def _onchange_normalize_codes(self):
        self.debit_account_code = normalize_account_code(self.debit_account_code)
        self.credit_account_code = normalize_account_code(self.credit_account_code)
        self.stamp_account_code = normalize_account_code(self.stamp_account_code)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            for key in ('debit_account_code', 'credit_account_code', 'stamp_account_code'):
                if key in vals:
                    vals[key] = normalize_account_code(vals.get(key))
            if 'rule_code' in vals and vals['rule_code']:
                vals['rule_code'] = vals['rule_code'].strip().upper()
            if 'journal_code' in vals and vals['journal_code']:
                vals['journal_code'] = vals['journal_code'].strip().upper()
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        for key in ('debit_account_code', 'credit_account_code', 'stamp_account_code'):
            if key in vals:
                vals[key] = normalize_account_code(vals.get(key))
        if vals.get('rule_code'):
            vals['rule_code'] = vals['rule_code'].strip().upper()
        if vals.get('journal_code'):
            vals['journal_code'] = vals['journal_code'].strip().upper()
        return super().write(vals)

    @api.model
    def get_for_layout(self, company, layout):
        """Return active config for company+layout, or empty recordset."""
        if not company or not layout:
            return self.browse()
        return self.search([
            ('company_id', '=', company.id),
            ('layout', '=', layout),
            ('active', '=', True),
        ], limit=1)

    @api.model
    def ensure_defaults(self, company):
        """Seed missing layout rows for Water Birds, ABM Engineering, or Green Dot."""
        if not company:
            return self.browse()
        profile = company_profile(company)
        if profile == 'ael':
            return self._ensure_ael_defaults(company)
        if profile == 'gdl':
            return self._ensure_gdl_defaults(company)
        if profile != 'wbl':
            return self.browse()
        defaults = (
            (LAYOUT_TDS, 10, 'TDS', JOURNAL_JRV, 'employee_both',
             ACCRUED_SALARY, TDS_PAYABLE, '', False, False),
            (LAYOUT_PF_EMPLOYEE, 20, 'PF', JOURNAL_JRV, 'employee_both',
             ACCRUED_SALARY, PF_PAYABLE, '', True, False),
            (LAYOUT_PF_COMPANY, 30, 'PF', JOURNAL_JRV, 'pf_company',
             PF_EXPENSE, PF_PAYABLE, '', True, False),
            (LAYOUT_LOAN, 40, 'LOAN', JOURNAL_JRV, 'employee_both',
             ACCRUED_SALARY, EMPLOYEE_LOAN, '', False, False),
            (LAYOUT_ADVANCE, 50, 'ADVS', JOURNAL_JRV, 'employee_both',
             ACCRUED_SALARY, ADVANCE_SALARY, '', False, False),
            (LAYOUT_BNET, 60, 'BNET', JOURNAL_BPV, 'bnet',
             ACCRUED_SALARY, '', '', False, False),
            (LAYOUT_CNET, 70, 'CNET', JOURNAL_CPV, 'cnet',
             ACCRUED_SALARY, CASH_HEAD_OFFICE, REVENUE_STAMP, False, False),
        )
        created = self.browse()
        for (
            layout, seq, rule, journal, mode, debit, credit, stamp, drop, reverse,
        ) in defaults:
            existing = self.search([
                ('company_id', '=', company.id),
                ('layout', '=', layout),
            ], limit=1)
            if existing:
                continue
            created |= self.create({
                'company_id': company.id,
                'layout': layout,
                'sequence': seq,
                'rule_code': rule,
                'journal_code': journal,
                'line_mode': mode,
                'debit_account_code': debit,
                'credit_account_code': credit,
                'stamp_account_code': stamp,
                'stamp_rule_code': 'STMP',
                'drop_fraction': drop,
                'post_reverse': reverse,
            })
        if not (company.zi_sj_cash_account_code or '').strip():
            company.zi_sj_cash_account_code = CASH_HEAD_OFFICE
        return created

    @api.model
    def _ensure_ael_defaults(self, company):
        """AEL journals and accounts. Stamp is its own JRVR1, not a cash line."""
        defaults = (
            (LAYOUT_TDS, 10, 'TDS', AEL_JOURNAL_JRV, 'employee_both',
             AEL_ACCRUED_SALARY, AEL_TDS_PAYABLE, '', False, False, '', False, False),
            (LAYOUT_PF_EMPLOYEE, 20, 'PF', AEL_JOURNAL_JRV, 'employee_both',
             AEL_ACCRUED_SALARY, AEL_PF_PAYABLE, '', True, False, '', False, False),
            (LAYOUT_PF_COMPANY, 30, 'PF', AEL_JOURNAL_JRV, 'pf_company',
             AEL_PF_EXPENSE, AEL_PF_PAYABLE, '', True, False, '', False, False),
            (LAYOUT_LOAN, 40, 'LOAN', AEL_JOURNAL_JRV, 'employee_both',
             AEL_ACCRUED_SALARY, AEL_EMPLOYEE_LOAN, '', False, False, '', False, False),
            (LAYOUT_ADVANCE, 50, 'ADVS', AEL_JOURNAL_JRV, 'employee_both',
             AEL_ACCRUED_SALARY, AEL_ADVANCE_SALARY, '', False, False, '', False, False),
            (LAYOUT_BNET, 60, 'BNET', AEL_JOURNAL_BPV, 'bnet',
             AEL_ACCRUED_SALARY, '', '', False, False, '', False, False),
            (LAYOUT_CNET, 70, 'CNET', AEL_JOURNAL_CPV, 'cnet',
             AEL_ACCRUED_SALARY, AEL_CASH_HEAD_OFFICE, AEL_STAMP,
             False, True, AEL_JOURNAL_JRV, False, False),
        )
        created = self.browse()
        for (
            layout, seq, rule, journal, mode, debit, credit, stamp,
            drop, separate, stamp_journal, reverse, one_cash,
        ) in defaults:
            existing = self.search([
                ('company_id', '=', company.id),
                ('layout', '=', layout),
            ], limit=1)
            if existing:
                continue
            created |= self.create({
                'company_id': company.id,
                'layout': layout,
                'sequence': seq,
                'rule_code': rule,
                'journal_code': journal,
                'line_mode': mode,
                'debit_account_code': debit,
                'credit_account_code': credit,
                'stamp_account_code': stamp,
                'stamp_rule_code': 'STMP',
                'drop_fraction': drop,
                'stamp_separate': separate,
                'stamp_journal_code': stamp_journal,
                'cash_by_employee': False,
                'one_cash_voucher': one_cash,
                'post_reverse': reverse,
            })
        cash = (company.zi_sj_cash_account_code or '').strip()
        if not cash or cash == CASH_HEAD_OFFICE:
            company.zi_sj_cash_account_code = AEL_CASH_HEAD_OFFICE
        return created

    @api.model
    def _ensure_gdl_defaults(self, company):
        """GDL journals JRV/BPV/CPV. No advance recovery. Stamp is its own JRV.

        September books fold the stamp into the accrual voucher. The receiver
        posts stamp either on the cash voucher or as its own voucher. Cash
        vouchers on GDL have no stamp line, so the stamp stays off cash.
        Advances are paid against accrued salary when they are given, so the
        payroll run does not clear an advance asset.
        """
        # Last flag: one_cash_voucher (Cash net merges boxes into one CPV).
        defaults = (
            (LAYOUT_TDS, 10, 'TDS', JOURNAL_JRV, 'employee_both',
             GDL_ACCRUED_SALARY, GDL_TDS_PAYABLE, '', False, False, '', False, False),
            (LAYOUT_PF_EMPLOYEE, 20, 'PF', JOURNAL_JRV, 'employee_both',
             GDL_ACCRUED_SALARY, GDL_PF_PAYABLE, '', True, False, '', True, False),
            (LAYOUT_PF_COMPANY, 30, 'PF', JOURNAL_JRV, 'pf_company',
             GDL_PF_EXPENSE, GDL_PF_PAYABLE, '', True, False, '', True, False),
            (LAYOUT_LOAN, 40, 'LOAN', JOURNAL_JRV, 'employee_both',
             GDL_ACCRUED_SALARY, GDL_EMPLOYEE_LOAN, '', False, False, '', False, False),
            (LAYOUT_BNET, 60, 'BNET', JOURNAL_BPV, 'bnet',
             GDL_ACCRUED_SALARY, '', '', False, False, '', False, False),
            (LAYOUT_CNET, 70, 'CNET', JOURNAL_CPV, 'cnet',
             GDL_ACCRUED_SALARY, GDL_CASH_HEAD_OFFICE, GDL_STAMP,
             False, True, JOURNAL_JRV, False, True),
        )
        created = self.browse()
        for (
            layout, seq, rule, journal, mode, debit, credit, stamp,
            drop, separate, stamp_journal, reverse, one_cash,
        ) in defaults:
            existing = self.search([
                ('company_id', '=', company.id),
                ('layout', '=', layout),
            ], limit=1)
            if existing:
                # Enable PF reverse on existing GDL rows when Load defaults runs
                # again after this feature ships (create path skips existing).
                if (
                    layout in (LAYOUT_PF_EMPLOYEE, LAYOUT_PF_COMPANY)
                    and reverse
                    and not existing.post_reverse
                ):
                    existing.post_reverse = True
                # Same for Cash net one-voucher after this field ships.
                if layout == LAYOUT_CNET and one_cash and not existing.one_cash_voucher:
                    existing.one_cash_voucher = True
                continue
            created |= self.create({
                'company_id': company.id,
                'layout': layout,
                'sequence': seq,
                'rule_code': rule,
                'journal_code': journal,
                'line_mode': mode,
                'debit_account_code': debit,
                'credit_account_code': credit,
                'stamp_account_code': stamp,
                'stamp_rule_code': 'STMP',
                'drop_fraction': drop,
                'stamp_separate': separate,
                'stamp_journal_code': stamp_journal,
                'cash_by_employee': False,
                'one_cash_voucher': one_cash,
                'post_reverse': reverse,
            })
        cash = (company.zi_sj_cash_account_code or '').strip()
        if not cash or cash == CASH_HEAD_OFFICE:
            company.zi_sj_cash_account_code = GDL_CASH_HEAD_OFFICE
        return created

    @api.model
    def active_layouts(self, company):
        """Layout keys that have an active config (plus accrual always)."""
        rows = self.search([
            ('company_id', '=', company.id),
            ('active', '=', True),
        ], order='sequence, id')
        # Accrual is driven by account map, not this model.
        return ['accrual'] + [
            r.layout for r in rows
            if r.layout in LAYOUT_ORDER and r.layout != 'accrual'
        ]
