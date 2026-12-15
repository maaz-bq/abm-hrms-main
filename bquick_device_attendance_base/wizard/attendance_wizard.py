import logging

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import timedelta
import time

_logger = logging.getLogger(__name__)

# Keep each queue_job under prod limit_time_real (often 600s).
MAP_ATTENDANCE_BATCH_SIZE = 200


class AttendanceWizard(models.TransientModel):
    _name = 'attendance.wizard'
    _description = 'Attendance Wizard'

    @api.model
    def _get_all_device_ids(self):
        all_devices = self.env['attendance.device'].search([('state', '=', 'confirmed')])
        if all_devices:
            return all_devices.ids
        else:
            return []

    device_ids = fields.Many2many('attendance.device', string='Devices', default=_get_all_device_ids, domain=[('state', '=', 'confirmed')])
    fix_attendance_valid_before_synch = fields.Boolean(string='Fix Attendance Valid', help="If checked, Odoo will recompute all attendance data for their valid"
                                                     " before synchronizing with HR Attendance (upon you hit the 'Synchronize Attendance' button)")

    # manual from base wizard
    def action_download_attendance(self):
        if not self.device_ids:
            raise UserError(_('You must select at least one device to continue!'))
        self.device_ids.action_attendance_download()

    def cron_download_device_attendance(self):
        devices = self.env['attendance.device'].sudo().search([('state', '=', 'confirmed')])

        for device in devices:
            try:
                device.action_attendance_download()
            except:
                continue

            self.env.cr.commit()
            time.sleep(2)

        #-------- sync after downlaod
        ### Need to implement async - Matiar
        self.with_delay(
            channel="root.attendance",
            description="Map employees to attendance",
        ).cron_map_employees_to_attendance()

    def cron_map_employees_to_attendance(self):
        """
        Map valid, unprocessed device punches to hr.attendance.

        Only rows with valid=True and process_flag=False are considered (same
        validity gate as Synchronize Attendance). Matches employees via
        device_user_id, then runs device attendance_mode processing.

        Small batches + queue_job chain so each job commits before
        limit_time_real. Permanent refuses set process_flag so the
        oldest-first queue advances.
        """
        batch_size = MAP_ATTENDANCE_BATCH_SIZE
        self.env.cr.execute("""
            SELECT
                ua.id,
                ua.user_id_of_device,
                ua.device_id
            FROM user_attendance ua
            WHERE ua.process_flag = false
                AND ua.valid = true
                AND ua.user_id_of_device IS NOT NULL
                AND ua.user_id_of_device != ''
                AND EXISTS (
                    SELECT 1
                    FROM hr_employee e
                    WHERE e.device_user_id = ua.user_id_of_device
                )
            ORDER BY ua.timestamp ASC, ua.user_id_of_device ASC
            LIMIT %s
        """, (batch_size,))
        
        unmapped_records = self.env.cr.dictfetchall()
        
        if not unmapped_records:
            _logger.info(
                "No unmapped attendance records found "
                "(process_flag=False and valid=True with matched employee)."
            )
            return
        
        # Get unique user_id_of_device values
        user_ids_of_device = list(set([r['user_id_of_device'] for r in unmapped_records]))
        
        # Build employee mapping using SQL
        placeholders = ','.join(['%s'] * len(user_ids_of_device))
        self.env.cr.execute("""
            SELECT 
                id,
                device_user_id
            FROM hr_employee
            WHERE device_user_id IN ({})
        """.format(placeholders), user_ids_of_device)
        
        employees = {row['device_user_id']: row['id'] for row in self.env.cr.dictfetchall()}
        
        # Process mappings and update records
        for idx, record in enumerate(unmapped_records, start=1):
            employee_id = employees.get(record['user_id_of_device'])
            
            if not employee_id:
                # Race: employee removed between SELECT and here
                continue

            # Map employee only — process_flag is set by _determine_attendance_action_from_mode
            # after a successful hr.attendance create/update (so failed/skipped punches retry).
            self.env.cr.execute("""
                UPDATE user_attendance
                SET employee_id = %s
                WHERE id = %s
            """, (employee_id, record['id']))
            
            # Determine attendance action based on device attendance mode (right after employee mapping)
            # Only process if device_id is not null
            if record['device_id']:
                user_attendance = self.env['user.attendance'].sudo().browse(record['id'])
                if user_attendance.exists():
                    # Forward overnight attach may have already consumed this punch
                    user_attendance.invalidate_recordset(['process_flag', 'hr_attendance_id'])
                    if user_attendance.process_flag:
                        continue
                    user_attendance._determine_attendance_action_from_mode()
            else:
                self.env.cr.execute("""
                    UPDATE user_attendance
                    SET process_flag = true
                    WHERE id = %s
                """, (record['id'],))

            if idx % 100 == 0:
                self.env.invalidate_all()

        # Do not cr.commit() here: this method runs via with_delay() / queue_job,
        # which forbids mid-job commits. The job runner commits on success.
        _logger.info(
            "Employee mapping completed for %d records." % len(unmapped_records)
        )

        if len(unmapped_records) >= batch_size:
            self.with_delay(
                channel="root.attendance",
                description="Map employees to attendance (continue)",
            ).cron_map_employees_to_attendance()

    def sync_attendance(self):
        """
        This method will synchronize all downloaded attendance data with Odoo attendance data.
        It do not download attendance data from the devices.
        """
        if self.fix_attendance_valid_before_synch:
            self.action_fix_user_attendance_valid()

        synch_ignore_constraints = self.env.context.get('synch_ignore_constraints', False)

        error_msg = {}
        HrAttendance = self.env['hr.attendance'].with_context(synch_ignore_constraints=synch_ignore_constraints)

        unsync_data = self.env['user.attendance'].sudo().search([
            ('valid', '=', True),
            ('employee_id', '!=', False),
            ('process_flag', '=', False)], order='timestamp ASC', limit=5000)

        for uatt in unsync_data:
            employee = uatt.user_id.employee_id
            uatt_timestamp = uatt.timestamp

            att_date = uatt_timestamp.date()
            attendance_type = uatt.attendance_type

            calendar_id = employee.contract_id.resource_calendar_id or False
            is_over_ride_day = False
            if calendar_id:
                is_over_ride_day = calendar_id.is_over_ride_day

            manual_flag = 0
            if attendance_type == '20':
                manual_flag = 1

            hr_attendance = HrAttendance.sudo().search(
                [('employee_id', '=', employee.id), ('attendance_date', '=', att_date)],
                limit=1)
            if hr_attendance:
                try:
                    check_in = hr_attendance[0].check_in
                    check_out = hr_attendance[0].check_out
                    manual_flag_exist = hr_attendance[0].manual_flag
                    punch_count = hr_attendance[0].punch_count

                    if manual_flag_exist == 1:
                        manual_flag = 1

                    if uatt_timestamp > check_in:
                        if check_out == None or check_out == '' or uatt_timestamp > check_out:
                            hr_attendance.with_context(synch_ignore_constraints=synch_ignore_constraints).sudo().write({
                                'check_out': uatt_timestamp,
                                'checkout_device_id': uatt.device_id.id,
                                'out_mode': 'device',
                                'manual_flag': manual_flag,
                                'punch_count': punch_count + 1,
                            })

                    else:
                        hr_attendance.with_context(synch_ignore_constraints=synch_ignore_constraints).sudo().write({
                            'check_in': uatt_timestamp,
                            'checkin_device_id': uatt.device_id.id,
                            'in_mode': 'device',
                            'manual_flag': manual_flag,
                            'punch_count': punch_count + 1,
                        })

                except ValidationError as e:
                    if uatt.device_id not in error_msg:
                        error_msg[uatt.device_id] = ""

                    msg = ""
                    att_check_time = fields.Datetime.context_timestamp(uatt, uatt_timestamp)
                    msg += str(e) + "<br />"
                    msg += _("'Check Out' time cannot be earlier than 'Check In' time. Debug information:<br />"
                             "* Employee: <strong>%s</strong><br />"
                             "* Type: %s<br />"
                             "* Attendance Check Time: %s<br />") % (
                               employee.name, uatt.type, fields.Datetime.to_string(att_check_time))
                    _logger.error(msg)
                    error_msg[uatt.device_id] += msg

            else:
                # create hr attendance data
                uatt_timestamp_out = uatt_timestamp + timedelta(minutes=1)

                vals = {
                    'employee_id': employee.id,
                    'attendance_date': att_date,
                    'check_in': uatt_timestamp,
                    'checkin_device_id': uatt.device_id.id,
                    'check_out': uatt_timestamp_out,
                    'in_mode': 'device',
                    'out_mode': 'device',
                    'manual_flag': manual_flag,
                    'punch_count': 1,
                    'is_over_ride_day': is_over_ride_day,
                }
                if calendar_id:
                    vals['resource_calendar_id'] = calendar_id.id
                hr_attendance = HrAttendance.sudo().create(vals)

            if hr_attendance:
                uatt.write({
                    'hr_attendance_id': hr_attendance.id,
                    'process_flag': True
                })

        if bool(error_msg):
            for device in error_msg.keys():
                if not device.debug_message:
                    continue
                device.message_post(body=error_msg[device])

    def clear_attendance(self):
        if not self.device_ids:
            raise UserError(_('You must select at least one device to continue!'))
        if not self.env.user.has_group('hr_attendance.group_hr_attendance_manager'):
            raise UserError(_('Only HR Attendance Managers can manually clear device attendance data'))

        for device in self.device_ids:
            device.clearAttendance()

    def action_fix_user_attendance_valid(self):
        self.env['user.attendance'].sudo().search([])._update_valid()
