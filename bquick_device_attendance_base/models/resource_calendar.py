from odoo import models, fields


class ResourceCalendar(models.Model):
    _inherit = 'resource.calendar'
    
    is_over_ride_day = fields.Boolean(
        default=False, 
        string="Over-Ride Day/Night Shift",
        help="Enable override for overnight shift handling"
    )
    check_in_start = fields.Float(
        string="Check-in Start (*)", 
        default=0.00,
        help="Start time for check-in window (in hours from midnight)"
    )

