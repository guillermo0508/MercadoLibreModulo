# -*- coding: utf-8 -*-
from odoo import models, api


class BankRecWidget(models.Model):
    _inherit = 'bank.rec.widget'

    def _action_validate(self):
        """
        Override to check for receipt sending after bank reconciliation
        """
        res = super()._action_validate()
        
        # After reconciliation, check if we need to send receipts
        self._check_and_send_receipts_after_reconciliation()
        
        return res

    def _check_and_send_receipts_after_reconciliation(self):
        """
        Check if there are any payments that need receipt sending after reconciliation
        """
        self.ensure_one()
        
        # Get the statement line
        st_line = self.st_line_id
        if not st_line:
            return
            
        # Find related payments that might need receipt sending
        # Look for payments that were reconciled with this statement line
        reconciled_lines = st_line.move_id.line_ids.filtered(
            lambda l: l.full_reconcile_id and l.account_type in ('asset_receivable', 'liability_payable')
        )
        
        # Get the counterpart moves (invoices/payments)
        counterpart_moves = reconciled_lines.mapped('matched_debit_ids.debit_move_id.move_id') + \
                          reconciled_lines.mapped('matched_credit_ids.credit_move_id.move_id')
        
        # Filter for payments that have receipts attached
        payments_with_receipts = counterpart_moves.filtered(
            lambda m: m.payment_id and m.payment_id.vendor_payment_receipt and m.payment_id.receipt_status == 'not_sent'
        )
        
        # Also check for payments that might need CFDI attachments
        payments_needing_cfdi = counterpart_moves.filtered(
            lambda m: m.payment_id and not m.payment_id.vendor_payment_receipt and m.payment_id.partner_type == 'supplier'
        )
        
        # Attach CFDI files if available
        for payment_move in payments_needing_cfdi:
            payment = payment_move.payment_id
            if payment.state == 'paid':
                self._attach_cfdi_files_to_payment(payment)
        
        # Send receipts for these payments
        for payment_move in payments_with_receipts:
            payment = payment_move.payment_id
            if payment.state == 'paid':
                try:
                    payment.auto_send_vendor_mail()
                except Exception as e:
                    # Log the error but don't break the reconciliation process
                    _logger = self.env['ir.logging']
                    _logger.create({
                        'name': 'setu_send_receipt_by_email',
                        'level': 'ERROR',
                        'message': f'Error sending receipt for payment {payment.name}: {str(e)}',
                        'func': '_check_and_send_receipts_after_reconciliation'
                    })

    def _attach_cfdi_files_to_payment(self, payment):
        """
        Attach CFDI PDF and XML files to payment if they exist
        """
        try:
            # Check if the payment move has CFDI attachments
            cfdi_attachments = payment.move_id.attachment_ids.filtered(
                lambda att: att.name.endswith(('.pdf', '.xml')) and 'cfdi' in att.name.lower()
            )
            
            if cfdi_attachments:
                # Get the PDF attachment (prefer PDF over XML for receipt)
                pdf_attachment = cfdi_attachments.filtered(lambda att: att.name.endswith('.pdf'))
                xml_attachment = cfdi_attachments.filtered(lambda att: att.name.endswith('.xml'))
                
                # Use PDF if available, otherwise use XML
                receipt_attachment = pdf_attachment[0] if pdf_attachment else xml_attachment[0]
                
                if receipt_attachment:
                    payment.write({
                        'vendor_payment_receipt': receipt_attachment.datas,
                        'vendor_payment_receipt_name': receipt_attachment.name,
                        'receipt_status': 'not_sent'
                    })
                    
                    # Send the receipt
                    payment.auto_send_vendor_mail()
                    
        except Exception as e:
            # Log the error but don't break the reconciliation process
            _logger = self.env['ir.logging']
            _logger.create({
                'name': 'setu_send_receipt_by_email',
                'level': 'ERROR',
                'message': f'Error attaching CFDI files to payment {payment.name}: {str(e)}',
                'func': '_attach_cfdi_files_to_payment'
            })