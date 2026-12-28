#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
mkdir -p "$BACKUP_DIR"

pg_dump "${DATABASE_URL:?Set DATABASE_URL}" | gzip > "${BACKUP_DIR}/solarcare_pro_${TIMESTAMP}.sql.gz"
find "$BACKUP_DIR" -name "solarcare_pro_*.sql.gz" -mtime +30 -delete
echo "Backup saved to ${BACKUP_DIR}/solarcare_pro_${TIMESTAMP}.sql.gz"
