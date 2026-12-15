import pytz
import logging

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from odoo.osv import expression

from zk import ZK
from zk.user import User
from zk.exception import ZKErrorResponse, ZKNetworkError, ZKErrorConnection

_logger = logging.getLogger(__name__)


class AttendanceDevice(models.Model):
    _name = 'attendance.device'
    _description = 'Attendance Device'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'to.base']
    _order = 'name asc'

    def _get_default_attendance_states(self):
        att_state_ids = self.env['attendance.state']

        # Normal Working Attendance
        attendance_device_state_code_0 = self.env.ref('bquick_device_attendance_base.attendance_device_state_code_0')
        if attendance_device_state_code_0:
            att_state_ids += attendance_device_state_code_0
        attendance_device_state_code_1 = self.env.ref('bquick_device_attendance_base.attendance_device_state_code_1')
        if attendance_device_state_code_1:
            att_state_ids += attendance_device_state_code_1

        # Overtime Working Attendance
        attendance_device_state_code_4 = self.env.ref('bquick_device_attendance_base.attendance_device_state_code_4')
        if attendance_device_state_code_4:
            att_state_ids += attendance_device_state_code_4
        attendance_device_state_code_5 = self.env.ref('bquick_device_attendance_base.attendance_device_state_code_5')
        if attendance_device_state_code_5:
            att_state_ids += attendance_device_state_code_5
        return att_state_ids

    @api.model
    def _get_default_attendance_device_state_lines(self):
        attendance_device_state_line_data = []
        for state in self._get_default_attendance_states():
            attendance_device_state_line_data.append(
                (0, 0, {
                    'attendance_state_id': state.id,
                    'code': state.code,
                    'type': state.type,
                    'activity_id': state.activity_id.id
                    })
                )
        return attendance_device_state_line_data

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled')
        ], string='Status', default='draft', index=True, copy=False, required=True, tracking=True)

    name = fields.Char(string="Name", required=True, help='The name of the attendance device', tracking=True, translate=True, copy=True)

    firmware_version = fields.Char(string='Firmware Version', readonly=True, copy=False, tracking=True,
                                   help="The firmware version of the device which will be filled automatically when you hit the 'Get Device Info' button.")
    serialnumber = fields.Char(string='Serial Number', readonly=True, copy=False, tracking=True,
                               help="The serial number of the device which will be filled automatically when you hit the 'Get Device Info' button.")
    mac_address = fields.Char(string='MAC Address', readonly=True, copy=False, tracking=True,
                               help="The MAC Address of the device which will be filled automatically when you hit the 'Get Device Info' button.")
    platform = fields.Char(string='Platform', readonly=True, copy=False, tracking=True,
                               help="The Platform of the device which will be filled automatically when you hit the 'Get Device Info' button.")
    fingerprint_algorithm = fields.Char(string='Fingerprint Algorithm', readonly=True, copy=False, tracking=True,
                               help="The Fingerprint Algorithm (aka ZKFPVersion) of the device which will be filled automatically when you hit the 'Get Device Info' button.")
    device_name = fields.Char(string='Device Name', readonly=True, copy=False, tracking=True,
                               help="The model of the device which will be filled automatically when you hit the 'Get Device Info' button.")

    ip = fields.Char(string="IP / Domain Name", required=True, tracking=True, copy=False,
                     help='The accessible IP or Domain Name of the device to get device\'s attendance data', default='0.0.0.0')
    port = fields.Integer(string="Port", required=True, default=4370, tracking=True)
    timeout = fields.Integer(string='Timeout', default=20, required=True, help='Connection Timeout in second', tracking=True)
    description = fields.Text(string="Description")
    user_id = fields.Many2one('res.users', string="Technician", tracking=True, default=lambda self: self.env.user)
    device_user_ids = fields.One2many('attendance.device.user', 'device_id', string='Device Users',
                                      help='List of Users stored in the attendance device')
    device_users_count = fields.Integer(string='Users Count', compute='_compute_device_users_count', store=True)
    mapped_employee_ids = fields.Many2many('hr.employee', 'mapped_device_employee_rel', string='Mapped Employees',
                                           compute='_compute_employees', store=True,
                                           help="List of employees that have been mapped with this device's users")

    mapped_employees_count = fields.Integer(string='Mapped Employee Count', compute='_compute_mapped_employees_count', store=True)

    umapped_device_user_ids = fields.One2many('attendance.device.user', 'device_id', string='Unmapped Device Users',
                                              domain=[('employee_id', '=', False)], copy=False,
                                              help='List of Device Users that have not been mapped with an employee')

    unmapped_employee_ids = fields.Many2many('hr.employee', 'device_employee_rel', 'device_id', 'employee_id',
                                             compute='_compute_employees', store=True, string='Unmapped Employees', copy=False,
                                             help="The employees that have not been mapped with any user of this device")

    attendance_device_state_line_ids = fields.One2many('attendance.device.state.line', 'device_id', string='State Codes', copy=False)
    location_id = fields.Many2one('attendance.device.location', string='Location', tracking=True,
                                  help='The location where the device is located')

    ignore_unknown_code = fields.Boolean(string='Ignore Unknown Code', default=False, tracking=True,
                                         help='Sometimes you don\'t want to load attendance data with status '
                                         'codes those not declared in the table below. In such the case, check this field.')

    tz = fields.Selection('_tz_get', string='Time zone', compute='_compute_tz', store=True,
                          help="The device's timezone, used to output proper date and time values inside attendance reports.")

    active = fields.Boolean(string='Active', default=True, tracking=True) #, readonly=True, states={'draft': [('readonly', False)]}
    unique_uid = fields.Boolean(string='Unique UID', default=True, required=True, tracking=True,
                                help='Some Bad Devices allow uid duplication. In this case, uncheck this field. But it is recommended to change your device.')
    last_attendance_download = fields.Datetime(string='Last Sync.', readonly=True,
                                               help='The last time that the attendance data was downlowed from the device into Odoo.')

    map_before_dl = fields.Boolean(string='Map Employee Before Download', default=True,
                                   help='Always try to map users and employees (if any new found) before downloading attendance data.')
    create_employee_during_mapping = fields.Boolean(string='Generate Employees During Mapping', default=False,
                                                    help="If checked, during mapping between Device's Users and company's employees, umapped device"
                                                    " users will try to create a new employee then map accordingly.")

    download_error_notification = fields.Boolean(string='Download Error Notification', default=True,
                                                 help='Enable this to get notified when data download error occurs.')
    debug_message = fields.Boolean(string='Debug Message', default=False, help="If checked, debugging messages will be posted in"
                                   " OpenChatter for debugging purpose")

    user_attendance_ids = fields.One2many('user.attendance', 'device_id', string='Attendance Data', readonly=True)
    total_att_records = fields.Integer(string='Attendance Records', compute='_compute_total_attendance_records')
    finger_template_ids = fields.One2many('finger.template', 'device_id', string='Finger Template', readonly=True)
    total_finger_template_records = fields.Integer(string='Finger Templates', compute='_compute_total_finger_template_records')
    protocol = fields.Selection([('udp', 'UDP'), ('tcp', 'TCP')], string='Protocol', required=True, default='tcp',
                                tracking=True,
                                help="Some old devices do not support TCP. In such the case, please try on switching to UDP.")
    omit_ping = fields.Boolean(string='Omit Ping', default=True, help='Omit ping ip address when connecting to device.')
    password = fields.Char(string='Password', help="The password to authenticate the device, if required")
    device_brand = fields.Selection([('zkteco', 'ZKTeco')], string='Device Brand', required=True, default='zkteco')

    unaccent_user_name = fields.Boolean(string='Unaccent User Name', default=True, tracking=True,
                                        help="Some Devices support Unicode names such as the ZKTeco K50, some others do not."
                                        " In addition to this, the name field on devices is usually limited at about 24 Latin characters"
                                        " or less Unicode characters. Unaccent is sometimes a workaround for long Unicode names")
    
    is_allow_mobile_app = fields.Boolean(string='Mobile App used?', default=False, help='Mobile app attendance users will use this device.')

    attendance_mode = fields.Selection([
        ('check_in', 'Check In'),
        ('check_out', 'Check Out'),
        ('roaster', 'Roaster'),
        ('fclc', 'First Check In Last Check Out')
    ], string='Attendance Mode', default='roaster', tracking=True,
        help='Select the attendance mode for this device.')

    zk = None
    zk_cache = {}

    _sql_constraints = [
        ('ip_and_port_unique',
         'UNIQUE(ip, port, location_id)',
         "You cannot have more than one device with the same ip and port of the same location!"),
    ]

    def _set_zk(self):
        """
        This method return a ZK object.
        If an object corresponding to the connection param was created
        and available in self.zk_cache, it will be return. To avoid it, call it with .with_context(no_zk_cache=True)        
        """
        self.ensure_one()
        force_udp = self.protocol == 'udp'
        password = self.password or 0
        cached_key = self.protocol + str(self.omit_ping) + str(self.timeout) + str(password)
        if self.ip:
            cached_key += self.ip
        if self.port:
            cached_key += str(self.port)

        if not cached_key in self.zk_cache.keys() or self.env.context.get('no_zk_cache', False):
            self.zk_cache[cached_key] = ZK(self.ip, self.port, self.timeout, password=password, force_udp=force_udp, ommit_ping=self.omit_ping)

        AttendanceDevice.zk = self.zk_cache[cached_key]

    @api.model
    def _tz_get(self):
        return [(x, x) for x in pytz.all_timezones]

    @api.depends('location_id.tz')
    def _compute_tz(self):
        default_tz = self.env.context.get('tz') or self.env.user.tz
        for r in self:
            if r.location_id and r.location_id.tz:
                r.tz = r.location_id.tz
            else:
                r.tz = default_tz

    def name_get(self):
        """
        name_get that supports displaying location name and model as prefix
        """
        result = []
        for r in self:
            name = r.name
            if r.platform:
                if r.device_name:
                    name = "[%s %s] %s" % (r.platform, r.device_name, name)
                else:
                    name = "[%s] %s" % (r.platform, name)
            if r.location_id:
                name = "[%s] %s" % (r.location_id.name, name)
            result.append((r.id, name))
        return result

    @api.model
    def name_search(self, name, args=None, operator='ilike', limit=100):
        """
        name search that supports searching by tag code
        """
        args = args or []
        domain = []
        if name:
            domain = ['|', ('location_id.name', '=ilike', name + '%'), ('name', operator, name)]
            if operator in expression.NEGATIVE_TERM_OPERATORS:
                domain = ['&'] + domain
        state = self.search(domain + args, limit=limit)
        return state.name_get()

    @api.depends('device_user_ids', 'device_user_ids.active')
    def _compute_device_users_count(self):
        total_att_data = self.env['attendance.device.user'].read_group([('device_id', 'in', self.ids)], ['device_id'], ['device_id'])
        mapped_data = dict([(dict_data['device_id'][0], dict_data['device_id_count']) for dict_data in total_att_data])
        for r in self:
            r.device_users_count = mapped_data.get(r.id, 0)

    def _compute_total_finger_template_records(self):
        total_att_data = self.env['finger.template'].read_group([('device_id', 'in', self.ids)], ['device_id'], ['device_id'])
        mapped_data = dict([(dict_data['device_id'][0], dict_data['device_id_count']) for dict_data in total_att_data])
        for r in self:
            r.total_finger_template_records = mapped_data.get(r.id, 0)

    def _compute_total_attendance_records(self):
        total_att_data = self.env['user.attendance'].read_group([('device_id', 'in', self.ids)], ['device_id'], ['device_id'])
        mapped_data = dict([(dict_data['device_id'][0], dict_data['device_id_count']) for dict_data in total_att_data])
        for r in self:
            r.total_att_records = mapped_data.get(r.id, 0)

    @api.depends('device_user_ids', 'device_user_ids.active', 'device_user_ids.employee_id', 'device_user_ids.employee_id.active')
    def _compute_employees(self):
        HrEmployee = self.env['hr.employee'].sudo()
        for r in self:
            r.update({
                'unmapped_employee_ids':[(6, 0, HrEmployee.search([('id', 'not in', r.device_user_ids.mapped('employee_id').ids)]).ids)],
                'mapped_employee_ids': [(6, 0, r.device_user_ids.mapped('employee_id').filtered(lambda employee: employee.active == True).ids)],
                })

    @api.depends('mapped_employee_ids')
    def _compute_mapped_employees_count(self):
        for r in self:
            r.mapped_employees_count = len(r.mapped_employee_ids)

    @api.onchange('unique_uid')
    def onchange_unique_uid(self):
        if not self.unique_uid:
            message = _('This is for experiment to check if the device contains bad data with non-unique user\'s uid.'
                        ' Turn this option off will allow mapping device user\'s user_id with user\'s user_id in Odoo.\n'
                        'NOTE:\n'
                        '- non-latin user_id are not supportted.\n'
                        '- Do not turn this option off in production.')
            return {
                'warning': {
                    'title': "Warning!",
                    'message': message,
                },
            }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'ip' in vals:
                vals['ip'] = vals['ip'].strip()
        return super(AttendanceDevice, self).create(vals_list)

    def write(self, vals):
        if 'ip' in vals:
            vals['ip'] = vals['ip'].strip()
        return super(AttendanceDevice, self).write(vals)

    def connect(self):
        self.ensure_one()

        def post_message():
            email_template_id = self.env.ref('bquick_device_attendance_base.email_template_attendance_device')
            self.post_message(email_template_id)
            self.env.cr.commit()

        error_msg = False
        try:
            self._set_zk()
            return self.zk.connect()
        except ZKNetworkError as e:
            error_msg = _("Could not reach the device %s (ping %s)") % (self.display_name, self.ip)
        except ZKErrorConnection as e:
            error_msg = _("Connection Unauthorized! The device %s may require password") % self.display_name
        except ZKErrorResponse as e:
            error_msg = _("Could not get connected to the device %s. This is usually due to either the network error or"
                    " wrong protocol selection or password authentication is required.\n"
                    "Debugging info:\n%s") % (self.display_name, e)
        except Exception as e:
            #print(e)
            error_msg = _("Could not get connected to the device '%s'. Please check your network"
                          " configuration and device password and/or hard restart your device") % (self.display_name,)

        if error_msg:
            post_message()
            raise ValidationError(error_msg)

    def disconnect(self):
        try:
            return self.zk.disconnect()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_("Could not get the device %s disconnected. Here is the debugging information:\n%s")
                                  % (self.display_name, e))

    def disableDevice(self):
        """
        disable (lock) device, ensure no activity when process run
        """
        try:
            return self.zk.disable_device()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_("Could not get the device %s disabled. Here is the debugging information:\n%s")
                                  % (self.display_name, e))

    def enableDevice(self):
        """
        re-enable the connected device
        """
        try:
            return self.zk.enable_device()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_('Could not get the device %s enabled. Here is the debugging information:\n%s')
                                  % (self.display_name, e))

    def getFirmwareVersion(self):
        '''
        return the firmware version
        '''
        try:
            self.connect()
            self.enableDevice()
            return self.zk.get_firmware_version()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_("Could not get the firmware version of the device %s. Here is the debugging information:\n%s")
                                  % (self.display_name, e))
        finally:
            self.disconnect()

    def getSerialNumber(self):
        '''
        return the serial number
        '''
        try:
            self.connect()
            self.enableDevice()
            return self.zk.get_serialnumber()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_("Could not get the serial number of the device %s. Here is the debugging information:\n%s")
                                  % (self.display_name, e))
        finally:
            self.disconnect()

    def getFingerprintAlgorithm(self):
        '''
        return the Fingerprint Algorithm
        '''
        try:
            self.connect()
            self.enableDevice()
            return self.zk.get_fp_version()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_('Could not get the Fingerprint Algorithm of the device %s. Here is the debugging information:\n%s')
                                  % (self.display_name, e))
        finally:
            self.disconnect()

    def getPlatform(self):
        '''
        return the serial number
        '''
        try:
            self.connect()
            self.enableDevice()
            return self.zk.get_platform()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_('Could not get the Platform of the device %s. Here is the debugging information:\n%s')
                                  % (self.display_name, e))
        finally:
            self.disconnect()

    def getDeviceName(self):
        '''
        return the serial number
        '''
        try:
            self.connect()
            self.enableDevice()
            return self.zk.get_device_name()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_('Could not get the Name of the device %s. Here is the debugging information:\n%s')
                                  % (self.display_name, e))
        finally:
            self.disconnect()

    def getWorkCode(self):
        '''
        return the serial number
        '''
        try:
            self.connect()
            self.enableDevice()
            return self.zk.get_workcode()
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_('Could not get the Work Code of the device %s. Here is the debugging information:\n%s')
                                  % (self.display_name, e))
        finally:
            self.disconnect()

    def setUser(self, uid=None, name='', privilege=0, password='', group_id='', user_id='', card=0):
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.set_user(uid, name, privilege, password, group_id, user_id, card)
        except Exception as e:
            _logger.info(e)
            raise ValidationError(_('Could not set user into the device %s. Here is the user information:\n'
                                    'uid: %s\n'
                                    'name: %s\n'
                                    'privilege: %s\n'
                                    'password: %s\n'
                                    'group_id: %s\n'
                                    'user_id: %s\n'
                                    'Here is the debugging information:\n%s')
                                  % (self.display_name, uid, name, privilege, password, group_id, user_id, e))
        finally:
            self.enableDevice()
            self.disconnect()

    def delUser(self, uid, user_id):
        '''
        delete specific user by uid
        '''
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.delete_user(uid, user_id)
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_('Could not delete the user with uid "%s", user_id "%s" from the device %s\n%s')
                                  % (uid, user_id, self.display_name, e))
        finally:
            self.enableDevice()
            self.disconnect()

    def getUser(self):
        '''
        return a Python List of device users in User(uid, name, privilege, password, group_id, user_id)
        '''
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.get_users()
        except Exception as e:
            _logger.error(str(e))
            raise ValidationError(_('Could not get users from the device %s\n'
                                    'If you had connected to your device, perhaps your device had problem. '
                                    'Some bad devices allowed duplicated uid may cause such problem. In such case, '
                                    'if you still want to load users from that bad device, please uncheck Data '
                                    'Acknowledge field.\n'
                                    'Here is the debugging error message:\n%s') % (self.display_name, str(e)))
        finally:
            self.enableDevice()
            self.disconnect()

    def upload_finger_templates(self, uid, name, privilege, password, group_id, user_id, fingers):
        user = User(uid, name, privilege, password, group_id, user_id, card=0)
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.save_user_template(user, fingers)
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_("Could not set finger template into the device %s. Here are the information:\n"
                                    "user_id: %s\n"
                                    "Debugging information:\n%s")
                                  % (self.display_name, user_id, e))
        finally:
            self.enableDevice()
            self.disconnect()

    def delFingerTemplate(self, uid, fid, user_id):
        '''
        delete finger template by uid and fid
        '''
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.delete_user_template(uid, fid, user_id)
        except Exception as e:
            _logger.error(e)
            raise ValidationError(_('Could not delete finger template with fid "%s" of uid "%s" from the device %s') % (fid, uid, self.display_name,))
        finally:
            self.enableDevice()
            self.disconnect()

    def getFingerTemplate(self):
        '''
        return a Python List of fingers template in Finger(uid, fid, valid, template)
        '''
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.get_templates()
        except Exception as e:
            _logger.error(str(e))
            raise ValidationError(_('Could not get finger templates from the device %s\n'
                                    'If you had connected to your device, perhaps your device had problem. '
                                    'Some bad devices allowed duplicated uid may cause such problem. In such case, '
                                    'if you still want to load users from that bad device, please uncheck Data '
                                    'Acknowledge field.\n'
                                    'Here is the debugging error message:\n%s') % (self.display_name, str(e)))
        finally:
            self.enableDevice()
            self.disconnect()

    def get_next_uid(self):
        '''
        return max uid of users on attendance device
        '''
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.get_next_uid()
        except Exception as e:
            _logger.error(str(e))
            raise ValidationError(_('Could not get max uid from the device %s\n'
                                    'If you had connected to your device, perhaps your device had problem.\n'
                                    'Here is the debugging error message:\n%s') % (self.display_name, str(e)))
        finally:
            self.enableDevice()
            self.disconnect()

    def getMachineTime(self):
        try:
            self.connect()
            self.enableDevice()
            return self.zk.get_time()
        except Exception as e:
            _logger.error(str(e))
            raise ValidationError(_("Could not get time from the device %s\n"
                                    "Here is the debugging error message:\n%s") % (self.display_name, str(e)))
        finally:
            self.disconnect()

    def getAttendance(self):
        return []

    def clearAttendance(self):
        '''
        clear all attendance records from the device
        '''
        try:
            self.connect()
            self.enableDevice()
            self.disableDevice()
            return self.zk.clear_attendance()
        except Exception:
            raise ValidationError(_('Could not get attendance data from the device %s') % (self.display_name,))
        finally:
            self.enableDevice()
            self.disconnect()

    def _download_users_by_uid(self):
        """
        This method download and update all device users into model attendance.device.user using uid as key
        """
        DeviceUser = self.env['attendance.device.user']
        for r in self:
            error_msg = ""
            # device_users = User(uid, name, privilege, password, group_id, user_id)
            device_users = r.getUser()

            uids = []
            for device_user in device_users:
                uids.append(device_user.uid)

            existing_user_ids = []

            device_user_ids = DeviceUser.with_context(active_test=False).sudo().search([('device_id', '=', r.id)])
            for user in device_user_ids.filtered(lambda user: user.uid in uids):
                existing_user_ids.append(user.uid)

            users_not_in_device = device_user_ids.filtered(lambda user: user.uid not in existing_user_ids)
            users_not_in_device.write({'not_in_device': True})

            for device_user in device_users:
                uid = device_user.uid
                vals = {
                    'uid': uid,
                    'name': device_user.name,
                    'privilege': device_user.privilege,
                    'password': device_user.password,
                    'user_id': device_user.user_id,
                    'device_id': r.id,
                    }
                if device_user.group_id.isdigit():
                    vals['group_id'] = device_user.group_id
                if uid not in existing_user_ids:
                    try:

                        DeviceUser.create(vals)
                    except Exception as e:
                        _logger.info(e)
                        _logger.info(vals)
                        error_msg += str(e)
                        error_msg += _("\nData that caused the error: %s") % str(vals)
                else:
                    existing = DeviceUser.with_context(active_test=False).sudo().search([('uid', '=', uid), ('device_id', '=', r.id)], limit=1)
                    if existing:
                        update_data = {}
                        if existing.name != vals['name']:
                            update_data['name'] = vals['name']
                        if existing.privilege != vals['privilege']:
                            update_data['privilege'] = vals['privilege']
                        if existing.password != vals['password']:
                            update_data['password'] = vals['password']
                        if 'group_id' in vals and existing.group_id != vals['group_id']:
                            update_data['group_id'] = vals['group_id']
                        if existing.user_id != vals['user_id']:
                            update_data['user_id'] = vals['user_id']
                        if existing.device_id.id != vals['device_id']:
                            update_data['device_id'] = vals['device_id']
                        if bool(update_data):
                            try:
                                existing.write(update_data)
                            except Exception as e:
                                _logger.info(e)
                                _logger.info(vals)
                                error_msg += str(e) + "<br />"
                                error_msg += _("\nData that caused the error: %s") % str(update_data)
            if error_msg and r.debug_message:
                r.message_post(body=error_msg)

    def _download_users_by_user_id(self):
        """
        This method download and update all device users into model attendance.device.user using user_id as key
        NOTE: This method is experimental as it failed on comparing user_id in unicode type from devices (unicode: string) with user_id in unicode string from Odoo (u'string')
        """
        DeviceUser = self.env['attendance.device.user']
        for r in self:
            # device_users = User(uid, name, privilege, password, group_id, user_id)
            device_users = r.getUser()

            user_ids = []
            for device_user in device_users:
                user_ids.append(str(device_user.user_id))

            existing_user_ids = []
            device_user_ids = DeviceUser.with_context(active_test=False).sudo().search([('device_id', '=', r.id)])
            for user in device_user_ids.filtered(lambda user: user.user_id in user_ids):
                existing_user_ids.append(str(user.user_id))

            for device_user in device_users:
                user_id = str(device_user.user_id)
                vals = {
                    'uid': device_user.uid,
                    'name': device_user.name,
                    'privilege': device_user.privilege,
                    'password': device_user.password,
                    'user_id': device_user.user_id,
                    'device_id': r.id,
                    }
                if device_user.group_id.isdigit():
                    vals['group_id'] = device_user.group_id
                if user_id not in existing_user_ids:
                    DeviceUser.create(vals)
                else:
                    existing = DeviceUser.with_context(active_test=False).sudo().search([
                        ('user_id', '=', user_id),
                        ('device_id', '=', r.id)], limit=1)
                    if existing:
                        existing.write(vals)

    def action_show_time(self):
        """
        Show the time on the machine
        """
        self.ensure_one()
        raise ValidationError(_("The Machine time is %s") % self.getMachineTime())

    def action_user_download(self):
        """
        This method download and update all device users into model attendance.device.user
        """
        for r in self:
            if r.unique_uid:
                r._download_users_by_uid()
            else:
                r._download_users_by_user_id()

    def action_employee_map(self):
        self.action_user_download()

        for r in self:
            for user in r.device_user_ids.filtered(lambda user: not user.employee_id):
                employee = user.smart_find_employee()
                if employee:
                    user.write({
                        'employee_id': employee.id,
                        })

            if r.create_employee_during_mapping:
                users = r.device_user_ids.filtered(lambda user: not user.employee_id)
                if users:
                    users.generate_employees()

    def action_attendance_download(self):
        DeviceUserAttendance = self.env['user.attendance'].sudo()
        
        for device in self:
            error_msg = ""
            if device.map_before_dl:
                device.action_finger_template_download()

            attendance_data = device.getAttendance()
            
            if not attendance_data:
                error_msg += _("No attendance data found for device %s.") % (device.display_name,)
                _logger.info(error_msg)
                device.last_attendance_download = fields.Datetime.now()
                continue

            # Sort by timestamp for chronological processing
            attendance_data = sorted(attendance_data, key=lambda x: x.timestamp)
            
            # Single loop: collect timestamps and build attendance data
            timestamps_to_check = []
            attendance_list = []
            
            for attendance in attendance_data:
                utc_timestamp = device.convert_time_to_utc(attendance.timestamp, device.tz)
                str_utc_timestamp = fields.Datetime.to_string(utc_timestamp)
                timestamps_to_check.append(str_utc_timestamp)
                attendance_list.append({
                    'timestamp': str_utc_timestamp,
                    'attendance': attendance
                })

            # DELETE RECORDS THAT HAVE EMPTY USER ID OF DEVICE
            DeviceUserAttendance.search([('user_id_of_device', '=', False)]).unlink()

            # Batch check for duplicates in a single query
            existing_attendances = DeviceUserAttendance.search_read([
                ('serialnumber', '=', device.serialnumber),
                ('timestamp', 'in', timestamps_to_check)
            ], ['timestamp'])
            # Convert datetime objects to strings for comparison
            existing_timestamps = set(fields.Datetime.to_string(att['timestamp']) for att in existing_attendances)
            
            # Build vals_list only for non-duplicate records (using list comprehension for efficiency)
            vals_list = [
                {
                    'device_id': device.id,
                    'serialnumber': device.serialnumber,
                    'timestamp': item['timestamp'],
                    'user_id_of_device': item['attendance'].user_id,
                    'status': item['attendance'].punch,
                }
                for item in attendance_list
                if item['timestamp'] not in existing_timestamps
            ]
                                        
            # Batch create all records at once
            if vals_list:
                try:
                    DeviceUserAttendance.create(vals_list)
                except Exception as e:
                    error_msg += str(e) + "<br />"
                    error_msg += _("Error creating DeviceUserAttendance records: device_id %s.<br />") % device.id
                    _logger.error(error_msg)
            
            device.last_attendance_download = fields.Datetime.now()

            if error_msg and device.debug_message:
                device.message_post(body=error_msg)

    def action_finger_template_download(self):
        FingerTemplate = self.env['finger.template']
        for r in self:
            r.action_employee_map()
            device_users = self.env['attendance.device.user'].sudo().search([('device_id', '=', r.id)])

            # if there is still no device users, just ignore downloading finger templates
            if not device_users:
                continue

            template_data = r.getFingerTemplate()
            template_datas = []
            for template in template_data:
                template_datas.append(str(template.uid) + '_' + str(template.fid))

            existing_finger_template_ids = []
            finger_template_ids = FingerTemplate.sudo().search([('device_id', '=', r.id)])
            for template in finger_template_ids.filtered(lambda tmp: (str(tmp.uid) + '_' + str(tmp.fid)) in template_datas):
                existing_finger_template_ids.append(str(template.uid) + '_' + str(template.fid))
                
            for template in template_data:
                uid = template.uid
                fid = template.fid
                valid = template.valid
                tmp = template.template
                device_user_id = device_users.filtered(lambda u: u.uid == uid)
                if not device_user_id:
                    continue
                else:
                    device_user_id = device_user_id[0]
                vals = {
                    'device_user_id': device_user_id.id,
                    'fid': fid,
                    'valid': valid,
                    'template': tmp,
                    }
                if device_user_id.employee_id:
                    vals['employee_id'] = device_user_id.employee_id.id

                if (str(template.uid) + '_' + str(template.fid)) not in existing_finger_template_ids:
                    FingerTemplate.create(vals)
                else:
                    existing = FingerTemplate.sudo().search([
                        ('uid', '=', uid),
                        ('fid', '=', fid),
                        ('device_id', '=', r.id),
                        ], limit=1)
                    if existing:
                        existing.write(vals)
        return True

    def action_check_connection(self):
        self.ensure_one()
        
        return True

    def action_device_information(self):
        pass

    @api.model
    def post_message(self, email_template):
        if self.user_id:
            self.message_subscribe([self.user_id.partner_id.id])
        if email_template:
            self.message_post_with_source(email_template)

    def action_view_users(self):
        action = self.env.ref('bquick_device_attendance_base.device_user_list_action')
        result = action.read()[0]

        # reset context
        result['context'] = {}

        # choose the view_mode accordingly
        if self.device_users_count != 1:
            result['domain'] = "[('id', 'in', " + str(self.device_user_ids.ids) + ")]"
        elif self.device_users_count == 1:
            res = self.env.ref('bquick_device_attendance_base.attendance_device_user_form_view', False)
            result['views'] = [(res and res.id or False, 'form')]
            result['res_id'] = self.device_user_ids.id
        return result

    def action_view_attendance_data(self):
        self.ensure_one()
        action = self.env.ref('bquick_device_attendance_base.action_user_attendance_data')
        result = action.read()[0]

        # reset context
        result['context'] = {}
        # choose the view_mode accordingly
        total_att_records = self.total_att_records
        if total_att_records != 1:
            result['domain'] = "[('device_id', 'in', " + str(self.ids) + ")]"
        elif total_att_records == 1:
            res = self.env.ref('bquick_device_attendance_base.view_attendance_data_form', False)
            result['views'] = [(res and res.id or False, 'form')]
            result['res_id'] = self.user_attendance_ids.id
        return result

    def action_view_mapped_employees(self):
        action = self.env.ref('hr.open_view_employee_list_my')
        result = action.read()[0]

        # reset context
        result['context'] = {}
        # choose the view_mode accordingly
        if self.mapped_employees_count != 1:
            result['domain'] = "[('id', 'in', " + str(self.mapped_employee_ids.ids) + ")]"
        elif self.mapped_employees_count == 1:
            res = self.env.ref('bquick_device_attendance_base.view_employee_form', False)
            result['views'] = [(res and res.id or False, 'form')]
            result['res_id'] = self.mapped_employee_ids.id
        return result

    def action_view_finger_template(self):
        self.ensure_one()
        action = self.env.ref('bquick_device_attendance_base.action_finger_template')
        result = action.read()[0]

        # reset context
        result['context'] = {}
        # choose the view_mode accordingly
        total_finger_template_records = self.total_finger_template_records
        if total_finger_template_records != 1:
            result['domain'] = "[('device_id', 'in', " + str(self.ids) + ")]"
        elif total_finger_template_records == 1:
            res = self.env.ref('bquick_device_attendance_base.view_finger_template_form', False)
            result['views'] = [(res and res.id or False, 'form')]
            result['res_id'] = self.finger_template_ids.id
        return result

    def action_confirm(self):
        for record in self:
            record.action_device_information()
            if not record.serialnumber:
                raise ValidationError(_("The device %s does not have a serial number.") % (record.display_name,))
            record.state = 'confirmed'

    def action_cancel(self):
        for record in self:
            record.state = 'cancelled'

    def action_reset_to_draft(self):
        for record in self:
            # clear device information that is set through action_device_information
            record.firmware_version = False
            record.serialnumber = False
            record.platform = False
            record.fingerprint_algorithm = False
            record.device_name = False
            record.mac_address = False
            
            record.state = 'draft'

    def unlink(self):
        force_delete = self.env.context.get('force_delete', False)
        for r in self:
            if r.state != 'draft':
                raise UserError(_("You cannot delete the device '%s' while its state is not Draft.")
                                % (r.display_name,))
            if r.device_user_ids and not force_delete:
                raise UserError(_("You may not be able to delete the device '%s' while its data is stored in Odoo."
                                  " Please remove all the related data of this device before removing it from Odoo."
                                  " You may also consider to deactivate this device so that you don't have to delete"
                                  " it.") % (r.display_name,))
        return super(AttendanceDevice, self).unlink()


