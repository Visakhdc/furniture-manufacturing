from odoo import api, fields, models
from odoo.exceptions import ValidationError


class RawMaterialStock(models.Model):
    _name = 'furniture.raw.material.stock'
    _description = 'Raw Material (Timber) Stock'
    _rec_name = 'name'

    # ---------------------------------------------------------------
    # Identification
    # ---------------------------------------------------------------
    name = fields.Char(
        string='Reference', required=True, copy=False,
        default=lambda self: self.env['ir.sequence'].next_by_code(
            'furniture.raw.material.stock') or 'New')

    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.company)

    # ---------------------------------------------------------------
    # Sourcing
    # ---------------------------------------------------------------
    vendor_id = fields.Many2one('res.partner', string='Supplier')
    purchase_date = fields.Date(
        string='Purchase / Receipt Date', default=fields.Date.context_today)
    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Order',readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Stock Updated')], string='Status', default='draft',
        required=True, readonly=True, copy=False)
    source = fields.Selection([
        ('purchase', 'Purchase Order'),
        ('manual', 'Manual Entry')], string='Source',
        compute='_compute_source', store=True)

    notes = fields.Text(string='Notes')
    wood_stock_line = fields.One2many(
        comodel_name='wood.stock.components',
        inverse_name='frms_id',
        string="Wood Stock")

    @api.depends('purchase_order_id')
    def _compute_source(self):
        for rec in self:
            rec.source = 'purchase' if rec.purchase_order_id else 'manual'

    # ---------------------------------------------------------------
    # Actions
    # ---------------------------------------------------------------
    def action_validate(self):
        """Add the entry's quantities to inventory without a purchase
        order. Entries created from PO receipts are already 'done', since
        the receipt itself moved the stock."""
        StockQuant = self.env['stock.quant']
        for rec in self:
            if rec.state != 'draft':
                continue
            lines = rec.wood_stock_line.filtered(
                lambda l: l.product_id and l.quantity > 0)
            if not lines:
                raise ValidationError(
                    "Add at least one product with a quantity before "
                    "updating stock.")
            if any(l.product_id.type != 'consu' or not l.product_id.is_storable
                   for l in lines):
                raise ValidationError(
                    "Only goods products with 'Track Inventory' enabled can "
                    "be added to stock.")
            warehouse = self.env['stock.warehouse'].search(
                [('company_id', '=', rec.company_id.id)], limit=1)
            if not warehouse:
                raise ValidationError("No warehouse found for this company.")
            for line in lines:
                StockQuant._update_available_quantity(
                    line.product_id.product_variant_id,
                    warehouse.lot_stock_id, line.quantity)
            rec.state = 'done'

    def unlink(self):
        if any(rec.state == 'done' and rec.source == 'manual' for rec in self):
            raise ValidationError(
                "You cannot delete a manual entry whose stock has already "
                "been updated.")
        return super().unlink()

    # ---------------------------------------------------------------
    # Onchange
    # ---------------------------------------------------------------
    @api.onchange('purchase_order_id')
    def _onchange_product_id(self):
        if self.purchase_order_id:
            self.vendor_id = self.purchase_order_id.partner_id


class WoodStockComponents(models.Model):
    _name = "wood.stock.components"
    _description = "Wood Stock"

    frms_id = fields.Many2one(
        comodel_name='furniture.raw.material.stock',
        required=True, ondelete='cascade', index=True, copy=False)
    product_id = fields.Many2one('product.template', string="Product",
                                 help='Products')
    rate = fields.Float(string="Rate")
    sub_total = fields.Float(string="Total",compute='_compute_sub_total', store=True)
    quantity = fields.Float(string="CFT")
    worker_time = fields.Float(
        string="Workers Time (Hours)",
        help="Total time spent by workers on this component, in hours.")
    worker_rate = fields.Float(string="Worker's Rate")

    @api.depends('rate', 'quantity')
    def _compute_sub_total(self):
        for rec in self:
            rec.sub_total = rec.quantity * rec.rate
