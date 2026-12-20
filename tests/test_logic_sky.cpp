// The sky themes on the firmware's own engine: which layer shows for which weather, the 21 states,
// the sky colour, the sun's place, the picture groups, the moon, the hi/lo and rain lines (always both shown), the stale wipe, the texts, and the limits of the firmware (<= 40 layers, <= 4 fonts).
// It states the design, not the manifest.
//
// Run it with tests/run.sh (it builds this file with the engine of smalltv-mod at the layer limit of the firmware).
#include "ThemeEngine.h"
#include <ArduinoJson.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <fstream>
#include <set>
#include <sstream>
#include <string>
#include <vector>
using namespace smalltv;

static int failures = 0, checks = 0;
static Theme theme;
static JsonDocument doc;
static std::vector<std::string> ids;

static void fail(const std::string& what) {
  printf("FAIL %s\n", what.c_str());
  ++failures;
}
static void expect(bool ok, const std::string& what) {
  ++checks;
  if (!ok) fail(what);
}
static int indexOf(const std::string& id) {
  for (size_t i = 0; i < ids.size(); ++i) if (ids[i] == id) return (int)i;
  return -1;
}
static std::string num(long v) { return std::to_string(v); }
static uint16_t rgb565(int r, int g, int b) { return (uint16_t)(((r & 0xf8) << 8) | ((g & 0xfc) << 3) | (b >> 3)); }

static tm clockAt(int hour, int minute, int second, int year = 2026, int month = 11, int day = 7) {
  tm t{};
  t.tm_year = year - 1900; t.tm_mon = month - 1; t.tm_mday = day;
  t.tm_hour = hour; t.tm_min = minute; t.tm_sec = second;
  t.tm_isdst = 0;
  timegm(&t);   // fills tm_wday and tm_yday
  return t;
}

using V = std::vector<ThemeValue>;

struct Rig {
  Engine engine;
  Rig(const V& values, const tm* time = nullptr) {
    engine.setTheme(theme, 0);
    engine.setValues(values);
    engine.update(0, time);
  }
  LayerView at(const char* id) const { return engine.states()[indexOf(id)]; }
  bool visible(const char* id) const { return indexOf(id) >= 0 && at(id).resolved.visible; }
  int frame(const char* id) const { return indexOf(id) < 0 ? -1 : at(id).frame; }
  std::string text(const char* id) const { return indexOf(id) < 0 ? std::string("<no layer ") + id + ">" : engine.states()[indexOf(id)].text; }
};
static bool shows(const V& values, const char* id) {
  Rig rig(values);
  return rig.visible(id);
}

// Every layer whose visibility depends on the weather (the two tiles of a wide effect are listed apart).
// The peek build (layout.SHOWERS_SUN_PEEK, on by default, 35 layers; the third argument "peek", also the default
// without it) has one more layer than the plain build ("plain", 34 layers): "sky-grey-showers", which main() adds to this list.
static std::vector<const char*> switched = {
  "sky-grey", "stars", "moon", "sun", "sky-grey-fog", "cloud-small", "cloud-small-p", "cloud-second", "cloud-big", "cloud-big-fog", "fog-a", "fog-b", "rain-a", "rain-b",
  "snow-a", "snow-b", "showers-a", "showers-b", "snow-showers-a", "snow-showers-b", "thunder", "streaks-a", "streaks-b"};
static bool peek = true;      // the default build is the peek build; main() sets it false for "plain"
// Sky City (id sky-city) has one more layer than Sky Hills: "windows", the lit windows of the skyline. It is shown while w.day is 0
// (at night) and hidden by day and while there is no w.day (no weather yet). main() reads the theme's id and adds it to `switched`.
static bool city = false;

// The design, as a function: which weather layers show for a code (-1: not fetched) and day (1, 0, -1: not fetched).
// Written from the rules of the design, not read from the manifest.
static bool inr(int v, int lo, int hi) { return v >= lo && v <= hi; }
// Fog (45-48) looks at w.mid (middle cloud, percent; -1: not fetched): below 50 the normal sky shows through the fog (no grey
// sky, no big cloud; sun by day, moon and stars at night); from 50 up, or with no value, the grey sky and the big cloud as
// for overcast. sky-grey-fog and cloud-big-fog are those two for fog; sun, moon and stars are still "shown" under the grey.
static std::set<std::string> expected(int code, int day, int mid = -1) {
  std::set<std::string> s;
  const bool known = code >= 0;
  const bool fog = known && inr(code, 45, 48);
  // The shower codes (80-82, 85-86) look at w.mid in the same way for the SKY: blue sky with low mid, the
  // grey sky (sky-grey-fog, over the sun) with high mid or none. Their big cloud (cloud-big's second group) is drawn either way.
  const bool shower = known && (inr(code, 80, 82) || inr(code, 85, 86));
  const bool midCode = fog || shower;
  const bool high = mid < 0 || mid >= 50;
  const bool fogHigh = fog && high;
  const bool clear = known && (inr(code, 0, 2) || inr(code, 80, 82) || inr(code, 85, 86));
  if (known && code >= 3 && !midCode) s.insert("sky-grey");
  // With the peek variant the showers' grey sky is its own layer, drawn UNDER the moon and the sun (they peek over it);
  // the fog's grey sky is over them.
  if (midCode && high) s.insert(peek && shower ? "sky-grey-showers" : "sky-grey-fog");
  if (fogHigh) s.insert("cloud-big-fog");
  if (day == 0 && known && (inr(code, 0, 2) || midCode)) s.insert("stars");
  if ((day == 0 || day < 0) && (clear || fog || !known)) s.insert("moon");
  if ((clear || fog) && (day == 1 || day < 0)) s.insert("sun");
  // Only the fair-weather clouds drift: few clouds (1) one small cloud, partly cloudy (2) a small and a second cloud, placed
  // to touch the sun. From code 3 up (overcast, fog, rain, snow, thunder, showers) cloud-big stands still: one picture group
  // is the overcast clouds, the other the two showers clouds (codes 80-82, 85-86).
  if (known && code == 1) s.insert("cloud-small");
  if (known && code == 2) { s.insert("cloud-small-p"); s.insert("cloud-second"); }
  if (known && code >= 3 && !fog) s.insert("cloud-big");
  const auto both = [&](bool on, const char* a, const char* b) { if (on) { s.insert(a); s.insert(b); } };
  both(known && inr(code, 45, 48), "fog-a", "fog-b");
  both(known && (inr(code, 51, 57) || inr(code, 61, 67) || code >= 95), "rain-a", "rain-b");
  both(known && (inr(code, 71, 73) || code == 75 || code == 77), "snow-a", "snow-b");
  both(known && inr(code, 80, 82), "showers-a", "showers-b");
  both(known && inr(code, 85, 86), "snow-showers-a", "snow-showers-b");
  if (known && code >= 95) s.insert("thunder");
  if (city && day == 0) s.insert("windows");      // at night, with or without a weather code
  return s;
}

