# -*- coding: utf-8 -*-
import json
import logging

from odoo import _, api, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

MAX_EVENTS = 200
TERMINAL_RETURN_STATES = frozenset({'cancelled', 'void', 'expired'})
PRESERVABLE_RECORD_FIELDS = frozenset({'origin_erp', 'warranty_provider'})


class ZiWarrantyService(models.AbstractModel):
    _name = 'zi.warranty.service'
    _description = 'Warranty event processor'

    @api.model
    def _normalize_erp_code(self, code):
        return (code or '').strip().upper()

    @api.model
    def _resolve_origin_erp(self, event, caller_erp):
        from_event = self._normalize_erp_code(event.get('origin_erp'))
        if from_event:
            return from_event
        snapshot = event.get('policy_snapshot')
        if isinstance(snapshot, dict):
            from_snapshot = self._normalize_erp_code(snapshot.get('origin_erp'))
            if from_snapshot:
                return from_snapshot
        return self._normalize_erp_code(caller_erp)

    @api.model
    def _resolve_warranty_provider(self, event, caller_erp, origin_erp):
        from_event = self._normalize_erp_code(event.get('warranty_provider'))
        if from_event:
            return from_event
        snapshot = event.get('policy_snapshot')
        if isinstance(snapshot, dict):
            from_snapshot = self._normalize_erp_code(snapshot.get('warranty_provider'))
            if from_snapshot:
                return from_snapshot
        return origin_erp

    @api.model
    def _resolve_delivering_erp(self, event, caller_erp):
        from_event = self._normalize_erp_code(event.get('delivering_erp'))
        if from_event:
            return from_event
        return self._normalize_erp_code(caller_erp)

    @api.model
    def _preserve_fields_on_update(self, event, record):
        preserve = set()
        rules = event.get('hrms_merge_rules')
        if isinstance(rules, dict):
            for field_name in rules.get('preserve_on_update') or []:
                if field_name in PRESERVABLE_RECORD_FIELDS:
                    preserve.add(field_name)
        if event.get('is_serial_redelivery'):
            preserve.update(PRESERVABLE_RECORD_FIELDS)
        if not record:
            return preserve
        # Only preserve when HRMS already has a value.
        return {
            field_name for field_name in preserve
            if field_name in record._fields and getattr(record, field_name)
        }

    @api.model
    def apply_events(self, events, origin_erp):
        """Apply delivery/return events from an ERP. Returns {'results': [...]}."""
        if events is None:
            events = []
        if not isinstance(events, list):
            raise UserError(_('Warranty events must be a list.'))
        if len(events) > MAX_EVENTS:
            raise UserError(_('Send at most %s warranty events per call.') % MAX_EVENTS)
        caller_erp = self._normalize_erp_code(origin_erp)
        if not caller_erp:
            raise UserError(_('Origin ERP code is required.'))

        results = []
        for event in events:
            if not isinstance(event, dict):
                results.append(self._result_error('unknown', _('Event must be a JSON object.')))
                continue
            event_type = (event.get('event') or '').strip().lower()
            serial = (event.get('product_serial') or '').strip()
            if not serial:
                results.append(self._result_error(event_type or 'unknown', _('Product serial is required.')))
                continue
            try:
                if event_type == 'delivery':
                    results.append(self._apply_delivery(event, caller_erp))
                elif event_type == 'return':
                    results.append(self._apply_return(event, caller_erp))
                else:
                    results.append(self._result_error(
                        event_type or 'unknown',
                        _('Unsupported event type: %s') % (event_type or '?'),
                        product_serial=serial,
                    ))
            except UserError as exc:
                results.append(self._result_error(
                    event_type,
                    str(exc),
                    product_serial=serial,
                ))
            except Exception as exc:
                _logger.warning(
                    'Warranty event failed (%s)', exc.__class__.__name__,
                )
                results.append(self._result_error(
                    event_type,
                    _('Warranty event failed.'),
                    product_serial=serial,
                ))
        return {'results': results}

    @api.model
    def _apply_delivery(self, event, caller_erp):
        serial = (event.get('product_serial') or '').strip()
        Record = self.env['zi.warranty.record']
        record = Record.search([('product_serial', '=', serial)], limit=1)
        action = 'created' if not record else 'updated'

        sold_by = event.get('sold_by') if isinstance(event.get('sold_by'), dict) else {}
        delivered_to = event.get('delivered_to') if isinstance(event.get('delivered_to'), dict) else {}
        intercompany = bool(event.get('intercompany'))
        product_name = (event.get('product_name') or '').strip()

        origin_erp = self._resolve_origin_erp(event, caller_erp)
        warranty_provider = self._resolve_warranty_provider(event, caller_erp, origin_erp)
        delivering_erp = self._resolve_delivering_erp(event, caller_erp)

        vals = {
            'product_serial': serial,
            'state': 'inactive',
            'intercompany': intercompany,
            'origin_erp': origin_erp,
            'warranty_provider': warranty_provider,
            'delivering_erp': delivering_erp,
            'product_name': product_name,
            'sold_by_name': (sold_by.get('name') or '').strip(),
            'sold_by_customer_type': sold_by.get('mobile_customer_type') or False,
            'delivered_to_name': (delivered_to.get('name') or '').strip(),
            'delivered_to_customer_type': delivered_to.get('mobile_customer_type') or False,
            'activation_date': False,
        }
        if record:
            for field_name in self._preserve_fields_on_update(event, record):
                vals.pop(field_name, None)
            record.write(vals)
        else:
            record = Record.create(vals)

        record.set_policy_snapshot(event.get('policy_snapshot'))
        record.set_delivery_ref(event.get('delivery_ref'))
        record.component_line_ids.unlink()
        self._create_component_lines(record, event)

        return {
            'ok': True,
            'event': 'delivery',
            'product_serial': serial,
            'warranty_record_id': record.id,
            'action': action,
        }

    @api.model
    def _apply_return(self, event, caller_erp):
        serial = (event.get('product_serial') or '').strip()
        record = self.env['zi.warranty.record'].search([
            ('product_serial', '=', serial),
        ], limit=1)
        if not record:
            return {
                'ok': True,
                'event': 'return',
                'product_serial': serial,
                'warranty_record_id': False,
                'action': 'unchanged',
            }
        if record.state in TERMINAL_RETURN_STATES:
            return {
                'ok': True,
                'event': 'return',
                'product_serial': serial,
                'warranty_record_id': record.id,
                'action': 'unchanged',
            }
        delivering_erp = self._resolve_delivering_erp(event, caller_erp)
        record.write({
            'state': 'cancelled',
            'delivering_erp': delivering_erp,
        })
        record.set_delivery_ref(event.get('delivery_ref'))
        return {
            'ok': True,
            'event': 'return',
            'product_serial': serial,
            'warranty_record_id': record.id,
            'action': 'updated',
        }

    @api.model
    def _create_component_lines(self, record, event):
        components = event.get('component_serials') or []
        if not isinstance(components, list):
            return
        snapshot = event.get('policy_snapshot') if isinstance(event.get('policy_snapshot'), dict) else {}
        snapshot_components = {
            line.get('product_id'): line
            for line in (snapshot.get('components') or [])
            if isinstance(line, dict)
        }
        Line = self.env['zi.warranty.record.component.line']
        for item in components:
            if not isinstance(item, dict):
                continue
            comp_serial = (item.get('serial') or '').strip()
            if not comp_serial:
                continue
            product_id = item.get('product_id')
            meta = snapshot_components.get(product_id) if product_id else {}
            if not isinstance(meta, dict):
                meta = {}
            period_unit = meta.get('period_unit') or False
            Line.create({
                'record_id': record.id,
                'component_serial': comp_serial,
                'product_name': (item.get('product_name') or meta.get('product_name') or '').strip(),
                'period_unit': period_unit or False,
                'period_value': meta.get('period_value') or 0,
                'same_as_product': bool(meta.get('same_as_product')),
                'state': 'inactive',
            })

    @api.model
    def _result_error(self, event_type, message, product_serial=False):
        return {
            'ok': False,
            'event': event_type or 'unknown',
            'product_serial': product_serial or '',
            'error': message,
        }

    @api.model
    def grant_technical_user(self):
        """Allow the S2S peer user to create and update warranty records."""
        user = self.env.ref('bquick_s2s_peer.user_s2s_peer', raise_if_not_found=False)
        if not user:
            return
        group = self.env.ref(
            'warranty_service.group_zi_warranty_user',
            raise_if_not_found=False,
        )
        if group and group not in user.groups_id:
            user.write({'groups_id': [(4, group.id)]})
