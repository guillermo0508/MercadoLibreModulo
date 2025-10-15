from odoo import fields, models, api


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    def _compute_attachment_ids(self):
        """
              Author: jay.garach@setuconsulting.com
              Date: 17/04/2025
              Task: Migration from V16 to V18
              Purpose: if sending mail form journals then attach the CFDI Document.
        """
        res = super(MailComposeMessage, self)._compute_attachment_ids()
        for rec in self:
            if rec._context.get('xml_attachment_ids'):
                xml_files = self.env['ir.attachment'].browse(i for i in rec._context.get('xml_attachment_ids'))
                rec.attachment_ids += xml_files
        return res

