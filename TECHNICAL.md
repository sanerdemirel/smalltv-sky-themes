# Sky Hills and Sky City: technical details

This is the technical part. To use the themes, read the [README](README.md); this page has the numbers, the limits and the build.

Two weather themes for the **GeekMagic SmallTV** running [smalltv-mod](https://github.com/giovi321/smalltv-mod). The sky fills the top of the screen and follows the light and the weather. A dark strip at the bottom carries the text: **Sky Hills** has hills, **Sky City** a city skyline. Both come from one generator.

![Sky Hills: the weather states by day and by night](pictures/sky-hills/weather-grid.png)

![Sky City: the weather states by day and by night](pictures/sky-city/weather-grid.png)

The pictures are drawn by the firmware's own renderer from the packages, with made-up weather values.

## What the screen shows

- **The sky.** Its colour follows the light (Open-Meteo `terrestrial_radiation`, the sunlight at the top of the atmosphere): dawn, day and dusk. By night it is dark, with twinkling stars and a moon in its phase of the day (the firmware's `time.moon`, no network needed).
- **The sun** climbs and sinks with the same light value.
- **Weather.** Clear, mainly clear, partly cloudy, overcast, fog, drizzle, rain, snow, showers and thunderstorms (weather codes 0 to 99). Rain has three strengths (drizzle, rain, heavy rain) and snow has two (light and heavy). Few clouds and partly cloudy clouds drift across the sky once a minute, from right to left; the big cloud of overcast, rain, snow and thunder stands still.
- **Lit windows (Sky City).** At night 38 of its 75 windows are lit, in three warm tones and a few cool white ones, always calmer than the amber of the temperature and never near the text. They are a layer of their own, `windows`, shown only while Open-Meteo says it is night (`w.day` is 0). By day, and until the first weather has arrived, the windows stay dark.
- **Fog** is drawn in front of the strip. When the weather model says the middle cloud layer covers less than half of the sky, the sun or the moon still shines through the fog. Otherwise the sky turns grey. Showers follow the same rule: blue sky with little middle cloud, grey sky with a lot (the sun or the moon peeks over the grey).
- **Wind.** Pale streaks cross the sky above 19.5 km/h and move faster from 39 km/h. The pines (hills) or the antennas (city) sway, and the windsock (hills) or the flag (city) flies.
- **Text** on the strip, in the font Arvo Bold: the time, the date with the week number, the temperature, the day's high and low, and the rain in mm. The generator can also make °F and inch: see [Other units](#other-units-f-and-inch).
- **12-hour clock.** Each theme has a second package, `sky-hills-12h` or `sky-city-12h`, whose time reads for example `10:08 AM`, with AM and PM small and raised. While the day's high is -10 or lower, AM/PM is a little smaller, so that it does not touch the high and low.
- **A stale-data marker.** If no weather fetch has worked for 30 minutes, a soft bar sweeps over the strip. It also shows from the start until the first fetch has worked. The firmware counts the age of the data in minutes. With a fetch every 10 minutes, 30 minutes are three fetches in a row that did not work.

The seven scenes in the pictures are: `partly-cloudy-day`, `clear-night`, `rain`, `snow`, `thunder`, `fog` and `windy-day`. Each is an animated GIF in `pictures/sky-hills/` and `pictures/sky-city/`; the [README](README.md) shows four of them.

## Requirements

- **Firmware:** smalltv-mod **3.19.0** or later for the packages in `packages/`, because they take the place from the TV's own location setting (a data source with `"location": true`). An older firmware refuses them with `data[0].location: unknown field`. A package with a place written in (see [Older firmware](#older-firmware-a-place-of-your-own)) runs from **3.17.0** on, the first release that allows **40 layers** by default: Sky Hills has 35 layers and Sky City has 36. The 12-hour packages have one layer more each. The lean ESP8266 image (`smalltv_lean`) has no theme engine and cannot run them.
- **Storage:** free room on the TV for one package of about half a megabyte (see [Memory and storage](#memory-and-storage)).
- **Network:** the TV must reach `api.open-meteo.com` over plain `http://`. No account and no key.
- **Location and timezone:** both set on the TV's web page (see [Set your place](#set-your-place)).
- **To install:** a browser. Python and a compiler are needed only to [build the packages yourself](#build-it-yourself).

## Install or update a theme

The install steps are in the [README](README.md#install). The first way to get a file is [the download page](#the-download-page). Both themes are also on GitHub at https://github.com/sanerdemirel/smalltv-sky-themes. The packages with °C and mm are `sky-hills.stheme` and `sky-city.stheme` with a 24-hour clock, and `sky-hills-12h.stheme` and `sky-city-12h.stheme` with a 12-hour clock. The first two are also in `packages/` (open the file on GitHub, then **Download raw file**); all four are files of the Releases page. Take one of them only: the TV does not have room for two.

The web page of the TV is `http://` and the address of the TV on your network, which your router shows. The theme stays after a restart.

**Update a theme.** A new version of a theme has the same ID as the old one (`sky-hills` or `sky-city`; a package with a place of your own has the same ID, and so has the package with the other clock), and the TV installs an ID only once. So a change of the clock is made in the same way as an update. An install of an ID that is there ends with `Theme ID already installed; remove it or use a new ID`. So remove the old package first. A theme that is selected cannot be removed: the TV says `Switch away from theme mode or untick it in the carousel before removing this theme`, so choose another clock first. The old and the new package do not fit together in the storage either. Both the removal and the install switch the tick for the location off, with the same host or with other ones, so the box is ticked again after every install. A factory reset switches it off too.

## The download page

https://sanerdemirel.github.io/smalltv-sky-themes/ lets a visitor pick the theme, the clock, °C or °F and mm or inch, shows a picture of that choice and gives the finished `.stheme` file, one of 16. It cannot put the file on the TV: a secure page may not talk to the TV's plain `http://` page, so the file is installed there by hand.

**How a file is put together.** The page holds only the two standard packages (24-hour clock, °C, mm). Between the 8 kinds of a theme only `theme.json` and the fonts of the time differ, so for the other 14 kinds it holds just those files, and `web/assemble.mjs` puts them into the standard package in the visitor's browser. The result is byte for byte what `generator/build.py` makes. Before the file is offered, its size and SHA-256 are compared with a list that is made with the page. If a part is missing or does not fit, there is a message and no file. Every file but `index.html` has a hash of its content in its path, so a browser's cache never mixes two versions: after an update an old page asks for paths that are gone and says to reload it.

The page loads nothing from another host (its content security policy says so), asks for no location, stores nothing and sets no cookies. The hosting is GitHub Pages, which has its own logs. Without JavaScript it offers the two standard files. The 16 preview pictures are drawn by the firmware's own renderer with one made-up weather.

**Try it on your computer.** With everything that [the build](#build-it-yourself) needs:

```sh
python3 generator/website.py --out out/site
python3 -m http.server -d out/site
```

Then open http://localhost:8000/. The folder must be new or empty. The same input gives the same bytes. Use `localhost`: on another plain `http://` address a browser cannot compute the SHA-256, and the page offers no file.

**Publishing.** `.github/workflows/tests.yml` makes the folder once, runs the tests on it and, only for a push to `main` whose tests passed, publishes exactly that folder to GitHub Pages. In the repository, **Settings**, **Pages**, **Source** must be **GitHub Actions**.

## Set your place

The place comes from the TV, so nothing in the package has to change.

1. On the TV's web page open **Clock & night mode**, fill in **Device location** (latitude and longitude, or search for a place) and save. The TV's sun dimming and its radars use the same location. Set the timezone there too: the clock on the screen uses the TV's own timezone setting, not the `timezone=auto` of the data URLs.
2. In the theme list (**Display → Theme clocks**) choose the theme and tick **Send the device location to api.open-meteo.com**. The box is off after every install of the theme, so you tick it once for each install.

At each fetch the firmware puts the location into the two data URLs, with 2 decimals (about 1 km), for example `51.50` or `-33.75`. Only the text in the URL is rounded: the saved setting is not rounded. The URLs are under [Weather data and privacy](#weather-data-and-privacy).

## When the weather appears

The weather appears after the first fetch, a few seconds after the theme starts, when the location is set and the box is ticked. The weather is fetched every 10 minutes, the day's high and low every hour (in a kind with [°F or inch](#other-units-f-and-inch) both every 10 minutes). Until the first fetch has worked the sky is yellow and a soft bar sweeps over the strip. If that does not go away within a few minutes, check the box, the location and that the TV is online (it must reach `api.open-meteo.com` over `http://`).

**Before you tick the box, or with no location set on the TV,** no request is made, so the TV shows what it shows before any weather has arrived: the sky is yellow, the moon is shown, the text shows `--` for the temperature, `--/--` for the high and low and `--mm` for the rain, and a soft bar keeps sweeping over the strip. The clock, the date and the week are right. The TV's `/api/status` says `noconsent` (the box is not ticked; the box is checked first, so this shows with no location too) or `nolocation` (the box is ticked, no location is set). This is not a failed fetch: the TV looks again every 5 seconds, so the weather arrives within about 5 seconds after you tick the box or set the location, not at the next 10 minutes or hour.

**After a fetch that really failed** (no connection, a reply that is cut off or not JSON) the TV tries again after 1, 2, 4 and 8 minutes and keeps to the interval of each source after that.

**With the web page open.** A fetch needs free heap on the TV (4,096 B in smalltv-mod 3.19.0, `FetchFreeHeap`), and a fetch that does not find it is refused. An open web page of the TV uses heap, so a fetch can be refused while it is open. A refusal counts as a failed fetch, so the TV tries again after 1, 2, 4 and 8 minutes (a wait is never longer than the interval of the source) and then at the interval. After the page is closed the weather comes back by itself: the weather within about 10 minutes, the high and low after at most an hour.

## Weather data and privacy

### The two requests

The weather comes from [Open-Meteo](https://open-meteo.com/), with one request for the weather and one for the values of the day. The firmware puts the place of the TV where `{lat}` and `{lon}` are. The weather URL of the packages is

```
http://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code,is_day,wind_speed_10m,precipitation,terrestrial_radiation,cloud_cover_mid&timezone=auto
```

and the URL of the daily values is

```
http://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=auto
```

`timezone=auto` makes Open-Meteo pick the timezone of the place; it decides which day the high and low belong to.

The weather URL above is 192 bytes as written. The URL of the daily values is 142 bytes as written and 145 bytes with the worst place. The firmware counts `{lat}` as 6 bytes and `{lon}` as 7 (`-90.00` and `-180.00`, the longest values) and accepts a data URL of at most 200 bytes after the place is filled in. The worst case, a latitude of -90.00 and a longitude of -180.00, makes 195 bytes, so every place on earth fits.

### The values

| Field | Open-Meteo value | Used for |
| --- | --- | --- |
| `w.temp` | `current.temperature_2m` | Temperature |
| `w.code` | `current.weather_code` | Which weather is drawn |
| `w.day` | `current.is_day` | Day or night |
| `w.wind` | `current.wind_speed_10m` | Wind streaks, sway and windsock or flag |
| `w.rain` | `current.precipitation` | Rain in mm: the sum of the preceding 15 minutes (`current` has `"interval": 900`), with snow and showers |
| `w.sun` | `current.terrestrial_radiation` | Sky colour and sun position |
| `w.mid` | `current.cloud_cover_mid` | Fog and showers: blue or grey sky |
| `d.hi`, `d.lo` | `daily.temperature_2m_max` and `daily.temperature_2m_min` (today) | High and low |

Do not change the units in a URL by hand: the wind pictures and the wind thresholds are made for km/h, the label of the rain is part of the theme, and the longer address does not fit. For °F and inch build that kind.

### Other units: °F and inch

The generator also makes each theme with the temperature in °F, the rain in inch, or both, each with either clock: 8 kinds of each theme. The temperature unit and the rain unit are two separate choices; the wind is not printed and stays in km/h. The packages in `packages/` are the ones with a 24-hour clock, °C and mm; the others come from [the download page](#the-download-page) or are [built](#build-it-yourself). All kinds of a theme have the same ID, so a change of kind is made like an update. The file name and the name in the TV's list say only what differs from 24 hours, °C and mm: `sky-city-12h-fahrenheit-inch.stheme` is "Sky City 12h F in".

**Addresses.** `&temperature_unit=fahrenheit` is 28 bytes and `&precipitation_unit=inch` is 24, more than the weather address has free. So in a kind with °F or inch the temperature is asked with the values of the day (`d.temp`), and both sources are fetched every 10 minutes. There is no third request. With inch the weather URL is

```
http://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=weather_code,is_day,wind_speed_10m,precipitation,terrestrial_radiation,cloud_cover_mid&precipitation_unit=inch
```

and with °F the URL of the daily values is

```
http://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=auto&current=temperature_2m&temperature_unit=fahrenheit
```

The bytes with the worst place from the TV (at most 200):

| Kind | Weather URL | URL of the daily values | Fetched |
| --- | --- | --- | --- |
| °C, mm | 195 | 145 | weather every 600 s, daily every 3,600 s |
| °C, inch | 190 | 168 | both every 600 s |
| °F, mm | 166 | 196 | both every 600 s |
| °F, inch | 190 | 196 | both every 600 s |

The weather URL of the last three has no `timezone=auto`: none of its values is a value of a day (they are those of the moment: the weather code, day or night, the wind, the rain of 15 minutes, the light and the cloud). The URL of the daily values keeps it, because it decides which day the high and low belong to.

**Requests.** A kind with °F or inch makes 288 requests a day (two every 600 s), about 8,900 a month.

**Old data.** Either source can fail on its own, so the soft bar sweeps when either has had no working fetch for 30 minutes. A second layer, `stale-wipe-d`, does this for the daily source. It has no show rule: two bindings on the ages of the two sources move it off the screen, so there is never one bar on top of the other. So these kinds have one layer more than the kind with °C and mm and the same clock.

**Rain in inch** has two decimals. 0.1 mm of rain in 15 minutes is 0.004 inch and reads `0.00in`; the rain is drawn all the same.

**The text with °F.** A high that prints as 100 or higher also draws the 11 px AM/PM, and the 12-hour kinds in °F have the temperature, the high and low and the rain 2 px further right (x 234, not 232). So at least 1 clear column stays between AM/PM and the line for every high and low from -40 to 122.

### How often, and the limits of Open-Meteo

Two requests: 168 a day in all (one every 600 s and one every 3,600 s) from each TV. Open-Meteo's free API, as their pages [terms](https://open-meteo.com/en/terms) and [licence](https://open-meteo.com/en/licence) read on 10 December 2026, allows fewer than 10,000 calls a day, 5,000 an hour, 600 a minute and 300,000 a month, and only for non-commercial use. They apply the limits by IP address and may block misuse. One TV is far below them (168 a day is about 5,200 a month). The data is under CC BY 4.0, which asks for a link where it is shown (see [Credits and licence](#credits-and-licence)). The limits can change: read the two pages again before you rely on them.

### Privacy

The TV sends its location, with 2 decimals (about 1 km; the saved setting is not rounded), to `api.open-meteo.com` over plain `http://`, and only after you tick the box for the theme (see [Set your place](#set-your-place)). A package with a place written in sends that place instead, and does not read the TV's location setting.

## Older firmware: a place of your own

Firmware **3.17.0** and **3.18.0** (40 layers, but no device location) refuse the packages in `packages/`, which take their place from the TV. For these firmwares build a package with your place written in the two data URLs. It needs no box to be ticked (it does not read the TV's location setting), and runs on the newer firmware too. There are two ways. For example, with the place 51.5 and -0.1 (London) the weather URL is

```
http://api.open-meteo.com/v1/forecast?latitude=51.5&longitude=-0.1&current=temperature_2m,weather_code,is_day,wind_speed_10m,precipitation,terrestrial_radiation,cloud_cover_mid&timezone=auto
```

and the URL of the daily values is

```
http://api.open-meteo.com/v1/forecast?latitude=51.5&longitude=-0.1&daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=auto
```

With that place the weather URL is 190 bytes. The weather is always that of the place you wrote in. You find your latitude and longitude on any map (north and east are plus, south and west are minus, -90 to 90 and -180 to 180). Set the timezone of the TV to your place too: the clock on the screen uses that setting.

**1. Build again with your place** (see [Build it yourself](#build-it-yourself)):

```sh
python3 generator/build.py --lat 48.9 --lon 2.4 --out my-packages
```

This is the build line of [Build it yourself](#build-it-yourself) with the place added, so it needs everything installed there first. It writes the four packages, with that place in the URLs, into `my-packages/packages/` (without `--out` it writes over the two packages of this repository and makes no 12-hour ones). Then install one of them as in the [README](README.md#install); there is no box to tick. More than 4 decimals are refused.

**2. Edit and repack.** In both `data[].url` values of `sky-hills/theme.json` (or `sky-city/theme.json`) change `{lat}` and `{lon}` to numbers, and delete `"location": true` from both data sources (the firmware refuses that key in a source that has no placeholder). Then pack the folder with the packer of smalltv-mod. In the smalltv-mod checkout: `python3 tools/smalltv_theme.py build /path/to/sky-hills my-sky-hills.stheme`. This way is for the 24-hour packages: the 12-hour ones have no source folder.

**The 200-byte limit.** The firmware accepts a data URL of at most 200 bytes. With `timezone=auto` every place on earth fits, even with 4 decimals (199 bytes at most). A named timezone adds its length minus 4 and may not fit: with London's coordinates `Europe/London` gives 199 bytes and `America/Argentina/Buenos_Aires` gives 216, which is too long. So leave `timezone=auto` unless you need a name. In a kind with °F the URL of the daily values is exactly 200 bytes with the longest place of 4 decimals, so there a named timezone may not fit. `generator/build.py` refuses a URL that is too long, says what fits and writes nothing.

## Memory and storage

- **Storage, in numbers:** `packages/sky-hills.stheme` is 533,938 bytes (521 KiB) and `packages/sky-city.stheme` is 521,013 bytes (509 KiB). With the 12-hour clock, `sky-hills-12h.stheme` is 539,638 bytes (527 KiB) and `sky-city-12h.stheme` is 526,713 bytes (514 KiB). A package may be 3 MiB at most. The ESP8266 keeps its files in an area of 1 MB; about 819 KB of it was free next to the bundled themes (measured on a SmallTV Ultra). Each package fits; both together do not, so remove one before you install the other.
- **The other kinds** (°F, inch) differ from these four by less than 350 bytes each. Between the 8 kinds of a theme the pictures and the small font are the same files (236 files, 511,302 bytes, for Sky Hills; 237 files, 498,236 bytes, for Sky City). Only `theme.json` differs (9,620 to 10,320 bytes), and the fonts of the time between the two clocks. In the host check the kind that needs most is `sky-city-12h-fahrenheit-inch`: the engine adds 2,648 B, and the check leaves 8,216 B when 10,864 B are free.
- **Memory, on a device:** measured on a SmallTV Ultra (ESP8266) with the official release 3.19.0 and Sky City 1.1.0, with the web page closed. About 10.7 KB of heap is free while the theme runs. In 21 hours the lowest free heap was 8,120 B and the lowest largest free block 5,200 B, no fetch was refused, and the TV did not restart.
- **Loop stack, on a device:** with the official release 3.19.0 and Sky City, the lowest free loop stack (`contstk` in `/api/status`) was 880 of 4,096 bytes in 48 hours without a restart.
- **Memory, on the host:** the host check of smalltv-mod (32-bit with the sizes of the device, not a measurement on a device) says the engine adds 2,440 B to the heap when it builds Sky Hills and 2,512 B when it builds Sky City, which is what its estimate says. The check that runs before the build leaves 9,448 B above its reserve of 5,120 B for Sky Hills when 11,888 B are free, and 9,208 B for Sky City when 11,720 B are free. For the 12-hour packages the engine adds 2,512 B (Sky Hills) and 2,584 B (Sky City), and the check leaves 8,936 B when 11,448 B are free and 8,664 B when 11,248 B are free.

## Known limits and open questions

- **The moon can be a little off.** `time.moon` counts whole days in mean months, so by the firmware's documentation the real moon is up to about 0.75 days early or 0.4 days late, and up to half a day more because the clock's local time is read as UTC. The picture is one of eight, so it can be the neighbour of the true phase.
- **The web page open.** With smalltv-mod 3.19.0 the first fetch after the tick is expected to work with the page open; this was not measured with a browser. A release that asks for more free heap can refuse fetches for as long as the page is open.
- **The 5 seconds after the tick** are what the firmware's documentation and code say (`SkipRecheckMs`, 5000 ms). They were not measured on a device.
- **The loop stack.** Its lowest value is under [Memory and storage](#memory-and-storage). What sets this low is not known.
- **Sky Hills was not measured** on a device with release 3.19.0. It has one layer fewer than Sky City, which the host check counts as 72 B less.
- **The 12-hour packages** were not measured on a device yet: their memory numbers are those of the host check.
- **The kinds with °F or inch** were not measured on a device: two larger fetches every 10 minutes instead of one every 10 minutes and one every hour. Their memory numbers are those of the host check.
- **Wind in mph** is not offered and was not tested. Wrong wind states are to be expected.

## Build it yourself

The folders `sky-hills/` and `sky-city/` and the packages in `packages/` are made by the generator in `generator/`. It draws every picture with Python and Pillow. The only pictures it reads instead of drawing are the eight moon pictures in `generator/art/moon/`.

You need Git, Python 3 (tested with 3.12 and 3.13), Pillow 11 to 13 (`requirements.txt`; Pillow 10 draws 13 of the flag pictures a little differently), a C++ compiler (the packer checks the package with the firmware's own parser; the memory check needs one that builds 32-bit programs) and a checkout of smalltv-mod next to this repository, at the release that has the device location (it has the 40-layer limit too). The engine's host tools also include two Arduino libraries. PlatformIO is used only to download them: no firmware is built. On Debian or Ubuntu the compilers come with `sudo apt-get install -y g++-multilib`.

```sh
git clone https://github.com/sanerdemirel/smalltv-sky-themes
git clone --branch v3.19.0 https://github.com/giovi321/smalltv-mod
cd smalltv-sky-themes
pip install -r requirements.txt
pip install platformio==6.2.0
pio pkg install --global --library "bblanchon/ArduinoJson@7.4.3" --library "moononournation/GFX Library for Arduino@1.6.9"
export SMALLTV_MOD=../smalltv-mod
export SMALLTV_ARDUINOJSON_INCLUDE="$HOME/.platformio/lib/ArduinoJson/src"
export SMALLTV_GFX_INCLUDE="$HOME/.platformio/lib/GFX Library for Arduino/src"
python3 generator/build.py
```

On a system where `pip` refuses to install into the system Python, make a virtual environment first (`python3 -m venv .venv && . .venv/bin/activate`). The same lines, in the same order, are in `.github/workflows/tests.yml`, which runs on every push and checks out the same tag of smalltv-mod.

That rewrites `sky-hills/`, `sky-city/` and `packages/` (the two standard packages, which take the place from the TV), and prints the size, the layers and the show rules of each package. With `--out DIR` it makes the two 12-hour packages too, four in `DIR/packages/`; their folders are made in a temporary folder and not kept. Building twice gives the same bytes. `--lat` and `--lon` build the packages with a place of your own written in (see [Older firmware](#older-firmware-a-place-of-your-own)), `--urls-from theme.json` copies the two URLs from another theme (one with °C and mm), and `--folders-only` draws the folders without a checkout of smalltv-mod.

**The other kinds** ([°F and inch](#other-units-f-and-inch)). `--clock 12` or `24`, `--temperature celsius` or `fahrenheit` and `--rain mm` or `inch` build that one kind of both themes; what is not given is 24, celsius, mm. `--all-kinds` builds all 16 packages. Each needs a folder of its own with `--out`; the packages are written into its `packages/`, and no source folder is kept (with `--folders-only`, a folder for each kind asked for):

```sh
python3 generator/build.py --temperature fahrenheit --rain inch --out my-kind
python3 generator/build.py --all-kinds --out all-kinds
```

**The fonts of the 12-hour clock** are in the repository: `SkyClock-Bold.ttf` (AM/PM 14 px) and `SkyClock11-Bold.ttf` (AM/PM 11 px), both in `generator/fonts/`. To make them again from Arvo Bold, run `generator/make_clock_font.py` once as it is and once with `--small 11`. It needs fontTools (`pip install fonttools`; the files were made with 4.69.1), which neither the build nor the tests need:

```sh
pip install fonttools==4.69.1
python3 generator/make_clock_font.py
python3 generator/make_clock_font.py --small 11
```

## Run the tests

The tests are in `tests/`. They need what the build needs, with the exports of [Build it yourself](#build-it-yourself):

```sh
sh tests/run.sh all          # all of them
sh tests/run.sh py           # the Python checks only
sh tests/run.sh web          # the download page only
```

The tests of the download page also need Node 22.12 or newer and Playwright with its Chromium: `cd tests/web`, then `npm ci` and `npx playwright install chromium` (CI adds `--with-deps` for the system libraries). Without them `run.sh` says `SKIPPED` and what is missing; in CI a skip is a failure. `SKY_SITE` names a website folder made before, which is then the one tested; CI does that and publishes this folder. `BROWSER=firefox` or `BROWSER=webkit` runs the page test in another browser, after `npx playwright install` of that one.

- `tests/test_reference.py` compares a fresh build with a recorded one, picture by picture and layer by layer, so a change of the generator cannot change how the themes look without somebody noticing.
- `tests/test_logic_sky.cpp` runs the manifest on the firmware's own engine for every weather code.
- `tests/test_units.py` and `test_units.cpp` check the kinds with other units: the addresses, which source each text comes from and the bar over old data. `tests/test_fit_units.py` checks that their text fits, and `tests/test_kinds.py` the build of all 16. `tests/replies/` holds Open-Meteo's replies for London.
- `tests/test_website.py` checks the website folder, `tests/web/test_assemble.mjs` compares all 16 files with those of `build.py`, and `tests/web/test_page.cjs` uses the page in a real browser.
- `tests/test_readme.py` checks the [README](README.md) against the two manifests (the wind speeds, which codes share a picture, the intervals, the stale bar, every link and anchor) and this page against the files, the packages and the engine.

Two more checks are optional:

- `OPEN_METEO_ONLINE=1 python3 tests/test_readme.py` reads Open-Meteo's terms and licence pages again and says if their limits changed.
- `SMALLTV_MOD_NO_LOCATION` names a clone of the firmware from before the device location, `v3.18.0` (`git clone --branch v3.18.0 https://github.com/giovi321/smalltv-mod smalltv-mod-before`). `tests/test_build.py` then also checks that this firmware refuses the packages that take their place from the TV and accepts a package with a place written in. The CI file does this check.

## What is in this repository

| Path | What it is |
| --- | --- |
| `sky-hills/`, `sky-city/` | The theme source folders: `theme.json`, pictures and fonts. Pack one with the packer of smalltv-mod. |
| `packages/` | The two standard packages: `sky-hills.stheme` and `sky-city.stheme` (24-hour clock, °C, mm). They take the place from the TV. The other kinds are made by the download page and by `build.py`. |
| `generator/` | The generator: `layout.py` has the numbers, `theme_json.py` the manifest, the other files draw the pictures. `build.py` builds everything. |
| `generator/fonts/` | Arvo Bold, its licence, and the two changed copies for the 12-hour clock. |
| `generator/art/moon/` | The eight pictures of the moon's phases. |
| `web/` | The download page: `index.html`, its script, its style and `assemble.mjs`. `generator/website.py` makes the website folder from it; the folder is not kept here. |
| `tests/` | The tests. |
| `pictures/` | The pictures of the README and of this page, one folder per theme. |
| `.github/workflows/tests.yml` | Runs the tests on every push and pull request, and puts the download page on GitHub Pages after a push to `main`. |

## Credits and licence

- **Weather data:** [Weather data by Open-Meteo.com](https://open-meteo.com/). The data is under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the free API is for **non-commercial use** only (their terms say private and non-profit use without subscriptions or advertising qualifies). Their licence asks for a link to Open-Meteo wherever its data is shown, and for credit and an indication of changes. The screen cannot show a link, so the [README](README.md) is the credit.
- **Font:** Arvo Bold, copyright (c) 2010-2013 Anton Koovit, SIL Open Font License 1.1 (`generator/fonts/OFL-arvo.txt`, and a copy in each theme folder). The font file `Arvo-Bold.ttf` is the one of [Google Fonts](https://github.com/google/fonts/tree/main/ofl/arvo), unchanged. The time of the 12-hour packages is made from two changed copies under the same licence, which carry another name, "Sky Clock" ("Arvo" is a Reserved Font Name): A, M and P are made small and raised (14 px, and 11 px in the second file, at the 45 px of the time), the space is narrow, and hinting and kerning are removed. A package holds only the glyphs it uses, in compiled form; they are under the same licence, and the `author` of the package names the font and the licence.
- **Themes (pictures, layout, generator):** copyright sanerdemirel, licensed under **CC BY-NC 4.0**: share and adapt with credit, not for commercial use. See [`LICENSE`](LICENSE). Commercial use needs the author's permission. Open an issue in this repository that says you would like to ask about commercial use. I will then suggest a private way to talk.
