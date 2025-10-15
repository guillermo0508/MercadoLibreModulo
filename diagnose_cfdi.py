#!/usr/bin/env python3
"""
Script de diagnóstico para problemas de timbrado CFDI
"""

import sys
import os

# Agregar el path de Odoo
sys.path.insert(0, '/mnt/odoo')

try:
    import odoo
    from odoo import api, SUPERUSER_ID
    
    print("🔍 DIAGNÓSTICO DE TIMBRADO CFDI")
    print("=" * 50)
    
    # Configurar Odoo
    odoo.tools.config.parse_config(['-c', '/etc/odoo/odoo.conf'])
    
    # Conectar a la base de datos
    db = odoo.service.db.db_connect('odoo')
    registry = odoo.registry('odoo')
    
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        
        print("✅ Conectado a la base de datos")
        
        # 1. Verificar módulos CFDI instalados
        print("\n📦 MÓDULOS CFDI INSTALADOS:")
        cfdi_modules = env['ir.module.module'].search([
            ('name', 'ilike', 'cfdi'),
            ('state', '=', 'installed')
        ])
        
        for module in cfdi_modules:
            print(f"   ✅ {module.name} - {module.display_name}")
        
        if not cfdi_modules:
            print("   ❌ No se encontraron módulos CFDI instalados")
        
        # 2. Verificar configuración de PAC
        print("\n🔧 CONFIGURACIÓN PAC:")
        try:
            pac_config = env['l10n_mx_edi.pac']
            if pac_config:
                print(f"   ✅ PAC configurado: {pac_config.name}")
                print(f"   📡 URL: {pac_config.url}")
                print(f"   🔑 Usuario: {pac_config.username}")
                print(f"   🏢 RFC Emisor: {pac_config.vat}")
            else:
                print("   ❌ No hay configuración PAC")
        except Exception as e:
            print(f"   ❌ Error verificando PAC: {e}")
        
        # 3. Verificar últimos pagos creados
        print("\n💳 ÚLTIMOS PAGOS CREADOS:")
        recent_payments = env['account.payment'].search([
            ('partner_type', '=', 'supplier')
        ], limit=5, order='create_date desc')
        
        for payment in recent_payments:
            print(f"   📄 {payment.name} - {payment.partner_id.name}")
            print(f"      💰 Monto: {payment.amount}")
            print(f"      📅 Fecha: {payment.date}")
            print(f"      📊 Estado: {payment.state}")
            
            # Verificar CFDI
            if hasattr(payment, 'l10n_mx_edi_cfdi_state'):
                print(f"      🧾 CFDI Estado: {payment.l10n_mx_edi_cfdi_state}")
                if hasattr(payment, 'l10n_mx_edi_cfdi_uuid'):
                    print(f"      🆔 UUID: {payment.l10n_mx_edi_cfdi_uuid}")
            
            # Verificar recibos
            if hasattr(payment, 'vendor_payment_receipt'):
                receipt_status = "✅ Con recibo" if payment.vendor_payment_receipt else "❌ Sin recibo"
                print(f"      📎 Recibo: {receipt_status}")
                if hasattr(payment, 'receipt_status'):
                    print(f"      📤 Estado envío: {payment.receipt_status}")
            
            print()
        
        # 4. Verificar configuración de empresa
        print("\n🏢 CONFIGURACIÓN EMPRESA:")
        company = env.company
        print(f"   🏪 Empresa: {company.name}")
        print(f"   🆔 RFC: {company.vat}")
        print(f"   📧 Email: {company.email}")
        
        # 5. Verificar certificados
        print("\n🔐 CERTIFICADOS:")
        try:
            certificates = env['l10n_mx_edi.certificate']
            if certificates:
                for cert in certificates:
                    print(f"   ✅ Certificado: {cert.name}")
                    print(f"      📅 Válido hasta: {cert.date_end}")
                    print(f"      🔑 RFC: {cert.vat}")
            else:
                print("   ❌ No hay certificados configurados")
        except Exception as e:
            print(f"   ❌ Error verificando certificados: {e}")
        
        # 6. Verificar errores recientes
        print("\n🚨 ERRORES RECIENTES:")
        try:
            logs = env['ir.logging'].search([
                ('name', 'ilike', 'cfdi'),
                ('level', '=', 'ERROR')
            ], limit=5, order='create_date desc')
            
            if logs:
                for log in logs:
                    print(f"   ❌ {log.create_date}: {log.message}")
            else:
                print("   ✅ No se encontraron errores recientes de CFDI")
        except Exception as e:
            print(f"   ❌ Error verificando logs: {e}")
        
        print("\n" + "=" * 50)
        print("🎯 DIAGNÓSTICO COMPLETADO")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()