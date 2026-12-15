# -*- coding: utf-8 -*-
import logging
import math
import re
from datetime import date

from dateutil.relativedelta import relativedelta
from psycopg2 import OperationalError

from odoo import _, api, models
from odoo.exceptions import UserError
from odoo.modules.registry import Registry
from odoo.service.model import PG_CONCURRENCY_ERRORS_TO_RETRY
from odoo.tools.float_utils import float_is_zero, float_round

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerError

from .layouts import (
    ACCRUED_SALARY,
    LAYOUT_ACCRUAL,
    LAYOUT_BNET,
    LAYOUT_CNET,
    LAYOUT_LABELS,
    LAYOUT_MODE,
    LAYOUT_PF_COMPANY,
    LAYOUT_PF_EMPLOYEE,
    LINE_MODE_ACCRUAL_CONSOLIDATED,
    REVENUE_STAMP,
)

_logger = logging.getLogger(__name__)

SALARY_JOURNAL_PATH = '/zi/salary_journal'
DEFAULT_JOURNAL = 'JRV'
SEND_TIMEOUT = 120
_STORE_IN_NAME = re.compile(r'\(([A-Z]{2,4}\d{2,4})\)')
COMPANY_LINE_EMPLOYEE_SEQUENCE = 999999999


class ZiSalaryJournalSend(models.AbstractModel):
    """Build Accrual slices and push them to the company ERP."""

    _name = 'zi.salary.journal.send'
    _description = 'ZI salary journal send'

    @api.model
    def _employee_sequence_sort_key(self, row):
        if not isinstance(row, dict):
            return (COMPANY_LINE_EMPLOYEE_SEQUENCE, '', '')
        try:
            seq = int(row.get('employee_sequence', 0) or 0)
        except (TypeError, ValueError):
            seq = 0
        return (seq, row.get('employee_name') or '', row.get('id_card_no') or '')

    @api.model
    def _sort_employee_rows(self, rows):
        return sorted(rows, key=self._employee_sequence_sort_key)

    @api.model
    def _sort_payslips_by_employee_sequence(self, payslips):
        return payslips.sorted(lambda slip: (
            slip.employee_id.employee_sequence or 0,
            slip.employee_id.name or '',
            slip.id,
        ))

    @api.model
    def _employee_journal_amount(self, raw_amount):
        """Whole taka, rounded up so journal packages favor the employee."""
        amount = abs(float_round(raw_amount, precision_digits=2))
        if float_is_zero(amount, precision_digits=2):
            return 0.0
        return float(math.ceil(amount))

    # ------------------------------------------------------------------ gates
    @api.model
    def get_sendable_payslips(self, payslips=None, payslip_run=None):
        """Resolve payslips from a confirmed batch. Individual payslips are not allowed."""
        if not payslip_run:
            if payslips:
                runs = payslips.mapped('payslip_run_id')
                if len(runs) == 1 and runs and all(
                        slip.payslip_run_id == runs for slip in payslips):
                    payslip_run = runs
                else:
                    raise UserError(_(
                        'Prepare and Send salary journal packages only from a '
                        'payslip batch, not from individual payslips.'
                    ))
            else:
                raise UserError(_('No payslip batch selected.'))
        payslip_run.ensure_one()
        if payslip_run.state != 'confirm':
            raise UserError(_(
                'Confirm the payslip batch before Send to Company ERP.'
            ))
        if not payslip_run.slip_ids or not all(
                slip.state == 'done' for slip in payslip_run.slip_ids):
            raise UserError(_(
                'Every payslip in the batch must be confirmed (Done) '
                'before Send to Company ERP.'
            ))
        payslips = payslip_run.slip_ids
        if not payslips:
            raise UserError(_('This batch has no payslips.'))

        companies = payslips.mapped('company_id')
        if len(companies) != 1:
            raise UserError(_(
                'A batch may only contain payslips from one company. '
                'Split the batch before sending.'
            ))
        company = companies
        peer = company.sudo().s2s_instance_id
        if not peer:
            raise UserError(_(
                'Company "%s" has no S2S Instance. Set it on the company form.'
            ) % company.name)
        # Payroll Managers prepare/send; they may lack S2S Peer ACL — existence check only.
        outbound = self.env['s2s.outbound'].sudo().search([
            ('instance_id', '=', peer.id),
            ('active', '=', True),
        ], limit=1)
        if not outbound:
            raise UserError(_(
                'No active S2S outbound to peer %s. Configure S2S Peer first.'
            ) % peer.code)

        not_computed = payslips.filtered(lambda p: not p.line_ids)
        if not_computed:
            names = ', '.join(not_computed.mapped(lambda p: p.number or p.name or str(p.id))[:10])
            raise UserError(_(
                'Every payslip must be computed before Send. '
                'Still missing lines: %s'
            ) % names)

        not_confirmed = payslips.filtered(lambda p: p.state != 'done')
        if not_confirmed:
            names = ', '.join(
                not_confirmed.mapped(lambda p: p.number or p.name or str(p.id))[:10]
            )
            raise UserError(_(
                'Every payslip must be confirmed (Done) before Send. '
                'Still not confirmed: %s'
            ) % names)
        return payslips

    # ----------------------------------------------------------- slice builder
    @api.model
    def build_slices(self, payslips=None, payslip_run=None):
        """Return Accrual slice dicts with non-zero totals (ordered)."""
        payslips = self.get_sendable_payslips(
            payslips=payslips, payslip_run=payslip_run,
        )
        company = payslips.mapped('company_id')
        peer_code = company.sudo().s2s_instance_id.code
        period_start, period_end, batch_label, run_id, lone_id = self._period_meta(
            payslips, payslip_run,
        )
        period_label = self._period_label(payslips, payslip_run)
        pay_rule = self.env['hr.salary.rule'].search([
            ('code', '=', 'PAY'),
            ('company_id', '=', company.id),
        ], limit=1) or self.env['hr.salary.rule'].search([
            ('code', '=', 'PAY'),
        ], limit=1)
        if not pay_rule:
            raise UserError(_(
                'Salary rule PAY (Salary Payable) was not found on HRMS.'
            ))

        Map = self.env['zi.salary.journal.account.map']
        # bucket key → slice accumulator
        buckets = {}
        for slip in self._sort_payslips_by_employee_sequence(payslips):
            employee = slip.employee_id
            structure = slip.struct_id
            if not structure:
                continue
            card = (employee.identification_id or '').strip()
            loc_code = ''
            if employee.work_location_id and 'location_code' in employee.work_location_id._fields:
                loc_code = (employee.work_location_id.location_code or '').strip()

            pay_lines = slip.line_ids.filtered(
                lambda l: l.salary_rule_id == pay_rule or l.code == 'PAY'
            )
            amount = self._employee_journal_amount(sum(pay_lines.mapped('total')))
            if float_is_zero(amount, precision_digits=2):
                continue
            if not card:
                # Identity required on ERP — fail this employee into a
                # dedicated problem slice? Spec: lookup fails on ERP.
                # Include with empty card so receive rejects the slice.
                pass

            mapping = Map.find_for_employee(
                company, structure, pay_rule, location_code=loc_code,
                department=employee.department_id,
                employee=employee,
            )
            if not mapping:
                continue

            # Slice location key: empty for whole-structure maps;
            # employee loc for location_code / each_work_location maps.
            if mapping.location_scope == 'structure':
                slice_loc = ''
            else:
                slice_loc = loc_code
                if mapping.location_scope == 'location_code':
                    if slice_loc != (mapping.location_code or '').strip():
                        continue
                if mapping.location_scope == 'each_work_location' and not slice_loc:
                    continue
            expense_code = ''
            if mapping.set_expense_location:
                expense_code = self._expense_store_code(employee.work_location_id)

            key = (pay_rule.id, structure.id, slice_loc, mapping.id)
            if key not in buckets:
                buckets[key] = {
                    'rule_id': pay_rule.id,
                    'rule_code': pay_rule.code,
                    'structure_id': structure.id,
                    'structure_name': structure.name,
                    'location_code': slice_loc,
                    'map_id': mapping.id,
                    'debit_account_code': mapping.debit_account_code,
                    'credit_account_code': mapping.credit_account_code,
                    'journal_code': (mapping.journal_code or DEFAULT_JOURNAL).strip() or DEFAULT_JOURNAL,
                    'department_id': mapping.department_id.id,
                    'employee_id': mapping.employee_id.id,
                    'set_expense_location': bool(mapping.set_expense_location),
                    'expense_location_code': expense_code,
                    'peer': peer_code,
                    'period_start': period_start,
                    'period_end': period_end,
                    'period_label': period_label,
                    'batch_label': batch_label,
                    'payslip_run_id': run_id,
                    'payslip_id': lone_id,
                    'company_id': company.id,
                    'employees': [],
                }
            buckets[key]['employees'].append({
                'id_card_no': card,
                'amount': amount,
                'label': self._employee_label(period_end),
                'employee_id': employee.id,
                'employee_name': employee.name,
                'employee_sequence': employee.employee_sequence or 0,
                'work_location_code': loc_code,
            })

        slices = []
        for bucket in buckets.values():
            bucket['employees'] = self._sort_employee_rows(bucket['employees'])
            total = float_round(
                sum(row['amount'] for row in bucket['employees']),
                precision_digits=2,
            )
            if float_is_zero(total, precision_digits=2):
                continue
            bucket['total'] = total
            bucket['idempotency_key'] = self._idempotency_key(bucket)
            bucket['narration'] = self._narration(bucket)
            bucket['date'] = self._journal_date(period_end).isoformat()
            bucket['journal_code'] = bucket.get('journal_code') or DEFAULT_JOURNAL
            bucket['layout'] = LAYOUT_ACCRUAL
            bucket['line_mode'] = 'accrual'
            bucket['stamp_total'] = 0.0
            slices.append(bucket)

        slices.sort(key=lambda s: (
            s['structure_name'] or '',
            s['location_code'] or '',
            s['rule_code'] or '',
        ))
        return slices

    @api.model
    def consolidate_accrual_slices(self, slices):
        """Merge accrual slices into one S2S payload / one ERP JRV."""
        if not slices:
            return slices
        if len(slices) == 1:
            only = dict(slices[0])
            only['debits'] = [self._debit_rows_from_slice(only)]
            only['line_mode'] = LINE_MODE_ACCRUAL_CONSOLIDATED
            only['idempotency_key'] = self._idempotency_key_accrual_consolidated(only)
            only['narration'] = self._narration_accrual_consolidated(only)
            return [only]
        first = slices[0]
        debits = []
        employees = []
        credit_code = ''
        for slice_dict in slices:
            debits.append(self._debit_rows_from_slice(slice_dict))
            employees.extend(slice_dict.get('employees') or [])
            if not credit_code:
                credit_code = slice_dict.get('credit_account_code') or ''
        total = float_round(
            sum(debit['amount'] for debit in debits),
            precision_digits=2,
        )
        merged = dict(first)
        employees = self._sort_employee_rows(employees)
        merged.update({
            'debits': debits,
            'employees': employees,
            'total': total,
            'credit_account_code': credit_code or merged.get('credit_account_code'),
            'line_mode': LINE_MODE_ACCRUAL_CONSOLIDATED,
            'idempotency_key': self._idempotency_key_accrual_consolidated(first),
            'narration': self._narration_accrual_consolidated(first),
            'structure_id': False,
            'structure_name': '',
            'location_code': '',
            'map_id': False,
            'debit_account_code': debits[0]['debit_account_code'] if debits else '',
            'set_expense_location': False,
            'expense_location_code': '',
        })
        return [merged]

    @api.model
    def _debit_rows_from_slice(self, slice_dict):
        """One expense debit row matching today's per-slice accrual voucher."""
        expense_code = ''
        if slice_dict.get('set_expense_location'):
            expense_code = (
                slice_dict.get('expense_location_code')
                or slice_dict.get('location_code')
                or ''
            )
        return {
            'debit_account_code': slice_dict['debit_account_code'],
            'amount': float_round(slice_dict['total'], precision_digits=2),
            'set_expense_location': bool(slice_dict.get('set_expense_location')),
            'expense_location_code': expense_code,
            'location_code': slice_dict.get('location_code') or '',
            'narration': slice_dict.get('narration') or '',
            'structure_name': slice_dict.get('structure_name') or '',
            'employees': self._sort_employee_rows(slice_dict.get('employees') or []),
        }

    @api.model
    def _idempotency_key_accrual_consolidated(self, bucket):
        peer = bucket['peer']
        start = bucket['period_start']
        end = bucket['period_end']
        if isinstance(start, date):
            start = start.isoformat()
        if isinstance(end, date):
            end = end.isoformat()
        if bucket.get('payslip_run_id'):
            scope = 'run:%s' % bucket['payslip_run_id']
        elif bucket.get('payslip_id'):
            scope = 'slip:%s' % bucket['payslip_id']
        else:
            scope = 'adhoc'
        return '|'.join([
            peer,
            scope,
            str(start),
            str(end),
            bucket.get('rule_code') or 'PAY',
            'accrual',
            'consolidated',
        ])

    @api.model
    def _narration_accrual_consolidated(self, bucket):
        return self._narration_salary_month(bucket)

    @api.model
    def build_layout_slices(self, layout, payslips=None, payslip_run=None):
        """Build frozen slice dicts for one layout (Accrual or configured rules)."""
        if layout == LAYOUT_ACCRUAL:
            slices = self.build_slices(
                payslips=payslips, payslip_run=payslip_run,
            )
            if slices:
                company = self.env['res.company'].browse(slices[0]['company_id'])
                Config = self.env['zi.salary.journal.layout.config']
                if Config.accrual_one_voucher(company):
                    slices = self.consolidate_accrual_slices(slices)
            return slices
        payslips = self.get_sendable_payslips(
            payslips=payslips, payslip_run=payslip_run,
        )
        company = payslips.mapped('company_id')
        Config = self.env['zi.salary.journal.layout.config']
        config = Config.get_for_layout(company, layout)
        if not config:
            return []
        mode = config.line_mode
        if mode == 'employee_both':
            return self._build_employee_both_slices(
                payslips, payslip_run, layout, config,
            )
        if mode == 'pf_company':
            return self._build_pf_company_slices(payslips, payslip_run, config)
        if mode == 'bnet':
            return self._build_bnet_slices(payslips, payslip_run, config)
        if mode == 'cnet':
            return self._build_cnet_slices(payslips, payslip_run, config)
        raise UserError(_('Unsupported line mode "%s" on layout %s.') % (
            mode, layout,
        ))

    @api.model
    def build_all_layout_slices(self, payslips=None, payslip_run=None):
        """Return {layout: [slice_dict, ...]} for every layout with amounts."""
        payslips = self.get_sendable_payslips(
            payslips=payslips, payslip_run=payslip_run,
        )
        company = payslips.mapped('company_id')
        layouts = self.env['zi.salary.journal.layout.config'].active_layouts(company)
        out = {}
        for layout in layouts:
            slices = self.build_layout_slices(
                layout, payslips=payslips, payslip_run=payslip_run,
            )
            if slices:
                out[layout] = slices
        return out

    @api.model
    def _collect_rule_rows(self, payslips, rule_code, drop_fraction=False):
        """List of employee amount rows for a payslip rule code.

        Payslip totals for deductions (advance, loan, PF, TDS, stamp, and
        some cash-net lines) are negative. WBL vouchers use only positive
        debit and credit, so the journal amount is the absolute value.
        Fractional taka are rounded up (ceiling) on packages and S2S payload.
        """
        rule = self.env['hr.salary.rule'].search([('code', '=', rule_code)], limit=1)
        rows = []
        for slip in self._sort_payslips_by_employee_sequence(payslips):
            employee = slip.employee_id
            card = (employee.identification_id or '').strip()
            lines = slip.line_ids.filtered(
                lambda l, r=rule, c=rule_code: (
                    (r and l.salary_rule_id == r) or l.code == c
                )
            )
            amount = self._employee_journal_amount(sum(lines.mapped('total')))
            if float_is_zero(amount, precision_digits=2):
                continue
            loc_code = ''
            if employee.work_location_id and 'location_code' in employee.work_location_id._fields:
                loc_code = (employee.work_location_id.location_code or '').strip()
            bank = False
            if employee.bank_account_id and employee.bank_account_id.bank_id:
                bank = employee.bank_account_id.bank_id
            rows.append({
                'id_card_no': card,
                'amount': amount,
                'employee_id': employee.id,
                'employee_name': employee.name,
                'employee_sequence': employee.employee_sequence or 0,
                'work_location_code': loc_code,
                'bank_id': bank.id if bank else False,
                'bank_name': bank.name if bank else '',
                'slip': slip,
            })
        return self._sort_employee_rows(rows)

    @api.model
    def _base_slice_meta(self, payslips, payslip_run, layout, config):
        company = payslips.mapped('company_id')
        peer_code = company.sudo().s2s_instance_id.code
        period_start, period_end, batch_label, run_id, lone_id = self._period_meta(
            payslips, payslip_run,
        )
        return {
            'rule_code': config.rule_code,
            'structure_id': False,
            'structure_name': '',
            'location_code': '',
            'set_expense_location': False,
            'peer': peer_code,
            'period_start': period_start,
            'period_end': period_end,
            'period_label': self._period_label(payslips, payslip_run),
            'batch_label': batch_label,
            'payslip_run_id': run_id,
            'payslip_id': lone_id,
            'company_id': company.id,
            'layout': layout,
            'line_mode': config.line_mode,
            'journal_code': config.journal_code,
            'date': self._journal_date(period_end).isoformat(),
        }

    @api.model
    def _employee_payload_rows(self, rows, period_end, label_prefix):
        label = '%s %s' % (
            label_prefix,
            period_end.strftime('%b-%y') if hasattr(period_end, 'strftime') else '',
        )
        rows = self._sort_employee_rows(rows)
        out = []
        for row in rows:
            vals = {
                'id_card_no': row['id_card_no'],
                'amount': row['amount'],
                'label': label.strip(),
                'employee_name': row['employee_name'],
                'employee_sequence': row.get('employee_sequence', 0) or 0,
                'work_location_code': row.get('work_location_code') or '',
            }
            if row.get('cash_account_code'):
                vals['cash_account_code'] = row['cash_account_code']
            out.append(vals)
        return out

    @api.model
    def _build_employee_both_slices(self, payslips, payslip_run, layout, config):
        rows = self._collect_rule_rows(
            payslips, config.rule_code, drop_fraction=config.drop_fraction,
        )
        if not rows:
            return []
        meta = self._base_slice_meta(payslips, payslip_run, layout, config)
        employees = self._employee_payload_rows(
            rows, meta['period_end'], LAYOUT_LABELS.get(layout, layout),
        )
        total = float_round(sum(r['amount'] for r in employees), precision_digits=2)
        slice_dict = dict(meta)
        slice_dict.update({
            'debit_account_code': config.debit_account_code,
            'credit_account_code': config.credit_account_code,
            'employees': employees,
            'total': total,
            'stamp_total': 0.0,
            'cash_account_code': '',
            'is_reverse': False,
        })
        slice_dict['idempotency_key'] = self._idempotency_key_layout(slice_dict)
        slice_dict['narration'] = self._narration_layout(slice_dict)
        out = [slice_dict]
        if config.post_reverse and layout == LAYOUT_PF_EMPLOYEE:
            out.append(self._pf_reverse_slice(slice_dict, payslips))
        return out

    @api.model
    def _build_pf_company_slices(self, payslips, payslip_run, config):
        rows = self._collect_rule_rows(
            payslips, config.rule_code, drop_fraction=config.drop_fraction,
        )
        if not rows:
            return []
        meta = self._base_slice_meta(
            payslips, payslip_run, LAYOUT_PF_COMPANY, config,
        )
        employees = self._employee_payload_rows(
            rows, meta['period_end'], LAYOUT_LABELS.get(LAYOUT_PF_COMPANY, 'PF company'),
        )
        total = float_round(sum(r['amount'] for r in employees), precision_digits=2)
        slice_dict = dict(meta)
        slice_dict.update({
            'debit_account_code': config.debit_account_code,
            'credit_account_code': config.credit_account_code,
            'employees': employees,
            'total': total,
            'stamp_total': 0.0,
            'cash_account_code': '',
            'is_reverse': False,
        })
        slice_dict['idempotency_key'] = self._idempotency_key_layout(slice_dict)
        slice_dict['narration'] = self._narration_layout(slice_dict)
        out = [slice_dict]
        if config.post_reverse:
            out.append(self._pf_reverse_slice(slice_dict, payslips))
        return out

    @api.model
    def _pf_reverse_slice(self, forward, payslips):
        """Same accounts and partners; amounts on the opposite side."""
        reverse = dict(forward)
        reverse['is_reverse'] = True
        reverse['idempotency_key'] = '%s|reverse' % forward['idempotency_key']
        reverse['narration'] = self._narration_pf_reverse(forward, payslips)
        return reverse

    @api.model
    def _narration_pf_reverse(self, bucket, payslips):
        """Transfer to {company} PF Loan Account {MON} {PEER} {YYYY} - {Portion}."""
        company = payslips.mapped('company_id')
        company_name = (company.name or '').strip() or 'Company'
        peer = (bucket.get('peer') or '').strip() or 'PEER'
        period_end = bucket.get('period_end')
        if isinstance(period_end, str):
            period_end = date.fromisoformat(period_end[:10])
        if period_end:
            period = '%s %s %s' % (
                period_end.strftime('%b').upper(),
                peer,
                period_end.strftime('%Y'),
            )
        else:
            period = peer
        layout = bucket.get('layout') or ''
        portion = (
            'Company Portion' if layout == LAYOUT_PF_COMPANY else 'Employee Portion'
        )
        return 'Transfer to %s PF Loan Account %s - %s' % (
            company_name, period, portion,
        )

    @api.model
    def _build_bnet_slices(self, payslips, payslip_run, config):
        rows = self._collect_rule_rows(
            payslips, config.rule_code, drop_fraction=config.drop_fraction,
        )
        if not rows:
            return []
        company = payslips.mapped('company_id')
        BankMap = self.env['zi.salary.journal.bank.map']
        missing = []
        by_bank = {}
        for row in rows:
            if not row['bank_id']:
                missing.append(row['employee_name'] or row['id_card_no'] or '?')
                continue
            code = BankMap.find_account_code(
                company, self.env['res.bank'].browse(row['bank_id']),
            )
            if not code:
                missing.append('%s (%s)' % (
                    row['employee_name'] or row['id_card_no'],
                    row['bank_name'] or 'bank',
                ))
                continue
            by_bank.setdefault(code, []).append(row)
        if missing:
            raise UserError(_(
                'Bank net: salary bank missing or unmapped for: %s'
            ) % ', '.join(missing[:20]))
        meta = self._base_slice_meta(payslips, payslip_run, LAYOUT_BNET, config)
        slices = []
        for bank_code, bank_rows in sorted(by_bank.items()):
            employees = self._employee_payload_rows(
                bank_rows, meta['period_end'], LAYOUT_LABELS.get(LAYOUT_BNET, 'Bank net'),
            )
            total = float_round(sum(r['amount'] for r in employees), precision_digits=2)
            if float_is_zero(total, precision_digits=2):
                continue
            slice_dict = dict(meta)
            slice_dict.update({
                'debit_account_code': config.debit_account_code or ACCRUED_SALARY,
                'credit_account_code': bank_code,
                'location_code': bank_code,
                'employees': employees,
                'total': total,
                'stamp_total': 0.0,
                'cash_account_code': '',
            })
            slice_dict['idempotency_key'] = self._idempotency_key_layout(slice_dict)
            slice_dict['narration'] = self._narration_layout(slice_dict)
            slices.append(slice_dict)
        return slices

    @api.model
    def _build_cnet_slices(self, payslips, payslip_run, config):
        cnet_rows = self._collect_rule_rows(
            payslips, config.rule_code, drop_fraction=config.drop_fraction,
        )
        company = payslips.mapped('company_id')
        stamp_rule = (config.stamp_rule_code or 'STMP').strip() or 'STMP'
        stamp_rows = self._collect_rule_rows(
            payslips, stamp_rule, drop_fraction=False,
        )
        stamp_by_card = {r['id_card_no']: r['amount'] for r in stamp_rows}
        separate_stamp = bool(config.stamp_separate)
        CashMap = self.env['zi.salary.journal.cash.map']
        by_voucher_group = CashMap.uses_voucher_groups(company)
        if by_voucher_group and not separate_stamp and any(
            not float_is_zero(r['amount'], precision_digits=2) for r in stamp_rows
        ):
            raise UserError(_(
                'Cash voucher groups need the revenue stamp on its own voucher. '
                'Turn on "Stamp on its own voucher" for the Cash net layout.'
            ))
        groups = {}
        for row in cnet_rows:
            cash = self._cash_code_for(company, config, row.get('work_location_code'))
            if by_voucher_group:
                row['cash_account_code'] = cash
                key = CashMap.find_voucher_group(company, row.get('work_location_code'))
            else:
                key = cash
            groups.setdefault(key, []).append(row)
        slices = []
        several_boxes = len(groups) > 1
        for group_key, rows in groups.items():
            meta = self._base_slice_meta(payslips, payslip_run, LAYOUT_CNET, config)
            accounts = []
            for row in rows:
                account = row.get('cash_account_code') or group_key
                if account not in accounts:
                    accounts.append(account)
            cash_code = accounts[0] if len(accounts) == 1 else ''
            if by_voucher_group:
                meta['location_code'] = group_key
            elif several_boxes:
                meta['location_code'] = cash_code
            employees = self._employee_payload_rows(
                rows, meta['period_end'], LAYOUT_LABELS.get(LAYOUT_CNET, 'Cash net'),
            )
            if len(accounts) == 1:
                for employee_row in employees:
                    employee_row.pop('cash_account_code', None)
            stamp_total = 0.0
            if not separate_stamp:
                for employee_row in employees:
                    employee_row['stamp'] = stamp_by_card.get(
                        employee_row['id_card_no'], 0.0,
                    )
                stamp_total = float_round(
                    sum(employee_row['stamp'] for employee_row in employees),
                    precision_digits=2,
                )
            total = float_round(
                sum(employee_row['amount'] for employee_row in employees),
                precision_digits=2,
            )
            slice_dict = dict(meta)
            slice_dict.update({
                'debit_account_code': config.debit_account_code or ACCRUED_SALARY,
                'credit_account_code': cash_code,
                'cash_account_code': cash_code,
                'cash_by_employee': bool(config.cash_by_employee),
                'stamp_account_code': (
                    (config.stamp_account_code or '').strip() or REVENUE_STAMP
                ),
                'stamp_total': stamp_total,
                'employees': employees,
                'total': total,
            })
            slice_dict['idempotency_key'] = self._idempotency_key_layout(slice_dict)
            slice_dict['narration'] = self._narration_layout(slice_dict)
            slices.append(slice_dict)
        if separate_stamp and stamp_rows:
            slices.append(self._stamp_slice(
                payslips, payslip_run, config, stamp_rows, stamp_rule,
            ))
        # Optional: one CPV for all cash boxes + optional stamp JRV.
        # Driven by Cash net layout "One cash voucher"; off keeps splits.
        if config.one_cash_voucher:
            slices = self.consolidate_cnet_cpv_slices(slices)
        return slices

    @api.model
    def consolidate_cnet_cpv_slices(self, slices):
        """Merge Cash net CPV slices into one voucher; leave stamp JRV alone."""
        if len(slices) <= 1:
            return slices
        cpv = [s for s in slices if (s.get('location_code') or '') != 'stamp']
        stamp = [s for s in slices if (s.get('location_code') or '') == 'stamp']
        if len(cpv) <= 1:
            return slices
        first = dict(cpv[0])
        employees = []
        accounts = []
        for slice_dict in cpv:
            slice_cash = (
                slice_dict.get('cash_account_code')
                or slice_dict.get('credit_account_code')
                or ''
            ).strip()
            for emp in slice_dict.get('employees') or []:
                row = dict(emp)
                cash = (row.get('cash_account_code') or slice_cash or '').strip()
                if cash:
                    row['cash_account_code'] = cash
                    if cash not in accounts:
                        accounts.append(cash)
                employees.append(row)
        cash_code = accounts[0] if len(accounts) == 1 else ''
        if len(accounts) == 1:
            for emp in employees:
                emp.pop('cash_account_code', None)
        total = float_round(
            sum(emp.get('amount') or 0.0 for emp in employees),
            precision_digits=2,
        )
        first.update({
            'location_code': '',
            'cash_account_code': cash_code,
            'credit_account_code': cash_code,
            'employees': self._sort_employee_rows(employees),
            'total': total,
        })
        first['idempotency_key'] = self._idempotency_key_layout(first)
        first['narration'] = self._narration_layout(first)
        return [first] + stamp

    @api.model
    def _cash_code_for(self, company, config, location_code):
        mapped = self.env['zi.salary.journal.cash.map'].find_account_code(
            company, location_code,
        )
        if mapped:
            return mapped
        return (
            (company.zi_sj_cash_account_code or '').strip()
            or (config.credit_account_code or '').strip()
            or '11221000-001'
        )

    @api.model
    def _stamp_slice(self, payslips, payslip_run, config, stamp_rows, stamp_rule):
        """Own voucher: employee debit on accrued salary, credit on the stamp account."""
        meta = self._base_slice_meta(payslips, payslip_run, LAYOUT_CNET, config)
        journal = (config.stamp_journal_code or '').strip() or config.journal_code
        meta.update({
            'line_mode': 'employee_both',
            'journal_code': journal,
            'rule_code': stamp_rule,
            'location_code': 'stamp',
        })
        employees = self._employee_payload_rows(
            stamp_rows, meta['period_end'], 'Revenue stamp',
        )
        total = float_round(
            sum(row['amount'] for row in employees), precision_digits=2,
        )
        stamp_account = (config.stamp_account_code or '').strip() or REVENUE_STAMP
        slice_dict = dict(meta)
        slice_dict.update({
            'debit_account_code': config.debit_account_code or ACCRUED_SALARY,
            'credit_account_code': stamp_account,
            'cash_account_code': '',
            'stamp_account_code': stamp_account,
            'stamp_total': 0.0,
            'employees': employees,
            'total': total,
        })
        slice_dict['idempotency_key'] = self._idempotency_key_layout(slice_dict)
        slice_dict['narration'] = self._narration_layout(slice_dict)
        return slice_dict

    @api.model
    def _idempotency_key_layout(self, bucket):
        peer = bucket['peer']
        start = bucket['period_start']
        end = bucket['period_end']
        if isinstance(start, date):
            start = start.isoformat()
        if isinstance(end, date):
            end = end.isoformat()
        if bucket.get('payslip_run_id'):
            scope = 'run:%s' % bucket['payslip_run_id']
        elif bucket.get('payslip_id'):
            scope = 'slip:%s' % bucket['payslip_id']
        else:
            scope = 'adhoc'
        loc = bucket.get('location_code') or '-'
        layout = bucket.get('layout') or LAYOUT_ACCRUAL
        return '|'.join([
            peer,
            scope,
            str(start),
            str(end),
            layout,
            bucket['rule_code'],
            loc,
        ])

    @api.model
    def _narration_layout(self, bucket):
        return self._narration_salary_month(bucket)

    @api.model
    def _expense_store_code(self, work_location):
        """ERP Location No for a project expense line.

        HRMS Location Code is what the cash map uses. GDL's inventory
        location often uses a different number, written in the location
        name: Factory (GDL004) is stored as WBL001.
        """
        code = ''
        if work_location and 'location_code' in work_location._fields:
            code = (work_location.location_code or '').strip()
        if not work_location:
            return code
        found = _STORE_IN_NAME.findall(work_location.name or '')
        if found and found[-1] != code:
            return found[-1]
        return code

    @api.model
    def payload_for_slice(self, slice_dict):
        """ERP receive payload for one slice (no internal HRMS ids)."""
        layout = slice_dict.get('layout') or LAYOUT_ACCRUAL
        expense_code = ''
        if slice_dict.get('set_expense_location'):
            expense_code = (
                slice_dict.get('expense_location_code')
                or slice_dict.get('location_code')
                or ''
            )
        line_mode = slice_dict.get('line_mode') or LAYOUT_MODE.get(layout, 'accrual')
        payload = {
            'layout': layout,
            'line_mode': line_mode,
            'idempotency_key': slice_dict['idempotency_key'],
            'journal_code': slice_dict.get('journal_code') or DEFAULT_JOURNAL,
            'date': slice_dict['date'],
            'narration': slice_dict['narration'],
            'debit_account_code': slice_dict['debit_account_code'],
            'credit_account_code': slice_dict.get('credit_account_code') or '',
            'set_expense_location': bool(slice_dict.get('set_expense_location')),
            'expense_location_code': expense_code,
            'cash_account_code': slice_dict.get('cash_account_code') or '',
            'stamp_account_code': slice_dict.get('stamp_account_code') or REVENUE_STAMP,
            'stamp_total': slice_dict.get('stamp_total') or 0.0,
            'stamp_in_amounts': bool(slice_dict.get('stamp_in_amounts')),
            'cash_by_employee': bool(slice_dict.get('cash_by_employee')),
            'reverse': bool(slice_dict.get('is_reverse')),
            'employees': [],
        }
        for row in self._sort_employee_rows(slice_dict.get('employees') or []):
            employee = {
                'id_card_no': row['id_card_no'],
                'amount': row['amount'],
                'label': row['label'],
                'employee_sequence': row.get('employee_sequence', 0) or 0,
            }
            if line_mode == 'cnet' and row.get('cash_account_code'):
                employee['cash_account_code'] = row['cash_account_code']
            payload['employees'].append(employee)
        if line_mode == LINE_MODE_ACCRUAL_CONSOLIDATED and slice_dict.get('debits'):
            payload['debits'] = [
                {
                    'debit_account_code': row['debit_account_code'],
                    'amount': row['amount'],
                    'set_expense_location': bool(row.get('set_expense_location')),
                    'expense_location_code': row.get('expense_location_code') or '',
                    'narration': row.get('narration') or '',
                    'employees': [
                        {
                            'id_card_no': emp['id_card_no'],
                            'amount': emp['amount'],
                            'label': emp['label'],
                            'employee_sequence': emp.get('employee_sequence', 0) or 0,
                        }
                        for emp in self._sort_employee_rows(row.get('employees') or [])
                    ],
                }
                for row in slice_dict['debits']
            ]
        return payload

    # -------------------------------------------------------------- send job
    @api.model
    def enqueue_slices(self, slices, user=None):
        """Enqueue one job per slice; outcomes land on package entries."""
        jobs = []
        Entry = self.env['zi.salary.journal.entry']
        for slice_dict in slices:
            entry = Entry.browse(slice_dict.get('entry_id') or 0).exists()
            if entry:
                entry.write({
                    'send_outcome': 'pending',
                    'erp_move_name': False,
                    'send_message': False,
                })
            delayed = self.with_delay(
                channel='root.payroll',
                identity_key='zi.sj:%s' % slice_dict['idempotency_key'],
                description=slice_dict.get('narration') or 'Salary journal slice',
            ).job_send_slice(slice_dict, entry.id if entry else False)
            jobs.append(delayed)
        return jobs

    @api.model
    def enqueue_package_entries(self, package, entries, user=None):
        """Enqueue frozen package entries (approved Send path)."""
        slices = [entry.to_slice_dict() for entry in entries]
        return self.enqueue_slices(slices, user=user)

    @api.model
    def job_send_slice(self, slice_dict, entry_id=False):
        """queue_job entry: push one slice, write outcome on the package entry."""
        Entry = self.env['zi.salary.journal.entry']
        entry = Entry.browse(entry_id).exists() if entry_id else Entry.browse()
        payload = self.payload_for_slice(slice_dict)
        peer = slice_dict.get('peer')
        try:
            result = self.env['s2s.bridge'].call(
                peer,
                SALARY_JOURNAL_PATH,
                payload,
                timeout=SEND_TIMEOUT,
            )
        except S2SPeerError as exc:
            message = str(exc)
            if entry:
                entry.write({
                    'send_outcome': 'failed',
                    'send_message': message,
                })
            self._notify_slice_outcome(entry, 'failed', message=message)
            return {'outcome': 'failed', 'message': message}
        except Exception as exc:
            _logger.warning(
                'Salary journal send failed (%s)', exc.__class__.__name__,
            )
            message = _('Salary journal send failed.')
            if entry:
                entry.write({'send_outcome': 'failed', 'send_message': message})
            self._notify_slice_outcome(entry, 'failed', message=message)
            return {'outcome': 'failed', 'message': message}

        outcome = (result or {}).get('outcome') or 'created'
        move_name = (result or {}).get('move_name') or ''
        if outcome not in ('created', 'already_exists', 'failed'):
            outcome = 'created'
        message = (result or {}).get('message') or ''
        if entry:
            entry.write({
                'send_outcome': outcome,
                'erp_move_name': move_name,
                'send_message': message,
            })
            if outcome in ('created', 'already_exists') and entry.package_id:
                entry.package_id.mark_sent_if_success()
                self._recheck_package_after_commit(entry.package_id.id)
        self._notify_slice_outcome(
            entry, outcome, message=message, move_name=move_name,
        )
        return {
            'outcome': outcome,
            'move_name': move_name,
            'move_id': (result or {}).get('move_id'),
        }

    @api.model
    def _recheck_package_after_commit(self, package_id):
        """Set the package state again once this job has committed.

        Jobs of one package can overlap. A job only sees outcomes committed
        before its transaction started, so the last job can count a sibling
        as pending and leave the package on Partial Sent.
        """
        dbname = self.env.cr.dbname
        uid = self.env.uid
        context = dict(self.env.context)

        @self.env.cr.postcommit.add
        def recheck():
            for attempt in range(3):
                try:
                    with Registry(dbname).cursor() as cr:
                        env = api.Environment(cr, uid, context)
                        env['zi.salary.journal.package'].browse(
                            package_id
                        ).exists().mark_sent_if_success()
                    return
                except Exception as exc:
                    if (isinstance(exc, OperationalError)
                            and exc.pgcode in PG_CONCURRENCY_ERRORS_TO_RETRY
                            and attempt < 2):
                        continue
                    _logger.warning(
                        'Salary journal package %s state re-check failed (%s)',
                        package_id, exc.__class__.__name__,
                    )
                    return

    @api.model
    def _toast_label(self, entry):
        """Short name for a toast. The full narration stays on the package."""
        if not entry:
            return _('Salary journal')
        if entry.location_code:
            return entry.location_code
        if entry.structure_id:
            return entry.structure_id.name
        return entry.rule_code or _('Salary journal')

    @api.model
    def _notify_slice_outcome(self, entry, outcome, message='', move_name=''):
        """Toast the user who queued this slice. One notice per slice."""
        partner = self.env.user.partner_id
        if not partner:
            return
        label = self._toast_label(entry)
        if outcome == 'failed':
            title = _('Salary journal failed')
            body = _('%s failed. Download failed rows for what to do.') % label
            toast_type = 'danger'
        elif outcome == 'already_exists':
            title = _('Salary journal')
            body = _('Already on WBL: %s') % label
            toast_type = 'warning'
        else:
            title = _('Salary journal')
            if move_name:
                body = _('Created %s (%s)') % (move_name, label)
            else:
                body = _('Created on WBL: %s') % label
            toast_type = 'success'
        try:
            self.env['bus.bus']._sendone(partner, 'simple_notification', {
                'title': title,
                'message': body,
                'type': toast_type,
                'sticky': False,
                'autocloseDelay': 5000,
            })
        except Exception:
            _logger.warning(
                'Salary journal outcome toast failed (%s)',
                outcome,
                exc_info=True,
            )

    @api.model
    def advisory_je_names(self, payslips=None, payslip_run=None):
        """ERP JE names from package entries for cancel/reset advisory."""
        Package = self.env['zi.salary.journal.package']
        domain = [('erp_move_name', '!=', False)]
        if payslip_run:
            packages = Package.search([('payslip_run_id', '=', payslip_run.id)])
            domain = [('package_id', 'in', packages.ids), ('erp_move_name', '!=', False)]
        elif payslips:
            packages = Package.search([
                '|',
                ('payslip_id', 'in', payslips.ids),
                ('payslip_run_id', 'in', payslips.mapped('payslip_run_id').ids),
            ])
            domain = [('package_id', 'in', packages.ids), ('erp_move_name', '!=', False)]
        else:
            return []
        names = []
        seen = set()
        for row in self.env['zi.salary.journal.entry'].search(domain, order='id desc'):
            name = (row.erp_move_name or '').strip()
            if name and name not in seen:
                seen.add(name)
                names.append(name)
        return names

    # --------------------------------------------------------------- helpers
    @api.model
    def _period_label(self, payslips=None, payslip_run=None):
        """Human period name from date.range on the batch/payslip, if set."""
        run = payslip_run
        if not run and payslips is not None:
            runs = payslips.mapped('payslip_run_id')
            if len(runs) == 1 and runs:
                run = runs
        if run and 'period_id' in run._fields and run.period_id:
            name = (run.period_id.name or '').strip()
            if name:
                return name
        if payslips is not None and len(payslips) == 1:
            slip = payslips
            if 'period_id' in slip._fields and slip.period_id:
                name = (slip.period_id.name or '').strip()
                if name:
                    return name
        return ''

    @api.model
    def _period_meta(self, payslips, payslip_run=None):
        if payslip_run:
            start = payslip_run.date_start
            end = payslip_run.date_end
            return start, end, payslip_run.name, payslip_run.id, False
        if len(payslips) == 1 and not payslips.payslip_run_id:
            slip = payslips
            label = slip.number or slip.name or 'payslip-%s' % slip.id
            return slip.date_from, slip.date_to, label, False, slip.id
        runs = payslips.mapped('payslip_run_id')
        if len(runs) == 1 and runs:
            return self._period_meta(payslips, payslip_run=runs)
        start = min(payslips.mapped('date_from'))
        end = max(payslips.mapped('date_to'))
        return start, end, 'payslips', False, False

    @api.model
    def _salary_caption(self, bucket):
        """Payroll period caption (same as slice narration)."""
        return self._narration_salary_month(bucket)

    @api.model
    def _narration_salary_month(self, bucket):
        """Salary for the month of {MONTH} - {YEAR}"""
        period_end = None
        if isinstance(bucket, dict):
            period_end = bucket.get('period_end')
        else:
            period_end = bucket
        if isinstance(period_end, str):
            period_end = date.fromisoformat(period_end[:10])
        if not period_end:
            period_start = bucket.get('period_start') if isinstance(bucket, dict) else None
            if isinstance(period_start, str):
                period_start = date.fromisoformat(period_start[:10])
            period_end = period_start
        if not period_end:
            return 'Salary for the month of -'
        return 'Salary for the month of %s - %s' % (
            period_end.strftime('%B'),
            period_end.strftime('%Y'),
        )

    @api.model
    def _idempotency_key(self, bucket):
        peer = bucket['peer']
        start = bucket['period_start']
        end = bucket['period_end']
        if isinstance(start, date):
            start = start.isoformat()
        if isinstance(end, date):
            end = end.isoformat()
        if bucket.get('payslip_run_id'):
            scope = 'run:%s' % bucket['payslip_run_id']
        elif bucket.get('payslip_id'):
            scope = 'slip:%s' % bucket['payslip_id']
        else:
            scope = 'adhoc'
        loc = bucket.get('location_code') or '-'
        parts = [
            peer,
            scope,
            str(start),
            str(end),
            bucket['rule_code'],
            'struct:%s' % bucket['structure_id'],
            loc,
        ]
        # Department rows share the structure key. Append the department
        # only when it is set so structure-default keys stay unchanged.
        if bucket.get('department_id'):
            parts.append('dept:%s' % bucket['department_id'])
        if bucket.get('employee_id'):
            parts.append('emp:%s' % bucket['employee_id'])
        return '|'.join(parts)

    @api.model
    def _narration(self, bucket):
        return self._narration_salary_month(bucket)

    @api.model
    def _employee_label(self, period_end):
        if not period_end:
            return 'Salary accrued'
        if isinstance(period_end, str):
            period_end = date.fromisoformat(period_end[:10])
        return 'Salary accrued %s' % period_end.strftime('%b-%y')

    @api.model
    def _journal_date(self, period_end):
        if isinstance(period_end, str):
            period_end = date.fromisoformat(period_end[:10])
        # Live WBL Accrual JRVs use calendar month-end of the period month.
        return period_end + relativedelta(day=31)
