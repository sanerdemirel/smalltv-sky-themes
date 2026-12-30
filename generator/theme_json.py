"""Builds the manifest (theme.json) of the sky themes from layout.py. One builder for both themes: only the id, the name
and the place of the strip picture differ.

The place the weather is asked for is written in ONE spot: weather_urls(), which builds both data URLs from a place, and the
constants just below it. Nothing else in the generator knows the place or the host.

A theme comes in kinds: a 24 or 12 hour clock, the temperature in °C or °F, the rain in mm or inch, each on its own. The kind
with °C and mm has the two addresses it always had. A kind with °F or inch is "split" (is_split): °F and inch make the weather
address longer than the firmware accepts, so the temperature is asked with the day's values (`d`, fetched as often as `w`) and
the weather address loses `temperature_2m` and `timezone=auto` (none of its values is a value of a day).

There are two kinds of place:
  - the TV's own: both URLs have {lat} and {lon}, and both data sources have "location": true. The firmware fills the two in at each
    fetch with the location set on the TV, after the owner has ticked the box for the theme (smalltv-mod, issue 211). This is the default.
  - a fixed one: two plain decimal numbers, written in the URLs (--lat and --lon; London is the example). The manifest has no
    "location" key, so a firmware from 3.17.0 on, which does not know the key, accepts it.
"""
import json
import re

import layout
import wind_art

# The default place comes from the TV: the two placeholders of the firmware. The URL with them is 10 bytes shorter than a URL with
# a place of two numbers of one decimal each, and the firmware counts {lat} as 6 bytes and {lon} as 7 (it sends 2 decimals: -90.00 and
# -180.00; the saved location is not rounded). url_size() below counts the same way.
DEVICE_LATITUDE = '{lat}'
DEVICE_LONGITUDE = '{lon}'
LONGEST_LATITUDE = '-90.00'
LONGEST_LONGITUDE = '-180.00'
# The example place of a build with a place written in (--lat and --lon) is London, with ONE decimal: an example, not an exact place.
DEFAULT_LATITUDE = '51.5'
DEFAULT_LONGITUDE = '-0.1'
FORECAST = 'http://api.open-meteo.com/v1/forecast'
# The values of the weather source `w`, in the order of the manifest's fields. w.sun is the light at the top of the
# atmosphere (terrestrial_radiation); a build with ground light asks for shortwave_radiation instead (with_ground_light).
TEMPERATURE_VALUE = 'temperature_2m'
SKY_VALUES = 'weather_code,is_day,wind_speed_10m,precipitation,terrestrial_radiation,cloud_cover_mid'
CURRENT_VALUES = f'{TEMPERATURE_VALUE},{SKY_VALUES}'
DAILY_VALUES = 'temperature_2m_max,temperature_2m_min'
FAHRENHEIT_PARAMETER = '&temperature_unit=fahrenheit'
INCH_PARAMETER = '&precipitation_unit=inch'
# The choices of a kind: what each adds to the name in the TV's list and to the file name. Only what differs from the standard
# (24h, °C, mm) is named, in this order. These lines are the one place for the names.
NAME_12 = ' 12h'
CLOCKS = {24: ('', ''), 12: (NAME_12, '-12h')}
TEMPERATURES = {'celsius': ('', ''), 'fahrenheit': (' F', '-fahrenheit')}
RAINS = {'mm': ('', ''), 'inch': (' in', '-inch')}
# A fixed place is a plain decimal number with at most 4 decimals (11 m): the firmware accepts a data URL of 200 bytes at most,
# and even -89.9999 and -179.9999 fit every kind (the longest, the day's values in °F, is then exactly 200 bytes).
NUMBER = re.compile(r'-?[0-9]+(\.[0-9]{1,4})?')
MAX_URL = 200


def takes_place_from_device(url):
    """True for a data URL that has {lat} or {lon}: the firmware fills the place in from the TV."""
    return DEVICE_LATITUDE in url or DEVICE_LONGITUDE in url


def url_size(url):
    """The bytes of a data URL as the firmware counts them: {lat} and {lon} filled with the longest place it sends (6 and 7
    bytes). A URL with a place written in has no placeholder and counts as it is."""
    return len(url.replace(DEVICE_LATITUDE, LONGEST_LATITUDE).replace(DEVICE_LONGITUDE, LONGEST_LONGITUDE).encode('utf-8'))


