# HR Employee Appraisal - User Guide

## Table of Contents

1. [Introduction](#introduction)
2. [Getting Started](#getting-started)
3. [Understanding Employee Appraisals](#understanding-employee-appraisals)
4. [Creating an Employee Appraisal](#creating-an-employee-appraisal)
5. [Types of Changes](#types-of-changes)
6. [Approval Workflow](#approval-workflow)
7. [Print & Send](#print--send)
8. [Common Scenarios](#common-scenarios)
9. [Viewing and Managing Appraisals](#viewing-and-managing-appraisals)
10. [Troubleshooting](#troubleshooting)
11. [Frequently Asked Questions](#frequently-asked-questions)

---

## Introduction

### What is Employee Appraisal?

The Employee Appraisal module allows you to make changes to employee contracts, including:

- **Salary increases or decreases** (increments/decrements)
- **Job position changes** (promotions/demotions)
- **Combined changes** (salary and job position together)

When you approve an appraisal, the system automatically:

- Sets the old contract end date
- Creates a new contract with the updated information
- Updates the employee's job position (if applicable)

### Who Can Use This Module?

- **HR Managers**: Can create, confirm, and approve appraisals
- **HR Users**: Can create and confirm appraisals (approval may require manager rights)

---

## Getting Started

### Accessing Employee Appraisals

1. Go to **Employees → Payroll → Employee Appraisals**.
2. You will see a list of employee appraisals (if any exist).

**Multi-company:** If your instance uses multiple companies, only appraisals for the companies you have selected in the top bar are shown.

### Configuring Default Settings

You can configure default values for appraisals in the system settings:

1. Go to **Settings → Employees → Appraisal**
2. Set **Default Value for Appraisal (%)**: This is the default percentage value that will be used for new contract lines when creating appraisals
3. This value can be overridden for each individual appraisal

**Note:** This setting is company-dependent, so each company can have its own default value.

---

## Understanding Employee Appraisals

### What is an Appraisal?

An appraisal is a record that groups together one or more contract changes for employees. Think of it as a "batch" of changes that will all take effect on the same date.

### Key Concepts

**Effective Date**: The date when the changes will take effect. This is the date the new contract will start. Required before approval, but can be set at any time before that.

**State**: Every appraisal goes through four stages:

- **Draft**: You can still make changes, no contracts generated yet
- **Contract Generated**: New contracts have been created (in draft state), but you can still make changes
- **Confirmed**: Changes are locked, ready for approval
- **Approved**: Changes have been processed and contracts activated

**Contract Lines**: Each employee's change is recorded as a "line" in the appraisal. One appraisal can contain changes for multiple employees.

---

## Creating an Employee Appraisal

### Step-by-Step Guide

#### Step 1: Create New Appraisal

1. Click the **Create** button
2. Fill in the basic information:

   - **Title**: Give your appraisal a descriptive name (e.g., "Q1 2024 Salary Review")
   - **Default Value (%)**: Default percentage value for new contract lines (e.g., 10 for 10%). This is pre-filled from company settings but can be overridden. Used when Adjustment Type is Percentage.
   - **Effective Date**: Select when these changes should take effect (required before approval, can be set later)
   - **Company**: Select the company (if you have access to multiple companies)
   - **Description**: Add any notes or context (optional)

#### Step 2: Add Contract Lines

1. Open the **Contract Lines** tab.
2. Add employees:

   - **Add Employees** (recommended): Click **Add Employees** in the header. In the wizard, select one or more employees (only those in the same company with an **open contract** and not already in the appraisal) and click **Process**. Lines are created with contract, current wage, and job filled in. Employees without an open contract or already added are skipped and noted in the chatter.
   - **Add a line**: Click **Add a line** and choose the employee, contract, and other fields manually.

3. For each line, fill in:

   **Employee Selection:**
   - Select the **Employee** from the dropdown
   - The system will automatically fill:
     - Current contract
     - Current wage
     - Current job position

   **Change Type:**
   - Select what type of change you're making (see [Types of Changes](#types-of-changes) below)

   **For Salary Changes (Increment/Decrement):**
   - **Method**: Choose Percentage or Fixed Amount
   - **Value**: Enter the amount
     - For Percentage: Enter the percentage (e.g., 15 for 15%)
     - For Fixed: Enter the dollar amount (e.g., 5000)

   **For Job Changes (Promotion/Demotion):**
   - **New Job Position**: Select the new job position

   **Combined Changes:**
   - Fill in both salary and job position fields

4. Click **Save** or move to the next line

#### Step 3: Generate Contracts

1. Review all the contract lines
2. Check the **New Wage** column to verify calculations
3. Ensure all required fields are filled:
   - For promotions/demotions: New Job Position must be set
   - For increments/decrements: Value must be entered
4. Click **Generate Contracts** button

   - The system validates all lines (including New Job Position requirements)
   - New contract records are created (in draft state) for each employee
   - The state changes to "Contract Generated"
   - You can still make changes at this stage

#### Step 4: Confirm

1. Review the generated contracts in the Contract Lines tab
2. Verify all new contracts have been created (check the "New Contract" column)
3. Click **Confirm** button

   - This locks the appraisal and prevents further changes to contract lines
   - The state changes to "Confirmed"
   - You can still reset back to "Contract Generated" if needed

#### Step 5: Approve

1. Ensure **Effective Date** is set (required before approval)
2. Review the confirmed appraisal one final time
3. Click **Approve** button

   - The system will process all changes
   - Old contracts get an end date of one day before the effective date
   - New contracts are activated (set to "open" state) starting on the effective date
   - Employee job positions are updated (if applicable)
   - The state changes to "Approved"

---

## Types of Changes

### 1. Increment (Salary Increase Only)

**When to use**: Giving an employee a raise without changing their job position.

**What to fill:**

- Change Type: **Increment**
- Method: Percentage or Fixed
- Value: The increase amount
- New Job Position: Leave empty

**Example**: Employee earns $50,000. You want to give a 10% raise.

- Method: Percentage
- Value: 10
- New Wage: $55,000

### 2. Decrement (Salary Decrease Only)

**When to use**: Reducing an employee's salary without changing their job position.

**What to fill:**

- Change Type: **Decrement**
- Method: Percentage or Fixed
- Value: The decrease amount
- New Job Position: Leave empty

**Example**: Employee earns $50,000. You need to reduce by $5,000.

- Method: Fixed
- Value: 5000
- New Wage: $45,000

### 3. Promotion (Job Position Increase Only)

**When to use**: Moving an employee to a higher position without changing their salary.

**What to fill:**

- Change Type: **Promotion**
- New Job Position: Select the new position
- Method and Value: Will be automatically disabled (no salary change)

**Example**: Promoting a Junior Developer to Senior Developer with same salary.

### 4. Demotion (Job Position Decrease Only)

**When to use**: Moving an employee to a lower position without changing their salary.

**What to fill:**

- Change Type: **Demotion**
- New Job Position: Select the new position
- Method and Value: Will be automatically disabled (no salary change)

**Example**: Moving an employee to a different role at the same pay level.

### 5. Increment & Promotion (Both Salary and Job Increase)

**When to use**: Promoting an employee AND giving them a raise.

**What to fill:**

- Change Type: **Increment & Promotion**
- Method: Percentage or Fixed
- Value: The salary increase
- New Job Position: Select the new position

**Example**: Promoting to Manager with a 20% salary increase.

### 6. Decrement & Demotion (Both Salary and Job Decrease)

**When to use**: Moving an employee to a lower position with a salary reduction.

**What to fill:**

- Change Type: **Decrement & Demotion**
- Method: Percentage or Fixed
- Value: The salary decrease
- New Job Position: Select the new position

**Example**: Restructuring that moves employee to a lower role with reduced pay.

---

## Approval Workflow

### The Four States

#### Draft State

- You can add, edit, or remove contract lines
- You can modify title, description, default value percentage, and effective date
- You can delete the entire appraisal
- Changes are not yet applied to contracts
- No contracts have been generated yet

**Actions Available:**

- **Add Employees**: Open wizard to add multiple employees at once
- **Generate Contracts**: Create new contract records and move to Contract Generated state

#### Contract Generated State

- You can still add, edit, or remove contract lines
- New contract records have been created (in draft state) for each employee
- You can regenerate contracts if you make changes
- You can view the generated contracts in the Contract Lines tab

**Actions Available:**

- **Add Employees**: Add more employees to the appraisal
- **Generate Contracts**: Regenerate contracts if changes were made
- **Reset to Draft**: Remove all generated contracts and go back to Draft (with confirmation)
- **Confirm**: Lock the appraisal and prepare for approval

#### Confirmed State

- You cannot edit contract lines
- You cannot modify appraisal details (except Effective Date)
- You can still view all information
- All new contracts have been generated and are ready for approval

**Actions Available:**

- **Reset to Contract Generation**: Go back to make changes to contract lines
- **Approve**: Process the changes and activate contracts
- **Print & Send**: Print a bulk PDF or send increment letters by email (see [Print & Send](#print--send))

#### Approved State

- All fields are locked
- Changes have been applied
- Old contracts have an end date set (one day before effective date)
- New contracts are activated (set to "open" state) starting on the effective date
- Employee records are updated (job positions if applicable)

**Actions Available:**

- **Print & Send**: Print a bulk PDF or send increment letters by email (see [Print & Send](#print--send))

### Workflow Diagram

```text
Draft → Generate Contracts → Contract Generated → Confirm → Approved
  ↑                              ↓                    ↓
  └──────────────────────────────┘                    │
  (Reset to Draft)                    (Reset to Contract Generation)
```

---

## Print & Send

When an appraisal is **Confirmed** or **Approved**, the **Print & Send** button in the header opens a wizard to print a bulk PDF or send increment letters by email.

### Wizard Fields

- **Appraisal** (read-only): The current appraisal.
- **Email Template**: Mail template for `hr.employee.appraisal.line`. Used when sending emails.
- **PDF Template (for Email)**: Optional. Per‑employee PDF (e.g. increment letter) attached to each email.
- **Email Preview**: Shows a sample of the email body from the template.

### Actions

- **Print**: Generates a **bulk PDF** (one page per employee) and downloads it. Uses the report on the appraisal. No email is sent.
- **Send**: Sends **one email per contract line** to the employee’s work email. If a PDF template is chosen, that PDF is attached. Emails are queued (scheduled in about 1 minute). Employees without a work email are skipped and the wizard shows how many were sent and how many were skipped. Details are posted in the line chatter.

You can also use the **Print** option from the document/Report menu on the appraisal (bulk) or on a contract line (per‑employee letter).

---

## Common Scenarios

### Scenario 1: Annual Salary Review

**Situation**: You need to give 20 employees a 5% salary increase effective January 1st.

**Steps:**

1. Create new appraisal
2. Title: "2024 Annual Salary Review"
3. Effective Date: January 1, 2024
4. Add 20 contract lines:

   - Select each employee
   - Change Type: Increment
   - Method: Percentage
   - Value: 5
5. Review all lines
6. Click **Generate Contracts** (state changes to "Contract Generated")
7. Click **Confirm** (state changes to "Confirmed")
8. Click **Approve** (state changes to "Approved")

### Scenario 2: Department Promotion

**Situation**: Promoting 3 employees to Manager positions with 15% salary increase.

**Steps:**

1. Create new appraisal
2. Title: "Q1 2024 Management Promotions"
3. Effective Date: (select date)
4. Add 3 contract lines:

   - Select each employee
   - Change Type: Increment & Promotion
   - Method: Percentage
   - Value: 15
   - New Job Position: Manager
5. Click **Generate Contracts** (state changes to "Contract Generated")
6. Click **Confirm** (state changes to "Confirmed")
7. Click **Approve** (state changes to "Approved")

### Scenario 3: Cost Reduction

**Situation**: Need to reduce salaries by 10% for a specific department.

**Steps:**

1. Create new appraisal
2. Title: "Department Restructuring - Salary Adjustment"
3. Effective Date: (select date)
4. Add contract lines for affected employees:

   - Change Type: Decrement
   - Method: Percentage
   - Value: 10
5. Review carefully
6. Click **Generate Contracts** (state changes to "Contract Generated")
7. Click **Confirm** (state changes to "Confirmed")
8. Click **Approve** (state changes to "Approved")

### Scenario 4: Job Reclassification

**Situation**: Moving employees to new job titles without salary changes.

**Steps:**

1. Create new appraisal
2. Title: "Job Title Reclassification"
3. Effective Date: (select date)
4. Add contract lines:

   - Change Type: Promotion (or Demotion if appropriate)
   - New Job Position: Select new position
5. Click **Generate Contracts** (state changes to "Contract Generated")
6. Click **Confirm** (state changes to "Confirmed")
7. Click **Approve** (state changes to "Approved")

---

## Viewing and Managing Appraisals

### Appraisal List View

The list shows:

- **Name**: Appraisal reference number (auto‑generated)
- **Title**: Your descriptive title
- **Effective Date**: When changes take effect
- **Approval Date**: Date when approved (if applicable)
- **Company**: Company of the appraisal
- **State**: Draft, Contract Generated, Confirmed, or Approved (badge)

### Filtering and Searching

**Search:** By name or title in the search bar.

**Filters (top):** Draft, Contract Generated, Confirmed, Approved.

**Group By:** Effective Date, Approval Date, Company, State.

**SearchPanel (left):** Filter by **Status** (State) or **Company**; counters show how many records in each.

### Appraisal Form View

**Smart Button**: Shows summary statistics

- **Job Changes**: Number of employees with job position changes
- **Total Δ Wage**: Total wage difference across all employees

**Contract Lines tab:**

- All employees in the appraisal, with current wage, change type, method/value, new wage, and new job
- Optional columns: **ID** (employee identification), **Dept** (department), **New Contract** (after approval)

**Description Tab**:

- View or edit description (in draft state only)

### Viewing Individual Contract Lines

Click the **Job Changes** or **Δ Wage** smart button to open the contract lines for this appraisal. From a line you can open the full form.

---

## Troubleshooting

### Problem: Cannot select an employee

**Possible Causes:**

- Employee doesn't have an active (open) contract
- Employee belongs to a different company than the appraisal

**Solution:**

- Ensure the employee has an active contract
- Check that the appraisal company matches the employee's company

### Problem: Cannot generate contracts

**Possible Causes:**

- Missing required fields (employee, contract, change type)
- Validation errors (e.g., promotion without new job position)
- Duplicate employees in the lines
- Missing value for increment/decrement types

**Solution:**

- Check error messages at the top of the form
- Ensure all required fields are filled
- Remove duplicate employees
- Verify new job position is set for promotions/demotions
- Enter value for salary changes (increment/decrement)

### Problem: Cannot confirm appraisal

**Possible Causes:**

- Appraisal is not in "Contract Generated" state
- Not all lines have generated contracts
- Missing required fields

**Solution:**

- Ensure you have clicked "Generate Contracts" first
- Verify all contract lines show a "New Contract" in the list
- Check for any validation errors

### Problem: New wage shows zero

**Possible Causes:**

- Current wage is not set
- Value is not entered for increment/decrement
- Change type is promotion/demotion (wage stays same)

**Solution:**

- Ensure employee has a contract with a wage
- Enter value for salary changes
- For promotion/demotion, wage staying the same is expected

### Problem: Cannot edit after confirmation

**This is by design!** Once confirmed, appraisals are locked to prevent accidental changes.

**Solution:**

- Click **Reset to Contract Generation** to go back and make changes
- Then generate contracts and confirm again after corrections

**Note:** If you're in "Contract Generated" state, you can click **Reset to Draft** to remove all generated contracts and start over.

### Problem: Percentage calculation seems wrong

**Check:**

- For Increment: New Wage = Current Wage × (1 + Value/100)
- For Decrement: New Wage = Current Wage × (1 - Value/100)

**Example**: $10,000 with 10% increment = $11,000

**Example**: $10,000 with 10% decrement = $9,000

### Problem: Cannot approve

**Possible Causes:**

- Appraisal is not in "Confirmed" state
- Effective Date is not set (required before approval)
- No contract lines added
- Not all lines have generated contracts

**Solution:**

- Ensure appraisal is in "Confirmed" state
- Set the Effective Date (required before approval)
- Ensure all contract lines have generated contracts
- Check for any validation errors

### Problem: Print & Send — employees not receiving emails

**Possible Causes:**

- Employee has no **Work Email**
- **Email Template** not set or wrong model (`hr.employee.appraisal.line`)
- Emails are queued; they are sent after a short delay (about 1 minute)

**Solution:**

- Ensure each employee has a work email in their record
- Select an email template for `hr.employee.appraisal.line`
- Check the chatter on the lines for “Email queued” or “Skipped: no work email”; check the email queue (e.g. via Discuss or Outbox) if your instance queues mail

---

## Frequently Asked Questions

### Q: Can I add the same employee twice in one appraisal?

**A:** No. Each employee can only appear once per appraisal. If you need to make multiple changes to the same employee, create separate appraisals or combine them into one line.

### Q: What happens to the old contract when I approve?

**A:** The old contract gets an end date of one day before the effective date. Odoo will automatically expire it when the end date is reached. A new contract is created starting on the effective date.

### Q: Can I cancel an approved appraisal?

**A:** No. Once approved, the changes are permanent. You would need to create a new appraisal to reverse changes if needed.

### Q: Can I approve multiple appraisals for the same employee?

**A:** Yes, but they must be sequential. You cannot have two pending (draft or confirmed) appraisals for the same employee's contract at the same time.

### Q: What if an employee doesn't have a contract?

**A:** You cannot add them to an appraisal. Employees must have an active (open) contract to be included.

### Q: Can I change the effective date after confirmation?

**A:** Yes, you can change the effective date even when the appraisal is in "Confirmed" state. However, it must be set before you can approve the appraisal.

### Q: What's the difference between Percentage and Fixed?

**A:**

- **Percentage**: Calculates based on current wage (e.g., 10% of $50,000 = $5,000 increase)
- **Fixed**: Adds/subtracts a specific dollar amount (e.g., $5,000 increase regardless of current wage)

### Q: Can I see what the new wage will be before approving?

**A:** Yes! The **New Wage** column in the contract lines shows the calculated new wage. Review this before generating contracts and confirming.

### Q: What is the "Default Value (%)" field?

**A:** This field sets the default percentage value for new contract lines when you create them. It's pre-filled from your company settings (configured in Settings → Employees → Appraisal), but you can override it for each appraisal. This value is used when the Adjustment Type is "Percentage". For example, if you set it to 10, new lines will default to 10% increment/decrement.

### Q: What if I make a mistake after approval?

**A:** You cannot undo an approved appraisal. You would need to create a new appraisal to correct the mistake.

### Q: Can I approve appraisals in the past?

**A:** Technically yes, but be careful. The effective date determines when the new contract starts. Using past dates may cause issues with payroll calculations.

### Q: How do I know which employees are in an appraisal?

**A:** Open the appraisal and go to the **Contract Lines** tab, or click the **Job Changes** (or **Δ Wage**) smart button to see the lines.

### Q: How do I send increment letters by email?

**A:** When the appraisal is Confirmed or Approved, click **Print & Send**. Choose an **Email Template** (for `hr.employee.appraisal.line`) and optionally a **PDF Template** for the per‑employee letter. Click **Send**. One email per contract line is queued to the employee’s work email; employees without a work email are skipped.

### Q: What happens if I delete a draft appraisal?

**A:** The appraisal and all its lines are permanently deleted. This cannot be undone.

### Q: Can I copy an appraisal?

**A:** The system doesn't have a copy function, but you can:

1. Open the appraisal
2. Note the details
3. Create a new appraisal with similar information

### Q: Why can't I select a job position?

**A:** Make sure:

- The change type requires a job position (Promotion, Demotion, Increment & Promotion, Decrement & Demotion)
- The job position exists in the system
- The job position belongs to the same company

### Q: What does "Total Δ Wage" mean?

**A:** It's the total change in wages across all employees in the appraisal. A positive number means overall salary increase, negative means overall decrease.

---

## Best Practices

### 1. Plan Ahead

- Review all changes before creating the appraisal
- Double-check calculations
- Ensure effective dates are appropriate

### 2. Use Descriptive Titles

- Make it easy to identify appraisals later
- Include date, reason, or department in the title
- Example: "2024 Q1 Sales Team Increments"

### 3. Review Before Generating Contracts

- Check all contract lines
- Verify new wages are correct (check the "New Wage" column)
- Ensure job positions are appropriate
- Look for any duplicate employees
- Verify all required fields are filled (New Job Position for promotions/demotions, Value for increments/decrements)

### 4. Review Before Confirming

- Verify all new contracts have been generated (check the "New Contract" column)
- Double-check that all calculations are correct
- Ensure effective date is set (if you plan to approve soon)

### 5. Keep Descriptions

- Add context in the description field
- Note the reason for changes
- Reference any approvals or policies

### 6. Effective Date Planning

- Don't use past dates unless absolutely necessary
- Consider payroll processing cycles
- Coordinate with other HR processes
- Remember: Effective Date is required before approval, but can be set at any time before that

### 7. Batch Similar Changes

- Group employees with similar changes in one appraisal
- Makes tracking and reporting easier
- Reduces administrative overhead

### 8. Verify After Approval

- Check that new contracts were activated (set to "open" state)
- Verify old contracts have end dates set
- Verify employee job positions updated
- Confirm wage changes are correct

---

## Quick Reference

### Change Types Summary

| Change Type | Salary Change | Job Change | When to Use |
| ---------- | ------------- | ---------- | ----------- |
| Increment | Yes - Increase | No | Salary raise only |
| Decrement | Yes - Decrease | No | Salary reduction only |
| Promotion | No | Yes - Higher | Job promotion, same pay |
| Demotion | No | Yes - Lower | Job change, same pay |
| Increment & Promotion | Yes - Increase | Yes - Higher | Promotion with raise |
| Decrement & Demotion | Yes - Decrease | Yes - Lower | Demotion with pay cut |

### Workflow States

| State | Can Edit | Can Delete | Next Action |
| ----- | -------- | ---------- | ----------- |
| Draft | Yes | Yes | Generate Contracts |
| Contract Generated | Yes | No | Confirm or Reset to Draft |
| Confirmed | No | No | Approve or Reset to Contract Generation |
| Approved | No | No | None (complete) |

### Required Fields by Change Type

| Change Type | Method | Value | New Job Position |
| ---------- | ------ | ----- | ---------------- |
| Increment | Required | Required | Must be empty |
| Decrement | Required | Required | Must be empty |
| Promotion | Disabled | Disabled | Required |
| Demotion | Disabled | Disabled | Required |
| Increment & Promotion | Required | Required | Required |
| Decrement & Demotion | Required | Required | Required |

---

## Getting Help

If you encounter issues not covered in this guide:

1. Check the error messages - they usually explain what's wrong
2. Review this guide's Troubleshooting section
3. Contact your system administrator
4. Check with your HR manager for policy questions

---

## Glossary

**Appraisal**: A record that groups contract changes for one or more employees

**Contract Line**: A single employee's change within an appraisal

**Effective Date**: The date when contract changes take effect

**Increment**: A salary increase

**Decrement**: A salary decrease

**Promotion**: Moving to a higher job position

**Demotion**: Moving to a lower job position

**State**: The current stage of an appraisal (Draft, Contract Generated, Confirmed, Approved)

**New Wage**: The calculated salary after the change is applied

**Current Wage**: The employee's salary before the change

---

Last updated for module version 18.0.1.0.0
