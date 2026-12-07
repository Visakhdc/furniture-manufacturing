from odoo import api, fields, models


class FurnitureManagement(models.Model):
    _name = "furniture.management"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Furniture Management"
    _order = 'id desc'

    name = fields.Char(
        string='Reference', required=True, copy=False, readonly=True,
        default=lambda self: self.env['ir.sequence'].next_by_code(
            'furniture.management') or 'New')

    product_id = fields.Many2one('product.template', string="Product Name",
                                  help='Products')
    uom_id = fields.Many2one('uom.uom', string="UoM")
    on_hand = fields.Float(string="Manufacturing Quantity")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('assembly', 'production & Assembly'),
        ('polishing', 'Polishing & Finishing'),
        ('upholstery', 'Upholstery & Cushioning'),
        ('quality_check', 'Quality Check'),
        ('done', 'Despatch')], string='Status', default='draft', tracking=True,
        group_expand=True)
    date = fields.Datetime(string="Start Date", default=fields.Datetime.now, readonly=True)
    color = fields.Integer('Color Index')
    company_id = fields.Many2one(
        'res.company', string='Company', required=True,
        default=lambda self: self.env.company)
    currency_id = fields.Many2one(
        related='company_id.currency_id', string='Currency')
    worker_payment_ids = fields.One2many(
        'furniture.worker.payment', 'fm_id', string="Worker Payments")
    total_worker_payment = fields.Monetary(
        string="Worker Payments Total", currency_field='currency_id',
        compute='_compute_total_worker_payment', store=True)
    sale_order_id = fields.Many2one(
        'sale.order', string="Sale Order", readonly=True, copy=False,
        index=True, ondelete='set null')
    sale_line_id = fields.Many2one(
        'sale.order.line', string="Sale Order Line", readonly=True,
        copy=False, ondelete='set null')
    partner_id = fields.Many2one(
        related='sale_order_id.partner_id', string="Customer", store=True)
    product_image = fields.Image(
        string="Image", related='product_id.image_128')
    components_line = fields.One2many(
        comodel_name='manufacturing.components',
        inverse_name='fm_id',
        string="Components")

    @api.depends('worker_payment_ids.amount')
    def _compute_total_worker_payment(self):
        for rec in self:
            rec.total_worker_payment = sum(rec.worker_payment_ids.mapped('amount'))

    def action_open_worker_payment(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Pay Workers',
            'res_model': 'furniture.worker.payment.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_fm_id': self.id,
                'default_stage': self.state,
            },
        }

    def action_assembly(self):
        self._reduce_component_stock()
        self.write({
            "state": "assembly",
        })

    def action_polishing(self):
        self.write({
            "state": "polishing",
        })

    def action_upholstery(self):
        self.write({
            "state": "upholstery",
        })

    def action_quality_check(self):
        self.write({
            "state": "quality_check",
        })

    def action_done(self):
        for rec in self:
            if rec.product_id and rec.on_hand:
                rec._update_product_stock()
        self.write({
            "state": "done",
        })

    def _reduce_component_stock(self):
        StockQuant = self.env['stock.quant']
        location = self.env.ref('stock.stock_location_stock')

        for rec in self:
            for line in rec.components_line:
                if not line.product_id or line.quantity <= 0:
                    continue

                variant = line.product_id.product_variant_id
                StockQuant._update_available_quantity(
                    variant, location, -line.quantity
                )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'furniture.management') or 'New'
        return super().create(vals_list)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    def _update_product_stock(self):
        self.ensure_one()
        product = self.product_id.product_variant_ids[:1]

        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)

        self.env['stock.quant']._update_available_quantity(
            product, warehouse.lot_stock_id, self.on_hand)
        product.invalidate_recordset()

class ManufacturingComponents(models.Model):
    _name = "manufacturing.components"
    _description = "Components"

    fm_id = fields.Many2one(
        comodel_name='furniture.management',
        required=True, ondelete='cascade', index=True, copy=False)
    product_id = fields.Many2one('product.template', string="Product",
                                 help='Products')
    availability_status = fields.Selection([
        ('available', 'Available'),
        ('not_available', 'Not Available'),
    ], string="Availability", default='available', required=True,
        compute='_compute_availability_status', store=True, readonly=True)
    quantity = fields.Float(string="Quantity")
    uom_id = fields.Many2one('uom.uom', string="UoM", readonly=True)
    fm_state = fields.Selection(
        related='fm_id.state', string="Order Status", store=True)
    fm_date = fields.Datetime(
        related='fm_id.date', string="Order Date", store=True)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    @api.depends('product_id', 'quantity', 'uom_id')
    def _compute_availability_status(self):
        for rec in self:
            if not rec.product_id:
                rec.availability_status = 'available'
                continue
            on_hand_qty = rec.product_id.qty_available
            needed = rec.quantity if rec.quantity > 0 else 0
            rec.availability_status = (
                'available' if on_hand_qty > 0 and on_hand_qty >= needed
                else 'not_available'
            )