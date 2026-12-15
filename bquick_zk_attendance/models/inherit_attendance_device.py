from odoo import models, _
from odoo.exceptions import ValidationError

import logging
_logger = logging.getLogger(__name__)

class InheritAttendanceDevice(models.Model):
    _inherit = 'attendance.device'

    def getAttendance(self):
        res = super(InheritAttendanceDevice, self).getAttendance()

        for rec in self:
            if rec.device_brand == 'zkteco':
                post_err_msg = False
                try:
                    rec.connect()
                    rec.enableDevice()
                    rec.disableDevice()
                    return rec.zk.get_attendance()

                except Exception as e:
                    _logger.error(str(e))
                    post_err_msg = True
                    raise ValidationError(_('Could not get attendance data from the device %s') % (rec.display_name,))

                finally:
                    if post_err_msg and rec.download_error_notification:
                        email_template_id = rec.env.ref('bquick_device_attendance_base.email_template_error_get_attendance')
                        rec.post_message(email_template_id)
                    rec.enableDevice()
                    rec.disconnect()
        
        return res

    def action_device_information(self):
        super(InheritAttendanceDevice, self).action_device_information()

        zkteco_devices = self.filtered(lambda device: device.device_brand == 'zkteco')

        for r in zkteco_devices:
            try:
                r.connect()
                r.firmware_version = r.zk.get_firmware_version()
                r.serialnumber = r.zk.get_serialnumber()
                r.platform = r.zk.get_platform()
                r.fingerprint_algorithm = r.zk.get_fp_version()
                r.device_name = r.zk.get_device_name()
                r.mac_address = r.zk.get_mac()
            except Exception as e:
                _logger.error(e)
            finally:
                r.disconnect()

    def action_check_connection(self):
        super(InheritAttendanceDevice, self).action_check_connection()

        if self.device_brand == 'zkteco':
            if self.connect():
                self.disconnect()
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'message': _('Connect to the device %s successfully') % (self.display_name,),
                        'type': 'success',
                        'sticky': False,
                    },
                }