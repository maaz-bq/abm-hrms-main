# Time Off — Staged Approval (User Guide)

This guide describes how **staged time off approval** works in Odoo: supervisors first, then **HR Approver → Audit Approver → Head of HR Approver**, then final approval.

For the full document (examples, reset to draft, employee submit, FAQ), see **HR Leave Approval.md** in your project documentation pack.

---

## Approval flow

```
Employee submits leave (To Submit → Submit)
    → Supervisor chain (per employee — unchanged setup)
    → HR Approver (any group member)
    → Audit Approver (any group member)
    → Head of HR Approver (any group member)
    → Approved
```

Supervisor approval on mobile works as before. Only the step **after the last supervisor** is extended with HR, Audit, and Head of HR.

---

## Setup checklist

| Step | Action |
|------|--------|
| 1 | Assign users to **HR Approver**, **Audit Approver**, and **Head of HR Approver** under **Settings → Users** |
| 2 | Configure each employee’s **Holidays Approvers** tab (supervisor chain) as today |
| 3 | Confirm **Time Off Administrator** users who may **Reset to Draft** when needed |
| 4 | Assign **Time Off Officer** vs **Time Off Administrator** — officers create for supervised employees + self; administrators for anyone |

Shared groups are also used for manual attendance staged approval if that feature is active.

---

## Officer vs Administrator (employee selection)

| Role | Create time off for |
|------|---------------------|
| **Time Off Officer** | Yourself + employees in your supervisor approval chain |
| **HR / Audit / Head of HR Approver** | Any active employee in allowed companies |
| **Time Off Administrator** | Any active employee in allowed companies |
| **Employee (My Time Off)** | Yourself only |

---

## On the time off form

| Field / area | Meaning |
|--------------|---------|
| **To Submit** | Employee has not submitted yet — use **Submit** |
| **To Approve** | In the approval chain |
| **Approval Stage** | Supervisor, HR Approver, Audit Approver, or Head of HR Approver |
| **Pending Approver** | Current supervisor (supervisor stage only) |
| **Supporting Document** | Required attachment when the leave type allows it — attach while **To Submit**, before **Submit** |
| **Approbations** tab | Who approved, when, and at which stage |
| **Reset to Draft** | Time Off Administrator only — restarts the chain on next submit |

---

## Examples (short)

**Two supervisors:** Sup₁ → Sup₂ → HR → Audit → Head of HR → Approved  

**Empty supervisor chain:** HR → Audit → Head of HR → Approved  

**HR bypass:** After first supervisor, HR Approver approves → skips remaining supervisors → Audit → Head of HR → Approved  

**Reset:** Administrator resets to **To Submit** → employee fixes and **Submit** → full chain runs again  

---

## Actions available

| Action | Who | When |
|--------|-----|------|
| **Submit** | Employee | Status is **To Submit** |
| **Approve** | Current approver | Status is **To Approve** at their stage |
| **Refuse** | Current approver | Status is **To Approve** at their stage |
| **Reset to Draft** | Time Off Administrator | Any status except **To Submit** |

**Creating for someone else:** Time Off Officers pick **self + supervised employees**; staged approvers and Administrators pick **any employee** in allowed companies.

There is no “return for correction” button in this version — use **Refuse** or **Reset to Draft** instead.

---

**Binary Quest Limited** — [www.binaryquest.com](https://www.binaryquest.com)