static V world(int code, int day, const char* wind = nullptr, int mid = -1) {
  V v;
  if (code >= 0) v.push_back({"w.code", num(code)});
  if (day >= 0) v.push_back({"w.day", num(day)});
  if (wind) v.push_back({"w.wind", wind});
  if (mid >= 0) v.push_back({"w.mid", num(mid)});
  return v;
}

static void compare(const std::string& name, const Rig& rig, const std::set<std::string>& want) {
  for (const char* id : switched) {
    if (indexOf(id) < 0) { fail(name + ": no layer \"" + id + "\""); continue; }
    const bool drawn = rig.visible(id), wanted = want.count(id) > 0;
    expect(drawn == wanted, name + ": " + id + " is " + (drawn ? "drawn" : "hidden") + ", expected " + (wanted ? "drawn" : "hidden"));
  }
}

// ---- limits of the firmware ---------------------------------------------------------------------------
static void testLimits() {
  // The engine here is built with the layer limit of the firmware (THEME_MAX_LAYERS 40, see run.sh). The theme has 34 layers without the peek layer.
  const size_t want = (peek ? 35 : 34) + (city ? 1 : 0);
  expect(ids.size() == want, "the theme has " + num(ids.size()) + " layers, expected " + num(want) + " (the base theme + sky-grey-fog + cloud-big-fog" + (peek ? " + sky-grey-showers" : "") + (city ? " + windows)" : ")"));
  expect((indexOf("windows") >= 0) == city, std::string("the layer windows is ") + (indexOf("windows") >= 0 ? "there" : "missing") + ", the theme is " + (city ? "the city" : "not the city"));
  if (city) expect(indexOf("windows") == indexOf("strip") + 1 && indexOf("windows") + 1 == indexOf("sway"), "the windows come right after the strip and before the sway layer");
  expect((indexOf("sky-grey-showers") >= 0) == peek, std::string("the layer sky-grey-showers is ") + (indexOf("sky-grey-showers") >= 0 ? "there" : "missing") + ", the layout asks for the " + (peek ? "peek" : "plain") + " build");
  expect(ids.size() <= 40, "more than 40 layers");
  expect(theme.fonts.size() == 2, "the theme uses " + num(theme.fonts.size()) + " package fonts, expected 2 (the firmware allows 4)");
  for (size_t i = 0; i < ids.size(); ++i)
    for (size_t j = i + 1; j < ids.size(); ++j) if (ids[i] == ids[j]) fail("layer id twice: " + ids[i]);
  expect(doc["display"]["width"] == 240 && doc["display"]["height"] == 240, "display is 240 x 240");
}

// ---- the 21 states ---------------------------------------------------------------------------------
struct State {
  const char* name;
  const char* code;   // nullptr: not fetched
  const char* day;
  const char* wind;
  const char* sun;
  std::set<std::string> shown;
  bool stale;
};
static void testStates() {
  const std::set<std::string> rain = {"sky-grey", "cloud-big", "rain-a", "rain-b"};
  const auto plus = [](std::set<std::string> s, std::set<std::string> more) { s.insert(more.begin(), more.end()); return s; };
  // Showers with no w.mid (as with high middle cloud): the grey sky is sky-grey-fog, drawn over the sun (the sun does not peek out).
  // With the peek variant that grey sky is sky-grey-showers, under the sun: the sun peeks out.
  const std::set<std::string> showerSky = {peek ? "sky-grey-showers" : "sky-grey-fog", "sun", "cloud-big"};
  const State states[] = {
    {"clear day", "0", "1", "10", "300", {"sun"}, false},
    {"few clouds", "1", "1", "12", "250", {"sun", "cloud-small"}, false},
    {"partly cloudy", "2", "1", "14", "180", {"sun", "cloud-small-p", "cloud-second"}, false},
    {"overcast", "3", "1", "12", "60", {"sky-grey", "cloud-big"}, false},
    {"fog (no w.mid: as overcast)", "45", "1", "3", "40", {"sky-grey-fog", "cloud-big-fog", "sun", "fog-a", "fog-b"}, false},
    {"drizzle", "51", "1", "8", "50", rain, false},
    {"light rain", "61", "1", "15", "40", rain, false},
    {"heavy rain", "65", "1", "30", "30", plus(rain, {"streaks-a", "streaks-b"}), false},
    {"showers", "80", "1", "22", "120", plus(showerSky, {"showers-a", "showers-b", "streaks-a", "streaks-b"}), false},
    {"snow", "71", "1", "6", "60", {"sky-grey", "cloud-big", "snow-a", "snow-b"}, false},
    {"heavy snow", "75", "1", "10", "30", {"sky-grey", "cloud-big", "snow-a", "snow-b"}, false},
    {"snow showers", "85", "1", "14", "100", plus(showerSky, {"snow-showers-a", "snow-showers-b"}), false},
    {"thunderstorm", "95", "1", "15", "30", plus(rain, {"thunder"}), false},
    {"light wind", "1", "1", "25", "250", {"sun", "cloud-small", "streaks-a", "streaks-b"}, false},
    {"strong wind", "2", "1", "45", "200", {"sun", "cloud-small-p", "cloud-second", "streaks-a", "streaks-b"}, false},
    {"clear night", "0", "0", "5", "0", {"stars", "moon"}, false},
    {"overcast night", "3", "0", "9", "0", {"sky-grey", "cloud-big"}, false},
    {"dusk", "0", "1", "6", "8", {"sun"}, false},
    {"dawn", "0", "1", "6", "40", {"sun"}, false},
    {"no data yet", nullptr, nullptr, nullptr, nullptr, {"moon"}, true},
    {"stale", "0", "1", "10", "300", {"sun"}, true},
  };
  expect(sizeof(states) / sizeof(states[0]) == 21, "the table lists 21 states");
  for (const State& s : states) {
    V v;
    if (s.code) v.push_back({"w.code", s.code});
    if (s.day) v.push_back({"w.day", s.day});
    if (s.wind) v.push_back({"w.wind", s.wind});
    if (s.sun) v.push_back({"w.sun", s.sun});
    if (s.code) v.push_back({"w.age", s.stale ? "90" : "3"});
    Rig rig(v);
    std::set<std::string> shown = s.shown;
    if (city && s.day && strcmp(s.day, "0") == 0) shown.insert("windows");
    compare(s.name, rig, shown);
    expect(rig.visible("stale-wipe") == s.stale, std::string(s.name) + ": the stale wipe is " + (rig.visible("stale-wipe") ? "on" : "off") + ", expected " + (s.stale ? "on" : "off"));
    for (const char* always : {"sky", "strip", "time", "date-day", "date-week", "temp", "hilo", "rain-mm"}) expect(rig.visible(always), std::string(s.name) + ": " + always + " must always show");
  }
}

