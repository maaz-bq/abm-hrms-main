# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..friend_constants import FRIEND_BKASH_ACCOUNT_TYPE_SELECTION


class FriendBkashChangeRequest(models.Model):
    _name = "friend.bkash.change.request"
    _description = "Friend bKash Change Request"
    _order = "id desc"

    name = fields.Char(string="Reference", required=True, copy=False, default="New")
    user_id = fields.Many2one(
        "res.users",
        string="Friend user",
        required=True,
        ondelete="cascade",
        index=True,
    )
    request_type = fields.Selection(
        selection=[
            ("initial_link", "Set request"),
            ("change_request", "Update request"),
            ("admin_override", "Admin override"),
        ],
        string="Type",
        required=True,
        index=True,
    )
    state = fields.Selection(
        selection=[
            ("pending", "Pending"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        required=True,
        default="pending",
        index=True,
    )
    old_number = fields.Char(string="Previous bKash number", copy=False)
    new_number = fields.Char(string="New bKash number", required=True, copy=False)
    old_account_type = fields.Selection(
        selection=FRIEND_BKASH_ACCOUNT_TYPE_SELECTION,
        string="Previous bKash account type",
        copy=False,
    )
    new_account_type = fields.Selection(
        selection=FRIEND_BKASH_ACCOUNT_TYPE_SELECTION,
        string="New bKash account type",
        copy=False,
    )
    requested_by_id = fields.Many2one(
        "res.users",
        string="Requested by",
        default=lambda self: self.env.user,
        readonly=True,
    )
    requested_at = fields.Datetime(
        string="Requested at",
        default=fields.Datetime.now,
        readonly=True,
    )
    reviewed_by_id = fields.Many2one("res.users", string="Reviewed by", readonly=True)
    reviewed_at = fields.Datetime(string="Reviewed at", readonly=True)
    rejection_reason = fields.Text(string="Rejection reason")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "friend.bkash.change.request"
                ) or "New"
        return super().create(vals_list)

    @api.model
    def _normalize_bkash_number(self, value):
        return self.env["res.users"]._normalize_friend_unique_value(value)

    @api.model
    def _find_pending_for_user(self, user_id):
        return self.search(
            [
                ("user_id", "=", user_id),
                ("state", "=", "pending"),
            ],
            limit=1,
        )

    @api.model
    def _assert_bkash_number_available(self, number, exclude_user_ids=None):
        normalized = self._normalize_bkash_number(number)
        if not normalized:
            raise UserError(_("friend_bkash_number is required."))
        duplicate_user = self.env["res.users"]._find_friend_duplicate(
            "friend_bkash_number",
            normalized,
            exclude_user_ids=exclude_user_ids,
        )
        if duplicate_user:
            raise UserError(_("An account with this bKash number already exists."))
        pending_domain = [
            ("state", "=", "pending"),
            ("new_number", "=", normalized),
        ]
        if exclude_user_ids:
            pending_domain.append(("user_id", "not in", list(exclude_user_ids)))
        pending = self.sudo().search(pending_domain, limit=1)
        if pending:
            raise UserError(_("This bKash number is already pending on another request."))
        return normalized

    def _write_user_bkash(self, number, account_type):
        self.ensure_one()
        self.user_id.with_context(from_friend_bkash_workflow=True).sudo().write(
            {
                "friend_bkash_number": number,
                "friend_bkash_account_type": account_type,
            }
        )

    def action_approve(self):
        for request in self:
            if request.state != "pending":
                raise UserError(_("Only pending requests can be approved."))
            if not request.new_account_type:
                raise UserError(_("bKash account type is required on this request."))
            if (
                request.request_type == "initial_link"
                and request.user_id.friend_bkash_number
            ):
                raise UserError(
                    _(
                        "This user already has an approved bKash number. "
                        "Reject this set request or approve an update request instead."
                    )
                )
            request._assert_bkash_number_available(
                request.new_number,
                exclude_user_ids=request.user_id.ids,
            )
            request._write_user_bkash(request.new_number, request.new_account_type)
            request.write(
                {
                    "state": "approved",
                    "reviewed_by_id": self.env.user.id,
                    "reviewed_at": fields.Datetime.now(),
                }
            )
        return True

    def action_reject(self):
        for request in self:
            if request.state != "pending":
                raise UserError(_("Only pending requests can be rejected."))
            request.write(
                {
                    "state": "rejected",
                    "reviewed_by_id": self.env.user.id,
                    "reviewed_at": fields.Datetime.now(),
                }
            )
        return True

    @api.model
    def _create_set_request(self, user, new_number, new_account_type):
        pending = self._find_pending_for_user(user.id)
        if pending:
            raise UserError(
                _("You already have a pending bKash request awaiting approval.")
            )
        return self.sudo().create(
            {
                "user_id": user.id,
                "request_type": "initial_link",
                "state": "pending",
                "old_number": False,
                "new_number": new_number,
                "old_account_type": False,
                "new_account_type": new_account_type,
                "requested_by_id": user.id,
            }
        )

    @api.model
    def _create_update_request(
        self, user, old_number, new_number, old_account_type, new_account_type
    ):
        pending = self._find_pending_for_user(user.id)
        if pending:
            raise UserError(
                _("You already have a pending bKash request awaiting approval.")
            )
        return self.sudo().create(
            {
                "user_id": user.id,
                "request_type": "change_request",
                "state": "pending",
                "old_number": old_number or False,
                "new_number": new_number,
                "old_account_type": old_account_type or False,
                "new_account_type": new_account_type,
                "requested_by_id": user.id,
            }
        )

    @api.model
    def _create_admin_override_log(
        self,
        user,
        old_number,
        new_number,
        reviewer,
        old_account_type=False,
        new_account_type=False,
    ):
        return self.sudo().create(
            {
                "user_id": user.id,
                "request_type": "admin_override",
                "state": "approved",
                "old_number": old_number or False,
                "new_number": new_number or False,
                "old_account_type": old_account_type or False,
                "new_account_type": new_account_type or False,
                "requested_by_id": reviewer.id,
                "reviewed_by_id": reviewer.id,
                "reviewed_at": fields.Datetime.now(),
            }
        )

    def action_cancel(self):
        for request in self:
            if request.state != "pending":
                raise UserError(_("Only pending requests can be cancelled."))
            request.write({"state": "cancelled"})
        return True
