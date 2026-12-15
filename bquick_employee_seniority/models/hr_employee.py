import calendar
from dateutil.relativedelta import relativedelta
from math import fabs
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):

    _inherit = 'hr.employee'

    initial_employment_date = fields.Date(
        string='Initial Date of Employment',
        help='Date of first employment if it was before the start of the '
             'first contract in the system.',
        groups="hr.group_hr_user",
    )
    last_employment_date = fields.Date(
        string='Last Date of Employment',
        help='Date of last employment.',
        groups="hr.group_hr_user",
    )
    length_of_service = fields.Float(
        'Months of Service',
        compute="_compute_service_duration",
        groups="hr.group_hr_user",
    )
    service_duration_years = fields.Integer(
        string="Service Duration (years)",
        groups="hr.group_hr_user",
        readonly=True,
        compute="_compute_service_duration_display",
    )
    service_duration_months = fields.Integer(
        string="Service Duration (months)",
        groups="hr.group_hr_user",
        readonly=True,
        compute="_compute_service_duration_display",
    )
    service_duration_days = fields.Integer(
        string="Service Duration (days)",
        groups="hr.group_hr_user",
        readonly=True,
        compute="_compute_service_duration_display",
    )

    @api.depends("initial_employment_date", "last_employment_date")
    def _compute_service_duration(self):
        for record in self:
            service_until = record.last_employment_date or fields.Date.today()
            if record.initial_employment_date and service_until > record.initial_employment_date:
                service_since = record.initial_employment_date
                service_duration = fabs(
                    (service_until - service_since) / timedelta(days=1)
                )
                record.length_of_service = int(service_duration)
            else:
                record.length_of_service = 0

    @api.depends("initial_employment_date", "last_employment_date")
    def _compute_service_duration_display(self):
        for record in self:
            service_until = record.last_employment_date or fields.Date.today()
            if record.initial_employment_date and service_until > record.initial_employment_date:
                service_duration = relativedelta(
                    service_until, record.initial_employment_date
                )
                record.service_duration_years = service_duration.years
                record.service_duration_months = service_duration.months
                record.service_duration_days = service_duration.days
            else:
                record.service_duration_years = 0
                record.service_duration_months = 0
                record.service_duration_days = 0

    def _first_contract(self):
        hr_contract = self.env['hr.contract'].sudo()
        return hr_contract.search([('employee_id', '=', self.id)],
                                  order='date_start asc', limit=1)

    @staticmethod
    def check_next_days(date_to, date_from):
        if date_from.day != 1:
            return 0
        days_in_month = calendar.monthrange(date_to.year, date_to.month)[1]
        return 1 if date_to.day == days_in_month or \
                    date_from.day == date_to.day + 1 else 0

    @api.depends('contract_ids', 'initial_employment_date')
    def _compute_months_service(self):
        date_now = fields.Date.today()
        hr_contract = self.env['hr.contract'].sudo()
        for employee in self:
            nb_month = 0

            if employee.initial_employment_date:
                first_contract = employee._first_contract()
                if first_contract:
                    to_dt = fields.Date.from_string(first_contract.date_start)
                else:
                    to_dt = fields.Date.from_string(date_now)

                from_dt = fields.Date.from_string(
                    employee.initial_employment_date)

                nb_month += relativedelta(to_dt, from_dt).years * 12 + \
                    relativedelta(to_dt, from_dt).months + \
                    self.check_next_days(to_dt, from_dt)

            contracts = hr_contract.search([('employee_id', '=', employee.id)],
                                           order='date_start asc')
            for contract in contracts:
                from_dt = fields.Date.from_string(contract.date_start)
                if contract.date_end and contract.date_end < date_now:
                    to_dt = fields.Date.from_string(contract.date_end)
                else:
                    to_dt = fields.Date.from_string(date_now)
                nb_month += relativedelta(to_dt, from_dt).years * 12 + \
                    relativedelta(to_dt, from_dt).months + \
                    self.check_next_days(to_dt, from_dt)

            employee.length_of_service = nb_month

    @api.constrains('initial_employment_date', 'contract_ids')
    def _check_initial_employment_date(self):
        if self.initial_employment_date and self.contract_ids:
            initial_dt = fields.Date.from_string(self.initial_employment_date)
            first_contract_dt = fields.Date.from_string(
                self._first_contract().date_start)
            if initial_dt > first_contract_dt:
                raise ValidationError(_(
                    "The initial employment date "
                    "cannot be after the first "
                    "contract in the system!"))
