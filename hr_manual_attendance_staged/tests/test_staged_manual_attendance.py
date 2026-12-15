from datetime import date, datetime, timedelta
from uuid import uuid4

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestStagedManualAttendanceApproval(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ManualAttendance = cls.env['hr.manual.attendance']
        cls.ManualAttendanceBatch = cls.env['hr.manual.attendance.batches']
        cls.ApproverLine = cls.env['hr.employee.holidays.approver']
        cls.uid = uuid4().hex[:8]
        cls._attendance_day_offset = 0

        cls.company = cls.env.company

        cls.employee_user = cls._create_user(f'ma.employee.{cls.uid}')
        cls.supervisor_user = cls._create_user(f'ma.supervisor.{cls.uid}')
        cls.supervisor2_user = cls._create_user(f'ma.supervisor2.{cls.uid}')
        cls.hr_user = cls._create_user(f'ma.hr.{cls.uid}')
        cls.audit_user = cls._create_user(f'ma.audit.{cls.uid}')
        cls.hohr_user = cls._create_user(f'ma.hohr.{cls.uid}')
        cls.outsider_user = cls._create_user(f'ma.outsider.{cls.uid}')

        cls.employee = cls._create_employee('MA Employee', cls.employee_user)
        cls.supervisor = cls._create_employee('MA Supervisor', cls.supervisor_user)
        cls.supervisor2 = cls._create_employee('MA Supervisor Two', cls.supervisor2_user)

        cls.hr_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_hr_approver').id)]
        cls.audit_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_audit_approver').id)]
        cls.hohr_user.groups_id = [(4, cls.env.ref('hr_staged_approval.group_head_hr_approver').id)]
        cls.hr_user.groups_id = [(4, cls.env.ref('hr_attendance.group_hr_attendance_officer').id)]
        cls.hr_user.groups_id = [(4, cls.env.ref('hr_attendance.group_hr_attendance_manager').id)]
        cls.supervisor_user.groups_id = [
            (4, cls.env.ref('hr_attendance.group_hr_attendance_officer').id),
            (4, cls.env.ref('hr_attendance.group_hr_attendance_manager').id),
        ]
        cls._align_test_operating_units()

    @classmethod
    def _align_test_operating_units(cls):
        if 'operating.unit' not in cls.env:
            return
        partner = cls.env['res.partner'].create({
            'name': f'MA Test OU Partner {cls.uid}',
        })
        ou = cls.env['operating.unit'].create({
            'name': f'MA Test OU {cls.uid}',
            'code': f'MA{cls.uid[:4]}',
            'company_id': cls.company.id,
            'partner_id': partner.id,
        })
        cls.employee.write({
            'default_operating_unit_id': ou.id,
            'operating_unit_ids': [(6, 0, [ou.id])],
        })
        for user in (
            cls.employee_user,
            cls.supervisor_user,
            cls.supervisor2_user,
            cls.hr_user,
            cls.audit_user,
            cls.hohr_user,
            cls.outsider_user,
        ):
            user.write({
                'assigned_operating_unit_ids': [(6, 0, [ou.id])],
                'default_operating_unit_id': ou.id,
            })

    @classmethod
    def _create_user(cls, login):
        return cls.env['res.users'].create({
            'name': login,
            'login': login,
            'email': f'{login}@example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id])],
        })

    @classmethod
    def _create_employee(cls, name, user):
        return cls.env['hr.employee'].create({
            'name': name,
            'company_id': cls.company.id,
            'user_id': user.id,
        })

    def _attendance_times(self, day_offset=0):
        base_day = 1 + (int(self.uid[:4], 16) % 28)
        attendance_day = date(2024, 3, base_day) + timedelta(days=day_offset)
        check_in = datetime(attendance_day.year, attendance_day.month, attendance_day.day, 8, 0, 0)
        check_out = datetime(attendance_day.year, attendance_day.month, attendance_day.day, 17, 0, 0)
        return check_in, check_out

    def _set_supervisor_chain(self, *approvers):
        self.employee.holidays_approvers.unlink()
        for sequence, approver in enumerate(approvers, start=1):
            self.ApproverLine.create({
                'employee': self.employee.id,
                'approver': approver.id,
                'sequence': sequence,
            })

    def _create_manual_attendance(self):
        self._attendance_day_offset += 1
        check_in, check_out = self._attendance_times(day_offset=self._attendance_day_offset)
        return self.ManualAttendance.create({
            'employee_id': self.employee.id,
            'sign_type': 'both',
            'check_in': check_in,
            'check_out': check_out,
            'reason': 'Device failure',
        })

    def _create_batch(self, line_count=1, day_offset=0):
        line_vals = []
        for index in range(line_count):
            check_in, check_out = self._attendance_times(day_offset=day_offset + index)
            line_vals.append({
                'employee_id': self.employee.id,
                'sign_type': 'both',
                'check_in': check_in,
                'check_out': check_out,
                'reason': f'Batch line {index + 1}',
            })
        return self.ManualAttendanceBatch.create({
            'employee_id': self.employee.id,
            'reason': 'Batch request',
            'line_ids': [(0, 0, vals) for vals in line_vals],
        })

    def _create_batch_for_employee(self, employee, user, day_offset):
        check_in, check_out = self._attendance_times(day_offset=day_offset)
        return self.ManualAttendanceBatch.with_user(user).create({
            'employee_id': employee.id,
            'reason': 'Staged approver batch',
            'line_ids': [(0, 0, {
                'employee_id': employee.id,
                'sign_type': 'both',
                'check_in': check_in,
                'check_out': check_out,
                'reason': 'Staged approver batch line',
            })],
        })

    def _approve_through_hohr(self, record):
        result = record.with_user(self.hr_user).action_approve()
        if isinstance(result, dict):
            self._confirm_hr_bypass(record, self.hr_user)
        record.with_user(self.audit_user).action_approve()
        record.with_user(self.hohr_user).action_approve()

    def _confirm_hr_bypass(self, record, user, reason='Bypass remaining supervisors', attachment_ids=None):
        result = record.with_user(user).action_approve()
        self.assertIsInstance(result, dict)
        wizard = self.env['hr.staged.approval.bypass.wizard'].with_user(user).create({
            'res_model': record._name,
            'res_id': record.id,
            'reason': reason,
            'attachment_ids': [(6, 0, attachment_ids or [])],
        })
        wizard.action_confirm()

    def test_officer_employee_domain_supervised_and_self(self):
        officer_user = self._create_user(f'ma.officer.only.{self.uid}')
        officer_user.groups_id = [(4, self.env.ref('hr_attendance.group_hr_attendance_officer').id)]
        officer = self._create_employee('MA Officer Only', officer_user)
        self._set_supervisor_chain(officer)
        outsider = self._create_employee('MA Outsider Employee', self.outsider_user)

        domain = self.ManualAttendance.with_user(officer_user)._get_manual_attendance_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertIn(officer, selectable)
        self.assertNotIn(outsider, selectable)

        batch_domain = self.ManualAttendanceBatch.with_user(officer_user)._get_manual_attendance_employee_domain()
        batch_selectable = self.env['hr.employee'].sudo().search(batch_domain)
        self.assertIn(self.employee, batch_selectable)
        self.assertNotIn(outsider, batch_selectable)

    def test_staged_approvers_create_batches_and_read_lines_for_any_company_employee(self):
        outsider = self._create_employee('MA Non-supervised Employee', self.outsider_user)
        staged_users = []
        for group_xmlid in (
            'hr_staged_approval.group_hr_approver',
            'hr_staged_approval.group_audit_approver',
            'hr_staged_approval.group_head_hr_approver',
        ):
            user = self._create_user(f'ma.staged.create.{group_xmlid.rsplit(".", 1)[-1]}.{self.uid}')
            user.groups_id = [(4, self.env.ref(group_xmlid).id)]
            staged_users.append(user)

        for offset, user in enumerate(staged_users, start=110):
            batch = self._create_batch_for_employee(outsider, user, offset)
            self.assertEqual(batch.employee_id, outsider)
            visible_lines = self.ManualAttendance.with_user(user).search([
                ('parent_id', '=', batch.id),
            ])
            self.assertEqual(len(visible_lines), 1)
            self.assertEqual(visible_lines.employee_id, outsider)

    def test_supervisor_cannot_create_batch_for_non_supervised_employee(self):
        outsider = self._create_employee('MA Unsupervised Employee', self.outsider_user)
        supervisor_user = self._create_user(f'ma.supervisor.create.{self.uid}')
        supervisor_user.groups_id = [(
            4,
            self.env.ref('hr_attendance.group_hr_attendance_officer').id,
        )]
        with self.assertRaises(AccessError):
            self._create_batch_for_employee(outsider, supervisor_user, 120)

    def test_staged_approver_cannot_create_batch_or_line_for_disallowed_company(self):
        staged_user = self._create_user(f'ma.staged.company.{self.uid}')
        staged_user.groups_id = [(
            4,
            self.env.ref('hr_staged_approval.group_hr_approver').id,
        )]
        company = self.env['res.company'].create({
            'name': f'MA Outside Company {self.uid}',
            'currency_id': self.env.ref('base.USD').id,
        })
        employee = self.env['hr.employee'].create({
            'name': f'MA Outside Company Employee {self.uid}',
            'company_id': company.id,
        })
        with self.assertRaises(AccessError):
            self._create_batch_for_employee(employee, staged_user, 130)

        check_in, check_out = self._attendance_times(day_offset=131)
        with self.assertRaises(AccessError):
            self.ManualAttendance.with_user(staged_user).create({
                'employee_id': employee.id,
                'sign_type': 'both',
                'check_in': check_in,
                'check_out': check_out,
                'reason': 'Outside company staged attendance',
            })

    def test_manager_employee_domain_includes_all_company_employees(self):
        manager_user = self._create_user(f'ma.manager.domain.{self.uid}')
        manager_user.groups_id = [(4, self.env.ref('hr_attendance.group_hr_attendance_manager').id)]
        outsider = self._create_employee('MA Outsider For Manager', self.outsider_user)

        domain = self.ManualAttendance.with_user(manager_user)._get_manual_attendance_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertIn(self.supervisor, selectable)
        self.assertIn(outsider, selectable)

    def test_manual_attendance_supervisor_then_groups(self):
        self._set_supervisor_chain(self.supervisor)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertEqual(request.approval_stage, 'supervisor')
        request.with_user(self.supervisor_user).action_approve()
        self.assertEqual(request.approval_stage, 'hr')

        request.with_user(self.hr_user).action_approve()
        self.assertEqual(request.approval_stage, 'audit')
        request.with_user(self.audit_user).action_approve()
        self.assertEqual(request.approval_stage, 'hohr')
        request.with_user(self.hohr_user).action_approve()

        self.assertEqual(request.state, 'validate')
        self.assertFalse(request.approval_stage)

    def test_hr_created_manual_attendance_skips_supervisor(self):
        self._set_supervisor_chain(self.supervisor)
        request = self._create_manual_attendance()
        request.with_user(self.hr_user).action_confirm()

        self.assertEqual(request.approval_stage, 'hr')
        self.assertFalse(request.pending_approver)

    def test_empty_supervisor_chain_starts_at_hr(self):
        self.employee.holidays_approvers.unlink()
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertEqual(request.approval_stage, 'hr')
        self.assertFalse(request.pending_approver)

    def test_hr_bypass_skips_remaining_supervisors(self):
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        request.with_user(self.supervisor_user).action_approve()
        self.assertEqual(request.pending_approver, self.supervisor2)

        self._confirm_hr_bypass(request, self.hr_user)
        self.assertEqual(request.approval_stage, 'audit')
        self.assertFalse(request.pending_approver)

        request.with_user(self.audit_user).action_approve()
        request.with_user(self.hohr_user).action_approve()
        self.assertEqual(request.state, 'validate')

    def test_approbations_log_approval_stages(self):
        self._set_supervisor_chain(self.supervisor)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        request.with_user(self.supervisor_user).action_approve()
        self._approve_through_hohr(request)

        stages = request.approbations_ids.filtered('approval_stage').mapped('approval_stage')
        self.assertEqual(stages, ['supervisor', 'hr', 'audit', 'hohr'])

    def test_wrong_user_cannot_approve_hr_stage(self):
        self.employee.holidays_approvers.unlink()
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertEqual(request.approval_stage, 'hr')
        with self.assertRaises(AccessError):
            request.with_user(self.supervisor_user).action_approve()

    def test_user_can_approve_at_hr_stage(self):
        self.employee.holidays_approvers.unlink()
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertEqual(request.approval_stage, 'hr')
        self.assertTrue(request.with_user(self.hr_user)._user_can_approve_staged())
        self.assertFalse(request.with_user(self.outsider_user)._user_can_approve_staged())

    def test_batch_supervisor_then_groups(self):
        self._set_supervisor_chain(self.supervisor)
        batch = self._create_batch(line_count=2, day_offset=1)
        batch.with_user(self.employee_user).action_confirm()

        self.assertEqual(batch.approval_stage, 'supervisor')
        self.assertTrue(all(line.state == 'confirm' for line in batch.line_ids))

        batch.with_user(self.supervisor_user).action_approve()
        self.assertEqual(batch.approval_stage, 'hr')
        self._approve_through_hohr(batch)

        self.assertEqual(batch.state, 'validate')
        self.assertTrue(all(line.state == 'validate' for line in batch.line_ids))
        self.assertFalse(batch.approval_stage)

    def test_hr_created_batch_skips_supervisor(self):
        self._set_supervisor_chain(self.supervisor)
        batch = self._create_batch(day_offset=2)
        batch.with_user(self.hr_user).action_confirm()

        self.assertEqual(batch.approval_stage, 'hr')
        self.assertFalse(batch.pending_approver)

    def test_batch_line_cannot_be_approved_directly(self):
        self._set_supervisor_chain(self.supervisor)
        batch = self._create_batch(day_offset=3)
        batch.with_user(self.employee_user).action_confirm()
        line = batch.line_ids[0]

        with self.assertRaises(UserError):
            line.with_user(self.supervisor_user).action_approve()

    def test_employee_can_confirm_with_cross_ou_supervisor(self):
        """Submitters must read pending approvers outside their operating unit."""
        partner_a = self.env['res.partner'].create({'name': f'OU A {self.uid}'})
        partner_b = self.env['res.partner'].create({'name': f'OU B {self.uid}'})
        ou_a = self.env['operating.unit'].create({
            'name': f'OU A {self.uid}',
            'code': f'OUA{self.uid[:4]}',
            'company_id': self.company.id,
            'partner_id': partner_a.id,
        })
        ou_b = self.env['operating.unit'].create({
            'name': f'OU B {self.uid}',
            'code': f'OUB{self.uid[:4]}',
            'company_id': self.company.id,
            'partner_id': partner_b.id,
        })

        self.employee.write({'default_operating_unit_id': ou_a.id})
        self.supervisor.write({'default_operating_unit_id': ou_b.id})
        self.employee_user.write({
            'assigned_operating_unit_ids': [(6, 0, [ou_a.id])],
            'default_operating_unit_id': ou_a.id,
        })
        self.supervisor_user.write({
            'assigned_operating_unit_ids': [(6, 0, [ou_b.id])],
            'default_operating_unit_id': ou_b.id,
        })

        self._set_supervisor_chain(self.supervisor)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertEqual(request.state, 'confirm')
        self.assertEqual(request.pending_approver, self.supervisor)
        self.assertEqual(request.approval_stage, 'supervisor')
        self.assertTrue(request.with_user(self.employee_user).pending_approver_user)

    def test_hr_bypass_opens_wizard(self):
        self._set_supervisor_chain(self.supervisor)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        result = request.with_user(self.hr_user).action_approve()
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('res_model'), 'hr.staged.approval.bypass.wizard')
        self.assertEqual(request.approval_stage, 'supervisor')

    def test_hr_bypass_from_first_supervisor(self):
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self._confirm_hr_bypass(request, self.hr_user)
        self.assertEqual(request.approval_stage, 'audit')
        self.assertFalse(request.pending_approver)

    def test_hr_bypass_log_note_with_attachments(self):
        self._set_supervisor_chain(self.supervisor)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        attachment = self.env['ir.attachment'].create({
            'name': 'ma-bypass.pdf',
            'type': 'binary',
            'datas': 'dGVzdA==',
        })
        self._confirm_hr_bypass(
            request,
            self.hr_user,
            reason='Batch bypass evidence',
            attachment_ids=[attachment.id],
        )
        note = request.message_ids.filtered(
            lambda message: 'HR bypass: Batch bypass evidence' in (message.body or '')
        )
        self.assertTrue(note)
        self.assertIn(attachment, note.attachment_ids)

    def test_hr_bypass_rejects_multiple_records(self):
        self._set_supervisor_chain(self.supervisor)
        request_one = self._create_manual_attendance()
        request_two = self._create_manual_attendance()
        request_one.with_user(self.employee_user).action_confirm()
        request_two.with_user(self.employee_user).action_confirm()

        with self.assertRaises(UserError):
            (request_one | request_two).with_user(self.hr_user).action_approve()

    def test_can_edit_staged_fields_supervisor_stage(self):
        self._set_supervisor_chain(self.supervisor)
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertTrue(request.with_user(self.supervisor_user).can_edit_staged_fields)
        self.assertTrue(request.with_user(self.hr_user).can_edit_staged_fields)
        self.assertFalse(request.with_user(self.employee_user).can_edit_staged_fields)

    def test_can_edit_staged_fields_hr_stage(self):
        self.employee.holidays_approvers.unlink()
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        self.assertTrue(request.with_user(self.hr_user).can_edit_staged_fields)
        self.assertFalse(request.with_user(self.supervisor_user).can_edit_staged_fields)

    def test_batch_hr_bypass_skips_remaining_supervisors(self):
        self._set_supervisor_chain(self.supervisor, self.supervisor2)
        batch = self._create_batch(day_offset=4)
        batch.with_user(self.employee_user).action_confirm()

        batch.with_user(self.supervisor_user).action_approve()
        self.assertEqual(batch.pending_approver, self.supervisor2)

        self._confirm_hr_bypass(batch, self.hr_user)
        self.assertEqual(batch.approval_stage, 'audit')
        self.assertFalse(batch.pending_approver)

    def test_action_validate_clears_staged_approval_fields(self):
        self.employee.holidays_approvers.unlink()
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        admin = self.env.ref('base.user_admin')
        request.with_user(admin).action_validate()
        self.assertEqual(request.state, 'validate')
        self.assertFalse(request.approval_stage)
        self.assertFalse(request.pending_approver)

    def test_batch_action_validate_clears_staged_approval_fields(self):
        self.employee.holidays_approvers.unlink()
        batch = self._create_batch(day_offset=5)
        batch.with_user(self.employee_user).action_confirm()

        admin = self.env.ref('base.user_admin')
        batch.with_user(admin).action_validate()
        self.assertEqual(batch.state, 'validate')
        self.assertFalse(batch.approval_stage)
        self.assertTrue(all(line.state == 'validate' for line in batch.line_ids))

    def test_pending_manual_attendance_domain_matches_current_approver(self):
        self.employee.holidays_approvers.unlink()
        request = self._create_manual_attendance()
        request.with_user(self.employee_user).action_confirm()

        found = self.ManualAttendance.with_user(self.hr_user).search([
            ('state', '=', 'confirm'),
            ('current_user_is_approver', '=', True),
            ('parent_id', '=', False),
        ])
        self.assertIn(request, found)

    def test_supervisor_manual_attendance_domain_shows_all_states(self):
        self._set_supervisor_chain(self.supervisor)
        pending = self._create_manual_attendance()
        pending.with_user(self.employee_user).action_confirm()

        validated = self._create_manual_attendance()
        validated.with_user(self.employee_user).action_confirm()
        self._approve_through_hohr(validated)
        self.assertEqual(validated.state, 'validate')

        supervised = self.ManualAttendance.with_user(self.supervisor_user).search([
            ('employee_id.holidays_approvers.approver.user_id', '=', self.supervisor_user.id),
            ('parent_id', '=', False),
        ])
        self.assertIn(pending, supervised)
        self.assertIn(validated, supervised)

    def test_pending_manual_attendance_batches_domain(self):
        self.employee.holidays_approvers.unlink()
        batch = self._create_batch(day_offset=6)
        batch.with_user(self.employee_user).action_confirm()

        found = self.ManualAttendanceBatch.with_user(self.hr_user).search([
            ('state', '=', 'confirm'),
            ('current_user_is_approver', '=', True),
        ])
        self.assertIn(batch, found)

    def _supervised_batches_domain(self, user):
        return ['|',
            ('employee_id.user_id', '=', user.id),
            ('employee_id.holidays_approvers.approver.user_id', '=', user.id),
        ]

    def test_supervisor_manual_attendance_batches_domain_officer_and_own(self):
        officer_user = self._create_user(f'ma.supervisor.officer.{self.uid}')
        officer_user.groups_id = [(4, self.env.ref('hr_attendance.group_hr_attendance_officer').id)]
        officer = self._create_employee('MA Supervisor Officer', officer_user)
        self._set_supervisor_chain(officer)

        pending_batch = self._create_batch(day_offset=7)
        pending_batch.with_user(self.employee_user).action_confirm()

        validated_batch = self._create_batch(day_offset=8)
        validated_batch.with_user(self.employee_user).action_confirm()
        self._approve_through_hohr(validated_batch)
        self.assertEqual(validated_batch.state, 'validate')

        supervised = self.ManualAttendanceBatch.with_user(officer_user).search(
            self._supervised_batches_domain(officer_user),
        )
        self.assertIn(pending_batch, supervised)
        self.assertIn(validated_batch, supervised)

    def test_employee_sees_and_creates_own_supervised_batches(self):
        """Regular employees use Supervised Manual Attendance Batches for own records."""
        own_batch = self._create_batch(day_offset=9)
        other_employee = self._create_employee(
            'MA Other Batch Employee',
            self._create_user(f'ma.other.batch.{self.uid}'),
        )
        other_batch = self.ManualAttendanceBatch.create({
            'employee_id': other_employee.id,
            'reason': 'Other employee batch',
            'line_ids': [(0, 0, {
                'employee_id': other_employee.id,
                'sign_type': 'both',
                'check_in': self._attendance_times(day_offset=9)[0],
                'check_out': self._attendance_times(day_offset=9)[1],
                'reason': 'Other line',
            })],
        })

        found = self.ManualAttendanceBatch.with_user(self.employee_user).search(
            self._supervised_batches_domain(self.employee_user),
        )
        self.assertIn(own_batch, found)
        self.assertNotIn(other_batch, found)

        domain = self.ManualAttendanceBatch.with_user(
            self.employee_user,
        )._get_manual_attendance_employee_domain()
        selectable = self.env['hr.employee'].sudo().search(domain)
        self.assertIn(self.employee, selectable)
        self.assertNotIn(other_employee, selectable)

        created = self.ManualAttendanceBatch.with_user(self.employee_user).create({
            'employee_id': self.employee.id,
            'reason': 'Employee self batch',
            'line_ids': [(0, 0, {
                'employee_id': self.employee.id,
                'sign_type': 'both',
                'check_in': self._attendance_times(day_offset=10)[0],
                'check_out': self._attendance_times(day_offset=10)[1],
                'reason': 'Self line',
            })],
        })
        self.assertEqual(created.employee_id, self.employee)

    def _create_tour_batch(self):
        calendar = self.company.resource_calendar_id
        if calendar and not self.employee.resource_calendar_id:
            self.employee.resource_calendar_id = calendar.id
        return self.env['hr.manual.attendance.batches.tour'].create({
            'employee_ids': [(6, 0, [self.employee.id])],
            'date_from': date(2024, 3, 10),
            'date_to': date(2024, 3, 10),
            'reason': 'Tour batch test',
        })

    def test_tour_batch_skips_supervisor_starts_at_hr(self):
        self._set_supervisor_chain(self.supervisor)
        tour = self._create_tour_batch()
        self.assertEqual(tour.approval_stage, 'hr')

        tour.action_confirm()

        self.assertEqual(tour.approval_stage, 'hr')
        self.assertFalse(tour.pending_approver)

    def test_tour_batch_hr_audit_hohr_then_validate(self):
        self._set_supervisor_chain(self.supervisor)
        tour = self._create_tour_batch()
        tour.action_confirm()

        tour.with_user(self.hr_user).action_approve()
        self.assertEqual(tour.approval_stage, 'audit')
        tour.with_user(self.audit_user).action_approve()
        self.assertEqual(tour.approval_stage, 'hohr')
        tour.with_user(self.hohr_user).action_approve()

        self.assertEqual(tour.state, 'validate')
        self.assertFalse(tour.approval_stage)
        self.assertTrue(tour.line_ids)
        stages = tour.approbations_ids.filtered('approval_stage').mapped('approval_stage')
        self.assertEqual(stages, ['hr', 'audit', 'hohr'])

    def test_tour_batch_wrong_user_cannot_approve_hr_stage(self):
        tour = self._create_tour_batch()
        tour.action_confirm()
        with self.assertRaises(AccessError):
            tour.with_user(self.supervisor_user).action_approve()

    def test_officer_cannot_access_tour_batches(self):
        """Tour Attendance is for staged approvers / administrator, not officers."""
        officer_user = self._create_user(f'ma.tour.officer.{self.uid}')
        officer_user.groups_id = [(4, self.env.ref('hr_attendance.group_hr_attendance_officer').id)]
        Tour = self.env['hr.manual.attendance.batches.tour']

        tour = Tour.create({
            'employee_ids': [(6, 0, [self.employee.id])],
            'date_from': date(2024, 3, 11),
            'date_to': date(2024, 3, 11),
            'reason': 'Officer must not see tour',
        })
        with self.assertRaises(AccessError):
            Tour.with_user(officer_user).search([('id', '=', tour.id)])
        with self.assertRaises(AccessError):
            Tour.with_user(officer_user).create({
                'employee_ids': [(6, 0, [self.employee.id])],
                'date_from': date(2024, 3, 12),
                'date_to': date(2024, 3, 12),
                'reason': 'Officer create blocked',
            })

    def test_officer_batches_search_excludes_ou_peers(self):
        """Supervised batches must not include OU peers outside Holidays Approvers."""
        officer_user = self._create_user(f'ma.ou.officer.{self.uid}')
        officer_user.groups_id = [(4, self.env.ref('hr_attendance.group_hr_attendance_officer').id)]
        officer = self._create_employee('MA OU Officer', officer_user)
        self._set_supervisor_chain(officer)

        supervised_batch = self._create_batch(day_offset=11)
        outsider_user = self._create_user(f'ma.ou.outsider.{self.uid}')
        outsider = self._create_employee('MA OU Outsider', outsider_user)
        outsider_batch = self.ManualAttendanceBatch.create({
            'employee_id': outsider.id,
            'reason': 'OU peer not supervised',
            'line_ids': [(0, 0, {
                'employee_id': outsider.id,
                'sign_type': 'both',
                'check_in': self._attendance_times(day_offset=11)[0],
                'check_out': self._attendance_times(day_offset=11)[1],
                'reason': 'Outsider line',
            })],
        })

        visible = self.ManualAttendanceBatch.with_user(officer_user).search([])
        self.assertIn(supervised_batch, visible)
        self.assertNotIn(outsider_batch, visible)
