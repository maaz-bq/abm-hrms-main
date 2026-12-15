# -*- coding: utf-8 -*-
import base64
import io
from datetime import datetime

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models.import_template import IMPORT_COLUMNS, REASON_COLUMN

try:
    import xlsxwriter
except ImportError:  # pragma: no cover
    xlsxwriter = None


class ZiEmployeeSyncWizard(models.TransientModel):
    _name = 'zi.employee.sync.send.wizard'
    _description = 'Sync employees to company ERP'

    def _domain_company_ids(self):
        ids = self.env['zi.employee.sync.send'].syncable_companies().ids
        return [('id', 'in', ids)] if ids else [('id', '=', False)]

    company_ids = fields.Many2many(
        'res.company',
        string='Companies',
        required=True,
        domain=_domain_company_ids,
        help=(
            'Only companies with S2S Instance set and an active outbound '
            'peer (and not this database) are listed.'
        ),
    )
    state = fields.Selection(
        [('choose', 'Choose'), ('done', 'Done')],
        default='choose',
        required=True,
    )
    created_count = fields.Integer(readonly=True)
    updated_count = fields.Integer(readonly=True)
    skipped_count = fields.Integer(readonly=True)
    unmatched_count = fields.Integer(readonly=True)
    failed_count = fields.Integer(readonly=True)
    summary_text = fields.Text(readonly=True)
    xlsx_file = fields.Binary(string='Failed rows (XLSX)', readonly=True)
    xlsx_filename = fields.Char(readonly=True)

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        companies = self.env['zi.employee.sync.send'].syncable_companies()
        if 'company_ids' in fields_list and companies:
            values['company_ids'] = [(6, 0, companies.ids)]
        return values

    def action_sync(self):
        self.ensure_one()
        if not self.company_ids:
            raise UserError(_('Select at least one company.'))
        allowed = self.env['zi.employee.sync.send'].syncable_companies()
        invalid = self.company_ids - allowed
        if invalid:
            raise UserError(_(
                'These companies cannot be synced (need S2S Instance and '
                'an active outbound peer, and must not be this database): %s'
            ) % ', '.join(invalid.mapped('name')))
        summary = self.env['zi.employee.sync.send']._sync_all(company_ids=self.company_ids)
        failed = summary.get('failed') or []
        created = summary.get('created') or 0
        updated = summary.get('updated') or 0
        skipped = summary.get('skipped') or 0
        unmatched = summary.get('unmatched_location') or 0
        message = _(
            'Created %(created)s. Updated Job Location or Address %(updated)s. '
            'Already on the ERP %(skipped)s. '
            'Location code not matched %(unmatched)s. Failed %(failed)s.'
        ) % {
            'created': created,
            'updated': updated,
            'skipped': skipped,
            'unmatched': unmatched,
            'failed': len(failed),
        }
        if not failed:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Employee sync'),
                    'message': message,
                    'type': 'success',
                    'sticky': False,
                    'next': {'type': 'ir.actions.act_window_close'},
                },
            }
        content, filename = self._build_xlsx(failed)
        self.write({
            'state': 'done',
            'created_count': created,
            'updated_count': updated,
            'skipped_count': skipped,
            'unmatched_count': unmatched,
            'failed_count': len(failed),
            'summary_text': message,
            'xlsx_file': content,
            'xlsx_filename': filename,
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    @api.model
    def _build_xlsx(self, failed_rows):
        if xlsxwriter is None:
            raise UserError(_('Python package xlsxwriter is required to build the file.'))
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Failed')
        headers = [header for header, _key in IMPORT_COLUMNS] + [REASON_COLUMN]
        for col, header in enumerate(headers):
            sheet.write(0, col, header)
        for row_index, row in enumerate(failed_rows, start=1):
            for col, (_header, key) in enumerate(IMPORT_COLUMNS):
                value = row.get(key) or ''
                sheet.write(row_index, col, value)
            sheet.write(row_index, len(IMPORT_COLUMNS), row.get('reason') or '')
        workbook.close()
        stamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        filename = 'employee_sync_failed_%s.xlsx' % stamp
        return base64.b64encode(output.getvalue()), filename
