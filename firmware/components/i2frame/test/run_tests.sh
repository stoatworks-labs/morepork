#!/bin/sh
# Host tests for the display frame: the worked frames in docs/PROTOCOL.md, the
# clamp, the refusal of every undocumented state byte, and receive framing.
# This is the code that decides what reaches a display, so it is tested
# without one.
set -e
cd "$(dirname "$0")"
CC=${CC:-/usr/bin/clang}
"$CC" -std=c99 -Wall -Wextra -Werror -I../include ../i2frame.c test_i2frame.c \
      -o /tmp/countdown_test_i2frame
exec /tmp/countdown_test_i2frame
