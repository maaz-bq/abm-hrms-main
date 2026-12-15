from odoo import models, fields

class HREmergencyContacts(models.Model):
    """ Employee Emergency Contacts """
    _name = 'hr.emergency.contacts'
    _description = 'hr.emergency.contacts'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    contact_no = fields.Char(string="Contact No")
    contact_rel = fields.Many2one('hr.employee.contact.relation', string="Relation", ondelete='restrict')
    contact_name = fields.Char(string="Name")
    contact_address = fields.Text(string='Address')
