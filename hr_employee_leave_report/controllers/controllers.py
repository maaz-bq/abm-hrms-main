# -*- coding: utf-8 -*-
# from odoo import http


# class HrEmployeeLeaveReport(http.Controller):
#     @http.route('/hr_employee_leave_report/hr_employee_leave_report', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/hr_employee_leave_report/hr_employee_leave_report/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('hr_employee_leave_report.listing', {
#             'root': '/hr_employee_leave_report/hr_employee_leave_report',
#             'objects': http.request.env['hr_employee_leave_report.hr_employee_leave_report'].search([]),
#         })

#     @http.route('/hr_employee_leave_report/hr_employee_leave_report/objects/<model("hr_employee_leave_report.hr_employee_leave_report"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('hr_employee_leave_report.object', {
#             'object': obj
#         })
