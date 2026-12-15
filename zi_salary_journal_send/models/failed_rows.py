# -*- coding: utf-8 -*-
"""Turn a salary-journal failure message into one instruction per problem."""
import re

_NOT_FOUND = re.compile(
    r'Not found on WBL \(Employee ID\): ([^.]+)\.',
)
_MISSING = re.compile(
    r'Missing (.+?) on WBL \(Employee ID\): ([^.]+)\.',
)
_LOCATION = re.compile(
    r'Location No (\S+) did not match exactly one stock location',
)
_LOCATION_NONE = re.compile(
    r'There is no location with Location No (\S+)',
)
_LOCATION_MANY = re.compile(
    r'Location No (\S+) is on (\d+) locations',
)
_ACCOUNT = re.compile(r'Unknown account code[^:]*:\s*(\S+)')
_JOURNAL = re.compile(r'Unknown journal code[^:]*:\s*(\S+)')
_MORE = re.compile(r'\(\+(\d+) more\)')
_TECHNICAL = re.compile(
    r'json|traceback|exception|payload|idempotency|psycopg|non-json',
    re.I,
)

_SEND_AGAIN = (
    'Then on HRMS open this package. If it is still approved, click Send to Company ERP. '
    'If some journal entries were already created, click Send failed again. '
    'Journal entries that already succeeded are not sent again.'
)


def _cards(blob):
    more = 0
    match = _MORE.search(blob or '')
    if match:
        more = int(match.group(1))
        blob = blob[:match.start()]
    cards = []
    for part in (blob or '').split(','):
        card = part.strip().rstrip('.')
        if card:
            cards.append(card)
    return cards, more


def _what_to_do(kind, location_code, fields_to_fill=None):
    if kind == 'missing':
        names = fields_to_fill or ['the missing field']
        if 'Job Location' in names:
            others = [name for name in names if name != 'Job Location']
            extra = ''
            if others:
                extra = (
                    ' Also set %s. Sync fills Address from the HRMS private '
                    'address when that address is set.'
                ) % ' and '.join(others)
            where = ''
            if location_code:
                where = (
                    ' This journal entry is for Location Code %s, so the WBL '
                    'Location No must be that code.'
                ) % location_code
            return (
                'On HRMS open Employees → Configuration → Sync employees to '
                'company ERP. Sync sets Job Location on WBL from this '
                'employee\'s Work Location Location Code when that code matches '
                'exactly one WBL Location No. A Job Location already set on WBL '
                'is replaced only when the code matches a different location. '
                'If sync leaves it empty, the Location Code is blank or does not '
                'match a WBL Location No.%s%s %s'
            ) % (where, extra, _SEND_AGAIN)
        if any('Address' in name for name in names):
            return (
                'On WBL, open Employees and search this Employee ID. '
                'Set Home Address. Save. Sync employees fills Home Address '
                'only when the private address on HRMS has a street, city, '
                'or phone. If those are empty, set Home Address on WBL. %s'
            ) % _SEND_AGAIN
        return (
            'On WBL, open Employees and search this Employee ID. Set %s. '
            'Save. %s'
        ) % (', '.join(names), _SEND_AGAIN)
    if kind == 'job_location':
        return _what_to_do('missing', location_code, ['Job Location'])
    if kind == 'address':
        return _what_to_do('missing', location_code, ['Address'])
    if kind == 'not_found':
        return (
            'WBL has no employee with this Employee ID. On HRMS use '
            'Employees → Configuration → Sync employees to company ERP '
            '(Employee ID and a work location Location Code must be set), '
            'or create the employee on WBL with this Employee ID, a Job Location, '
            'and an Address. %s' % _SEND_AGAIN
        )
    if kind == 'location':
        return (
            'On WBL, open Inventory → Locations. Location No %s must be on '
            'exactly one location. If it is missing, or it is on two locations, '
            'this journal entry cannot be saved. Fix that. %s'
        ) % (location_code, _SEND_AGAIN)
    if kind == 'non_json':
        return (
            'WBL was running. This one reply could not be read as a journal '
            'entry, so the reason was not saved. Send this journal entry again. '
            'Do not change employees for this row.'
        )
    if kind == 'offline':
        return (
            'WBL was not running, or HRMS could not reach it. Ask the person '
            'who looks after WBL to start it, then send this journal entry again.'
        )
    if kind == 'account':
        return (
            'On HRMS open Payroll → Configuration → Salary Journal and choose '
            'an account code that exists on WBL under Accounting → '
            'Configuration → Chart of Accounts. %s' % _SEND_AGAIN
        )
    if kind == 'journal':
        return (
            'On WBL open Accounting → Configuration → Journals and confirm '
            'journal %s exists. Then send this journal entry again.'
            % (location_code or '')
        )
    return (
        'Fix the problem described in this row. %s' % _SEND_AGAIN
    )


