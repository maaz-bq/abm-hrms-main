# -*- coding: utf-8 -*-

LEGACY_GROUP_XMLIDS = [
  (
      'hr_holidays_multi_levels_approval_staged.group_hr_approver',
      'hr_staged_approval.group_hr_approver',
  ),
  (
      'hr_holidays_multi_levels_approval_staged.group_audit_approver',
      'hr_staged_approval.group_audit_approver',
  ),
  (
      'hr_holidays_multi_levels_approval_staged.group_head_hr_approver',
      'hr_staged_approval.group_head_hr_approver',
  ),
]


def post_init_hook(env):
    """Copy users from leave-staged groups to shared groups after module split."""
    for old_xmlid, new_xmlid in LEGACY_GROUP_XMLIDS:
        old_group = env.ref(old_xmlid, raise_if_not_found=False)
        if not old_group:
            continue
        new_group = env.ref(new_xmlid)
        if old_group.users:
            new_group.write({'users': [(4, user.id) for user in old_group.users]})
