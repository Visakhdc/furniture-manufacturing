from collections import defaultdict
from datetime import datetime, time

from odoo import api, fields, models

REPORT_TITLES = {
    'state': 'Manufacturing Status Report',
    'product': 'Top Manufactured Products',
    'raw': 'Top Moving Raw Materials',
}


class FurnitureAnalysisReport(models.AbstractModel):
    _name = 'report.furniture_manufacturing.report_furniture_analysis'
    _description = 'Furniture Manufacturing Analysis Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        data = data or {}
        report_type = data.get('report_type') or 'state'
        date_from = fields.Date.to_date(data.get('date_from'))
        date_to = fields.Date.to_date(data.get('date_to'))
        top_n = data.get('top_n') or 0

        values = {
            'doc_ids': docids,
            'doc_model': 'furniture.report.wizard',
            'docs': self.env['furniture.report.wizard'].browse(docids),
            'report_type': report_type,
            'title': REPORT_TITLES.get(report_type, ''),
            'date_from': date_from,
            'date_to': date_to,
            'top_n': top_n,
            'company': self.env.company,
            'currency': self.env.company.currency_id,
            'print_date': fields.Datetime.now(),
        }
        getter = getattr(self, '_get_%s_lines' % report_type)
        values.update(getter(date_from, date_to, top_n))
        return values

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _datetime_domain(self, field, date_from, date_to):
        domain = []
        if date_from:
            domain.append((field, '>=', datetime.combine(date_from, time.min)))
        if date_to:
            domain.append((field, '<=', datetime.combine(date_to, time.max)))
        return domain

    def _date_domain(self, field, date_from, date_to):
        domain = []
        if date_from:
            domain.append((field, '>=', date_from))
        if date_to:
            domain.append((field, '<=', date_to))
        return domain

    # ------------------------------------------------------------------
    # 1. Status-wise report
    # ------------------------------------------------------------------
    def _get_state_lines(self, date_from, date_to, top_n):
        Order = self.env['furniture.management']
        orders = Order.search(
            self._datetime_domain('date', date_from, date_to),
            order='date asc, id asc')
        by_state = defaultdict(lambda: Order.browse())
        for order in orders:
            by_state[order.state] |= order
        groups = []
        for key, label in Order._fields['state'].selection:
            recs = by_state[key]
            groups.append({
                'key': key,
                'label': label,
                'orders': recs,
                'count': len(recs),
                'qty': sum(recs.mapped('on_hand')),
                'payments': sum(recs.mapped('total_worker_payment')),
            })
        return {
            'groups': groups,
            'total_count': len(orders),
            'total_qty': sum(orders.mapped('on_hand')),
            'total_payments': sum(orders.mapped('total_worker_payment')),
        }

    # ------------------------------------------------------------------
    # 2. Top manufactured products
    # ------------------------------------------------------------------
    def _get_product_lines(self, date_from, date_to, top_n):
        orders = self.env['furniture.management'].search(
            self._datetime_domain('date', date_from, date_to))
        stats = defaultdict(lambda: {
            'orders': 0, 'qty': 0.0, 'done_qty': 0.0,
            'wip_qty': 0.0, 'payments': 0.0, 'uom': False})
        for order in orders.filtered('product_id'):
            row = stats[order.product_id]
            row['orders'] += 1
            row['qty'] += order.on_hand
            row['payments'] += order.total_worker_payment
            row['uom'] = row['uom'] or order.uom_id or order.product_id.uom_id
            if order.state == 'done':
                row['done_qty'] += order.on_hand
            elif order.state != 'draft':
                row['wip_qty'] += order.on_hand
        lines = sorted(
            ({'product': product, **row} for product, row in stats.items()),
            key=lambda r: (-r['qty'], -r['orders'], r['product'].display_name))
        if top_n:
            lines = lines[:top_n]
        return {'lines': lines}

    # ------------------------------------------------------------------
    # 3. Top moving raw materials
    # ------------------------------------------------------------------
    def _get_raw_lines(self, date_from, date_to, top_n):
        # Consumed: components of orders past Draft (stock is reduced when
        # assembly starts).
        components = self.env['manufacturing.components'].search(
            [('fm_state', 'not in', [False, 'draft']), ('product_id', '!=', False)]
            + self._datetime_domain('fm_date', date_from, date_to))
        # Received: validated timber stock entries (PO receipts + manual).
        received = self.env['wood.stock.components'].search(
            [('frms_id.state', '=', 'done'), ('product_id', '!=', False)]
            + self._date_domain('frms_id.purchase_date', date_from, date_to))

        stats = defaultdict(lambda: {
            'consumed': 0.0, 'orders': set(), 'received': 0.0})
        for comp in components:
            row = stats[comp.product_id]
            row['consumed'] += comp.quantity
            row['orders'].add(comp.fm_id.id)
        for line in received:
            stats[line.product_id]['received'] += line.quantity

        lines = []
        for product, row in stats.items():
            lines.append({
                'product': product,
                'uom': product.uom_id,
                'consumed': row['consumed'],
                'orders': len(row['orders']),
                'received': row['received'],
                'on_hand': product.qty_available,
                'moved': row['consumed'] + row['received'],
            })
        lines.sort(key=lambda r: (-r['consumed'], -r['moved'],
                                  r['product'].display_name))
        if top_n:
            lines = lines[:top_n]
        return {'lines': lines}
