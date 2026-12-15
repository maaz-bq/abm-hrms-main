# -*- coding: utf-8 -*-
"""WBL salary-journal layout constants (docs/abm-hrms/07 §5.2)."""

ACCRUED_SALARY = '22410000-007'
TDS_PAYABLE = '22500000-001'
PF_PAYABLE = '22410000-006'
PF_EXPENSE = '52110300-026'
EMPLOYEE_LOAN = '11211000-004'
ADVANCE_SALARY = '11241000-002'
REVENUE_STAMP = '11221000-004'
CASH_HEAD_OFFICE = '11221000-001'

JOURNAL_JRV = 'JRV'
JOURNAL_BPV = 'BPV'
JOURNAL_CPV = 'CPV'

# AEL company ERP (docs from the Dec 2025–Aug 2026 posted salary vouchers).
AEL_ACCRUED_SALARY = '2220000-005'
AEL_TDS_PAYABLE = '2220000-002'
AEL_PF_PAYABLE = '2230000-014'
AEL_PF_EXPENSE = '5211105-008'
AEL_EMPLOYEE_LOAN = '1236000-040'
AEL_ADVANCE_SALARY = '1236000-048'
AEL_STAMP = '2230000-003'
AEL_CASH_HEAD_OFFICE = '1221000-001'
AEL_CASH_FACTORY = '1221000-002'
AEL_CASH_FACTORY_LOCATION = 'AEL006'
AEL_WAGES = '5114000-015'
AEL_OFFICE = '5211103-001'
AEL_MARKETING = '5231000-041'
AEL_BANK_SHAHJALAL = '1222000-002'
AEL_BANK_DUTCH_BANGLA = '1223000-010'

AEL_JOURNAL_JRV = 'JRVR1'
AEL_JOURNAL_BPV = 'BPVR1'
AEL_JOURNAL_CPV = 'CPVR1'

# Green Dot company ERP. September 2026 posted salary vouchers.
# Journals are JRV / BPV / CPV, the same codes as Water Birds.
GDL_ACCRUED_SALARY = '21420000-001'
GDL_TDS_PAYABLE = '21500000-001'
GDL_PF_PAYABLE = '21430000-021'
GDL_PF_EXPENSE = '52310000-036'
GDL_EMPLOYEE_LOAN = '12500000-120'
GDL_STAMP = '12221000-007'
GDL_CASH_HEAD_OFFICE = '12221000-003'
GDL_CASH_FACTORY = '12221000-006'
GDL_CASH_CHITTAGONG = '12221000-001'
GDL_CASH_BANANI = '12221000-004'
GDL_CASH_MIRPUR = '12221000-005'
GDL_CASH_UTTARA = '12221000-010'
GDL_CASH_KHULNA = '12221000-009'
GDL_NAGAD = '12210000-033'
GDL_BKASH = '12210000-032'
GDL_WAGES = '51140000-034'
GDL_OFFICE = '52113000-017'
GDL_SELLING = '52220000-001'
GDL_PROJECT = '51120000-022'
GDL_BANK_SHAHJALAL = '12210000-036'
GDL_BANK_DUTCH_BANGLA = '12210000-013'
GDL_BANK_ARAFAH = '12210000-022'


def company_profile(company):
    """Which locked salary-journal seed this company uses.

    Water Birds, ABM Engineering, and Green Dot share structure names
    (Factory, Administrative, Sales) and must not share account codes.
    """
    name = (company.name or '').lower() if company else ''
    if 'green dot' in name:
        return 'gdl'
    if 'water bird' in name:
        return 'wbl'
    if 'abm engineering' in name:
        return 'ael'
    return False

LAYOUT_ACCRUAL = 'accrual'
LAYOUT_TDS = 'tds'
LAYOUT_PF_EMPLOYEE = 'pf_employee'
LAYOUT_PF_COMPANY = 'pf_company'
LAYOUT_LOAN = 'loan'
LAYOUT_ADVANCE = 'advance'
LAYOUT_BNET = 'bnet'
LAYOUT_CNET = 'cnet'