// ---- every code, by day, by night and with no day value ----------------------------------------------
static void testCodeSweep() {
  int cases = 0;
  for (int code = -1; code <= 99; ++code)
    for (int day : {1, 0, -1}) {
      Rig rig(world(code, day));
      compare("code " + num(code) + " day " + num(day), rig, expected(code, day));
      ++cases;
    }
  expect(cases == 303, "code sweep ran " + num(cases) + " cases");
  // The fog codes with a middle-cloud value: the same sweep for every w.mid (0, 49 low; 50, 100 high), all codes.
  int midCases = 0;
  for (int mid : {0, 20, 49, 50, 75, 100})
    for (int code = 0; code <= 99; ++code)
      for (int day : {1, 0, -1}) {
        Rig rig(world(code, day, nullptr, mid));
        compare("code " + num(code) + " day " + num(day) + " mid " + num(mid), rig, expected(code, day, mid));
        ++midCases;
      }
  expect(midCases == 1800, "mid sweep ran " + num(midCases) + " cases");
  // The two sky colours of fog: with low middle cloud the blue sky is the only one, the fog's picture is the same.
  Rig lowMid(world(45, 1, nullptr, 20));
  expect(lowMid.visible("sky") && !lowMid.visible("sky-grey") && !lowMid.visible("sky-grey-fog") && !lowMid.visible("cloud-big") && !lowMid.visible("cloud-big-fog"),
         "fog with low middle cloud: blue sky only, no grey, no big cloud");
  Rig night(world(48, 0, nullptr, 0));
  expect(night.visible("moon") && night.visible("stars") && !night.visible("sky-grey-fog"), "fog at night with low middle cloud: moon and stars");
  expect(indexOf("sun") < indexOf("sky-grey-fog") && indexOf("sky-grey-fog") < indexOf("cloud-small") && indexOf("cloud-big") < indexOf("cloud-big-fog"),
         "order: sun, moon and stars are under sky-grey-fog, which is under the clouds");
  if (peek)
    expect(indexOf("stars") < indexOf("sky-grey-showers") && indexOf("sky-grey-showers") < indexOf("moon") && indexOf("moon") < indexOf("sun") && indexOf("sun") < indexOf("sky-grey-fog"),
           "order (peek): stars, sky-grey-showers, moon, sun, sky-grey-fog (the showers' grey sky is over the stars and under the moon and the sun)");
  // The two tiles of a wide effect always agree.
  for (int code = 0; code <= 99; ++code) {
    Rig rig(world(code, 1));
    for (const char* name : {"fog", "rain", "snow", "showers", "snow-showers"}) {
      const std::string a = std::string(name) + "-a", b = std::string(name) + "-b";
      expect(rig.visible(a.c_str()) == rig.visible(b.c_str()), "code " + num(code) + ": the tiles of " + name + " differ");
    }
  }
}

