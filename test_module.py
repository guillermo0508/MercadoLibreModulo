#!/usr/bin/env python3
"""
Script de prueba para verificar que el módulo setu_send_receipt_by_email esté funcionando correctamente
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
        
        # Verificar que el módulo esté instalado
        module = env['ir.module.module'].search([('name', '=', 'setu_send_receipt_by_email')])
        
        if module:
            print(f"✅ Módulo encontrado: {module.name}")
            print(f"   Estado: {module.state}")
            print(f"   Versión: {module.latest_version}")
            
            if module.state == 'installed':
                print("✅ Módulo está instalado correctamente")
                
                # Verificar que nuestros modelos estén disponibles
                try:
                    bank_widget = env['bank.rec.widget']
                    print("✅ Modelo bank.rec.widget disponible")
                    
                    # Verificar que nuestro método esté disponible
                    if hasattr(bank_widget, '_check_and_send_receipts_after_reconciliation'):
                        print("✅ Método _check_and_send_receipts_after_reconciliation disponible")
                    else:
                        print("❌ Método _check_and_send_receipts_after_reconciliation NO disponible")
                        
                except Exception as e:
                    print(f"❌ Error verificando modelos: {e}")
                    
            else:
                print(f"❌ Módulo no está instalado. Estado: {module.state}")
        else:
            print("❌ Módulo setu_send_receipt_by_email no encontrado")
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()