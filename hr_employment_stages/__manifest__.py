{
    'name': 'Employment Stages',
    'version': '18.0.0.0.1',
    'category': 'Human Resources',
    'summary': 'Manage employee employment stages with automatic progression and advanced migration tools',
    'description': """
        HR Employment Stages Module
        
        Features:
        - Create and manage employment stages with sequence ordering
        - Drag and drop functionality for stage ordering
        - Company-specific stage configuration
        - Automatic stage assignment for new employees
        - Employment history tracking
        - Manager-only stage changes with effective dates
        - Automated stage progression via scheduler
        - Advanced bulk operations for existing databases
        - Data import/export capabilities
        - Migration tools and error management
        - Department and status-based assignments
        - Comprehensive audit and reporting tools
        
        Migration Tools:
        - Advanced Bulk Assignment Wizard with 7 filter criteria
        - CSV Import/Export with column mapping
        - Pre-Migration Data Audit and Validation
        - Department-Based Stage Assignment
        - Status-Based Assignment (Active/Inactive, Employment Type)
        - Error Management and Resolution System
        - Real-Time Migration Dashboard
        - Batch Processing for Large Employee Sets
        - Progress Tracking and Monitoring
        - Template Generation for Data Preparation
        
        Use Cases:
        - New module installation on existing databases
        - Multi-company environment migration
        - Historical data import from legacy systems
        - Department-specific stage requirements
        - Employment status-based migration
        - Compliance and audit migration
        
        Perfect for organizations with hundreds or thousands of employees
        requiring comprehensive employment stage management and migration tools.
    """,
    'author': 'Binary Quest Limited',
    'website': 'https://www.binaryquest.com',
    'depends': [
        'hr',
    ],
    'data': [
        'security/hr_employment_stages_security.xml',
        'security/ir.model.access.csv',
        'data/hr_employment_stages_data.xml',
        'views/hr_employment_stage_views.xml',
        'views/hr_employee_views.xml',
        'views/hr_employment_history_views.xml',
        'wizard/hr_employment_stage_change_wizard_views.xml',
        'wizard/hr_employment_stage_bulk_change_wizard_views.xml',
        'wizard/hr_employment_advanced_bulk_wizard_views.xml',
        'wizard/hr_employment_data_import_views.xml',
        'wizard/hr_employment_data_audit_views.xml',
        'wizard/hr_employment_department_assignment_views.xml',
        'wizard/hr_employment_status_assignment_views.xml',
        'wizard/hr_employment_error_manager_views.xml',
        'wizard/hr_employment_migration_dashboard_views.xml',
        'views/migration_menu_views.xml',
        'views/menu_views.xml',
    ],
    'demo': [],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
