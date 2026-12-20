#!/bin/sh
# All checks of the sky themes.
#   SMALLTV_MOD=/path/to/smalltv-mod sh tests/run.sh [py|cpp|memory|all]
#
# py      the Python checks. They need Pillow (pip install -r requirements.txt) and git (test_gitignore.py). The ones that use the
#         packer, the renderer or its font tool also need SMALLTV_MOD; they are skipped, and said so, without it.
# cpp     the logic test (test_logic_sky.cpp) built with the firmware's own theme engine of smalltv-mod, at the layer limit of the
#         firmware (40), once with doubles and once with floats as the device has them.
# memory  the heap check of the two packages in packages/ (check_memory.sh; it needs a compiler that can build 32-bit programs)
# all     the three (the default)
#
# SMALLTV_MOD names a checkout of smalltv-mod at v3.19.0 or later: the 40-layer limit and the device location in a data URL (a source with
# "location": true may use {lat} and {lon}; the packages of this repository need both). SMALLTV_MOD_NO_LOCATION may name a
# checkout from before that feature (v3.18.0, the last release without it; CI uses it): test_build then also checks that it refuses the package that takes
# its place from the TV and accepts a package with a place written in. The host tools of smalltv-mod include two libraries:
# SMALLTV_ARDUINOJSON_INCLUDE names the src folder of ArduinoJson and SMALLTV_GFX_INCLUDE the src folder of GFX Library for
# Arduino (TECHNICAL.md, "Build it yourself", fetches both). Without them the tools look in the .pio/libdeps of smalltv-mod.
# The tests build only in temporary folders.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
top=$(dirname "$here")
mode=${1:-all}
mod=${SMALLTV_MOD:-}
cd "$top"

if [ "$mode" = py ] || [ "$mode" = all ]; then
  python3 -c 'import PIL' 2>/dev/null || { echo "run.sh: Pillow is missing (pip install Pillow)"; exit 1; }
  for t in test_privacy test_gitignore test_defaults test_readme test_reference test_lights test_toplight test_fog test_halved; do
    echo "== $t"
    python3 -W ignore "tests/$t.py"
  done
  echo "== test_theme (sky-hills, sky-city)"
  python3 -W ignore tests/test_theme.py sky-hills sky-city
  if [ -n "$mod" ]; then
    echo "== test_art"
    python3 -W ignore tests/test_art.py sky-hills sky-city
    echo "== test_fit"
    python3 -W ignore tests/test_fit.py sky-hills sky-city
    echo "== test_device_place"
    python3 -W ignore tests/test_device_place.py
    echo "== test_build"
    python3 -W ignore tests/test_build.py
  else
    echo "SKIPPED test_art, test_fit, test_device_place and test_build: they need SMALLTV_MOD"
  fi
fi

if [ "$mode" = cpp ] || [ "$mode" = all ]; then
  [ -n "$mod" ] || { echo "run.sh: the C++ test needs SMALLTV_MOD"; exit 1; }
  json=${SMALLTV_ARDUINOJSON_INCLUDE:-$mod/.pio/libdeps/smalltv_esp32_8mb/ArduinoJson/src}
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  cd "$mod"
  flags="-DTHEME_MAX_LAYERS=40 -std=c++11 -Wall -Wextra -Werror -Wno-missing-field-initializers -Isrc/features/theme -I$json"
  c++ $flags -c src/features/theme/ThemeEngine.cpp -o "$tmp/engine.o"
  c++ $flags "$top/tests/test_logic_sky.cpp" "$tmp/engine.o" -o "$tmp/logic"
  c++ $flags -DARDUINOJSON_USE_DOUBLE=0 -c src/features/theme/ThemeEngine.cpp -o "$tmp/engine-float.o"
  c++ $flags -DARDUINOJSON_USE_DOUBLE=0 "$top/tests/test_logic_sky.cpp" "$tmp/engine-float.o" -o "$tmp/logic-float"
  # The sun numbers follow layout.TOP_LIGHT, the showers layout.SHOWERS_SUN_PEEK; the test also reads them from the folder
  # and fails when the folder was built the other way.
  sun=$(python3 -c "import sys; sys.path.insert(0, '$top/generator'); import layout; print('top' if layout.TOP_LIGHT else 'ground')")
  showers=$(python3 -c "import sys; sys.path.insert(0, '$top/generator'); import layout; print('peek' if layout.SHOWERS_SUN_PEEK else 'plain')")
  echo "sun mode: $sun"
  echo "showers: $showers"
  for theme in sky-hills sky-city; do
    echo "logic test: $theme"
    "$tmp/logic" "$top/$theme/theme.json" "$sun" "$showers"
    echo "float build:"
    "$tmp/logic-float" "$top/$theme/theme.json" "$sun" "$showers"
  done
  cd "$top"
fi

if [ "$mode" = memory ] || [ "$mode" = all ]; then
  sh tests/check_memory.sh packages/sky-hills.stheme packages/sky-city.stheme
fi
echo "sky tests done ($mode)"
