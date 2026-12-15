# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.osv import expression

from ..friend_constants import FRIEND_BKASH_ACCOUNT_TYPE_SELECTION, user_is_friend


class ResUsers(models.Model):
    _inherit = "res.users"

    is_technician = fields.Boolean(
        string="Technician",
        default=False,
        help="ZI Bondhu: user is a field technician.",
    )
    is_plumber = fields.Boolean(
        string="Plumber",
        default=False,
        help="ZI Bondhu: user is a plumber.",
    )
    is_approved = fields.Boolean(
        string="Approved",
        default=False,
        help="ZI Bondhu: user account is approved for mobile access.",
    )
    friend_phone = fields.Char(
        string="Friend phone",
        help="Mobile phone number from the ZI Bondhu signup.",
    )
    friend_bkash_number = fields.Char(
        string="bKash number",
        copy=False,
        index=True,
        help="bKash mobile wallet number for ZI Bondhu technicians/plumbers.",
    )
    friend_bkash_account_type = fields.Selection(
        selection=FRIEND_BKASH_ACCOUNT_TYPE_SELECTION,
        string="bKash account type",
        copy=False,
        help="bKash wallet type: Personal, Merchant, or Agent.",
    )
    friend_bkash_change_request_ids = fields.One2many(
        "friend.bkash.change.request",
        "user_id",
        string="bKash change history",
    )
    friend_bkash_pending_request_id = fields.Many2one(
        "friend.bkash.change.request",
        string="Pending bKash change",
        compute="_compute_friend_bkash_pending_request_id",
    )
    friend_nid_number = fields.Char(
        string="NID number",
        copy=False,
        index=True,
    )
    friend_nid_front = fields.Image(
        string="NID front",
        copy=False,
        attachment=True,
        max_width=1920,
        max_height=1920,
    )
    friend_nid_back = fields.Image(
        string="NID back",
        copy=False,
        attachment=True,
        max_width=1920,
        max_height=1920,
    )
    friend_nominee_name = fields.Char(
        string="Nominee name",
        copy=False,
        help="Full name of the nominee for the ZI Bondhu registration.",
    )
    friend_nominee_phone = fields.Char(
        string="Nominee phone",
        copy=False,
        help="Mobile number of the nominee.",
    )
    friend_nominee_relation = fields.Char(
        string="Nominee relationship",
        copy=False,
        help="Relationship to the applicant (e.g. spouse, parent, sibling).",
    )
    friend_nominee_nid_number = fields.Char(
        string="Nominee NID number",
        copy=False,
        help="National ID number of the nominee.",
    )
    friend_nominee_nid_front = fields.Image(
        string="Nominee NID front",
        copy=False,
        attachment=True,
        max_width=1920,
        max_height=1920,
    )
    friend_nominee_nid_back = fields.Image(
        string="Nominee NID back",
        copy=False,
        attachment=True,
        max_width=1920,
        max_height=1920,
    )
    division_id = fields.Many2one(
        "division",
        string="Division",
        ondelete="restrict",
    )
    district_id = fields.Many2one(
        "district",
        string="District",
        ondelete="restrict",
    )
    upazila_id = fields.Many2one(
        "district.thana",
        string="Upazila / Thana",
        ondelete="restrict",
    )
    postcode_id = fields.Many2one(
        "postcode",
        string="Post code",
        ondelete="restrict",
    )

    @api.model
    def _search_display_name(self, operator, value):
        """Allow finding Bondhu users by login / phone / bKash / NID, not only name."""
        domain = super()._search_display_name(operator, value)
        if not value or operator not in ("=", "ilike", "=ilike", "like", "=like"):
            return domain
        phone_fields = (
            "login",
            "friend_phone",
            "friend_bkash_number",
            "friend_nid_number",
        )
        extra_domain = expression.OR(
            [[(field_name, operator, value)] for field_name in phone_fields]
        )
        matches = self.sudo().with_context(active_test=False).search(extra_domain)
        if matches:
            domain = expression.OR([domain, [("id", "in", matches.ids)]])
        return domain

    def action_friend_approve(self):
        non_friend = self.filtered(lambda user: not user_is_friend(user))
        if non_friend:
            raise UserError(
                _("Only ZI Bondhu registrations can be approved: %s")
                % ", ".join(non_friend.mapped("name"))
            )
        self.write({"is_approved": True})

    def action_print_friend_portal_registration_pdf(self):
        """Download the same registration application PDF as the public portal."""
        from ..friend_portal_signup_pdf import PORTAL_SIGNUP_PDF_REPORT

        friends = self.filtered(user_is_friend)
        if not friends:
            raise UserError(_("This PDF is only available for ZI Bondhu users."))
        return self.env.ref(PORTAL_SIGNUP_PDF_REPORT).report_action(friends)

    def friend_portal_registration_brand_company(self):
        """Company whose logo is printed on the portal registration PDF."""
        from ..friend_portal_signup_pdf import portal_registration_brand_company

        self.ensure_one()
        return portal_registration_brand_company(self.env, self)

    @api.model
    def friend_portal_registration_logos(self):
        """Embedded ZI Bondhu / ZI Group logos for the registration PDF header."""
        import base64
        import os

        from odoo.modules.module import get_module_resource

        logos = {}
        for key, filename in (
            ("zi_bondhu", "zi_bondhu_logo.png"),
            ("zi_group", "zi_group_logo.png"),
        ):
            path = get_module_resource("zi_bondhu_app", "static/img", filename)
            if path and os.path.isfile(path):
                with open(path, "rb") as logo_file:
                    logos[key] = base64.b64encode(logo_file.read())
            else:
                logos[key] = False
        return logos

    @api.depends("friend_bkash_change_request_ids.state")
    def _compute_friend_bkash_pending_request_id(self):
        Request = self.env["friend.bkash.change.request"]
        for user in self:
            pending = Request.search(
                [("user_id", "=", user.id), ("state", "=", "pending")],
                limit=1,
            )
            user.friend_bkash_pending_request_id = pending.id if pending else False

    @api.model
    def _normalize_friend_unique_value(self, value):
        return str(value or "").strip()

    @api.model
    def _find_friend_duplicate(self, field_name, value, exclude_user_ids=None):
        normalized = self._normalize_friend_unique_value(value)
        if not normalized:
            return self.browse()
        domain = [(field_name, "=", normalized)]
        if exclude_user_ids:
            domain.append(("id", "not in", list(exclude_user_ids)))
        return self.sudo().search(domain, limit=1)

    @api.constrains("friend_bkash_number")
    def _check_friend_bkash_number_unique(self):
        for user in self:
            normalized = user._normalize_friend_unique_value(user.friend_bkash_number)
            if not normalized:
                continue
            duplicate = user._find_friend_duplicate(
                "friend_bkash_number",
                normalized,
                exclude_user_ids=user.ids,
            )
            if duplicate:
                raise ValidationError(
                    _("Another user already uses this bKash number: %s") % normalized
                )

    @api.constrains("friend_nid_number")
    def _check_friend_nid_number_unique(self):
        for user in self:
            normalized = user._normalize_friend_unique_value(user.friend_nid_number)
            if not normalized:
                continue
            duplicate = user._find_friend_duplicate(
                "friend_nid_number",
                normalized,
                exclude_user_ids=user.ids,
            )
            if duplicate:
                raise ValidationError(
                    _("Another user already uses this NID number: %s") % normalized
                )

    def _ensure_friend_helpdesk_group(self):
        group = self.env.ref(
            "zi_bondhu_app.group_friend_helpdesk_technician",
            raise_if_not_found=False,
        )
        if not group:
            return
        for user in self.filtered(user_is_friend):
            if group not in user.groups_id:
                user.write({"groups_id": [(4, group.id)]})

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        users._ensure_friend_helpdesk_group()
        return users

    def write(self, vals):
        if (
            ("friend_bkash_number" in vals or "friend_bkash_account_type" in vals)
            and not self.env.context.get("from_friend_bkash_workflow")
        ):
            Request = self.env["friend.bkash.change.request"]
            reviewer = self.env.user
            for user in self:
                old_number = user.friend_bkash_number
                new_number = vals.get("friend_bkash_number", user.friend_bkash_number)
                old_account_type = user.friend_bkash_account_type
                new_account_type = vals.get(
                    "friend_bkash_account_type", user.friend_bkash_account_type
                )
                number_changed = user._normalize_friend_unique_value(
                    old_number
                ) != user._normalize_friend_unique_value(new_number)
                type_changed = old_account_type != new_account_type
                if number_changed or type_changed:
                    Request._create_admin_override_log(
                        user,
                        old_number,
                        new_number,
                        reviewer,
                        old_account_type=old_account_type,
                        new_account_type=new_account_type,
                    )
        res = super().write(vals)
        if "is_technician" in vals or "is_plumber" in vals:
            self._ensure_friend_helpdesk_group()
        return res
