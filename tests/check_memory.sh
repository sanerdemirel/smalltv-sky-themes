#!/bin/sh
# The host heap numbers of sky packages, with the theme memory test of smalltv-mod (tests/theme/test_memory.cpp): what the
# engine adds when it builds the theme (against its estimate), and whether the check before the build lets the package through
# when the heap is at the low end. The numbers follow the device's sizes (32-bit, 8-byte double) but are not a measurement on
# a device.
#   SMALLTV_MOD=/path/to/smalltv-mod sh tests/check_memory.sh packages/sky-hills.stheme packages/sky-city.stheme
# SMALLTV_MOD                    the checkout of smalltv-mod (it needs the --estimate and --accepted modes of the test)
# SMALLTV_THEME_MAX_LAYERS       the layer limit the test is built for (default 40)
# SMALLTV_ARDUINOJSON_INCLUDE    the src folder of ArduinoJson (default: the one in the .pio/libdeps of smalltv-mod)
# It needs a C++ compiler that builds 32-bit programs (g++-multilib). Prints, per package, an "adds ... predicted ... over N B"
# line and a "free at the check ... accepted" line, then "memory done".
set -eu
[ $# -gt 0 ] || { echo "usage: check_memory.sh package.stheme..."; exit 2; }
[ -n "${SMALLTV_MOD:-}" ] || { echo "check_memory.sh: set SMALLTV_MOD to a checkout of smalltv-mod"; exit 2; }
mod=$SMALLTV_MOD
layers=${SMALLTV_THEME_MAX_LAYERS:-40}
json=${SMALLTV_ARDUINOJSON_INCLUDE:-$mod/.pio/libdeps/smalltv_esp32_8mb/ArduinoJson/src}
here=$(pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
# The packages are given relative to the folder the script was started in.
packages=""
for p in "$@"; do
  case "$p" in /*) packages="$packages $p" ;; *) packages="$packages $here/$p" ;; esac
done
cd "$mod"
c++ -m32 -malign-double -DSMALLTV_DEVICE_LAYOUT -DTHEME_MAX_LAYERS="$layers" -DEXPECTED_MAX_LAYERS="$layers" -std=c++11 -O0 -g -Wall -Wextra -Werror \
  -Isrc/features/theme -I"$json" -Wl,--wrap=malloc,--wrap=free,--wrap=realloc \
  tests/theme/test_memory.cpp src/features/theme/ThemePackage.cpp src/features/theme/ThemeEngine.cpp -o "$tmp/memory-test"
for p in $packages; do
  echo "== $p"
  "$tmp/memory-test" --estimate "$p"
  "$tmp/memory-test" --accepted "$p"
done
echo "memory done"
