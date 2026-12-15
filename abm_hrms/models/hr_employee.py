from odoo import models, fields, api, _
from dateutil.relativedelta import relativedelta


class InheritedHrEmployee(models.Model):
    _inherit = 'hr.employee'
    
    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        """Override name_search to include identification_id in search"""
        domain = list(args or [])

        if name:
            # Without read access on hr.employee core reroutes the search to
            # hr.employee.public, which only carries a subset of the columns.
            model = self if self.has_access('read') else self.env['hr.employee.public']
            searchable = [
                field
                for field in ('name', 'identification_id', 'work_email')
                if field in model._fields
            ]
            name_domain = ['|'] * (len(searchable) - 1) + [
                (field, operator, name) for field in searchable
            ]
            domain = ['&'] + name_domain + domain if domain else name_domain

        records = self.search(domain, limit=limit)
        return [(record.id, record.display_name) for record in records]

    identification_id = fields.Char(string='Identification No', groups="base.group_user", tracking=True)
           
    application_date = fields.Date(string="Application Date", groups="hr.group_hr_user")
    blood_group = fields.Selection(
        [('o_neg', 'O-'), ('o_pos', 'O+'), ('b_neg', 'B-'), ('b_pos', 'B+'), ('a_neg', 'A-'), ('a_pos', 'A+',),
         ('ab_neg', 'AB-'), ('ab_pos', 'AB+')], string="Blood Group", default='', groups="hr.group_hr_user")
    contact_no = fields.Char(string="Mobile (Personal)", groups="hr.group_hr_user")
    date_of_confirmation = fields.Date("Date of Confirmation", groups="hr.group_hr_user")    
    disbursement_type = fields.Selection([
        ('bank', 'Bank'),
        ('cash', 'Cash'),
        ('bank_cash', 'Bank & Cash')
    ], string="Payment Type", groups="hr.group_hr_user")
    door_card_no = fields.Char(string="Door Card No", groups="hr.group_hr_user")
    education_last = fields.Char(string='Education (Last)', help='Last education name', groups="hr.group_hr_user")
    email_personal = fields.Char(string='Email(Personal)', groups="hr.group_hr_user")
    employee_category = fields.Selection([
        ('staff', 'Staff'),
        ('worker', 'Worker'),
    ], string='Employee Category', default='', groups="hr.group_hr_user")
    end_date_of_contract = fields.Date("Contract End Date", groups="hr.group_hr_user")
    fam_father_mobile = fields.Char("Father's Phone", groups="hr.group_hr_user")
    fam_mother_mobile = fields.Char("Mother's Phone", groups="hr.group_hr_user")
    fam_spouse = fields.Char(string="Spouse's Name", groups="hr.group_hr_user")
    fam_spouse_designation = fields.Char(string="Spouse's Designation", groups="hr.group_hr_user")
    fam_spouse_mobile = fields.Char(string="Spouse's Phone", groups="hr.group_hr_user")
    fam_spouse_organization = fields.Char(string="Spouse's Organization", groups="hr.group_hr_user")
    fam_spouse_qualification = fields.Char(string="Spouse's Qualification", groups="hr.group_hr_user")
    fax_no = fields.Char(string="Fax No(Official)", groups="hr.group_hr_user")
    forecasting_confirmation = fields.Date("Forecasting Confirmation", groups="hr.group_hr_user", help="Forecasting confirmation")
    guardian_name = fields.Char(string="Guardian Name", groups="hr.group_hr_user")
    height = fields.Char(string="Height (in Feet & Inches)", groups="hr.group_hr_user")
    housing_status = fields.Selection(string='Housing Status', selection=[('own', 'Own Home'), ('rent', 'Rent'), ('dorm', 'Dormitory'), ('other', 'Others')], help='Type of accommodation', default='', groups="hr.group_hr_user")
    id_card_no = fields.Char(string="Employee ID", groups="hr.group_hr_user")
    id_expiry_date = fields.Date(string='Expiry Date', help='Expiry date of Identification ID', groups="hr.group_hr_user")
    is_engineer = fields.Boolean(string='Is Engineer?', groups="hr.group_hr_user")
    is_previous_applicant = fields.Boolean('Previous Applied?', help="Have you previously applied for any employment in This Company?", default=False, groups="hr.group_hr_user")
    is_separated = fields.Boolean(string="Is Separated?", default=False, help="If checked then employee has resigned/fired/etc", groups="hr.group_hr_user")
    job_description = fields.Text(string='Job Descriptions', help="Summery of job responsibility", groups="hr.group_hr_user")
    managerial_type = fields.Selection( string='Employee Managerial Type', selection=[('management', 'Management'), ('non_management', 'Non Management'), ('third_party', 'Third Party')], help='Employee Managerial Type', default='', groups="hr.group_hr_user")
    medical_info = fields.Text(string='Medical Information', groups="hr.group_hr_user")
    nid = fields.Char(string="NID", groups="hr.group_hr_user")
    no_of_female_children = fields.Integer(string="No. of Female Children", groups="hr.group_hr_user")
    no_of_male_children = fields.Integer(string="No. of Male Children", groups="hr.group_hr_user")
    p_account_holder = fields.Char(string="Account Holder", help="Personal A/C Account Holder", groups="hr.group_hr_user")  
    p_account_type = fields.Selection([('normal', 'Normal'), ('salary', 'Salary')], string="Account Type", default='', help="Personal A/C Type", groups="hr.group_hr_user")
    p_address_id = fields.Text(string='Permanent Address', groups="hr.group_hr_user")
    p_bank_account_no = fields.Char(string='Account No', help='Personal Account No', groups="hr.group_hr_user")
    p_name_of_nominee = fields.Char(string="Nominee Name", help="Personal A/C Nominee Name", groups="hr.group_hr_user")
    present_address = fields.Text(string='Present Address', groups="hr.group_hr_user")
    previous_applied_post = fields.Char(string="Previously Applied Position", groups="hr.group_hr_user")
    previous_applied_year = fields.Char(string="Year", groups="hr.group_hr_user")
    reference = fields.Text(string="Reference", groups="hr.group_hr_user")
    religion = fields.Selection([('islam', 'Islam'), ('sanatan', ' Sanatan'), ('buddhism', 'Buddhism'), ('christianity', 'Christianity'), ('others', 'Others')], string="Religion", default='', groups="hr.group_hr_user")
    s_account_holder = fields.Char(string="Salary Account Holder", help="Salary A/C Account Holder", groups="hr.group_hr_user")
    s_account_type = fields.Selection([('normal', 'Normal'), ('salary', 'Salary')], string="Salary Account Type", default='', help="Salary A/C Type", groups="hr.group_hr_user") 
    s_bank_account_no = fields.Char(string='Salary Account No', help='Salary Account No', groups="hr.group_hr_user")
    s_contact_email_of_nominee = fields.Char(string="Nominee Contact No. & Email", help="Personal A/C Nominee Contact No. & Email", groups="hr.group_hr_user")
    s_name_of_nominee = fields.Char(string='Salary Nominee Name', help="Salary A/C Nominee Name", groups="hr.group_hr_user")
    s_nominee_image = fields.Binary(string="Nominee Image", help="Select your Nominee image", groups="hr.group_hr_user")
    s_occupation_of_nominee = fields.Char(string="Nominee Occupation", help="Personal A/C Nominee Occupation", groups="hr.group_hr_user")
    s_office_address_of_nominee = fields.Char(string="Nominee office Address", help="Personal A/C Nominee Address", groups="hr.group_hr_user")
    separation_date = fields.Date('Separation Date', help="Date of the Separation", groups="hr.group_hr_user")
    signature = fields.Binary(string="Signature", help="Select your signature image", groups="hr.group_hr_user")
    start_date_of_contract = fields.Date("Contract Start Date", groups="hr.group_hr_user")
    tax_id = fields.Char(string="TIN", groups="hr.group_hr_user")
    weight = fields.Integer(string="Weight (in Kilograms)", groups="hr.group_hr_user")    
    device_user_id = fields.Char(string='Biometric Device ID', help='The ID Number of the user/employee in the device storage', groups="hr.group_hr_user")
    
    # RELATIONAL FIELDS

    ## Many2one
    home_division_id = fields.Many2one('division', string="Division", ondelete='restrict', groups="hr.group_hr_user")
    home_postcode_id = fields.Many2one('postcode', string="Postcode", ondelete='restrict', groups="hr.group_hr_user")
    home_town_id = fields.Many2one('district', string="District", ondelete='restrict', help="Home Town", groups="hr.group_hr_user")
    home_upazila_id = fields.Many2one('district.thana', string="Upazila/Thana", ondelete='restrict', groups="hr.group_hr_user")
    
    ## One2many
    education_ids = fields.One2many('hr.employee.education.info', 'employee_id', string='Education', help='Education Information', groups="hr.group_hr_user")
    em_contact_ids = fields.One2many('hr.emergency.contacts', 'employee_id', string="Emergency Contacts", groups="hr.group_hr_user")
    sibling_ids = fields.One2many('hr.employee.siblings', 'employee_id', 'Name, Age, Occupation & Contact Details of Siblings', help='Name, Age, Occupation & Contact Details of Siblings')
    reporting_body = fields.Many2one('hr.job', string="Reporting Designation", related='parent_id.job_id', groups="hr.group_hr_user")
  
    # related
    parent_dept_id = fields.Many2one('hr.department', string="Parent Department", related='department_id.parent_id', groups="hr.group_hr_user")
    
    # Non stored fields
    age = fields.Char(string='Age', readonly=True, compute='_compute_age', groups="hr.group_hr_user")
    remaining_confirmation_day = fields.Char(string='Remaining Confirmation Day', compute='_compute_remaining_confirmation_days')
    remaining_confirmation_day_forecast = fields.Char(string='Forecasting Remaining Day', compute='_compute_remaining_confirmation_days_forecast', help="Forecasting confirmation")

    @api.depends('birthday')
    def _compute_age(self):
        for record in self:
            if record.birthday:
                t_age = relativedelta(
                    fields.Date.from_string(fields.Date.today()),
                    fields.Date.from_string(record.birthday))
                record.age = "{y} years, {m} months, {d} days".format(y=t_age.years, m=t_age.months, d=t_age.days)
            else:
                record.age = 0

    @api.depends('date_of_confirmation')
    def _compute_remaining_confirmation_days(self):
        for record in self:
            if record.date_of_confirmation:
                date_remain = relativedelta(
                    fields.Date.from_string(record.date_of_confirmation),
                    fields.Date.from_string(fields.Date.today())
                )
                record.remaining_confirmation_day = "{y} years, {m} months, {d} days".format(y=date_remain.years, m=date_remain.months, d=date_remain.days)
            else:
                record.remaining_confirmation_day = 0

    @api.depends('forecasting_confirmation')
    def _compute_remaining_confirmation_days_forecast(self):
        for record in self:
            if record.forecasting_confirmation:
                date_remain = relativedelta(
                    fields.Date.from_string(record.forecasting_confirmation),
                    fields.Date.from_string(fields.Date.today())
                )
                record.remaining_confirmation_day_forecast = "{y} years, {m} months, {d} days".format(y=date_remain.years, m=date_remain.months, d=date_remain.days)
            else:
                record.remaining_confirmation_day_forecast = 0
