# -*- coding: utf-8 -*-
import math
from uuid import uuid4

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.bquick_hr_attendance_api.models.hr_attendance import (
    CHECKIN_OUTSIDE_MSG,
    EARTH_RADIUS_M,
)


@tagged('post_install', '-at_install')
class TestCheckinWorkLocation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uid = uuid4().hex[:8]
        cls.company = cls.env.company
        cls.user = cls.env['res.users'].create({
            'name': 'Checkin %s' % cls.uid,
            'login': 'checkin.%s' % cls.uid,
            'email': 'checkin.%s@example.com' % cls.uid,
            'groups_id': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('bquick_hr_attendance_api.group_hr_attendance_api_user').id,
            ])],
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Checkin Employee %s' % cls.uid,
            'company_id': cls.company.id,
            'user_id': cls.user.id,
        })
        cls.address = cls.env['res.partner'].create({
            'name': 'Checkin Office %s' % cls.uid,
        })
        cls.Attendance = cls.env['hr.attendance']

    def _location(self, name, latitude=0.0, longitude=0.0):
        return self.env['hr.work.location'].create({
            'name': '%s %s' % (name, self.uid),
            'address_id': self.address.id,
            'company_id': self.company.id,
            'latitude': latitude,
            'longitude': longitude,
        })

    def _geo(self, latitude, longitude):
        return {
            'latitude': latitude,
            'longitude': longitude,
            'city': 'Dhaka',
            'country_name': 'Bangladesh',
        }

    def _check_in(self, latitude, longitude):
        return self.Attendance.with_user(self.user).rpc_action_app_check_in_out(
            'check_in', self._geo(latitude, longitude),
        )

    def _check_out(self, latitude, longitude):
        return self.Attendance.with_user(self.user).rpc_action_app_check_in_out(
            'check_out', self._geo(latitude, longitude),
        )

    def _attendance_count(self):
        return self.Attendance.sudo().search_count([
            ('employee_id', '=', self.employee.id),
        ])

    def _stored(self, result):
        return self.Attendance.sudo().browse(result['attendance_id'])

    def test_toggle_off_allows_any_location(self):
        office = self._location('Far', latitude=23.78, longitude=90.41)
        self.company.attendance_checkin_radius = 50
        self.employee.write({
            'limit_checkin_location': False,
            'allowed_work_location_ids': [(6, 0, [office.id])],
        })
        result = self._check_in(0.0, 0.0)
        self.assertEqual(result['status'], 'success')
        self.assertFalse(self._stored(result).checkin_location_id)

    def test_toggle_on_without_allowed_locations(self):
        self.company.attendance_checkin_radius = 200
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(5, 0, 0)],
        })
        result = self._check_in(23.78, 90.41)
        self.assertEqual(result['status'], 'success')
        self.assertFalse(self._stored(result).checkin_location_id)

    def test_toggle_on_radius_zero(self):
        office = self._location('HQ', latitude=23.78, longitude=90.41)
        self.company.attendance_checkin_radius = 0
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(6, 0, [office.id])],
        })
        result = self._check_in(1.0, 1.0)
        self.assertEqual(result['status'], 'success')
        self.assertFalse(self._stored(result).checkin_location_id)

    def test_inside_one_location(self):
        office = self._location('HQ', latitude=23.78, longitude=90.41)
        self.company.attendance_checkin_radius = 200
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(6, 0, [office.id])],
        })
        result = self._check_in(23.7801, 90.4101)
        self.assertEqual(self._stored(result).checkin_location_id, office)

    def test_outside_every_location(self):
        office = self._location('HQ', latitude=23.78, longitude=90.41)
        self.company.attendance_checkin_radius = 50
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(6, 0, [office.id])],
        })
        before = self._attendance_count()
        with self.assertRaises(UserError) as caught:
            self._check_in(23.90, 90.50)
        self.assertEqual(caught.exception.args[0], CHECKIN_OUTSIDE_MSG)
        self.assertEqual(self._attendance_count(), before)

    def test_inside_two_locations_stores_closest(self):
        near = self._location('Near', latitude=23.7800, longitude=90.4100)
        far = self._location('Far', latitude=23.7900, longitude=90.4100)
        self.company.attendance_checkin_radius = 5000
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(6, 0, [near.id, far.id])],
        })
        result = self._check_in(23.7820, 90.4100)
        self.assertEqual(self._stored(result).checkin_location_id, near)

    def test_on_radius_boundary_is_accepted(self):
        lat, lng = 23.78, 90.41
        radius = 100.0
        office = self._location('Edge', latitude=lat, longitude=lng)
        self.company.attendance_checkin_radius = radius
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(6, 0, [office.id])],
        })
        north_lat = lat + math.degrees(radius / EARTH_RADIUS_M)
        distance = self.Attendance._bquick_distance_m(north_lat, lng, lat, lng)
        self.assertLessEqual(distance, radius)
        result = self._check_in(north_lat, lng)
        self.assertEqual(self._stored(result).checkin_location_id, office)

    def test_location_without_coordinates_is_ignored(self):
        blank = self._location('Blank')
        office = self._location('HQ', latitude=23.78, longitude=90.41)
        self.company.attendance_checkin_radius = 200
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(6, 0, [blank.id, office.id])],
        })
        result = self._check_in(23.7801, 90.4101)
        self.assertEqual(self._stored(result).checkin_location_id, office)

    def test_checkout_outside_keeps_checkin_location(self):
        office = self._location('HQ', latitude=23.78, longitude=90.41)
        self.company.attendance_checkin_radius = 200
        self.employee.write({
            'limit_checkin_location': True,
            'allowed_work_location_ids': [(6, 0, [office.id])],
        })
        checked_in = self._check_in(23.7801, 90.4101)
        result = self._check_out(0.0, 0.0)
        self.assertEqual(result['status'], 'success')
        stored = self._stored(result)
        self.assertEqual(stored.checkin_location_id, office)
        self.assertEqual(stored.id, checked_in['attendance_id'])
        self.assertTrue(stored.check_out)

    def test_views_include_new_fields(self):
        work_loc = self.env['hr.work.location'].get_view(view_type='form')
        self.assertIn('latitude', work_loc['arch'])
        self.assertIn('longitude', work_loc['arch'])
        self.assertIn('Localization', work_loc['arch'])

        employee = self.env['hr.employee'].get_view(view_type='form')
        self.assertIn('limit_checkin_location', employee['arch'])
        self.assertIn('allowed_work_location_ids', employee['arch'])
        self.assertIn('not limit_checkin_location', employee['arch'])

        attendance = self.env['hr.attendance'].get_view(view_type='form')
        self.assertIn('checkin_location_id', attendance['arch'])
        attendance_list = self.env['hr.attendance'].get_view(view_type='list')
        self.assertIn('checkin_location_id', attendance_list['arch'])

        settings = self.env['res.config.settings'].get_view(view_type='form')
        self.assertIn('attendance_checkin_radius', settings['arch'])
