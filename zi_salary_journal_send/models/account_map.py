# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


def normalize_account_code(value):
    """Strip spaces and replace '.' with '-' for ERP CoA match."""
    code = (value or '').strip()
    if not code:
        return ''
    return code.replace('.', '-')


class ZiSalaryJournalAccountMap(models.Model):
    """Structure-scoped (and optionally location-scoped) salary account codes.

    Send uses these ERP account **codes**, not local HRMS journal lines.
    See docs/abm-hrms/07 §4.
    """

    _name = 'zi.salary.journal.account.map'
    _description = 'Salary journal account mapping'
    _order = 'company_id, structure_id, salary_rule_id, location_scope, location_code'

    name = fields.Char(compute='_compute_name', store=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company',
        required=True,
        index=True,
        default=lambda self: self.env.company,
    )
    structure_id = fields.Many2one(
        'hr.payroll.structure',
        string='Salary structure',
        required=True,
        index=True,
        ondelete='restrict',
        domain="[('company_id', 'in', [company_id, False])]",
    )
    salary_rule_id = fields.Many2one(
        'hr.salary.rule',
        string='Salary rule',
        required=True,
        index=True,
        ondelete='restrict',
    )
    location_scope = fields.Selection(
        [
            ('structure', 'Whole structure'),
            ('location_code', 'Matching Location Code'),
            ('each_work_location', 'Each work location (Project)'),
        ],
        string='Location scope',
        required=True,
        default='structure',
        help=(
            'Whole structure: one slice for the structure.\n'
            'Matching Location Code: only employees whose work location '
            'Location Code equals this row.\n'
            'Each work location: one slice per employee work location '
            '(Project sites); expense account is the same for every site.'
        ),
    )
    location_code = fields.Char(
        string='Location Code',
        default='',
        help='Required when Location scope is Matching Location Code. '
             'Must match HRMS work location Location Code / ERP Location No.',
    )
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        ondelete='restrict',
        help='When set, this row is used only for this employee. '
             'Leave empty for the department or structure default.',
    )
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        ondelete='restrict',
        help='When set, this row is used only for employees in this department. '
             'Leave empty for the structure default.',
    )
    journal_code = fields.Char(
        string='ERP journal code',
        default='JRV',
        help='Company ERP journal for this accrual slice. WBL uses JRV. '
             'AEL uses JRVR1.',
    )
    debit_account_code = fields.Char(
        string='Debit account code',
        required=True,
        help='Company ERP expense (or other debit) account code.',
    )
    credit_account_code = fields.Char(
        string='Credit account code',
        required=True,
        help='Company ERP credit account code (Accrual: Accrued Salary).',
    )
    set_expense_location = fields.Boolean(
        string='Set expense location on debit',
        help='When set, the Project/site Location Code is put on the expense '
             'debit line location_id on the company ERP.',
    )
    notes = fields.Char()

    def init(self):
        """Department is optional, so the unique key treats an empty one as 0.

        A plain UNIQUE constraint treats NULL departments as distinct and would
        allow two structure defaults.
        """
        self.env.cr.execute("""
            ALTER TABLE zi_salary_journal_account_map
            DROP CONSTRAINT IF EXISTS zi_salary_journal_account_map_uniq_map_key
        """)
        self.env.cr.execute("""
            DROP INDEX IF EXISTS zi_salary_journal_account_map_uniq_map_key
        """)
        self.env.cr.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS zi_salary_journal_account_map_uniq_map_key
            ON zi_salary_journal_account_map (
                company_id,
                structure_id,
                salary_rule_id,
                location_scope,
                COALESCE(location_code, ''),
                COALESCE(department_id, 0),
                COALESCE(employee_id, 0)
            )
        """)

    @api.depends(
        'company_id', 'structure_id', 'salary_rule_id',
        'location_scope', 'location_code', 'department_id', 'employee_id',
    )
    def _compute_name(self):
        for row in self:
            parts = [
                row.company_id.name or '',
                row.structure_id.name or '',
                row.salary_rule_id.code or row.salary_rule_id.name or '',
            ]
            if row.employee_id:
                parts.append(row.employee_id.name or '')
            if row.department_id:
                parts.append(row.department_id.name or '')
            if row.location_scope == 'location_code' and row.location_code:
                parts.append(row.location_code)
            elif row.location_scope == 'each_work_location':
                parts.append('per site')
            row.name = ' / '.join(part for part in parts if part) or '/'

    @api.model
    def normalize_code(self, value):
        return normalize_account_code(value)

    @api.onchange('debit_account_code')
    def _onchange_debit_account_code(self):
        if self.debit_account_code:
            self.debit_account_code = normalize_account_code(self.debit_account_code)

    @api.onchange('credit_account_code')
    def _onchange_credit_account_code(self):
        if self.credit_account_code:
            self.credit_account_code = normalize_account_code(self.credit_account_code)

    @api.onchange('location_code')
    def _onchange_location_code(self):
        if self.location_code:
            self.location_code = (self.location_code or '').strip()

    @api.constrains('location_scope', 'location_code')
    def _check_location_scope(self):
        for row in self:
            code = (row.location_code or '').strip()
            if row.location_scope == 'location_code' and not code:
                raise ValidationError(_(
                    'Location Code is required when Location scope is '
                    'Matching Location Code.'
                ))
            if row.location_scope != 'location_code' and code:
                raise ValidationError(_(
                    'Leave Location Code empty unless Location scope is '
                    'Matching Location Code.'
                ))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('debit_account_code'):
                vals['debit_account_code'] = normalize_account_code(
                    vals['debit_account_code'],
                )
            if vals.get('credit_account_code'):
                vals['credit_account_code'] = normalize_account_code(
                    vals['credit_account_code'],
                )
            scope = vals.get('location_scope') or 'structure'
            if scope == 'location_code':
                vals['location_code'] = (vals.get('location_code') or '').strip()
            else:
                vals['location_code'] = ''
        return super().create(vals_list)

    def write(self, vals):
        vals = dict(vals)
        if vals.get('debit_account_code'):
            vals['debit_account_code'] = normalize_account_code(
                vals['debit_account_code'],
            )
        if vals.get('credit_account_code'):
            vals['credit_account_code'] = normalize_account_code(
                vals['credit_account_code'],
            )
        if 'location_scope' in vals or 'location_code' in vals:
            if len(self) > 1 and 'location_scope' not in vals:
                for row in self:
                    row_vals = dict(vals)
                    scope = row.location_scope
                    if scope == 'location_code':
                        code = row_vals.get('location_code', row.location_code)
                        row_vals['location_code'] = (code or '').strip()
                    else:
                        row_vals['location_code'] = ''
                    super(ZiSalaryJournalAccountMap, row).write(row_vals)
                return True
            scope = vals.get('location_scope') or self.location_scope
            if scope == 'location_code':
                code = vals['location_code'] if 'location_code' in vals else self.location_code
                vals['location_code'] = (code or '').strip()
            else:
                vals['location_code'] = ''
        return super().write(vals)

    @api.model
    def find_for_employee(self, company, structure, salary_rule, location_code=None,
                          department=None, employee=None):
        """Return the best mapping row for one employee slice key.

        Preference: this employee → this department → exact Location Code →
        each work location → whole structure.
        """
        domain = [
            ('company_id', '=', company.id),
            ('structure_id', '=', structure.id),
            ('salary_rule_id', '=', salary_rule.id),
            ('active', '=', True),
        ]
        rows = self.search(domain)
        if not rows and salary_rule and salary_rule.code:
            # Seeds stored the first PAY rule in the database, which can
            # belong to another company. Match on the rule code.
            rows = self.search([
                ('company_id', '=', company.id),
                ('structure_id', '=', structure.id),
                ('salary_rule_id.code', '=', salary_rule.code),
                ('active', '=', True),
            ])
        if not rows:
            return self.browse()
        if employee:
            own = rows.filtered(lambda r: r.employee_id == employee)
            if own:
                return own[:1]
        rows = rows.filtered(lambda r: not r.employee_id)
        code = (location_code or '').strip()
        if department:
            department_rows = rows.filtered(
                lambda r: r.department_id == department
            )
            if department_rows:
                exact_dept = department_rows.filtered(
                    lambda r: r.location_scope == 'location_code'
                    and (r.location_code or '').strip() == code
                )
                if exact_dept:
                    return exact_dept[:1]
                return department_rows[:1]
        general = rows.filtered(lambda r: not r.department_id)
        exact = general.filtered(
            lambda r: r.location_scope == 'location_code'
            and (r.location_code or '').strip() == code
        )
        if exact:
            return exact[:1]
        per_site = general.filtered(lambda r: r.location_scope == 'each_work_location')
        if per_site and code:
            return per_site[:1]
        structure_default = general.filtered(lambda r: r.location_scope == 'structure')
        return structure_default[:1]
