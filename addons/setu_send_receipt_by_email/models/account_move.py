from odoo import fields, models, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    def action_send_recovery_mail(self):
        """
              Author: jay.garach@setuconsulting.com
              Date: 17/04/2025
              Task: Migration from V16 to V18
              Purpose: sending email form journals.
        """
        self.ensure_one()
        if not self.statement_line_id:
            raise UserError(_("This move has no statement line."))
        form_view_id = self.env.ref('mail.email_compose_message_wizard_form').id
        template_id = self.env.ref('setu_send_receipt_by_email.mail_template_data_journal_entry')
        xml_file = self.env['ir.attachment']
        if self.attachment_ids:
            xml_file = self.attachment_ids.filtered(lambda x: x.name.endswith('.xml'))
        return {
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'view_id': form_view_id,
            'target': 'new',
            'context': {
                'default_res_ids': self.statement_line_id.ids,
                'default_model': 'account.bank.statement.line',
                'default_use_template': bool(template_id.id),
                'default_template_id': template_id.id,
                'website_sale_send_recovery_email': True,
                'active_ids': self.statement_line_id.ids,
                'xml_attachment_ids': xml_file.ids
            },
        }

    def _post(self, soft=True):
        """
        Override _post to check for receipt sending after move posting
        """
        res = super()._post(soft=soft)
        
        # Check if this is a payment move that needs receipt sending
        if self.payment_id and self.payment_id.partner_type == 'supplier':
            self._check_payment_receipt_sending()
            
        return res

    def _check_payment_receipt_sending(self):
        """
        Check if payment needs receipt sending after move posting
        """
        try:
            payment = self.payment_id
            if not payment:
                return
                
            # Check if payment already has a receipt
            if payment.vendor_payment_receipt:
                return
                
            # Look for CFDI attachments in the move
            cfdi_attachments = self.attachment_ids.filtered(
                lambda att: att.name.endswith(('.pdf', '.xml')) and 
                ('cfdi' in att.name.lower() or 'payment' in att.name.lower())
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
                    
                    # Send the receipt if payment is paid
                    if payment.state == 'paid':
                        payment.auto_send_vendor_mail()
                        
        except Exception as e:
            # Log the error but don't break the posting process
            _logger = self.env['ir.logging']
            _logger.create({
                'name': 'setu_send_receipt_by_email',
                'level': 'ERROR',
                'message': f'Error checking payment receipt sending for move {self.name}: {str(e)}',
                'func': '_check_payment_receipt_sending'
            })