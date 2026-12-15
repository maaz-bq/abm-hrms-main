from odoo import api, models


class WeekendPunchReport(models.AbstractModel):
    _name = 'report.hr_attendance_report.report_weekend_punch_doc'
    _description = 'Weekend Punch Report'

    @api.model
    def _get_report_values(self, docids, data):
        return {
            'company_name': data.get('company_name'),
            'start_date': data.get('start_date'),
            'end_date': data.get('end_date'),
            'report_type': data.get('report_type'),
            'date_download': data.get('date_download'),
            'rows': data.get('result', []),
        }
