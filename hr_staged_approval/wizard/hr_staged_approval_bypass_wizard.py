from odoo import fields, models, _


class HrStagedApprovalBypassWizard(models.TransientModel):
    _name = 'hr.staged.approval.bypass.wizard'
    _description = 'HR Supervisor Chain Bypass'

    res_model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    reason = fields.Text(string='Reason', required=True)
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'hr_staged_approval_bypass_wizard_attachment_rel',
        'wizard_id',
        'attachment_id',
        string='Attachments',
    )

    def action_confirm(self):
        self.ensure_one()
        record = self.env[self.res_model].browse(self.res_id)
        if not record.exists():
            return {'type': 'ir.actions.act_window_close'}
        record.sudo().message_post(
            body=_('HR bypass: %s', self.reason.strip()),
            message_type='comment',
            subtype_xmlid='mail.mt_note',
            attachment_ids=self.attachment_ids.ids,
        )
        if hasattr(record, '_action_hr_bypass'):
            record._action_hr_bypass()
        return {'type': 'ir.actions.act_window_close'}
