from odoo import api, fields, models


class WizardCancelReason(models.TransientModel):
    _name = 'wizard.cancel.reason'
    _description = 'Wizard to add cancel reason to stock picking'

    order_fill_error_picking_id = fields.Many2one('order.fill.error.picking', string='Cancellation Reason')

    def confirm_cancel(self):
        """
            Author: siddharth.vasani@setuconsulting.com
            Date: 18/03/25
            Task: Migration to v18 from v16
            Purpose: during the cancel transfer if Cancellation Reason field no filled in transfer then pop up this otherwise called action_cancel.
        """
        picking = self.env['stock.picking'].browse(self.env.context.get('active_id'))
        picking.order_fill_error_picking_id = self.order_fill_error_picking_id
        return picking.action_cancel()
