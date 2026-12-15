import math
from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.queue_job.job import identity_exact

CHECKIN_OUTSIDE_MSG = "update app or contact administrator"
EARTH_RADIUS_M = 6371000.0


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    in_mode = fields.Selection(selection_add=[('app', "Mobile App")])
    out_mode = fields.Selection(selection_add=[('app', "Mobile App")])
    in_location_type = fields.Char(string="In Location Type")
    out_location_type = fields.Char(string="Out Location Type")
    checkin_location_id = fields.Many2one(
        'hr.work.location',
        string='Check-in Location',
    )

    def _bquick_geo_fields_exist(self):
        """Guard against missing custom fields on hr.attendance in some DBs."""
        needed = {
            'in_latitude', 'in_longitude', 'in_city', 'in_country_name',
            'out_latitude', 'out_longitude', 'out_city', 'out_country_name',
        }
        return needed.issubset(set(self._fields))

    def _bquick_geo_location_type_fields_exist(self):
        return {'in_location_type', 'out_location_type'}.issubset(set(self._fields))

    def _bquick_attendance_company(self):
        self.ensure_one()
        return self.employee_id.company_id.sudo()

    def _bquick_uses_google_geocode(self, company=None):
        company = company or self._bquick_attendance_company()
        return (company.bquick_map_provider or 'leaflet_osm') == 'google_maps'

    def _bquick_google_override_enabled(self, company=None):
        company = company or self._bquick_attendance_company()
        return self._bquick_uses_google_geocode(company) and company.override

    def _bquick_enqueue_geo_backfill(self, direction):
        """Enqueue a background job to fill missing city/country from lat/lon."""
        self.ensure_one()
        if not self._bquick_geo_fields_exist():
            return False
        if direction not in ('in', 'out'):
            return False

        lat_field = 'in_latitude' if direction == 'in' else 'out_latitude'
        lon_field = 'in_longitude' if direction == 'in' else 'out_longitude'
        city_field = 'in_city' if direction == 'in' else 'out_city'
        country_field = 'in_country_name' if direction == 'in' else 'out_country_name'

        lat = getattr(self, lat_field, False)
        lon = getattr(self, lon_field, False)
        city = getattr(self, city_field, False)
        country = getattr(self, country_field, False)

        if not lat or not lon:
            return False

        company = self._bquick_attendance_company()
        if self._bquick_google_override_enabled(company):
            pass
        elif city and country:
            return False

        self.with_delay(
            identity_key=identity_exact,
            priority=30,
            channel="root.geocode",
            eta=10,
        ).job_bquick_backfill_geo(direction)
        return True

    def _bquick_backfill_geo_osm(self, direction):
        """Fill missing city/country using OpenStreetMap (unchanged behavior)."""
        lat_field = 'in_latitude' if direction == 'in' else 'out_latitude'
        lon_field = 'in_longitude' if direction == 'in' else 'out_longitude'
        city_field = 'in_city' if direction == 'in' else 'out_city'
        country_field = 'in_country_name' if direction == 'in' else 'out_country_name'

        lat = getattr(self, lat_field, False)
        lon = getattr(self, lon_field, False)
        if not lat or not lon:
            return

        if getattr(self, city_field, False) and getattr(self, country_field, False):
            return

        res = self.env['bquick.geolocation'].sudo().reverse_geocode_nominatim(lat, lon)
        if not res or res.get('error'):
            return

        vals = {}
        if not getattr(self, city_field, False) and res.get('city'):
            vals[city_field] = res.get('city')
        if not getattr(self, country_field, False) and res.get('country_name'):
            vals[country_field] = res.get('country_name')

        if vals:
            self.write(vals)

    def _bquick_backfill_geo_google(self, direction):
        """Fill or override city/country using Google Maps reverse geocoding."""
        lat_field = 'in_latitude' if direction == 'in' else 'out_latitude'
        lon_field = 'in_longitude' if direction == 'in' else 'out_longitude'
        city_field = 'in_city' if direction == 'in' else 'out_city'
        country_field = 'in_country_name' if direction == 'in' else 'out_country_name'
        location_type_field = 'in_location_type' if direction == 'in' else 'out_location_type'

        lat = getattr(self, lat_field, False)
        lon = getattr(self, lon_field, False)
        if not lat or not lon:
            return

        company = self._bquick_attendance_company()
        override = self._bquick_google_override_enabled(company)
        if not override:
            if getattr(self, city_field, False) and getattr(self, country_field, False):
                return

        res = self.env['bquick.geolocation'].sudo().reverse_geocode(
            lat, lon, company=company
        )
        if not res or res.get('error'):
            return

        vals = {}
        if override:
            if res.get('display_name'):
                vals[city_field] = res.get('display_name')
            if res.get('country_name'):
                vals[country_field] = res.get('country_name')
            if (
                self._bquick_geo_location_type_fields_exist()
                and res.get('location_type')
            ):
                vals[location_type_field] = res.get('location_type')
        else:
            if not getattr(self, city_field, False) and res.get('display_name'):
                vals[city_field] = res.get('display_name')
            if not getattr(self, country_field, False) and res.get('country_name'):
                vals[country_field] = res.get('country_name')
            if (
                self._bquick_geo_location_type_fields_exist()
                and not getattr(self, location_type_field, False)
                and res.get('location_type')
            ):
                vals[location_type_field] = res.get('location_type')

        if vals:
            self.write(vals)

    def job_bquick_backfill_geo(self, direction):
        """queue_job: Reverse geocode and fill missing city/country for this attendance."""
        for rec in self.sudo():
            if not rec._bquick_geo_fields_exist():
                continue
            if direction not in ('in', 'out'):
                continue

            if rec._bquick_uses_google_geocode():
                rec._bquick_backfill_geo_google(direction)
            else:
                rec._bquick_backfill_geo_osm(direction)

    @api.model
    def _bquick_distance_m(self, lat1, lon1, lat2, lon2):
        """Great-circle distance in meters."""
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlmb = math.radians(lon2 - lon1)
        a = (
            math.sin(dphi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2.0) ** 2
        )
        return 2.0 * EARTH_RADIUS_M * math.asin(math.sqrt(a))

    @api.model
    def _bquick_match_checkin_location(self, employee, latitude, longitude):
        """Work location the check-in belongs to.

        An empty recordset means the geofence does not apply and check-in
        proceeds without a stored location. Raises UserError when the
        employee is limited and the point is outside every measurable
        allowed location.
        """
        employee = employee.sudo()
        if not employee.limit_checkin_location:
            return self.env['hr.work.location']
        radius = employee.company_id.attendance_checkin_radius or 0.0
        locations = employee.allowed_work_location_ids
        if not locations or radius <= 0:
            return self.env['hr.work.location']
        measurable = locations.filtered(lambda loc: loc.latitude and loc.longitude)
        if not measurable:
            return self.env['hr.work.location']
        try:
            lat = float(latitude)
            lng = float(longitude)
        except (TypeError, ValueError):
            raise UserError(CHECKIN_OUTSIDE_MSG)
        best = self.env['hr.work.location']
        best_dist = None
        for loc in measurable:
            dist = self._bquick_distance_m(lat, lng, loc.latitude, loc.longitude)
            if dist <= radius and (
                best_dist is None
                or dist < best_dist
                or (dist == best_dist and loc.id < best.id)
            ):
                best = loc
                best_dist = dist
        if not best:
            raise UserError(CHECKIN_OUTSIDE_MSG)
        return best

    @api.model
    def rpc_action_app_check_in_out(self, action_type, geo_information=None):
        """
        Handle mobile app check-in / check-out actions for the current employee.

        SECURITY: Only users with 'Attendance App User' group can use this method.

        RULES:
        1. Only one check-in per day is allowed.
        2. Check-out without a check-in is not allowed
        3. Only one check-out per day is allowed.
        4. Geo-information is optional; if provided, will store latitude, longitude, city, and country_name.
        5. Updates employee.attendance_state automatically.

        PARAMETERS:
        - action_type (str): "check_in" or "check_out" (required)
        - geo_information (dict, optional): can include:
            - latitude, longitude
            - city, country_name
            - location_type (Google Maps provider only)

        RETURNS:
        dict with keys:
        - status: "success"
        - action: "check_in" or "check_out"
        - attendance_id: ID of the attendance record created/updated
        - time: actual timestamp of the action
        """
        if not self.env.user.has_group('bquick_hr_attendance_api.group_hr_attendance_api_user'):
            raise AccessError("Access denied. You need 'Attendance App User' permission to use this feature.")

        if not action_type:
            raise UserError("action_type is required.")

        employee = self.env.user.employee_id
        if not employee:
            raise UserError("Employee not found for the current user.")

        action_dt = fields.Datetime.now()
        action_date = action_dt.date()

        Attendance = self.env['hr.attendance']
        company = employee.company_id.sudo()
        uses_google = (company.bquick_map_provider or 'leaflet_osm') == 'google_maps'
        google_override = uses_google and company.override

        domain = [
            ('employee_id', '=', employee.id),
            ('check_in', '>=', fields.Datetime.to_string(datetime.combine(action_date, datetime.min.time()))),
            ('check_in', '<=', fields.Datetime.to_string(datetime.combine(action_date, datetime.max.time()))),
        ]
        attendance_today = Attendance.search(domain, limit=1)

        lat = lng = city = country = None
        location_type = None
        if geo_information:
            lat = geo_information.get("latitude")
            lng = geo_information.get("longitude")
            city = geo_information.get("city")
            country = geo_information.get("country_name")
            if uses_google:
                location_type = geo_information.get("location_type")

        if action_type == "check_in":
            if attendance_today:
                raise UserError("Already checked in today.")

            checkin_location = self._bquick_match_checkin_location(employee, lat, lng)
            create_vals = {
                'employee_id': employee.id,
                'check_in': action_dt,
                'in_latitude': lat,
                'in_longitude': lng,
                'in_city': city,
                'in_country_name': country,
                'in_mode': 'app',
            }
            if checkin_location:
                create_vals['checkin_location_id'] = checkin_location.id
            if uses_google:
                create_vals['in_location_type'] = location_type

            rec = Attendance.sudo().create(create_vals)

            if google_override:
                rec._bquick_enqueue_geo_backfill('in')
            elif lat and lng and (not city or not country):
                rec._bquick_enqueue_geo_backfill('in')

            employee.attendance_state = "checked_in"

            return {
                "status": "success",
                "action": "check_in",
                "attendance_id": rec.id,
                "time": action_dt
            }

        elif action_type == "check_out":
            if not attendance_today:
                raise UserError("Cannot check out without checking in first today.")

            if attendance_today.check_out:
                raise UserError("Already checked out today.")

            write_vals = {
                'check_out': action_dt,
                'out_latitude': lat,
                'out_longitude': lng,
                'out_city': city,
                'out_country_name': country,
                'out_mode': 'app',
            }
            if uses_google:
                write_vals['out_location_type'] = location_type

            attendance_today.sudo().write(write_vals)

            if google_override:
                attendance_today._bquick_enqueue_geo_backfill('out')
            elif lat and lng and (not city or not country):
                attendance_today._bquick_enqueue_geo_backfill('out')

            employee.attendance_state = "checked_out"

            return {
                "status": "success",
                "action": "check_out",
                "attendance_id": attendance_today.id,
                "time": action_dt
            }

        else:
            raise UserError("Invalid action_type. Use 'check_in' or 'check_out'.")