// ---- the peek variant: showers under high middle cloud -------------------------------------------------
// Written from the design (not from expected()): showers with HIGH middle cloud (50 up, or no value) get a grey sky that the sun
// (day) and the moon (night) peek over. The stars are covered.
static uint16_t fillOf(const char* id, const V& values);
static void testPeek() {
  if (!peek) return;
  if (indexOf("sky-grey-showers") < 0) { fail("peek: the manifest has no layer sky-grey-showers"); return; }
  const int showerCodes[] = {80, 81, 82, 85, 86};
  for (int code : showerCodes) {
    for (int mid : {-1, 50, 75, 100}) {
      const std::string what = "peek: code " + num(code) + " mid " + num(mid);
      Rig day(world(code, 1, nullptr, mid));
      expect(day.visible("sky-grey-showers") && day.visible("sun") && !day.visible("sky-grey-fog") && !day.visible("sky-grey"), what + " day: the grey sky under the sun, not the fog's");
      expect(!day.visible("moon") && !day.visible("stars"), what + " day: no moon or stars");
      Rig night(world(code, 0, nullptr, mid));
      expect(night.visible("sky-grey-showers") && night.visible("moon") && !night.visible("sun") && !night.visible("sky-grey-fog"), what + " night: the grey sky under the moon");
      expect(night.visible("stars") && indexOf("stars") < indexOf("sky-grey-showers"), what + " night: the stars are drawn but under the grey sky");
      expect(day.visible("cloud-big") && !day.visible("cloud-big-fog"), what + ": the showers' clouds");
    }
    for (int mid : {0, 20, 49}) {
      Rig day(world(code, 1, nullptr, mid));
      expect(!day.visible("sky-grey-showers") && !day.visible("sky-grey-fog") && !day.visible("sky-grey") && day.visible("sun"), "peek: code " + num(code) + " mid " + num(mid) + ": low middle cloud keeps the blue sky");
    }
  }
  // No other code uses the layer (fog keeps sky-grey-fog over the sun and the moon).
  int used = 0;
  for (int code = -1; code <= 99; ++code)
    for (int mid : {-1, 0, 49, 50, 100})
      for (int day : {1, 0, -1}) {
        const bool shower = code == 80 || code == 81 || code == 82 || code == 85 || code == 86;
        Rig rig(world(code, day, nullptr, mid));
        if (rig.visible("sky-grey-showers") && !(shower && (mid < 0 || mid >= 50)) && ++used <= 5)
          fail("peek: the showers' grey sky is drawn for code " + num(code) + " day " + num(day) + " mid " + num(mid));
      }
  expect(used == 0, "peek: the showers' grey sky is drawn for another weather " + num(used) + " times");
  Rig fog(world(45, 1, nullptr, 80));
  expect(fog.visible("sky-grey-fog") && !fog.visible("sky-grey-showers") && indexOf("sun") < indexOf("sky-grey-fog"), "peek: fog with high middle cloud: sky-grey-fog covers the sun");
  // It is the same grey as sky-grey.
  for (const char* sun : {"0", "46", "47", "300", "1300"})
    expect(fillOf("sky-grey-showers", V{{"w.sun", sun}}) == fillOf("sky-grey", V{{"w.sun", sun}}), std::string("peek: sky-grey-showers has the colour of sky-grey at w.sun ") + sun);
}

// ---- the wind slots ----------------------------------------------------------------------------------
static std::string tenths(int v) {
  char b[24];
  snprintf(b, sizeof b, "%d.%d", v / 10, v % 10);
  return b;
}
// Wind level: 0 calm (below 19.5 km/h or no value), 1 light (19.5 up to 39), 2 strong (39 and up).
static int levelOf(int tenthsKmh) { return tenthsKmh >= 390 ? 2 : tenthsKmh >= 195 ? 1 : 0; }
// Pictures per wind group and the fps, read from the theme (the wind art comes in plans: the full art or the halved one the
// theme is built with, wind_art.PLANS; the package holds at most 256 entries).
static int groupOf(const char* id) { return doc["layers"][indexOf(id)]["bind"]["frame"]["group"].as<int>(); }
static int fpsOf(const char* id) { return doc["layers"][indexOf(id)]["fps"].as<int>(); }
static void testWind() {
  // The streaks show from light wind on and pick their group (the first light, the second strong); the sway layer
  // and the flag layer always show and pick calm, light or strong.
  const int swayG = groupOf("sway"), flagG = groupOf("flag"), streakG = groupOf("streaks-a");
  expect(swayG > 0 && flagG > 0 && streakG > 0 && groupOf("streaks-b") == streakG, "the wind layers have frame groups");
  int wrong = 0;
  for (int t = 0; t <= 600; ++t) {
    const std::string w = tenths(t);
    Rig rig(V{{"w.wind", w}});
    const int level = levelOf(t);
    const bool streaks = rig.visible("streaks-a") && rig.visible("streaks-b");
    const bool none = !rig.visible("streaks-a") && !rig.visible("streaks-b");
    const bool ok = (level > 0 ? streaks : none) && rig.visible("sway") && rig.visible("flag") &&
                    rig.frame("sway") / swayG == level && rig.frame("flag") / flagG == level &&
                    (level == 0 || (rig.frame("streaks-a") / streakG == level - 1 && rig.frame("streaks-b") / streakG == level - 1));
    if (!ok && ++wrong <= 5) fail("wind " + w + ": wrong layers or groups for level " + num(level));
  }
  expect(wrong == 0, "wind sweep 0.0 .. 60.0: " + num(wrong) + " values wrong");
  const struct { const char* w; int level; } edges[] = {{"19.4999", 0}, {"19.5", 1}, {"38.9999", 1}, {"39", 2}, {"39.0001", 2}, {"0", 0}, {"150", 2}};
  for (const auto& e : edges) {
    Rig rig(V{{"w.wind", e.w}});
    expect(rig.visible("streaks-a") == (e.level > 0) && rig.frame("sway") / swayG == e.level && rig.frame("flag") / flagG == e.level, std::string("wind edge ") + e.w);
  }
  // No wind value: no streaks, the trees and the flag stand calm.
  Rig none(V{});
  expect(!none.visible("streaks-a") && !none.visible("streaks-b"), "no wind value: no streaks");
  expect(none.visible("sway") && none.visible("flag") && none.frame("sway") == 0 && none.frame("flag") == 0, "no wind value: sway and flag calm");
  // Whatever the weather and the time of day.
  expect(shows(V{{"w.wind", "25"}, {"w.code", "65"}, {"w.day", "0"}}, "streaks-a"), "light wind in rain at night");
  expect(shows(V{{"w.wind", "45"}, {"w.code", "0"}, {"w.day", "1"}}, "streaks-b"), "strong wind on a clear day");
  // The streaks play at their fps through the pictures of their group (strong wind: the second group); sway and flag step through theirs.
  Engine engine;
  engine.setTheme(theme, 0);
  engine.setValues({{"w.wind", "45"}});
  const int fps = fpsOf("streaks-a");
  bool ok = fps > 0;
  for (int step = 0; ok && step < 2 * streakG + 6; ++step) {
    engine.update((uint32_t)(step * (1000 / fps + 1) + 20), nullptr);   // a picture every 1000 / fps ms (rounded up: 84 ms at 12 fps)
    const int f = engine.states()[indexOf("streaks-a")].frame;
    ok = f >= streakG && f < 2 * streakG && f - streakG == step % streakG;
    if (!ok) fail("streaks: step " + num(step) + " shows frame " + num(f) + ", expected " + num(streakG + step % streakG));
  }
  expect(ok, "strong streaks step through the " + num(streakG) + " pictures of their group at " + num(fps) + " fps");
}

