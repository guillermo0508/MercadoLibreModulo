from odoo import fields, models, api


class OutRefundCancellation(models.TransientModel):
    _name = 'out.refund.cancellation'
    _description = 'Out Refund Cancellation'

    reason_id = fields.Many2one(comodel_name='setu.invoice.cancel', string='Cancellation Motive')

    def cancel_reason(self):
        current_move_id = self.env['account.move'].browse(self._context.get('active_id'))
        current_move_id.invoice_cancel_reason_id = self.reason_id.id
        return current_move_id.button_cancel_posted_moves()
