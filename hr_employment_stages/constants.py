# -*- coding: utf-8 -*-

"""
Constants for HR Employment Stages module
"""

# Effective Date Types
EFFECTIVE_DATE_TYPES = [
    ('today', 'Today'),
    ('initial_date', 'Initial Employment Date'),
    ('hire_date', 'Hire Date'),
    ('custom', 'Custom Date')
]

# Change Types
CHANGE_TYPES = [
    ('initial', 'Initial Assignment'),
    ('manual', 'Manual Change'),
    ('automatic', 'Automatic Progression'),
    ('bulk', 'Bulk Assignment'),
    ('import', 'Data Import'),
    ('migration', 'Migration'),
]

# Filter Criteria
FILTER_CRITERIA = [
    ('all', 'All Employees'),
    ('no_stage', 'Employees Without Stages'),
    ('by_company', 'By Company'),
    ('by_department', 'By Department'),
    ('by_employment_status', 'By Employment Status'),
    ('by_hire_date_range', 'By Hire Date Range'),
    ('by_custom_domain', 'Custom Filter')
]

# Employment Status
EMPLOYMENT_STATUS = [
    ('active', 'Active'),
    ('inactive', 'Inactive'),
    ('all', 'All')
]

# Error Types
ERROR_TYPES = [
    ('validation', 'Validation Error'),
    ('constraint', 'Constraint Violation'),
    ('permission', 'Permission Error'),
    ('data', 'Data Error'),
    ('system', 'System Error'),
    ('unknown', 'Unknown Error')
]

# Error Status
ERROR_STATUS = [
    ('unresolved', 'Unresolved'),
    ('resolved', 'Resolved'),
    ('ignored', 'Ignored')
]

# Migration Status
MIGRATION_STATUS = [
    ('not_started', 'Not Started'),
    ('in_progress', 'In Progress'),
    ('completed', 'Completed'),
    ('failed', 'Failed'),
    ('paused', 'Paused')
]

# Audit Types
AUDIT_TYPES = [
    ('comprehensive', 'Comprehensive Audit'),
    ('missing_stages', 'Missing Stage Assignments'),
    ('data_integrity', 'Data Integrity Check'),
    ('compliance', 'Compliance Check')
]

# Import Types
IMPORT_TYPES = [
    ('stages', 'Employment Stages'),
    ('history', 'Employment History'),
    ('assignments', 'Stage Assignments')
]

# Employment Types
EMPLOYMENT_TYPES = [
    ('full_time', 'Full Time'),
    ('part_time', 'Part Time'),
    ('contract', 'Contract'),
    ('temporary', 'Temporary'),
    ('intern', 'Intern'),
    ('consultant', 'Consultant'),
]

# Status Criteria
STATUS_CRITERIA = [
    ('active_inactive', 'Active vs Inactive'),
    ('employment_type', 'Employment Type'),
    ('notice_period', 'Notice Period Status'),
    ('custom', 'Custom Criteria')
]

# Default Values
DEFAULT_BATCH_SIZE = 100
DEFAULT_MAX_WORKERS = 4
DEFAULT_NOTICE_PERIOD_DAYS = 30
DEFAULT_SEQUENCE = 10

# Field Labels
FIELD_LABELS = {
    'filter_companies': 'Filter Companies',
    'filter_departments': 'Filter Departments',
    'companies': 'Companies',
    'departments': 'Departments',
}
