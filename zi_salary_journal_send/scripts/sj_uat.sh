#!/usr/bin/env bash
# Accrual UAT on kept clones + live S2S between them.
# Never touches original HRMS / WBL.
#
# Usage:
#   ./scripts/sj_uat.sh           # clone, install, start peers, run checklist, keep clones
#   ./scripts/sj_uat.sh --drop    # same, then drop clones at end
set -euo pipefail

DROP="${1:-}"
ROOT="/odoo"
PGHOST=127.0.0.1
PGPORT=5432
PGUSER=binaryquest
export PGPASSWORD=admin1234

HRMS_SRC=HRMS
WBL_SRC=WBL
HRMS_DUP=HRMS_sj_uat
WBL_DUP=WBL_sj_uat
HRMS_PORT=18099
WBL_PORT=18089
PAYLOAD_DIR=/tmp/sj_uat
mkdir -p "$PAYLOAD_DIR"

psql_bin() { psql -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" "$@"; }

drop_dup() {
  local db="$1"
  psql_bin -d postgres -v ON_ERROR_STOP=1 -c \
    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='${db}' AND pid <> pg_backend_pid();" \
    >/dev/null || true
  psql_bin -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS \"${db}\";"
}

clone_db() {
  local src="$1" dst="$2"
  drop_dup "$dst"
  psql_bin -d postgres -v ON_ERROR_STOP=1 -c \
    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='${src}' AND pid <> pg_backend_pid();" \
    >/dev/null || true
  psql_bin -d postgres -v ON_ERROR_STOP=1 -c \
    "CREATE DATABASE \"${dst}\" WITH TEMPLATE \"${src}\" OWNER ${PGUSER};"
  echo "Cloned ${src} -> ${dst}"
}

kill_port() {
  local port="$1"
  fuser -k "${port}/tcp" 2>/dev/null || true
}

cleanup() {
  kill_port "$HRMS_PORT"
  kill_port "$WBL_PORT"
  if [[ "$DROP" == "--drop" ]]; then
    echo "Dropping UAT clones..."
    drop_dup "$HRMS_DUP"
    drop_dup "$WBL_DUP"
  else
    echo "Keeping ${HRMS_DUP} / ${WBL_DUP} (ports ${HRMS_PORT}/${WBL_PORT} stopped)."
  fi
}
trap cleanup EXIT

echo "== UAT: clone originals =="
# Reuse existing UAT clones when present (faster re-runs).
if psql_bin -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${HRMS_DUP}'" | grep -q 1 \
   && psql_bin -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${WBL_DUP}'" | grep -q 1; then
  echo "Reusing ${HRMS_DUP} / ${WBL_DUP}"
else
  clone_db "$HRMS_SRC" "$HRMS_DUP"
  clone_db "$WBL_SRC" "$WBL_DUP"
  NEED_INSTALL=1
fi

if [[ "${NEED_INSTALL:-}" == "1" ]] || [[ "${FORCE_INSTALL:-}" == "1" ]]; then
  echo "== UAT: install modules =="
  /odoo/env310/bin/python /odoo/odoo-18/odoo-bin \
    --config=/odoo/confs/abm-hrms.conf \
    -d "$HRMS_DUP" \
    -i zi_salary_journal_send \
    --stop-after-init \
    --http-port=18991 \
    --log-level=warn

  /odoo/env38/bin/python /odoo/odoo-13/odoo-bin \
    --config=/odoo/confs/wbl-conf.conf \
    -d "$WBL_DUP" \
    -i zi_salary_journal_receive \
    --stop-after-init \
    --http-port=18981 \
    --workers=0 \
    --log-level=warn
else
  echo "== UAT: modules already installed (set FORCE_INSTALL=1 to reinstall) =="
fi

echo "== UAT: start WBL peer on :${WBL_PORT} =="
kill_port "$WBL_PORT"
# Force workers=0 so the shell keeps the HTTP PID (conf defaults to workers=2).
/odoo/env38/bin/python /odoo/odoo-13/odoo-bin \
  --config=/odoo/confs/wbl-conf.conf \
  -d "$WBL_DUP" \
  --http-port="$WBL_PORT" \
  --workers=0 \
  --max-cron-threads=0 \
  --log-level=warn \
  >"$PAYLOAD_DIR/wbl.log" 2>&1 &
WBL_PID=$!

# Wait until WBL answers (do not rely on PID — jobrunner may re-parent).
for i in $(seq 1 90); do
  if curl -sf -o /dev/null "http://127.0.0.1:${WBL_PORT}/web/login"; then
    echo "WBL up on :${WBL_PORT}"
    break
  fi
  sleep 1
  if [[ "$i" -eq 90 ]]; then
    echo "WBL did not start" >&2
    tail -80 "$PAYLOAD_DIR/wbl.log" >&2
    exit 1
  fi
done

echo "== UAT: run checklist =="
PYTHONPATH="/odoo/odoo-18:${PYTHONPATH:-}" /odoo/env310/bin/python \
  /odoo/custom/18.0/abm-hrms/zi_salary_journal_send/scripts/sj_uat_run.py \
  "$HRMS_DUP" "$WBL_DUP" "$WBL_PORT"

echo "== UAT finished =="
