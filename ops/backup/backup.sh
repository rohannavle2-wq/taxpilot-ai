#!/usr/bin/env bash
# TaxPilot AI — nightly PostgreSQL backup with 7-daily + 4-weekly retention.
#
# Install (on the database host):
#   sudo cp backup.sh /usr/local/bin/taxpilot-backup
#   sudo chmod 0750 /usr/local/bin/taxpilot-backup
#   sudo mkdir -p /var/backups/taxpilot && sudo chown postgres:postgres /var/backups/taxpilot
#   # 02:15 every night
#   echo "15 2 * * * postgres /usr/local/bin/taxpilot-backup >> /var/log/taxpilot-backup.log 2>&1" \
#     | sudo tee /etc/cron.d/taxpilot-backup
#
# The dump is custom-format (-Fc), which pg_restore can read selectively and
# which compresses on the fly. It is verified with `pg_restore -l` immediately:
# a backup that cannot be listed is a failed backup and exits non-zero so cron
# (or your monitoring) sees it.
set -Eeuo pipefail

PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-5432}"
PGDATABASE="${PGDATABASE:-taxpilot}"
PGUSER="${PGUSER:-taxpilot}"
export PGHOST PGPORT PGDATABASE PGUSER
export PGPASSWORD="${PGPASSWORD:?set PGPASSWORD or use a .pgpass file}"

BACKUP_DIR="${BACKUP_DIR:-/var/backups/taxpilot}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DAILY_DIR="${BACKUP_DIR}/daily"
WEEKLY_DIR="${BACKUP_DIR}/weekly"
FILE="${DAILY_DIR}/${PGDATABASE}-${STAMP}.dump"

mkdir -p "$DAILY_DIR" "$WEEKLY_DIR"

echo "[$(date -u +%FT%TZ)] dumping ${PGDATABASE} to ${FILE}"
pg_dump --format=custom --compress=6 --no-owner --no-privileges --file="$FILE"

# Verify the archive is readable before we trust it.
pg_restore --list "$FILE" > /dev/null
SIZE="$(du -h "$FILE" | cut -f1)"
echo "[$(date -u +%FT%TZ)] ok: ${FILE} (${SIZE})"

# Weekly copy on Sundays (UTC), so we keep four full weeks.
if [ "$(date -u +%u)" = "7" ]; then
  cp "$FILE" "${WEEKLY_DIR}/"
  echo "[$(date -u +%FT%TZ)] weekly copy written"
fi

# Retention: keep the newest 7 dailies and 4 weeklies.
find "$DAILY_DIR" -maxdepth 1 -name "${PGDATABASE}-*.dump" -printf '%T@ %p\n' \
  | sort -rn | tail -n +8 | cut -d' ' -f2- | xargs -r rm -f
find "$WEEKLY_DIR" -maxdepth 1 -name "${PGDATABASE}-*.dump" -printf '%T@ %p\n' \
  | sort -rn | tail -n +5 | cut -d' ' -f2- | xargs -r rm -f

echo "[$(date -u +%FT%TZ)] done. dailies=$(ls -1 "$DAILY_DIR" | wc -l) weeklies=$(ls -1 "$WEEKLY_DIR" | wc -l)"
