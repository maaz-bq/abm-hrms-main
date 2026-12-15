# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrFestivalBonusRule(models.Model):
    _name = 'hr.festival.bonus.rule'
    _description = 'Festival Bonus Rule'
    _order = 'festival_type_id, sequence, min_months'

    festival_type_id = fields.Many2one(
        'hr.festival.type',
        string='Festival Type',
        required=True,
        ondelete='cascade',
    )
    sequence = fields.Integer(string='Sequence', default=10)
    name = fields.Char(string='Rule Name', help='e.g. 0-12 months, Probation')
    min_months = fields.Integer(
        string='Min Months',
        required=True,
        help='Minimum length of service in months (inclusive)',
    )
    max_months = fields.Integer(
        string='Max Months',
        required=True,
        default=12,
        help='Maximum length of service in months (inclusive). '
             'Use -1 for unlimited (no upper limit).',
    )
    amount_type = fields.Selection([
        ('percentage', 'Percentage of Wage'),
    ], string='Amount Type', required=True, default='percentage')
    amount_value = fields.Float(
        string='Percentage',
        required=True,
        digits='Payroll',
        help='Percentage of wage (e.g. 50 for 50%%)',
    )

    @api.constrains('min_months', 'max_months', 'festival_type_id')
    def _check_range(self):
        for rec in self:
            # max_months: only allow positive values or -1 (unlimited)
            if rec.max_months != -1 and rec.max_months <= 0:
                raise ValidationError(
                    _('Max Months must be positive or -1 (unlimited) for rule "%s".')
                    % (rec.name or rec.id)
                )
            if rec.max_months != -1 and rec.min_months > rec.max_months:
                raise ValidationError(
                    _('Min Months cannot be greater than Max Months for rule "%s".')
                    % (rec.name or rec.id)
                )
            # Check non-overlapping within same festival type
            others = rec.festival_type_id.rule_ids - rec
            rec_high = 999999 if rec.max_months == -1 else rec.max_months
            for other in others:
                other_high = 999999 if other.max_months == -1 else other.max_months
                # Overlap: ranges intersect
                if not (rec_high < other.min_months or other_high < rec.min_months):
                    rec_max_display = _('unlimited') if rec.max_months == -1 else rec.max_months
                    other_max_display = _('unlimited') if other.max_months == -1 else other.max_months
                    raise ValidationError(
                        _('Rules cannot overlap. Rule "%s" (months %s-%s) overlaps with '
                          'another rule (months %s-%s).')
                        % (rec.name or rec.id, rec.min_months, rec_max_display,
                           other.min_months, other_max_display)
                    )
