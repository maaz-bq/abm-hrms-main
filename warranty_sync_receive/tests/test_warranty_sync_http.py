# -*- coding: utf-8 -*-
import json
import uuid

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.bquick_s2s_peer.models.s2s_http import REQUEST_CONTENT_TYPE


class FakeRequest(object):

    def __init__(self, token=None, body=None, remote_addr='127.0.0.1'):
        self.headers = {}
        if token is not None:
            self.headers['Authorization'] = 'Bearer %s' % token
        if body is None:
            body = '{}'
        if isinstance(body, bytes):
            self._body = body
        else:
            self._body = body.encode('utf-8')
        self.remote_addr = remote_addr

    def get_data(self, as_text=False):
        if as_text:
            return self._body.decode('utf-8')
        return self._body


@tagged('post_install', '-at_install', 'warranty_sync_receive')
class TestWarrantySyncReceive(TransactionCase):

    def setUp(self):
        super(TestWarrantySyncReceive, self).setUp()
        self.tech = self.env.ref('bquick_s2s_peer.user_s2s_peer')
        self.token = 'wbl-to-hrms-test-token'
        Instance = self.env['s2s.instance']
        if not Instance.search([('code', '=', 'HRMS')], limit=1):
            Instance.create({
                'name': 'HRMS',
                'code': 'HRMS',
                'domain': 'https://hrm.example.test',
                'is_this_database': True,
            })
        self.wbl = Instance.search([('code', '=', 'WBL')], limit=1)
        if not self.wbl:
            self.wbl = Instance.create({
                'name': 'WBL',
                'code': 'WBL',
                'domain': 'https://wbl.example.test',
            })
        inbound = self.env['s2s.inbound'].search([
            ('instance_id', '=', self.wbl.id),
        ], limit=1)
        vals = {
            'instance_id': self.wbl.id,
            'token': self.token,
            'user_id': self.tech.id,
            'active': True,
        }
        if inbound:
            inbound.sudo().with_context(s2s_password_confirmed=True).write(vals)
        else:
            self.env['s2s.inbound'].create(vals)

    def test_bridge_accept_applies_delivery(self):
        serial = 'HTTP-%s' % uuid.uuid4().hex[:12]
        envelope = {
            'caller': 'WBL',
            'payload': {
                'events': [{
                    'event': 'delivery',
                    'product_serial': serial,
                    'product_name': 'Test Product',
                    'intercompany': False,
                    'sold_by': {'name': 'Seller'},
                    'delivered_to': {'name': 'Buyer', 'mobile_customer_type': 'retail'},
                    'policy_snapshot': {'period_unit': 'months', 'period_value': 6, 'components': []},
                    'component_serials': [],
                }],
            },
        }
        request = FakeRequest(
            token=self.token,
            body=json.dumps(envelope),
        )
        request.headers['Content-Type'] = REQUEST_CONTENT_TYPE
        trust, payload, env = self.env['s2s.bridge'].accept(request)
        self.assertEqual(trust.instance_code, 'WBL')
        result = env['zi.warranty.service'].apply_events(
            payload.get('events'),
            origin_erp=trust.instance_code,
        )
        self.assertTrue(result['results'][0]['ok'])
        record = env['zi.warranty.record'].search([('product_serial', '=', serial)])
        self.assertEqual(len(record), 1)
        self.assertEqual(record.origin_erp, 'WBL')
