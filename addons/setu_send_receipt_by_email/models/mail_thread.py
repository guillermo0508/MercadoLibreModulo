# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

import ast
import base64
import datetime
import dateutil
import email
import email.policy
import hashlib
import hmac
import json
import lxml
import logging
import pytz
import re
import time
import threading

from collections import namedtuple
from email.message import EmailMessage
from email import message_from_string
from lxml import etree
from werkzeug import urls
from xmlrpc import client as xmlrpclib
from markupsafe import Markup

from odoo import _, api, exceptions, fields, models, tools, registry, SUPERUSER_ID, Command
from odoo.exceptions import MissingError, AccessError
from odoo.osv import expression
from odoo.tools import is_html_empty
from odoo.tools.misc import clean_context, split_every

_logger = logging.getLogger(__name__)


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _notify_get_recipients_classify(self, message, recipients_data,
                                        model_description, msg_vals=None):
        """
              Author: jay.garach@setuconsulting.com
              Date: 17/04/2025
              Task: Migration from V16 to V18 (https://app.clickup.com/t/86dtvztcuc)
              Purpose: from the auto send mail for vendor only set the context send_only_record_partner to send
                only vendor mail and remove the follower of this payment.
        """
        rec = super(MailThread, self)._notify_get_recipients_classify(message, recipients_data, model_description,
                                                                      msg_vals)
        if self.env.context.get('send_only_record_partner', False):
            rec = [rec[0]]
            partner_id = self.mapped('partner_id.id')
            rec[0].update({'recipients': partner_id})
        return rec
