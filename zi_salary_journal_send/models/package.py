# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_is_zero, float_round

from .layouts import (
    LAYOUT_ACCRUAL,
    LAYOUT_LABELS,
    LAYOUT_MODE,
    LINE_MODE_ACCRUAL_CONSOLIDATED,
)

COMPANY_LINE_EMPLOYEE_SEQUENCE = 999999999


class ZiSalaryJournalPackage(models.Model):
    _name = 'zi.salary.journal.package'
    _description = 'Salary journal package'
    _order = 'id desc'
    _rec_name = 'display_name'

    layout = fields.Selection(
        [
            ('accrual', 'Accrual'),
            ('tds', 'TDS'),
            ('pf_employee', 'PF employee'),
            ('pf_company', 'PF company'),
            ('loan', 'Loan'),
            ('advance', 'Advance salary'),
            ('bnet', 'Bank net'),
            ('cnet', 'Cash net'),
        ],
        default='accrual',
        required=True,
        index=True,
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('approved', 'Approved'),
            ('partial_sent', 'Partial Sent'),
            ('sent', 'Sent'),
        ],
        default='draft',
        required=True,
        index=True,
        copy=False,
    )
    company_id = fields.Many2one(
        'res.company', required=True, index=True,
    )
    payslip_run_id = fields.Many2one(
        'hr.payslip.run', string='Payslip batch',
        index=True, ondelete='restrict',
    )
    payslip_id = fields.Many2one(
        'hr.payslip', string='Payslip',
        index=True, ondelete='restrict',
    )
    period_start = fields.Date(required=True)
    period_end = fields.Date(required=True)
    batch_label = fields.Char()
    entry_ids = fields.One2many(
        'zi.salary.journal.entry', 'package_id', string='Entries',
    )
    entry_count = fields.Integer(compute='_compute_totals')
    failed_count = fields.Integer(compute='_compute_totals')
    amount_total = fields.Float(
        string='Total', compute='_compute_totals', digits=(16, 2),
    )
    display_name = fields.Char(compute='_compute_display_name', store=True)

    submitted_uid = fields.Many2one('res.users', string='Submitted by', copy=False)
    submitted_date = fields.Datetime(string='Submitted at', copy=False)
    approved_uid = fields.Many2one('res.users', string='Approved by', copy=False)
    approved_date = fields.Datetime(string='Approved at', copy=False)
    sent_uid = fields.Many2one('res.users', string='Sent by', copy=False)
    sent_date = fields.Datetime(string='Sent at', copy=False)

    source_key = fields.Char(
        compute='_compute_source_key', store=True, index=True,
        help='Stable unique key: run:<id> or slip:<id>.',
    )

    _sql_constraints = [
        (
            'uniq_source_layout',
            'unique(source_key, layout)',
            'An salary journal package already exists for this batch/payslip and layout.',
        ),
    ]

    @api.depends('payslip_run_id', 'payslip_id')
    def _compute_source_key(self):
        for pkg in self:
            if pkg.payslip_run_id:
                pkg.source_key = 'run:%s' % pkg.payslip_run_id.id
            elif pkg.payslip_id:
                pkg.source_key = 'slip:%s' % pkg.payslip_id.id
            else:
                pkg.source_key = False

    @api.depends('entry_ids', 'entry_ids.amount_total', 'entry_ids.send_outcome')
    def _compute_totals(self):
        for pkg in self:
            pkg.entry_count = len(pkg.entry_ids)
            pkg.failed_count = len(pkg.entry_ids.filtered(
                lambda entry: entry.send_outcome == 'failed'
            ))
            pkg.amount_total = float_round(
                sum(pkg.entry_ids.mapped('amount_total')),
                precision_digits=2,
            )

    @api.depends('batch_label', 'layout', 'period_start', 'period_end', 'state')
    def _compute_display_name(self):
        for pkg in self:
            label = pkg.batch_label or (
                pkg.payslip_run_id.name if pkg.payslip_run_id
                else (pkg.payslip_id.number or pkg.payslip_id.name or '')
            )
            pkg.display_name = '%s — %s (%s)' % (
                LAYOUT_LABELS.get(pkg.layout, (pkg.layout or '').title()),
                label or 'Package',
                pkg.state or 'draft',
            )

    def _assert_not_sent(self):
        for pkg in self:
            if pkg.state in ('sent', 'partial_sent'):
                raise UserError(_(
                    'Package "%s" already has journal entries on the company ERP. '
                    'No further rebuild or reset is allowed.'
                ) % pkg.display_name)

    def unlink(self):
        for pkg in self:
            if pkg.state != 'draft':
                raise UserError(_(
                    'Only draft packages can be deleted. '
                    'Reset to draft first, or leave Sent packages as-is.'
                ))
        return super().unlink()

    def action_reset_to_draft(self):
        if not self.env.user.has_group(
                'hr_payroll_community.group_hr_payroll_community_manager'):
            raise UserError(_('Only Payroll Managers can reset packages to draft.'))
        for pkg in self:
            pkg._assert_not_sent()
            if pkg.state not in ('submitted', 'approved'):
                raise UserError(_(
                    'Only submitted or approved packages can be reset to draft.'
                ))
            pkg.write({
                'state': 'draft',
                'submitted_uid': False,
                'submitted_date': False,
                'approved_uid': False,
                'approved_date': False,
            })
        return True

    def _source_kwargs(self):
        self.ensure_one()
        if self.payslip_run_id:
            return {'payslip_run': self.payslip_run_id}
        raise UserError(_(
            'Package has no payslip batch. Salary journal packages are '
            'batch-only.'
        ))

    def _prepare_packages(self, domain_extra, by_layout, layouts, company,
                          start, end, label, create_vals):
        """Shared create/rebuild for batch or lone payslip prepare."""
        packages = self.browse()
        existing_all = self.search(domain_extra)
        to_unlink = existing_all.filtered(
            lambda p: p.state == 'draft' and (
                p.layout not in layouts or not by_layout.get(p.layout)
            )
        )
        to_unlink.unlink()
        for layout in layouts:
            slices = by_layout.get(layout) or []
            if not slices:
                continue
            existing = self.search(
                domain_extra + [('layout', '=', layout)], limit=1,
            )
            if existing:
                if existing.state in ('sent', 'partial_sent', 'submitted'):
                    packages |= existing
                    continue
                existing.write({
                    'period_start': start,
                    'period_end': end,
                    'batch_label': label,
                    'company_id': company.id,
                })
                existing._rebuild_from_slices(slices)
                if existing.state == 'approved':
                    existing.write({
                        'state': 'draft',
                        'submitted_uid': False,
                        'submitted_date': False,
                        'approved_uid': False,
                        'approved_date': False,
                    })
                packages |= existing
                continue
            vals = dict(create_vals, layout=layout, state='draft',
                        company_id=company.id, period_start=start,
                        period_end=end, batch_label=label)
            pkg = self.create(vals)
            pkg._rebuild_from_slices(slices)
            packages |= pkg
        return packages

    @api.model
    def prepare_for_run(self, payslip_run):
        """Create/rebuild draft packages for every active layout with amounts."""
        payslip_run.ensure_one()
        Send = self.env['zi.salary.journal.send']
        payslips = Send.get_sendable_payslips(payslip_run=payslip_run)
        company = payslips.mapped('company_id')
        start, end, label, _run_id, _lone = Send._period_meta(
            payslips, payslip_run=payslip_run,
        )
        layouts = self.env['zi.salary.journal.layout.config'].active_layouts(
            company,
        )
        by_layout = Send.build_all_layout_slices(payslip_run=payslip_run)
        packages = self._prepare_packages(
            [('payslip_run_id', '=', payslip_run.id)],
            by_layout, layouts, company, start, end, label,
            {'payslip_run_id': payslip_run.id},
        )
        if not packages:
            raise UserError(_(
                'No salary journal amounts found for this batch '
                '(active layouts with PAY / configured rule amounts).'
            ))
        return packages

    @api.model
    def prepare_for_payslip(self, payslip):
        raise UserError(_(
            'Prepare journal packages from the payslip batch only, '
            'not from an individual payslip.'
        ))

    def action_rebuild(self):
        self.ensure_one()
        if not self.env.user.has_group(
                'hr_payroll_community.group_hr_payroll_community_manager'):
            raise UserError(_('Only Payroll Managers can rebuild packages.'))
        self._assert_not_sent()
        if self.state == 'submitted':
            raise UserError(_('Reset to draft before rebuilding.'))
        Send = self.env['zi.salary.journal.send']
        slices = Send.build_layout_slices(self.layout, **self._source_kwargs())
        if not slices:
            raise UserError(_(
                'No amounts left for layout "%s". Delete this draft package '
                'or fix payslip lines.'
            ) % LAYOUT_LABELS.get(self.layout, self.layout))
        self._rebuild_from_slices(slices)
        self.write({
            'state': 'draft',
            'submitted_uid': False,
            'submitted_date': False,
            'approved_uid': False,
            'approved_date': False,
        })
        return True

    def _rebuild_entries(self):
        """Rebuild from current payslips for this package's layout."""
        Send = self.env['zi.salary.journal.send']
        slices = Send.build_layout_slices(self.layout, **self._source_kwargs())
        self._rebuild_from_slices(slices)

    def _rebuild_from_slices(self, slices):
        self.ensure_one()
        self._assert_not_sent()
        self.entry_ids.unlink()
        Entry = self.env['zi.salary.journal.entry']
        for slice_dict in slices:
            entry = Entry.create({
                'package_id': self.id,
                'rule_code': slice_dict['rule_code'],
                'structure_id': slice_dict.get('structure_id') or False,
                'location_code': slice_dict.get('location_code') or '',
                'idempotency_key': slice_dict['idempotency_key'],
                'narration': slice_dict.get('narration') or '',
                'journal_code': slice_dict.get('journal_code') or 'JRV',
                'date': slice_dict['date'],
                'debit_account_code': slice_dict['debit_account_code'],
                'credit_account_code': slice_dict.get('credit_account_code') or '',
                'set_expense_location': bool(slice_dict.get('set_expense_location')),
                'expense_location_code': (
                    slice_dict.get('expense_location_code')
                    or (
                        (slice_dict.get('location_code') or '')
                        if slice_dict.get('set_expense_location') else ''
                    )
                ),
                'peer': slice_dict['peer'],
                'amount_total': float_round(
                    slice_dict['total'] + (
                        slice_dict.get('stamp_total') or 0.0
                        if (slice_dict.get('line_mode') or LAYOUT_MODE.get(
                            self.layout, 'accrual',
                        )) == 'cnet' else 0.0
                    ),
                    precision_digits=2,
                ),
                'line_mode': slice_dict.get('line_mode') or LAYOUT_MODE.get(
                    self.layout, 'accrual',
                ),
                'stamp_total': slice_dict.get('stamp_total') or 0.0,
                'cash_account_code': slice_dict.get('cash_account_code') or '',
                'stamp_account_code': slice_dict.get('stamp_account_code') or '',
                'is_reverse': bool(slice_dict.get('is_reverse')),
            })
            entry._create_lines_from_slice(slice_dict)
        Send = self.env['zi.salary.journal.send']
        payslips = Send.get_sendable_payslips(**self._source_kwargs())
        start, end, label, _r, _l = Send._period_meta(
            payslips,
            payslip_run=self.payslip_run_id or None,
        )
        self.write({
            'period_start': start,
            'period_end': end,
            'batch_label': label,
            'company_id': payslips.mapped('company_id').id,
        })

    def action_submit(self):
        if not self.env.user.has_group(
                'hr_payroll_community.group_hr_payroll_community_manager'):
            raise UserError(_('Only Payroll Managers can submit packages.'))
        for pkg in self:
            pkg._assert_not_sent()
            if pkg.state != 'draft':
                raise UserError(_('Only draft packages can be submitted.'))
            if not pkg.entry_ids:
                raise UserError(_(
                    'Package has no entries. Rebuild from the batch first.'
                ))
            pkg.write({
                'state': 'submitted',
                'submitted_uid': self.env.user.id,
                'submitted_date': fields.Datetime.now(),
                'approved_uid': False,
                'approved_date': False,
            })
        return True

    def action_approve(self):
        if not self.env.user.has_group(
                'zi_salary_journal_send.group_zi_salary_journal_finance'):
            raise UserError(_(
                'Only Salary Journal Finance users can approve packages.'
            ))
        for pkg in self:
            pkg._assert_not_sent()
            if pkg.state != 'submitted':
                raise UserError(_('Only submitted packages can be approved.'))
            pkg.write({
                'state': 'approved',
                'approved_uid': self.env.user.id,
                'approved_date': fields.Datetime.now(),
            })
        return True

    def action_send(self):
        """Enqueue S2S jobs from the frozen approved package (Payroll)."""
        self.ensure_one()
        if not self.env.user.has_group(
                'hr_payroll_community.group_hr_payroll_community_manager'):
            raise UserError(_(
                'Only Payroll Managers can Send to Company ERP.'
            ))
        if self.state != 'approved':
            raise UserError(_(
                'Finance must approve the package before Send to Company ERP.'
            ))
        if not self.entry_ids:
            raise UserError(_('Package has no entries to send.'))
        # Retry only entries not yet successful on ERP
        entries = self._entries_to_send()
        if not entries:
            raise UserError(_(
                'No slices left to send. All entries already succeeded on ERP, '
                'or none are pending.'
            ))
        jobs = self.env['zi.salary.journal.send'].enqueue_package_entries(
            self, entries,
        )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Salary journal'),
                'message': _('Queued %s slice job(s) on root.payroll.') % len(jobs),
                'type': 'success',
                'sticky': False,
            },
        }

    def action_send_failed(self):
        """Send only failed slices again. Created journal entries stay as they are."""
        self.ensure_one()
        if not self.env.user.has_group(
                'hr_payroll_community.group_hr_payroll_community_manager'):
            raise UserError(_(
                'Only Payroll Managers can send failed journal entries again.'
            ))
        if self.state != 'partial_sent':
            raise UserError(_(
                'Use Send to Company ERP while the package is approved. '
                'Send failed again is for Partial Sent, when some journal entries are still missing.'
            ))
        entries = self.entry_ids.filtered(lambda entry: entry.send_outcome == 'failed')
        if not entries and all(
            entry.send_outcome in ('created', 'already_exists')
            for entry in self.entry_ids
        ):
            self.mark_sent_if_success()
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Salary journal'),
                    'message': _('All journal entries are on the company ERP. The package is now Sent.'),
                    'type': 'success',
                    'sticky': False,
                },
            }
        if not entries:
            raise UserError(_('This package has no failed journal entries.'))
        jobs = self.env['zi.salary.journal.send'].enqueue_package_entries(
            self, entries,
        )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Salary journal'),
                'message': _('Queued %s failed slice job(s). Successful journal entries are not sent again.') % len(jobs),
                'type': 'success',
                'sticky': False,
            },
        }

    def _entries_to_send(self):
        """Entries not yet successfully created on ERP (retry failed/pending)."""
        self.ensure_one()
        return self.entry_ids.filtered(
            lambda e: e.send_outcome in (False, '', 'failed', 'pending')
        )

    def mark_sent_if_success(self):
        """Sent only when every entry succeeded. Otherwise Partial Sent."""
        success = ('created', 'already_exists')
        for pkg in self:
            if pkg.state == 'sent':
                continue
            entries = pkg.entry_ids
            if not entries:
                continue
            ok = entries.filtered(lambda entry: entry.send_outcome in success)
            if not ok:
                continue
            state = 'sent' if len(ok) == len(entries) else 'partial_sent'
            if state == pkg.state:
                continue
            vals = {
                'state': state,
                'sent_date': fields.Datetime.now(),
            }
            if not pkg.sent_uid:
                vals['sent_uid'] = self.env.user.id
            pkg.write(vals)

    def action_open_form(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Salary journal package'),
            'res_model': 'zi.salary.journal.package',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }


