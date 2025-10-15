#!/usr/bin/env bash
set -euo pipefail

# =========================
# Configuración por defecto
# =========================
DB_HOST="${DB_HOST:-db}"
DB_PORT="${DB_PORT:-5432}"
DB_USER="${DB_USER:-odoo}"
DB_PASSWORD="${DB_PASSWORD:-odoo}"
DB_NAME="${DB_NAME:-odoo}"

DEBUG_MODE="${DEBUG_MODE:-false}"
DEBUG_PORT="${DEBUG_PORT:-5678}"

# Auto-inicializar la BD si está vacía (requiere psql dentro del contenedor)
INIT_IF_EMPTY="${INIT_IF_EMPTY:-true}"

# Args extra para odoo-bin (opcional)
EXTRA_ODOO_ARGS="${EXTRA_ODOO_ARGS:-}"

ODOO_CONF="${ODOO_CONF:-/etc/odoo/odoo.conf}"
ODOO_BIN="${ODOO_BIN:-/mnt/odoo/odoo-bin}"

# =========================
# Funciones auxiliares
# =========================
log() { echo "[$(date +'%Y-%m-%d %H:%M:%S')] $*"; }

wait_for_db() {
  local host="$1" port="$2" tries="${3:-60}" delay="${4:-2}"
  log "Esperando a Postgres en ${host}:${port} (intentos=${tries}, cada ${delay}s)..."
  for ((i=1; i<=tries; i++)); do
    if (exec 3<>"/dev/tcp/${host}/${port}") 2>/dev/null; then
      exec 3>&-
      log "Postgres disponible."
      return 0
    fi
    log "Intento ${i}/${tries}…"
    sleep "${delay}"
  done
  log "ERROR: No se pudo conectar a Postgres en ${host}:${port}."
  return 1
}

has_psql() {
  command -v psql >/dev/null 2>&1
}

db_table_exists() {
  # Devuelve 0 si existe la tabla indicada, 1 si no.
  local table="$1"
  PGPASSWORD="$DB_PASSWORD" psql \
    -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" \
    -tAc "SELECT to_regclass('public.${table}') IS NOT NULL;" | grep -q 't'
}

init_db_if_needed() {
  if [[ "$INIT_IF_EMPTY" != "true" ]]; then
    log "INIT_IF_EMPTY=false → no se intentará inicializar la BD automáticamente."
    return 0
  fi

  if ! has_psql; then
    log "psql no está disponible en la imagen → omitiendo auto-init. (Puedes inicializar con: odoo-bin -i base --stop-after-init)"
    return 0
  fi

  if db_table_exists "ir_module_module"; then
    log "La tabla ir_module_module ya existe → se asume BD inicializada."
    return 0
  fi

  log "Inicializando BD '$DB_NAME' (instalando módulo base, sin datos demo)…"
  python3 "$ODOO_BIN" -c "$ODOO_CONF" -d "$DB_NAME" -i base  --stop-after-init
  log "Inicialización completada."
}

start_normal() {
  log "Iniciando Odoo en modo NORMAL…"
  exec python3 "$ODOO_BIN" -c "$ODOO_CONF" $EXTRA_ODOO_ARGS "$@"
}

start_debug() {
  log "Iniciando Odoo en modo DEPURACIÓN (debugpy ${DEBUG_PORT})… esperando a VS Code para adjuntar."
  exec python3 -m debugpy --listen "0.0.0.0:${DEBUG_PORT}" --wait-for-client \
    "$ODOO_BIN" -c "$ODOO_CONF" $EXTRA_ODOO_ARGS "$@"
}

# =========================
# Flujo principal
# =========================
log "Resumen de entorno:"
log " DB_HOST=${DB_HOST}  DB_PORT=${DB_PORT}  DB_NAME=${DB_NAME}  DB_USER=${DB_USER}"
log " DEBUG_MODE=${DEBUG_MODE}  DEBUG_PORT=${DEBUG_PORT}  INIT_IF_EMPTY=${INIT_IF_EMPTY}"
log " ODOO_CONF=${ODOO_CONF}  ODOO_BIN=${ODOO_BIN}"

wait_for_db "$DB_HOST" "$DB_PORT" 60 2
init_db_if_needed

if [[ "${DEBUG_MODE,,}" == "true" ]]; then
  start_debug "$@"
else
  start_normal "$@"
fi