from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.worker_payment import PAYMENT_STAGES


class FurnitureWorkerPaymentWizard(models.TransientModel):
    _name = 'furniture.worker.payment.wizard'
    _description = 'Pay Workers'

    fm_id = fields.Many2one(
        'furniture.management', string="Manufacturing Order",
        required=True, readonly=True)
    stage = fields.Selection(PAYMENT_STAGES, string="Stage", required=True)
    payment_date = fields.Date(
        string="Payment Date", required=True,
        default=fields.Date.context_today)
    currency_id = fields.Many2one(related='fm_id.currency_id')
    line_ids = fields.One2many(
        'furniture.worker.payment.wizard.line', 'wizard_id', string="Workers")

    def action_confirm(self):
        self.ensure_one()
        lines = self.line_ids.filtered(lambda l: l.worker_name and l.amount)
        if not lines:
            raise UserError("Add at least one worker with an amount.")
        if any(l.amount <= 0 for l in lines):
            raise UserError("Payment amounts must be greater than zero.")
        payments = self.env['furniture.worker.payment'].create([{
            'fm_id': self.fm_id.id,
            'stage': self.stage,
            'worker_name': line.worker_name,
            'amount': line.amount,
            'payment_date': self.payment_date,
            'note': line.note,
        } for line in lines])
        stage_label = dict(PAYMENT_STAGES)[self.stage]
        body = "Worker payment (%s): %s" % (stage_label, ", ".join(
            "%s %s" % (p.worker_name, self.currency_id.format(p.amount))
            for p in payments))
        self.fm_id.message_post(body=body)
        return {'type': 'ir.actions.act_window_close'}


class FurnitureWorkerPaymentWizardLine(models.TransientModel):
    _name = 'furniture.worker.payment.wizard.line'
    _description = 'Pay Workers Line'

    wizard_id = fields.Many2one(
        'furniture.worker.payment.wizard', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='wizard_id.currency_id')
    worker_name = fields.Char(string="Worker", required=True)
    amount = fields.Monetary(string="Amount", currency_field='currency_id')
    note = fields.Char(string="Note")
