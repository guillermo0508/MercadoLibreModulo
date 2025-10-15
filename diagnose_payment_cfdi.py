#!/usr/bin/env python3
"""
Script de diagnóstico específico para complementos de pago CFDI
"""

import sys
import os

# Agregar el path de Odoo
sys.path.insert(0, '/mnt/odoo')

try:
    import odoo
    from odoo import api, SUPERUSER_ID
    
    print("🔍 DIAGNÓSTICO COMPLEMENTO DE PAGO CFDI")
    print("=" * 60)
    
    # Configurar Odoo
    odoo.tools.config.parse_config(['-c', '/etc/odoo/odoo.conf'])
    
    # Conectar a la base de datos
    db = odoo.service.db.db_connect('odoo')
    registry = odoo.registry('odoo')
    
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        
        print("✅ Conectado a la base de datos")
        
        # 1. Verificar módulos CFDI específicos
        print("\n📦 MÓDULOS CFDI INSTALADOS:")
        cfdi_modules = [
            'l10n_mx_edi',
            'l10n_mx_edi_payment', 
            'l10n_mx_edi_payment_method',
            'l10n_mx_reports'
        ]
        
        for module_name in cfdi_modules:
            module = env['ir.module.module'].search([('name', '=', module_name)])
            if module:
                status = "✅" if module.state == 'installed' else "❌"
                print(f"   {status} {module_name} - Estado: {module.state}")
            else:
                print(f"   ❌ {module_name} - No encontrado")
        
        # 2. Verificar configuración de métodos de pago CFDI
        print("\n💳 MÉTODOS DE PAGO CFDI:")
        try:
            payment_methods = env['l10n_mx_edi.payment.method']
            if payment_methods:
                for method in payment_methods[:5]:  # Mostrar solo los primeros 5
                    print(f"   ✅ {method.code} - {method.name}")
            else:
                print("   ❌ No hay métodos de pago CFDI configurados")
        except Exception as e:
            print(f"   ❌ Error: {e}")
        
        # 3. Verificar últimos pagos y su estado CFDI
        print("\n💳 ÚLTIMOS PAGOS Y ESTADO CFDI:")
        recent_payments = env['account.payment'].search([
            ('partner_type', '=', 'supplier'),
            ('state', 'in', ['posted', 'paid'])
        ], limit=10, order='create_date desc')
        
        for payment in recent_payments:
            print(f"\n   📄 Pago: {payment.name}")
            print(f"      👤 Proveedor: {payment.partner_id.name}")
            print(f"      💰 Monto: ${payment.amount:,.2f}")
            print(f"      📅 Fecha: {payment.date}")
            print(f"      📊 Estado: {payment.state}")
            
            # Verificar campos CFDI específicos
            cfdi_fields = [
                'l10n_mx_edi_cfdi_state',
                'l10n_mx_edi_cfdi_uuid', 
                'l10n_mx_edi_payment_method_id',
                'l10n_mx_edi_cfdi_attachment_id'
            ]
            
            for field in cfdi_fields:
                if hasattr(payment, field):
                    value = getattr(payment, field)
                    if value:
                        if field == 'l10n_mx_edi_payment_method_id':
                            print(f"      🏦 Método CFDI: {value.name} ({value.code})")
                        elif field == 'l10n_mx_edi_cfdi_attachment_id':
                            print(f"      📎 Adjunto CFDI: {value.name}")
                        else:
                            print(f"      🧾 {field}: {value}")
                    else:
                        print(f"      ❌ {field}: No configurado")
            
            # Verificar si tiene complemento de pago
            if hasattr(payment, 'l10n_mx_edi_cfdi_state'):
                if payment.l10n_mx_edi_cfdi_state == 'sent':
                    print(f"      ✅ CFDI Timbrado correctamente")
                elif payment.l10n_mx_edi_cfdi_state == 'global_sent':
                    print(f"      ✅ CFDI Global enviado")
                elif payment.l10n_mx_edi_cfdi_state == 'global_cancel':
                    print(f"      ❌ CFDI Global cancelado")
                else:
                    print(f"      ⚠️  Estado CFDI: {payment.l10n_mx_edi_cfdi_state}")
        
        # 4. Verificar configuración de diarios
        print("\n🏦 CONFIGURACIÓN DIARIOS:")
        bank_journals = env['account.journal'].search([('type', '=', 'bank')])
        
        for journal in bank_journals:
            print(f"   🏦 {journal.name}")
            print(f"      📊 Código: {journal.code}")
            print(f"      🏢 Empresa: {journal.company_id.name}")
            
            # Verificar método de pago CFDI
            if hasattr(journal, 'l10n_mx_edi_payment_method_id'):
                if journal.l10n_mx_edi_payment_method_id:
                    method = journal.l10n_mx_edi_payment_method_id
                    print(f"      💳 Método CFDI: {method.name} ({method.code})")
                else:
                    print(f"      ❌ Sin método de pago CFDI configurado")
        
        # 5. Verificar errores específicos de pagos
        print("\n🚨 ERRORES RECIENTES DE PAGOS:")
        try:
            payment_logs = env['ir.logging'].search([
                ('message', 'ilike', 'payment'),
                ('level', '=', 'ERROR')
            ], limit=5, order='create_date desc')
            
            if payment_logs:
                for log in payment_logs:
                    print(f"   ❌ {log.create_date}: {log.message}")
            else:
                print("   ✅ No se encontraron errores recientes de pagos")
        except Exception as e:
            print(f"   ❌ Error verificando logs: {e}")
        
        # 6. Verificar configuración de empresa para CFDI
        print("\n🏢 CONFIGURACIÓN EMPRESA CFDI:")
        company = env.company
        print(f"   🏪 Empresa: {company.name}")
        print(f"   🆔 RFC: {company.vat or 'NO CONFIGURADO'}")
        print(f"   📧 Email: {company.email}")
        
        # Verificar configuración CFDI de empresa
        cfdi_company_fields = [
            'l10n_mx_edi_fiscal_regime',
            'l10n_mx_edi_certificate_id',
            'l10n_mx_edi_pac_id'
        ]
        
        for field in cfdi_company_fields:
            if hasattr(company, field):
                value = getattr(company, field)
                if value:
                    if field == 'l10n_mx_edi_certificate_id':
                        print(f"   🔐 Certificado: {value.name} (Válido hasta: {value.date_end})")
                    elif field == 'l10n_mx_edi_pac_id':
                        print(f"   📡 PAC: {value.name}")
                    else:
                        print(f"   📋 {field}: {value}")
                else:
                    print(f"   ❌ {field}: No configurado")
        
        print("\n" + "=" * 60)
        print("🎯 DIAGNÓSTICO COMPLETADO")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()