// ---- where the clouds sit ---------------------------------------------------------------------------
static void testClouds() {
  // y is fixed for every cloud.
  const struct { const char* code; const char* layer; int y; } at[] = {
    {"1", "cloud-small", 44}, {"2", "cloud-second", 72}, {"2", "cloud-small-p", 48}, {"3", "cloud-big", 14}, {"81", "cloud-big", 14}};
  for (const auto& p : at) {
    Rig rig(V{{"w.code", p.code}});
    const int y = rig.at(p.layer).resolved.y;
    expect(abs(y - p.y) <= 1, std::string("code ") + p.code + ": " + p.layer + " is at y " + num(y) + ", expected " + num(p.y));
  }
  // The clouds of rain, snow, thunder, fog, overcast and showers stand still: cloud-big is at x 14 at every second
  // (otherwise the rain would fall from nothing). Codes 63 (rain) and 81 (showers), and more.
  // Fog (45, no w.mid: as overcast) draws the same cloud as the layer cloud-big-fog.
  for (const char* code : {"3", "45", "63", "75", "81", "85", "95"})
    for (int second : {0, 1, 15, 30, 45, 59}) {
      const tm t = clockAt(12, 30, second);
      Rig rig(V{{"w.code", code}}, &t);
      const char* big = std::string(code) == "45" ? "cloud-big-fog" : "cloud-big";
      expect(rig.visible(big) && rig.at(big).resolved.x == 14, std::string("code ") + code + " second " + num(second) + ": " + big + " is at x " + num(rig.at(big).resolved.x) + ", it must stand at 14");
    }
  // cloud-big's picture group follows the code: 0 overcast clouds, 1 the two showers clouds (80-82, 85-86).
  for (int code = 3; code <= 99; ++code) {
    Rig rig(V{{"w.code", num(code)}});
    const int want = inr(code, 80, 82) || inr(code, 85, 86) ? 1 : 0;
    expect(rig.frame("cloud-big") / 12 == want, "code " + num(code) + ": cloud-big group " + num(rig.frame("cloud-big") / 12) + ", expected " + num(want));
  }
  // The wind comes from the RIGHT, so the fair-weather clouds drift right to left with the clock, a lap a
  // minute, in every wind: x is a straight line in time.second from xs at second 0 (wholly off the right edge) to xe at
  // second 59 (wholly off the left edge), so a cloud leaves on the left and comes in on the right. Each cloud stands at its
  // place at one second. Written from the design numbers: layer, code that shows it, ink width, place x, second of the place,
  // xs, xe.
  const struct { const char* layer; const char* code; int w, x0, at, xs, xe; } clouds[] = {
    {"cloud-small", "1", 96, 14, 39, 240, -102}, {"cloud-small-p", "2", 96, 64, 30, 240, -107},
    {"cloud-second", "2", 80, 144, 30, 376, -81}};
  for (const auto& c : clouds) {
    int previous = 100000;
    bool ok = true;
    for (int second = 0; second < 60; ++second) {
      const tm t = clockAt(12, 30, second);
      Rig rig(V{{"w.code", c.code}}, &t);
      const int x = rig.at(c.layer).resolved.x;
      const double line = c.xs + (c.xe - c.xs) * second / 59.0;
      if (abs(x - line) > 1.0 || x > previous) ok = false;     // on the line, and never to the right of a second ago
      if (second == c.at && abs(x - c.x0) > 1) fail(std::string(c.layer) + ": at second " + num(c.at) + " it is at x " + num(x) + ", its place is x " + num(c.x0));
      if (second == 0 && x < 240) fail(std::string(c.layer) + ": at second 0 it must be wholly off the right edge, x is " + num(x));
      if (second == 59 && x > -c.w) fail(std::string(c.layer) + ": at second 59 it must be wholly off the left edge, x is " + num(x));
      previous = x;
    }
    expect(ok, std::string(c.layer) + ": x must follow the straight line from " + num(c.xs) + " to " + num(c.xe) + " over the minute and never move right");
    // The same in every wind and every hour: nothing but the clock moves it.
    for (const char* wind : {"0", "25", "60"}) {
      const tm t = clockAt(3, 7, 30);
      Rig rig(V{{"w.code", c.code}, {"w.wind", wind}}, &t);
      expect(abs(rig.at(c.layer).resolved.x - (c.xs + (c.xe - c.xs) * 30 / 59.0)) <= 1.0, std::string(c.layer) + ": the wind must not change its place");
    }
    // No clock yet: it stays at its place.
    Rig none(V{{"w.code", c.code}});
    expect(none.at(c.layer).resolved.x == c.x0, std::string(c.layer) + ": with no clock it stays at x " + num(c.x0) + ", it is at " + num(none.at(c.layer).resolved.x));
  }
  // The wrap: from the last second of a minute to the first of the next, it goes from off the left to off the right.
  {
    Engine engine;
    engine.setTheme(theme, 0);
    engine.setValues({{"w.code", "2"}});
    const tm a = clockAt(12, 0, 59), b = clockAt(12, 1, 0);
    engine.update(0, &a);
    const int before = engine.states()[indexOf("cloud-small-p")].resolved.x;
    engine.update(1000, &b);
    const int after = engine.states()[indexOf("cloud-small-p")].resolved.x;
    expect(before <= -96 && after >= 240, "the wrap: off the left edge (" + num(before) + ") to off the right edge (" + num(after) + ")");
  }
  // The pictures only bob: they play at 1 fps through 12 pictures, whatever the wind.
  Rig bob(V{{"w.code", "3"}, {"w.wind", "45"}});
  expect(bob.frame("cloud-big") >= 0 && bob.frame("cloud-big") < 24, "cloud-big has 24 pictures (two groups of 12), whatever the wind");
  // Rain and snow start under the big cloud, showers under the small ones; the fog sits over the strip's top.
  Rig rig(V{{"w.code", "61"}});
  expect(rig.at("rain-a").resolved.y == 82 && rig.at("rain-b").resolved.y == 82, "rain starts at y 82");
  Rig sh(V{{"w.code", "80"}});
  expect(sh.at("showers-a").resolved.y == 70, "showers start at y 70");
  expect(indexOf("strip") < indexOf("fog-a") && indexOf("fog-b") < indexOf("time"), "fog is drawn over the strip and under the text");
}

