

from odoo import models, api
from odoo.exceptions import UserError

class EmployeeLeaveReport(models.AbstractModel):
    _name = 'report.hr_employee_leave_report.employee_leave_report_template'
    _description = 'Employee Leave Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        if not data:
            return UserError(_('No data found'))
        
        docs = []
        for employee_id in data['employee_ids']:   
            employee_name = ''
            employee_name_dict = self.env['hr.employee'].search_read([('id','=',employee_id)],['name'])
            if employee_name_dict:
                employee_name = employee_name_dict[0]['name']

            leave_summary = {
                'total_allocation': 0,
                'total_leave_taken': 0,
                'total_remaining': 0,
                'employee_name': employee_name,
                'date_range_start': data['date_range_start'],
                'date_range_end': data['date_range_end'],
                'department_name': data['department_name']
                
            }

            allocations = self.env['hr.leave.allocation'].search([
                ('employee_id', '=', employee_id),
                ('state', '=', 'validate'),
                ('date_from', '>=', data['date_range_start']),
                ('date_to', '<=', data['date_range_end'])
            ])

            leave_by_type = {}
            
            for allocation in allocations:
                remaining = allocation.number_of_days - allocation.leaves_taken
                
                if leave_by_type.get(allocation.holiday_status_id.id):
                    leave_summary['total_allocation'] += allocation.number_of_days
                    leave_summary['total_leave_taken'] += allocation.leaves_taken
                    leave_summary['total_remaining'] += remaining
                    
                    leave_by_type[allocation.holiday_status_id.id]['total_allocation'] += allocation.number_of_days
                    leave_by_type[allocation.holiday_status_id.id]['leaves_taken'] += allocation.leaves_taken
                    leave_by_type[allocation.holiday_status_id.id]['remaining'] += remaining

                else:
                    leave_summary['total_allocation'] += allocation.number_of_days
                    leave_summary['total_leave_taken'] += allocation.leaves_taken
                    leave_summary['total_remaining'] += remaining
                    
                    leave_by_type[allocation.holiday_status_id.id] = {
                        'holiday_status_id': allocation.holiday_status_id.name,
                        'total_allocation': allocation.number_of_days,
                        'leaves_taken': allocation.leaves_taken,
                        'remaining': remaining
                    }
            
            leave_details = []

            if data['is_include_details']:
                leave_ids = self.env['hr.leave'].search([
                    ('employee_id', '=', employee_id),
                    ('state', '=', 'validate'),
                    ('date_from', '>=', data['date_range_start']),
                    ('date_to', '<=', data['date_range_end'])
                ], order='date_from asc, holiday_status_id')

                for leave_id in leave_ids:
                    holiday_status_id = leave_id.holiday_status_id
                    existing_detail = next((detail for detail in leave_details if detail['holiday_status_name'] == holiday_status_id.name), None)
                    
                    duration = f"{leave_id.date_from} to {leave_id.date_to}"

                    if holiday_status_id.request_unit == "day":
                        duration = f"{leave_id.date_from.date()} to {leave_id.date_to.date()}"

                    if not existing_detail:
                        leave_details.append({
                            'holiday_status_name': holiday_status_id.name,
                            'total_days': leave_id.number_of_days,
                            'leave_ids': [{
                                'name': leave_id.name,
                                'duration': duration,
                                'count': leave_id.number_of_days
                            }]
                        })
                    else:
                        existing_detail['total_days'] += leave_id.number_of_days
                        existing_detail['leave_ids'].append({
                            'name': leave_id.name,
                            'duration': duration,
                            'count': leave_id.number_of_days
                        })
                        
            docs.append({
                'leave_summary': leave_summary,
                'leave_by_type': leave_by_type,
                'leave_details': leave_details
            })

        return {
            'docs': docs
        }
        