#!/bin/sh
# Host tests for views: time of day, mirrored frames (and the bad ones that
# must not be forwarded), the identify spell-out, flash and send cadence.
set -e
cd "$(dirname "$0")"
CC=${CC:-/usr/bin/clang}
"$CC" -std=c99 -Wall -Wextra -Werror -I../include -I../../i2frame/include \
      -I../../countdown/include ../view.c ../../i2frame/i2frame.c \
      ../../countdown/countdown.c test_view.c -o /tmp/countdown_test_view
exec /tmp/countdown_test_view
