from odoo import api, fields, models
from odoo.exceptions import UserError


class FurnitureReportWizard(models.TransientModel):
    _name = 'furniture.report.wizard'
    _description = 'Furniture Manufacturing Reports'

    report_type = fields.Selection([
        ('state', 'Manufacturing Status Report'),
        ('product', 'Top Manufactured Products'),
        ('raw', 'Top Moving Raw Materials'),
    ], string="Report", required=True, default='state')
    date_from = fields.Date(string="From")
    date_to = fields.Date(string="To")
    top_n = fields.Integer(string="Show Top", default=10)

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_from > rec.date_to:
                raise UserError("'From' date must be before 'To' date.")

    def action_print(self):
        self.ensure_one()
        data = {
            'report_type': self.report_type,
            'date_from': fields.Date.to_string(self.date_from) if self.date_from else False,
            'date_to': fields.Date.to_string(self.date_to) if self.date_to else False,
            'top_n': max(self.top_n, 0),
        }
        return self.env.ref(
            'furniture_manufacturing.action_report_furniture_analysis'
        ).report_action(self, data=data)
