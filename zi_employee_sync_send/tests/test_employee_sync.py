# -*- coding: utf-8 -*-
import logging
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.bquick_s2s_peer.models.s2s_http import REQUEST_CONTENT_TYPE


@tagged('post_install', '-at_install', 'zi_employee_sync_send')
class TestZiEmployeeSync(TransactionCase):

    def setUp(self):
        super(TestZiEmployeeSync, self).setUp()
        self.hrms = self.env['s2s.instance'].create({
            'name': 'HRMS',
            'code': 'HRMS',
            'domain': 'https://hrm.example.test',
            'is_this_database': True,
        })
        self.wbl = self.env['s2s.instance'].create({
            'name': 'Water Birds',
            'code': 'WBL',
            'domain': 'http://erp.example.test',
        })
        self.company = self.env['res.company'].create({
            'name': 'Water Birds',
            's2s_instance_id': self.wbl.id,
        })
        self.other = self.env['res.company'].create({'name': 'Other Co'})
        address = self.env['res.partner'].create({'name': 'Factory address'})
        self.location = self.env['hr.work.location'].create({
            'name': 'Factory',
            'address_id': address.id,
            'company_id': self.company.id,
            'location_code': 'FAC-01',
        })
        self.env['s2s.outbound'].create({
            'instance_id': self.wbl.id,
            'token': 'hrms-to-wbl-token',
            'active': True,
        })
        self.employee = self.env['hr.employee'].create({
            'name': 'Karim Ahmed',
            'identification_id': 'WBL-1001',
            'company_id': self.company.id,
            'mobile_phone': '01999999999',
            'contact_no': '1700000001',
            'work_email': 'karim@example.test',
            'work_location_id': self.location.id,
        })
        self.env['hr.employee'].create({
            'name': 'No ID',
            'company_id': self.company.id,
        })
        self.env['hr.employee'].create({
            'name': 'Left',
            'identification_id': 'WBL-ARCH',
            'company_id': self.company.id,
            'active': False,
        })
        self.env['hr.employee'].create({
            'name': 'Other company',
            'identification_id': 'OTH-1',
            'company_id': self.other.id,
        })

    def test_sync_sends_one_batch_without_logging_the_body(self):
        captured = {}

        def fake_post(url, data=None, headers=None, timeout=None, **kwargs):
            captured['url'] = url
            captured['data'] = data
            captured['headers'] = headers
            captured['timeout'] = timeout

            class Response(object):
                status_code = 200
                text = '{"ok": true, "result": {"created": 1, "skipped": 0, "unmatched_location": 0}}'

                def json(self):
                    return {
                        'ok': True,
                        'result': {'created': 1, 'skipped': 0, 'unmatched_location': 0},
                    }

            return Response()

        handler = logging.Handler()
        messages = []
        handler.emit = lambda record: messages.append(record.getMessage())
        logger = logging.getLogger('odoo.addons.zi_employee_sync_send')
        logger.addHandler(handler)
        previous = logger.level
        logger.setLevel(logging.DEBUG)
        try:
            with patch('odoo.addons.bquick_s2s_peer.models.s2s_bridge.requests.post', fake_post):
                summary = self.env['zi.employee.sync.send']._sync_all()
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous)
        self.assertEqual(summary['created'], 1)
        self.assertEqual(summary.get('failed'), [])
        self.assertEqual(captured['url'], 'http://erp.example.test/zi/employee_sync')
        self.assertEqual(captured['headers']['Content-Type'], REQUEST_CONTENT_TYPE)
        self.assertEqual(captured['timeout'], 120)
        self.assertIn('hrms-to-wbl-token', captured['headers'].get('Authorization') or '')
        body = captured['data'].decode('utf-8')
        self.assertEqual(body.count('WBL-1001'), 1)
        self.assertIn('Karim Ahmed', body)
        self.assertIn('FAC-01', body)
        self.assertIn('01700000001', body)
        self.assertNotIn('01999999999', body)
        self.assertNotIn('company_id', body)
        self.assertIn('WBL-ARCH', body)
        self.assertIn('"active": false', body)
        self.assertNotIn('OTH-1', body)
        self.assertNotIn('No ID', body)
        self.employee.write({
            'private_street': '12 Road',
            'private_city': 'Dhaka',
        })
        with patch('odoo.addons.bquick_s2s_peer.models.s2s_bridge.requests.post', fake_post):
            self.env['zi.employee.sync.send']._sync_all()
        addressed = captured['data'].decode('utf-8')
        self.assertIn('12 Road', addressed)
        self.assertIn('Dhaka', addressed)
        self.assertIn('"street"', addressed)
        blob = '\n'.join(messages)
        self.assertNotIn('WBL-1001', blob)
        self.assertNotIn('Karim Ahmed', blob)
        self.assertNotIn('hrms-to-wbl-token', blob)

    def test_unreachable_company_erp_is_a_warning(self):
        import requests

        def fake_post(url, data=None, headers=None, timeout=None, **kwargs):
            raise requests.ConnectionError('connection refused')

        with patch('odoo.addons.bquick_s2s_peer.models.s2s_bridge.requests.post', fake_post):
            with self.assertRaises(UserError) as err:
                self.env['zi.employee.sync.send']._sync_all()
        self.assertIs(type(err.exception), UserError)
        message = err.exception.args[0]
        self.assertIn('Could not reach WBL', message)
        self.assertIn('127.0.0.1', message)
        self.assertNotIn('/zi/employee_sync', message)
        self.assertNotIn('Connection refused', message)
        self.assertNotIn('Traceback', message)

    def test_cron_is_every_two_weeks(self):
        cron = self.env.ref('zi_employee_sync_send.ir_cron_zi_employee_sync_send')
        self.assertEqual(cron.interval_number, 2)
        self.assertEqual(cron.interval_type, 'weeks')
        self.assertTrue(cron.active)
        self.assertIn('cron_sync', cron.code)
        self.assertEqual(cron.model_id.model, 'zi.employee.sync.send')

    def test_syncable_companies_need_outbound(self):
        syncable = self.env['zi.employee.sync.send'].syncable_companies()
        self.assertIn(self.company, syncable)
        self.assertNotIn(self.other, syncable)
        self.env['s2s.outbound'].search([
            ('instance_id', '=', self.wbl.id),
        ]).sudo().with_context(s2s_password_confirmed=True).write({'active': False})
        self.assertNotIn(self.company, self.env['zi.employee.sync.send'].syncable_companies())

    def test_wizard_builds_xlsx_for_failed_rows(self):
        def fake_post(url, data=None, headers=None, timeout=None, **kwargs):
            class Response(object):
                status_code = 200
                text = '{}'

                def json(self):
                    return {
                        'ok': True,
                        'result': {
                            'created': 0,
                            'skipped': 0,
                            'unmatched_location': 0,
                            'failed': [{
                                'name': 'Karim Ahmed',
                                'id_card_no': 'WBL-1001',
                                'mobile_phone': '1810033619 1922351550',
                                'work_email': 'karim@example.test',
                                'device_user_id': '',
                                'employee_type_id': '',
                                'initial_employment_date': '',
                                'work_location_name': 'Factory',
                                'location_code': 'FAC-01',
                                'reason': (
                                    'Work Mobile must start with 01 and be '
                                    'exactly 11 digits (example: 01712345678).'
                                ),
                            }],
                        },
                    }

            return Response()

        with patch('odoo.addons.bquick_s2s_peer.models.s2s_bridge.requests.post', fake_post):
            wizard = self.env['zi.employee.sync.send.wizard'].create({
                'company_ids': [(6, 0, self.company.ids)],
            })
            action = wizard.action_sync()
        self.assertEqual(wizard.state, 'done')
        self.assertEqual(wizard.failed_count, 1)
        self.assertTrue(wizard.xlsx_file)
        self.assertTrue(wizard.xlsx_filename.endswith('.xlsx'))
        self.assertEqual(action.get('type'), 'ir.actions.act_window')
        self.assertEqual(action.get('res_id'), wizard.id)
        self.assertFalse(
            self.env.ref('zi_employee_sync_send.menu_zi_employee_sync_send_now', raise_if_not_found=False)
        )
        self.assertTrue(self.env.ref('zi_employee_sync_send.menu_zi_employee_sync_send_wizard'))

    def test_wizard_closes_with_notification_when_no_failures(self):
        def fake_post(url, data=None, headers=None, timeout=None, **kwargs):
            class Response(object):
                status_code = 200
                text = '{}'

                def json(self):
                    return {
                        'ok': True,
                        'result': {
                            'created': 1,
                            'skipped': 0,
                            'unmatched_location': 0,
                            'failed': [],
                        },
                    }

            return Response()

        with patch('odoo.addons.bquick_s2s_peer.models.s2s_bridge.requests.post', fake_post):
            wizard = self.env['zi.employee.sync.send.wizard'].create({
                'company_ids': [(6, 0, self.company.ids)],
            })
            action = wizard.action_sync()
        self.assertEqual(action.get('type'), 'ir.actions.client')
        self.assertEqual(action.get('tag'), 'display_notification')
        self.assertEqual(action['params'].get('type'), 'success')
        self.assertIn('Created 1', action['params'].get('message') or '')
        self.assertEqual(
            action['params'].get('next'),
            {'type': 'ir.actions.act_window_close'},
        )
        self.assertEqual(wizard.state, 'choose')
        self.assertFalse(wizard.xlsx_file)
