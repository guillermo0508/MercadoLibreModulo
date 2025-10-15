#!/bin/bash

echo "🚫 Deteniendo contenedores..."
docker compose down -v

echo "🧹 Eliminando volumen de datos..."
docker volume rm odoo18_docker_odoo-db-data || true

echo "🚀 Levantando contenedores..."
docker compose up -d

echo "⏳ Esperando a que Odoo esté listo (timeout 5 min)..."
timeout=$((SECONDS+300))
while ! curl -s http://localhost:8069 -o /dev/null; do
    if [ $SECONDS -gt $timeout ]; then
        echo "⛔ Timeout esperando a Odoo. Revisa los logs con 'docker compose logs odoo'"
        exit 1
    fi
    printf "."
    sleep 2
done

echo ""
echo "✅ Odoo está listo."

echo "🗄️ Creando base de datos con módulos base y localización mexicana..."
docker compose exec odoo odoo --stop-after-init \
    --database=odoo \
    --init=base,l10n_mx,l10n_mx_edi \
    --load-language=es_MX \
    --without-demo=all

echo "📦 Instalando módulos adicionales..."
docker compose exec odoo odoo --stop-after-init \
    --database=odoo \
    --update=account,sale,stock,barcode,point_of_sale,repair,purchase,helpdesk,hr_payroll,hr_attendance,hr_holidays,l10n_mx_edi_extended,l10n_mx_reports \
    --load-language=es_MX \
    --without-demo=all

echo "📁 Copiando certificados de prueba..."
docker compose cp ./certs/csd_eku.key odoo:/etc/odoo/csd_eku.key
docker compose cp ./certs/csd_eku.cer odoo:/etc/odoo/csd_eku.cer

echo "⚙️ Configurando certificados en Odoo..."
docker compose exec odoo odoo shell -d odoo <<EOF
company = env['res.company'].search([], limit=1)
company.l10n_mx_edi_certificate = open('/etc/odoo/csd_eku.cer', 'rb').read().encode('base64')
company.l10n_mx_edi_key = open('/etc/odoo/csd_eku.key', 'rb').read().encode('base64')
company.l10n_mx_edi_password = ''
env.cr.commit()
print("✅ Certificados configurados correctamente.")
EOF

echo "🎉 Proceso de instalación completado."
