# -*- coding: utf-8 -*-
import base64
import io
import re

from odoo import _, models
from odoo.exceptions import UserError

from .failed_rows import expand_failure

try:
    import xlsxwriter
except ImportError:
    xlsxwriter = None

_COLUMNS = (
    'Package',
    'Journal entry',
    'Location code',
    'Employee ID',
    'Employee name',
    'Problem',
    'What to do',
)


class ZiSalaryJournalPackageFailedExport(models.Model):
    _inherit = 'zi.salary.journal.package'

    def action_download_failed_xlsx(self):
        self.ensure_one()
        content, filename = self._failed_xlsx()
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'datas': base64.b64encode(content),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': (
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            ),
        })
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    def _failed_xlsx(self):
        if xlsxwriter is None:
            raise UserError(_('Python package xlsxwriter is required to build the file.'))
        rows = self._failed_instruction_rows()
        if not rows:
            raise UserError(_('This package has no failed journal entries.'))
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Failed')
        header = workbook.add_format({'bold': True, 'bg_color': '#D9E2F3', 'text_wrap': True})
        wrap = workbook.add_format({'text_wrap': True, 'valign': 'top'})
        for col, title in enumerate(_COLUMNS):
            sheet.write(0, col, title, header)
        for row_index, row in enumerate(rows, start=1):
            values = [
                row['package'],
                row['journal_entry'],
                row['location_code'],
                row['employee_id'],
                row['employee_name'],
                row['problem'],
                row['what_to_do'],
            ]
            for col, value in enumerate(values):
                sheet.write(row_index, col, value or '', wrap)
        sheet.set_column(0, 1, 36)
        sheet.set_column(2, 3, 16)
        sheet.set_column(4, 5, 32)
        sheet.set_column(6, 6, 72)
        sheet.freeze_panes(1, 0)
        sheet.autofilter(0, 0, len(rows), len(_COLUMNS) - 1)
        workbook.close()
        label = re.sub(r'[^A-Za-z0-9._-]+', '_', self.display_name or 'package').strip('_')
        filename = 'salary_journal_failed_%s.xlsx' % (label or 'package')
        return output.getvalue(), filename

    def _failed_instruction_rows(self):
        self.ensure_one()
        failed = self.entry_ids.filtered(lambda entry: entry.send_outcome == 'failed')
        cards = []
        parsed = []
        for entry in failed:
            location = entry.location_code or ''
            pieces = expand_failure(entry.send_message or '', location)
            structure = entry.structure_id.name if entry.structure_id else ''
            journal_entry = entry.narration or structure or entry.rule_code or ''
            for piece in pieces:
                parsed.append((entry, journal_entry, location, piece))
                if piece.get('employee_id'):
                    cards.append(piece['employee_id'])
        info = self._employee_info_by_card(cards)
        rows = []
        package_name = self.display_name or ''
        for _entry, journal_entry, location, piece in parsed:
            card = piece.get('employee_id') or ''
            employee = info.get(card) or {}
            rows.append({
                'package': package_name,
                'journal_entry': journal_entry,
                'location_code': location,
                'employee_id': card,
                'employee_name': employee.get('name') or '',
                'problem': piece.get('problem') or '',
                'what_to_do': self._instruction_for_employee(
                    piece.get('what_to_do') or '',
                    piece.get('problem') or '',
                    employee,
                ),
            })
        return rows

    def _instruction_for_employee(self, instruction, problem, employee):
        if 'Job Location' not in (problem or '') or not employee:
            return instruction
        code = employee.get('location_code') or ''
        if code:
            return (
                '%s On HRMS this employee\'s Work Location Location Code is %s. '
                'Sync can set Job Location only when Location No %s is on '
                'exactly one WBL location.'
            ) % (instruction, code, code)
        return (
            '%s On HRMS this employee\'s Work Location has no Location Code. '
            'Set that code, then sync.'
        ) % instruction

    def _employee_info_by_card(self, cards):
        cards = [card for card in cards if card]
        if not cards:
            return {}
        employees = self.env['hr.employee'].with_context(active_test=False).search([
            ('identification_id', 'in', cards),
            ('company_id', '=', self.company_id.id),
        ])
        info = {}
        for employee in employees:
            card = (employee.identification_id or '').strip()
            if not card or card in info:
                continue
            location = employee.work_location_id
            code = ''
            if location and 'location_code' in location._fields:
                code = (location.location_code or '').strip()
            info[card] = {
                'name': employee.name or '',
                'location_code': code,
            }
        return info
