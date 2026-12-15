# -*- coding: utf-8 -*-

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'warranty_service_hrms')
class TestZiWarrantyService(TransactionCase):

    def test_delivery_creates_then_updates_same_serial(self):
        service = self.env['zi.warranty.service']
        event = {
            'event': 'delivery',
            'product_serial': 'HG-001',
            'product_name': 'Heron Gold',
            'origin_erp': 'WBL',
            'warranty_provider': 'WBL',
            'delivering_erp': 'WBL',
            'intercompany': False,
            'sold_by': {'name': 'Dealer A', 'mobile_customer_type': 'distributor'},
            'delivered_to': {'name': 'Dealer A', 'mobile_customer_type': 'distributor'},
            'policy_snapshot': {
                'period_unit': 'months',
                'period_value': 6,
                'origin_erp': 'WBL',
                'warranty_provider': 'WBL',
                'components': [],
            },
            'delivery_ref': {'picking_name': 'WH/OUT/1'},
            'component_serials': [],
        }
        first = service.apply_events([event], origin_erp='WBL')
        self.assertTrue(first['results'][0]['ok'])
        self.assertEqual(first['results'][0]['action'], 'created')
        record = self.env['zi.warranty.record'].search([('product_serial', '=', 'HG-001')])
        self.assertEqual(len(record), 1)
        self.assertEqual(record.state, 'inactive')
        self.assertEqual(record.origin_erp, 'WBL')
        self.assertEqual(record.warranty_provider, 'WBL')

        event['delivered_to'] = {'name': 'Dealer B', 'mobile_customer_type': 'retail'}
        event['intercompany'] = False
        event['is_serial_redelivery'] = True
        event['hrms_merge_rules'] = {
            'preserve_on_update': ['origin_erp', 'warranty_provider'],
        }
        event['delivering_erp'] = 'WBL'
        second = service.apply_events([event], origin_erp='WBL')
        self.assertEqual(second['results'][0]['action'], 'updated')
        self.assertEqual(
            self.env['zi.warranty.record'].search_count([('product_serial', '=', 'HG-001')]),
            1,
        )
        record = self.env['zi.warranty.record'].search([('product_serial', '=', 'HG-001')])
        self.assertEqual(record.delivered_to_name, 'Dealer B')
        self.assertEqual(record.origin_erp, 'WBL')
        self.assertEqual(record.warranty_provider, 'WBL')

    def test_wbl_push_keeps_ael_origin_and_provider(self):
        """WBL caller with payload origin AEL (intercompany resale to dealer)."""
        service = self.env['zi.warranty.service']
        service.apply_events([{
            'event': 'delivery',
            'product_serial': 'HG-IC-001',
            'product_name': 'Heron Gold',
            'origin_erp': 'AEL',
            'warranty_provider': 'AEL',
            'delivering_erp': 'AEL',
            'intercompany': True,
            'sold_by': {'name': 'AEL'},
            'delivered_to': {'name': 'WBL'},
            'policy_snapshot': {
                'origin_erp': 'AEL',
                'warranty_provider': 'AEL',
                'period_unit': 'months',
                'period_value': 6,
                'components': [],
            },
            'component_serials': [],
        }], origin_erp='AEL')

        service.apply_events([{
            'event': 'delivery',
            'product_serial': 'HG-IC-001',
            'product_name': 'Heron Gold',
            'origin_erp': 'AEL',
            'warranty_provider': 'AEL',
            'delivering_erp': 'WBL',
            'intercompany': False,
            'is_serial_redelivery': True,
            'hrms_merge_rules': {
                'preserve_on_update': ['origin_erp', 'warranty_provider'],
            },
            'sold_by': {'name': 'WBL'},
            'delivered_to': {'name': 'External Dealer'},
            'policy_snapshot': {
                'origin_erp': 'AEL',
                'warranty_provider': 'AEL',
                'period_unit': 'months',
                'period_value': 6,
                'components': [],
            },
            'component_serials': [],
        }], origin_erp='WBL')

        record = self.env['zi.warranty.record'].search([('product_serial', '=', 'HG-IC-001')])
        self.assertEqual(record.origin_erp, 'AEL')
        self.assertEqual(record.warranty_provider, 'AEL')
        self.assertEqual(record.delivering_erp, 'WBL')
        self.assertFalse(record.intercompany)

    def test_return_cancels_inactive_record(self):
        service = self.env['zi.warranty.service']
        service.apply_events([{
            'event': 'delivery',
            'product_serial': 'HG-002',
            'product_name': 'Product',
            'origin_erp': 'AEL',
            'warranty_provider': 'AEL',
            'intercompany': True,
            'sold_by': {'name': 'WBL'},
            'delivered_to': {'name': 'WBL'},
            'policy_snapshot': {},
            'component_serials': [],
        }], origin_erp='AEL')
        result = service.apply_events([{
            'event': 'return',
            'product_serial': 'HG-002',
            'delivering_erp': 'WBL',
            'delivery_ref': {'picking_name': 'RET/1'},
        }], origin_erp='WBL')
        self.assertTrue(result['results'][0]['ok'])
        record = self.env['zi.warranty.record'].search([('product_serial', '=', 'HG-002')])
        self.assertEqual(record.state, 'cancelled')
        self.assertEqual(record.origin_erp, 'AEL')
        self.assertEqual(record.warranty_provider, 'AEL')
        self.assertEqual(record.delivering_erp, 'WBL')
