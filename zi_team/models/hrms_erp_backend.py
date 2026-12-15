# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError

import secrets


BACKEND_CODES = [
    ('ael', 'AEL'),
    ('wbl', 'WBL'),
    ('gdl', 'GDL'),
]

MAPPING_FIELDS = {
    'ael': 'ael_user_id',
    'wbl': 'wbl_user_id',
    'gdl': 'gdl_user_id',
}


class HrmsErpBackend(models.Model):
    _name = 'hrms.erp.backend'
    _description = 'Company ERP backend (AEL / WBL / GDL)'
    _order = 'sequence, id'

    name = fields.Char(required=True)
    code = fields.Selection(BACKEND_CODES, required=True, index=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company',
        string='HRMS company',
        help='User must have this company allowed in HRMS to pick this ERP.',
    )
    base_url = fields.Char(
        string='Public base URL',
        help='URL the mobile app uses to call this Odoo 13 instance, e.g. https://ael.example.com',
    )
    jwt_secret = fields.Char(
        string='HMAC JWT secret',
        groups='base.group_system',
        copy=False,
        help='Must match Settings → ZI Team → JWT secret on that Odoo 13 instance. '
             'Never put this in the mobile app.',
    )
    jwt_ttl_seconds = fields.Integer(
        string='JWT lifetime (seconds)',
        default=900,
        help='Default 15 minutes. App refreshes via HRMS; the ERP does not refresh.',
    )

    _sql_constraints = [
        ('code_uniq', 'unique(code)', 'Each backend code can only appear once.'),
    ]

    @api.constrains('jwt_ttl_seconds')
    def _check_ttl(self):
        for rec in self:
            if rec.jwt_ttl_seconds < 60 or rec.jwt_ttl_seconds > 3600:
                raise ValidationError('JWT lifetime must be between 60 and 3600 seconds.')

    def action_generate_jwt_secret(self):
        self.ensure_one()
        self.jwt_secret = secrets.token_urlsafe(48)
        return True

    def mapping_field(self):
        self.ensure_one()
        return MAPPING_FIELDS[self.code]

    def mapped_user_id_for(self, user):
        self.ensure_one()
        field_name = self.mapping_field()
        return int(user[field_name] or 0)

    @api.model
    def list_allowed_for_user(self, user):
        """Allowed ERPs for the company picker (same shape as /api/v4/erp/backends).

        Requires HRMS company allowed and a non-zero mapped ``*_user_id``.
        """
        if not user:
            return []
        companies = user.company_id | user.company_ids
        rows = []
        for backend in self.search([('active', '=', True)]):
            act_as = backend.mapped_user_id_for(user)
            company_ok = (not backend.company_id) or (backend.company_id in companies)
            if not (company_ok and act_as):
                continue
            rows.append({
                'code': backend.code,
                'name': backend.name,
                'base_url': backend.base_url or '',
                'user_id': act_as,
                'act_as': act_as,
            })
        return rows
