#!/usr/bin/env python3
"""
Script de diagnóstico específico para CFDI en Odoo 18
"""

import sys
import os

# Agregar el path de Odoo
sys.path.insert(0, '/mnt/odoo')

try:
    import odoo
    from odoo import api, SUPERUSER_ID
    
    print("🔍 DIAGNÓSTICO CFDI ODOO 18")
    print("=" * 50)
    
    # Configurar Odoo
    odoo.tools.config.parse_config(['-c', '/etc/odoo/odoo.conf'])
    
    # Conectar a la base de datos
    db = odoo.service.db.db_connect('odoo')
    registry = odoo.registry('odoo')
    
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        
        print("✅ Conectado a la base de datos")
        print(f"📦 Versión Odoo: {odoo.release.version}")
        
        # 1. Verificar módulos CFDI disponibles en Odoo 18
        print("\n📦 MÓDULOS CFDI DISPONIBLES:")
        cfdi_modules = env['ir.module.module'].search([
            ('name', 'ilike', 'l10n_mx'),
            ('state', '=', 'installed')
        ])
        
        for module in cfdi_modules:
            print(f"   ✅ {module.name} - {module.display_name}")
        
        # 2. Verificar campos CFDI en pagos (Odoo 18)
        print("\n💳 CAMPOS CFDI EN PAGOS (ODOO 18):")
        payment_model = env['account.payment']
        cfdi_fields = [
            'l10n_mx_edi_cfdi_state',
            'l10n_mx_edi_cfdi_uuid',
            'l10n_mx_edi_payment_method_id',
            'l10n_mx_edi_cfdi_attachment_id',
            'l10n_mx_edi_payment_policy',
            'l10n_mx_edi_force_pue_payment_needed'
        ]
        
        for field in cfdi_fields:
            if hasattr(payment_model, field):
                print(f"   ✅ Campo disponible: {field}")
            else:
                print(f"   ❌ Campo no disponible: {field}")
        
        # 3. Verificar últimos pagos y su configuración CFDI
        print("\n💳 ÚLTIMOS PAGOS Y CONFIGURACIÓN CFDI:")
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
                
                # Verificar configuración CFDI específica
                if hasattr(payment, 'l10n_mx_edi_cfdi_state'):
                    print(f"      🧾 Estado CFDI: {payment.l10n_mx_edi_cfdi_state}")
                
                if hasattr(payment, 'l10n_mx_edi_cfdi_uuid'):
                    print(f"      🆔 UUID CFDI: {payment.l10n_mx_edi_cfdi_uuid or 'No generado'}")
                
                if hasattr(payment, 'l10n_mx_edi_payment_method_id'):
                    method = payment.l10n_mx_edi_payment_method_id
                    if method:
                        print(f"      🏦 Método CFDI: {method.name} ({method.code})")
                    else:
                        print(f"      ❌ Sin método de pago CFDI")
                
                if hasattr(payment, 'l10n_mx_edi_cfdi_attachment_id'):
                    attachment = payment.l10n_mx_edi_cfdi_attachment_id
                    if attachment:
                        print(f"      📎 Adjunto CFDI: {attachment.name}")
                    else:
                        print(f"      ❌ Sin adjunto CFDI")
                
                # Verificar si necesita CFDI
                if hasattr(payment, 'l10n_mx_edi_force_pue_payment_needed'):
                    print(f"      🔄 Forzar CFDI: {payment.l10n_mx_edi_force_pue_payment_needed}")
        else:
            print("   ❌ No se encontraron pagos recientes")
        
        # 4. Verificar configuración de métodos de pago CFDI
        print("\n🏦 MÉTODOS DE PAGO CFDI:")
        try:
            # En Odoo 18, los métodos están en l10n_mx_edi.payment.method
            payment_methods = env['l10n_mx_edi.payment.method']
            if payment_methods:
                for method in payment_methods[:10]:  # Mostrar los primeros 10
                    print(f"   ✅ {method.code} - {method.name}")
            else:
                print("   ❌ No hay métodos de pago CFDI configurados")
        except Exception as e:
            print(f"   ❌ Error verificando métodos: {e}")
        
        # 5. Verificar configuración de diarios
        print("\n🏦 CONFIGURACIÓN DIARIOS:")
        bank_journals = env['account.journal'].search([('type', '=', 'bank')])
        
        for journal in bank_journals:
            print(f"   🏦 {journal.name} ({journal.code})")
            
            # Verificar método de pago CFDI en Odoo 18
            if hasattr(journal, 'l10n_mx_edi_payment_method_id'):
                if journal.l10n_mx_edi_payment_method_id:
                    method = journal.l10n_mx_edi_payment_method_id
                    print(f"      💳 Método CFDI: {method.name} ({method.code})")
                else:
                    print(f"      ❌ Sin método de pago CFDI configurado")
        
        # 6. Verificar configuración de empresa
        print("\n🏢 CONFIGURACIÓN EMPRESA:")
        company = env.company
        print(f"   🏪 Empresa: {company.name}")
        print(f"   🆔 RFC: {company.vat or 'NO CONFIGURADO'}")
        print(f"   📧 Email: {company.email}")
        
        # Verificar configuración CFDI de empresa en Odoo 18
        company_cfdi_fields = [
            'l10n_mx_edi_fiscal_regime',
            'l10n_mx_edi_certificate_id',
            'l10n_mx_edi_pac_id',
            'l10n_mx_edi_payment_method_id'
        ]
        
        for field in company_cfdi_fields:
            if hasattr(company, field):
                value = getattr(company, field)
                if value:
                    if field == 'l10n_mx_edi_certificate_id':
                        print(f"   🔐 Certificado: {value.name} (Válido hasta: {value.date_end})")
                    elif field == 'l10n_mx_edi_pac_id':
                        print(f"   📡 PAC: {value.name}")
                    elif field == 'l10n_mx_edi_payment_method_id':
                        print(f"   💳 Método CFDI por defecto: {value.name}")
                    else:
                        print(f"   📋 {field}: {value}")
                else:
                    print(f"   ❌ {field}: No configurado")
        
        # 7. Verificar configuración PAC
        print("\n📡 CONFIGURACIÓN PAC:")
        try:
            pacs = env['l10n_mx_edi.pac']
            if pacs:
                for pac in pacs:
                    print(f"   ✅ PAC: {pac.name}")
                    print(f"      📡 URL: {pac.url}")
                    print(f"      🔑 Usuario: {pac.username}")
                    print(f"      🏢 RFC: {pac.vat}")
            else:
                print("   ❌ No hay PAC configurado")
        except Exception as e:
            print(f"   ❌ Error verificando PAC: {e}")
        
        print("\n" + "=" * 50)
        print("🎯 DIAGNÓSTICO ODOO 18 COMPLETADO")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()