# -*- coding: utf-8 -*-
"""Remove Internal-User company rules that OR with Loan User and expose all loans."""


def migrate(cr, version):
    # Orphan "Current Company Only" (and similar) rules on loan models: every
    # internal user also has base.group_user, so that rule ORs with Loan User's
    # own-loan domain and effectively grants company-wide read.
    cr.execute(
        """
        DELETE FROM ir_rule
        WHERE id IN (
            SELECT r.id
            FROM ir_rule r
            JOIN ir_model m ON m.id = r.model_id
            WHERE m.model IN (
                'hr.employee.loan',
                'hr.employee.loan.line',
                'hr.employee.loan.type',
                'hr.employee.loan.proof',
                'hr.employee.loan.policy'
            )
              AND (
                r.name ILIKE 'Current Company%%'
                OR (
                    r.domain_force LIKE '%%company_id%%'
                    AND r.domain_force LIKE '%%company_ids%%'
                    AND EXISTS (
                        SELECT 1
                        FROM rule_group_rel rel
                        JOIN ir_model_data gd
                          ON gd.model = 'res.groups'
                         AND gd.res_id = rel.group_id
                        WHERE rel.rule_group_id = r.id
                          AND gd.module = 'base'
                          AND gd.name = 'group_user'
                    )
                    AND NOT EXISTS (
                        SELECT 1
                        FROM ir_model_data d
                        WHERE d.model = 'ir.rule'
                          AND d.res_id = r.id
                          AND d.module = 'hr_employee_loan'
                    )
                )
            )
        )
        """
    )
    # Keep leftover ACL cleanup from 18.0.1.0.3 idempotent on upgrade paths.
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
