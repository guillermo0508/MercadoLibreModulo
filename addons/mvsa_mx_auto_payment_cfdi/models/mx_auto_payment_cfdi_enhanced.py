# -*- coding: utf-8 -*-
from odoo import api, models, _
from odoo.tools import float_is_zero
import base64
import logging

_logger = logging.getLogger(__name__)
_LOG_NAME = "MX Auto Payment CFDI"

def _is_ppd(inv):
    # Campo de la localización MX. En algunos forks puede llamarse payment_policy.
    val = getattr(inv, 'l10n_mx_edi_payment_policy', False) or getattr(inv, 'payment_policy', False)
    return (val or '').upper() == 'PPD'

def _fully_paid(inv):
    # Consideramos "pagada" si residual ~ 0 o payment_state = 'paid'
    if getattr(inv, 'payment_state', None) == 'paid':
        return True
    prec = inv.currency_id.rounding
    return float_is_zero(inv.amount_residual, precision_rounding=prec)

def _attach_cfdi_files_to_payment(pay):
    """Adjunta archivos PDF y XML del CFDI al pago si están disponibles"""
    try:
        # Buscar adjuntos CFDI en el movimiento del pago
        cfdi_attachments = pay.move_id.attachment_ids.filtered(
            lambda att: att.name.endswith(('.pdf', '.xml')) and 
            ('cfdi' in att.name.lower() or 'payment' in att.name.lower() or 'pago' in att.name.lower())
        )
        
        if not cfdi_attachments:
            pay.message_post(body=_("[%s] No se encontraron archivos CFDI para adjuntar") % _LOG_NAME)
            return False
        
        # Buscar archivos PDF y XML específicamente
        pdf_attachment = cfdi_attachments.filtered(lambda att: att.name.endswith('.pdf'))
        xml_attachment = cfdi_attachments.filtered(lambda att: att.name.endswith('.xml'))
        
        # Priorizar PDF para el recibo
        receipt_attachment = pdf_attachment[0] if pdf_attachment else xml_attachment[0]
        
        if receipt_attachment:
            # Verificar si el pago ya tiene un recibo adjunto
            if hasattr(pay, 'vendor_payment_receipt') and pay.vendor_payment_receipt:
                pay.message_post(body=_("[%s] El pago ya tiene un recibo adjunto") % _LOG_NAME)
                return True
            
            # Adjuntar el archivo CFDI como recibo
            pay.write({
                'vendor_payment_receipt': receipt_attachment.datas,
                'vendor_payment_receipt_name': receipt_attachment.name,
                'receipt_status': 'not_sent'
            })
            
            pay.message_post(body=_("[%s] Archivo CFDI adjuntado: %s") % (_LOG_NAME, receipt_attachment.name))
            
            # Si hay un módulo de envío de recibos, intentar enviarlo automáticamente
            if hasattr(pay, 'auto_send_vendor_mail'):
                try:
                    pay.auto_send_vendor_mail()
                    pay.message_post(body=_("[%s] Recibo enviado automáticamente por email") % _LOG_NAME)
                except Exception as e:
                    pay.message_post(body=_("[%s] Error enviando recibo automáticamente: %s") % (_LOG_NAME, str(e)))
            
            return True
        else:
            pay.message_post(body=_("[%s] No se encontró archivo PDF o XML válido para adjuntar") % _LOG_NAME)
            return False
            
    except Exception as e:
        pay.message_post(body=_("[%s] Error adjuntando archivos CFDI: %s") % (_LOG_NAME, str(e)))
        _logger.exception("Error adjuntando archivos CFDI al pago %s: %s", pay.name, e)
        return False

def _gen_cfdi_on_payment(pay):
    """Intenta timbrar el CFDI de pago en el registro de pago dado y adjunta los archivos."""
    # evita duplicados
    if getattr(pay, 'l10n_mx_edi_cfdi_uuid', False):
        pay.message_post(body=_("[%s] Ya tenía CFDI de pago") % _LOG_NAME)
        # Aún así, intentar adjuntar archivos si no están adjuntados
        _attach_cfdi_files_to_payment(pay)
        return False

    # distintos nombres según forks
    cfdi_generated = False
    for meth in ('action_l10n_mx_edi_generate_cfdi', 'action_generate_cfdi', '_l10n_mx_edi_retry'):
        if hasattr(pay, meth):
            try:
                getattr(pay, meth)()
                pay.message_post(body=_("[%s] CFDI generado por conciliación/posteo") % _LOG_NAME)
                cfdi_generated = True
                break
            except Exception as e:
                pay.message_post(body=_("[%s] Error generando CFDI con método %s: %s") % (_LOG_NAME, meth, str(e)))
                _logger.exception("Error generando CFDI con método %s: %s", meth, e)
                continue

    if not cfdi_generated:
        pay.message_post(body=_("[%s] No encontré método para generar CFDI en el pago") % _LOG_NAME)
        return False
    
    # Esperar un momento para que se generen los archivos
    import time
    time.sleep(1)
    
    # Refrescar el registro para obtener los nuevos adjuntos
    pay.refresh()
    
    # Adjuntar archivos CFDI al pago
    _attach_cfdi_files_to_payment(pay)
    
    return True


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    def action_post(self):
        res = super().action_post()
        # Cuando postes un pago manualmente, intenta timbrar si ya liquida PPD
        for pay in self.sudo():
            if pay.state != 'posted' or pay.move_id.company_id != pay.company_id:
                continue

            mls = pay.move_id.line_ids
            inv_moves = (mls.mapped('matched_debit_ids.debit_move_id.move_id')
                         | mls.mapped('matched_credit_ids.credit_move_id.move_id'))
            invoices = inv_moves.filtered(lambda m: m.move_type in ('out_invoice', 'out_refund') and m.state == 'posted')

            invoices = invoices.filtered(lambda i: _is_ppd(i) and _fully_paid(i))
            if not invoices:
                continue

            try:
                _gen_cfdi_on_payment(pay.with_company(pay.company_id))
            except Exception as e:
                pay.message_post(body=_("[%s] Error al timbrar en action_post: %s") % (_LOG_NAME, e))
                _logger.exception("Error al timbrar en action_post: %s", e)
        return res


class AccountPartialReconcile(models.Model):
    _inherit = 'account.partial.reconcile'

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)

        # Este bloque corre cuando validas desde el dashboard de conciliación.
        for pr in recs.sudo():
            inv_moves = (pr.debit_move_id.move_id | pr.credit_move_id.move_id)
            invoices = inv_moves.filtered(lambda m: m.move_type in ('out_invoice', 'out_refund') and m.state == 'posted')

            if not invoices:
                continue

            ppd_paid_invoices = invoices.filtered(lambda i: _is_ppd(i) and _fully_paid(i))
            if not ppd_paid_invoices:
                continue

            payments = (ppd_paid_invoices.mapped('line_ids.payment_id') |
                        inv_moves.mapped('line_ids.payment_id'))
            payments = payments.filtered(lambda p: p.state == 'posted')

            for pay in payments:
                try:
                    _gen_cfdi_on_payment(pay.with_company(pay.company_id))
                except Exception as e:
                    pay.message_post(body=_("[%s] Error al timbrar por conciliación: %s") % (_LOG_NAME, e))
                    _logger.exception("Error al timbrar por conciliación: %s", e)

        return recs