// ---- the sky colour and the sun's place --------------------------------------------------------------
static uint16_t fillOf(const char* id, const V& values) {
  Rig rig(values);
  return rig.at(id).resolved.fill;
}
// What w.sun means: the light at the ground (shortwave_radiation, the ground-light build) or the light at the top of the atmosphere
// (terrestrial_radiation, layout.TOP_LIGHT, the default). The numbers below are the design for each; the mode
// comes from the manifest (the path of the data field "sun") and run.sh passes the mode layout.py asks for as a second
// argument, so a folder built the other way fails at once instead of drifting.
static bool topLight = true;
static void testSky() {
  struct Sky { const char* sun; int r, g, b; };
  struct Pos { const char* sun; int x, y; };
  // top: stops 1 / 120 / 270 / 465 (colour steps), grey step 47, sun rising along 10..120
  static const Sky skyTop[] = {
    {"0", 0x10, 0x19, 0x2f}, {"1", 0xd9, 0x82, 0x5b}, {"119", 0xd9, 0x82, 0x5b}, {"120", 0xd9, 0x9a, 0xa6}, {"269", 0xd9, 0x9a, 0xa6},
    {"270", 0x7f, 0xb2, 0xe0}, {"464", 0x7f, 0xb2, 0xe0}, {"465", 0x5a, 0x9f, 0xe6}, {"1300", 0x5a, 0x9f, 0xe6}};
  static const Sky skyGround[] = {
    {"0", 0x10, 0x19, 0x2f}, {"1", 0xd9, 0x82, 0x5b}, {"59", 0xd9, 0x82, 0x5b}, {"60", 0xd9, 0x9a, 0xa6}, {"149", 0xd9, 0x9a, 0xa6},
    {"150", 0x7f, 0xb2, 0xe0}, {"299", 0x7f, 0xb2, 0xe0}, {"300", 0x5a, 0x9f, 0xe6}, {"900", 0x5a, 0x9f, 0xe6}};
  const int greyStep = topLight ? 47 : 20;
  // x = 20 + 130 * (s - lo) / (hi - lo), y = 92 - 72 * (s - lo) / (hi - lo), clamped; lo..hi is 10..120 (top) or 1..60 (ground)
  static const Pos atTop[] = {{"0", 20, 92}, {"10", 20, 92}, {"30", 44, 79}, {"65", 85, 56}, {"120", 150, 20}, {"465", 150, 20}, {"1300", 150, 20}};
  static const Pos atGround[] = {{"0", 20, 92}, {"1", 20, 92}, {"8", 35, 84}, {"30", 84, 57}, {"60", 150, 20}, {"300", 150, 20}};
  const Sky* skyTable = topLight ? skyTop : skyGround;
  const size_t skyCount = topLight ? sizeof skyTop / sizeof skyTop[0] : sizeof skyGround / sizeof skyGround[0];
  for (size_t i = 0; i < skyCount; ++i) {
    const Sky& p = skyTable[i];
    const uint16_t got = fillOf("sky", V{{"w.sun", p.sun}});
    expect(got == rgb565(p.r, p.g, p.b), std::string("sky at w.sun ") + p.sun + " is " + num(got) + ", expected " + num(rgb565(p.r, p.g, p.b)));
  }
  expect(fillOf("sky", V{}) == rgb565(0xf2, 0xd2, 0x1e), "no data: the sky is yellow #f2d21e");
  expect(fillOf("sky-grey", V{{"w.sun", "0"}}) == rgb565(0x26, 0x26, 0x26), "grey sky at night is #262626");
  expect(fillOf("sky-grey", V{{"w.sun", num(greyStep - 1)}}) == rgb565(0x26, 0x26, 0x26), "grey sky just below its step (" + num(greyStep) + ") is #262626");
  expect(fillOf("sky-grey", V{{"w.sun", num(greyStep)}}) == rgb565(0x6c, 0x76, 0x84), "grey sky from w.sun " + num(greyStep) + " is #6c7684");
  expect(fillOf("sky-grey", V{{"w.sun", "1300"}}) == rgb565(0x6c, 0x76, 0x84), "grey sky stays #6c7684 in full light");
  // The sun rises on a diagonal while w.sun runs over its range, and stays at the top right above it.
  const Pos* at = topLight ? atTop : atGround;
  const size_t atCount = topLight ? sizeof atTop / sizeof atTop[0] : sizeof atGround / sizeof atGround[0];
  for (size_t i = 0; i < atCount; ++i) {
    const Pos& p = at[i];
    Rig rig(V{{"w.sun", p.sun}, {"w.code", "0"}, {"w.day", "1"}});
    const int x = rig.at("sun").resolved.x, y = rig.at("sun").resolved.y;
    expect(abs(x - p.x) <= 2 && abs(y - p.y) <= 2, std::string("sun at w.sun ") + p.sun + " is at (" + num(x) + ", " + num(y) + "), expected (" + num(p.x) + ", " + num(p.y) + ")");
  }
  Rig none(V{{"w.code", "0"}, {"w.day", "1"}});
  expect(none.at("sun").resolved.x == 150 && none.at("sun").resolved.y == 20, "no w.sun: the sun sits at the top right (150, 20)");
  // sun before the strip, so the hills cover its lower part at dusk
  expect(indexOf("sun") < indexOf("strip") && indexOf("sky") < indexOf("sky-grey") && indexOf("sky-grey") < indexOf("stars"), "order: sky, grey sky, stars ... sun ... strip");
}