def check_url(url, latitude=DEVICE_LATITUDE, longitude=DEVICE_LONGITUDE):
    """Raises ValueError when the firmware would refuse the URL as too long; with a place written in the message says what fits."""
    size = url_size(url)
    if size <= MAX_URL:
        return
    message = f'the data URL would be {size} bytes; the firmware accepts {MAX_URL} at most'
    if (latitude, longitude) != (DEVICE_LATITUDE, DEVICE_LONGITUDE):
        room = MAX_URL - (size - len(latitude) - len(longitude))
        message += (f'. In this address the latitude and the longitude may have at most {room} characters together (a minus sign '
                    'and a point count): write the place with fewer decimals')
    raise ValueError(message)


def check_units(temperature, rain):
    if temperature not in TEMPERATURES:
        raise ValueError(f'the temperature must be one of {", ".join(TEMPERATURES)} (got {temperature!r})')
    if rain not in RAINS:
        raise ValueError(f'the rain must be one of {", ".join(RAINS)} (got {rain!r})')


def is_split(temperature, rain):
    """True for the kinds with °F or inch: the temperature comes from the day's values, fetched as often as the weather."""
    check_units(temperature, rain)
    return (temperature, rain) != ('celsius', 'mm')


def kinds():
    """The eight kinds of a theme, the standard one first: (clock, temperature, rain)."""
    return [(clock, temperature, rain) for clock in CLOCKS for temperature in TEMPERATURES for rain in RAINS]


def marks(clock, temperature, rain):
    """(what the kind adds to the name in the TV's list, what it adds to the file name)."""
    if clock not in CLOCKS:
        raise ValueError(f'clock must be 12 or 24 (got {clock!r})')
    check_units(temperature, rain)
    parts = (CLOCKS[clock], TEMPERATURES[temperature], RAINS[rain])
    return ''.join(name for name, _ in parts), ''.join(file for _, file in parts)


def file_stem(variant, clock=24, temperature='celsius', rain='mm'):
    """The file name of a kind without its ending, for example sky-city-12h-fahrenheit-inch."""
    return NAMES[variant][0] + marks(clock, temperature, rain)[1]


def check_place(latitude, longitude):
    """Raises ValueError, with a message that says what is wrong, unless the place can go into a data URL.
    The two placeholders {lat} and {lon} together are a place too (the one from the TV); one of them alone is not."""
    if (latitude, longitude) == (DEVICE_LATITUDE, DEVICE_LONGITUDE):
        return
    for text in (latitude, longitude):
        if isinstance(text, str) and ('{' in text or '}' in text):
            raise ValueError(f'{DEVICE_LATITUDE} and {DEVICE_LONGITUDE} (the place from the TV) go together: give both or neither '
                             f'(got {latitude!r} and {longitude!r})')
    for name, text, limit in (('latitude', latitude, 90), ('longitude', longitude, 180)):
        if not isinstance(text, str) or not NUMBER.fullmatch(text):
            raise ValueError(f'{name} must be a plain number with at most 4 decimals, for example 51.5 (got {text!r})')
        if abs(float(text)) > limit:
            raise ValueError(f'{name} must be from -{limit} to {limit} (got {text})')


def weather_urls(latitude=DEVICE_LATITUDE, longitude=DEVICE_LONGITUDE, temperature='celsius', rain='mm'):
    """(URL of the weather source `w`, URL of the daily source `d`) for a place given as text, like '51.5' and '-0.1', and the
    units of a kind. Without a place the URLs take it from the TV ({lat} and {lon}); the length is checked as the firmware
    counts it."""
    split = is_split(temperature, rain)
    check_place(latitude, longitude)
    place = f'{FORECAST}?latitude={latitude}&longitude={longitude}'
    daily = f'{place}&daily={DAILY_VALUES}&forecast_days=1&timezone=auto'
    if split:
        urls = (f'{place}&current={SKY_VALUES}' + (INCH_PARAMETER if rain == 'inch' else ''),
                f'{daily}&current={TEMPERATURE_VALUE}' + (FAHRENHEIT_PARAMETER if temperature == 'fahrenheit' else ''))
    else:
        urls = (f'{place}&current={CURRENT_VALUES}&timezone=auto', daily)
    check_url(max(urls, key=url_size), latitude, longitude)
    return urls


