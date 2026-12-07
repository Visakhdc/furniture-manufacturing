from odoo import fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _action_done(self):
        res = super()._action_done()
        self._create_raw_material_stock()
        return res

    def _create_raw_material_stock(self):
        """Create a timber stock entry for each validated vendor receipt,
        using only the quantities actually received in that receipt (so
        partial receipts / backorders don't duplicate the whole PO)."""
        RawStock = self.env['furniture.raw.material.stock']
        for picking in self:
            if not picking.purchase_id or picking.picking_type_code != 'incoming':
                continue
            line_vals = []
            for move in picking.move_ids:
                if move.state != 'done' or not move.quantity:
                    continue
                po_line = move.purchase_line_id
                line_vals.append((0, 0, {
                    'product_id': move.product_id.product_tmpl_id.id,
                    'quantity': move.quantity,
                    'rate': po_line.price_unit if po_line else 0.0,
                }))
            if not line_vals:
                continue
            RawStock.create({
                'vendor_id': picking.purchase_id.partner_id.id,
                'purchase_date': fields.Date.context_today(picking),
                'purchase_order_id': picking.purchase_id.id,
                'state': 'done',
                'wood_stock_line': line_vals,
            })
