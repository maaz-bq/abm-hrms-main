from odoo import models, fields


class Employee(models.Model):
    _inherit = 'hr.employee'

    fam_spouse = fields.Char(string="Spouse's Name", groups="hr.group_hr_user")
    fam_spouse_employer = fields.Char(string="Spouses's Employer", groups="hr.group_hr_user")
    fam_spouse_tel = fields.Char(string="Spouse's Telephone", groups="hr.group_hr_user")
    fam_children_ids = fields.One2many(string="Children", comodel_name='hr.employee.children', inverse_name='employee_id', groups="hr.group_hr_user")
    fam_father = fields.Char(string="Father's Name", groups="hr.group_hr_user")
    fam_father_date_of_birth = fields.Date(string="Father Date of Birth", groups="hr.group_hr_user")
    fam_mother = fields.Char(string="Mother's Name", groups="hr.group_hr_user")
    fam_mother_date_of_birth = fields.Date(string="Mother Date of Birth", groups="hr.group_hr_user")

    spouse_nid = fields.Char(string="Spouse's NID No", groups="hr.group_hr_user")
    spouse_mobile = fields.Char(string="Spouse's Mobile No", groups="hr.group_hr_user")
    spouse_occupation = fields.Char(string="Spouse's Occupation", groups="hr.group_hr_user")

    father_nid = fields.Char(string="Father's NID No", groups="hr.group_hr_user")
    father_mobile = fields.Char(string="Father's Mobile No", groups="hr.group_hr_user")
    father_occupation = fields.Char(string="Father's Occupation", groups="hr.group_hr_user")

    mother_nid = fields.Char(string="Mother's NID No", groups="hr.group_hr_user")
    mother_mobile = fields.Char(string="Mother's Mobile No", groups="hr.group_hr_user")
    mother_occupation = fields.Char(string="Mother's Occupation", groups="hr.group_hr_user")