DEFAULT_URL_W, DEFAULT_URL_D = weather_urls()

# The id and the name of each theme, and the author. The font's licence asks for its name to be given: the author field
# is the one place a package has for it (a package holds only the compiled glyphs, not the font file or its licence text).
NAMES = {'hills': ('sky-hills', 'Sky Hills'), 'city': ('sky-city', 'Sky City')}
AUTHOR = 'sanerdemirel (font: Arvo Bold, SIL OFL 1.1)'
VERSION = '1.2.0'
# All kinds of a theme have the same ID (a TV has room for one package only, so changing between them works like an update);
# the name says which kind it is (marks).

# How often the TV fetches each data source, in seconds: the weather every 10 minutes, the day's high and low every hour. In a
# split kind the day's source carries the temperature too, so it is fetched like the weather. The stale-data wipe
# (STALE_MINUTES) shows after 30 minutes without a working fetch, which is three fetches.
WEATHER_INTERVAL = 600
DAILY_INTERVAL = 3600
STALE_MINUTES = 30      # the age (<source>.age, in minutes) from which the stale-data wipe shows; also while there is no age yet

def rule(source, ranges, **more):
    out = {'source': source, 'in': ranges}
    out.update(more)
    return out


def stops(pairs):
    return [{'at': at, 'value': value} for at, value in pairs]


def animation(id_, box, source, frames, fps, show=None, bind=None, pause=None):
    x, y, w, h = box
    layer = {'id': id_, 'type': 'animation', 'x': x, 'y': y, 'width': w, 'height': h, 'source': source,
             'frames': frames, 'fps': fps, 'loop': True}
    if pause:
        layer['pause'] = pause
    if show:
        layer['show'] = show
    if bind:
        layer['bind'] = bind
    return layer


def tiles(name, source, frames, fps, show, box_y, box_h, width, xs, pause=None, bind=None):
    """A wide effect: the same pictures twice, side by side."""
    return [animation(f'{name}-{side}', (x, box_y, width, box_h), source, frames, fps, show=show, bind=bind, pause=pause)
            for side, x in zip('ab', xs)]


def with_mid(url):
    """The weather URL with `cloud_cover_mid` at the end of its current= list (once; a URL that has it is unchanged).
    The fog rule needs it (w.mid); a URL taken from another theme.json may lack it."""
    if 'cloud_cover_mid' in url:
        return url
    start = url.index('current=')
    end = url.find('&', start)
    return url + ',cloud_cover_mid' if end < 0 else url[:end] + ',cloud_cover_mid' + url[end:]


def with_top_light(url):
    """The weather URL asking for terrestrial_radiation (light at the top of the atmosphere) in place of
    shortwave_radiation (light at the ground). A URL without shortwave_radiation is unchanged."""
    return url.replace('shortwave_radiation', 'terrestrial_radiation')


def with_ground_light(url):
    """The opposite of with_top_light: shortwave_radiation in place of terrestrial_radiation."""
    return url.replace('terrestrial_radiation', 'shortwave_radiation')


