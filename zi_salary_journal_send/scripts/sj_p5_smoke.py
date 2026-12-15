#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P5 helpers — run under the matching Odoo Python.

  # on HRMS (Odoo 18 / env310):
  python sj_p5_smoke.py build HRMS_sj_p5 /tmp/sj_p5_payload.json

  # on WBL (Odoo 13 / env38):
  python sj_p5_smoke.py apply WBL_sj_p5 /tmp/sj_p5_payload.json
"""
from __future__ import print_function

import json
import sys

try:
    from contextlib import nullcontext
except ImportError:
    from contextlib import contextmanager

    @contextmanager
    def nullcontext():
        yield


def _boot(conf_path, db_name, http_port):
    import odoo
    from odoo.tools import config

    config.parse_config([
        '--config=%s' % conf_path,
        '-d', db_name,
        '--http-port=%s' % http_port,
        '--workers=0',
    ])
    return odoo.registry(db_name)


def _company(env):
    if hasattr(env, 'company'):
        return env.company
    return env.user.company_id


def _env_context():
    import odoo
    manage = getattr(odoo.api.Environment, 'manage', None)
    return manage() if manage else nullcontext()


def cmd_build(db_name, out_path):
    import odoo

    registry = _boot('/odoo/confs/abm-hrms.conf', db_name, 18997)
    with registry.cursor() as cr:
        env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
        company = env['res.company'].search([('name', 'ilike', 'Water Bird')], limit=1)
        if not company:
            raise SystemExit('WBL company missing on HRMS clone')
        env['zi.salary.journal.account.map.defaults'].ensure_defaults(company)
        env['zi.salary.journal.layout.config'].ensure_defaults(company)
        env['zi.salary.journal.bank.map'].ensure_wbl_defaults(company)

        pay_rule = env['hr.salary.rule'].search([('code', '=', 'PAY')], limit=1)
        structure = env['hr.payroll.structure'].search([
            ('company_id', '=', company.id),
            ('name', 'ilike', 'Administrative'),
        ], limit=1)
        if not pay_rule or not structure:
            raise SystemExit('PAY rule or Administrative structure missing')

        Map = env['zi.salary.journal.account.map']
        if not Map.search([
            ('company_id', '=', company.id),
            ('structure_id', '=', structure.id),
            ('salary_rule_id', '=', pay_rule.id),
            ('location_scope', '=', 'structure'),
        ], limit=1):
            Map.create({
                'company_id': company.id,
                'structure_id': structure.id,
                'salary_rule_id': pay_rule.id,
                'location_scope': 'structure',
                'debit_account_code': '52170000-001',
                'credit_account_code': '22410000-007',
            })

        Instance = env['s2s.instance']
        peer = Instance.search([('code', '=', 'WBL')], limit=1)
        if not peer:
            peer = Instance.create({
                'name': 'Water Birds',
                'code': 'WBL',
                'domain': 'http://127.0.0.1:8089',
            })
        company.s2s_instance_id = peer
        outbound = env['s2s.outbound'].search([('instance_id', '=', peer.id)], limit=1)
        if not outbound:
            env['s2s.outbound'].create({
                'instance_id': peer.id,
                'token_input': 'p5-smoke-token',
                'active': True,
            })
        else:
            outbound.sudo().with_context(s2s_password_confirmed=True).write({'active': True})

        Location = env['hr.work.location']
        loc = Location.search([
            ('company_id', '=', company.id),
            ('location_code', '!=', False),
        ], limit=1)
        if not loc:
            address = env['res.partner'].create({'name': 'P5 loc'})
            loc = Location.create({
                'name': 'P5 HQ',
                'address_id': address.id,
                'company_id': company.id,
                'location_code': 'P5-HQ',
            })

        card = '498'
        employee = env['hr.employee'].search([
            ('identification_id', '=', card),
            ('company_id', '=', company.id),
        ], limit=1)
        if not employee:
            employee = env['hr.employee'].create({
                'name': 'P5 Smoke Emp',
                'identification_id': card,
                'company_id': company.id,
                'work_location_id': loc.id,
            })
        else:
            employee.work_location_id = loc

        contract = env['hr.contract'].search([
            ('employee_id', '=', employee.id),
            ('state', '=', 'open'),
        ], limit=1)
        if not contract:
            contract = env['hr.contract'].create({
                'name': 'P5 contract',
                'employee_id': employee.id,
                'company_id': company.id,
                'wage': 1000.0,
                'state': 'open',
                'struct_id': structure.id,
                'date_start': '2026-01-01',
            })

        batch = env['hr.payslip.run'].create({
            'name': 'P5_Smoke_Batch',
            'date_start': '2026-06-26',
            'date_end': '2026-07-25',
        })
        slip = env['hr.payslip'].create({
            'name': 'P5 smoke slip',
            'employee_id': employee.id,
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
            'amount': 1234.0,
            'quantity': 1.0,
            'rate': 100.0,
            'employee_id': employee.id,
            'contract_id': contract.id,
        })
        slip.write({'state': 'done'})
        batch.write({'state': 'confirm'})

        Send = env['zi.salary.journal.send']
        slices = Send.build_slices(payslip_run=batch)
        if not slices:
            raise SystemExit('No slices built on HRMS clone')
        payload = Send.payload_for_slice(slices[0])
        payload['idempotency_key'] = 'P5|smoke|%s|%s' % (
            batch.id, payload['idempotency_key'],
        )
        cr.commit()

    with open(out_path, 'w') as handle:
        json.dump(payload, handle)
    print('Wrote payload to %s (%s emp, total key=%s)' % (
        out_path,
        len(payload['employees']),
        payload['idempotency_key'][:60],
    ))


def cmd_apply(db_name, in_path):
    import odoo

    with open(in_path) as handle:
        payload = json.load(handle)

    registry = _boot('/odoo/confs/wbl-conf.conf', db_name, 18088)
    # Odoo 13 requires Environment.manage(); Odoo 18 does not.
    with _env_context():
        with registry.cursor() as cr:
            env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
            company = _company(env)
            card = payload['employees'][0]['id_card_no']
            employee = env['hr.employee'].search([('id_card_no', '=', card)], limit=1)
            if not employee:
                loc = env['stock.location'].search([('store_no', '!=', False)], limit=1)
                if not loc:
                    loc = env['stock.location'].create({
                        'name': 'P5 Loc',
                        'usage': 'internal',
                        'store_no': 'P5-HQ',
                    })
                partner = env['res.partner'].create({
                    'name': 'P5 Smoke Emp',
                    'company_id': company.id,
                    'type': 'contact',
                    'mobile': '01719999001',
                    'mobile_customer_type': 'employee',
                })
                env['hr.employee'].create({
                    'name': 'P5 Smoke Emp',
                    'id_card_no': card,
                    'company_id': company.id,
                    'work_location_id': loc.id,
                    'address_home_id': partner.id,
                })
            else:
                if not employee.work_location_id or not employee.address_home_id:
                    raise SystemExit(
                        'Employee %s incomplete on WBL (need work_location + partner)' % card
                    )

            result = env['zi.salary.journal.receive'].apply(payload)
            again = env['zi.salary.journal.receive'].apply(payload)
            if result.get('outcome') != 'created':
                raise SystemExit('Expected created, got %s' % result)
            if again.get('outcome') != 'already_exists':
                raise SystemExit('Expected already_exists, got %s' % again)
            move = env['account.move'].browse(result['move_id'])
            if move.state != 'draft' or move.journal_id.code != 'JRV':
                raise SystemExit('Bad move state/journal: %s %s' % (
                    move.state, move.journal_id.code,
                ))
            cr.commit()
            print('P5 smoke OK move=%s lines=%s total_debit=%s' % (
                move.name,
                len(move.line_ids),
                sum(move.line_ids.mapped('debit')),
            ))



def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ('build', 'apply'):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    cmd, db_name, path = sys.argv[1], sys.argv[2], sys.argv[3]
    if cmd == 'build':
        cmd_build(db_name, path)
    else:
        cmd_apply(db_name, path)


if __name__ == '__main__':
    main()
