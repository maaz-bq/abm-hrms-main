#!/usr/bin/env bash
# Clone HRMS (+ optional WBL), install/test a module, then drop clones.
# Never touches original HRMS / WBL databases.
#
# Usage:
#   ./scripts/sj_phase_test.sh p1
#   ./scripts/sj_phase_test.sh p1 --keep   # keep clones for debugging
set -euo pipefail

PHASE="${1:-p1}"
KEEP="${2:-}"
ROOT="/odoo"
PGHOST=127.0.0.1
PGPORT=5432
PGUSER=binaryquest
export PGPASSWORD=admin1234

HRMS_SRC=HRMS
WBL_SRC=WBL
HRMS_DUP="HRMS_sj_${PHASE}"
WBL_DUP="WBL_sj_${PHASE}"

psql_bin() { psql -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" "$@"; }

echo "== Phase ${PHASE}: ensure originals exist (read-only check) =="
psql_bin -d postgres -v ON_ERROR_STOP=1 -c \
  "SELECT datname FROM pg_database WHERE datname IN ('${HRMS_SRC}','${WBL_SRC}') ORDER BY 1;"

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
  # Prefer TEMPLATE clone (fast). Requires no active connections on src.
  psql_bin -d postgres -v ON_ERROR_STOP=1 -c \
    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='${src}' AND pid <> pg_backend_pid();" \
    >/dev/null || true
  psql_bin -d postgres -v ON_ERROR_STOP=1 -c \
    "CREATE DATABASE \"${dst}\" WITH TEMPLATE \"${src}\" OWNER ${PGUSER};"
  echo "Cloned ${src} -> ${dst}"
}

cleanup() {
  if [[ "$KEEP" == "--keep" ]]; then
    echo "Keeping ${HRMS_DUP} / ${WBL_DUP}"
    return
  fi
  echo "Dropping clones..."
  drop_dup "$HRMS_DUP"
  drop_dup "$WBL_DUP"
}
trap cleanup EXIT

case "$PHASE" in
  p1)
    clone_db "$HRMS_SRC" "$HRMS_DUP"
    echo "== Install + unit tests zi_salary_journal_send on ${HRMS_DUP} =="
    /odoo/env310/bin/python /odoo/odoo-18/odoo-bin \
      --config=/odoo/confs/abm-hrms.conf \
      -d "$HRMS_DUP" \
      -i zi_salary_journal_send \
      --test-enable \
      --test-tags=/zi_salary_journal_send \
      --stop-after-init \
      --http-port=18999 \
      --log-level=test
    ;;
  p2)
    clone_db "$WBL_SRC" "$WBL_DUP"
    echo "== Install + unit tests zi_salary_journal_receive on ${WBL_DUP} =="
    /odoo/env38/bin/python /odoo/odoo-13/odoo-bin \
      --config=/odoo/confs/wbl-conf.conf \
      -d "$WBL_DUP" \
      -i zi_salary_journal_receive \
      --test-enable \
      --test-tags=/zi_salary_journal_receive \
      --stop-after-init \
      --http-port=18089 \
      --workers=0 \
      --log-level=test
    ;;
  p3|p4)
    # P3 slice builder + P4 wizard/history share the send module tests.
    clone_db "$HRMS_SRC" "$HRMS_DUP"
    echo "== Install + unit tests zi_salary_journal_send (P3/P4) on ${HRMS_DUP} =="
    /odoo/env310/bin/python /odoo/odoo-18/odoo-bin \
      --config=/odoo/confs/abm-hrms.conf \
      -d "$HRMS_DUP" \
      -i zi_salary_journal_send \
      --test-enable \
      --test-tags=/zi_salary_journal_send \
      --stop-after-init \
      --http-port=18999 \
      --log-level=test
    ;;
  p5)
    clone_db "$HRMS_SRC" "$HRMS_DUP"
    clone_db "$WBL_SRC" "$WBL_DUP"
    echo "== P5 smoke: install send on HRMS + receive on WBL =="
    /odoo/env310/bin/python /odoo/odoo-18/odoo-bin \
      --config=/odoo/confs/abm-hrms.conf \
      -d "$HRMS_DUP" \
      -i zi_salary_journal_send \
      --stop-after-init \
      --http-port=18999 \
      --log-level=warn
    /odoo/env38/bin/python /odoo/odoo-13/odoo-bin \
      --config=/odoo/confs/wbl-conf.conf \
      -d "$WBL_DUP" \
      -i zi_salary_journal_receive \
      --stop-after-init \
      --http-port=18089 \
      --workers=0 \
      --log-level=warn
    PAYLOAD="/tmp/sj_p5_payload_${PHASE}.json"
    echo "== P5 smoke: build slice on ${HRMS_DUP} =="
    PYTHONPATH="/odoo/odoo-18:${PYTHONPATH:-}" /odoo/env310/bin/python \
      /odoo/custom/18.0/abm-hrms/zi_salary_journal_send/scripts/sj_p5_smoke.py \
      build "$HRMS_DUP" "$PAYLOAD"
    echo "== P5 smoke: apply slice on ${WBL_DUP} =="
    PYTHONPATH="/odoo/odoo-13:${PYTHONPATH:-}" /odoo/env38/bin/python \
      /odoo/custom/18.0/abm-hrms/zi_salary_journal_send/scripts/sj_p5_smoke.py \
      apply "$WBL_DUP" "$PAYLOAD"
    ;;
  *)
    echo "Unknown phase: $PHASE" >&2
    exit 1
    ;;
esac

echo "== Phase ${PHASE} tests finished =="
