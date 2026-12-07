from odoo import fields, models

PAYMENT_STAGES = [
    ('assembly', 'production & Assembly'),
    ('polishing', 'Polishing & Finishing'),
    ('upholstery', 'Upholstery & Cushioning'),
    ('quality_check', 'Quality Check'),
    ('done', 'Despatch'),
]


class FurnitureWorkerPayment(models.Model):
    _name = 'furniture.worker.payment'
    _description = 'Furniture Worker Payment'
    _order = 'payment_date desc, id desc'

    fm_id = fields.Many2one(
        'furniture.management', string="Manufacturing Order",
        required=True, ondelete='cascade', index=True)
    product_id = fields.Many2one(
        related='fm_id.product_id', string="Product", store=True)
    stage = fields.Selection(
        PAYMENT_STAGES, string="Stage", required=True)
    worker_name = fields.Char(string="Worker", required=True)
    amount = fields.Monetary(
        string="Amount", required=True, currency_field='currency_id')
    currency_id = fields.Many2one(
        related='fm_id.currency_id', string="Currency")
    payment_date = fields.Date(
        string="Payment Date", required=True,
        default=fields.Date.context_today)
    note = fields.Char(string="Note")

    _amount_positive = models.Constraint(
        'CHECK(amount > 0)', 'The payment amount must be greater than zero.')
