# MVSA - MX Auto Payment CFDI (Odoo 18)
Timbrado automático del **CFDI de pago** cuando:
- Se **postea** un pago (`account.payment.action_post`), o
- Se **concilia** desde el **Bank Reconciliation** (hook en `account.partial.reconcile.create`).

**Reglas:**
- Solo timbra si las facturas relacionadas son **PPD**.
- Solo timbra si después del posteo/conciliación la factura queda **totalmente saldada** (residual≈0 o `payment_state=paid`).
- Evita duplicados si el pago ya tiene `l10n_mx_edi_cfdi_uuid`.
- Seguro para multi-compañía usando `with_company(pay.company_id)`.

## Instalación
1. Copia la carpeta `mvsa_mx_auto_payment_cfdi/` a tus addons.
2. Actualiza apps y **instala** el módulo.
3. Probar: factura PPD -> pago y conciliación -> EDI Documents del pago en `Validated`.
