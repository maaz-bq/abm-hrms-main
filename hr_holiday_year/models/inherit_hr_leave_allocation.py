# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class HrLeaveAllocation(models.Model):
    _inherit = 'hr.leave.allocation'

    leave_year_id = fields.Many2one('date.range', string='Leave Year',
                                    help="Leave year this allocation belongs to",
                                    domain="[('type_id.holiday_year', '=', True)]")

    def action_set_leave_year_id(self):
        """Set leave_year_id based on matching date ranges
        date_from should be between date_start and date_end
        date_to should equal date_end (for mid-year joiners)
        """
        for allocation in self:
            if not allocation.active:
                continue
            
            if not allocation.date_from or not allocation.date_to:
                continue
            
            # Find matching date range where:
            # - date_from is between date_start and date_end
            # - date_to equals date_end
            year_start = allocation.date_from.strftime('%Y')
            year_end = allocation.date_to.strftime('%Y')

            date_range = self.env['date.range'].search([
                ('type_id.holiday_year', '=', True),
                ('date_start', '>=', f'{year_start}-01-01'),
                ('date_start', '<=', f'{year_start}-12-31'),
                ('date_end', '>=', f'{year_end}-01-01'),
                ('date_end', '<=', f'{year_end}-12-31'),
                ('active', '=', True)
            ], limit=1)

            if date_range:
                    allocation.leave_year_id = date_range.id
