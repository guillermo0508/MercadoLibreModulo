
# Copyright 2017, Jarsa Sistemas, S.A. de C.V.
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import base64
from codecs import BOM_UTF8

from odoo import _, models
from odoo.tools import float_is_zero

from lxml import etree

BOM_UTF8U = BOM_UTF8.decode('UTF-8')


class AccountMove(models.Model):
    _inherit = 'account.move'

    def generate_xml_attachment(self, xml_str):
        """Generate the XML attachment for the invoice.
        The XML is decoded from base64, then encoded back to base64 to be
        stored in the attachment.
        The name of the attachment is created based on the invoice data.
        """
        self.ensure_one()
        fname = ("%s-%s-MX-Bill-%s.xml" % (
            self.journal_id.code, self.ref,
            self.company_id.partner_id.vat or '')).replace('/', '')
        attachment = self.env['ir.attachment'].create({
            'name': fname,
            'datas': base64.b64encode(xml_str),
            'description': _('XML signed from Invoice %s.') % self.name,
            'res_model': self._name,
            'res_id': self.id,
        })
        self.message_post(attachment_ids=attachment.ids)
        self.env['account.edi.document'].create({
            'edi_format_id': self.env.ref('l10n_mx_edi.edi_cfdi_3_3').id,
            'move_id': self.id,
            'state': 'sent',
            'attachment_id': attachment.id,
        })
        return attachment

    def create_adjustment_line(self, xml_amount):
        """If the invoice has difference with the total in the CFDI is
        generated a new line with that adjustment if is found the account to
        assign in this lines. The account is assigned in a system parameter
        called 'l10n_mx_edi_adjustment_line_account'"""
        account_id = self.env['ir.config_parameter'].sudo().get_param(
            'l10n_mx_edi_adjustment_line_account', '')
        if not account_id or float_is_zero(
                self.amount_total - xml_amount,
                precision_digits=self.currency_id.decimal_places):
            return False
        self.env['account.move.line'].create({
            'account_id': account_id,
            'name': _('Adjustment line'),
            'quantity': 1,
            'price_unit': xml_amount - self.amount_total,
            'move_id': self.id,
        })
        return True
