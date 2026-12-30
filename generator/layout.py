"""The sky themes' numbers in one place: where things sit, the colours, the fonts.

The sky fills the top of the screen. A dark strip (hills or a city skyline: the two themes) takes the lower part and
carries the text. The left column is date, date, time and the right column is temperature, high/low, rain.

Everything the art modules and the manifest builder need is here, so a piece of art can be swapped by changing its module
and its entry in this file.
"""
import math

TOP = 148                       # the strip line: the text zone starts a little below it
SKY_HEIGHT = TOP + 2            # the sky rectangles run 2 rows under the line, the strip covers them
STRIP_COLOR = (14, 18, 28)      # the strip's flat colour (the display background is the same)
BACK_COLOR = (26, 32, 46)       # the far hills / the far buildings
WINDOW_COLOR = (44, 54, 74)     # the windows of the skyline as the strip draws them (dim; the lit ones are the layer "windows")

# Night lights (city only): the picture layer "windows" lights some of the window places that the strip draws in WINDOW_COLOR.
# It is shown at night (w.day is 0) only. It lights existing places and leaves the strip alone, so by day nothing differs.
# Every colour stays calmer than the amber of the temperature (under 0.75 of its brightness).
LIT_TONES = [(180, 134, 66), (152, 110, 56), (192, 150, 90)]    # three warm tones: amber, dim orange, pale gold
LIT_COOL = (146, 160, 184)      # a cool white window (a screen)
LIT_COOL_EVERY = 8              # every 8th lit place (counted from the fourth) is cool white: 5 of 38
LIT_COUNT = 38                  # how many window places light up (of the 75 in the picture: about half)
LIT_SEED = 21                   # the random order in which the places light up (its own generator: the order of the buildings is untouched)
LIT_BOTTOM = 144                # a lit window ends at this row at the lowest; the text zone starts at row 150

# Text colours: white time, amber temperature, pale grey small text. All above contrast 7 on the strip.
WHITE, AMBER, DIM = '#faf7ec', '#ffd678', '#c8ceda'

# Package fonts (Arvo Bold, SIL Open Font License): name -> (size, glyphs). The firmware allows four fonts in a package.
FONT_FILE = 'Arvo-Bold.ttf'
#
# Two font sizes: ONE big size for the time and the temperature and ONE small size for the four small lines.
#
# The glass of the screen ends at row 232.8 or so, so all text ink must end by row 231. The left column (date, date, time)
# has rows 150..231 = 82 rows: date line 1 takes 21 rows (with its descenders), 2 rows stay clear, date line 2 takes 17, then
# the gap, then the digits of the time. The big font is 45 px (35 rows of digits) and the gap between date line 2 and
# the time is 7 rows. tests/test_fit.py checks all of this with the real fonts.
BIG_SIZE = 45
FONTS = {
    'sky-big': (BIG_SIZE, '-0123456789:'),
    'sky-small': (20, ' -0123456789ADFJMNOSTWabcdeghilnoprtuvy./m'),
}

# The packages with a 12-hour clock (Sky Hills 12h, Sky City 12h) differ from the others in the text of the time and in the
# file the big font is made from. AM/PM is part of the time's text, so it follows the time closely. SkyClock-Bold.ttf is Arvo
# Bold with small raised A, P and M and a 3 px space (make_clock_font.py); its digits are Arvo's, so the line box is the same.
TIME_12 = '{hh}:{MM} {AMPM}'
CLOCK_FONT_FILE = 'SkyClock-Bold.ttf'
# On a very cold day the high/low line is wide ("-20/-25") and reaches into AM/PM. So while it prints a high of -10 or lower,
# a second time layer with 11 px AM/PM (the font sky-cold) takes the place of the usual one. Both have the same text and place.
COLD_FONT = 'sky-cold'
COLD_FONT_FILE = 'SkyClock11-Bold.ttf'
# The rules of the two layers read the fetched high (Open-Meteo sends one decimal); the line prints it with no decimals, half
# away from zero: -9.5 prints "-10" and -9.4 prints "-9". The second number is the next one above -9.5 that the firmware can
# hold (it compares floats), so there is no value for which both layers are drawn, or neither.
COLD_HIGH = -9.5                # the cold layer: from this value down
ABOVE_COLD_HIGH = -9.499999     # the usual layer: from this value up, and with no value
# A kind in °F: the fetched high is in °F, so the rule above follows what is printed. A high that prints as 100 or higher
# makes the line wide too, so the second layer takes over for it as well: a second range on the same rule. 99.5 prints "100".
HOT_HIGH = 99.5                 # °F: the second layer from this value up
BELOW_HOT_HIGH = 99.499992      # °F: the usual layer up to this value, the next float below 99.5
# Even the 11 px AM/PM reaches into a line like "104/100". So a 12-hour kind in °F has its right column (temperature,
# high/low, rain) 2 px further right than the other kinds: then at least 1 clear column is left, with every real pair, and 6
# to the screen's edge (at least 4 are needed).
RIGHT_X_12_FAHRENHEIT = 234
# The fonts of a 12-hour package that differ from FONTS or are added to them: name -> (font file, size, glyphs).
_CLOCK_GLYPHS = ' -0123456789:AMP'
CLOCK_FONTS = {'sky-big': (CLOCK_FONT_FILE, BIG_SIZE, _CLOCK_GLYPHS), COLD_FONT: (COLD_FONT_FILE, BIG_SIZE, _CLOCK_GLYPHS)}

