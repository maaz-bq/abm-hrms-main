from odoo import api, fields, models
from datetime import timedelta
import math, copy
from odoo.exceptions import ValidationError

class HrAttendanceSummaryReport(models.AbstractModel):
    _name = 'report.hr_attendance_and_ot_summary_reports.hr_attendance_daily'
    _description = 'Attendance Details Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        attendance_summary_pool = self.env['hr.attendance.summary']
        docs = attendance_summary_pool.browse(docids[0])

        start_date = docs.period.date_start
        end_date = docs.period.date_end
        delta = (end_date - start_date).days + 1

        if delta > 31:
            raise ValidationError('Unable to process due to date range being more than 31 days.')

        # Create list of dates
        date_list = [start_date + timedelta(days=i) for i in range(delta)]
        day_list = [d.day for d in date_list]
        full_date_keys = [d.strftime('%Y%m%d') for d in date_list]

        # Create list of weekday names
        week_days = []
        for rec in date_list:
            week_days.append(rec.strftime('%a'))  # 'Mon', 'Tue', etc.

        # Department-wise summary
        dept = self.env['hr.department'].search([])
        dpt_att_summary_list = []
        sn = 1

        for d in dept:
            dpt_att_summary = {}
            dpt_att_summary['name'] = d.name
            dpt_att_summary['seq'] = d.sequence
            dpt_att_summary['val'] = []
            for att_sum in docs.att_summary_lines:
                if d.id == att_sum.employee_id.department_id.id:
                    att_summary = {}
                    att_summary['emp_name'] = att_sum.employee_id.name
                    att_summary['work_location'] = att_sum.employee_id.work_location_id.name
                    att_summary['designation'] = att_sum.employee_id.job_id.name
                    att_summary['emp_seq'] = att_sum.employee_id.employee_sequence
                    att_summary['emp_identification_id'] = att_sum.employee_id.identification_id

                    att_summary['working_days'] = delta
                    att_summary['present_days'] = att_sum.present_days
                    att_summary['leave_days'] = att_sum.leave_days
                    att_summary['unpaid_holidays'] = att_sum.unpaid_holidays
                    att_summary['absent_days_count'] = att_sum.absent_days_count
                    att_summary['late_days_count'] = att_sum.late_days_count

                    day_status_map = {d: '-' for d in full_date_keys}
                    # Base statuses
                    for rec in att_sum.present_day_list:
                        day_status_map[rec.date.strftime('%Y%m%d')] = 'P'
                    for rec in att_sum.absent_days:
                        day_status_map[rec.date.strftime('%Y%m%d')] = 'A'
                    for rec in att_sum.late_days:
                        day_status_map[rec.date.strftime('%Y%m%d')] = 'L'
                    for rec in att_sum.weekend_days:
                        day_status_map[rec.date.strftime('%Y%m%d')] = 'W'
                    for rec in att_sum.ot_request_days:
                        day_status_map[rec.date.strftime('%Y%m%d')] = 'OT'
                    for rec in att_sum.long_tour_days:
                        day_status_map[rec.date.strftime('%Y%m%d')] = 'LT'

                    # Overlay leave abbreviations (e.g., Casual Leave -> CL)
                    if hasattr(att_sum, 'leave_day_list') and att_sum.leave_day_list:
                        for lv in att_sum.leave_day_list:
                            if not (lv.leave_type_id and lv.leave_type_id.name):
                                continue
                            # Use the requested leave dates. date_from/date_to hold
                            # UTC datetimes, whose calendar dates can fall a day short
                            # of the leave the employee actually took, and it is the
                            # request range that number_of_days is counted from.
                            lv_from = lv.leave_id.request_date_from or (lv.date_from and lv.date_from.date())
                            lv_to = lv.leave_id.request_date_to or (lv.date_to and lv.date_to.date())
                            if not (lv_from and lv_to):
                                continue
                            # Compute overlap with report period
                            leave_start = max(lv_from, start_date)
                            leave_end = min(lv_to, end_date)
                            if leave_start > leave_end:
                                continue
                            # Abbreviation from leave type name initials
                            initials = ''.join([w[0] for w in lv.leave_type_id.name.split() if w]).upper()
                            # Mark each day covered by the leave within the period
                            curr = leave_start
                            while curr <= leave_end:
                                key = curr.strftime('%Y%m%d')
                                day_status_map[key] = initials or 'L'
                                curr += timedelta(days=1)
                    
                    att_summary['day_status_map_full'] = day_status_map
                    att_summary['full_date_keys'] = full_date_keys 
                    dpt_att_summary['val'].append(att_summary)

            # Sort employees in department
            emp_sort_list = dpt_att_summary['val']
            emp_sort_list = sorted(emp_sort_list, key=lambda k: k['emp_seq'])
            for ps in emp_sort_list:
                ps['sn'] = sn
                sn += 1
            dpt_att_summary['val'] = emp_sort_list
            dpt_att_summary_list.append(dpt_att_summary)

        

        return {
            'doc_ids': self.ids,
            'doc_model': 'hr.attendance.summary',
            'docs': dpt_att_summary_list,
            'doc_name': docs.name,
            'period_from': docs.period.date_start,
            'period_to': docs.period.date_end,
            'docs_len': 14,
            'state': docs.state,
            'day_list': day_list,      # for table headers
            'week_days': week_days,    # for weekdays
            'res_company': self.env.company,
        }

    def convertFloatToTime(self, float_value):
        return "%02d:%02d" % (float_value, math.modf(float_value)[0]*60)