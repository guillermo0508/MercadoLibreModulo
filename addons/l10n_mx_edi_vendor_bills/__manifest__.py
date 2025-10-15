# Copyright 2017, Jarsa Sistemas, S.A. de C.V.
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

{
    'name': 'Import Supplier Invoice from XML',
    'summary': 'Create multiple Invoices from XML',
    'version': '18.0.1.0.0',
    'category': 'Localization/Mexico',
    'author': 'Jarsa Sistemas, Vauxoo',
    'website': 'https://www.jarsa.com.mx, https://www.vauxoo.com',
    'depends': [
        'l10n_mx_edi_40',
    ],
    'license': 'LGPL-3',
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'wizards/attach_xmls_wizard_view.xml',
    ],
    'demo': [
        'demo/ir_attachment.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'l10n_mx_edi_vendor_bills/static/src/css/style.css',
            'l10n_mx_edi_vendor_bills/static/src/js/attach_xml.js',
        ],
        'web.assets_qweb': [
            'l10n_mx_edi_vendor_bills/static/src/xml/*.xml',
        ],
    },
    'installable': True,
}
