# -*- coding: utf-8 -*-
import json
import logging

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.bquick_s2s_peer.models.s2s_errors import S2SPeerAuthError

_logger = logging.getLogger(__name__)


class WarrantySyncController(http.Controller):

    @http.route(
        '/warranty/sync',
        type='http',
        auth='none',
        methods=['POST'],
        csrf=False,
    )
    def sync(self, **kwargs):
        try:
            trust, payload, env = request.env['s2s.bridge'].accept(
                request.httprequest,
            )
            if not isinstance(payload, dict):
                raise UserError('Payload must be a JSON object.')
            events = payload.get('events')
            result = env['zi.warranty.service'].apply_events(
                events,
                origin_erp=trust.instance_code,
            )
        except S2SPeerAuthError as exc:
            return self._respond({'ok': False, 'error': str(exc)}, exc.status)
        except UserError as exc:
            return self._respond({'ok': False, 'error': str(exc)}, 400)
        except Exception as exc:
            _logger.warning(
                'Warranty sync failed (%s)', exc.__class__.__name__,
            )
            return self._respond(
                {'ok': False, 'error': 'Warranty sync failed'},
                500,
            )
        return self._respond({'ok': True, 'result': result})

    def _respond(self, payload, status=200):
        response = request.make_response(
            json.dumps(payload),
            headers=[('Content-Type', 'application/json')],
        )
        response.status_code = status
        return response
