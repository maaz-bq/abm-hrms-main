# HR Employee Appraisal Module - Test Plan

## Overview

This test plan covers the `hr_employee_appraisal` module: employee appraisals, wage and job changes, approval workflow, Add Employees and Print & Send wizards, reports, record rules (company filtering), and appraisal/line search views.

---

## 1. Model: hr.employee.appraisal

### 1.1 Creation and Basic Fields

- [ ] **Test 1.1.1**: Create appraisal with default values
  - Verify `name` is auto-generated from sequence
  - Verify `state` defaults to 'draft'
  - Verify `company_id` defaults to current company

- [ ] **Test 1.1.2**: Create appraisal with custom values
  - Set `title`, `description`, `effective_date`
  - Verify all fields are saved correctly

- [ ] **Test 1.1.3**: Sequence generation
  - Create multiple appraisals
  - Verify sequence format: `APP/YYYY/XXX`
  - Verify sequence increments correctly

### 1.2 Computed Fields

- [ ] **Test 1.2.1**: `line_count` computation
  - Add/remove contract lines
  - Verify count updates correctly

- [ ] **Test 1.2.2**: `job_change_count` computation
  - Add lines with promotion/demotion/both/decrement_demotion
  - Verify only job-changing lines are counted
  - Verify count excludes increment/decrement-only lines

- [ ] **Test 1.2.3**: `total_wage_diff` computation
  - Add lines with increment/decrement/both/decrement_demotion
  - Verify sum of (new_wage - current_wage) is correct
  - Verify promotion/demotion-only lines don't affect total

### 1.3 Constraints

- [ ] **Test 1.3.1**: Company consistency constraint
  - Try to add employees from different companies
  - Verify ValidationError is raised
  - Verify error message is clear

- [ ] **Test 1.3.2**: Duplicate employee constraint
  - Try to add same employee twice in contract lines
  - Verify ValidationError is raised
  - Verify duplicate employee names are listed in error

- [ ] **Test 1.3.3**: Company consistency with appraisal company
  - Set appraisal company_id
  - Add employee from different company
  - Verify ValidationError is raised

### 1.4 State Management

- [ ] **Test 1.4.1**: Draft state - editable
  - Create appraisal in draft
  - Verify all fields are editable
  - Verify contract lines can be added/modified/deleted

- [ ] **Test 1.4.2**: Confirmed state - frozen
  - Confirm appraisal
  - Try to edit title, description, effective_date
  - Verify UserError is raised
  - Verify contract lines are readonly

- [ ] **Test 1.4.3**: Approved state - frozen
  - Approve appraisal
  - Try to edit any field
  - Verify UserError is raised

- [ ] **Test 1.4.4**: State transitions
  - Draft → Confirmed (via action_confirm)
  - Confirmed → Draft (via action_reset_to_draft)
  - Confirmed → Approved (via action_approve)
  - Verify invalid transitions raise UserError

### 1.5 Workflow Actions

- [ ] **Test 1.5.1**: action_confirm()
  - Confirm draft appraisal
  - Verify state changes to 'confirmed'
  - Verify all lines are validated before confirmation
  - Verify UserError if not in draft state

- [ ] **Test 1.5.2**: action_reset_to_draft()
  - Reset confirmed appraisal to draft
  - Verify state changes to 'draft'
  - Verify UserError if not in confirmed state

- [ ] **Test 1.5.3**: action_approve()
  - Approve confirmed appraisal
  - Verify state changes to 'approved'
  - Verify `approval_date` is set
  - Verify contracts are processed
  - Verify UserError if not in confirmed state
  - Verify UserError if no contract lines

- [ ] **Test 1.5.4**: action_view_lines()
  - Click smart button
  - Verify filtered view opens
  - Verify domain filters to current appraisal
  - Verify context sets default_appraisal_id

### 1.6 Add Employees Wizard

- [ ] **Test 1.6.1**: Wizard opens from appraisal (draft only)
  - In draft, click Add Employees
  - Verify wizard opens with appraisal_id and company_id set
  - In confirmed/approved, verify Add Employees is not visible

- [ ] **Test 1.6.2**: Employee domain and exclusion
  - In wizard, verify only employees from the same company as the appraisal appear
  - Verify already-added employees are excluded from selection

- [ ] **Test 1.6.3**: Process – lines created
  - Select employees with open contracts, click Process
  - Verify one contract line per selected employee
  - Verify contract_id, current_wage, employee_job_id are filled on each new line

- [ ] **Test 1.6.4**: Process – skipped (no running contract)
  - Select an employee with no open contract
  - Click Process
  - Verify no line is created for that employee
  - Verify appraisal chatter contains "Skipped (no running contract): ..."

