#!/bin/sh
# Every host test in the repo. No ESP-IDF, no board, under a second or two.
# Run before every commit (AGENTS.md).
set -e
cd "$(dirname "$0")"
for t in firmware/components/*/test/run_tests.sh; do
    echo "== $t"
    "$t"
done
echo "== tools/frame.py selftest"
python3 -I tools/frame.py selftest