# Text layers: id -> (x, y, anchor, value, font, colour). y is the top of the line box: the baseline (date lines 166 and 189,
# time 231; temperature 185, hi/lo 209, rain 231) minus the font's ascent (big 35, small 16).
# Tokens used: {DD} {MON} {YY} (date line 1), {WD} {WW} (line 2), {HH} {MM}, {w.temp}, {d.hi} {d.lo}, {w.rain}.
_BIG_ASCENT = 35
# The left column starts at x 10. At 100 mm of rain and more the line reads "100.0mm" (decimals 1), the widest text on the
# screen, and then only 4 columns are clear between it and the time; below 100 mm there are 6. This is accepted, and
# test_fit.py pins that gap of 4 (x 8 would give 6 and equal margins, but the left column stays at 10).
LEFT_X = 10
TEXTS = [
    ('time', LEFT_X, 231 - _BIG_ASCENT, 'top-left', '{HH}:{MM}', 'sky-big', WHITE),
    ('date-day', LEFT_X, 150, 'top-left', '{DD} {MON} {YY}', 'sky-small', DIM),
    ('date-week', LEFT_X, 173, 'top-left', '{WD} - W{WW}', 'sky-small', DIM),
    ('temp', 232, 150, 'top-right', '{w.temp}', 'sky-big', AMBER),
    ('hilo', 232, 193, 'top-right', '{d.hi}/{d.lo}', 'sky-small', DIM),
    ('rain-mm', 232, 215, 'top-right', '{w.rain}mm', 'sky-small', DIM),
]

# Sky colour by w.sun when it is the light at the ground (shortwave_radiation): the ground-light build.
SKY_STOPS = [(0, '#10192f'), (1, '#d9825b'), (60, '#d99aa6'), (150, '#7fb2e0'), (300, '#5a9fe6')]
SKY_NODATA = '#f2d21e'
GREY_STOPS = [(0, '#262626'), (20, '#6c7684')]
SUN_INPUT = (1, 60)             # w.sun range along which the sun rises (see SUN_FROM / SUN_TO)

# The top-light switch (on by default; `theme_json.manifest(top_light=False)` builds the ground-light theme): w.sun reads
# current.terrestrial_radiation (light at the top of the atmosphere, what the sun gives with no fog or cloud) instead of
# current.shortwave_radiation (at the ground, which fog and cloud lower).
# The numbers are a CHOICE: what the light at the top is, roughly, when a CLEAR sky lets through the ground value of the same step
# (W/m2, ground -> top: 20 -> 47, 60 -> 120, 150 -> 270, 300 -> 465). So a clear day looks the same in both builds. They must not be
# fitted to foggy or cloudy hours: that would only copy the dimming. The sun's height ends where the ground's does (60 -> 120) and
# starts at 10. The sky's first stop is 1: any light after sunrise is dawn. The colour stops are STEPS (no blend). Night (0) is
# the same.
TOP_SKY_STOPS = [(0, '#10192f'), (1, '#d9825b'), (120, '#d99aa6'), (270, '#7fb2e0'), (465, '#5a9fe6')]
TOP_GREY_STOPS = [(0, '#262626'), (47, '#6c7684')]
TOP_SUN_INPUT = (10, 120)
TOP_LIGHT = True

# Weather rules (WMO codes).
CLEAR_CODES = [[0, 2], [80, 82], [85, 86]]

# Fog over the sky the weather model says is above it. The codes whose sky depends on the middle cloud layer (w.mid,
# percent): with LOW middle cloud (below FOG_MID_HIGH) the normal sky is drawn, with the sun (day) or the moon and stars
# (night) shining through the fog bands; with HIGH middle cloud, or no value, the grey sky and the big cloud as for overcast.
# FOG_MID_HIGH is a choice: half the sky covered by the middle layer.
# This list is the ONLY place that names the fog codes (see not_in and theme_json.layers).
FOG_CODES = [[45, 48]]
FOG_MID_HIGH = 50
# The switch: True puts the shower codes in the same rule, so showers with LOW middle cloud get the blue sky too. It is on:
# showers under HIGH middle cloud get the grey sky (the peek layer below shows the sun and the moon over it).
SHOWER_CODES = [[80, 82], [85, 86]]
SHOWERS_BY_MID = True
# The peek layer (a switch, on): it adds the layer sky-grey-showers. Showers under HIGH middle cloud get their grey
# sky from it, drawn UNDER the moon and the sun, so the sun by day and the moon by night peek over the grey sky; sky-grey-fog
# is then for the fog codes alone and still covers the sun and the moon. It has no effect when SHOWERS_BY_MID is off.
SHOWERS_SUN_PEEK = True