def layers(strip_y, boxes, plan=wind_art.DEFAULT_PLAN, showers=None, top_light=None, peek=None, lights=None):
    """`lights`: (x, y) of the picture of the lit windows (strip_art.windows_box()) adds the layer `windows` after the strip: the
    city's lit windows at night. None (the hills) adds nothing.
    `showers`: True puts the shower codes in the middle-cloud rule (layout.SHOWERS_BY_MID is the default): showers with
    LOW middle cloud then get the blue sky; the big cloud of the showers is drawn either way.
    `peek`: True (layout.SHOWERS_SUN_PEEK is the default, on) adds the layer sky-grey-showers, the grey sky of showers under HIGH
    middle cloud, UNDER the moon and the sun, so they peek over it; sky-grey-fog is then for the fog codes alone. Only with `showers`."""
    L = layout
    showers = L.SHOWERS_BY_MID if showers is None else showers
    peek = (L.SHOWERS_SUN_PEEK if peek is None else peek) and showers
    top_light = L.TOP_LIGHT if top_light is None else top_light      # layout.TOP_LIGHT: w.sun is the light at the top of the atmosphere
    sky_stops = L.TOP_SKY_STOPS if top_light else L.SKY_STOPS
    grey_stops = L.TOP_GREY_STOPS if top_light else L.GREY_STOPS
    sun_input = list(L.TOP_SUN_INPUT if top_light else L.SUN_INPUT)
    sky_box = {'x': 0, 'y': 0, 'width': 240, 'height': L.SKY_HEIGHT}
    # Fog: the grey sky and the big cloud of the overcast codes (3 up) are NOT drawn for the fog codes; two more layers
    # (sky-grey-fog, cloud-big-fog) draw them for fog with HIGH middle cloud or no w.mid. A rule's missing=True
    # matches a missing w.mid. Sun, moon and stars are widened to the fog codes; sky-grey-fog comes after them, so with
    # high middle cloud it covers them (they are inside its box).
    # The codes that look at w.mid: the fog codes, and with `showers` the shower codes. Only the GREY SKY follows this list
    # (sky-grey, sky-grey-fog, stars): the showers' clouds are cloud-big's second picture group and stay in every case,
    # so cloud-big and cloud-big-fog follow the fog codes alone.
    mid_codes = L.FOG_CODES + (L.SHOWER_CODES if showers else [])
    high_mid = rule('w.mid', [[L.FOG_MID_HIGH, None]], missing=True)
    grey = dict(type='shape', shape='rectangle', fill=L.GREY_STOPS[-1][1], **sky_box,
                bind={'fill': {'source': 'w.sun', 'stops': stops(grey_stops)}})
    big_bind = {'frame': {'source': 'w.code', 'group': 12, 'stops': [
        {'at': 0, 'frame': 0}, {'at': 80, 'frame': 1}, {'at': 83, 'frame': 0},
        {'at': 85, 'frame': 1}, {'at': 87, 'frame': 0}]}}
    out = [
        dict(id='sky', type='shape', shape='rectangle', fill=L.SKY_NODATA, **sky_box,
             bind={'fill': {'source': 'w.sun', 'stops': stops(sky_stops)}}),
        dict(id='sky-grey', **grey, show=[rule('w.code', L.not_in(mid_codes, 3))]),
        animation('stars', (0, 0, 240, L.STARS_H), 'animations/stars', 4, 2,
                  show=[rule('w.day', [[0, 0]]), rule('w.code', [[0, 2]] + mid_codes)]),
    ]
    if peek:
        # The peek layer: the grey sky of the showers with high middle cloud, over the stars and under the moon and the sun.
        out.append(dict(id='sky-grey-showers', **grey, show=[rule('w.code', L.SHOWER_CODES), high_mid]))
    out += [
        animation('moon', L.MOON_BOX, 'animations/moon', 8, 1,
                  show=[rule('w.day', [[0, 0]], missing=True), rule('w.code', L.CLEAR_CODES + L.FOG_CODES, missing=True)],
                  bind={'frame': {'source': 'time.moon', 'stops': [
                      {'at': at, 'frame': frame} for at, frame in
                      ((0, 0), (2, 1), (6, 2), (10, 3), (13, 4), (17, 5), (21, 6), (24, 7), (28, 0))]}}),
        {'id': 'sun', 'type': 'image', 'x': L.SUN_TO[0], 'y': L.SUN_TO[1], 'source': 'images/sun.png',
         'show': [rule('w.code', L.CLEAR_CODES + L.FOG_CODES), rule('w.day', [[1, 1]], missing=True)],
         'bind': {'x': {'source': 'w.sun', 'input': sun_input, 'output': [L.SUN_FROM[0], L.SUN_TO[0]]},
                  'y': {'source': 'w.sun', 'input': sun_input, 'output': [L.SUN_FROM[1], L.SUN_TO[1]]}}},
        dict(id='sky-grey-fog', **grey, show=[rule('w.code', L.FOG_CODES if peek else mid_codes), high_mid]),
    ]
    # The fair-weather clouds (few clouds, partly cloudy) drift from right to left with the clock, a lap a minute, with the
    # wind: the pictures only bob, the layer's x is a straight line in time.second (layout.cloud_ramp).
    def cloud(name, source, show):
        x0, y, h, w, _ = L.CLOUDS[name]
        start, end = L.cloud_ramp(name)
        binds = {'x': {'source': 'time.second', 'input': [0, 59], 'output': [start, end]}}
        return animation(name, (x0, y, w, h), f'animations/{source}', 12, 1, show=[rule('w.code', show)], bind=binds)
    out.append(cloud('cloud-small', 'cloud-small', [[1, 1]]))
    out.append(cloud('cloud-small-p', 'cloud-small', [[2, 2]]))
    out.append(cloud('cloud-second', 'cloud-second', [[2, 2]]))
    # The cloud of overcast, fog, rain, snow, thunder and showers STANDS STILL (the rain falls from it): one layer, two picture
    # groups of 12 picked by w.code: 0 the overcast clouds, 1 two separate clouds for the showers (80-82, 85-86).
    out.append(animation('cloud-big', L.CLOUD_BIG, 'animations/cloud-big', 24, 1, show=[rule('w.code', L.not_in(L.FOG_CODES, 3))],
                         bind=big_bind))
    # cloud-big-fog: the same cloud for fog with high middle cloud (or no w.mid): the same pictures, one more layer.
    out.append(animation('cloud-big-fog', L.CLOUD_BIG, 'animations/cloud-big', 24, 1, show=[rule('w.code', L.FOG_CODES), high_mid],
                         bind=big_bind))
    out += tiles('rain', 'animations/rain', 15, 6, [rule('w.code', L.RAIN_CODES)], L.PRECIP_Y, L.PRECIP_H, L.TILE_W, L.TILE_XS,
                 bind={'frame': {'source': 'w.code', 'group': 5, 'stops': [
                     {'at': 51, 'frame': 0}, {'at': 61, 'frame': 1}, {'at': 65, 'frame': 2}, {'at': 66, 'frame': 1}, {'at': 67, 'frame': 2}]}})
    out += tiles('snow', 'animations/snow', 20, 4, [rule('w.code', L.SNOW_CODES)], L.PRECIP_Y, L.PRECIP_H, L.TILE_W, L.TILE_XS,
                 bind={'frame': {'source': 'w.code', 'group': 10, 'stops': [
                     {'at': 0, 'frame': 0}, {'at': 75, 'frame': 1}, {'at': 76, 'frame': 0}]}})
    out += tiles('showers', 'animations/showers', 8, 4, [rule('w.code', [[80, 82]])], L.SHOWERS_Y, L.PRECIP_H, L.TILE_W, L.TILE_XS, pause=3000)
    out += tiles('snow-showers', 'animations/snow-showers', 8, 3, [rule('w.code', [[85, 86]])], L.SHOWERS_Y, L.PRECIP_H, L.TILE_W, L.TILE_XS, pause=3000)
    out.append(animation('thunder', L.THUNDER_BOX, 'animations/thunder', 6, 8, show=[rule('w.code', [[95, None]])], pause=1500))
    # The wind. Streaks over the sky: two 120 px tiles, 24 pictures for light wind then 24 for strong wind,
    # shown from light wind on.
    # The pictures per group and the fps come from wind_art.LOOPS: the plan says which way each wind layer is drawn.
    streak_per, streak_fps = wind_art.LOOPS['streaks'][plan['streaks']]
    sway_per, sway_fps = wind_art.LOOPS['sway'][plan['sway']]
    flag_per, flag_fps = wind_art.LOOPS['flag'][plan['flag']]
    streak_stops = [{'at': L.WIND_LIGHT, 'frame': 0}, {'at': L.WIND_STRONG, 'frame': 1}]
    for side, x in (('a', 0), ('b', 120)):
        out.append(animation(f'streaks-{side}', (x, 0, 120, L.STREAK_BOX_H), f'animations/streaks-{side}', 2 * streak_per, streak_fps,
                             show=[rule('w.wind', [[L.WIND_LIGHT, None]])],
                             bind={'frame': {'source': 'w.wind', 'group': streak_per, 'stops': streak_stops}}))
    out.append({'id': 'strip', 'type': 'image', 'x': 0, 'y': strip_y, 'source': 'images/strip.png'})
    if lights:
        # The lit windows of the city at night: over the strip, under the antennas, the flag and the fog. Shown only while
        # w.day is 0 (no `missing`: with no weather yet the windows stay as the strip draws them).
        out.append({'id': 'windows', 'type': 'image', 'x': lights[0], 'y': lights[1], 'source': 'images/windows.png',
                    'show': [rule('w.day', [[0, 0]])]})
    # On the strip: the pines or antennas that sway, and the windsock or flag; both always shown, three groups
    # (calm, light, strong) picked by w.wind (no value: calm).
    level_stops = [{'at': 0, 'frame': 0}, {'at': L.WIND_LIGHT, 'frame': 1}, {'at': L.WIND_STRONG, 'frame': 2}]
    out.append(animation('sway', boxes['sway'], 'animations/sway', 3 * sway_per, sway_fps,
                         bind={'frame': {'source': 'w.wind', 'group': sway_per, 'stops': level_stops}}))
    out.append(animation('flag', boxes['flag'], 'animations/flag', 3 * flag_per, flag_fps,
                         bind={'frame': {'source': 'w.wind', 'group': flag_per, 'stops': level_stops}}))
    # The fog in the foreground: over the strip's top, under the text.
    out += tiles('fog', 'animations/fog', 8, 3, [rule('w.code', L.FOG_CODES)], L.FOG_Y, L.FOG_H, L.FOG_W, L.FOG_XS)
    for id_, x, y, anchor, value, font, color in L.TEXTS:
        layer = {'id': id_, 'type': 'text', 'x': x, 'y': y, 'anchor': anchor, 'value': value, 'font': font, 'color': color}
        out.append(layer)       # every text is always shown
    out.append(animation('stale-wipe', L.STALE_BOX, 'animations/stale-wipe', 6, 1,
                         show=[rule('w.age', [[STALE_MINUTES, None]], missing=True)]))
    return out


