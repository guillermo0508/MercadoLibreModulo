# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError


class TestBankReconciliationReceipt(TransactionCase):
    
    def setUp(self):
        super().setUp()
        
        # Create test partner
        self.partner = self.env['res.partner'].create({
            'name': 'Test Supplier',
            'email': 'test@supplier.com',
            'is_company': True,
        })
        
        # Create bank journal
        self.bank_journal = self.env['account.journal'].create({
            'name': 'Test Bank',
            'type': 'bank',
            'code': 'BNK',
        })
        
        # Create bank statement
        self.statement = self.env['account.bank.statement'].create({
            'name': 'Test Statement',
            'journal_id': self.bank_journal.id,
            'date': '2024-01-01',
        })
        
        # Create bank statement line
        self.statement_line = self.env['account.bank.statement.line'].create({
            'statement_id': self.statement.id,
            'date': '2024-01-01',
            'amount': 1000.0,
            'partner_id': self.partner.id,
            'name': 'Test Payment',
        })

    def test_bank_reconciliation_with_receipt(self):
        """
        Test that receipts are sent automatically after bank reconciliation
        """
        # Create a payment with receipt
        payment = self.env['account.payment'].create({
            'partner_id': self.partner.id,
            'amount': 1000.0,
            'payment_type': 'outbound',
            'partner_type': 'supplier',
            'journal_id': self.bank_journal.id,
            'date': '2024-01-01',
        })
        
        # Attach a receipt
        payment.write({
            'vendor_payment_receipt': 'dGVzdCByZWNlaXB0',  # base64 encoded "test receipt"
            'vendor_payment_receipt_name': 'test_receipt.pdf',
        })
        
        # Post the payment
        payment.action_post()
        
        # Create bank reconciliation widget
        widget = self.env['bank.rec.widget'].with_context(
            default_st_line_id=self.statement_line.id
        ).new({})
        
        # Simulate reconciliation
        widget._action_validate()
        
        # Check that receipt was sent
        self.assertEqual(payment.receipt_status, 'sent')

    def test_bank_reconciliation_with_cfdi_attachment(self):
        """
        Test that CFDI attachments are automatically attached to payments
        """
        # Create a payment without receipt
        payment = self.env['account.payment'].create({
            'partner_id': self.partner.id,
            'amount': 1000.0,
            'payment_type': 'outbound',
            'partner_type': 'supplier',
            'journal_id': self.bank_journal.id,
            'date': '2024-01-01',
        })
        
        # Post the payment
        payment.action_post()
        
        # Create CFDI attachment
        cfdi_attachment = self.env['ir.attachment'].create({
            'name': 'payment_cfdi.pdf',
            'datas': 'dGVzdCBjZmRp',  # base64 encoded "test cfdi"
            'res_model': 'account.move',
            'res_id': payment.move_id.id,
        })
        
        # Create bank reconciliation widget
        widget = self.env['bank.rec.widget'].with_context(
            default_st_line_id=self.statement_line.id
        ).new({})
        
        # Simulate reconciliation
        widget._action_validate()
        
        # Check that CFDI was attached and receipt was sent
        self.assertTrue(payment.vendor_payment_receipt)
        self.assertEqual(payment.vendor_payment_receipt_name, 'payment_cfdi.pdf')
        self.assertEqual(payment.receipt_status, 'sent')