// ---- picture groups and the moon ---------------------------------------------------------------------
static void testFrames() {
  int wrong = 0;
  for (int code = 0; code <= 99; ++code) {
    int group = -1;
    if (code >= 51 && code <= 57) group = 0;
    if (code >= 61 && code <= 67) group = code == 65 || code == 67 ? 2 : 1;
    if (code >= 95) group = 2;
    Rig rig(world(code, 1));
    for (const char* id : {"rain-a", "rain-b"}) {
      const int g = rig.visible(id) ? rig.frame(id) / 5 : -1;
      if (g != group && ++wrong <= 5) fail("code " + num(code) + ": " + id + " group " + num(g) + ", expected " + num(group));
      if (rig.visible(id) && rig.frame(id) % 5 != 0) fail("code " + num(code) + ": a rain group must start at its first picture");
    }
  }
  expect(wrong == 0, "rain groups: " + num(wrong) + " wrong");
  for (int code : {71, 72, 73, 77, 75}) {
    Rig rig(world(code, 1));
    for (const char* id : {"snow-a", "snow-b"}) expect(rig.frame(id) == (code == 75 ? 10 : 0), "code " + num(code) + ": " + id + " starts at picture " + num(rig.frame(id)));
  }
  // The moon follows its age: new, waxing, full, waning (dates from the USNO table in tests/theme/moon_phases.txt of smalltv-mod).
  const struct { int month, day, frame; const char* what; } moon[] = {
    {11, 10, 0, "new moon, a day old"}, {11, 16, 2, "first quarter, a week old"}, {11, 24, 4, "full moon"}, {12, 1, 6, "last quarter, three weeks old"}};
  for (const auto& m : moon) {
    const tm t = clockAt(22, 0, 0, 2026, m.month, m.day);
    Rig rig(V{{"w.code", "0"}, {"w.day", "0"}}, &t);
    expect(rig.visible("moon") && rig.frame("moon") == m.frame, std::string("moon, ") + m.what + ": picture " + num(rig.frame("moon")) + ", expected " + num(m.frame));
  }
}

// ---- high/low and rain: both lines are always shown -------------------------------------------
static void testBothLines() {
  // The high/low and the rain are two lines under each other; both show at every second, also with no data and no clock.
  const std::vector<V> worlds = {
    {}, {{"w.code", "0"}, {"w.day", "1"}, {"w.temp", "20"}},
    {{"w.code", "95"}, {"w.day", "0"}, {"w.temp", "-20"}, {"d.hi", "-5"}, {"d.lo", "-25"}, {"w.rain", "99"}},
    {{"w.age", "90"}, {"w.temp", "45"}, {"d.hi", "45"}, {"d.lo", "30"}, {"w.rain", "100"}}};
  int wrong = 0, cases = 0;
  for (const auto& values : worlds)
    for (int hour : {0, 13, 23})
      for (int minute : {0, 29, 59})
        for (int second = 0; second < 60; ++second) {
          const tm t = clockAt(hour, minute, second);
          Rig rig(values, &t);
          const bool hilo = rig.visible("hilo"), rain = rig.visible("rain-mm");
          ++cases;
          if (!hilo || !rain) {
            if (++wrong <= 5) fail("second " + num(second) + ": hilo " + (hilo ? "on" : "off") + ", rain line " + (rain ? "on" : "off"));
          }
        }
  expect(wrong == 0, "both lines shown: " + num(wrong) + " of " + num(cases) + " cases wrong");
  // On one running engine, the clock moving a second at a time: both lines are shown at every point.
  Engine engine;
  engine.setTheme(theme, 0);
  engine.setValues({{"w.rain", "3"}, {"d.hi", "20"}, {"d.lo", "9"}});
  struct Step { int h, m, s; };
  const Step steps[] = {{12, 34, 58}, {12, 34, 59}, {12, 35, 0}, {12, 35, 4}, {12, 35, 5}, {12, 35, 9}, {12, 35, 10}, {12, 59, 59}, {13, 0, 0}};
  uint32_t ms = 0;
  for (const Step& s : steps) {
    const tm t = clockAt(s.h, s.m, s.s);
    engine.update(ms += 1000, &t);
    const bool hilo = engine.states()[indexOf("hilo")].resolved.visible, rain = engine.states()[indexOf("rain-mm")].resolved.visible;
    expect(hilo && rain, num(s.h) + ":" + num(s.m) + ":" + num(s.s) + " should show both the high/low and the rain line");
  }
  Rig noClock(V{{"w.rain", "3"}});
  expect(noClock.visible("hilo") && noClock.visible("rain-mm"), "no clock: the high/low and the rain show");
}