# Order used when preparing packages for a batch.
LAYOUT_ORDER = (
    LAYOUT_ACCRUAL,
    LAYOUT_TDS,
    LAYOUT_PF_EMPLOYEE,
    LAYOUT_PF_COMPANY,
    LAYOUT_LOAN,
    LAYOUT_ADVANCE,
    LAYOUT_BNET,
    LAYOUT_CNET,
)

LAYOUT_LABELS = {
    LAYOUT_ACCRUAL: 'Accrual',
    LAYOUT_TDS: 'TDS',
    LAYOUT_PF_EMPLOYEE: 'PF employee',
    LAYOUT_PF_COMPANY: 'PF company',
    LAYOUT_LOAN: 'Loan',
    LAYOUT_ADVANCE: 'Advance salary',
    LAYOUT_BNET: 'Bank net',
    LAYOUT_CNET: 'Cash net',
}

# Receive / line-building mode for each layout.
# accrual: 1 company debit + N employee credits
# employee_both: N× (employee debit + employee credit)
# pf_company: 1 company debit + N employee credits
# bnet: N employee debits + 1 company credit
# cnet: N employee debits + company cash credit + company stamp credit
# GDL accrual: one ERP JRV with N expense debits + employee credits (HRMS send only).
LINE_MODE_ACCRUAL_CONSOLIDATED = 'accrual_consolidated'

LAYOUT_MODE = {
    LAYOUT_ACCRUAL: 'accrual',
    LAYOUT_TDS: 'employee_both',
    LAYOUT_PF_EMPLOYEE: 'employee_both',
    LAYOUT_PF_COMPANY: 'pf_company',
    LAYOUT_LOAN: 'employee_both',
    LAYOUT_ADVANCE: 'employee_both',
    LAYOUT_BNET: 'bnet',
    LAYOUT_CNET: 'cnet',
}

LAYOUT_JOURNAL = {
    LAYOUT_ACCRUAL: JOURNAL_JRV,
    LAYOUT_TDS: JOURNAL_JRV,
    LAYOUT_PF_EMPLOYEE: JOURNAL_JRV,
    LAYOUT_PF_COMPANY: JOURNAL_JRV,
    LAYOUT_LOAN: JOURNAL_JRV,
    LAYOUT_ADVANCE: JOURNAL_JRV,
    LAYOUT_BNET: JOURNAL_BPV,
    LAYOUT_CNET: JOURNAL_CPV,
}

# Fixed CoA for non-accrual layouts (debit_code, credit_code) where applicable.
# Accrual uses structure account map instead.
LAYOUT_ACCOUNTS = {
    LAYOUT_TDS: (ACCRUED_SALARY, TDS_PAYABLE),
    LAYOUT_PF_EMPLOYEE: (ACCRUED_SALARY, PF_PAYABLE),
    LAYOUT_PF_COMPANY: (PF_EXPENSE, PF_PAYABLE),
    LAYOUT_LOAN: (ACCRUED_SALARY, EMPLOYEE_LOAN),
    LAYOUT_ADVANCE: (ACCRUED_SALARY, ADVANCE_SALARY),
    LAYOUT_BNET: (ACCRUED_SALARY, None),  # credit = mapped bank
    LAYOUT_CNET: (ACCRUED_SALARY, None),  # credit cash + stamp
}

# Payslip rule code driving each layout (PF company reuses PF amounts).
LAYOUT_RULE_CODE = {
    LAYOUT_ACCRUAL: 'PAY',
    LAYOUT_TDS: 'TDS',
    LAYOUT_PF_EMPLOYEE: 'PF',
    LAYOUT_PF_COMPANY: 'PF',
    LAYOUT_LOAN: 'LOAN',
    LAYOUT_ADVANCE: 'ADVS',
    LAYOUT_BNET: 'BNET',
    LAYOUT_CNET: 'CNET',
}
