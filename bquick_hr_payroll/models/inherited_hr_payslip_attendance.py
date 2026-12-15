from odoo import api, fields, models, tools, _


class InheritedHrAttendancePayslip(models.Model):
    """
    Inherit HR Payslip models and add onchange functionality on
    employee_id
    """

    _inherit = "hr.payslip"

    def _update_work_days_lines(self):
        if self.employee_id:
            # NOTE: should we delete previous entries
            self._del_work_line_entries(
                ['SAL100', 'WORK100', 'LEAVE100', 'WEEKEND100', 'HOLIDAY100', 'OT100', 'LATEDAYS', 'LDD100', 'ABS100', 'LEAVE90', 'NIS100'])

            # The batch period is the one payroll selected. A date-only
            # search returns the first holiday month of any company, so a
            # WBL batch was reading the GDL attendance summary.
            periods = self.period_id.filtered(
                lambda period: period.date_start
                and period.date_end
                and period.date_start <= self.date_from
                and period.date_end >= self.date_to
                and period.type_id.holiday_month
            )[:1]
            if not periods:
                domain = [
                    ('date_start', '<=', self.date_from),
                    ('date_end', '>=', self.date_to),
                    ('type_id.holiday_month', '=', True),
                ]
                if self.company_id:
                    domain.append(('company_id', '=', self.company_id.id))
                periods = self.env['date.range'].search(domain, limit=1)

            if not periods.id:
                return

            summary_domain = [
                ('period', '=', periods.id),
                ('state', '=', 'approved'),
            ]
            if self.company_id:
                summary_domain.append(('company_id', '=', self.company_id.id))
            summary_data = self.env['hr.attendance.summary'].search(
                summary_domain, order='id desc', limit=1,
            )
            # WBL/AEL summaries are stored on the GDL operating unit. With
            # only that company selected, the operating-unit rule hides the
            # summary even though it is this company's approved sheet.
            if not summary_data:
                summary_data = self.env['hr.attendance.summary'].sudo().search(
                    summary_domain, order='id desc', limit=1,
                )

            if not summary_data.id:
                return

            summary_line_data = self.env['hr.attendance.summary.line'].sudo().search([('att_summary_id', '=', summary_data.id),
                                                                                ('employee_id', '=',
                                                                                self.employee_id.id)], limit=1)

            if not summary_line_data.id:
                return

            work_entry_types = self.env['hr.work.entry.type'].search([])

            worked_days_lines = self.worked_days_line_ids

            if summary_line_data.salary_days > 0:
                code = 'SAL100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.salary_days,
                                                                                        0,
                                                                                        'Salary Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            if summary_line_data.present_days > 0:
                code = 'WORK100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.present_days,
                                                                                        summary_line_data.working_hours,
                                                                                        'Present Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            if summary_line_data.leave_days:
                code = 'LEAVE100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.leave_days, 0,
                                                                                        'Leave Days',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            # Weekend Days
            if summary_line_data.weekend_days_count and summary_line_data.weekend_days_count > 0:
                code = 'WEEKEND100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.weekend_days_count, 0,
                                                                                        'Weekend Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            # Holidays Days
            if summary_line_data.holidays_days and summary_line_data.holidays_days > 0:
                code = 'HOLIDAY100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.holidays_days, 0,
                                                                                        'Holiday Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            if summary_line_data.cal_ot_hrs:
                code = 'OT100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        0, summary_line_data.cal_ot_hrs,
                                                                                        'OT Hours',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            # Late Days
            if summary_line_data.late_days and len(summary_line_data.late_days) >= 0:
                code = 'LATEDAYS'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        len(
                                                                                            summary_line_data.late_days) or 0,
                                                                                        summary_line_data.late_hours_count/60,
                                                                                        'Late Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            # Late Deduction Days
            if summary_line_data.is_late_penalty_applicable:
                code = 'LDD100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.deduction_days,
                                                                                        summary_line_data.late_hours_count/60,
                                                                                        'Late Deduction Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            # ABS Deduction Days
            if summary_line_data.absent_deduction_days >= 0:
                code = 'ABS100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.absent_deduction_days,
                                                                                        0,
                                                                                        'ABS Deduction Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            # UNPAID Holidays
            if summary_line_data.unpaid_holidays >= 0:
                code = 'LEAVE90'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.unpaid_holidays,
                                                                                        0,
                                                                                        'Unpaid Holiday(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            # Not in Service Days
            if summary_line_data.nis_days > 0:
                code = 'NIS100'
                worked_days_lines += worked_days_lines.new(self.prepare_work_day_line(code, self.contract_id.id,
                                                                                        summary_line_data.nis_days,
                                                                                        0,
                                                                                        'Not-in-Service Day(s)',
                                                                                        work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code).id if work_entry_types.filtered(
                                                                                            lambda
                                                                                            t: t.code == code) else False
                                                                                        ))

            self.worked_days_line_ids = worked_days_lines


    def action_compute_sheet(self):
        for rec in self:
            rec._update_work_days_lines()
        
        super(InheritedHrAttendancePayslip, self).action_compute_sheet()

    @api.model
    def get_worked_day_lines(self, contract_ids, date_from, date_to):
        return []

    def prepare_work_day_line(self, code, contract_id, number_of_days, number_of_hours, name, work_entry_type_id):
        vals = {
            'code': code,
            'contract_id': contract_id,
            'number_of_days': number_of_days,
            'number_of_hours': number_of_hours,
            'name': name,
            'work_entry_type_id': work_entry_type_id
        }
        return vals

    def _del_work_line_entries(self, codes):
        work_day_line = self.worked_days_line_ids.filtered(lambda work_day_line: work_day_line.code in codes)
        work_day_line.unlink()

    @api.onchange('employee_id', 'date_from', 'date_to')
    def onchange_employee(self):
        self._update_work_days_lines()



class HrPayslipWorkedDays(models.Model):
    _inherit = 'hr.payslip.worked.days'

    work_entry_type_id = fields.Many2one('hr.work.entry.type', string='Type', required=False, help="The code that can be used in the salary rules")
class HrPayslipEmployees(models.TransientModel):
    _inherit = 'hr.payslip.employees'

    def compute_sheet(self):
        active_id = self.env.context.get('active_id')

        res = super(HrPayslipEmployees, self).compute_sheet()

        payslip_run = self.env['hr.payslip.run'].browse(active_id)
        for payslip in payslip_run.slip_ids:
            # payslip.type = payslip_run.type
            # payslip.worked_days_line_ids.work_entry_type_id = False
            payslip.onchange_employee()
            payslip.compute_sheet()
            if not payslip.contract_id:
                payslip.unlink()

        return res
