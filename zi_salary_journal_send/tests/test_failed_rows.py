# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.zi_salary_journal_send.models.failed_rows import expand_failure


@tagged('post_install', '-at_install', 'zi_salary_journal_send')
class TestFailedRowExport(TransactionCase):

    def test_missing_job_location_is_one_row_per_employee(self):
        rows = expand_failure(
            'WBL: Open each employee on WBL and fill the missing data, then send again. '
            'Missing Job Location on WBL (Employee ID): 3516, 3495. '
            'Missing Address on WBL (Employee ID): 920.',
            '',
        )
        by_card = {row['employee_id']: row for row in rows}
        self.assertEqual(by_card['3516']['problem'], 'Job Location is empty on WBL')
        self.assertIn('Sync employees to company ERP', by_card['3516']['what_to_do'])
        self.assertIn('Send failed again', by_card['3516']['what_to_do'])
        self.assertIn('Send to Company ERP', by_card['3516']['what_to_do'])
        self.assertEqual(by_card['920']['problem'], 'Address is empty on WBL')
        self.assertIn('Home Address', by_card['920']['what_to_do'])

    def test_truncated_list_asks_for_another_download(self):
        rows = expand_failure(
            'Missing Job Location on WBL (Employee ID): 1, 2 (+5 more).',
            'WBL152',
        )
        self.assertEqual(rows[0]['employee_id'], '1')
        self.assertIn('WBL152', rows[0]['what_to_do'])
        self.assertEqual(rows[-1]['kind'], 'truncated')
        self.assertIn('left out 5 more', rows[-1]['what_to_do'])

    def test_location_and_non_json_are_slice_rows(self):
        location = expand_failure(
            'WBL: Location No WBL233 did not match exactly one stock location on the company ERP.',
            'WBL233',
        )
        self.assertEqual(len(location), 1)
        self.assertIn('exactly one location', location[0]['what_to_do'])
        self.assertIn('WBL233', location[0]['what_to_do'])
        missing = expand_failure(
            'There is no location with Location No WBL233. '
            'On WBL open Inventory → Locations and set Location No WBL233 '
            'on exactly one location, then send again.',
            'WBL233',
        )
        self.assertEqual(
            missing[0]['problem'],
            'Location No WBL233 is not on any WBL location',
        )
        duplicate = expand_failure(
            'Location No WBL233 is on 2 locations.',
            'WBL233',
        )
        self.assertEqual(
            duplicate[0]['problem'],
            'Location No WBL233 is on 2 WBL locations',
        )
        non_json = expand_failure('WBL: non-JSON response', 'WBL009')
        self.assertEqual(non_json[0]['kind'], 'non_json')
        self.assertFalse(non_json[0]['employee_id'])
        self.assertIn('WBL was running', non_json[0]['what_to_do'])
        self.assertNotIn('normal result', non_json[0]['problem'].lower())
        self.assertNotIn('normal result', non_json[0]['what_to_do'].lower())
