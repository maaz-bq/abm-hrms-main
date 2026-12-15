from odoo import models, fields, api, _, exceptions


class DateRange(models.Model):
    _inherit = "date.range"

    current = fields.Boolean(string='Is Current?', compute='_compute_current', store=False)

    @api.onchange('date_start','date_end')
    def _compute_current(self):
        current_date = fields.Datetime.now().date()
        for r in self:
            if r.date_start and r.date_end and current_date >= r.date_start and current_date<= r.date_end:
                r.current = True
            else:
                r.current = False
