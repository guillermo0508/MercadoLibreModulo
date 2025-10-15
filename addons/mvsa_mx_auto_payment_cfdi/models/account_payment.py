from odoo import models, api

class AccountPayment(models.Model):
    _inherit = "account.payment"

    @api.model_create_multi
    def create(self, vals_list):
        payments = super().create(vals_list)
        for pay in payments:
            # Validar condiciones: factura PPD y pago total aplicado
            invoices = pay.reconciled_invoice_ids.filtered(lambda m: m.state == "posted")
            for inv in invoices:
                if inv.invoice_payment_term_id and inv.invoice_payment_term_id.payment_policy == "ppd":
                    if inv.amount_residual == 0:
                        try:
                            if hasattr(pay, "action_l10n_mx_edi_generate_cfdi"):
                                pay.with_context(from_bank_reconciliation=True).action_l10n_mx_edi_generate_cfdi()
                            elif hasattr(pay, "action_generate_cfdi"):
                                pay.with_context(from_bank_reconciliation=True).action_generate_cfdi()
                        except Exception as e:
                            pay.message_post(body=f"[AUTO-CFDI] Error al timbrar complemento: {e}")
        return payments
