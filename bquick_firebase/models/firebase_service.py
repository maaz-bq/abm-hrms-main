# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

import json
import logging

import requests

from odoo import api, models

_logger = logging.getLogger(__name__)

FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
FCM_SEND_URL = "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"


def _mask_device_token(token):
    token = (token or "").strip()
    if not token:
        return "<empty>"
    if len(token) <= 12:
        return "***"
    return "%s...%s" % (token[:6], token[-4:])


def _format_fcm_response_body(response, max_len=2000):
    text = (response.text or "").strip()
    if not text:
        return "<empty body>"
    try:
        return json.dumps(response.json(), ensure_ascii=True)
    except ValueError:
        return text[:max_len]


class BquickFirebaseService(models.AbstractModel):
    _name = "bquick.firebase.service"
    _description = "Firebase Cloud Messaging service"

    @api.model
    def _log(self, level, message, *args, exc_info=False):
        _logger.log(level, "bquick_firebase: " + message, *args, exc_info=exc_info)

    @api.model
    def _trace_enabled(self):
        """Temporary verbose pipeline logging (Settings → Firebase → Trace logs)."""
        return (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("bquick_firebase.debug_trace", "True")
            == "True"
        )

    @api.model
    def _trace(self, step, **details):
        if not self._trace_enabled():
            return
        if details:
            parts = ["%s=%r" % (key, value) for key, value in details.items()]
            self._log(logging.INFO, "[trace] %s | %s", step, ", ".join(parts))
        else:
            self._log(logging.INFO, "[trace] %s", step)

    @api.model
    def _get_firebase_config(self):
        """Read config with sudo so FCM can run for non-admin users (e.g. helpdesk)."""
        return self.env["bquick.firebase.config"].sudo().get_singleton()

    @api.model
    def is_enabled(self):
        active = self._get_firebase_config().active
        self._trace("is_enabled", result=active)
        return active

    @api.model
    def get_config(self):
        """Return FCM config dict or None if not configured."""
        self._trace("get_config.start")
        fb_config = self._get_firebase_config()
        if not fb_config.active:
            self._trace("get_config.stop", reason="firebase_disabled")
            self._log(logging.INFO, "Firebase is disabled in configuration")
            return None
        project_id = (fb_config.project_id or "").strip()
        self._trace(
            "get_config.check_project",
            project_id=project_id or "<empty>",
            credential_storage=fb_config.credential_storage,
        )
        service_account_info = fb_config._load_service_account_info()
        if not project_id:
            self._trace("get_config.stop", reason="missing_project_id")
            self._log(logging.WARNING, "Firebase enabled but project_id is not set")
            return None
        if not service_account_info:
            self._trace(
                "get_config.stop",
                reason="missing_service_account",
                credential_storage=fb_config.credential_storage,
            )
            self._log(
                logging.WARNING,
                "Firebase enabled but service account credentials are missing "
                "(storage=%s)",
                fb_config.credential_storage,
            )
            return None
        if not service_account_info.get("project_id"):
            service_account_info["project_id"] = project_id
        self._trace(
            "get_config.ok",
            project_id=project_id,
            credential_storage=fb_config.credential_storage,
            service_account_type=service_account_info.get("type"),
        )
        self._log(
            logging.INFO,
            "using Firebase project %s (credentials via %s)",
            project_id,
            fb_config.credential_storage,
        )
        return {
            "project_id": project_id,
            "service_account_info": service_account_info,
        }

    @api.model
    def _get_access_token(self, service_account_info):
        self._trace("access_token.start", scope=FCM_SCOPE)
        try:
            from google.auth.transport.requests import Request
            from google.oauth2 import service_account
        except ImportError:
            self._trace("access_token.stop", reason="google_auth_not_installed")
            self._log(
                logging.ERROR,
                "google-auth is not installed (pip install google-auth)",
            )
            return None
        try:
            credentials = service_account.Credentials.from_service_account_info(
                service_account_info,
                scopes=[FCM_SCOPE],
            )
            credentials.refresh(Request())
        except Exception as exc:
            self._trace("access_token.stop", reason="refresh_failed", error=str(exc))
            self._log(logging.ERROR, "failed to obtain FCM access token", exc_info=True)
            return None
        self._trace("access_token.ok")
        self._log(logging.INFO, "FCM access token obtained successfully")
        return credentials.token

    @api.model
    def _log_http_response(self, response, *, label, token_preview, success):
        body = _format_fcm_response_body(response)
        if success:
            message_name = None
            try:
                message_name = response.json().get("name")
            except ValueError:
                pass
            if message_name:
                self._log(
                    logging.INFO,
                    "FCM response for %s token %s — HTTP %s, message_id=%s, body=%s",
                    label,
                    token_preview,
                    response.status_code,
                    message_name,
                    body,
                )
            else:
                self._log(
                    logging.INFO,
                    "FCM response for %s token %s — HTTP %s, body=%s",
                    label,
                    token_preview,
                    response.status_code,
                    body,
                )
            return
        self._log(
            logging.WARNING,
            "FCM response for %s token %s — HTTP %s, body=%s",
            label,
            token_preview,
            response.status_code,
            body,
        )

    @api.model
    def _clear_invalid_device_token(self, device_token):
        users = (
            self.env["res.users"]
            .sudo()
            .search([("firebase_device_token", "=", device_token)])
        )
        if users:
            users.write({"firebase_device_token": False})
            self._log(
                logging.INFO,
                "cleared invalid firebase_device_token for user(s) %s",
                ", ".join(users.mapped("name")),
            )

    @api.model
    def _handle_fcm_error_response(self, response, device_token):
        try:
            payload = response.json()
        except ValueError:
            return
        err = payload.get("error") or {}
        error_status = err.get("status", "")
        error_message = err.get("message", "")
        if error_status or error_message:
            self._log(
                logging.WARNING,
                "FCM error status=%s message=%s",
                error_status,
                error_message,
            )
        details = err.get("details") or []
        unregistered = any(d.get("errorCode") == "UNREGISTERED" for d in details)
        if error_status not in ("NOT_FOUND", "UNREGISTERED") and not unregistered:
            return
        self._clear_invalid_device_token(device_token)

    @api.model
    def _build_fcm_v1_message(
        self,
        device_token,
        *,
        title,
        body,
        data=None,
        data_only=False,
    ):
        """Build an FCM HTTP v1 message dict.

        When ``data_only`` is True, omit the ``notification`` block so mobile apps
        (e.g. Flutter) receive the payload in background/terminated handlers.
        Title and body are always copied into ``data`` for display.
        """
        payload_data = {k: str(v) for k, v in (data or {}).items()}
        if title and "title" not in payload_data:
            payload_data["title"] = str(title)
        if body and "body" not in payload_data:
            payload_data["body"] = str(body)

        message = {
            "message": {
                "token": (device_token or "").strip(),
                "data": payload_data,
            }
        }
        if data_only:
            message["message"]["android"] = {"priority": "high"}
        else:
            message["message"]["notification"] = {"title": title, "body": body}
        return message

    @api.model
    def send_notification(
        self,
        device_token,
        *,
        title,
        body,
        data=None,
        recipient_label=None,
        data_only=False,
    ):
        """Deliver one FCM notification (transport only). Returns True on success."""
        token_preview = _mask_device_token(device_token)
        label = recipient_label or "unknown"
        self._trace(
            "send_notification.start",
            recipient=label,
            token=token_preview,
            title=title,
            body=body,
            data_keys=list((data or {}).keys()),
            data_only=data_only,
        )
        if not (device_token or "").strip():
            self._trace(
                "send_notification.stop", reason="empty_device_token", recipient=label
            )
            self._log(logging.WARNING, "skip send for %s (empty device token)", label)
            return False
        config = self.get_config()
        if not config:
            self._trace("send_notification.stop", reason="no_config", recipient=label)
            self._log(
                logging.WARNING,
                "skip send for %s token %s (Firebase not configured)",
                label,
                token_preview,
            )
            return False
        access_token = self._get_access_token(config["service_account_info"])
        if not access_token:
            self._trace(
                "send_notification.stop", reason="no_access_token", recipient=label
            )
            self._log(
                logging.WARNING,
                "skip send for %s token %s (no access token)",
                label,
                token_preview,
            )
            return False

        message = self._build_fcm_v1_message(
            device_token,
            title=title,
            body=body,
            data=data,
            data_only=data_only,
        )

        url = FCM_SEND_URL.format(project_id=config["project_id"])
        self._trace(
            "send_notification.http_request",
            recipient=label,
            url=url,
            token=token_preview,
            has_data=bool(message["message"].get("data")),
            data_only=data_only,
        )
        self._log(
            logging.INFO,
            "sending push to %s token %s title=%r data_only=%s",
            label,
            token_preview,
            title,
            data_only,
        )
        try:
            response = requests.post(
                url,
                headers={
                    "Authorization": "Bearer %s" % access_token,
                    "Content-Type": "application/json",
                },
                json=message,
                timeout=30,
            )
        except requests.RequestException as exc:
            self._trace(
                "send_notification.http_error",
                recipient=label,
                token=token_preview,
                error=str(exc),
            )
            self._log(
                logging.ERROR,
                "HTTP request failed for %s token %s: %s",
                label,
                token_preview,
                exc,
                exc_info=True,
            )
            return False

        self._trace(
            "send_notification.http_response",
            recipient=label,
            token=token_preview,
            status_code=response.status_code,
            body_preview=_format_fcm_response_body(response, max_len=500),
        )
        if response.status_code == 200:
            self._log_http_response(
                response, label=label, token_preview=token_preview, success=True
            )
            self._trace("send_notification.done", recipient=label, result="success")
            return True

        self._log_http_response(
            response, label=label, token_preview=token_preview, success=False
        )
        self._handle_fcm_error_response(response, device_token)
        self._trace("send_notification.done", recipient=label, result="failed")
        return False

    @api.model
    def send_notifications(self, notifications):
        """Deliver multiple prepared notifications.

        Each item is a dict with keys: device_token, title, body, and optionally
        data, recipient_label.

        Returns {"sent": n, "failed": n}.
        """
        self._trace("send_notifications.start", count=len(notifications))
        success = 0
        failed = 0
        for item in notifications:
            if self.send_notification(
                item.get("device_token"),
                title=item.get("title") or "",
                body=item.get("body") or "",
                data=item.get("data"),
                recipient_label=item.get("recipient_label"),
            ):
                success += 1
            else:
                failed += 1
        result = {"sent": success, "failed": failed}
        self._trace("send_notifications.done", **result)
        return result

    @api.model
    def send_notifications_to_users(
        self,
        users,
        *,
        title,
        body,
        data=None,
        token_field="firebase_device_token",
        data_only=False,
    ):
        """Deliver one prepared message to users that have a device token."""
        self._trace(
            "send_notifications_to_users.start",
            user_count=len(users),
            title=title,
            data_only=data_only,
            users=", ".join(users.mapped("display_name")) or "<none>",
        )
        success = 0
        failed = 0
        sent_tokens = set()
        for user in users:
            token = (getattr(user, token_field, None) or "").strip()
            if not token:
                self._trace(
                    "send_notifications_to_users.skip_user",
                    user=user.display_name,
                    reason="no_token",
                )
                continue
            if token in sent_tokens:
                self._log(
                    logging.INFO,
                    "skip duplicate token for %s",
                    user.display_name,
                )
                continue
            sent_tokens.add(token)
            if self.send_notification(
                token,
                title=title,
                body=body,
                data=data,
                recipient_label=user.display_name,
                data_only=data_only,
            ):
                success += 1
            else:
                failed += 1
        result = {"sent": success, "failed": failed}
        self._trace("send_notifications_to_users.done", **result)
        return result

    @api.model
    def send_push(
        self,
        device_token,
        *,
        title,
        body,
        data=None,
        recipient_label=None,
        data_only=False,
    ):
        """Backward-compatible alias for :meth:`send_notification`."""
        return self.send_notification(
            device_token,
            title=title,
            body=body,
            data=data,
            recipient_label=recipient_label,
            data_only=data_only,
        )

    @api.model
    def send_push_to_users(
        self,
        users,
        *,
        title,
        body,
        data=None,
        token_field="firebase_device_token",
        data_only=False,
    ):
        """Backward-compatible alias for :meth:`send_notifications_to_users`."""
        return self.send_notifications_to_users(
            users,
            title=title,
            body=body,
            data=data,
            token_field=token_field,
            data_only=data_only,
        )

    @api.model
    def run_queue_jobs(self, extra_domain=None):
        """Run pending/enqueued queue_job records matching ``extra_domain``.

        Requires the ``queue_job`` module. Returns {"done": n, "failed": n}.
        """
        if "queue.job" not in self.env:
            self._log(logging.WARNING, "queue_job is not installed")
            return {"done": 0, "failed": 0}

        from odoo.addons.queue_job.job import ENQUEUED, Job, PENDING

        domain = [("state", "in", (PENDING, ENQUEUED))]
        if extra_domain:
            domain += list(extra_domain)
        records = self.env["queue.job"].sudo().search(domain, order="date_created")
        if not records:
            self._log(logging.INFO, "no pending queue jobs for domain %s", domain)
            return {"done": 0, "failed": 0}

        done = 0
        failed = 0
        for rec in records:
            job = Job.load(self.env, rec.uuid)
            self._log(
                logging.INFO,
                "manually running queue job %s (uuid=%s, state=%s)",
                rec.id,
                rec.uuid,
                rec.state,
            )
            try:
                if job.state == PENDING:
                    job.set_enqueued()
                    job.store()
                if job.state == ENQUEUED:
                    job.set_started()
                    job.store()
                    self.env.cr.commit()
                job.perform()
                job.set_done()
                job.store()
                self.env.cr.commit()
                done += 1
            except Exception:
                import traceback

                self._log(
                    logging.ERROR,
                    "manual queue job %s failed",
                    rec.uuid,
                    exc_info=True,
                )
                job.set_failed(exc_info=traceback.format_exc())
                job.store()
                self.env.cr.commit()
                failed += 1
        self._log(logging.INFO, "manual run finished — done=%s failed=%s", done, failed)
        return {"done": done, "failed": failed}