def time_layers_12(time, temperature='celsius'):
    """The two time layers of a 12-hour package, made from the 24-hour one: the same place and colour, the text with AM/PM.
    Exactly one is drawn: "time-cold" (11 px AM/PM) while the day's high prints as -10 or lower, else "time" (14 px), also
    with no high (layout.COLD_HIGH). In °F "time-cold" also takes over while the high prints as 100 or higher
    (layout.HOT_HIGH)."""
    hot = temperature == 'fahrenheit'
    usual = dict(time, value=layout.TIME_12,
                 show=[rule('d.hi', [[layout.ABOVE_COLD_HIGH, layout.BELOW_HOT_HIGH if hot else None]], missing=True)])
    narrow = [[None, layout.COLD_HIGH]] + ([[layout.HOT_HIGH, None]] if hot else [])
    cold = dict(time, id='time-cold', value=layout.TIME_12, font=layout.COLD_FONT, show=[rule('d.hi', narrow)])
    return [usual, cold]


def second_wipe():
    """The stale wipe for the source of the day's values, a split kind's second source: the same picture in the same place.

    A layer's show rules must ALL hold, so no rule can say "one source or the other": the first wipe keeps its rule on w.age,
    and this one covers the case that is left, `d` stale while `w` is not, so the two are never drawn on top of each other. It
    needs no show rule (a theme has 36 at most): it is moved off the screen by two bindings on the ages, which the firmware
    gives in whole minutes. x follows d.age (30 and more: on the screen; less: right of it; no age yet: the layer's own x, on
    the screen). y follows w.age (less than 30: on the strip; 30 and more, or no age yet, the layer's own y: under the screen,
    and the first wipe is drawn)."""
    _, top, width, height = layout.STALE_BOX
    step = [STALE_MINUTES - 1, STALE_MINUTES]
    return animation('stale-wipe-d', (0, 240, width, height), 'animations/stale-wipe', 6, 1,
                     bind={'x': {'source': 'd.age', 'input': step, 'output': [240, 0]},
                           'y': {'source': 'w.age', 'input': step, 'output': [top, 240]}})


