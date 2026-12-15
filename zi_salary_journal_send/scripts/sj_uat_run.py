#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Accrual v1 UAT checklist against HRMS + WBL clones (live S2S HTTP).

Usage:
  PYTHONPATH=/odoo/odoo-18 python sj_uat_run.py HRMS_sj_uat WBL_sj_uat 18089
"""
from __future__ import print_function

import json
import sys
import time


def _boot(conf, db, port):
    import odoo
    from odoo.tools import config
    config.parse_config([
        '--config=%s' % conf,
        '-d', db,
        '--http-port=%s' % port,
        '--workers=0',
    ])
    return odoo.registry(db)


def _ok(name, detail=''):
    print('PASS  %s%s' % (name, (' — ' + detail) if detail else ''))


def _fail(name, detail):
    print('FAIL  %s — %s' % (name, detail))
    raise SystemExit(1)


def main():
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    hrms_db, wbl_db, wbl_port = sys.argv[1], sys.argv[2], int(sys.argv[3])
    import odoo

    registry = _boot('/odoo/confs/abm-hrms.conf', hrms_db, 18992)

    # --- Pre-check: company + S2S pointing at UAT WBL port ---
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        company = env['res.company'].search([('name', 'ilike', 'Water Bird')], limit=1)
        if not company:
            _fail('precheck.company', 'Water Birds company missing')
        peer = env['s2s.instance'].search([('code', '=', 'WBL')], limit=1)
        if not peer:
            peer = env['s2s.instance'].create({
                'name': 'Water Birds',
                'code': 'WBL',
                'domain': 'http://127.0.0.1:%s' % wbl_port,
            })
        else:
            peer.write({'domain': 'http://127.0.0.1:%s' % wbl_port})
        company.s2s_instance_id = peer
        outbound = env['s2s.outbound'].search([('instance_id', '=', peer.id)], limit=1)
        token = 'uat-hrms-to-wbl-%s' % int(time.time())
        if outbound:
            outbound.sudo().with_context(s2s_password_confirmed=True).write({
                'active': True,
                'token_input': token,
            })
        else:
            env['s2s.outbound'].create({
                'instance_id': peer.id,
                'token_input': token,
                'active': True,
            })
        company_id = company.id
        cr.commit()
    _ok('precheck.s2s_outbound', 'WBL → :%s' % wbl_port)

    _configure_wbl_inbound(wbl_db, wbl_port, token)

    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        Send = env['zi.salary.journal.send']
        company = env['res.company'].browse(company_id)

        created_maps = env['zi.salary.journal.account.map.defaults'].ensure_defaults(company)
        env['zi.salary.journal.layout.config'].ensure_defaults(company)
        env['zi.salary.journal.bank.map'].ensure_wbl_defaults(company)
        map_count = env['zi.salary.journal.account.map'].search_count([
            ('company_id', '=', company.id),
            ('active', '=', True),
        ])
        if map_count < 1:
            _fail('precheck.mapping', 'no Accrual map rows')
        _ok('precheck.mapping', '%s rows (new %s)' % (map_count, len(created_maps)))

        # Prepare employee cards + locations, then sync to WBL via subprocess
        # outside this cursor (subprocess must not share the connection).
        cards_plan = _plan_mini_batch_cards(env, company)
        cr.commit()

    _ensure_wbl_employees([(c['card'], c['store_no']) for c in cards_plan])

    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        Send = env['zi.salary.journal.send']
        Package = env['zi.salary.journal.package']
        company = env['res.company'].browse(company_id)

        batch, slips = _create_mini_batch(env, company, cards_plan)
        _ok('precheck.mini_batch', '%s / %s slips' % (batch.name, len(slips)))
        batch_id = batch.id
        slip_ids = slips.ids
        incomplete_card = (slips[0].employee_id.identification_id or '').strip()

        # --- 7: packages are batch-only (no individual payslip prepare) ---
        batch_slip = slips[0]
        try:
            Package.prepare_for_payslip(batch_slip)
            _fail('uat.7_lone_blocked', 'individual payslip prepare was allowed')
        except Exception as exc:
            if 'batch' not in str(exc).lower():
                _fail('uat.7_lone_blocked', str(exc))
            _ok('uat.7_lone_blocked', 'blocked as expected')

        pkg = Package.prepare_for_run(batch).filtered(lambda p: p.layout == 'accrual')[:1]
        if not pkg or len(pkg.entry_ids) < 2:
            _fail('uat.1_send_all', 'expected ≥2 accrual entries, got %s' % (
                len(pkg.entry_ids) if pkg else 0,
            ))
        # Superuser: mark approved then send frozen entries (skips finance UI)
        pkg.write({'state': 'approved'})
        for entry in pkg.entry_ids:
            result = Send.job_send_slice(entry.to_slice_dict(), entry.id)
            if result.get('outcome') != 'created':
                _fail('uat.1_send_all', '%s → %s' % (
                    entry.structure_id.name, result,
                ))
        cr.commit()
        pkg.invalidate_recordset()
        if any(e.send_outcome != 'created' for e in pkg.entry_ids):
            _fail('uat.2_outcomes', str([
                (e.structure_id.name, e.send_outcome, e.send_message)
                for e in pkg.entry_ids
            ]))
        hist_keys = pkg.entry_ids.mapped('idempotency_key')
        hist_summary = ', '.join(
            '%s:%s' % (e.structure_id.name, e.erp_move_name or '/')
            for e in pkg.entry_ids
        )
        _ok('uat.1_send_all', '%s entries created' % len(pkg.entry_ids))
        _ok('uat.2_outcomes', hist_summary)

        # Snapshot slice dicts for later steps (plain data)
        slice_data = [e.to_slice_dict() for e in pkg.entry_ids]
        first_key = hist_keys[0]

    # --- 3 + 4: verify JRVs on WBL ---
    shapes = _verify_wbl_shapes(wbl_db, hist_keys)
    for key, info in shapes.items():
        if info['errors']:
            _fail('uat.3_jrv_shape', '%s: %s' % (key, info['errors']))
    _ok('uat.3_jrv_shape', '%s moves OK' % len(shapes))
    projectish = [i for i in shapes.values() if i['set_expense_location']]
    non_project = [i for i in shapes.values() if not i['set_expense_location']]
    if projectish and not all(i['debit_has_location'] for i in projectish):
        _fail('uat.4_project_location', str(projectish))
    if non_project and any(i['debit_has_location'] for i in non_project):
        _fail('uat.4_admin_location_empty', str(non_project))
    _ok('uat.4_locations', 'project=%s admin/other=%s' % (
        len(projectish), len(non_project),
    ))

    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        Send = env['zi.salary.journal.send']

        # --- 5: Send again → already_exists (ERP idempotency; no package re-Send) ---
        for slice_dict in slice_data:
            result = Send.job_send_slice(slice_dict, False)
            if result.get('outcome') != 'already_exists':
                _fail('uat.5_already_exists', result)
        cr.commit()
        _ok('uat.5_already_exists', 'all slices')

    # --- 6: delete one draft on WBL ---
    _delete_wbl_move(wbl_db, first_key)

    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        Send = env['zi.salary.journal.send']

        recreate = [s for s in slice_data if s['idempotency_key'] == first_key][0]
        result = Send.job_send_slice(recreate, False)
        if result.get('outcome') != 'created':
            _fail('uat.6_resend_after_delete', result)
        _ok('uat.6_delete_and_retry', 'recreated on ERP (package stays Sent)')
        cr.commit()

    # --- 8: incomplete employee ---
    _break_wbl_employee_card(wbl_db, incomplete_card)

    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        Send = env['zi.salary.journal.send']
        slips = env['hr.payslip'].browse(slip_ids)

        lone_slips = slips.filtered(
            lambda p: (p.employee_id.identification_id or '').strip() == incomplete_card
        )
        good_slip = (slips - lone_slips)[:1]
        mini = env['hr.payslip.run'].create({
            'name': 'UAT_Incomplete_%s' % int(time.time()),
            'date_start': '2026-06-26',
            'date_end': '2026-07-25',
        })
        good_batch = env['hr.payslip.run'].create({
            'name': 'UAT_Good_%s' % int(time.time()),
            'date_start': '2026-06-26',
            'date_end': '2026-07-25',
        })
        lone_slips.write({'payslip_run_id': mini.id})
        good_slip.write({'payslip_run_id': good_batch.id})
        mini.write({'state': 'confirm'})
        good_batch.write({'state': 'confirm'})
        bad_slices = Send.build_slices(payslip_run=mini)
        good_slices = Send.build_slices(payslip_run=good_batch)
        if not bad_slices or not good_slices:
            _fail('uat.8_incomplete', 'slice build failed')
        bad_slice = dict(bad_slices[0])
        good_slice = dict(good_slices[0])
        bad_slice['idempotency_key'] = 'UAT8|bad|' + bad_slice['idempotency_key']
        good_slice['idempotency_key'] = 'UAT8|good|' + good_slice['idempotency_key']
        r_bad = Send.job_send_slice(bad_slice, False)
        r_good = Send.job_send_slice(good_slice, False)
        if r_bad.get('outcome') != 'failed':
            _fail('uat.8_incomplete', 'expected failed, got %s' % r_bad)
        if r_good.get('outcome') != 'created':
            _fail('uat.8_incomplete', 'good slice should create: %s' % r_good)
        _ok('uat.8_incomplete', 'failed=%s; other created' % (r_bad.get('message') or '')[:80])
        cr.commit()

    _restore_wbl_employee(wbl_db, incomplete_card)

    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        Send = env['zi.salary.journal.send']
        batch = env['hr.payslip.run'].browse(batch_id)

        names = Send.advisory_je_names(payslip_run=batch)
        if not names:
            _fail('uat.9_advisory', 'no JE names on package entries')
        _ok('uat.9_advisory', '%s name(s)' % len(names))

        channel = env['queue.job.channel'].search([
            ('complete_name', '=', 'root.payroll'),
        ], limit=1)
        if not channel:
            _fail('uat.queue_channel', 'root.payroll missing')
        _ok('uat.queue_channel', 'root.payroll')
        cr.commit()

    print('')
    print('UAT Accrual checklist: ALL PASS')
    print('Clones: %s + %s (WBL was on :%s)' % (hrms_db, wbl_db, wbl_port))


def _configure_wbl_inbound(wbl_db, wbl_port, token):
    import odoo
    from odoo.tools import config
    try:
        from contextlib import nullcontext
    except ImportError:
        from contextlib import contextmanager

        @contextmanager
        def nullcontext():
            yield

    # Fresh process would be cleaner; same process: reset config carefully.
    # Use a subprocess to avoid Odoo 18/13 registry clash.
    import subprocess
    code = r'''
import json, sys
import odoo
from odoo.tools import config
config.parse_config(["--config=/odoo/confs/wbl-conf.conf", "-d", sys.argv[1],
                     "--http-port=18982", "--workers=0"])
token = sys.argv[2]
port = sys.argv[3]
registry = odoo.registry(sys.argv[1])
manage = getattr(odoo.api.Environment, "manage", None)
from contextlib import contextmanager
@contextmanager
def nullcontext():
    yield
ctx = manage() if manage else nullcontext()
with ctx:
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        tech = env.ref("bquick_s2s_peer.user_s2s_peer")
        Instance = env["s2s.instance"]
        hrms = Instance.search([("code", "=", "HRMS")], limit=1)
        if not hrms:
            hrms = Instance.create({
                "name": "HRMS",
                "code": "HRMS",
                "domain": "http://127.0.0.1:18099",
            })
        wbl = Instance.search([("code", "=", "WBL")], limit=1)
        if wbl:
            wbl.write({"is_this_database": True, "domain": "http://127.0.0.1:%s" % port})
        inbound = env["s2s.inbound"].search([("instance_id", "=", hrms.id)], limit=1)
        vals = {
            "instance_id": hrms.id,
            "token": token,
            "user_id": tech.id,
            "active": True,
        }
        if inbound:
            inbound.sudo().with_context(s2s_password_confirmed=True).write(vals)
        else:
            # create path expects token_input on some versions
            try:
                env["s2s.inbound"].create(dict(vals, token_input=token))
            except Exception:
                env["s2s.inbound"].sudo().with_context(s2s_password_confirmed=True).create(vals)
        env["zi.salary.journal.receive"].grant_technical_user()
        cr.commit()
        print("wbl inbound ok")
'''
    proc = subprocess.run(
        ['/odoo/env38/bin/python', '-c', code, wbl_db, token, str(wbl_port)],
        cwd='/odoo',
        capture_output=True,
        text=True,
        env={**dict(**{k: v for k, v in __import__('os').environ.items()}),
             'PYTHONPATH': '/odoo/odoo-13'},
    )
    if proc.returncode != 0 or 'wbl inbound ok' not in proc.stdout:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        _fail('precheck.wbl_inbound', 'configure failed')
    _ok('precheck.wbl_inbound', 'token set')


def _plan_mini_batch_cards(env, company):
    """Return plan rows for Admin + Project mini batch (no WBL side effects)."""
    pay_rule = env['hr.salary.rule'].search([('code', '=', 'PAY')], limit=1)
    struct_admin = env['hr.payroll.structure'].search([
        ('company_id', '=', company.id),
        ('name', 'ilike', 'Administrative'),
    ], limit=1)
    struct_project = env['hr.payroll.structure'].search([
        ('company_id', '=', company.id),
        ('name', 'ilike', 'Project'),
    ], limit=1)
    if not pay_rule or not struct_admin or not struct_project:
        _fail('precheck.structures', 'PAY/Admin/Project missing')

    Location = env['hr.work.location']
    loc_admin = Location.search([
        ('company_id', '=', company.id),
        ('location_code', '!=', False),
    ], limit=1)
    loc_site = Location.search([
        ('company_id', '=', company.id),
        ('location_code', '!=', False),
        ('id', '!=', loc_admin.id if loc_admin else 0),
    ], limit=1)
    if not loc_admin:
        addr = env['res.partner'].create({'name': 'UAT loc'})
        loc_admin = Location.create({
            'name': 'UAT HQ',
            'address_id': addr.id,
            'company_id': company.id,
            'location_code': 'UAT-HQ',
        })
    if not loc_site:
        addr = env['res.partner'].create({'name': 'UAT site'})
        loc_site = Location.create({
            'name': 'UAT Site',
            'address_id': addr.id,
            'company_id': company.id,
            'location_code': 'UAT-SITE',
        })

    return [
        {
            'card': 'UAT-ADM-1',
            'structure_id': struct_admin.id,
            'location_id': loc_admin.id,
            'store_no': loc_admin.location_code,
            'amount': 50000,
            'pay_rule_id': pay_rule.id,
        },
        {
            'card': 'UAT-ADM-2',
            'structure_id': struct_admin.id,
            'location_id': loc_admin.id,
            'store_no': loc_admin.location_code,
            'amount': 40000,
            'pay_rule_id': pay_rule.id,
        },
        {
            'card': 'UAT-PRJ-1',
            'structure_id': struct_project.id,
            'location_id': loc_site.id,
            'store_no': loc_site.location_code,
            'amount': 35000,
            'pay_rule_id': pay_rule.id,
        },
    ]


def _create_mini_batch(env, company, cards_plan):
    batch = env['hr.payslip.run'].create({
        'name': 'UAT_Accrual_%s' % int(time.time()),
        'date_start': '2026-06-26',
        'date_end': '2026-07-25',
    })
    slips = env['hr.payslip']
    pay_rule = env['hr.salary.rule'].browse(cards_plan[0]['pay_rule_id'])
    for row in cards_plan:
        structure = env['hr.payroll.structure'].browse(row['structure_id'])
        loc = env['hr.work.location'].browse(row['location_id'])
        emp = env['hr.employee'].search([
            ('identification_id', '=', row['card']),
            ('company_id', '=', company.id),
        ], limit=1)
        if not emp:
            emp = env['hr.employee'].create({
                'name': 'UAT %s' % row['card'],
                'identification_id': row['card'],
                'company_id': company.id,
                'work_location_id': loc.id,
            })
        else:
            emp.write({'work_location_id': loc.id})
        contract = env['hr.contract'].search([
            ('employee_id', '=', emp.id),
            ('state', '=', 'open'),
        ], limit=1)
        if not contract:
            contract = env['hr.contract'].create({
                'name': 'UAT %s' % emp.name,
                'employee_id': emp.id,
                'company_id': company.id,
                'wage': row['amount'],
                'state': 'open',
                'struct_id': structure.id,
                'date_start': '2026-01-01',
            })
        slip = env['hr.payslip'].create({
            'name': 'UAT slip %s' % emp.identification_id,
            'employee_id': emp.id,
            'company_id': company.id,
            'struct_id': structure.id,
            'contract_id': contract.id,
            'date_from': '2026-06-26',
            'date_to': '2026-07-25',
            'payslip_run_id': batch.id,
        })
        env['hr.payslip.line'].create({
            'slip_id': slip.id,
            'salary_rule_id': pay_rule.id,
            'name': 'Salary Payable',
            'code': 'PAY',
            'category_id': pay_rule.category_id.id,
            'sequence': 200,
            'amount': row['amount'],
            'quantity': 1.0,
            'rate': 100.0,
            'employee_id': emp.id,
            'contract_id': contract.id,
        })
        slip.write({'state': 'done'})
        slips |= slip
    batch.write({'state': 'confirm'})
    return batch, slips


def _wbl_python(snippet, wbl_db, *args):
    import os
    import subprocess
    proc = subprocess.run(
        ['/odoo/env38/bin/python', '-c', snippet, wbl_db] + list(args),
        cwd='/odoo',
        capture_output=True,
        text=True,
        env={**os.environ, 'PYTHONPATH': '/odoo/odoo-13'},
    )
    return proc


_WBL_BOOT = r'''
import json, sys
import odoo
from odoo.tools import config
config.parse_config(["--config=/odoo/confs/wbl-conf.conf", "-d", sys.argv[1],
                     "--http-port=18983", "--workers=0"])
registry = odoo.registry(sys.argv[1])
manage = getattr(odoo.api.Environment, "manage", None)
from contextlib import contextmanager
@contextmanager
def nullcontext():
    yield
ctx = manage() if manage else nullcontext()
'''


def _ensure_wbl_employees(rows):
    """rows: list of (id_card_no, store_no)."""
    import os
    import subprocess
    code = _WBL_BOOT + r'''
with ctx:
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        rows = json.loads(sys.argv[2])
        company = env.user.company_id
        for card, store_no in rows:
            loc = env["stock.location"].search([("store_no", "=", store_no)], limit=1)
            if not loc:
                loc = env["stock.location"].create({
                    "name": store_no,
                    "usage": "internal",
                    "store_no": store_no,
                })
            emp = env["hr.employee"].with_context(active_test=False).search(
                [("id_card_no", "=", card)], limit=1)
            if emp:
                vals = {}
                if not emp.work_location_id:
                    vals["work_location_id"] = loc.id
                if not emp.address_home_id:
                    partner = env["res.partner"].create({
                        "name": emp.name or card,
                        "company_id": company.id,
                        "type": "contact",
                        "mobile": "0171%07d" % (abs(hash(card)) % 10000000),
                        "mobile_customer_type": "employee",
                    })
                    vals["address_home_id"] = partner.id
                if not emp.company_id:
                    vals["company_id"] = company.id
                if vals:
                    emp.write(vals)
            else:
                partner = env["res.partner"].create({
                    "name": "UAT %s" % card,
                    "company_id": company.id,
                    "type": "contact",
                    "mobile": "0171%07d" % (abs(hash(card)) % 10000000),
                    "mobile_customer_type": "employee",
                })
                env["hr.employee"].create({
                    "name": "UAT %s" % card,
                    "id_card_no": card,
                    "company_id": company.id,
                    "work_location_id": loc.id,
                    "address_home_id": partner.id,
                })
        cr.commit()
        print("ok")
'''
    proc = subprocess.run(
        ['/odoo/env38/bin/python', '-c', code, sys.argv[2], json.dumps(rows)],
        cwd='/odoo',
        capture_output=True,
        text=True,
        env={**os.environ, 'PYTHONPATH': '/odoo/odoo-13'},
    )
    if proc.returncode != 0 or 'ok' not in proc.stdout:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        _fail('precheck.wbl_employees', 'ensure failed')


def _verify_wbl_shapes(wbl_db, keys):
    import os
    import subprocess
    code = _WBL_BOOT + r'''
with ctx:
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        keys = json.loads(sys.argv[2])
        out = {}
        company_partner = env.user.company_id.partner_id
        for key in keys:
            move = env["account.move"].search([("ref", "=", key)], limit=1)
            info = {"errors": [], "set_expense_location": False,
                    "debit_has_location": False}
            if not move:
                info["errors"].append("missing move")
                out[key] = info
                continue
            if move.state != "draft":
                info["errors"].append("state=%s" % move.state)
            if move.journal_id.code != "JRV":
                info["errors"].append("journal=%s" % move.journal_id.code)
            debit = move.line_ids.filtered(lambda l: l.debit)
            credit = move.line_ids.filtered(lambda l: l.credit)
            if len(debit) != 1:
                info["errors"].append("debit lines=%s" % len(debit))
            if not credit:
                info["errors"].append("no credits")
            if debit and debit.partner_id != company_partner:
                info["errors"].append("debit partner not company")
            if any(c.account_id.code != "22410000-007" for c in credit):
                info["errors"].append("credit account wrong")
            total_d = sum(debit.mapped("debit"))
            total_c = sum(credit.mapped("credit"))
            if abs(total_d - total_c) > 0.01:
                info["errors"].append("unbalanced %s/%s" % (total_d, total_c))
            # Project expense account
            if debit and debit.account_id.code == "51120000-002":
                info["set_expense_location"] = True
            if debit and "location_id" in debit._fields:
                info["debit_has_location"] = bool(debit.location_id)
            out[key] = info
        print(json.dumps(out))
'''
    proc = subprocess.run(
        ['/odoo/env38/bin/python', '-c', code, wbl_db, json.dumps(keys)],
        cwd='/odoo',
        capture_output=True,
        text=True,
        env={**os.environ, 'PYTHONPATH': '/odoo/odoo-13'},
    )
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip().startswith('{')]
    if proc.returncode != 0 or not lines:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        _fail('uat.3_jrv_shape', 'verify subprocess failed')
    return json.loads(lines[-1])


def _delete_wbl_move(wbl_db, key):
    import os
    import subprocess
    code = _WBL_BOOT + r'''
with ctx:
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        move = env["account.move"].search([("ref", "=", sys.argv[2])], limit=1)
        if move:
            if move.state != "draft":
                move.button_cancel()
            move.unlink()
        cr.commit()
        print("deleted")
'''
    proc = subprocess.run(
        ['/odoo/env38/bin/python', '-c', code, wbl_db, key],
        cwd='/odoo',
        capture_output=True,
        text=True,
        env={**os.environ, 'PYTHONPATH': '/odoo/odoo-13'},
    )
    if proc.returncode != 0 or 'deleted' not in proc.stdout:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        _fail('uat.6_delete', 'could not delete move')


def _break_wbl_employee_card(wbl_db, card):
    """Clear partner on employee; return id_card_no."""
    import os
    import subprocess
    code = _WBL_BOOT + r'''
with ctx:
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        emp = env["hr.employee"].search([("id_card_no", "=", sys.argv[2])], limit=1)
        if emp:
            emp.write({"address_home_id": False})
        cr.commit()
        print("broken")
'''
    proc = subprocess.run(
        ['/odoo/env38/bin/python', '-c', code, wbl_db, card],
        cwd='/odoo',
        capture_output=True,
        text=True,
        env={**os.environ, 'PYTHONPATH': '/odoo/odoo-13'},
    )
    if proc.returncode != 0 or 'broken' not in proc.stdout:
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        _fail('uat.8_incomplete', 'could not break employee')
    return card


def _break_wbl_employee(wbl_db, slips):
    card = (slips[0].employee_id.identification_id or '').strip()
    return _break_wbl_employee_card(wbl_db, card)


def _restore_wbl_employee(wbl_db, card):
    import os
    import subprocess
    code = _WBL_BOOT + r'''
with ctx:
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        emp = env["hr.employee"].search([("id_card_no", "=", sys.argv[2])], limit=1)
        if emp and not emp.address_home_id:
            partner = env["res.partner"].create({
                "name": emp.name or sys.argv[2],
                "company_id": env.user.company_id.id,
                "type": "contact",
                "mobile": "01718880001",
                "mobile_customer_type": "employee",
            })
            emp.write({"address_home_id": partner.id})
        cr.commit()
        print("restored")
'''
    subprocess.run(
        ['/odoo/env38/bin/python', '-c', code, wbl_db, card],
        cwd='/odoo',
        capture_output=True,
        text=True,
        env={**os.environ, 'PYTHONPATH': '/odoo/odoo-13'},
    )


if __name__ == '__main__':
    main()
