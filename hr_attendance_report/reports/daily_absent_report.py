from odoo import api, models


class DailyAbsentReport(models.AbstractModel):
    _name = 'report.hr_attendance_report.report_daily_absent_doc'
    _description = 'Daily Absent Report'

    @api.model
    def _get_report_values(self, docids, data):
        return {
            'start_date': data.get('start_date'),
            'end_date': data.get('end_date'),
            'date_sections': data.get('result', []),
        }
