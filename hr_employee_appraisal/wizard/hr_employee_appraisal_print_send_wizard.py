# -*- coding: utf-8 -*-

import base64
from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class HrEmployeeAppraisalPrintSendWizard(models.TransientModel):
    _name = 'hr.employee.appraisal.print.send.wizard'
    _description = 'Print & Send Employee Appraisal Wizard'

    appraisal_id = fields.Many2one(
        'hr.employee.appraisal',
        string='Appraisal',
        required=True,
        default=lambda self: self.env.context.get('active_id'),
    )
    mail_template_id = fields.Many2one(
        'mail.template',
        string='Email Template',
        domain="[('model', '=', 'hr.employee.appraisal.line')]",
        required=False,
        default=lambda self: self.env.ref('hr_employee_appraisal.email_template_appraisal_line', raise_if_not_found=False),
        help="Email template to use when sending emails to employees.",
    )
    line_report_id = fields.Many2one(
        'ir.actions.report',
        string='PDF Template (for Email)',
        domain="[('model', '=', 'hr.employee.appraisal.line'), ('report_type', '=', 'qweb-pdf')]",
        required=False,
        default=lambda self: self.env.ref('hr_employee_appraisal.action_report_appraisal_line', raise_if_not_found=False),
        help="PDF report template to attach to emails (one PDF per employee).",
    )
    preview_html = fields.Html(
        string='Email Preview',
        compute='_compute_preview_html',
        readonly=True,
    )
    has_bulk_report = fields.Boolean(
        string='Has Bulk Report',
        compute='_compute_has_bulk_report',
        readonly=True,
    )

    @api.depends('mail_template_id', 'appraisal_id', 'appraisal_id.contract_line_ids')
    def _compute_preview_html(self):
        """Compute email preview using first line as sample"""
        for wizard in self:
            if not wizard.mail_template_id or not wizard.appraisal_id or not wizard.appraisal_id.contract_line_ids:
                wizard.preview_html = False
                continue

            # Use first line as sample for preview
            sample_line = wizard.appraisal_id.contract_line_ids[0]
            try:
                rendered = wizard.mail_template_id._render_field(
                    'body_html',
                    [sample_line.id],
                    compute_lang=True,
                )
                wizard.preview_html = rendered.get(sample_line.id, '')
            except Exception:
                wizard.preview_html = _('Error rendering preview. Please check template.')

    @api.depends('appraisal_id')
    def _compute_has_bulk_report(self):
        """Check if bulk report exists for the appraisal model"""
        for wizard in self:
            bulk_report = self.env['ir.actions.report'].search([
                ('model', '=', 'hr.employee.appraisal'),
                ('report_type', '=', 'qweb-pdf'),
            ], limit=1)
            wizard.has_bulk_report = bool(bulk_report)

    def action_send(self):
        """Send emails to all employees (one email per line, scheduled +1 minute)"""
        self.ensure_one()
        if not self.mail_template_id:
            raise UserError(_('Please select an email template.'))

        appraisal = self.appraisal_id
        if not appraisal.contract_line_ids:
            raise UserError(_('No contract lines found in this appraisal.'))

        Mail = self.env['mail.mail']
        scheduled_date = fields.Datetime.now() + timedelta(minutes=1)
        sent_count = 0
        skipped_count = 0

        for line in appraisal.contract_line_ids:
            employee = line.employee_id
            email_to = employee.work_email

            if not email_to:
                line.message_post(
                    body=_('Skipped: Employee %s has no work email address.') % employee.name
                )
                skipped_count += 1
                continue

            # Company for this line (PDF, attachment, mail: use line/appraisal company in multi-company).
            company = line.company_id or appraisal.company_id

            # Generate PDF for this line (optional - only if PDF template is selected)
            attachment = None
            if self.line_report_id:
                try:
                    Report = self.env['ir.actions.report']
                    if company:
                        Report = Report.with_company(company)
                    pdf_content, _format = Report._render_qweb_pdf(
                        self.line_report_id.report_name,
                        res_ids=[line.id]
                    )
                    if not pdf_content:
                        raise ValueError('PDF generation returned empty content')

                    # Create attachment for the PDF (company_id = line's company for Attachments tab / rules)
                    attachment = self.env['ir.attachment'].create({
                        'name': '%s - %s.pdf' % (appraisal.name, employee.name),
                        'type': 'binary',
                        'datas': base64.b64encode(pdf_content),
                        'res_model': 'hr.employee.appraisal.line',
                        'res_id': line.id,
                        'mimetype': 'application/pdf',
                        'company_id': company.id if company else False,
                    })
                except Exception as e:
                    line.message_post(
                        body=_('Error generating PDF: %s') % str(e)
                    )
                    # Continue without PDF attachment if PDF generation fails

            # Generate email from template and create mail.mail with scheduled_date
            email_values = {
                'email_to': email_to,
                'scheduled_date': scheduled_date,
                'record_company_id': company.id if company else False,
            }
            
            # Add attachment if PDF was generated
            if attachment:
                email_values['attachment_ids'] = [(4, attachment.id)]
            
            try:
                # Use send_mail with email_values to set scheduled_date
                # force_send=False means it will be queued
                mail = self.mail_template_id.send_mail(
                    line.id,
                    force_send=False,
                    email_values=email_values
                )
                # send_mail returns mail.mail id, so browse it
                mail = Mail.browse(mail)
            except Exception as e:
                line.message_post(
                    body=_('Error creating email: %s') % str(e)
                )
                skipped_count += 1
                continue

            # Log in line chatter
            log_message = _('Email queued to %s using template "%s" (scheduled in 1 minute).') % (
                email_to,
                self.mail_template_id.name
            )
            if attachment:
                line.message_post(
                    body=log_message,
                    attachment_ids=[attachment.id],
                )
            else:
                line.message_post(body=log_message)
            sent_count += 1

        # Post summary to appraisal chatter and close wizard
        message = _('Processed %d emails (queued), %d skipped.') % (sent_count, skipped_count)
        appraisal.message_post(body=message)
        return {'type': 'ir.actions.act_window_close'}

    def action_print(self):
        """Print bulk PDF (one page per employee). Attach to appraisal chatter and close wizard."""
        self.ensure_one()
        appraisal = self.appraisal_id

        # Find the bulk report (on hr.employee.appraisal model)
        bulk_report = self.env['ir.actions.report'].search([
            ('model', '=', 'hr.employee.appraisal'),
            ('report_type', '=', 'qweb-pdf'),
        ], limit=1)

        if not bulk_report:
            raise UserError(_('Bulk print report not found. Please create a report for model "hr.employee.appraisal".'))

        # Generate PDF
        try:
            pdf_content, _format = self.env['ir.actions.report']._render_qweb_pdf(
                bulk_report.report_name,
                res_ids=[appraisal.id]
            )
            if not pdf_content:
                raise ValueError('PDF generation returned empty content')
        except Exception as e:
            error_msg = _('Error generating PDF: %s') % str(e)
            appraisal.message_post(body=error_msg)
            raise UserError(error_msg)

        # Attach PDF to appraisal chatter and close wizard
        attachment = self.env['ir.attachment'].create({
            'name': '%s.pdf' % appraisal.name,
            'type': 'binary',
            'datas': base64.b64encode(pdf_content),
            'res_model': 'hr.employee.appraisal',
            'res_id': appraisal.id,
            'mimetype': 'application/pdf',
            'company_id': appraisal.company_id.id if appraisal.company_id else False,
        })
        appraisal.message_post(
            body=_('Bulk appraisal report printed.'),
            attachment_ids=[attachment.id],
        )
        return {'type': 'ir.actions.act_window_close'}
