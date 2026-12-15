# -*- coding: utf-8 -*-
"""WBL hr.employee XLSX import template used by the HRMS sync wizard.

Headers match Odoo 13 import field names so the file can be loaded with
Employees → Import without remapping. The wizard adds a trailing Reason
column for failed rows only; strip that column before importing on WBL.
"""

# (header, HRMS source key or None if user fills on WBL)
# Headers are technical names Odoo import accepts for hr.employee.
IMPORT_COLUMNS = (
    ('name', 'name'),
    ('id_card_no', 'id_card_no'),
    ('mobile_phone', 'mobile_phone'),
    ('work_email', 'work_email'),
    ('device_user_id', 'device_user_id'),
    ('employee_type_id', 'employee_type_id'),
    ('initial_employment_date', 'initial_employment_date'),
    ('work_location_id', 'work_location_name'),
)

REASON_COLUMN = 'Reason'

# Human-readable expectations shown in failure reasons and docs.
FIELD_EXPECTATIONS = {
    'name': 'Employee name is required.',
    'id_card_no': 'Employee ID is required and must be unique on the company ERP.',
    'mobile_phone': (
        'Work Mobile is optional. A value that is not 01 plus 11 digits is left '
        'blank and does not block the row (example: 01712345678).'
    ),
    'work_email': (
        'Work Email is optional. A value that is not an address is left blank '
        'and does not block the row (example: name@company.com).'
    ),
    'device_user_id': 'Biometric Device ID must be unique when set (max 8 characters).',
    'employee_type_id': 'Employee Type must match an existing type name on the company ERP.',
    'initial_employment_date': 'Date of Joining must be a date (YYYY-MM-DD).',
    'work_location_id': (
        'Job Location is required for sync. On HRMS, set Location Code to the company ERP '
        'Location No. On import, match an existing work location name on the company ERP.'
    ),
}
