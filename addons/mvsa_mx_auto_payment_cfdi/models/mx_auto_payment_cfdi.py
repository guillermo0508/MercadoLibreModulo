# -*- coding: utf-8 -*-
from odoo import api, models, _
from odoo.tools import float_is_zero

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

def _gen_cfdi_on_payment(pay):
    """Intenta timbrar el CFDI de pago en el registro de pago dado."""
    # evita duplicados
    if getattr(pay, 'l10n_mx_edi_cfdi_uuid', False):
        pay.message_post(body=_("[%s] Ya tenía CFDI de pago") % _LOG_NAME)
        return False

    # distintos nombres según forks
    for meth in ('action_l10n_mx_edi_generate_cfdi', 'action_generate_cfdi', '_l10n_mx_edi_retry'):
        if hasattr(pay, meth):
            getattr(pay, meth)()
            pay.message_post(body=_("[%s] CFDI generado por conciliación/posteo") % _LOG_NAME)
            return True

    pay.message_post(body=_("[%s] No encontré método para generar CFDI en el pago") % _LOG_NAME)
    return False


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

        return recs