def with_units(built, clock, temperature, rain):
    """The layers of a kind, made from those of the standard one: the sources of the texts, the unit of the rain and, in a split
    kind, the second stale wipe. A 12-hour kind in °F has its right column further right (layout.RIGHT_X_12_FAHRENHEIT)."""
    for layer in built:
        if layer['id'] in ('temp', 'hilo', 'rain-mm') and (clock, temperature) == (12, 'fahrenheit'):
            layer['x'] = layout.RIGHT_X_12_FAHRENHEIT
        if layer['id'] == 'temp' and is_split(temperature, rain):
            layer['value'] = '{d.temp}'
        if layer['id'] == 'rain-mm' and rain == 'inch':
            layer['value'] = '{w.rain}in'
    if is_split(temperature, rain):
        built.append(second_wipe())
    return built


def data_source(id_, interval, url, fields):
    """One data source. A URL that takes its place from the TV ({lat} and {lon}) gets "location": true, which the firmware needs for
    the two placeholders; a URL with a place written in has no such key (a firmware from before the feature refuses the key)."""
    source = {'id': id_, 'interval': interval}
    if takes_place_from_device(url):
        source['location'] = True
    source.update(url=url, fields=fields)
    return source


def manifest(variant, strip_y, boxes, url_w=None, url_d=None, plan=wind_art.DEFAULT_PLAN, showers=None, top_light=None, peek=None, lights=None,
             clock=24, temperature='celsius', rain='mm'):
    """`clock`: 24 (the default) or 12. The 12-hour manifest differs in the name and in the time: two time layers in the place
    of the one (time_layers_12). `temperature` ('celsius' or 'fahrenheit') and `rain` ('mm' or 'inch'): the name, the units in
    the URLs, and in a split kind (is_split) where the temperature comes from, how often it is fetched and the second wipe.
    Without URLs the manifest takes the place from the TV."""
    added = marks(clock, temperature, rain)[0]
    split = is_split(temperature, rain)
    default_w, default_d = weather_urls(temperature=temperature, rain=rain)
    url_w = default_w if url_w is None else url_w
    url_d = default_d if url_d is None else url_d
    id_, name = NAMES[variant]
    name += added
    top_light = layout.TOP_LIGHT if top_light is None else top_light
    url_w = with_mid(url_w)
    built = with_units(layers(strip_y, boxes, plan, showers, top_light, peek, lights), clock, temperature, rain)
    if clock == 12:
        at = [layer['id'] for layer in built].index('time')
        built[at:at + 1] = time_layers_12(built[at], temperature)
    temp = {'id': 'temp', 'path': 'current.temperature_2m', 'decimals': 0}
    return {
        'spec': 2,
        'theme': {'id': id_, 'name': name, 'author': AUTHOR, 'version': VERSION},
        'display': {'width': 240, 'height': 240, 'background': '#%02x%02x%02x' % layout.STRIP_COLOR},
        'data': [
            data_source('w', WEATHER_INTERVAL, with_top_light(url_w) if top_light else with_ground_light(url_w), ([] if split else [temp]) + [
                {'id': 'code', 'path': 'current.weather_code'},
                {'id': 'day', 'path': 'current.is_day'},
                {'id': 'wind', 'path': 'current.wind_speed_10m', 'decimals': 0},
                # An inch is 25 mm: one decimal would be too coarse.
                {'id': 'rain', 'path': 'current.precipitation', 'decimals': 2 if rain == 'inch' else 1},
                {'id': 'sun', 'path': 'current.terrestrial_radiation' if top_light else 'current.shortwave_radiation'},
                {'id': 'mid', 'path': 'current.cloud_cover_mid'}]),
            data_source('d', WEATHER_INTERVAL if split else DAILY_INTERVAL, url_d, ([temp] if split else []) + [
                {'id': 'hi', 'path': 'daily.temperature_2m_max.0', 'decimals': 0},
                {'id': 'lo', 'path': 'daily.temperature_2m_min.0', 'decimals': 0}]),
        ],
        'layers': built,
    }


def dumps(data):
    """One layer or data source per line, like the hand-written themes."""
    def one(v):
        return json.dumps(v, separators=(', ', ': '))
    head = {k: v for k, v in data.items() if k not in ('data', 'layers')}
    lines = ['{']
    for key, value in head.items():
        lines.append(f'  {json.dumps(key)}: {one(value)},')
    lines.append('  "data": [')
    lines.append(',\n'.join('    ' + one(d) for d in data['data']))
    lines.append('  ],')
    lines.append('  "layers": [')
    lines.append(',\n'.join('    ' + one(l) for l in data['layers']))
    lines.append('  ]')
    lines.append('}')
    return '\n'.join(lines) + '\n'
