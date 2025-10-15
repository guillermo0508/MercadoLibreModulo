# -*- coding: utf-8 -*-
from odoo import api, models, SUPERUSER_ID
import logging
_logger = logging.getLogger(__name__)

class AccountPartialReconcile(models.Model):
    _inherit = "account.partial.reconcile"

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        try:
            self._mvsa_try_update_payments(records)
        except Exception as e:
            _logger.exception("MX-AUTO: error post-create partial reconcile: %s", e)
        return records

    @api.model
    def _mvsa_try_update_payments(self, partials):
        """Lanza el 'Update Payments' en facturas MX PPD cuando queden totalmente saldadas."""
        if not partials:
            return

        moves = (partials.mapped('debit_move_id.move_id') | partials.mapped('credit_move_id.move_id')).sudo()
        invoices = moves.filtered(lambda m: m.is_invoice(include_receipts=False) and m.state == 'posted')

        for inv in invoices:
            try:
                policy = getattr(inv, 'l10n_mx_edi_payment_policy', False)
                if policy and str(policy).upper() != 'PPD':
                    _logger.info("MX-AUTO: %s omitida (payment_policy=%s)", inv.display_name, policy)
                    continue

                if (getattr(inv, 'amount_residual', 0.0) or 0.0) > 0.00001:
                    _logger.info("MX-AUTO: %s omitida (residual=%s)", inv.display_name, inv.amount_residual)
                    continue

                if hasattr(inv, 'payment_state') and inv.payment_state not in ('paid', 'in_payment'):
                    _logger.info("MX-AUTO: %s omitida (payment_state=%s)", inv.display_name, inv.payment_state)
                    continue

                need_field = getattr(inv, 'l10n_mx_edi_update_payments_needed', None)
                if need_field is not None and not need_field:
                    _logger.info("MX-AUTO: %s no requiere update (flag=False)", inv.display_name)
                    continue

                method_name = 'l10n_mx_edi_cfdi_invoice_try_update_payments'
                if hasattr(inv, method_name):
                    _logger.info("MX-AUTO: llamando Update Payments en %s", inv.display_name)
                    inv.with_company(inv.company_id).with_context(from_bank_reconciliation=True).sudo().                        l10n_mx_edi_cfdi_invoice_try_update_payments()
                else:
                    for alt in ('action_update_payments', 'action_update_payment_state'):
                        if hasattr(inv, alt):
                            _logger.info("MX-AUTO: usando fallback %s en %s", alt, inv.display_name)
                            getattr(inv.with_company(inv.company_id).with_context(from_bank_reconciliation=True).sudo(), alt)()
                            break
                    else:
                        _logger.warning("MX-AUTO: sin método de Update Payments en %s", inv.display_name)

                pays = inv.line_ids.mapped('payment_id')
                for pay in pays:
                    for meth in ('action_l10n_mx_edi_generate_cfdi', 'action_generate_cfdi', '_l10n_mx_edi_retry'):
                        if hasattr(pay, meth):
                            try:
                                _logger.info("MX-AUTO: timbrando pago %s via %s", pay.display_name, meth)
                                getattr(pay.with_company(inv.company_id).sudo(), meth)()
                                break
                            except Exception:
                                _logger.exception("MX-AUTO: fallo timbrado pago %s con %s", pay.display_name, meth)
            except Exception:
                _logger.exception("MX-AUTO: excepción procesando %s", inv.display_name)
