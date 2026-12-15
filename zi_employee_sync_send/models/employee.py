# -*- coding: utf-8 -*-
from odoo import models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # Work Mobile on the company ERP is filled from HRMS contact_no (Mobile Personal).
    # Standard hr.employee.mobile_phone is not sent. A blank contact_no is allowed.
