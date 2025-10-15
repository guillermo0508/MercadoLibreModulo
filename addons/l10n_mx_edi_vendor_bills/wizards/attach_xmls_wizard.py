# Copyright 2017, Jarsa Sistemas, S.A. de C.V.
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import base64
import logging
from datetime import datetime

from lxml import objectify

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero, float_round, format_date

_logger = logging.getLogger(__name__)


class AttachXmlsWizard(models.TransientModel):
    _name = 'attach.xmls.wizard'
    _description = "Attach xmls"

    @api.model
    def _get_journal_domain(self):
        return [('type', '=', 'purchase'),
                ('company_id', '=', self.env.company.id)]

    dragndrop = fields.Char()
    account_id = fields.Many2one(
        'account.account',
        help='Optional field to define the account that will be used in all '
        'the lines of the invoice.\nIf the field is not set, the wizard will '
        'take the account by default.',
        domain=[('deprecated', '=', False),
                ('account_type', 'not in', ('asset_receivable', 'liability_payable'))])
    journal_id = fields.Many2one(
        'account.journal', required=True,
        domain=_get_journal_domain,
        help='This journal will be used in the invoices generated with this '
        'wizard.')
    partner_id = fields.Many2one(
        'res.partner', help='If the partner is not found in the instance, '
        'force to use this record.')
    account_analytic_id = fields.Many2one(
        'account.analytic.account', string='Analytic Account')

    @staticmethod
    def collect_taxes(taxes_xml):
        """ Get tax data of the Impuesto node of the xml and return
        dictionary with taxes datas
        :param taxes_xml: Impuesto node of xml
        :type taxes_xml: etree
        :return: A list with the taxes data
        :rtype: list
        """
        taxes = []
        tax_codes = {'001': 'ISR', '002': 'IVA', '003': 'IEPS'}
        for rec in taxes_xml:
            tax_xml = rec.get('Impuesto', '')
            tax_xml = tax_codes.get(tax_xml, tax_xml)
            amount_xml = float(rec.get('Importe', '0.0'))
            rate_xml = float_round(
                float(rec.get('TasaOCuota', '0.0')) * 100, 4)
            if 'Retenciones' in rec.getparent().tag:
                amount_xml = amount_xml * -1
                rate_xml = rate_xml * -1

            taxes.append({'rate': rate_xml, 'tax': tax_xml,
                          'amount': amount_xml})
        return taxes

    def get_impuestos(self, xml):
        """Get the taxes from the XML.
        - wrong_taxes: taxes that are not found in the system.
        - taxes_ids: taxes that are found in the system.
        - withno_account: taxes that are found in the system but have no
                          account configured.
        """
        if not hasattr(xml, 'Impuestos'):
            return {}
        taxes_list = {'wrong_taxes': [], 'taxes_ids': {}, 'withno_account': []}
        taxes = []
        for index, rec in enumerate(xml.Conceptos.Concepto):
            if not hasattr(rec, 'Impuestos'):
                continue
            taxes_list['taxes_ids'][index] = []
            taxes_xml = rec.Impuestos
            if hasattr(taxes_xml, 'Traslados'):
                taxes = self.collect_taxes(taxes_xml.Traslados.Traslado)
            if hasattr(taxes_xml, 'Retenciones'):
                taxes += self.collect_taxes(taxes_xml.Retenciones.Retencion)

            for tax in taxes:
                tax_group_id = self.env['account.tax.group'].search(
                    [('name', 'ilike', tax['tax'])])
                domain = [('tax_group_id', 'in', tax_group_id.ids),
                          ('type_tax_use', '=', 'purchase')]
                if -10.67 <= tax['rate'] <= -10.66:
                    domain.append(('amount', '<=', -10.66))
                    domain.append(('amount', '>=', -10.67))
                else:
                    domain.append(('amount', '=', tax['rate']))

                name = '%s(%s%%)' % (tax['tax'], tax['rate'])
                tax_get = self.env['account.tax'].search(domain, limit=1)

                if not tax_group_id or not tax_get:
                    taxes_list['wrong_taxes'].append(name)
                    continue
                tax_line = (
                    tax_get.invoice_repartition_line_ids).filtered(
                        lambda x: x.repartition_type == 'tax')
                if not tax_line or not tax_line.account_id:
                    taxes_list['withno_account'].append(
                        name if name else tax['tax'])
                else:
                    tax['id'] = tax_get.id
                    tax['account'] = tax_line.account_id.id
                    tax['name'] = name if name else tax['tax']
                    taxes_list['taxes_ids'][index].append(tax)
        return taxes_list

    def get_local_taxes(self, xml):
        if not hasattr(xml, 'Complemento'):
            return {}
        local_taxes = xml.Complemento.xpath(
            'implocal:ImpuestosLocales',
            namespaces={'implocal': 'http://www.sat.gob.mx/implocal'})
        taxes_list = {
            'wrong_taxes': [], 'withno_account': [], 'taxes': []}
        if not local_taxes:
            return taxes_list
        local_taxes = local_taxes[0]
        tax_obj = self.env['account.tax']
        if hasattr(local_taxes, 'RetencionesLocales'):
            for local_ret in local_taxes.RetencionesLocales:
                name = local_ret.get('ImpLocRetenido')
                tasa = float(local_ret.get('TasadeRetencion')) * -1
                tax = tax_obj.search([
                    ('type_tax_use', '=', 'purchase'),
                    '|',
                    ('name', '=', name),
                    ('amount', '=', tasa)], limit=1)
                if not tax and name not in self.get_taxes_to_omit():
                    taxes_list['wrong_taxes'].append(name)
                    continue
                tax_line = (
                    tax.invoice_repartition_line_ids).filtered(
                        lambda x: x.repartition_type == 'tax')
                if tax and not tax_line.account_id:
                    taxes_list['withno_account'].append(name)
                    continue
                taxes_list['taxes'].append((0, 0, {
                    'tax_id': tax.id,
                    'account_id': tax_line.account_id.id,
                    'name': name,
                    'amount': float(local_ret.get('Importe')) * -1,
                    'for_expenses': not bool(tax),
                }))
        if hasattr(local_taxes, 'TrasladosLocales'):
            for local_tras in local_taxes.TrasladosLocales:
                name = local_tras.get('ImpLocTrasladado')
                tasa = float(local_tras.get('TasadeTraslado'))
                tax = tax_obj.search([
                    ('type_tax_use', '=', 'purchase'),
                    '|',
                    ('name', '=', name),
                    ('amount', '=', tasa)], limit=1)
                if not tax and name not in self.get_taxes_to_omit():
                    taxes_list['wrong_taxes'].append(name)
                    continue
                tax_line = (
                    tax.invoice_repartition_line_ids).filtered(
                        lambda x: x.repartition_type == 'tax')
                taxes_list['taxes'].append((0, 0, {
                    'tax_id': tax.id,
                    'account_id': tax_line.account_id.id,
                    'name': name,
                    'amount': float(local_tras.get('Importe')),
                    'for_expenses': bool(tax),
                }))

        return taxes_list

    def get_xml_folio(self, xml):
        return '%s%s' % (xml.get('Serie', ''), xml.get('Folio', ''))

    def validate_documents(
            self, key, xml, account_id, account_analytic_id=False):
        """ Validate the incoming or outcoming document before create or
        attach the xml to invoice
        """
        wrongfiles = {}
        invoices = {}
        inv_obj = self.env['account.move']
        partner_obj = self.env['res.partner']
        currency_obj = self.env['res.currency']
        inv_id = False

        xml_vat_emitter, xml_vat_receiver, xml_amount, xml_currency, version,\
            xml_name_supplier, xml_type_of_document, xml_uuid, xml_serie_folio,\
            xml_taxes = self._get_xml_data(xml)
        exist_supplier = partner_obj.search(
            [('vat', '=', xml_vat_emitter),
             ('is_company', '=', True)], limit=1)
        if not exist_supplier and self.partner_id:
            exist_supplier = self.partner_id
        xml_folio = xml.get('Folio', '')
        invoice = self._search_invoice(
            exist_supplier, xml_amount, xml_serie_folio, xml_folio)
        if invoice and (
                xml_uuid !=
                invoice.l10n_mx_edi_cfdi_uuid):
            exist_reference = invoice
        else:
            exist_reference = False
        if exist_reference and not exist_reference.l10n_mx_edi_cfdi_uuid:
            inv = exist_reference
            inv_id = inv.id
            exist_reference = False
        inv_vat_receiver = (
            self.env.company.vat or '').upper()
        domain = [('l10n_mx_edi_cfdi_name', '!=', False)]
        if exist_supplier:
            domain.extend(
                ['|', ('partner_id', 'child_of', exist_supplier.id),
                 ('partner_id', '=', exist_supplier.id)])
        if xml_type_of_document == 'I':
            domain.append(('move_type', '=', 'in_invoice'))
        elif xml_type_of_document == 'E':
            domain.append(('move_type', '=', 'in_refund'))
        uuid_dupli = xml_uuid in inv_obj.search(domain).mapped(
            'l10n_mx_edi_cfdi_uuid')
        mxns = [
            'mxp', 'mxn', 'pesos', 'peso mexicano', 'pesos mexicanos', 'mn']
        xml_currency = 'MXN' if xml_currency.lower(
        ) in mxns else xml_currency

        exist_currency = currency_obj.search(
            [('name', '=', xml_currency)], limit=1)
        errors = [
            (not xml_uuid, {'signed': True}),
            (xml_uuid and uuid_dupli, {'uuid_duplicate': xml_uuid}),
            (inv_vat_receiver != xml_vat_receiver,
             {'rfc': (xml_vat_receiver, inv_vat_receiver)}),
            (not inv_id and exist_reference,
             {'reference': (xml_name_supplier, xml_serie_folio)}),
            (version not in ('3.3', '4.0'), {'version': True}),
            (not inv_id and not exist_supplier,
             {'supplier': xml_name_supplier}),
            (not inv_id and xml_currency and not exist_currency,
             {'currency': xml_currency}),
            (not inv_id and xml_taxes.get('wrong_taxes', False),
             {'taxes': xml_taxes.get('wrong_taxes', False)}),
            (not inv_id and xml_taxes.get('withno_account', False),
             {'taxes_wn_accounts': xml_taxes.get(
                 'withno_account', False)}),
        ]
        lock_date = self.env.company._get_user_fiscal_lock_date()
        date = xml.get('Fecha', '').split('T')[0]
        date_object = datetime.strptime(date, '%Y-%m-%d').date()
        if date_object <= lock_date:
            if self.user_has_groups('account.group_account_manager'):
                message = _(
                    "You cannot add/modify entries prior to and inclusive of "
                    "the lock date %s.", format_date(self.env, lock_date))
            else:
                message = _(
                    "You cannot add/modify entries prior to and inclusive of "
                    "the lock date %s. Check the company settings or ask "
                    "someone with the 'Adviser' role",
                    format_date(self.env, lock_date))
            raise UserError(message)
        if version == '4.0':
            receiver = partner_obj.search(
                [('vat', '=', xml.Receptor.attrib.get('Rfc')),
                 '|', ('company_id', '=', False),
                 ('company_id', '=', self.env.company.id)], limit=1)
            if xml.Receptor.attrib.get(
                    'RegimenFiscalReceptor') != receiver.l10n_mx_edi_fiscal_regime:
                errors.append((True, {'regimenotmatch': True}))
        msg = {}
        for error in errors:
            if error[0]:
                msg.update(error[1])
        if msg:
            msg.update({'xml64': True})
            wrongfiles.update({key: msg})
            return {'wrongfiles': wrongfiles, 'invoices': invoices}

        if not inv_id:
            invoice_status = self.create_invoice(
                xml, exist_supplier, exist_currency,
                xml_taxes.get('taxes_ids', {}), account_id,
                account_analytic_id)

            if not invoice_status.get('key'):
                del invoice_status['key']
                invoice_status.update({'xml64': True})
                wrongfiles.update({key: invoice_status})
                return {'wrongfiles': wrongfiles, 'invoices': invoices}

            del invoice_status['key']
            invoices.update({key: invoice_status})
            return {'wrongfiles': wrongfiles, 'invoices': invoices}

        inv.generate_xml_attachment(objectify.tostring(xml))
        inv.l10n_mx_edi_cfdi_uuid = xml_uuid
        inv.ref = '%s|%s' % (xml_serie_folio, xml_uuid.split('-')[0])
        invoices.update({key: {'invoice_id': inv.id}})
        if not float_is_zero(
                float(inv.amount_total) - xml_amount, precision_digits=0):
            inv.message_post(
                body=_('The XML attached total amount is different to '
                       'the total amount in this invoice. The XML total '
                       'amount is %s') % xml_amount)
        return {'wrongfiles': wrongfiles, 'invoices': invoices}

    def get_xml_uuid(self, xml):
        if not hasattr(xml, 'Complemento'):
            return ''
        attribute = 'tfd:TimbreFiscalDigital[1]'
        namespace = {'tfd': 'http://www.sat.gob.mx/TimbreFiscalDigital'}
        node = xml.Complemento.xpath(attribute, namespaces=namespace)
        return node[0].get('UUID', '') if node else ''

    @api.model
    def _get_xml_data(self, xml):
        """Return data from XML"""
        vat_emitter = xml.Emisor.get('Rfc', '').upper()
        vat_receiver = xml.Receptor.get('Rfc', '').upper()
        amount = float(xml.get('Total', 0.0))
        currency = xml.get('Moneda', 'MXN')
        version = xml.get('Version', xml.get('version'))
        name_supplier = xml.Emisor.get('Nombre', '')
        document_type = xml.get('TipoDeComprobante', False)
        uuid = self.get_xml_uuid(xml)
        folio = self.get_xml_folio(xml)
        taxes = self.get_impuestos(xml)
        local_taxes = self.get_local_taxes(xml)
        taxes['wrong_taxes'] = taxes.get(
            'wrong_taxes', []) + local_taxes.get('wrong_taxes', [])
        taxes['withno_account'] = taxes.get(
            'withno_account', []) + local_taxes.get('withno_account', [])
        return (vat_emitter, vat_receiver, amount, currency, version,
                name_supplier, document_type, uuid, folio, taxes)

    def _search_invoice(self, exist_supplier, amount, serie_folio, folio):
        inv_obj = self.env['account.move']
        domain = [('partner_id', 'child_of', exist_supplier.id)]
        force_folio = self.env['ir.config_parameter'].sudo().get_param(
            'l10n_mx_force_only_folio', '')
        if serie_folio and force_folio:
            domain.append('|')
            domain.append(('ref', '=ilike', folio))
        if serie_folio:
            domain.append(('ref', '=ilike', serie_folio))
            return inv_obj.search(domain, limit=1)
        domain.extend([
            ('amount_total', '>=', amount - 1),
            ('amount_total', '<=', amount + 1),
            ('l10n_mx_edi_cfdi_name', '=', False),
            ('state', '!=', 'cancel')])
        return inv_obj.search(domain, limit=1)

    @api.model
    def check_xml(self, files, account_id=False):
        """ Validate that attributes in the xml before create invoice
        or attach xml in it
        """
        if not isinstance(files, dict):
            raise UserError(_("Something went wrong. The parameter for XML "
                              "files must be a dictionary."))
        wrongfiles = {}
        invoices = {}
        account_id = account_id or self.account_id.id
        analytic_account_id = self.account_analytic_id
        for key, xml64 in files.items():
            try:
                if isinstance(xml64, bytes):
                    xml64 = xml64.decode()
                xml_str = base64.b64decode(xml64.replace(
                    'data:text/xml;base64,', ''))
                # Fix the CFDIs emitted by the SAT
                xml_str = xml_str.replace(
                    b'xmlns:schemaLocation', b'xsi:schemaLocation')
                xml = objectify.fromstring(xml_str)
            except (AttributeError, SyntaxError) as exce:
                wrongfiles.update({key: {
                    'xml64': xml64, 'where': 'CheckXML',
                    'error': [exce.__class__.__name__, str(exce)]}})
                continue
            if xml.get('TipoDeComprobante', False) != 'I':
                wrongfiles.update({key: {'cfdi_type': True, 'xml64': xml64}})
                continue
            # Check the incoming documents
            validated_documents = self.validate_documents(
                key, xml, account_id, analytic_account_id)
            wrongfiles.update(validated_documents.get('wrongfiles'))
            if wrongfiles.get(key) and wrongfiles[key].get('xml64'):
                wrongfiles[key]['xml64'] = xml64
            invoices.update(validated_documents.get('invoices'))
        return {'wrongfiles': wrongfiles,
                'invoices': invoices}

    def get_default_analytic(self, product, supplier):
        if not self.env.user.has_group(
                'analytic.group_analytic_accounting'):
            return False
        analytic_default = self.env['account.analytic.distribution.model']
        default_analytic = analytic_default._get_distribution(
            {'product_id': product.id,
             'partner_id': supplier.id,
             'company_id': self.env.company.id})
        return default_analytic

    def create_invoice(
            self, xml, supplier, currency_id, taxes, account_id=False,
            analytic_account_id=False):
        """ Create supplier invoice from xml file"""
        inv_obj = self.env['account.move']
        prod_obj = self.env['product.product']
        sat_code_obj = self.env['product.unspsc.code']
        uom_obj = self.env['uom.uom']
        type_invoice = 'in_invoice' if xml.get(
            'TipoDeComprobante') == 'I' else 'in_refund'
        invoice_line_ids = []
        msg = (_('Some products are not found in the system, and the account '
                 'that is used like default is not configured in the '
                 'journal, please set default account in the journal '
                 '%s to create the invoice.') % self.journal_id.name)

        date_inv = xml.get('Fecha', '').split('T')

        for idx, rec in enumerate(xml.Conceptos.Concepto):
            name = rec.get('Descripcion', '')
            no_id = rec.get('NoIdentificacion', name)
            product_code = rec.get('ClaveProdServ', '')
            uom = rec.get('Unidad', '')
            uom_code = rec.get('ClaveUnidad', '')
            quantity = rec.get('Cantidad', '')
            price = rec.get('ValorUnitario', '')
            amount = float(rec.get('Importe', '0.0'))
            product_id = self.env['product.product'].search([
                '|', ('default_code', '=ilike', no_id),
                ('name', '=ilike', name)], limit=1)
            account_id = (
                account_id or
                product_id.get_product_accounts()['expense'].id)

            if not account_id:
                return {
                    'key': False, 'where': 'CreateInvoice',
                    'error': [
                        _('Account to set in the lines not found.<br/>'), msg]}

            discount = 0.0
            if rec.get('Descuento') and amount:
                discount = (float(rec.get('Descuento', '0.0')) / amount) * 100

            line_taxes = [tax['id'] for tax in taxes.get(idx, [])]
            code_sat = sat_code_obj.search([('code', '=', uom_code)], limit=1)
            domain_uom = [('unspsc_code_id', '=', code_sat.id)]
            uom_id = uom_obj.with_context(
                lang='es_MX').search(domain_uom, limit=1)

            if product_code in self._get_fuel_codes():
                tax = taxes.get(idx)[0] if taxes.get(idx) else {}
                quantity = 1.0
                price = tax.get('amount') / (tax.get('rate') / 100)
                invoice_line_ids.append((0, 0, {
                    'account_id': account_id,
                    'name': _('FUEL - IEPS'),
                    'quantity': quantity,
                    'product_uom_id': uom_id.id,
                    'price_unit': float(rec.get('Importe', 0)) - price,
                }))
            analytic_distribution = {}
            if not analytic_account_id:
                analytic_distribution = self.get_default_analytic(
                    product_id, supplier)
            if analytic_account_id:
                analytic_distribution = {analytic_account_id.id: 100}

            invoice_line_ids.append((0, 0, {
                'product_id': product_id.id,
                'account_id': account_id,
                'analytic_distribution': analytic_distribution,
                'name': name,
                'quantity': float(quantity),
                'product_uom_id': uom_id.id,
                'tax_ids': [(6, 0, line_taxes)],
                'price_unit': float(price),
                'discount': discount,
            }))

        payment_method_id = self.env['l10n_mx_edi.payment.method'].search(
            [('code', '=', xml.get('FormaPago'))], limit=1)
        payment_condition = xml.get('CondicionesDePago')
        acc_pay_term = self.env['account.payment.term']
        if payment_condition:
            acc_pay_term = acc_pay_term.search([
                ('name', '=', payment_condition)], limit=1)
        if not hasattr(xml, 'Complemento'):
            return None
        xml_tfd = inv_obj.l10n_mx_edi_get_tfd_etree(xml)
        uuid = xml_tfd.get('UUID', '') if xml_tfd is not None else ''
        invoice_id = inv_obj.create({
            'partner_id': supplier.id,
            'ref': '%s|%s' % (
                self.get_xml_folio(xml),
                uuid.split('-')[0]),
            'invoice_payment_term_id': acc_pay_term.id,
            'l10n_mx_edi_payment_method_id': payment_method_id.id,
            'l10n_mx_edi_usage': xml.Receptor.get('UsoCFDI'),
            'invoice_date': date_inv[0],
            'currency_id': (
                currency_id.id or self.env.company.currency_id.id),
            'invoice_line_ids': invoice_line_ids,
            'move_type': type_invoice,
            'journal_id': self.journal_id.id,
        })

        local_taxes = self.get_local_taxes(xml).get('taxes', [])
        if local_taxes:
            invoice_id.write({
                'invoice_line_ids': [(0, 0, {
                    'account_id': account_id,
                    'name': tax[-1]['name'],
                    'quantity': 1,
                    'price_unit': tax[-1]['amount'],
                }) for tax in local_taxes if tax[-1].get('for_expenses')],
            })
        invoice_id.generate_xml_attachment(objectify.tostring(xml))
        invoice_id.l10n_mx_edi_cfdi_uuid = uuid
        return {'key': True, 'invoice_id': invoice_id.id}

    @api.model
    def create_partner(self, xml64, key):
        """ It creates the supplier dictionary, getting data from the XML
        Receives an xml decode to read and returns a dictionary with data """
        try:
            if isinstance(xml64, bytes):
                xml64 = xml64.decode()
            xml_str = base64.b64decode(xml64.replace(
                'data:text/xml;base64,', ''))
            # Fix the CFDIs emitted by the SAT
            xml_str = xml_str.replace(
                b'xmlns:schemaLocation', b'xsi:schemaLocation')
            xml = objectify.fromstring(xml_str)
        except BaseException as exce:
            return {
                key: False, 'xml64': xml64, 'where': 'CreatePartner',
                'error': [exce.__class__.__name__, str(exce)]}

        rfc_emitter = xml.Emisor.get('Rfc', False)
        name = xml.Emisor.get('Nombre', rfc_emitter)

        # check if the partner exist from a previos invoice creation
        partner = self.env['res.partner'].search([
            ('vat', '=', rfc_emitter),
            ('is_company', '=', True),
        ], limit=1)
        if partner:
            return partner

        partner = self.env['res.partner'].sudo().create({
            'name': name,
            'company_type': 'company',
            'vat': rfc_emitter,
            'country_id': self.env.ref('base.mx').id,
            'supplier_rank': 1,
            'company_id': self.env.company.id,
        })
        msg = _('This partner was created when invoice %s%s was added from '
                'a XML file. Please verify that the datas of partner are '
                'correct.') % (xml.get('Serie', ''), xml.get('Folio', ''))
        partner.message_post(subject=_('Info'), body=msg)
        return partner

    @api.model
    def _get_fuel_codes(self):
        """Return the codes that could be used in FUEL"""
        return [str(r) for r in range(15101500, 15101516)]

    def get_taxes_to_omit(self):
        """Some taxes are not found in the system, but is correct, because that
        taxes should be adds in the invoice like expenses.
        To make dynamic this, could be add an system parameter with the name:
            l10n_mx_taxes_for_expense, and un the value set the taxes name,
        and if are many taxes, split the names by ','"""
        taxes = self.env['ir.config_parameter'].sudo().get_param(
            'l10n_mx_taxes_for_expense', '')
        return taxes.split(',')
