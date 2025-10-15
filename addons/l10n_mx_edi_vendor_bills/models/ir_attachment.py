# Copyright 2018, Jarsa Sistemas, S.A. de C.V.
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

import base64
import json
import logging

from lxml import objectify

from odoo import api, models

_logger = logging.getLogger(__name__)


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    @api.model
    def create(self, values):
        if 'datas' in values and self._validate_xml(values['datas']):
            description = self._create_description(values['datas'])
            values.update(description)
        return super().create(values)

    def write(self, values):
        for rec in self:
            datas = values.get('datas', rec.datas)
            if (not values.get('res_id') and
                    ('description' in values or 'datas' in values) and
                    self._validate_xml(datas)):
                description = self._create_description(datas)
                rec_values = values.copy()
                rec_values.update(description)
                super(IrAttachment, rec).write(rec_values)
            elif ('datas' in values and rec.mimetype == 'application/xml' and
                    not self._validate_xml(datas)):
                rec_values = values.copy()
                rec_values.update({
                    'description': False,
                    'mimetype': self._compute_mimetype({'datas': datas})
                })
                super(IrAttachment, rec).write(rec_values)
            else:
                super(IrAttachment, rec).write(values)
        return True

    @api.model
    def _validate_xml(self, datas):
        """Validate that the file is a valid XML file."""
        if not datas:
            return False
        data_file = base64.b64decode(datas)
        try:
            objectify.fromstring(data_file)
        except (SyntaxError, ValueError):
            return False
        return True

    @api.model
    def _create_description(self, datas):
        """Process XML file to get description.
        Args:
            datas (binary): attachment in base64.
        Returns:
            dict: procesed description dict or empty dict.
        """
        xml_str = base64.b64decode(datas)
        try:
            xml_obj = objectify.fromstring(xml_str)
        except (SyntaxError, ValueError) as err:
            _logger.error(str(err))
            return {}
        if xml_obj.get('Version') in ('3.2', '3.3', '4.0') and xml_obj.get(
                'TipoDeComprobante') == 'I':
            return {
                'description': json.dumps(
                    self._prepare_description_attachment(xml_obj),
                    ensure_ascii=False),
                'mimetype': 'application/xml',
            }
        return {}

    @api.model
    def _prepare_description_attachment(self, xml):
        """Prepare the description of the attachment."""
        if not hasattr(xml, 'Complemento'):
            return None
        attribute = 'tfd:TimbreFiscalDigital[1]'
        namespace = {'tfd': 'http://www.sat.gob.mx/TimbreFiscalDigital'}
        node = xml.Complemento.xpath(attribute, namespaces=namespace)
        cfdi = node[0] if node else None
        data = {
            'date': xml.get('Fecha', ' ').replace('T', ' '),
            'number': xml.get('Folio', ''),
            'name': xml.Emisor.get('Nombre', ' '),
            'emitter_vat': xml.Emisor.get('Rfc', ' '),
            'subtotal': float(xml.get('SubTotal', '0.0')),
            'tax': 0.0,
            'tax_retention': 0.0,
            'currency': xml.get('Moneda', ''),
            'total': float(xml.get('Total')),
            'uuid': cfdi.get('UUID') if cfdi is not None else ' ',
        }
        if hasattr(xml, 'Impuestos'):
            data.update({
                'tax': float(xml.Impuestos.get(
                    'TotalImpuestosTrasladados', '0.0')),
                'tax_retention': float(xml.Impuestos.get(
                    'TotalImpuestosRetenidos', '0.0')),
            })
        return data
