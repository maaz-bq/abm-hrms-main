# -*- coding: utf-8 -*-
"""Drop leftover ACLs/rules that let non–Loan Managers see all loans."""


def migrate(cr, version):
    cr.execute(
        """
        DELETE FROM ir_model_access
        WHERE name IN (
            'access_hr_employee_loan_hr_user',
            'access_hr_employee_loan_line_hr_user',
            'access_hr_employee_loan_type_hr_user',
            'access_hr_employee_loan_proof_hr_user',
            'access_hr_employee_loan_policy_hr_user',
            'access_hr_employee_loan_apply_warning_hr_user',
            'access_hr_employee_loan_hr_manager',
            'access_hr_employee_loan_line_hr_manager',
            'access_hr_employee_loan_type_hr_manager',
            'access_hr_employee_loan_proof_hr_manager',
            'access_hr_employee_loan_policy_hr_manager',
            'access_hr_loan_reschedule_wizard_hr_manager',
            'access_hr_employee_loan_approve_warning_hr_manager',
            'access_hr_employee_loan',
            'access_hr_employee_loan_line',
            'access_hr_employee_loan_type',
            'access_hr_employee_loan_proof',
            'access_hr_employee_loan_policy',
            'access_hr_manager_loan',
            'access_hr_manager_loan_type',
            'access_hr_manager_loan_proof',
            'access_hr_manager_loan_policy',
            'access_hr_manager_loan_line',
            'access_hr_loan',
            'access_hr_loan_type',
            'access_hr_loan_proof',
            'access_hr_loan_policy',
            'access_hr_loan_line',
            'access_hr_loan_reschedule_wizard',
            'access_hr_employee_loan_apply_warning',
            'access_employee_loan_apply_warning_user',
            'access_hr_employee_loan_approve_warning'
        )
        """
    )
    cr.execute(
        """
        DELETE FROM ir_rule
        WHERE id IN (
            SELECT res_id FROM ir_model_data
            WHERE module = 'hr_employee_loan'
              AND name IN ('loan_hr_user_rule', 'loan_line_hr_user_rule')
              AND model = 'ir.rule'
        )
        """
    )
    cr.execute(
        """
        DELETE FROM ir_model_data
        WHERE module = 'hr_employee_loan'
          AND name IN ('loan_hr_user_rule', 'loan_line_hr_user_rule')
        """
    )