// ---- the texts ---------------------------------------------------------------------------------------
static void testTexts() {
  const tm t0 = clockAt(9, 5, 0, 2026, 11, 10);   // Tuesday 10 Nov 2026, ISO week 46
  Rig a(V{{"w.temp", "20.4"}, {"d.hi", "24.4"}, {"d.lo", "9.5"}, {"w.rain", "6.84"}}, &t0);
  expect(a.text("time") == "09:05", "time prints " + a.text("time"));
  expect(a.text("date-day") == "10 Nov 26", "date line 1 prints " + a.text("date-day") + ", expected 10 Nov 26 ({YY} is two digits)");
  expect(a.text("date-week") == "Tue - W46", "date line 2 prints " + a.text("date-week") + ", expected Tue - W46");
  expect(a.text("temp") == "20", "temperature prints " + a.text("temp") + " (whole degrees)");
  expect(a.text("hilo") == "24/10", "high/low prints " + a.text("hilo") + ", expected 24/10");
  expect(a.text("rain-mm") == "6.8mm", "rain prints " + a.text("rain-mm") + ", expected 6.8mm");
  Rig b(V{{"w.temp", "-12.5"}, {"w.rain", "0"}}, &t0);
  expect(b.text("temp") == "-13", "-12.5 prints " + b.text("temp") + " (half away from zero)");
  expect(b.text("rain-mm") == "0.0mm", "no rain prints " + b.text("rain-mm"));
  Rig none(V{}, &t0);
  expect(none.text("temp") == "--" && none.text("hilo") == "--/--" && none.text("rain-mm") == "--mm", "no data: " + none.text("temp") + " | " + none.text("hilo") + " | " + none.text("rain-mm"));
  Rig noClock(V{}, nullptr);
  expect(noClock.text("time") == "--:--" && noClock.text("date-day") == "-- -- --" && noClock.text("date-week") == "-- - W--",
         "no clock: " + noClock.text("time") + " | " + noClock.text("date-day") + " | " + noClock.text("date-week"));
  // week 1 and week 53 (ISO), written with two digits; the year of 2026 and of 2100 ({YY} = year mod 100)
  const tm w1 = clockAt(12, 0, 0, 2026, 1, 5), w53 = clockAt(12, 0, 0, 2026, 12, 31), y2100 = clockAt(12, 0, 0, 2100, 3, 1);
  Rig c(V{}, &w1), d(V{}, &w53), e(V{}, &y2100);
  expect(c.text("date-week") == "Mon - W02", "week check 1: " + c.text("date-week"));
  expect(d.text("date-week") == "Thu - W53", "week check 2: " + d.text("date-week"));
  expect(c.text("date-day") == "05 Jan 26" && e.text("date-day") == "01 Mar 00", "year check: " + c.text("date-day") + " | " + e.text("date-day"));
}

// ---- the stale wipe ---------------------------------------------------------------------------------
static void testStale() {
  struct { const char* age; bool on; } ages[] = {{"0", false}, {"29", false}, {"29.9", false}, {"30", true}, {"31", true}, {"60", true}, {"900", true}};
  for (const auto& a : ages) {
    Rig rig(V{{"w.age", a.age}, {"w.code", "0"}, {"w.day", "1"}});
    expect(rig.visible("stale-wipe") == a.on, std::string("age ") + a.age + ": wipe " + (rig.visible("stale-wipe") ? "on" : "off"));
  }
  expect(shows(V{}, "stale-wipe"), "a missing age counts as stale (the wipe shows)");
  Rig fresh(V{{"w.code", "0"}, {"w.day", "1"}, {"w.age", "3"}});
  expect(indexOf("stale-wipe") == (int)ids.size() - 1, "the stale wipe is the last layer");
  for (const char* id : {"time", "date-day", "date-week", "temp", "hilo", "rain-mm"}) expect(indexOf(id) < indexOf("stale-wipe"), std::string(id) + " is drawn before the wipe (the wipe covers it)");
}

int main(int argc, char** argv) {
  if (argc < 2 || argc > 4 || (argc >= 3 && strcmp(argv[2], "top") && strcmp(argv[2], "ground")) || (argc == 4 && strcmp(argv[3], "peek") && strcmp(argv[3], "plain"))) {
    fprintf(stderr, "usage: %s theme.json [top|ground [plain|peek]]   (default: peek, the 35-layer build)\n", argv[0]);
    return 2;
  }
  peek = !(argc == 4 && strcmp(argv[3], "plain") == 0);
  if (peek) switched.push_back("sky-grey-showers");
  std::ifstream file(argv[1]);
  std::stringstream text;
  text << file.rdbuf();
  const std::string source = text.str();
  std::string error;
  if (!parseTheme(source, theme, error)) { printf("FAIL theme does not parse: %s\n", error.c_str()); return 1; }
  deserializeJson(doc, source);
  city = std::string(doc["theme"]["id"] | "") == "sky-city";
  if (city) switched.push_back("windows");
  for (JsonObjectConst layer : doc["layers"].as<JsonArrayConst>()) ids.push_back(layer["id"].as<const char*>());
  // The mode: the path of the weather source's field "sun".
  std::string sunPath;
  for (JsonObjectConst source : doc["data"].as<JsonArrayConst>())
    for (JsonObjectConst field : source["fields"].as<JsonArrayConst>())
      if (std::string(field["id"] | "") == "sun") sunPath = field["path"] | "";
  if (sunPath == "current.terrestrial_radiation") topLight = true;
  else if (sunPath == "current.shortwave_radiation") topLight = false;
  else { printf("FAIL w.sun reads \"%s\": neither terrestrial_radiation nor shortwave_radiation\n", sunPath.c_str()); return 1; }
  if (argc == 3) expect(topLight == (strcmp(argv[2], "top") == 0), std::string("the manifest is a ") + (topLight ? "top" : "ground") + "-light build, the layout asks for " + argv[2]);
  printf("w.sun reads %s (%s light), %s showers\n", sunPath.c_str(), topLight ? "top" : "ground", peek ? "sun peeks over the grey (peek build)" : "plain (no peek layer)");
  testLimits();
  testStates();
  testCodeSweep();
  testPeek();
  testWind();
  testClouds();
  testSky();
  testFrames();
  testBothLines();
  testTexts();
  testStale();
  printf("%s: sky theme logic, %d checks, %d failures\n", failures ? "FAILED" : "PASS", checks, failures);
  return failures ? 1 : 0;
}
