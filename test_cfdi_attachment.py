#!/usr/bin/env python3
"""
Script de prueba para verificar la funcionalidad de adjuntado automático de archivos CFDI
"""

import sys
import os

# Agregar el path de Odoo
sys.path.insert(0, '/mnt/odoo')

try:
    import odoo
    from odoo import api, SUPERUSER_ID
    
    print("🧪 PRUEBA DE ADJUNTADO AUTOMÁTICO DE ARCHIVOS CFDI")
    print("=" * 60)
    
    # Configurar Odoo
    odoo.tools.config.parse_config(['-c', '/etc/odoo/odoo.conf'])
    
    # Conectar a la base de datos
    db = odoo.service.db.db_connect('odoo')
    registry = odoo.registry('odoo')
    
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        
        print("✅ Conectado a la base de datos")
        
        # 1. Verificar que el módulo esté instalado
        print("\n📦 VERIFICACIÓN DE MÓDULOS:")
        modules_to_check = [
            'mvsa_mx_auto_payment_cfdi',
            'l10n_mx_edi',
            'setu_send_receipt_by_email'
        ]
        
        for module_name in modules_to_check:
            module = env['ir.module.module'].search([('name', '=', module_name)])
            if module:
                status = "✅" if module.state == 'installed' else "❌"
                print(f"   {status} {module_name} - Estado: {module.state}")
            else:
                print(f"   ❌ {module_name} - No encontrado")
        
        # 2. Verificar métodos disponibles en account.payment
        print("\n💳 MÉTODOS DISPONIBLES EN ACCOUNT.PAYMENT:")
        payment_model = env['account.payment']
        
        methods_to_check = [
            'action_l10n_mx_edi_generate_cfdi',
            'action_generate_cfdi',
            '_l10n_mx_edi_retry',
            '_attach_cfdi_files_after_timbrado',
            'auto_send_vendor_mail'
        ]
        
        for method in methods_to_check:
            if hasattr(payment_model, method):
                print(f"   ✅ {method}")
            else:
                print(f"   ❌ {method}")
        
        # 3. Verificar campos disponibles en account.payment
        print("\n📋 CAMPOS DISPONIBLES EN ACCOUNT.PAYMENT:")
        fields_to_check = [
            'vendor_payment_receipt',
            'vendor_payment_receipt_name',
            'receipt_status',
            'l10n_mx_edi_cfdi_uuid',
            'l10n_mx_edi_cfdi_state',
            'l10n_mx_edi_cfdi_attachment_id'
        ]
        
        for field in fields_to_check:
            if hasattr(payment_model, field):
                print(f"   ✅ {field}")
            else:
                print(f"   ❌ {field}")
        
        # 4. Verificar últimos pagos y su estado
        print("\n💳 ÚLTIMOS PAGOS Y ESTADO:")
        recent_payments = env['account.payment'].search([
            ('partner_type', '=', 'supplier'),
            ('state', 'in', ['posted', 'paid'])
        ], limit=5, order='create_date desc')
        
        if recent_payments:
            for payment in recent_payments:
                print(f"\n   📄 Pago: {payment.name}")
                print(f"      👤 Proveedor: {payment.partner_id.name}")
                print(f"      💰 Monto: ${payment.amount:,.2f}")
                print(f"      📅 Fecha: {payment.date}")
                print(f"      📊 Estado: {payment.state}")
                
                # Verificar CFDI
                if hasattr(payment, 'l10n_mx_edi_cfdi_uuid'):
                    print(f"      🧾 UUID CFDI: {payment.l10n_mx_edi_cfdi_uuid or 'No generado'}")
                
                if hasattr(payment, 'l10n_mx_edi_cfdi_state'):
                    print(f"      📊 Estado CFDI: {payment.l10n_mx_edi_cfdi_state}")
                
                # Verificar adjuntos CFDI
                if hasattr(payment, 'l10n_mx_edi_cfdi_attachment_id'):
                    attachment = payment.l10n_mx_edi_cfdi_attachment_id
                    if attachment:
                        print(f"      📎 Adjunto CFDI: {attachment.name}")
                    else:
                        print(f"      ❌ Sin adjunto CFDI")
                
                # Verificar recibos
                if hasattr(payment, 'vendor_payment_receipt'):
                    receipt_status = "✅ Con recibo" if payment.vendor_payment_receipt else "❌ Sin recibo"
                    print(f"      📎 Recibo: {receipt_status}")
                    
                    if hasattr(payment, 'vendor_payment_receipt_name'):
                        print(f"      📄 Nombre recibo: {payment.vendor_payment_receipt_name or 'No configurado'}")
                    
                    if hasattr(payment, 'receipt_status'):
                        print(f"      📤 Estado envío: {payment.receipt_status}")
                
                # Verificar adjuntos en el movimiento
                cfdi_attachments = payment.move_id.attachment_ids.filtered(
                    lambda att: att.name.endswith(('.pdf', '.xml')) and 
                    ('cfdi' in att.name.lower() or 'payment' in att.name.lower())
                )
                
                if cfdi_attachments:
                    print(f"      📁 Adjuntos CFDI en movimiento: {len(cfdi_attachments)}")
                    for att in cfdi_attachments:
                        print(f"         - {att.name}")
                else:
                    print(f"      ❌ Sin adjuntos CFDI en movimiento")
        else:
            print("   ❌ No se encontraron pagos recientes")
        
        # 5. Verificar configuración de empresa
        print("\n🏢 CONFIGURACIÓN EMPRESA:")
        company = env.company
        print(f"   🏪 Empresa: {company.name}")
        print(f"   🆔 RFC: {company.vat or 'NO CONFIGURADO'}")
        print(f"   📧 Email: {company.email}")
        
        # Verificar configuración CFDI
        if hasattr(company, 'l10n_mx_edi_fiscal_regime'):
            print(f"   📋 Régimen Fiscal: {company.l10n_mx_edi_fiscal_regime or 'NO CONFIGURADO'}")
        
        if hasattr(company, 'l10n_mx_edi_certificate_id'):
            cert = company.l10n_mx_edi_certificate_id
            if cert:
                print(f"   🔐 Certificado: {cert.name} (Válido hasta: {cert.date_end})")
            else:
                print(f"   ❌ Sin certificado configurado")
        
        print("\n" + "=" * 60)
        print("🎯 PRUEBA COMPLETADA")
        
        # 6. Recomendaciones
        print("\n💡 RECOMENDACIONES:")
        
        if not env['ir.module.module'].search([('name', '=', 'mvsa_mx_auto_payment_cfdi'), ('state', '=', 'installed')]):
            print("   ⚠️  Instala el módulo 'mvsa_mx_auto_payment_cfdi'")
        
        if not env['ir.module.module'].search([('name', '=', 'setu_send_receipt_by_email'), ('state', '=', 'installed')]):
            print("   ⚠️  Instala el módulo 'setu_send_receipt_by_email' para envío automático")
        
        if not company.vat:
            print("   ⚠️  Configura el RFC de la empresa")
        
        if not getattr(company, 'l10n_mx_edi_fiscal_regime', None):
            print("   ⚠️  Configura el régimen fiscal de la empresa")
        
        if not getattr(company, 'l10n_mx_edi_certificate_id', None):
            print("   ⚠️  Configura el certificado digital")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()