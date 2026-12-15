# -*- coding: utf-8 -*-
from odoo import SUPERUSER_ID, http
from odoo.http import request


def _json_error(status, message):
    return {
        'status': status,
        'message': message,
        'response': [],
    }


def _resolve_employee(email, access_token):
    if not email or not access_token:
        return request.env['hr.employee']
    # auth='none' leaves request.env.user empty; hr.employee field ACL needs a real uid.
    Employee = request.env['hr.employee'].with_user(SUPERUSER_ID)
    domain = [
        ('is_allow_app', '=', True),
        ('access_token', '=', access_token),
        ('work_email', '=', email),
    ]
    # id_card_no comes from abm_hrms; allow login by card no when that field exists.
    if 'id_card_no' in Employee._fields:
        domain = [
            ('is_allow_app', '=', True),
            ('access_token', '=', access_token),
            '|',
            ('work_email', '=', email),
            ('id_card_no', '=', email),
        ]
    return Employee.search(domain, limit=1)


def _resolve_hrms_user(employee):
    """Mobile login is employee-based; ERP mapping lives on linked res.users."""
    if not employee or not employee.user_id:
        return request.env['res.users']
    return employee.user_id.with_user(SUPERUSER_ID)


class TeamV4AuthController(http.Controller):

    @http.route('/api/v4/erp/backends', type='json', auth='none', methods=['POST'], csrf=False)
    def list_backends(self, **kw):
        """Return ERPs this user may pick (company + manual mapping on res.users)."""
        employee = _resolve_employee(kw.get('email'), kw.get('access_token'))
        if not employee:
            return _json_error(401, 'Unauthorized')

        user = _resolve_hrms_user(employee)
        if not user:
            return _json_error(403, 'No HRMS user linked to this employee.')

        rows = request.env['hrms.erp.backend'].with_user(SUPERUSER_ID).list_allowed_for_user(user)
        return {
            'status': 200,
            'message': 'Success',
            'allow_sales': bool(user.allow_sales),
            'track_location': bool(user.track_location),
            'response': rows,
        }

    @http.route('/api/v4/erp/token', type='json', auth='none', methods=['POST'], csrf=False)
    def mint_token(self, **kw):
        """Deprecated: Team ERP auth is a long-lived S2S token per AEL/WBL/GDL.

        App backends use the token from ZI Team Bridge → Configuration
        (Manager group; PDF on regenerate), and pass user_id (from
        /api/v4/erp/backends) on every Team call.
        """
        return _json_error(
            410,
            'ERP JWT mint is removed. Use the long-lived access token from each '
            'ERP (ZI Team Bridge → Configuration) and send user_id on every '
            'Team request.',
        )
