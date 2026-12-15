# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

"""Shared helpers for zi_bondhu_crm_integration tests."""

EXTERNAL_CRM_TEST_HOST = "example.com"


def crm_outbound_post_calls(mock_post):
    """Return ``requests.post`` calls aimed at the external CRM base URL."""
    return [
        call
        for call in mock_post.call_args_list
        if call.args and EXTERNAL_CRM_TEST_HOST in call.args[0]
    ]


def assert_no_crm_outbound(test_case, mock_post):
    test_case.assertEqual(crm_outbound_post_calls(mock_post), [])


def assert_crm_outbound_call_count(test_case, mock_post, count):
    calls = crm_outbound_post_calls(mock_post)
    test_case.assertEqual(len(calls), count, calls)


def assert_crm_outbound_paths(test_case, mock_post, paths):
    calls = crm_outbound_post_calls(mock_post)
    test_case.assertEqual(
        [call.args[0].split("/")[-1] for call in calls],
        paths,
    )
