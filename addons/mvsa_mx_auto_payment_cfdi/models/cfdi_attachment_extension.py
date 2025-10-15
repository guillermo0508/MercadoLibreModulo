# -*- coding: utf-8 -*-
"""
Extensión para adjuntar automáticamente archivos CFDI (PDF/XML) a los pagos
cuando se timbra el complemento de pago desde la conciliación bancaria.
"""

from odoo import models, api, _
import logging

_logger = logging.getLogger(__name__)

class AccountPaymentCFDIAttachment(models.Model):
    _inherit = 'account.payment'

    def _attach_cfdi_files_after_timbrado(self):
        """
        Adjunta archivos PDF y XML del CFDI al pago después del timbrado
        """
        self.message_post(body=_("[CFDI Attachment] Iniciando adjuntado de archivos CFDI"))
        try:
            # Buscar adjuntos CFDI en el movimiento del pago
            all_attachments = self.move_id.attachment_ids
            self.message_post(body=_("[CFDI Attachment] Total adjuntos en move_id: %d") % len(all_attachments))
            cfdi_attachments = all_attachments.filtered(
                lambda att: att.name.endswith(('.pdf', '.xml')) and
                ('cfdi' in att.name.lower() or 'payment' in att.name.lower() or 'pago' in att.name.lower())
            )
            self.message_post(body=_("[CFDI Attachment] Adjuntos CFDI encontrados: %s") % [att.name for att in cfdi_attachments])

            if not cfdi_attachments:
                self.message_post(body=_("[CFDI Attachment] No se encontraron archivos CFDI para adjuntar"))
                return False
            
            attached_count = 0
            for attachment in cfdi_attachments:
                # Verificar si ya existe un adjunto con el mismo nombre en el pago
                existing = self.env['ir.attachment'].search([
                    ('res_model', '=', 'account.payment'),
                    ('res_id', '=', self.id),
                    ('name', '=', attachment.name)
                ])
                if existing:
                    continue
                
                # Crear nuevo adjunto para el pago
                self.env['ir.attachment'].create({
                    'name': attachment.name,
                    'datas': attachment.datas,
                    'mimetype': attachment.mimetype,
                    'res_model': 'account.payment',
                    'res_id': self.id,
                    'type': 'binary',
                })
                attached_count += 1
                self.message_post(body=_("[CFDI Attachment] Archivo adjuntado: %s") % attachment.name)
            
            if attached_count > 0:
                self.message_post(body=_("[CFDI Attachment] %d archivos CFDI adjuntados al pago") % attached_count)
                # Envío automático de recibo por email si el pago está pagado y tiene CFDI
                if self.state == 'paid':
                    # Llama al método de envío automático si existe
                    if hasattr(self, 'auto_send_vendor_mail'):
                        self.auto_send_vendor_mail()
                return True
            else:
                self.message_post(body=_("[CFDI Attachment] Todos los archivos CFDI ya estaban adjuntados"))
                return True
                
        except Exception as e:
            self.message_post(body=_("[CFDI Attachment] Error adjuntando archivos CFDI: %s") % str(e))
            _logger.exception("Error adjuntando archivos CFDI al pago %s: %s", self.name, e)
            return False

    def action_l10n_mx_edi_generate_cfdi(self):
        """
        Sobrescribe el método original para adjuntar archivos después del timbrado
        """
        # Llamar al método original
        result = super().action_l10n_mx_edi_generate_cfdi()
        
        # Adjuntar archivos CFDI después del timbrado
        try:
            self._attach_cfdi_files_after_timbrado()
        except Exception as e:
            self.message_post(body=_("[CFDI Attachment] Error en adjuntado automático: %s") % str(e))
            _logger.exception("Error en adjuntado automático: %s", e)
        
        return result

    def action_generate_cfdi(self):
        """
        Sobrescribe el método alternativo para adjuntar archivos después del timbrado
        """
        # Llamar al método original si existe
        if hasattr(super(), 'action_generate_cfdi'):
            result = super().action_generate_cfdi()
        else:
            result = None
        
        # Adjuntar archivos CFDI después del timbrado
        try:
            self._attach_cfdi_files_after_timbrado()
        except Exception as e:
            self.message_post(body=_("[CFDI Attachment] Error en adjuntado automático: %s") % str(e))
            _logger.exception("Error en adjuntado automático: %s", e)
        
        return result

    def _l10n_mx_edi_retry(self):
        """
        Sobrescribe el método de reintento para adjuntar archivos después del timbrado
        """
        # Llamar al método original si existe
        if hasattr(super(), '_l10n_mx_edi_retry'):
            result = super()._l10n_mx_edi_retry()
        else:
            result = None
        
        # Adjuntar archivos CFDI después del timbrado
        try:
            self._attach_cfdi_files_after_timbrado()
        except Exception as e:
            self.message_post(body=_("[CFDI Attachment] Error en adjuntado automático: %s") % str(e))
            _logger.exception("Error en adjuntado automático: %s", e)
        
        return result


class AccountPartialReconcileCFDIAttachment(models.Model):
    _inherit = 'account.partial.reconcile'

    @api.model_create_multi
    def create(self, vals_list):
        """
        Hook adicional para adjuntar archivos CFDI después de la conciliación
        """
        records = super().create(vals_list)
        
        # Procesar cada registro de conciliación
        for record in records.sudo():
            try:
                self._process_cfdi_attachments_after_reconciliation(record)
            except Exception as e:
                _logger.exception("Error procesando adjuntos CFDI después de conciliación: %s", e)
        
        return records

    def _process_cfdi_attachments_after_reconciliation(self, reconcile_record):
        """
        Procesa la adjunción de archivos CFDI después de una conciliación
        """
        try:
            # 1. Identificar las líneas contables conciliadas
            payment_lines = reconcile_record.debit_move_id | reconcile_record.credit_move_id
        
        # 2. Buscar directamente el campo de relación con el pago
        # En la mayoría de las versiones de Odoo 16+, las líneas de pagos
        # tienen una relación directa 'payment_id'.
            payments = payment_lines.mapped('payment_id').filtered(
            lambda p: p.state == 'posted' and p.l10n_mx_edi_cfdi_uuid
        )
        
            if not payments:
            # Si la línea no tiene 'payment_id' (e.g. es la línea de factura)
            # podemos buscar si el movimiento completo está marcado como pago.
            # Sin embargo, 'payment_id' es el método más directo.
                moves = payment_lines.mapped('move_id')
                payments = self.env['account.payment'].search([
                ('move_id', 'in', moves.ids),
                ('state', '=', 'posted'),
                ('l10n_mx_edi_cfdi_uuid', '!=', False)
            ])
            
            for payment in payments:
                # Verificar si el pago tiene CFDI timbrado
                if hasattr(payment, 'l10n_mx_edi_cfdi_uuid') and payment.l10n_mx_edi_cfdi_uuid:
                    # Intentar adjuntar archivos CFDI
                    payment._attach_cfdi_files_after_timbrado()
                    
        except Exception as e:
            _logger.exception("Error procesando adjuntos CFDI para conciliación: %s", e)