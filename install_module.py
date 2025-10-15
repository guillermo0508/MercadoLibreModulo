#!/usr/bin/env python3
"""
Script para instalar el módulo setu_send_receipt_by_email
"""

import sys
import os

# Agregar el path de Odoo
sys.path.insert(0, '/mnt/odoo')

try:
    import odoo
    from odoo import api, SUPERUSER_ID
    
    print("✅ Odoo importado correctamente")
    
    # Configurar Odoo
    odoo.tools.config.parse_config(['-c', '/etc/odoo/odoo.conf'])
    
    # Conectar a la base de datos
    db = odoo.service.db.db_connect('odoo')
    registry = odoo.registry('odoo')
    
    print("✅ Conectado a la base de datos 'odoo'")
    
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        
        # Buscar el módulo
        module = env['ir.module.module'].search([('name', '=', 'setu_send_receipt_by_email')])
        
        if module:
            print(f"✅ Módulo encontrado: {module.name}")
            print(f"   Estado actual: {module.state}")
            
            if module.state == 'uninstalled':
                print("📦 Instalando módulo...")
                
                # Instalar el módulo
                module.button_immediate_install()
                
                # Verificar el estado después de la instalación
                module.refresh()
                print(f"✅ Módulo instalado. Estado: {module.state}")
                
                if module.state == 'installed':
                    print("🎉 ¡Módulo instalado correctamente!")
                    
                    # Verificar que nuestros modelos estén disponibles
                    try:
                        bank_widget = env['bank.rec.widget']
                        print("✅ Modelo bank.rec.widget disponible")
                        
                        # Verificar que nuestro método esté disponible
                        if hasattr(bank_widget, '_check_and_send_receipts_after_reconciliation'):
                            print("✅ Método _check_and_send_receipts_after_reconciliation disponible")
                        else:
                            print("❌ Método _check_and_send_receipts_after_reconciliation NO disponible")
                            
                        # Verificar el modelo de pagos
                        payment = env['account.payment']
                        if hasattr(payment, 'vendor_payment_receipt'):
                            print("✅ Campo vendor_payment_receipt disponible en account.payment")
                        else:
                            print("❌ Campo vendor_payment_receipt NO disponible")
                            
                    except Exception as e:
                        print(f"❌ Error verificando modelos: {e}")
                        
                else:
                    print(f"❌ Error instalando módulo. Estado: {module.state}")
                    
            elif module.state == 'installed':
                print("✅ Módulo ya está instalado")
                
            else:
                print(f"⚠️  Estado inesperado: {module.state}")
                
        else:
            print("❌ Módulo setu_send_receipt_by_email no encontrado")
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()