def not_in(ranges, first):
    """The codes from `first` up that are NOT in `ranges` (sorted, whole numbers): the complement, as ranges."""
    out, at = [], first
    for lo, hi in sorted(ranges):
        if lo > at:
            out.append([at, lo - 1])
        at = max(at, hi + 1)
    out.append([at, None])
    return out


RAIN_CODES = [[51, 57], [61, 67], [95, None]]
SNOW_CODES = [[71, 73], [75, 75], [77, 77]]

# Sun and moon are the 36 px sprites shown at 2x (72 px).
SUN_SIZE = 72
SUN_FROM, SUN_TO = (20, 92), (150, 20)    # the sun rises along this line while w.sun runs along TOP_SUN_INPUT (ground light: SUN_INPUT)
MOON_BOX = (142, 12, 72, 72)

# Clouds, drawn at their size, not scaled. The pictures only bob (cloud_art.py); the layer's x is bound to time.second, so the
# cloud drifts once a minute, right to left: the wind comes from the RIGHT (the rain's slant and the other art read that way
# too). The engine allows two points in a binding, so it is one straight line per minute (cloud_ramp below) from wholly off
# the right edge (second 0) to wholly off the left edge (second 59); the jump back at the minute's turn happens off the screen.
# Each cloud stands at its place x at one second (`at`).
# name: (x of the place, y, layer height = the cloud's height + 2 px of bob, width of the ink, second of the place).
# cloud-small: few clouds (code 1). cloud-small-p: the partly cloudy one (same pictures); with cloud-second it touches the sun
# at second 30. Only these fair-weather clouds drift: the clouds of rain, snow, thunder, fog, overcast and showers stand still,
# or the rain would fall from nothing when the cloud drifts away. They are ONE layer, cloud-big, in a fixed box: group 0 of its
# pictures is the overcast clouds (the codes from 3 up without the showers; the fog codes have the same clouds in a layer of their
# own, cloud-big-fog), group 1 two separate clouds for the showers (80-82, 85-86).
CLOUDS = {'cloud-small': (14, 44, 54, 96, 39), 'cloud-small-p': (64, 48, 54, 96, 30), 'cloud-second': (144, 72, 42, 80, 30)}
CLOUD_BIG = (14, 14, 210, 80)       # x, y, width, height of the box (both picture groups)
BIG_OVERCAST_X = 8                  # the overcast clouds' left edge inside the box (screen x 22)
BIG_SHOWERS = ((0, 16), (130, 26))  # the two showers clouds' places inside the box: small one, second one (x, y)


def cloud_ramp(name):
    """(x at second 0, x at second 59) of a cloud's drift: a straight line through its place at its second, wholly off
    the RIGHT edge at the start and wholly off the LEFT edge at the end (the wind comes from the right), as slow as that
    allows."""
    x0, _, _, w, at = CLOUDS[name]
    speed = max((240 - x0) / at, (x0 + w) / (59 - at))
    start = math.ceil(x0 + at * speed)
    end = math.floor(start + (x0 - start) * 59 / at)
    return start, end

# The wide effects are drawn twice, side by side: (x of the left tile, x of the right tile), tile width.
# Rain and snow start at y 82, at the lower edge of the big cloud (its underside is at y 94), showers at the two small clouds.
TILE_XS = (22, 120)
TILE_W = 98
PRECIP_Y, PRECIP_H, SHOWERS_Y = 82, 50, 70
# The fog in the foreground (over the strip's top, above the text) is 120 wide: two tiles. The banks
# repeat every 40 and 20 px (120 = 3 x 40), so the tiles join and the loop closes after 8 pictures.
FOG_Y, FOG_H, FOG_W, FOG_XS = 96, 64, 120, (0, 120)

# The bolt (a bolt alone, no flash box, starting at the cloud).
THUNDER_BOX = (71, 62, 98, 76)
# The wind: streaks over the sky (two 120 px tiles), swaying pines or antennas and a windsock or a flag on the strip.
# Wind levels: calm below 19.5 km/h, light up to 39, strong from 39.
WIND_LIGHT, WIND_STRONG = 19.5, 39
STREAK_BOX_H = 136
FLAG_COLORS = {'amber': (255, 214, 120), 'grey': (200, 206, 218)}   # the city flag: one plain colour, no stripes
FLAG_DEFAULT = 'amber'
STALE_BOX = (0, TOP, 240, 240 - TOP)
STARS_H = 124                   # the star picture's height: the stars stay above the hills
