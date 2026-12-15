# -*- coding: utf-8 -*-
import uuid

from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install', 'zi_team')
class TestZiTeamTokenMintRemoved(HttpCase):
    """JWT mint is retired; ERP uses long-lived S2S tokens on zi_team_bridge."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.access_token = str(uuid.uuid4())
        cls.user = cls.env['res.users'].create({
            'name': 'ZI Team Cross Verify',
            'login': 'zi_team_cross@test.example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id])],
            'ael_user_id': cls.env.ref('base.user_admin').id,
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': 'ZI Team Cross Verify',
            'user_id': cls.user.id,
            'work_email': 'zi_team_cross@test.example.com',
            'is_allow_app': True,
            'access_token': cls.access_token,
        })

    def test_mint_endpoint_gone(self):
        result = self.make_jsonrpc_request('/api/v4/erp/token', {
            'email': self.employee.work_email,
            'access_token': self.access_token,
            'backend': 'ael',
        })
        self.assertEqual(result['status'], 410)
