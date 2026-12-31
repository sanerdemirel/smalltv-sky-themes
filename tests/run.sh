#!/bin/sh
# All checks of the sky themes.
#   SMALLTV_MOD=/path/to/smalltv-mod sh tests/run.sh [py|cpp|memory|web|all]
#
# py      the Python checks. They need Pillow (pip install -r requirements.txt) and git (test_gitignore.py). The ones that use the
#         packer, the renderer or its font tool also need SMALLTV_MOD; they are skipped, and said so, without it.
# cpp     the logic test (test_logic_sky.cpp) built with the firmware's own theme engine of smalltv-mod, at the layer limit of the
#         firmware (40), once with doubles and once with floats as the device has them.
# memory  the heap check of the four packages with °C and mm: the two in packages/ and the two 12-hour ones, built for it
#         (check_memory.sh; it needs a compiler that can build 32-bit programs)
# web     the website: the folder that generator/website.py makes (test_website.py), the module that puts a file together
#         (web/test_assemble.mjs, needs Node 22.12 or newer) and the page in a browser (web/test_page.cjs, needs Playwright
#         and its Chromium: `cd tests/web && npm ci && npx playwright install chromium`; BROWSER=firefox or webkit for
#         another one). All of it needs SMALLTV_MOD. SKY_SITE may name a website folder made before: then that folder is
#         tested and not written to (CI publishes it after the tests); else one is made in a temporary folder.
#         What is missing is said with a SKIPPED line. In CI (CI=true) a skip is a failure. SKY_NODE names another Node program.
# all     the four (the default)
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
tmp=''
memtmp=''
webtmp=''
trap 'rm -rf "$tmp" "$memtmp" "$webtmp"' EXIT

# A test of the website that cannot run: said, and in CI the end.
skip() {
  echo "SKIPPED $*"
  if [ "${CI:-}" = true ]; then echo "run.sh: in CI no test of the website may be skipped"; exit 1; fi
}
cd "$top"

if [ "$mode" = py ] || [ "$mode" = all ]; then
  python3 -c 'import PIL' 2>/dev/null || { echo "run.sh: Pillow is missing (pip install Pillow)"; exit 1; }
  for t in test_privacy test_gitignore test_run_sh test_workflow test_defaults test_readme test_reference test_lights test_toplight test_fog test_halved test_units; do
    echo "== $t"
    python3 -W ignore "tests/$t.py"
  done
  echo "== test_theme (sky-hills, sky-city)"
  python3 -W ignore tests/test_theme.py sky-hills sky-city
  if [ -n "$mod" ]; then
    echo "== test_clock_font"
    python3 -W ignore tests/test_clock_font.py
    echo "== test_art"
    python3 -W ignore tests/test_art.py sky-hills sky-city
    echo "== test_fit"
    python3 -W ignore tests/test_fit.py sky-hills sky-city
    echo "== test_fit12"
    python3 -W ignore tests/test_fit12.py
    echo "== test_fit_units"
    python3 -W ignore tests/test_fit_units.py
    echo "== test_device_place"
    python3 -W ignore tests/test_device_place.py
    echo "== test_build"
    python3 -W ignore tests/test_build.py
    echo "== test_clock12"
    python3 -W ignore tests/test_clock12.py
    echo "== test_kinds"
    python3 -W ignore tests/test_kinds.py
  else
    echo "SKIPPED test_clock_font, test_art, test_fit, test_fit12, test_fit_units, test_device_place, test_build, test_clock12 and test_kinds: they need SMALLTV_MOD"
  fi
fi

if [ "$mode" = cpp ] || [ "$mode" = all ]; then
  [ -n "$mod" ] || { echo "run.sh: the C++ test needs SMALLTV_MOD"; exit 1; }
  json=${SMALLTV_ARDUINOJSON_INCLUDE:-$mod/.pio/libdeps/smalltv_esp32_8mb/ArduinoJson/src}
  tmp=$(mktemp -d)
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
  # The 12-hour packages have no source folder: their manifests are made here, and the engine says what the time reads and
  # which of the two time layers it draws (with floats too: the rule compares the fetched high as the device does).
  c++ $flags "$top/tests/test_time12.cpp" "$tmp/engine.o" -o "$tmp/time12"
  c++ $flags -DARDUINOJSON_USE_DOUBLE=0 "$top/tests/test_time12.cpp" "$tmp/engine-float.o" -o "$tmp/time12-float"
  for variant in hills city; do
    python3 -W ignore -c "import sys; sys.path.insert(0, '$top/generator'); import make_assets; make_assets.make('$variant', '$tmp/sky-$variant-12h', clock=12)"
    echo "12-hour time: sky-$variant"
    "$tmp/time12" "$tmp/sky-$variant-12h/theme.json"
    echo "float build:"
    "$tmp/time12-float" "$tmp/sky-$variant-12h/theme.json"
  done
  # The kinds with other units (°F, inch) have no source folder either: all kinds of both themes are made here. The engine
  # says which source each text is read from and when the wipe over stale data shows (test_units.cpp), and the URLs are
  # filled in as the firmware fills them (test_location_url.cpp).
  c++ $flags "$top/tests/test_units.cpp" "$tmp/engine.o" -o "$tmp/units"
  c++ $flags -DARDUINOJSON_USE_DOUBLE=0 "$top/tests/test_units.cpp" "$tmp/engine-float.o" -o "$tmp/units-float"
  c++ $flags "$top/tests/test_location_url.cpp" "$tmp/engine.o" -o "$tmp/location"
  python3 -W ignore - "$top/generator" "$tmp/kinds" > "$tmp/kinds.txt" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
