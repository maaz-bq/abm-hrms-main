# -*- coding: utf-8 -*-
from odoo import api, models

from .layouts import (
    AEL_ACCRUED_SALARY,
    AEL_JOURNAL_JRV,
    AEL_MARKETING,
    AEL_OFFICE,
    AEL_WAGES,
    GDL_ACCRUED_SALARY,
    GDL_OFFICE,
    GDL_PROJECT,
    GDL_SELLING,
    GDL_WAGES,
    JOURNAL_JRV,
    company_profile,
)

# Live WBL Accrual credit (locked).
ACCRUED_SALARY_CODE = '22410000-007'

# (structure name needles, location_scope, location name needles or None,
#  debit code, set_expense_location, notes)
_WBL_ACCRUAL_ROWS = (
    (
        ('Administrative',),
        'structure',
        None,
        '52170000-001',
        False,
        'Admin Accrual expense',
    ),
    (
        ('Sales & MKT', 'Sales and MKT', 'Sales & Marketing'),
        'structure',
        None,
        '52200000-005',
        False,
        'Sales & MKT Accrual expense',
    ),
    (
        ('Factory',),
        'location_code',
        ('Membrane',),
        '53000000-093',
        False,
        'Factory Membrane Accrual expense',
    ),
    (
        ('Factory',),
        'structure',
        None,
        '53000000-035',
        False,
        'Factory Manufacturing Accrual expense (default)',
    ),
    (
        ('Electro Mechanical', 'Electromechanical'),
        'structure',
        None,
        '53000000-012',
        False,
        'Electro Mechanical / Workshop Accrual expense',
    ),
    (
        ('Project',),
        'each_work_location',
        None,
        '51120000-002',
        True,
        'Project Accrual — one JRV per site',
    ),
)

# (structure needles, department name or None, employee card or None, debit, notes)
_AEL_ACCRUAL_ROWS = (
    (('Factory',), None, None, AEL_WAGES, 'Factory wages'),
    (
        ('Sales & MKT', 'Sales and MKT', 'Sales & Marketing'),
        None, None, AEL_MARKETING, 'Sales marketing',
    ),
    (('Administrative',), None, None, AEL_OFFICE, 'Administrative office'),
    (
        ('Administrative',), 'Sales Office AEL', None, AEL_MARKETING,
        'Sales Office AEL marketing',
    ),
    (
        ('Administrative',), 'Administration Factory AEL', None, AEL_WAGES,
        'Administration Factory AEL wages',
    ),
    (
        ('Administrative',), None, '1013', AEL_WAGES,
        'Jahangir Alam (1013) wages',
    ),
)

# One debit account per structure. Project keeps a line per work location
# on the same expense account (September 2026 accrual).
_GDL_ACCRUAL_ROWS = (
    (
        ('Administrative',),
        'structure',
        GDL_OFFICE,
        False,
        'Office administrative',
    ),
    (
        ('Sales & MKT', 'Sales and MKT', 'Sales & Marketing'),
        'structure',
        GDL_SELLING,
        False,
        'Selling',
    ),
    (
        ('Factory',),
        'structure',
        GDL_WAGES,
        False,
        'Factory wages',
    ),
    (
        ('Project',),
        'each_work_location',
        GDL_PROJECT,
        True,
        'Project labour, one line per site',
    ),
)


