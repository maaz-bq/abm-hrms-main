# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class SslSmsConfig(models.Model):
    _name = 'ssl.sms.config'
    _description = 'SSL Wireless SMS Gateway Configuration'
    _rec_name = 'sid'

    active = fields.Boolean(default=True)
    api_token = fields.Char(
        string='API Token',
        help='API token provided by SSL Wireless for authentication.',
    )
    api_token_display = fields.Char(
        string='API Token',
        compute='_compute_api_token_display',
        inverse='_inverse_api_token_display',
        help='Enter a new token to change it. Leave empty to keep the current token.',
    )
    sid = fields.Char(
        string='Sender ID (SID)',
        required=True,
        size=20,
        help='Unique brand/masking name provided by SSL (max 20 chars).'
    )
    base_url = fields.Char(
        string='Base URL',
        required=True,
        help='SSL API base domain, e.g. https://api.sslwireless.com (no trailing slash).'
    )
    api_path = fields.Char(
        string='API Path',
        default='/api/v3/send-sms',
        help='Path to the send-sms endpoint. Use default unless SSL gave you a different path. If you get 404, try /v3/send-sms or ask SSL for the exact URL.'
    )
    test_mobile = fields.Char(
        string='Test Mobile Number',
        help='Optional phone number used when clicking "Test Connection". If empty, the current user\'s mobile is used.'
    )

    @api.depends()
    def _compute_api_token_display(self):
        for config in self:
            config.api_token_display = False

    def _inverse_api_token_display(self):
        for config in self:
            if config.api_token_display:
                config.api_token = config.api_token_display

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            token = vals.pop("api_token_display", None)
            if token:
                vals["api_token"] = token
            elif not vals.get("api_token"):
                vals.pop("api_token", None)
        return super().create(vals_list)

    def write(self, vals):
        token = vals.pop("api_token_display", None)
        if token:
            vals["api_token"] = token
        return super().write(vals)

    @api.constrains('api_token', 'active')
    def _check_api_token(self):
        for config in self:
            if config.active and not config.api_token:
                raise ValidationError(
                    _('API Token is required for an active SSL SMS configuration.')
                )

    @api.model
    def get_config(self):
        """Return the active SSL SMS config record. Raises UserError if none found."""
        config = self.sudo().search([("active", "=", True)], limit=1)
        if not config:
            raise UserError(
                _(
                    "No SSL SMS Gateway configuration found. "
                    "Please create one under Phone / SMS → SSL SMS Gateway."
                )
            )
        return config

    def test_connection(self):
        """Send a test SMS using the configured gateway."""
        self.ensure_one()
        test_number = (
            self.test_mobile
            or self.env.user.mobile
            or self.env.user.partner_id.mobile
        )
        if not test_number:
            raise UserError(
                _(
                    "Set a Test Mobile Number above, or set your mobile on your "
                    "user/partner to send a test SMS."
                )
            )
        self.env.company._get_sms_api_class()(self.env).send_ssl_sms(
            test_number,
            _("Test SMS from Odoo SSL Gateway."),
        )
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Test SMS Sent"),
                "message": _("Test SMS was sent successfully to %s.")
                % test_number,
                "type": "success",
                "sticky": False,
            },
        }

    @api.model
    def send_ssl_sms(self, mobile, message):
        """
        Send one SMS via SSL Wireless (programmatic API).

        Replaces Odoo 13 ``env['sms.api'].custom_send_ssl_sms_api(mobile, msg)``.
        Requires an active SSL SMS configuration.
        """
        return self.env.company._get_sms_api_class()(self.env).send_ssl_sms(
            mobile, message
        )
