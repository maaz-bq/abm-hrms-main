# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrFestivalType(models.Model):
    _name = 'hr.festival.type'
    _description = 'Festival Type'
    _order = 'name'

    state = fields.Selection(
        [('draft', 'Draft'), ('approved', 'Approved'), ('cancelled', 'Cancelled')],
        string='Status',
        required=True,
        default='draft',
        copy=False,
    )
    name = fields.Char(string='Festival Name', required=True, translate=True)
    code = fields.Char(string='Code', required=True, copy=False, help='Unique code for this festival')
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    active = fields.Boolean(default=True, help='Inactive festivals are not selectable')
    rule_ids = fields.One2many(
        'hr.festival.bonus.rule',
        'festival_type_id',
        string='Bonus Rules',
        copy=True,
    )
    rule_count = fields.Integer(compute='_compute_rule_count', string='Rules')

    _sql_constraints = [
        ('unique_code_per_company', 'UNIQUE(code, company_id)',
         'Festival code must be unique per company.'),
    ]

    @api.depends('rule_ids')
    def _compute_rule_count(self):
        for rec in self:
            rec.rule_count = len(rec.rule_ids)

    def copy(self, default=None):
        default = dict(default or [])
        if 'code' not in default:
            base_code = (self.code or 'FESTIVAL').strip() + '_COPY'
            code = base_code
            company_id = default.get('company_id', self.company_id.id)
            n = 1
            while self.env['hr.festival.type'].search_count([('company_id', '=', company_id), ('code', '=', code)]):
                n += 1
                code = f'{base_code}_{n}'
            default['code'] = code
        return super().copy(default)

    def action_approve(self):
        """Set festival type to approved (then festival type and rules are readonly)."""
        self.ensure_one()
        self.state = 'approved'

    def action_cancel(self):
        """Set festival type to cancelled (readonly; not selectable in new payslips)."""
        self.ensure_one()
        self.state = 'cancelled'

    def action_open_rules(self):
        """Open bonus rules for this festival type. Use readonly list when approved or cancelled."""
        self.ensure_one()
        if self.state in ('approved', 'cancelled'):
            readonly_view = self.env.ref(
                'hr_payroll_festival_bonus.hr_festival_bonus_rule_view_tree_readonly',
                raise_if_not_found=False,
            )
            if readonly_view:
                return {
                    'name': _('Bonus Rules'),
                    'type': 'ir.actions.act_window',
                    'res_model': 'hr.festival.bonus.rule',
                    'view_mode': 'list',
                    'view_id': readonly_view.id,
                    'domain': [('festival_type_id', '=', self.id)],
                    'context': {'default_festival_type_id': self.id},
                }
        return {
            'name': _('Bonus Rules'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.festival.bonus.rule',
            'view_mode': 'list,form',
            'domain': [('festival_type_id', '=', self.id)],
            'context': {'default_festival_type_id': self.id},
        }
