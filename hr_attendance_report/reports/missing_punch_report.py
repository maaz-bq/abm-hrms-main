from odoo import api, models


class MissingPunchReport(models.AbstractModel):
    _name = 'report.hr_attendance_report.report_missing_punch_doc'
    _description = 'Missing Punch Report'

    @api.model
    def _get_report_values(self, docids, data):
        return {
            'start_date': data.get('start_date'),
            'end_date': data.get('end_date'),
            'rows': data.get('result', []),
        }
