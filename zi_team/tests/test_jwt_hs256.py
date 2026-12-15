# -*- coding: utf-8 -*-
import time

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_team.utils.jwt_hs256 import decode_hs256, encode_hs256


@tagged('post_install', '-at_install', 'zi_team')
class TestZiTeamJwtHs256(TransactionCase):

    def test_roundtrip(self):
        secret = 'unit-test-secret'
        payload = {
            'iss': 'hrms',
            'aud': 'ael',
            'sub': '42',
            'act_as': 7,
            'iat': int(time.time()),
            'exp': int(time.time()) + 300,
            'jti': 'test-jti',
        }
        token = encode_hs256(payload, secret)
        claims = decode_hs256(token, secret, audience='ael', issuer='hrms')
        self.assertEqual(claims['sub'], '42')
        self.assertEqual(claims['act_as'], 7)

    def test_wrong_secret(self):
        token = encode_hs256({'iss': 'hrms', 'aud': 'ael', 'exp': int(time.time()) + 60}, 'secret-a')
        with self.assertRaises(ValueError):
            decode_hs256(token, 'secret-b', audience='ael')

    def test_wrong_audience(self):
        token = encode_hs256(
            {'iss': 'hrms', 'aud': 'wbl', 'exp': int(time.time()) + 60},
            'secret-a',
        )
        with self.assertRaises(ValueError):
            decode_hs256(token, 'secret-a', audience='ael')

    def test_expired_token(self):
        token = encode_hs256(
            {'iss': 'hrms', 'aud': 'ael', 'exp': int(time.time()) - 600},
            'secret-a',
        )
        with self.assertRaises(ValueError):
            decode_hs256(token, 'secret-a', audience='ael', leeway=0)
