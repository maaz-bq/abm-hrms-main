# -*- coding: utf-8 -*-
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'zi_team')
class TestZiTeamBackend(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env['res.users'].create({
            'name': 'ZI Team Mapper',
            'login': 'zi_team_mapper@test.example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.backend_ael = cls.env['hrms.erp.backend'].search([('code', '=', 'ael')], limit=1)
        cls.backend_wbl = cls.env['hrms.erp.backend'].search([('code', '=', 'wbl')], limit=1)

    def test_mapped_user_id_for(self):
        self.user.write({'ael_user_id': 99, 'wbl_user_id': 0})
        self.assertEqual(self.backend_ael.mapped_user_id_for(self.user), 99)
        self.assertEqual(self.backend_wbl.mapped_user_id_for(self.user), 0)

    def test_list_allowed_for_user_skips_zero(self):
        self.user.write({'ael_user_id': 99, 'wbl_user_id': 0, 'gdl_user_id': 0})
        rows = self.env['hrms.erp.backend'].list_allowed_for_user(self.user)
        codes = {row['code'] for row in rows}
        self.assertIn('ael', codes)
        self.assertNotIn('wbl', codes)
        self.assertNotIn('gdl', codes)

    def test_session_info_includes_erp_mapping(self):
        self.user.write({
            'ael_user_id': 55,
            'wbl_user_id': 0,
            'gdl_user_id': 0,
            'allow_sales': True,
            'track_location': False,
        })
        info = self.env(user=self.user.id)['ir.http'].session_info()
        self.assertEqual(info['ael_user_id'], 55)
        self.assertEqual(info['wbl_user_id'], 0)
        self.assertEqual(info['gdl_user_id'], 0)
        self.assertTrue(info['allow_sales'])
        self.assertFalse(info['track_location'])
        codes = {row['code'] for row in info['erp_backends']}
        self.assertIn('ael', codes)
        self.assertNotIn('wbl', codes)

    def test_ttl_constraint(self):
        with self.assertRaises(ValidationError):
            self.backend_ael.write({'jwt_ttl_seconds': 30})