- [ ] **Test 1.6.5**: Process – skipped (already added)
  - Add an employee already in contract_line_ids to selection
  - Click Process
  - Verify no duplicate line
  - Verify appraisal chatter contains "Skipped (already added): ..."

- [ ] **Test 1.6.6**: Wizard in non-draft
  - Call wizard with appraisal in confirmed state (e.g. via code)
  - Verify UserError: only draft can add employees

---

## 2. Model: hr.employee.appraisal.line

### 2.1 Creation and Auto-fill

- [ ] **Test 2.1.1**: Auto-fill on employee selection (onchange)
  - Select employee with running contract
  - Verify `contract_id` is auto-filled
  - Verify `current_wage` is set from contract
  - Verify `employee_job_id` is captured

- [ ] **Test 2.1.2**: Auto-fill on employee selection (create)
  - Create line with employee_id only
  - Verify contract and wage are auto-filled
  - Verify employee_job_id is stored

- [ ] **Test 2.1.3**: Employee without running contract
  - Select employee with no open contract
  - Verify warning is shown
  - Verify contract_id remains False

- [ ] **Test 2.1.4**: employee_job_id snapshot
  - Select employee with job_id = Job A
  - Change employee's job_id to Job B (externally)
  - Verify line's employee_job_id remains Job A (snapshot)

### 2.2 Wage Calculation (_compute_new_wage)

- [ ] **Test 2.2.1**: Increment - Percentage
  - Set change_type = 'increment'
  - Set adjustment_type = 'percentage'
  - Set current_wage = 1000, value = 10
  - Verify new_wage = 1100

- [ ] **Test 2.2.2**: Increment - Fixed
  - Set change_type = 'increment'
  - Set adjustment_type = 'fixed'
  - Set current_wage = 1000, value = 200
  - Verify new_wage = 1200

- [ ] **Test 2.2.3**: Decrement - Percentage
  - Set change_type = 'decrement'
  - Set adjustment_type = 'percentage'
  - Set current_wage = 1000, value = 10
  - Verify new_wage = 900

- [ ] **Test 2.2.4**: Decrement - Fixed
  - Set change_type = 'decrement'
  - Set adjustment_type = 'fixed'
  - Set current_wage = 1000, value = 200
  - Verify new_wage = 800

- [ ] **Test 2.2.5**: Promotion-only
  - Set change_type = 'promotion'
  - Set current_wage = 1000
  - Verify new_wage = 1000 (unchanged)

- [ ] **Test 2.2.6**: Demotion-only
  - Set change_type = 'demotion'
  - Set current_wage = 1000
  - Verify new_wage = 1000 (unchanged)

- [ ] **Test 2.2.7**: Increment & Promotion
  - Set change_type = 'both'
  - Set adjustment_type = 'percentage', value = 15
  - Set current_wage = 1000
  - Verify new_wage = 1150

- [ ] **Test 2.2.8**: Decrement & Demotion
  - Set change_type = 'decrement_demotion'
  - Set adjustment_type = 'fixed', value = 150
  - Set current_wage = 1000
  - Verify new_wage = 850

- [ ] **Test 2.2.9**: Edge cases
  - Zero current_wage
  - Zero value
  - Missing value

### 2.3 Field Validations

- [ ] **Test 2.3.1**: Contract-Employee validation
  - Try to set contract that doesn't belong to employee
  - Verify ValidationError is raised

- [ ] **Test 2.3.2**: Running contract requirement
  - Try to create line with closed contract
  - Verify UserError in _validate_line

- [ ] **Test 2.3.3**: Company consistency
  - Try to add employee from different company than appraisal
  - Verify UserError is raised

- [ ] **Test 2.3.4**: Pending appraisal check
  - Create appraisal with line for contract X
  - Try to create another appraisal with same contract X
  - Verify UserError is raised

### 2.4 Change Type Validations

- [ ] **Test 2.4.1**: Promotion requires new_job_id
  - Set change_type = 'promotion'
  - Leave new_job_id empty
  - Verify UserError on confirmation

- [ ] **Test 2.4.2**: Demotion requires new_job_id
  - Set change_type = 'demotion'
  - Leave new_job_id empty
  - Verify UserError on confirmation

- [ ] **Test 2.4.3**: Increment & Promotion requires new_job_id
  - Set change_type = 'both'
  - Leave new_job_id empty
  - Verify UserError on confirmation

- [ ] **Test 2.4.4**: Decrement & Demotion requires new_job_id
  - Set change_type = 'decrement_demotion'
  - Leave new_job_id empty
  - Verify UserError on confirmation

