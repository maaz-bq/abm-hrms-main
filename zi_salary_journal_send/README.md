# ZI Salary Journal Send (HRMS — Odoo 18)

Sends salary journal **slices** to a company ERP through **S2S Peer**.

Pair: `zi_salary_journal_receive` on the company ERP.

Design: [`docs/abm-hrms/07-salary-journal-to-company-erp.md`](../../../../docs/abm-hrms/07-salary-journal-to-company-erp.md).  
**User guide:** [`docs/abm-hrms/12-salary-journal-user-guide.md`](../../../../docs/abm-hrms/12-salary-journal-user-guide.md).

## Flow

Prepare Accrual package → Finance Approve → Payroll Send once.

Package entry lines mirror WBL Accrual JRV: **1 company expense debit + N employee credits**.

## Menus / actions

- **Payroll → Accrual packages**
- Payslip batch → **Prepare Accrual package** + smart button **Accrual package**
- Package: Rebuild, Submit, Approve/Reject, Send to Company ERP

## Depends

`bquick_s2s_peer`, `hr_payroll_community`, `queue_job`, `zi_employee_sync_send`
