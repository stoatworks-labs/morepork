#!/bin/sh
# Host tests for the timer engine: rounding at zero, thresholds, pause and
# jog, count up. ESP-IDF-free, so the arithmetic a presenter reads off the
# display is pinned down without a board.
set -e
cd "$(dirname "$0")"
CC=${CC:-/usr/bin/clang}
"$CC" -std=c99 -Wall -Wextra -Werror -I../include -I../../i2frame/include \
      ../countdown.c test_countdown.c -o /tmp/countdown_test_countdown
exec /tmp/countdown_test_countdown