class ZiSalaryJournalAccountMapDefaults(models.AbstractModel):
    _name = 'zi.salary.journal.account.map.defaults'
    _description = 'Accrual account mapping defaults'

    @api.model
    def _pay_rule(self, company):
        """PAY rule for this company. Fall back only when the company has none."""
        Rule = self.env['hr.salary.rule']
        rule = Rule.search([
            ('code', '=', 'PAY'),
            ('company_id', '=', company.id),
        ], limit=1)
        if rule:
            return rule
        return Rule.search([('code', '=', 'PAY')], limit=1)

    @api.model
    def ensure_defaults(self, company):
        """Create missing Accrual (PAY) mapping rows for a company.

        Idempotent. Water Birds gets the WBL chart. ABM Engineering gets the
        AEL chart. Green Dot gets the GDL chart. Any other company is left empty.
        """
        if not company:
            return self.env['zi.salary.journal.account.map'].browse()
        profile = company_profile(company)
        if profile == 'ael':
            return self._ensure_ael_defaults(company)
        if profile == 'gdl':
            return self._ensure_gdl_defaults(company)
        if profile != 'wbl':
            return self.env['zi.salary.journal.account.map'].browse()
        pay_rule = self._pay_rule(company)
        if not pay_rule:
            return self.env['zi.salary.journal.account.map'].browse()
        Structure = self.env['hr.payroll.structure']
        Map = self.env['zi.salary.journal.account.map']
        Location = self.env['hr.work.location']
        created = Map.browse()
        for needles, scope, loc_needles, debit, set_loc, notes in _WBL_ACCRUAL_ROWS:
            structure = self._find_structure(Structure, company, needles)
            if not structure:
                continue
            location_code = False
            if scope == 'location_code':
                location_code = self._find_location_code(Location, company, loc_needles)
                if not location_code:
                    continue
            existing = Map.search([
                ('company_id', '=', company.id),
                ('structure_id', '=', structure.id),
                ('salary_rule_id', '=', pay_rule.id),
                ('location_scope', '=', scope),
                ('location_code', '=', location_code or ''),
                ('department_id', '=', False),
                ('employee_id', '=', False),
            ], limit=1)
            if existing:
                continue
            created |= Map.create({
                'company_id': company.id,
                'structure_id': structure.id,
                'salary_rule_id': pay_rule.id,
                'location_scope': scope,
                'location_code': location_code or '',
                'journal_code': JOURNAL_JRV,
                'debit_account_code': debit,
                'credit_account_code': ACCRUED_SALARY_CODE,
                'set_expense_location': set_loc,
                'notes': notes,
            })
        return created

    @api.model
    def _ensure_ael_defaults(self, company):
        pay_rule = self._pay_rule(company)
        if not pay_rule:
            return self.env['zi.salary.journal.account.map'].browse()
        Structure = self.env['hr.payroll.structure']
        Map = self.env['zi.salary.journal.account.map']
        Department = self.env['hr.department']
        Employee = self.env['hr.employee']
        created = Map.browse()
        for needles, department_name, card, debit, notes in _AEL_ACCRUAL_ROWS:
            structure = self._find_structure(Structure, company, needles)
            if not structure:
                continue
            department = Department.browse()
            if department_name:
                department = Department.search([
                    ('company_id', '=', company.id),
                    ('name', '=', department_name),
                ], limit=1)
                if not department:
                    continue
            employee = Employee.browse()
            if card:
                employee = Employee.search([
                    ('company_id', '=', company.id),
                    ('identification_id', '=', card),
                ], limit=1)
                if not employee:
                    continue
            existing = Map.search([
                ('company_id', '=', company.id),
                ('structure_id', '=', structure.id),
                ('salary_rule_id', '=', pay_rule.id),
                ('location_scope', '=', 'structure'),
                ('department_id', '=', department.id or False),
                ('employee_id', '=', employee.id or False),
            ], limit=1)
            if existing:
                continue
            created |= Map.create({
                'company_id': company.id,
                'structure_id': structure.id,
                'salary_rule_id': pay_rule.id,
                'location_scope': 'structure',
                'department_id': department.id or False,
                'employee_id': employee.id or False,
                'journal_code': AEL_JOURNAL_JRV,
                'debit_account_code': debit,
                'credit_account_code': AEL_ACCRUED_SALARY,
                'notes': notes,
            })
        return created

    @api.model
    def _ensure_gdl_defaults(self, company):
        pay_rule = self._pay_rule(company)
        if not pay_rule:
            return self.env['zi.salary.journal.account.map'].browse()
        Structure = self.env['hr.payroll.structure']
        Map = self.env['zi.salary.journal.account.map']
        created = Map.browse()
        for needles, scope, debit, set_loc, notes in _GDL_ACCRUAL_ROWS:
            structure = self._find_structure(Structure, company, needles)
            if not structure:
                continue
            existing = Map.search([
                ('company_id', '=', company.id),
                ('structure_id', '=', structure.id),
                ('salary_rule_id', '=', pay_rule.id),
                ('location_scope', '=', scope),
                ('location_code', '=', ''),
                ('department_id', '=', False),
                ('employee_id', '=', False),
            ], limit=1)
            if existing:
                continue
            created |= Map.create({
                'company_id': company.id,
                'structure_id': structure.id,
                'salary_rule_id': pay_rule.id,
                'location_scope': scope,
                'journal_code': JOURNAL_JRV,
                'debit_account_code': debit,
                'credit_account_code': GDL_ACCRUED_SALARY,
                'set_expense_location': set_loc,
                'notes': notes,
            })
        return created

    # Back-compat for UAT/smoke scripts
    load_wbl_accrual = ensure_defaults

    @api.model
    def _find_structure(self, Structure, company, needles):
        for needle in needles:
            found = Structure.search([
                ('company_id', '=', company.id),
                ('name', '=ilike', needle),
            ], limit=1)
            if found:
                return found
        for needle in needles:
            found = Structure.search([
                ('company_id', '=', company.id),
                ('name', 'ilike', needle),
            ], limit=1)
            if found:
                return found
        return Structure.browse()

    @api.model
    def _find_location_code(self, Location, company, needles):
        domain = [('company_id', '=', company.id)]
        if 'location_code' not in Location._fields:
            return False
        for needle in needles or ():
            locs = Location.search(domain + [('name', 'ilike', needle)])
            for loc in locs:
                code = (loc.location_code or '').strip()
                if code:
                    return code
        return False
