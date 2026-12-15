# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import models

from ..friend_signup import friend_location_summary


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    def session_info(self):
        info = super().session_info()
        if info.get("uid"):
            user = self.env.user
            info["firebase_device_id"] = user.firebase_device_id or False
            info["is_technician"] = user.is_technician
            info["is_plumber"] = user.is_plumber
            info["is_approved"] = user.is_approved
            info.update(friend_location_summary(user))
        else:
            info["firebase_device_id"] = False
            info["is_technician"] = False
            info["is_plumber"] = False
            info["is_approved"] = False
            info.update(
                {
                    "division_id": False,
                    "division": False,
                    "district_id": False,
                    "district": False,
                    "upazila_id": False,
                    "upazila": False,
                    "postcode_id": False,
                    "postcode": False,
                    "friend_nid_number": False,
                    "friend_phone": False,
                    "is_technician": False,
                    "is_plumber": False,
                }
            )
        return info
