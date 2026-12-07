from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    furniture_management_ids = fields.One2many(
        'furniture.management', 'sale_order_id',
        string="Manufacturing Orders")
    furniture_management_count = fields.Integer(
        string="Manufacturing Count",
        compute='_compute_furniture_management_count')

    @api.depends('furniture_management_ids')
    def _compute_furniture_management_count(self):
        for order in self:
            order.furniture_management_count = len(order.furniture_management_ids)

    def _action_confirm(self):
        res = super()._action_confirm()
        self._create_furniture_manufacturing()
        return res

    def _create_furniture_manufacturing(self):
        """Create one manufacturing record per sellable product line of the
        confirmed order. Lines that already have a record are skipped, so
        re-confirming an order (cancel -> draft -> confirm) never duplicates."""
        vals_list = []
        for order in self:
            existing_lines = order.furniture_management_ids.sale_line_id
            for line in order.order_line:
                if (line.display_type or not line.product_id
                        or line.is_downpayment
                        or line.product_id.type == 'service'
                        or not line.product_id.sale_ok
                        or line in existing_lines):
                    continue
                vals_list.append({
                    'product_id': line.product_id.product_tmpl_id.id,
                    'uom_id': line.product_uom_id.id,
                    'on_hand': line.product_uom_qty,
                    'sale_order_id': order.id,
                    'sale_line_id': line.id,
                })
        if vals_list:
            self.env['furniture.management'].create(vals_list)

    def action_view_furniture_management(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'furniture_manufacturing.action_furniture_management')
        records = self.furniture_management_ids
        if len(records) == 1:
            action.update({
                'view_mode': 'form',
                'views': [(False, 'form')],
                'res_id': records.id,
            })
        else:
            action['domain'] = [('id', 'in', records.ids)]
        action['context'] = {'create': False}
        return action


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    product_image = fields.Image(
        string="Image", related='product_id.image_128')
