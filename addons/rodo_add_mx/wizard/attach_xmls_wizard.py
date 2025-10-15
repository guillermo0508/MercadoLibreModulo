# -*- coding: utf-8 -*-

import base64
import zipfile
import io
import logging
from lxml import etree, objectify
from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Agrega esta línea si no está
from ..models.special_dict import CaselessDictionary

_logger = logging.getLogger(__name__)

TYPE_CFDI22_TO_CFDI33 = {
    'ingreso': 'I',
    'egreso': 'E',
    'traslado': 'T',
    'nomina': 'N',
    'pago': 'P',
}


class AttachXmlsWizard(models.TransientModel):
    _name = 'multi.file.attach.xmls.wizard'
    _description = 'AttachXmlsWizard'
    
    dragndrop = fields.Char()
    xml_binary_file = fields.Binary(string="Zip File")

    # [ ... CÓDIGO INTERMEDIO OMITIDO ... ]

    @api.model
    def _get_stamp_data4(self, cfdi):
        # [ ... CÓDIGO DEL MÉTODO _get_stamp_data4 OMITIDO ... ]
        complemento = cfdi.xpath("//cfdi:Complemento", namespaces={'cfdi': 'http://www.sat.gob.mx/cfd/4'})
        if not complemento:#hasattr(cfdi, 'Complemento'):
            return None
        attribute = '//tfd:TimbreFiscalDigital'
        namespace = {'tfd': 'http://www.sat.gob.mx/TimbreFiscalDigital'}
        node = complemento[0].xpath(attribute, namespaces=namespace)
        return node[0] if node else None

    def get_data_xml(self, **kwargs):
        # Lista para recopilar mensajes sobre archivos no procesados
        warning_messages = []
        for rec in self:
            attach_obj = self.env['ir.attachment']
            company = self.env.company
            company_vat = company.vat
            company_id = company.id
            
            xml_binary_file = self.xml_binary_file
            if xml_binary_file:
                data = base64.b64decode(xml_binary_file)
                zip_ref = zipfile.ZipFile(io.BytesIO(data))
                xml_filenames = [f for f in zip_ref.namelist() if f.lower().endswith('.xml')]
                
                if xml_filenames:
                    for x in xml_filenames:
                        _logger.info("Processing file: %s", x)
                        
                        # LEE el contenido del archivo
                        xml_file = zip_ref.read(x)

                        # --- INICIO DE LA SOLUCIÓN ---
                        # 1. Validar que el contenido del archivo no esté vacío
                        if not xml_file:
                            _logger.warning("Skipping empty file: %s", x)
                            continue

                        # 2. Manejar posibles errores de sintaxis XML
                        try:
                            # Intenta parsear el archivo
                            tree = etree.fromstring(xml_file)
                        except etree.XMLSyntaxError as e:
                            _logger.error("XMLSyntaxError processing file %s: %s", x, e)
                            continue
                        # --- FIN DE LA SOLUCIÓN ---
                        
                        
                        attribute = '//tfd:TimbreFiscalDigital'
                        namespaces = {'cfdi': 'http://www.sat.gob.mx/cfd/4'}
                        rfc_emisor = tree.xpath('cfdi:Emisor', namespaces=namespaces)[0].get('Rfc')
                        name_emisor = tree.xpath('cfdi:Emisor', namespaces=namespaces)[0].get('Nombre')
                        rfc_receptor = tree.xpath('cfdi:Receptor', namespaces=namespaces)[0].get('Rfc')
                        name_receptor = tree.xpath('cfdi:Receptor', namespaces=namespaces)[0].get('Nombre')
                        tfd = self._get_stamp_data4(tree)
                        content = etree.tostring(tree, pretty_print=True)
                        xml_file_encode = base64.b64encode(content)

                        cfdi_uuid = tfd.get("UUID")
                        
                        # Búsqueda del UUID en el modelo
                        existing_attachment = attach_obj.sudo().search([
                            ('cfdi_uuid', '=', cfdi_uuid),
                            ('company_id', '=', company_id)
                        ], limit=1)

                        if existing_attachment:
                            # Si el archivo existe, muestra un mensaje y no lo procesa
                            _logger.info("El archivo con UUID %s ya existe. Se omite la creación.", cfdi_uuid)
                            warning_messages.append(_("El archivo con UUID %s ya existe. Se omite la creación.", cfdi_uuid))
    
                        # [ ... LÓGICA DE PROCESAMIENTO RESTANTE ... ]
                        else:
                            # Continúa con la lógica de tu módulo...
                            if tree.get("Folio") != None and tree.get("Serie") != None:
                                ref = str(tree.get("Serie") + str(tree.get("Folio")))
                            elif tree.get("Serie") == None and tree.get("Folio") != None:
                                ref = str(tree.get("Folio"))
                            type_in = ''
                            if rfc_emisor == company_vat and tree.get("TipoDeComprobante") == 'I':
                                type_in = 'I' # Genera factura Cliente
                            if rfc_receptor == company_vat and tree.get("TipoDeComprobante") == 'I':
                                type_in = 'SI' #genera factura provedor
                            if rfc_emisor == company_vat and tree.get("TipoDeComprobante") == 'E':
                                type_in = 'E' # Genera una nota de credito al cliente
                            if rfc_receptor == company_vat and tree.get("TipoDeComprobante") == 'E':
                                type_in = 'SE' # Genera una nota de credito al provedor
                            if tree.get("TipoDeComprobante") == 'P':
                                type_in = 'SP'
                            
                            vals = {
                                'cfdi_type': type_in,
                                'cfdi_uuid': tfd.get("UUID"),
                                'rfc_tercero' : rfc_emisor,
                                'nombre_tercero': name_emisor,
                                'cfdi_total' : tree.get("Total"),
                                'date_cfdi': tree.get('Fecha'),
                                'serie_folio': str(tree.get("Folio")),
                                'name': str(tfd.get("UUID")) + '.xml',
                                'store_fname': str(tfd.get("UUID")) + '.xml',
                                'datas': xml_file_encode,
                                'type' :'binary',
                                'company_id' :company_id,
                            }
                            attach_rec = attach_obj.sudo().create(vals)

                    # Mostrar advertencias sin romper la transacción
                    if warning_messages:
                        return {
                            'type': 'ir.actions.client',
                            'tag': 'display_notification',
                            'params': {
                                'title': _('Se completó con advertencias'),
                                'message': '\n'.join(warning_messages),
                                'sticky': True,          # para que el usuario pueda leerlo
                                'type': 'warning',       # info | warning | danger
                                'next': {'type': 'ir.actions.act_window_close'},
                            }
                        }

                    return {'type': 'ir.actions.act_window_close'}