- [ ] **Test 2.4.5**: Increment-only must not have new_job_id
  - Set change_type = 'increment'
  - Set new_job_id
  - Verify UserError on confirmation

- [ ] **Test 2.4.6**: Decrement-only must not have new_job_id
  - Set change_type = 'decrement'
  - Set new_job_id
  - Verify UserError on confirmation

### 2.5 Value Validations

- [ ] **Test 2.5.1**: Increment value must be > 0
  - Set change_type = 'increment', value = 0
  - Verify UserError on confirmation

- [ ] **Test 2.5.2**: Decrement value must be > 0
  - Set change_type = 'decrement', value = 0
  - Verify UserError on confirmation

- [ ] **Test 2.5.3**: Percentage cannot exceed 100%
  - Set adjustment_type = 'percentage', value = 101
  - Verify UserError on confirmation

- [ ] **Test 2.5.4**: Decrement percentage must be < 100%
  - Set change_type = 'decrement'
  - Set adjustment_type = 'percentage', value = 100
  - Verify UserError on confirmation

- [ ] **Test 2.5.5**: Decrement fixed cannot exceed current wage
  - Set change_type = 'decrement'
  - Set adjustment_type = 'fixed', value = current_wage + 1
  - Verify UserError on confirmation

- [ ] **Test 2.5.6**: Promotion-only value must be zero
  - Set change_type = 'promotion', value = 100
  - Verify UserError on confirmation

- [ ] **Test 2.5.7**: Demotion-only value must be zero
  - Set change_type = 'demotion', value = 100
  - Verify UserError on confirmation

- [ ] **Test 2.5.8**: New wage must be positive
  - Set values that result in new_wage <= 0
  - Verify UserError on confirmation

### 2.6 Auto-fill Behavior

- [ ] **Test 2.6.1**: Value reset for promotion-only
  - Set change_type = 'promotion', value = 100
  - Save line
  - Verify value is reset to 0.0

- [ ] **Test 2.6.2**: Value reset for demotion-only
  - Set change_type = 'demotion', value = 100
  - Save line
  - Verify value is reset to 0.0

- [ ] **Test 2.6.3**: Contract change updates current_wage
  - Change contract_id
  - Verify current_wage updates from new contract

- [ ] **Test 2.6.4**: Employee change updates all fields
  - Change employee_id
  - Verify contract_id, current_wage, employee_job_id update

---

## 3. Contract Processing (_process_contract_updates)

### 3.1 Basic Contract Updates

- [ ] **Test 3.1.1**: Old contract expiration
  - Approve appraisal
  - Verify old contract date_end = effective_date - 1 day
  - (State may become 'close' when date_end is reached or via cron, depending on hr.contract)

- [ ] **Test 3.1.2**: New contract creation
  - Approve appraisal
  - Verify new contract is created
  - Verify new contract date_start = effective_date
  - Verify new contract state = 'open'
  - Verify new contract date_end = False

- [ ] **Test 3.1.3**: Contract name update
  - Approve appraisal
  - Verify new contract name includes appraisal reference
  - Format: "Employee Name (Amended via CON/YYYY/XXX)"

### 3.2 Wage Updates

- [ ] **Test 3.2.1**: Increment updates wage
  - Create line with increment
  - Approve appraisal
  - Verify new contract wage = new_wage

- [ ] **Test 3.2.2**: Decrement updates wage
  - Create line with decrement
  - Approve appraisal
  - Verify new contract wage = new_wage

- [ ] **Test 3.2.3**: Increment & Promotion updates wage
  - Create line with both
  - Approve appraisal
  - Verify new contract wage = new_wage

- [ ] **Test 3.2.4**: Promotion-only keeps wage
  - Create line with promotion-only
  - Approve appraisal
  - Verify new contract wage = current_wage (unchanged)

- [ ] **Test 3.2.5**: Demotion-only keeps wage
  - Create line with demotion-only
  - Approve appraisal
  - Verify new contract wage = current_wage (unchanged)

### 3.3 Job Position Updates

- [ ] **Test 3.3.1**: Promotion updates contract job_id
  - Create line with promotion
  - Approve appraisal
  - Verify new contract job_id = new_job_id

- [ ] **Test 3.3.2**: Demotion updates contract job_id
  - Create line with demotion
  - Approve appraisal
  - Verify new contract job_id = new_job_id

- [ ] **Test 3.3.3**: Promotion updates employee job_id
  - Create line with promotion
  - Approve appraisal
  - Verify employee.job_id = new_job_id

- [ ] **Test 3.3.4**: Demotion updates employee job_id
  - Create line with demotion
  - Approve appraisal
  - Verify employee.job_id = new_job_id

