from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    product_id_for_iva_16_percentage = fields.Many2one('product.product',
                                                       config_parameter='setu_accounts_report_extended.product_id_for_iva_16_percentage',
                                                       string="Product IVA 16%")
    product_id_for_iva_0_percentage = fields.Many2one('product.product',
                                                      config_parameter='setu_accounts_report_extended.product_id_for_iva_0_percentage',
                                                      string="Product IVA 0%")
    vat_configuration = fields.Char(string="Tax ID Configuration",
                                    config_parameter='setu_accounts_report_extended.vat_configuration')
    cancel_reason_conf_id = fields.Many2one('setu.invoice.cancel', config_parameter='setu_accounts_report_extended.cancel_reason_conf_id',
                                            string="Cancellation Reason Configuration")
    country_conf_id = fields.Many2one('res.country', config_parameter='setu_accounts_report_extended.country_conf_id',
                                      string='Country Configuration')
    l10n_mx_edi_payment_method_conf_id = fields.Many2one('l10n_mx_edi.payment.method', config_parameter='setu_accounts_report_extended.l10n_mx_edi_payment_method_conf_id',
                                                         string='Payment Way Configuration')
    iva_sixteen_percentage_tax_id = fields.Many2one('account.tax', config_parameter='setu_accounts_report_extended.iva_sixteen_percentage_tax_id',
                                                    string='IVA 16% VENTAS Configuration')
    iva_zero_percentage_tax_id = fields.Many2one('account.tax', config_parameter='setu_accounts_report_extended.iva_zero_percentage_tax_id',
                                                 string='IVA 0% VENTAS Configuration')
    journal_id_for_16_percent_id = fields.Many2one('account.journal',
                                                config_parameter='setu_accounts_report_extended.journal_id_for_16_percent_id',
                                                string="Journal for 16% Ventas")
    journal_id_for_0_percent_id = fields.Many2one('account.journal',
                                               config_parameter='setu_accounts_report_extended.journal_id_for_0_percent_id',
                                               string="Journal for 0% Ventas")