def _problem_label(kind, detail=''):
    labels = {
        'job_location': 'Job Location is empty on WBL',
        'address': 'Address is empty on WBL',
        'not_found': 'Employee is not on WBL',
        'location': 'Location No did not match one WBL location',
        'non_json': 'WBL answered, but this reply was not a journal result',
        'offline': 'WBL did not answer',
        'account': 'Account code was not found on WBL',
        'journal': 'Journal was not found on WBL',
        'truncated': 'Some Employee IDs were left out of the message',
    }
    return labels.get(kind, detail or 'Send failed')


def expand_failure(message, location_code=''):
    """Rows of kind, employee_id, problem, what_to_do, truncated_count."""
    text = (message or '').strip()
    location_code = (location_code or '').strip()
    if not text:
        return []
    rows = []
    lowered = text.lower()
    if (
        'did not answer' in lowered
        or 'could not reach' in lowered
        or lowered.startswith('call to peer')
        or ': call to peer' in lowered
    ):
        return [{
            'kind': 'offline',
            'employee_id': '',
            'problem': _problem_label('offline'),
            'what_to_do': _what_to_do('offline', location_code),
        }]
    if (
        'non-json' in lowered
        or 'non json' in lowered
        or 'json envelope' in lowered
        or 'could not save this journal entry' in lowered
        or 'salary journal receive failed' in lowered
    ):
        return [{
            'kind': 'non_json',
            'employee_id': '',
            'problem': _problem_label('non_json'),
            'what_to_do': _what_to_do('non_json', location_code),
        }]
    none_match = _LOCATION_NONE.search(text)
    many_match = _LOCATION_MANY.search(text)
    location_match = _LOCATION.search(text)
    if none_match:
        code = none_match.group(1).rstrip('.')
        rows.append({
            'kind': 'location',
            'employee_id': '',
            'problem': 'Location No %s is not on any WBL location' % code,
            'what_to_do': _what_to_do('location', code),
        })
    elif many_match:
        code = many_match.group(1).rstrip('.')
        rows.append({
            'kind': 'location',
            'employee_id': '',
            'problem': 'Location No %s is on %s WBL locations' % (
                code, many_match.group(2),
            ),
            'what_to_do': _what_to_do('location', code),
        })
    elif location_match:
        code = location_match.group(1)
        rows.append({
            'kind': 'location',
            'employee_id': '',
            'problem': (
                'Location No %s is missing on WBL, or it is on more than one location'
            ) % code,
            'what_to_do': _what_to_do('location', code),
        })
    account_match = _ACCOUNT.search(text)
    if account_match:
        code = account_match.group(1).rstrip('.')
        rows.append({
            'kind': 'account',
            'employee_id': '',
            'problem': 'Account %s is not on the WBL chart of accounts' % code,
            'what_to_do': _what_to_do('account', location_code),
        })
    journal_match = _JOURNAL.search(text)
    if journal_match:
        code = journal_match.group(1).rstrip('.')
        rows.append({
            'kind': 'journal',
            'employee_id': '',
            'problem': 'Journal %s is not on WBL' % code,
            'what_to_do': _what_to_do('journal', code),
        })

    def add_cards(kind, blob):
        cards, more = _cards(blob)
        for card in cards:
            rows.append({
                'kind': kind,
                'employee_id': card,
                'problem': _problem_label(kind),
                'what_to_do': _what_to_do(kind, location_code),
            })
        if more:
            rows.append({
                'kind': 'truncated',
                'employee_id': '',
                'problem': _problem_label('truncated'),
                'what_to_do': (
                    'The message named only the first 40 Employee IDs and left out %s more. '
                    'Fix the people listed here, send this journal entry again, '
                    'then download this file again. Anyone still missing will be named.'
                ) % more,
            })

    for match in _NOT_FOUND.finditer(text):
        add_cards('not_found', match.group(1))
    for match in _MISSING.finditer(text):
        label = match.group(1) or ''
        field_names = [part.strip() for part in label.split(' and ') if part.strip()]
        cards, more = _cards(match.group(2))
        problem = '%s %s empty on WBL' % (
            ' and '.join(field_names) or 'A required field',
            'is' if len(field_names) == 1 else 'are',
        )
        instruction = _what_to_do('missing', location_code, field_names or None)
        for card in cards:
            rows.append({
                'kind': 'missing',
                'employee_id': card,
                'problem': problem,
                'what_to_do': instruction,
            })
        if more:
            rows.append({
                'kind': 'truncated',
                'employee_id': '',
                'problem': _problem_label('truncated'),
                'what_to_do': (
                    'The message named only the first 40 Employee IDs and left out %s more. '
                    'Fix the people listed here, send this journal entry again, '
                    'then download this file again. Anyone still missing will be named.'
                ) % more,
            })

    if rows:
        return rows
    detail = re.sub(r'^[A-Za-z0-9_]+:\s*', '', text).strip()
    if not detail or _TECHNICAL.search(detail):
        return [{
            'kind': 'non_json',
            'employee_id': '',
            'problem': _problem_label('non_json'),
            'what_to_do': _what_to_do('non_json', location_code),
        }]
    return [{
        'kind': 'other',
        'employee_id': '',
        'problem': detail,
        'what_to_do': _what_to_do('other', location_code),
    }]