- [ ] **Test 3.3.5**: Increment-only does not change job
  - Create line with increment-only
  - Approve appraisal
  - Verify contract job_id unchanged
  - Verify employee job_id unchanged

- [ ] **Test 3.3.6**: Decrement-only does not change job
  - Create line with decrement-only
  - Approve appraisal
  - Verify contract job_id unchanged
  - Verify employee job_id unchanged

### 3.4 Multiple Lines Processing

- [ ] **Test 3.4.1**: Multiple employees in one appraisal
  - Create appraisal with 3 different employees
  - Approve appraisal
  - Verify all 3 old contracts are closed
  - Verify all 3 new contracts are created
  - Verify all updates are correct

- [ ] **Test 3.4.2**: Mixed change types
  - Create appraisal with increment, promotion, both, decrement, demotion
  - Approve appraisal
  - Verify each contract is updated correctly

### 3.5 Edge Cases

- [ ] **Test 3.5.1**: Contract without employee
  - Try to process line with contract_id = False
  - Verify it's skipped gracefully

- [ ] **Test 3.5.2**: Multiple appraisals for same employee (sequential)
  - Create and approve appraisal 1
  - Create appraisal 2 for same employee (new contract)
  - Verify both process correctly

- [ ] **Test 3.5.3**: Contract field copying
  - Verify all contract fields are copied except:
    - id, message_follower_ids, message_ids, activity_ids
    - date_start, date_end, state, wage, job_id (overridden)

---

## 4. UI/View Tests

### 4.1 Form View

- [ ] **Test 4.1.1**: Readonly fields in confirmed state
  - Confirm appraisal
  - Verify title, description, effective_date are readonly
  - Verify contract lines are readonly

- [ ] **Test 4.1.2**: Readonly fields in approved state
  - Approve appraisal
  - Verify all fields are readonly

- [ ] **Test 4.1.3**: Smart button display
  - Verify job_change_count and total_wage_diff display
  - Verify button links to filtered lines view

### 4.2 Contract Lines List View

- [ ] **Test 4.2.1**: Field visibility and readonly
  - Verify adjustment_type/value readonly for promotion/demotion
  - Verify new_job_id readonly for increment/decrement
  - Verify all fields editable in draft state

- [ ] **Test 4.2.2**: Many2one clickability
  - In approved state, click employee_id, department_id, job_id
  - Verify they open related records

- [ ] **Test 4.2.3**: Column sums
  - Verify current_wage and new_wage show totals

### 4.3 Employee Appraisal Line Search and Filters

- [ ] **Test 4.3.1**: Line search panel
  - In Employee Appraisal Lines list, use SearchPanel
  - Filter by change_type and adjustment_type
  - Verify counters update correctly

### 4.4 Appraisal List and Search

- [ ] **Test 4.4.1**: List columns
  - Verify columns: Name, Title, Effective Date, Approval Date, Company, State (badge)

- [ ] **Test 4.4.2**: Filters and Group By
  - Apply filters: Draft, Confirmed, Approved
  - Group By: Effective Date, Approval Date, Company, State
  - Verify results and grouping

- [ ] **Test 4.4.3**: SearchPanel (left)
  - Filter by Status (state) and Company
  - Verify enable_counters shows counts per Status and per Company

- [ ] **Test 4.4.4**: Search by name and title
  - Search in bar by appraisal name or title
  - Verify correct records returned

### 4.5 Print & Send Wizard

- [ ] **Test 4.5.1**: Wizard availability
  - In confirmed or approved appraisal, verify Print & Send is visible
  - In draft, verify Print & Send is hidden

- [ ] **Test 4.5.2**: Wizard fields
  - Open wizard, verify appraisal_id (readonly)
  - Select mail_template_id (domain: model = hr.employee.appraisal.line)
  - Select line_report_id (domain: model = hr.employee.appraisal.line, report_type = qweb-pdf)
  - Verify Email Preview when template and lines exist

- [ ] **Test 4.5.3**: action_send – emails queued
  - Set mail template, optionally line_report_id
  - Click Send
  - Verify one mail.mail per contract line with work_email
  - Verify scheduled_date is ~1 minute from now
  - Verify PDF attached when line_report_id is set

- [ ] **Test 4.5.4**: action_send – skip no work email
  - Use appraisal where at least one employee has no work_email
  - Click Send
  - Verify no mail for that employee; message "Skipped: no work email" or similar in line chatter
  - Verify summary shows sent vs skipped

- [ ] **Test 4.5.5**: action_send – UserError when no template
  - Clear mail_template_id, click Send
  - Verify UserError

