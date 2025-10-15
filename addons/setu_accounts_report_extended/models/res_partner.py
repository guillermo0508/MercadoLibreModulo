from odoo import models, fields, api


class ResPartner(models.Model):
    _inherit = "res.partner"

    def action_view_overdue_moves(self):
        """
        Purpose: create an action for showing related landed cost.
        """
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("account.action_account_moves_all")
        domain = [('account_id.reconcile', '=', True), '|', ('matching_number', '=', False),
                  ('matching_number', '=like', 'P%'), ('partner_id', '=', self.id)]
        views = [(self.env.ref('account.view_move_line_tree').id, 'list')]
        return dict(action, domain=domain, views=views)

    def _cron_execute_followup(self):
        """
            Author: jay.garach@setuconsulting.com
            Date: 03/03/25
            Task: Migration from V16 to V18 excludes the journal items from follow-up (Emailing debit balance automation. - development/Dev Testing.)
            Purpose: excludes the journal items from follow-up (Adding context to filter).
        """
        super(ResPartner, self.with_context(partner_follow_up=True))._cron_execute_followup()

    def action_manually_process_automatic_followups(self):
        """
            Author: udit@setuconsulting
            Date: 14/12/23
            Task: Migration from V16 to V18 excludes the journal items from follow-up (Emailing debit balance automation. - development/Dev Testing.)
            Purpose: excludes the journal items from follow-up (Adding context to filter).
        """
        super(ResPartner, self.with_context(partner_follow_up=True)).action_manually_process_automatic_followups()
