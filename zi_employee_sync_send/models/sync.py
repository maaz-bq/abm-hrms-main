# -*- coding: utf-8 -*-
import logging

from odoo import _, api, models
from odoo.exceptions import UserError

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerError

_logger = logging.getLogger(__name__)

CHUNK_SIZE = 200
SYNC_PATH = '/zi/employee_sync'
SYNC_TIMEOUT = 120

_OPTIONAL_EMPLOYEE_FIELDS = (
    'work_email',
    'device_user_id',
    'initial_employment_date',
)


class ZiEmployeeSync(models.AbstractModel):
    """Push employees from HRMS to company ERPs.

    New Employee IDs are created. An ID already on the ERP is left as-is
    except Job Location and private Address, which are written when set.
    """

    _name = 'zi.employee.sync.send'
    _description = 'ZI employee sync send'

    @api.model
    def cron_sync(self):
        summary = self._sync_all()
        _logger.info(
            'ZI employee sync finished created=%s updated=%s skipped=%s '
            'unmatched_location=%s failed=%s',
            summary['created'],
            summary['updated'],
            summary['skipped'],
            summary['unmatched_location'],
            len(summary.get('failed') or []),
        )
        return True

    @api.model
    def syncable_companies(self):
        """Companies whose S2S instance has an active outbound and is not this DB."""
        own_code = self.env['s2s.bridge']._own_instance_code(required=False)
        companies = self.env['res.company'].search([
            ('s2s_instance_id', '!=', False),
        ])
        if not companies:
            return companies
        outbound = self.env['s2s.outbound'].search([('active', '=', True)])
        outbound_instance_ids = set(outbound.mapped('instance_id').ids)
        return companies.filtered(
            lambda company: (
                company.s2s_instance_id.id in outbound_instance_ids
                and company.s2s_instance_id.code != own_code
            )
        )

    @api.model
    def _sync_all(self, company_ids=None):
        """Push eligible employees. Nothing about the body is logged."""
        summary = {
            'created': 0,
            'updated': 0,
            'skipped': 0,
            'unmatched_location': 0,
            'failed': [],
        }
        companies = self.syncable_companies()
        if company_ids is not None:
            allowed = set(
                company_ids.ids if hasattr(company_ids, 'ids') else list(company_ids)
            )
            companies = companies.filtered(lambda company: company.id in allowed)
        if not companies:
            return summary
        company_to_peer = {
            company.id: company.s2s_instance_id.code for company in companies
        }
        read_fields = [
            'name',
            'identification_id',
            'company_id',
            'work_location_id',
        ]
        Employee = self.env['hr.employee']
        for name in _OPTIONAL_EMPLOYEE_FIELDS:
            if name in Employee._fields:
                read_fields.append(name)
        employees = Employee.with_context(active_test=False).search_read(
            [
                ('identification_id', '!=', False),
                ('company_id', 'in', list(company_to_peer)),
            ],
            read_fields + ['active'],
            order='active desc, id',
        )
        location_meta = self._location_meta(employees)
        address_by_employee = self._address_by_employee(employees)
        contact_by_employee = self._contact_by_employee(employees)
        batches = {}
        seen = set()
        for employee in employees:
            card = (employee.get('identification_id') or '').strip()
            name = (employee.get('name') or '').strip()
            company = employee.get('company_id')
            company_id = company[0] if company else False
            peer = company_to_peer.get(company_id)
            if not card or not name or not peer:
                continue
            key = (peer, card)
            if key in seen:
                continue
            seen.add(key)
            item = {
                'name': name,
                'id_card_no': card,
                'active': bool(employee.get('active')),
            }
            mobile = self._usable_work_mobile(
                contact_by_employee.get(employee.get('id')) or ''
            )
            email = self._usable_work_email(employee.get('work_email') or '')
            if mobile:
                item['mobile_phone'] = mobile
            if email:
                item['work_email'] = email
            device = (employee.get('device_user_id') or '').strip()
            if device:
                item['device_user_id'] = device
            join_date = employee.get('initial_employment_date')
            if join_date:
                item['initial_employment_date'] = str(join_date)
            location = employee.get('work_location_id')
            if location:
                meta = location_meta.get(location[0]) or {}
                if meta.get('code'):
                    item['location_code'] = meta['code']
                if meta.get('name'):
                    item['work_location_name'] = meta['name']
            address = address_by_employee.get(employee.get('id'))
            if address:
                item['address'] = address
            batches.setdefault(peer, []).append(item)
        bridge = self.env['s2s.bridge']
        for peer, items in batches.items():
            for start in range(0, len(items), CHUNK_SIZE):
                chunk = items[start:start + CHUNK_SIZE]
                try:
                    result = bridge.call(
                        peer,
                        SYNC_PATH,
                        {'employees': chunk},
                        timeout=SYNC_TIMEOUT,
                    )
                except S2SPeerError as exc:
                    message = exc.args[0] if exc.args else str(exc)
                    if not isinstance(message, str):
                        message = str(message)
                    raise UserError(message) from None
                if not isinstance(result, dict):
                    raise UserError(_('Company ERP %(peer)s returned an unexpected result.') % {
                        'peer': peer,
                    })
                summary['created'] += int(result.get('created') or 0)
                summary['updated'] += int(result.get('updated') or 0)
                summary['skipped'] += int(result.get('skipped') or 0)
                summary['unmatched_location'] += int(result.get('unmatched_location') or 0)
                for row in result.get('failed') or []:
                    if not isinstance(row, dict):
                        continue
                    failed_row = dict(row)
                    failed_row['peer'] = peer
                    summary['failed'].append(failed_row)
        return summary

    @api.model
    def _normalize_work_mobile(self, value):
        """HRMS contact_no → ERP Work Mobile.

        A 10-digit number that starts with 1 gets a leading 0
        (1712345678 becomes 01712345678). Blank stays blank. Anything else is
        sent as-is so the company ERP can report a format error.
        """
        mobile = ''.join(str(value or '').split())
        if len(mobile) == 10 and mobile.startswith('1') and mobile.isdigit():
            return '0' + mobile
        return mobile

    @api.model
    def _usable_work_mobile(self, value):
        """01 plus 11 digits after the leading-zero fix. Anything else is blank."""
        mobile = self._normalize_work_mobile(value)
        if mobile.startswith('01') and len(mobile) == 11 and mobile.isdigit():
            return mobile
        return ''

    @api.model
    def _usable_work_email(self, value):
        """A usable address only. Anything else is blank so create can proceed."""
        email = (value or '').strip()
        if '@' in email and '.' in email.split('@')[-1]:
            return email
        return ''

    @api.model
    def _contact_by_employee(self, employees):
        """Work Mobile comes from hr.employee.contact_no, which is HR-only."""
        Employee = self.env['hr.employee']
        if 'contact_no' not in Employee._fields or not employees:
            return {}
        rows = Employee.sudo().search_read(
            [('id', 'in', [row['id'] for row in employees])],
            ['contact_no'],
        )
        return {row['id']: row.get('contact_no') or '' for row in rows}

    @api.model
    def _location_meta(self, employees):
        location_ids = []
        for employee in employees:
            location = employee.get('work_location_id')
            if location:
                location_ids.append(location[0])
        if not location_ids:
            return {}
        rows = self.env['hr.work.location'].search_read(
            [('id', 'in', location_ids)],
            ['location_code', 'name'],
        )
        meta = {}
        for row in rows:
            code = (row.get('location_code') or '').strip()
            name = (row.get('name') or '').strip()
            meta[row['id']] = {'code': code, 'name': name}
        return meta

    @api.model
    def _address_by_employee(self, employees):
        """Private address on HRMS, sent only when at least one part is set.

        These fields are restricted to HR users, so the read is sudo. The
        payload is still not logged.
        """
        Employee = self.env['hr.employee']
        direct = (
            ('private_street', 'street'),
            ('private_street2', 'street2'),
            ('private_city', 'city'),
            ('private_zip', 'zip'),
            ('private_phone', 'phone'),
            ('private_email', 'email'),
        )
        fields = [name for name, _key in direct if name in Employee._fields]
        if 'private_state_id' in Employee._fields:
            fields.append('private_state_id')
        if 'private_country_id' in Employee._fields:
            fields.append('private_country_id')
        ids = [employee['id'] for employee in employees if employee.get('id')]
        if not ids or not fields:
            return {}
        rows = Employee.sudo().search_read([('id', 'in', ids)], ['id'] + fields)
        country_ids = []
        for row in rows:
            country = row.get('private_country_id')
            if country:
                country_ids.append(country[0])
        country_codes = {}
        if country_ids and 'res.country' in self.env:
            for country in self.env['res.country'].sudo().browse(list(set(country_ids))):
                if country.code:
                    country_codes[country.id] = country.code
        out = {}
        for row in rows:
            address = {}
            for name, key in direct:
                value = (row.get(name) or '')
                if isinstance(value, str):
                    value = value.strip()
                if value:
                    address[key] = value
            state = row.get('private_state_id')
            if state and state[1]:
                address['state_name'] = state[1]
            country = row.get('private_country_id')
            if country and country_codes.get(country[0]):
                address['country_code'] = country_codes[country[0]]
            if address:
                out[row['id']] = address
        return out