- [ ] **Test 4.5.6**: action_print – bulk PDF
  - Click Print in wizard
  - Verify PDF generated for appraisal (bulk report, one page per employee)
  - Verify download / report action (no required chatter post)

- [ ] **Test 4.5.7**: action_print – UserError when no bulk report
  - If bulk report were removed, verify UserError with clear message

### 4.6 Reports

- [ ] **Test 4.6.1**: Bulk report (hr.employee.appraisal)
  - Print from appraisal form or via Print & Send > Print
  - Verify PDF contains one page per contract line
  - Verify report layout and data (employee, wage, job, etc.)

- [ ] **Test 4.6.2**: Per-line report (Employee Appraisal Letter, hr.employee.appraisal.line)
  - Print from a contract line or use as PDF template in Print & Send
  - Verify PDF for a single employee/line
  - Verify correct letter content and styling

---

## 5. Integration Tests

### 5.1 Multi-Company

- [ ] **Test 5.1.1**: Company filtering in forms
  - Switch company context
  - Verify only employees from selected company appear in domains
  - Verify appraisal company_id reflects context

- [ ] **Test 5.1.2**: Cross-company prevention
  - Try to add employee from different company than appraisal
  - Verify constraint prevents it

- [ ] **Test 5.1.3**: Record rules (company_ids / navbar)
  - With multiple companies, select a subset in the top bar
  - Verify only appraisals with company_id in selected companies are visible in list/search
  - Verify only contract lines whose company_id is in selected companies are visible
  - Change selected companies; verify appraisal and line lists update accordingly

### 5.2 Mail Integration

- [ ] **Test 5.2.1**: Chatter functionality
  - Verify messages can be added on appraisal and lines
  - Verify activities can be created
  - Verify followers work

### 5.3 Sequence Integration

- [ ] **Test 5.3.1**: Sequence per company
  - Create appraisals in different companies
  - Verify sequences are independent

---

## 6. Performance Tests

- [ ] **Test 6.1**: Large appraisal processing
  - Create appraisal with 100+ employees
  - Approve and verify performance
  - Verify all contracts are processed

- [ ] **Test 6.2**: Computed fields performance
  - Appraisal with many lines
  - Verify stats computation is fast

---

## 7. Data Migration Tests (if applicable)

- [ ] **Test 7.1**: Existing data compatibility
  - If migrating from old module
  - Verify existing records work correctly

---

## Test Data Requirements

### Setup Data Needed

1. **Companies**: At least 2 companies (for multi-company and record-rule tests)
2. **Employees**:
   - Multiple employees per company
   - Employees with running contracts
   - Employees without contracts
   - Employees with different job positions
   - Some with `work_email`, some without (for Print & Send)
3. **Contracts**:
   - Open contracts with various wages
   - Closed contracts
4. **Job Positions**: Multiple job positions for promotions/demotions
5. **Mail**: Mail template for `hr.employee.appraisal.line` (for Print & Send); ensure mail queue/outbox is usable if testing delivery

### Test Scenarios

- Single and multiple employee appraisals employee appraisals
- All change types (increment, decrement, promotion, demotion, both, decrement_demotion)
- Add Employees wizard: bulk add, skip no-contract, skip already-added
- Print & Send: bulk PDF, Send with/without PDF, skip no work email
- Reports: bulk (appraisal), per-line (Employee Appraisal Letter)
- Record rules: switch companies in navbar, verify appraisal/line visibility
- Edge cases (zero values, maximum values, missing data)
- State transitions and error conditions

---

## Notes for Test Implementation

1. Use `@tagged` decorator to organize tests
2. Use `setUp` method for common test data
3. Test both positive and negative cases
4. Include edge cases and boundary conditions
5. Test error messages are clear and helpful
6. Verify database state after operations
7. Test with different user permissions (user vs manager)
8. Consider testing with different languages if applicable
9. For Print & Send: `action_send` creates `mail.mail` with `scheduled_date`; run the mail queue (or `mail.mail` cron) if testing actual delivery
10. For record rules: use `with_context(allowed_company_ids=[...])` or switch company in the UI to simulate navbar selection

---

## Priority Levels

- **P0 (Critical)**: Contract processing, wage calculations, state management, constraints, record rules (company visibility)
- **P1 (High)**: Validations, auto-fill, computed fields, UI readonly states, Add Employees wizard, Print & Send (Send and Print), reports
- **P2 (Medium)**: Appraisal and line search (filters, Group By, SearchPanel), smart buttons, edge cases
- **P3 (Low)**: Performance tests, UI polish, error message wording, mail delivery timing
