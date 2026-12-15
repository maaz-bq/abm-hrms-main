from odoo import models, fields



class HrAttendance(models.Model):
    _inherit = 'hr.attendance'
    
    in_mode = fields.Selection(selection_add=[('batch', "Batch")])
    out_mode = fields.Selection(selection_add=[('batch', "Batch")])