class ZiSalaryJournalEntry(models.Model):
    _name = 'zi.salary.journal.entry'
    _description = 'Salary journal package entry'
    _order = 'structure_id, location_code, id'

    package_id = fields.Many2one(
        'zi.salary.journal.package', required=True, ondelete='cascade', index=True,
    )
    company_id = fields.Many2one(
        related='package_id.company_id', store=True, index=True,
    )
    rule_code = fields.Char(required=True)
    structure_id = fields.Many2one('hr.payroll.structure', string='Structure')
    location_code = fields.Char(default='')
    idempotency_key = fields.Char(required=True, index=True)
    narration = fields.Char()
    journal_code = fields.Char(default='JRV')
    date = fields.Date(required=True)
    debit_account_code = fields.Char(required=True)
    credit_account_code = fields.Char(default='')
    set_expense_location = fields.Boolean()
    expense_location_code = fields.Char(default='')
    peer = fields.Char(required=True)
    amount_total = fields.Float(digits=(16, 2))
    line_mode = fields.Char(default='accrual')
    stamp_total = fields.Float(digits=(16, 2), default=0.0)
    cash_account_code = fields.Char(default='')
    stamp_account_code = fields.Char(default='')
    is_reverse = fields.Boolean(
        string='Reverse voucher',
        default=False,
        help='Debit and credit amounts are swapped vs the matching forward voucher.',
    )
    line_ids = fields.One2many(
        'zi.salary.journal.entry.line', 'entry_id', string='Lines',
    )
    send_outcome = fields.Selection(
        [
            ('pending', 'Pending'),
            ('created', 'Created'),
            ('already_exists', 'Already exists'),
            ('failed', 'Failed'),
        ],
        copy=False,
        index=True,
    )
    erp_move_name = fields.Char(string='ERP JE name', copy=False)
    send_message = fields.Char(string='Send message', copy=False)

    def _create_lines_from_slice(self, slice_dict):
        """Build JE lines matching the WBL layout for this entry."""
        self.ensure_one()
        Line = self.env['zi.salary.journal.entry.line']
        mode = slice_dict.get('line_mode') or self.line_mode or 'accrual'
        company_name = self.package_id.company_id.name or ''
        narration = slice_dict.get('narration') or self.narration or ''
        line_vals = []
        seq = 10

        def add(**kwargs):
            nonlocal seq
            if 'employee_sequence' not in kwargs:
                kwargs['employee_sequence'] = (
                    COMPANY_LINE_EMPLOYEE_SEQUENCE
                    if not (kwargs.get('id_card_no') or '').strip()
                    else 0
                )
            vals = {'entry_id': self.id, 'sequence': seq}
            vals.update(kwargs)
            line_vals.append(vals)
            seq += 1

        reverse = bool(slice_dict.get('is_reverse') or self.is_reverse)
        if mode == 'employee_both':
            debit_code = slice_dict['debit_account_code']
            credit_code = slice_dict['credit_account_code']
            for row in slice_dict['employees']:
                amount = float_round(row['amount'], precision_digits=2)
                if float_is_zero(amount, precision_digits=2):
                    continue
                # Reverse: same accounts/partners, amounts on the other side.
                left_debit = 0.0 if reverse else amount
                left_credit = amount if reverse else 0.0
                right_debit = amount if reverse else 0.0
                right_credit = 0.0 if reverse else amount
                add(
                    name=row.get('label') or '',
                    partner_name=row.get('employee_name') or '',
                    id_card_no=row.get('id_card_no') or '',
                    employee_sequence=row.get('employee_sequence', 0) or 0,
                    account_code=debit_code,
                    debit=left_debit,
                    credit=left_credit,
                    location_code='',
                )
                add(
                    name=row.get('label') or '',
                    partner_name=row.get('employee_name') or '',
                    id_card_no=row.get('id_card_no') or '',
                    employee_sequence=row.get('employee_sequence', 0) or 0,
                    account_code=credit_code,
                    debit=right_debit,
                    credit=right_credit,
                    location_code='',
                )
        elif mode == 'pf_company':
            company_debit = 0.0 if reverse else slice_dict['total']
            company_credit = slice_dict['total'] if reverse else 0.0
            add(
                name=narration,
                partner_name=company_name,
                id_card_no='',
                account_code=slice_dict['debit_account_code'],
                debit=company_debit,
                credit=company_credit,
                location_code='',
            )
            for row in slice_dict['employees']:
                amount = float_round(row['amount'], precision_digits=2)
                if float_is_zero(amount, precision_digits=2):
                    continue
                emp_debit = amount if reverse else 0.0
                emp_credit = 0.0 if reverse else amount
                add(
                    name=row.get('label') or '',
                    partner_name=row.get('employee_name') or '',
                    id_card_no=row.get('id_card_no') or '',
                    employee_sequence=row.get('employee_sequence', 0) or 0,
                    account_code=slice_dict['credit_account_code'],
                    debit=emp_debit,
                    credit=emp_credit,
                    location_code='',
                )
        elif mode == 'bnet':
            for row in slice_dict['employees']:
                amount = float_round(row['amount'], precision_digits=2)
                if float_is_zero(amount, precision_digits=2):
                    continue
                add(
                    name=row.get('label') or '',
                    partner_name=row.get('employee_name') or '',
                    id_card_no=row.get('id_card_no') or '',
                    employee_sequence=row.get('employee_sequence', 0) or 0,
                    account_code=slice_dict['debit_account_code'],
                    debit=amount,
                    credit=0.0,
                    location_code='',
                )
            add(
                name=narration,
                partner_name=company_name,
                id_card_no='',
                account_code=slice_dict['credit_account_code'],
                debit=0.0,
                credit=slice_dict['total'],
                location_code='',
            )
        elif mode == LINE_MODE_ACCRUAL_CONSOLIDATED:
            debit_slices = slice_dict.get('debits') or []
            credit_code = slice_dict['credit_account_code']
            grouped = any(
                isinstance(debit, dict) and (debit.get('employees') or [])
                for debit in debit_slices
            )

            def add_debit_credits(debit, rows):
                amount = float_round(debit.get('amount') or 0.0, precision_digits=2)
                if float_is_zero(amount, precision_digits=2):
                    return
                loc = ''
                if debit.get('set_expense_location'):
                    loc = (
                        debit.get('expense_location_code')
                        or debit.get('location_code')
                        or ''
                    )
                add(
                    name=debit.get('narration') or narration,
                    partner_name=company_name,
                    id_card_no='',
                    account_code=debit['debit_account_code'],
                    debit=amount,
                    credit=0.0,
                    location_code=loc,
                )
                for row in rows:
                    line_amount = float_round(row['amount'], precision_digits=2)
                    if float_is_zero(line_amount, precision_digits=2):
                        continue
                    add(
                        name=row.get('label') or '',
                        partner_name=row.get('employee_name') or '',
                        id_card_no=row.get('id_card_no') or '',
                        employee_sequence=row.get('employee_sequence', 0) or 0,
                        account_code=credit_code,
                        debit=0.0,
                        credit=line_amount,
                        location_code=row.get('work_location_code') or '',
                    )

            if grouped:
                for debit in debit_slices:
                    add_debit_credits(debit, debit.get('employees') or [])
            else:
                for debit in debit_slices:
                    add_debit_credits(debit, [])
                for row in slice_dict.get('employees') or []:
                    amount = float_round(row['amount'], precision_digits=2)
                    if float_is_zero(amount, precision_digits=2):
                        continue
                    add(
                        name=row.get('label') or '',
                        partner_name=row.get('employee_name') or '',
                        id_card_no=row.get('id_card_no') or '',
                        employee_sequence=row.get('employee_sequence', 0) or 0,
                        account_code=credit_code,
                        debit=0.0,
                        credit=amount,
                        location_code=row.get('work_location_code') or '',
                    )
        elif mode == 'cnet':
            for row in slice_dict['employees']:
                amount = float_round(row['amount'], precision_digits=2)
                stamp = float_round(row.get('stamp') or 0.0, precision_digits=2)
                debit_amount = float_round(amount + stamp, precision_digits=2)
                if float_is_zero(debit_amount, precision_digits=2):
                    continue
                add(
                    name=row.get('label') or '',
                    partner_name=row.get('employee_name') or '',
                    id_card_no=row.get('id_card_no') or '',
                    employee_sequence=row.get('employee_sequence', 0) or 0,
                    account_code=slice_dict['debit_account_code'],
                    debit=debit_amount,
                    credit=0.0,
                    location_code='',
                    cash_account_code=row.get('cash_account_code') or '',
                )
            cash_code = slice_dict.get('cash_account_code') or slice_dict.get(
                'credit_account_code',
            )
            cash_totals = {}
            for row in slice_dict['employees']:
                account = row.get('cash_account_code') or cash_code
                cash_totals[account] = cash_totals.get(account, 0.0) + row['amount']
            if not cash_totals:
                cash_totals[cash_code] = slice_dict['total']
            for account, amount in cash_totals.items():
                add(
                    name=narration,
                    partner_name=company_name,
                    id_card_no='',
                    account_code=account,
                    debit=0.0,
                    credit=float_round(amount, precision_digits=2),
                    location_code='',
                )
            stamp_total = float_round(
                slice_dict.get('stamp_total') or 0.0, precision_digits=2,
            )
            if not float_is_zero(stamp_total, precision_digits=2):
                add(
                    name='Revenue stamp',
                    partner_name=company_name,
                    id_card_no='',
                    account_code=slice_dict.get('stamp_account_code') or '11221000-004',
                    debit=0.0,
                    credit=stamp_total,
                    location_code='',
                )
        else:
            # accrual (default)
            add(
                name=narration,
                partner_name=company_name,
                id_card_no='',
                account_code=slice_dict['debit_account_code'],
                debit=slice_dict['total'],
                credit=0.0,
                location_code=self.expense_location_code or '',
            )
            for row in slice_dict['employees']:
                amount = float_round(row['amount'], precision_digits=2)
                if float_is_zero(amount, precision_digits=2):
                    continue
                add(
                    name=row.get('label') or '',
                    partner_name=row.get('employee_name') or '',
                    id_card_no=row.get('id_card_no') or '',
                    employee_sequence=row.get('employee_sequence', 0) or 0,
                    account_code=slice_dict['credit_account_code'],
                    debit=0.0,
                    credit=amount,
                    location_code=row.get('work_location_code') or '',
                )
        if line_vals:
            Line.create(line_vals)

    def to_slice_dict(self):
        """Frozen slice dict compatible with payload_for_slice / enqueue."""
        self.ensure_one()
        pkg = self.package_id
        mode = self.line_mode or LAYOUT_MODE.get(pkg.layout, 'accrual')
        employees = []
        debits = []
        skip_flat_employees = False
        if mode == LINE_MODE_ACCRUAL_CONSOLIDATED:
            current_debit = None
            for line in self.line_ids:
                if line.debit and not (line.id_card_no or '').strip():
                    current_debit = {
                        'debit_account_code': line.account_code,
                        'amount': line.debit,
                        'set_expense_location': bool(line.location_code),
                        'expense_location_code': line.location_code or '',
                        'location_code': line.location_code or '',
                        'narration': line.name or '',
                        'employees': [],
                    }
                    debits.append(current_debit)
                elif (
                    line.credit
                    and (line.id_card_no or '').strip()
                    and current_debit is not None
                ):
                    row = {
                        'id_card_no': line.id_card_no or '',
                        'amount': line.credit,
                        'label': line.name or '',
                        'employee_name': line.partner_name or '',
                        'employee_sequence': line.employee_sequence or 0,
                        'work_location_code': line.location_code or '',
                    }
                    current_debit['employees'].append(row)
                    employees.append(row)
            if debits and employees:
                skip_flat_employees = True
        src_lines = self.env['zi.salary.journal.entry.line']
        if not skip_flat_employees:
            if mode == LINE_MODE_ACCRUAL_CONSOLIDATED:
                for line in self.line_ids.filtered(
                        lambda l: l.debit > 0 and not (l.id_card_no or '').strip()):
                    debits.append({
                        'debit_account_code': line.account_code,
                        'amount': line.debit,
                        'set_expense_location': bool(line.location_code),
                        'expense_location_code': line.location_code or '',
                        'location_code': line.location_code or '',
                        'narration': line.name or '',
                    })
                src_lines = self.line_ids.filtered(
                    lambda l: l.credit > 0 and (l.id_card_no or '').strip(),
                )
            elif mode in ('accrual', 'pf_company'):
                # Forward: employee credits. Reverse PF company: employee debits.
                if self.is_reverse:
                    src_lines = self.line_ids.filtered(
                        lambda l: l.debit > 0 and (l.id_card_no or '').strip(),
                    )
                else:
                    src_lines = self.line_ids.filtered(
                        lambda l: l.credit > 0 and (l.id_card_no or '').strip(),
                    )
            elif mode in ('bnet', 'cnet'):
                src_lines = self.line_ids.filtered(
                    lambda l: l.debit > 0 and (l.id_card_no or '').strip(),
                )
            else:
                # employee_both: forward uses debit on debit account; reverse
                # uses debit on credit account — still debit > 0 with id card.
                src_lines = self.line_ids.filtered(
                    lambda l: l.debit > 0 and (l.id_card_no or '').strip(),
                )
            for line in src_lines.sorted(
                    key=lambda l: (l.employee_sequence, l.sequence, l.id)):
                amount = line.debit if line.debit else line.credit
                row = {
                    'id_card_no': line.id_card_no or '',
                    'amount': amount,
                    'label': line.name or '',
                    'employee_name': line.partner_name or '',
                    'employee_sequence': line.employee_sequence or 0,
                    'work_location_code': line.location_code or '',
                }
                if mode == 'cnet' and line.cash_account_code:
                    row['cash_account_code'] = line.cash_account_code
                employees.append(row)
        debit_sum = sum(self.line_ids.mapped('debit'))
        credit_sum = sum(self.line_ids.mapped('credit'))
        stamp_in_amounts = (
            mode == 'cnet'
            and not float_is_zero(self.stamp_total or 0.0, precision_digits=2)
            and float_is_zero(debit_sum - credit_sum, precision_digits=2)
        )
        result = {
            'rule_code': self.rule_code,
            'structure_id': self.structure_id.id if self.structure_id else False,
            'structure_name': self.structure_id.name if self.structure_id else '',
            'location_code': self.location_code or '',
            'debit_account_code': self.debit_account_code,
            'credit_account_code': self.credit_account_code,
            'set_expense_location': bool(self.set_expense_location),
            'expense_location_code': self.expense_location_code or '',
            'peer': self.peer,
            'period_start': pkg.period_start,
            'period_end': pkg.period_end,
            'batch_label': pkg.batch_label,
            'payslip_run_id': pkg.payslip_run_id.id if pkg.payslip_run_id else False,
            'payslip_id': pkg.payslip_id.id if pkg.payslip_id else False,
            'company_id': pkg.company_id.id,
            'employees': employees,
            'total': self.amount_total,
            'idempotency_key': self.idempotency_key,
            'narration': self.narration or '',
            'date': self.date.isoformat() if self.date else '',
            'journal_code': self.journal_code or 'JRV',
            'layout': pkg.layout or LAYOUT_ACCRUAL,
            'line_mode': mode,
            'stamp_total': self.stamp_total,
            'stamp_in_amounts': stamp_in_amounts,
            'cash_account_code': self.cash_account_code,
            'cash_by_employee': bool(
                self.env['zi.salary.journal.layout.config'].get_for_layout(
                    pkg.company_id, pkg.layout,
                ).cash_by_employee
            ) if pkg.layout == 'cnet' else False,
            'stamp_account_code': self.stamp_account_code,
            'is_reverse': bool(self.is_reverse),
            'package_id': pkg.id,
            'entry_id': self.id,
        }
        if debits:
            result['debits'] = debits
        return result


class ZiSalaryJournalEntryLine(models.Model):
    _name = 'zi.salary.journal.entry.line'
    _description = 'Salary journal package entry line'
    _order = 'sequence, id'

    entry_id = fields.Many2one(
        'zi.salary.journal.entry', required=True, ondelete='cascade', index=True,
    )
    sequence = fields.Integer(default=10)
    employee_sequence = fields.Integer(
        string='Employee order',
        default=0,
        index=True,
        help='HRMS list order from employee_sequence; company lines use a high value.',
    )
    name = fields.Char(string='Label')
    partner_name = fields.Char(string='Partner')
    id_card_no = fields.Char(string='Employee ID')
    account_code = fields.Char(required=True)
    debit = fields.Float(digits=(16, 2), default=0.0)
    credit = fields.Float(digits=(16, 2), default=0.0)
    location_code = fields.Char(
        string='Location',
        default='',
        help='Expense location on the company debit; employee work location on credits.',
    )
    cash_account_code = fields.Char(
        string='Employee cash account',
        default='',
        help='Cash net only: cash box that pays this employee when one cash '
             'voucher credits several cash accounts.',
    )
