#!/usr/bin/env bash
# Runs the full datadrift demo. Safe to re-run; artifacts land in this
# directory and are gitignored.
cd "$(dirname "$0")"
rm -rf .datadrift datadrift-report

echo "── Step 1: scan the clean week-1 delivery ─────────────────────"
datadrift scan orders_week1.csv
echo "(exit $?)"
echo

echo "── Step 2: save it as the baseline ────────────────────────────"
datadrift baseline orders_week1.csv --force
echo

echo "── Step 3: check the week-2 delivery against it ───────────────"
datadrift check orders_week2.csv
status=$?
echo "(exit $status — 2 means critical drift: block the load)"
echo
echo "Open datadrift-report/report.html for the human-readable version."
exit 0
