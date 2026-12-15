# -*- coding: utf-8 -*-
import uuid

from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase


@tagged('post_install', '-at_install', 'zi_team')
class TestZiTeamAuthHttp(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.access_token = str(uuid.uuid4())
        cls.user = cls.env['res.users'].create({
            'name': 'ZI Team Mobile User',
            'login': 'zi_team_mobile@test.example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id])],
            'ael_user_id': cls.env.ref('base.user_admin').id,
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': 'ZI Team Mobile Employee',
            'user_id': cls.user.id,
            'work_email': 'zi_team_mobile@test.example.com',
            'is_allow_app': True,
            'access_token': cls.access_token,
        })
        cls.backend_ael = cls.env['hrms.erp.backend'].search([('code', '=', 'ael')], limit=1)
        cls.backend_ael.write({
            'base_url': 'http://127.0.0.1:8079',
        })

    def test_list_backends_unauthorized(self):
        result = self.make_jsonrpc_request('/api/v4/erp/backends', {
            'email': 'nobody@test.example.com',
            'access_token': 'invalid-token',
        })
        self.assertEqual(result['status'], 401)

    def test_list_backends_success(self):
        self.user.write({'allow_sales': True, 'track_location': True})
        result = self.make_jsonrpc_request('/api/v4/erp/backends', {
            'email': self.employee.work_email,
            'access_token': self.access_token,
        })
        self.assertEqual(result['status'], 200)
        self.assertTrue(result['allow_sales'])
        self.assertTrue(result['track_location'])
        codes = {row['code'] for row in result['response']}
        self.assertIn('ael', codes)
        ael_row = next(row for row in result['response'] if row['code'] == 'ael')
        self.assertEqual(ael_row['user_id'], self.user.ael_user_id)
        self.assertEqual(ael_row['act_as'], self.user.ael_user_id)

    def test_list_allowed_for_user_matches_http(self):
        rows = self.env['hrms.erp.backend'].list_allowed_for_user(self.user)
        codes = {row['code'] for row in rows}
        self.assertIn('ael', codes)
        self.assertEqual(
            next(row for row in rows if row['code'] == 'ael')['user_id'],
            self.user.ael_user_id,
        )

    def test_mint_token_gone(self):
        result = self.make_jsonrpc_request('/api/v4/erp/token', {
            'email': self.employee.work_email,
            'access_token': self.access_token,
            'backend': 'ael',
        })
        self.assertEqual(result['status'], 410)


@tagged('post_install', '-at_install', 'zi_team')
class TestZiTeamAuthModel(TransactionCase):

    def test_employee_without_user(self):
        employee = self.env['hr.employee'].create({
            'name': 'No User Employee',
            'work_email': 'nouser@test.example.com',
            'is_allow_app': True,
            'access_token': 'tok',
        })
        backend = self.env['hrms.erp.backend'].search([('code', '=', 'ael')], limit=1)
        self.assertFalse(employee.user_id)
        self.assertTrue(backend)
