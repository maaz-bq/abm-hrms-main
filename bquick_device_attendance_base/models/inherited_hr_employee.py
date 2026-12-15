from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    created_from_attendance_device = fields.Boolean(string='Created from Device', readonly=True, groups="hr.group_hr_user",
                                                    help='This field indicates that the employee was created from the data of an attendance device')
    device_user_ids = fields.One2many('attendance.device.user', 'employee_id', string='Mapped Device Users')
    
    device_user_id = fields.Char(string='Biometric Device ID', size=8, groups="hr.group_hr_user", help='The ID Number of the user/employee in the device storage')
    
    # Add unique constraint across all companies
    _sql_constraints = [
        ('device_user_id_unique', 'UNIQUE(device_user_id)', 'Biometric Device ID must be unique across all companies!'),
    ]
    
    @api.model_create_multi
    def create(self, vals_list):
        # Validate device_user_id uniqueness before creation
        for vals in vals_list:
            if vals.get('device_user_id'):
                existing = self.sudo().search([('device_user_id', '=', vals['device_user_id'])], limit=1)
                if existing:
                    raise ValidationError(_("Biometric Device ID '%s' already exists for employee '%s' in company '%s'. Device ID must be unique across all companies!") % 
                                        (vals['device_user_id'], existing.name, existing.company_id.name))
        
        employees = super(HrEmployee, self).create(vals_list)
        return employees

    def write(self, vals):
        # Validate device_user_id uniqueness before update
        if 'device_user_id' in vals and vals['device_user_id']:
            for r in self:
                existing = self.sudo().search([('device_user_id', '=', vals['device_user_id']), ('id', '!=', r.id)], limit=1)
                if existing:
                    raise ValidationError(_("Biometric Device ID '%s' already exists for employee '%s' in company '%s'. Device ID must be unique across all companies!") % 
                                        (vals['device_user_id'], existing.name, existing.company_id.name))
        
        # Check if employee is already mapped to device users
        if 'device_user_id' in vals:
            DeviceUser = self.env['attendance.device.user'].sudo()
            for r in self.filtered(lambda emp: emp.device_user_id):
                if DeviceUser.search([('employee_id', '=', r.id)], limit=1):
                    raise ValidationError(_("The employee '%s' is currently referred by an attendance device user."
                                            " Hence, you can not change the Biometric Device ID of the employee") % (r.name,))
        return super(HrEmployee, self).write(vals)

    def _get_unaccent_name(self):
        return self.env['to.base'].strip_accents(self.name)

    def _prepare_device_user_data(self, device):
        return {
            'uid': device.get_next_uid(),
            'name': self._get_unaccent_name() if device.unaccent_user_name else self.name,
            'password': '',
            'privilege': 0,
            'group_id': '0',
            'user_id': self.device_user_id,
            'employee_id': self.id,
            'device_id': device.id,
            }

    def create_device_user_if_not_exist(self, device):
        data = self._prepare_device_user_data(device)
        domain = [('device_id', '=', device.id)]
        if device.unique_uid:
            domain += [('uid', '=', int(data['uid']))]
        else:
            domain += [('user_id', '=', str(data['user_id']))]
        user = self.env['attendance.device.user'].search(domain, limit=1)
        if not user:
            user = self.env['attendance.device.user'].create(data)
        else:
            update_vals = {
                'employee_id': self.id,
                }
            if device.unique_uid:
                update_vals.update({
                    'user_id': self.device_user_id
                    })
            else:
                update_vals.update({
                    'uid': int(data['uid'])
                    })
            user.write(update_vals)
        return user

    # DOWNLOAD-ONLY MODE: Upload functionality disabled
    # Odoo does not send data to ZK devices, only downloads from them
    def upload_to_attendance_device(self, device):
        """Disabled in download-only mode - does nothing"""
        pass

    def action_view_finger_template(self):
        # Get finger templates through device_user_ids
        finger_template_ids = []
        for device_user in self.device_user_ids:
            finger_template_ids.extend(device_user.finger_templates_ids.ids)
        
        action = self.env.ref('bquick_device_attendance_base.action_finger_template')
        result = action.read()[0]
        result['context'] = {}
        
        if len(finger_template_ids) != 1:
            result['domain'] = "[('id', 'in', [" + ','.join(map(str, finger_template_ids)) + "])]"
        elif len(finger_template_ids) == 1:
            res = self.env.ref('bquick_device_attendance_base.view_finger_template_form', False)
            result['views'] = [(res and res.id or False, 'form')]
            result['res_id'] = finger_template_ids[0]
        return result
