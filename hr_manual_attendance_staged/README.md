# Manual Attendance — Staged Approval (User Guide)

Manual attendance requests (standalone or batch) follow the same **HR Approver → Audit Approver → Head of HR Approver** steps as time off, after the employee’s supervisor chain.

---

## Approval flow

```
Employee (or HR) submits manual attendance
    → Supervisor chain (per employee — Holidays Approvers tab)
    → HR Approver (any group member)
    → Audit Approver (any group member)
    → Head of HR Approver (any group member)
    → Approved (attendance record created)
```

### Special cases

| Situation | What happens |
|-----------|----------------|
| **No supervisors** on employee | Starts at **HR Approver** after submit |
| **HR user submits for another employee** | Supervisor chain skipped — starts at **HR Approver** |
| **HR Approver approves during supervisor stage** | Remaining supervisors skipped → **Audit** |
| **Batch request** | Approve the **batch header**; lines are not approved one by one |
| **Tour batch** | Multiple employees — **no supervisor step**; starts at **HR Approver** |

---

## Tour attendance batches

Tour batches (`hr.manual.attendance.batches.tour`) include **multiple employees**, each with their own supervisor chain. Approval therefore **skips supervisors** and runs:

```
Submit tour batch
    → HR Approver
    → Audit Approver
    → Head of HR Approver
    → Approved (attendance lines generated for all employees)
```

Use **Pending Tour Attendance Batches** under Manual Attendance for records waiting on your approval step.

**Menu access:** Tour batch menus are visible to **Attendance Officer**, **Attendance Administrator**, **HR Approver**, **Audit Approver**, and **Head of HR Approver**. Administrator inherits Officer.

---

## Setup (one-time)

### 1. Assign the same groups as time off

Go to **Settings → Users & Companies → Users** and assign:

| Group | Role |
|-------|------|
| **Attendance Officer** | Group defined in **Attendance Settings** (`hr_attendance_settings`), shown under **Attendances**. Pending menus; Supervised menus (own + chain); create for **supervised employees + self**; full access to **tour batches** |
| **Attendance Administrator** | Inherits Officer. All Manual Attendance / All Batches; create for **any employee**; full access to **tour batches** |
| **HR Approver** | HR step; can create for any employee in allowed companies; can bypass supervisors; HR-created requests skip supervisor |
| **Audit Approver** | Audit step; can create for any employee in allowed companies |
| **Head of HR Approver** | Final approval; can create for any employee in allowed companies |

If HR/Audit/Head of HR groups are already set up for **time off** staged approval, no duplicate work is needed for those roles.

### 2. Supervisor chains

Per employee: **Employees → [employee] → Holidays Approvers** — same list used for leave.

---

## On the manual attendance form

| Field / area | Meaning |
|--------------|---------|
| **Approval Stage** | Supervisor, HR Approver, Audit Approver, or Head of HR Approver |
| **Pending Approver** | Current supervisor (supervisor stage only) |
| **Approbations** tab | Who approved and at which stage |
| **Approve** | Advances to the next stage |
| **Refuse** | Rejects the request |

During staged approval, use **Approve** to move forward. Final approval happens at the **Head of HR Approver** step.

---

## Officer vs Manager (employee selection)

When creating manual attendance for another person:

| Role | Who can be selected in **Employee** |
|------|-------------------------------------|
| **Attendance Officer** | Yourself + employees in your supervisor approval chain (Holidays Approvers) |
| **HR / Audit / Head of HR Approver** | Any active employee in allowed companies |
| **Attendance Manager** | Any active employee in your allowed companies |
| **Employee** (Supervised Manual Attendance Batches) | Yourself only |

Same supervisor chain as time off. Applies to **standalone** requests and **batches**. Staged approvers can create a batch and its lines for any employee in their allowed companies. Employees open **Supervised Manual Attendance Batches** to see and create **their own** batch records.

---

## Who sees requests to approve

Users see requests in their approval queue when they are the pending supervisor **or** when the request is at a group stage they belong to (HR, Audit, or Head of HR).

---

## Quick reference

| Situation | Result |
|-----------|--------|
| Last supervisor approves | **HR Approver** — not approved yet |
| Empty supervisor chain | Starts at **HR Approver** |
| HR Approver approves during supervisor stage | Skips remaining supervisors → **Audit** |
| HR submits for someone else | Starts at **HR Approver** |
| Head of HR Approver approves | **Approved**; attendance created |
| Batch | Approve the batch, not individual lines |

---

## Examples

### Example 1 — Employee request with one supervisor

Employee submits → Manager approves → HR → Audit → Head of HR → Approved.

### Example 2 — HR enters attendance for an employee

HR user creates and submits for an employee → skips supervisors → HR → Audit → Head of HR → Approved.

### Example 3 — Batch of manual attendance lines

HR creates a batch with multiple employees → submits batch → supervisors (per employee rules) → group stages on the **batch** → Approved applies to the batch.

---

For full time off rules (submit, reset to draft, HR bypass detail), see **HR Leave Approval.md**.

---

**Binary Quest Limited** — [www.binaryquest.com](https://www.binaryquest.com)
