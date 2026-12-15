import datetime
import math
import time
import babel
from odoo import api, fields, models, tools, _
from odoo.exceptions import UserError


class InheritResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

# THIS METHOD HAS BEEN MOVED TO hr_employee_attendance_payroll
# class HrPayslipEmployees(models.TransientModel):
#     _inherit = 'hr.payslip.employees'

#     def compute_sheet(self):
#         active_id = self.env.context.get('active_id')

#         res = super(HrPayslipEmployees, self).compute_sheet()

#         payslip_run = self.env['hr.payslip.run'].browse(active_id)
#         for payslip in payslip_run.slip_ids:
#             payslip.type = payslip_run.type
#             payslip.onchange_employee()
#             payslip.compute_sheet()
#             if not payslip.contract_id:
#                 payslip.unlink()

#         return res


class HrPayslipRun(models.Model):
    _inherit = 'hr.payslip.run'
    _order = 'date_end desc'

    state = fields.Selection(
        selection_add=[
            ('confirm', 'Confirmed'),
            ('close',),
        ],
        ondelete={'confirm': 'set default'},
    )

    def unlink(self):
        for a in self:
            if a.state != 'draft':
                raise UserError(_('You can not delete this.'))

        return super(HrPayslipRun, self).unlink()

    def action_confirm_payslips(self):
        """Confirm every payslip, then move the batch Draft → Confirmed."""
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Payslips can only be confirmed while the batch is draft.'))
        if not self.slip_ids:
            raise UserError(_('This batch has no payslips.'))
        cancelled = self.slip_ids.filtered(lambda p: p.state == 'cancel')
        if cancelled:
            raise UserError(_(
                'Remove or restore cancelled payslips before confirming the batch.'
            ))
        not_computed = self.slip_ids.filtered(lambda p: not p.line_ids)
        if not_computed:
            names = ', '.join(
                not_computed.mapped(lambda p: p.number or p.name or str(p.id))[:10]
            )
            raise UserError(_(
                'Compute all payslips before confirming. Still missing lines: %s'
            ) % names)
        # One-by-one: loan / account overrides are not multi-record safe.
        for slip in self.slip_ids.filtered(lambda p: p.state != 'done'):
            slip.action_payslip_done()
        return self.write({'state': 'confirm'})

    def close_payslip_run(self):
        for run in self:
            if run.state != 'confirm':
                raise UserError(_(
                    'Close is only available after the batch is confirmed.'
                ))
        return self.write({'state': 'close'})

    def action_payslip_run(self):
        """Set batch to draft and reset every payslip under it to draft.

        Accounting entries are cancelled once for the whole batch. Doing that
        per payslip took about 30 seconds for a few hundred slips.
        """
        for run in self:
            slips = run.slip_ids.filtered(lambda p: p.state != 'draft')
            with_move = slips.filtered(
                lambda slip: slip.state == 'done'
                and 'move_id' in slip._fields
                and slip.move_id
            )
            if with_move:
                with_move.action_payslip_cancel()
            if slips:
                slips.action_payslip_draft()
        return super(HrPayslipRun, self).action_payslip_run()


class HrPayslip(models.Model):
    _inherit = 'hr.payslip'
    _order = 'employee_sequence, employee_id, id'

    employee_sequence = fields.Integer(
        related='employee_id.employee_sequence',
        string='Employee Sequence',
        store=True,
        index=True,
    )
    days_in_period = fields.Integer('Days in Period', compute='_compute_days', store=True)

    @api.depends('date_from', 'date_to')
    def _compute_days(self):
        for payslip in self:
            if payslip.date_from and payslip.date_to:
                start = datetime.datetime.strptime(str(payslip.date_from), "%Y-%m-%d").date()
                end = datetime.datetime.strptime(str(payslip.date_to), "%Y-%m-%d").date()
                payslip.days_in_period = (((end - start).days)) + 1

    def action_compute_payslip(self):
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []
        for payslip in self.browse(active_ids):
            payslip.action_compute_sheet()

    # @api.onchange('employee_id', 'date_from', 'date_to')
    # def onchange_employee(self):
    #     # result = super(HrPayslip, self).onchange_employee()
    #     date_from = self.date_from
    #     if date_from:
    #         ttyme = datetime.datetime.fromtimestamp(time.mktime(time.strptime(str(date_from), "%Y-%m-%d")))
    
    #         locale = self.env.context.get('lang') or 'en_US'
    #         self.write({'name': _('Salary Slip of %s for %s') % (
    #         self.employee_id.name, tools.ustr(babel.dates.format_date(date=ttyme, format='MMMM-y', locale=locale)))})
    #     return


class HrPayslipWorkedDays(models.Model):
    _inherit = 'hr.payslip.worked.days'

    days_in_period = fields.Integer('Days in Period', related='payslip_id.days_in_period')