import make_assets
import theme_json
for variant in ('hills', 'city'):
    for clock, temperature, rain in theme_json.kinds():
        kind = theme_json.file_stem(variant, clock, temperature, rain)
        make_assets.make(variant, f'{sys.argv[2]}/{kind}', clock=clock, temperature=temperature, rain=rain)
        print(kind, theme_json.file_stem(variant, clock), temperature, rain)
EOF
  [ "$(wc -l < "$tmp/kinds.txt")" -eq 16 ] || { echo "run.sh: expected 16 kinds"; exit 1; }
  while read -r kind standard temperature rain; do
    echo "units: $kind"
    "$tmp/units" "$tmp/kinds/$kind/theme.json" "$tmp/kinds/$standard/theme.json" "$temperature" "$rain" "$top/tests/replies"
    echo "float build:"
    "$tmp/units-float" "$tmp/kinds/$kind/theme.json" "$tmp/kinds/$standard/theme.json" "$temperature" "$rain" "$top/tests/replies"
    "$tmp/location" "$tmp/kinds/$kind/theme.json" > "$tmp/location.txt" || { grep FAIL "$tmp/location.txt"; exit 1; }
    tail -n 1 "$tmp/location.txt"
    case "$kind" in
      *-12h-*)      # which of the two time layers is drawn, on the kind's own high (°F: also from 100 up)
        hot=""; [ "$temperature" = fahrenheit ] && hot=fahrenheit
        "$tmp/time12" "$tmp/kinds/$kind/theme.json" $hot
        echo "float build:"
        "$tmp/time12-float" "$tmp/kinds/$kind/theme.json" $hot ;;
    esac
  done < "$tmp/kinds.txt"
  cd "$top"
fi

if [ "$mode" = memory ] || [ "$mode" = all ]; then
  [ -n "$mod" ] || { echo "run.sh: the memory check needs SMALLTV_MOD"; exit 1; }
  # The 12-hour packages are not kept in packages/: they are built for the check, in a temporary folder.
  memtmp=$(mktemp -d)
  python3 -W ignore generator/build.py --clock 12 --out "$memtmp" > /dev/null
  sh tests/check_memory.sh packages/sky-hills.stheme packages/sky-city.stheme \
    "$memtmp/packages/sky-hills-12h.stheme" "$memtmp/packages/sky-city-12h.stheme"
fi

if [ "$mode" = web ] || [ "$mode" = all ]; then
  if [ -z "$mod" ]; then
    skip "test_website, test_assemble and test_page: they need SMALLTV_MOD"
  else
    webtmp=$(mktemp -d)
    if [ -n "${SKY_SITE:-}" ]; then
      site=$(cd "$SKY_SITE" && pwd)
    else
      site=$webtmp/site
      python3 -W ignore generator/website.py --out "$site"
    fi
    echo "== test_website"
    SKY_SITE=$site python3 -W ignore tests/test_website.py
    node=${SKY_NODE:-node}
    if ! command -v "$node" > /dev/null; then
      skip "test_assemble and test_page: they need Node"
    else
      python3 -W ignore generator/build.py --all-kinds --out "$webtmp/kinds" > /dev/null
      echo "== test_assemble"
      SKY_SITE=$site SKY_KINDS=$webtmp/kinds "$node" --test tests/web/test_assemble.mjs
      if ( cd tests/web && "$node" -e "require('playwright')[process.env.BROWSER || 'chromium'].launch()
             .then((b) => b.close()).catch((e) => { console.log(String(e.message).split('\n')[0]); process.exit(1); })" ); then
        echo "== test_page"
        SKY_SITE=$site SKY_KINDS=$webtmp/kinds "$node" --test tests/web/test_page.cjs
      else
        skip "test_page: it needs Playwright and its browser (cd tests/web && npm ci && npx playwright install chromium)"
      fi
    fi
  fi
fi
echo "sky tests done ($mode)"
