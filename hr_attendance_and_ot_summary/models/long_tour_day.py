from odoo import models, fields


class LongTourDay(models.Model):
    _name = 'hr.attendance.long.tour.day'
    _description = "Long Tour Day"

    date = fields.Date(string='Long Tour Date')

    """" Relational Fields """
    att_summary_line_id = fields.Many2one("hr.attendance.summary.line", string="Long Tour", required=True,
                                          ondelete='cascade')


class TempLongTourDay(object):

    def __init__(self, date=None):
        self.date = date
