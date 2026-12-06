#!/usr/bin/env bash
# TaxPilot AI — restore a backup into a target database and verify it.
#
# Safe by default: it restores into a NEW database (taxpilot_restore_<stamp>)
# and prints row counts, so a drill never touches production. Pass
# --into-existing to overwrite the live database (asks for confirmation).
set -Eeuo pipefail

DUMP_FILE="${1:?usage: restore.sh <dump file> [--into-existing]}"
MODE="${2:-new}"

PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-taxpilot}"
export PGHOST PGPORT PGUSER
export PGPASSWORD="${PGPASSWORD:?set PGPASSWORD or use a .pgpass file}"

[ -f "$DUMP_FILE" ] || { echo "no such dump: $DUMP_FILE" >&2; exit 1; }

pg_restore --list "$DUMP_FILE" > /dev/null || { echo "dump is not readable" >&2; exit 1; }

if [ "$MODE" = "--into-existing" ]; then
  TARGET="${PGDATABASE:-taxpilot}"
  echo "!! This will OVERWRITE database '${TARGET}'."
  read -r -p "Type the database name to confirm: " CONFIRM
  [ "$CONFIRM" = "$TARGET" ] || { echo "aborted"; exit 1; }
  pg_restore --clean --if-exists --no-owner --no-privileges \
    --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" --dbname="$TARGET" "$DUMP_FILE"
else
  TARGET="taxpilot_restore_$(date -u +%Y%m%d%H%M%S)"
  echo "restoring into fresh database ${TARGET}"
  createdb --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" "$TARGET" 2>/dev/null \
    || psql -d postgres -c "CREATE DATABASE ${TARGET};"
  pg_restore --no-owner --no-privileges \
    --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" --dbname="$TARGET" "$DUMP_FILE"
fi

echo "--- row counts in ${TARGET} ---"
psql -d "$TARGET" -At -c "
  select 'users', count(*) from users
  union all select 'transactions', count(*) from transactions
  union all select 'invoices', count(*) from invoices
  union all select 'invoice_items', count(*) from invoice_items
  union all select 'audit_log', count(*) from audit_log
  union all select 'alembic_version', count(*) from alembic_version;"

echo
echo "Restore verified. Compare these counts with the source database."
[ "$MODE" = "--into-existing" ] || echo "Drop the drill database when done: DROP DATABASE ${TARGET};"
