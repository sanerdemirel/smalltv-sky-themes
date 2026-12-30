// The kinds with other units (°F, inch) on the firmware's own theme engine.
//
//   usage: units <theme.json of the kind> <theme.json of the standard kind> <celsius|fahrenheit> <mm|inch> <folder of the replies>
//
//   U1 which source each text is read from: the replies of the weather service for London (tests/replies/) and made-up replies are
//      given to the engine as the firmware gives them, source by source; the made-up ones hold a second temperature and other
//      values in the wrong place, which must not show
//   U2 the wipe over stale data: for every pair of ages of the two sources (unknown, 0 ... 900 minutes) it is on the screen exactly
//      while the weather source is stale, or (a split kind) the source of the day's values; never twice on top of itself
//   U3 the same while the engine runs: ages that change move the wipe on and off, and the engine asks for the strip to be drawn
//   U4 every other layer shows for the same weather as in the standard kind
//
// Run it with tests/run.sh (it makes the folders and builds this file with the engine of smalltv-mod).
#include "ThemeEngine.h"
#include <ArduinoJson.h>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
using namespace smalltv;

static int failures = 0, checks = 0;
static void expect(bool ok, const std::string& what) {
  ++checks;
  if (!ok) {
    if (++failures <= 40) printf("FAIL %s\n", what.c_str());
  }
}
static std::string num(long v) { return std::to_string(v); }

static std::string slurp(const std::string& path) {
  std::ifstream file(path);
  if (!file) { printf("FAIL cannot read %s\n", path.c_str()); exit(1); }
  std::stringstream text;
  text << file.rdbuf();
  return text.str();
}

struct Loaded {
  Theme theme;
  std::vector<std::string> ids;
  int indexOf(const std::string& id) const {
    for (size_t i = 0; i < ids.size(); ++i) if (ids[i] == id) return (int)i;
    return -1;
  }
  const ThemeDataSource* source(const std::string& id) const {
    for (const auto& item : theme.data) if (item.id == id) return &item;
    return nullptr;
  }
};

static void load(const char* path, Loaded& out) {
  const std::string text = slurp(path);
  std::string error;
  if (!parseTheme(text, out.theme, error)) { printf("FAIL %s does not parse: %s\n", path, error.c_str()); exit(1); }
  JsonDocument doc;
  deserializeJson(doc, text);
  for (JsonObjectConst layer : doc["layers"].as<JsonArrayConst>()) out.ids.push_back(layer["id"].as<const char*>());
}

using V = std::vector<ThemeValue>;

static tm noonClock() {
  tm t{};
  t.tm_year = 2026 - 1900; t.tm_mon = 11; t.tm_mday = 29;
  t.tm_hour = 12; t.tm_min = 34; t.tm_sec = 30;
  timegm(&t);
  return t;
}

// Is any pixel of the layer on the screen? (A layer may be hidden by a rule, or moved off the screen.)
static bool onScreen(const Engine& engine, int index) {
  const auto& r = engine.states()[index].resolved;
  return r.visible && r.x < 240 && r.x + r.width > 0 && r.y < 240 && r.y + r.height > 0;
}

// The wipe layers that are on the screen.
static std::vector<int> wipesOn(const Loaded& kind, const Engine& engine) {
  std::vector<int> out;
  for (size_t i = 0; i < kind.ids.size(); ++i)
    if (kind.ids[i].rfind("stale-wipe", 0) == 0 && onScreen(engine, (int)i)) out.push_back((int)i);
  return out;
}

static V ages(int w, int d) {
  V v{{"w.code", "0"}, {"w.day", "1"}};
  if (w >= 0) v.push_back({"w.age", num(w)});
  if (d >= 0) v.push_back({"d.age", num(d)});
  return v;
}
static bool stale(int age) { return age < 0 || age >= 30; }

// ---- U1: which source each text comes from -------------------------------------------------------------
static void testTexts(const Loaded& kind, bool fahrenheit, bool inch, const std::string& replies) {
  const bool split = fahrenheit || inch;
  const ThemeDataSource* w = kind.source("w");
  const ThemeDataSource* d = kind.source("d");
  expect(w && d, "the sources w and d");
  if (!w || !d) return;
  const auto drawn = [&](const std::string& wReply, const std::string& dReply) {
    V values, part;
    if (!wReply.empty()) { extractThemeValues(wReply, *w, part); values.insert(values.end(), part.begin(), part.end()); }
    part.clear();
    if (!dReply.empty()) { extractThemeValues(dReply, *d, part); values.insert(values.end(), part.begin(), part.end()); }
    Engine engine;
    engine.setTheme(kind.theme, 0);
    engine.setValues(values);
    const tm t = noonClock();
    engine.update(0, &t);
    std::vector<std::string> out;
    for (const char* id : {"temp", "hilo", "rain-mm"}) {
      const int at = kind.indexOf(id);
      out.push_back(at < 0 ? std::string("<no layer>") : std::string(engine.states()[at].text));
    }
    return out;
  };
  const auto compare = [&](const std::vector<std::string>& got, const char* temp, const char* hilo, const char* rain, const std::string& when) {
    expect(got[0] == temp, when + ": the temperature reads \"" + got[0] + "\", expected \"" + temp + "\"");
    expect(got[1] == hilo, when + ": the high/low reads \"" + got[1] + "\", expected \"" + hilo + "\"");
    expect(got[2] == rain, when + ": the rain reads \"" + got[2] + "\", expected \"" + rain + "\"");
  };
  // The replies of the real service.
  const std::string wReal = slurp(replies + "/" + (!split ? "standard-w" : inch ? "w-inch" : "w-mm") + ".json");
  const std::string dReal = slurp(replies + "/" + (!split ? "standard-d" : fahrenheit ? "d-fahrenheit" : "d-celsius") + ".json");
  compare(drawn(wReal, dReal), fahrenheit ? "52" : "11", fahrenheit ? "53/45" : "12/7", inch ? "0.00in" : "0.0mm", "the London replies");
  // Made-up replies. Each reply holds the other source's values too, with other numbers: they must not show.
  const std::string wMade =
      "{\"current\":{\"temperature_2m\":77,\"weather_code\":63,\"is_day\":1,\"precipitation\":1.254},"
      "\"daily\":{\"temperature_2m_max\":[66],\"temperature_2m_min\":[55]}}";
  const std::string dMade =
      "{\"current\":{\"temperature_2m\":104.4,\"precipitation\":9.9},"
      "\"daily\":{\"temperature_2m_max\":[105.2],\"temperature_2m_min\":[85.1]}}";
  const char* rain = inch ? "1.25in" : "1.3mm";
  compare(drawn(wMade, dMade), split ? "104" : "77", "105/85", rain, "made-up replies");
  compare(drawn(wMade, ""), split ? "--" : "77", "--/--", rain, "only the weather has arrived");
  compare(drawn("", dMade), split ? "104" : "--", "105/85", inch ? "--in" : "--mm", "only the day's values have arrived");
  compare(drawn("", ""), "--", "--/--", inch ? "--in" : "--mm", "nothing has arrived");
  if (inch) {
    const struct { const char* sent; const char* shown; } amounts[] = {
        {"0.000", "0.00in"}, {"0.004", "0.00in"}, {"0.008", "0.01in"}, {"0.039", "0.04in"}, {"1.248", "1.25in"}, {"9.99", "9.99in"}};
    for (const auto& a : amounts) {
      const auto got = drawn(std::string("{\"current\":{\"precipitation\":") + a.sent + "}}", "");
      expect(got[2] == a.shown, std::string("rain ") + a.sent + " inch reads \"" + got[2] + "\", expected \"" + a.shown + "\"");
    }
  }
}

// ---- U2: the wipe ---------------------------------------------------------------------------------------
static const int AGES[] = {-1, 0, 1, 10, 28, 29, 30, 31, 45, 90, 900, 71582};

static void testWipe(const Loaded& kind, bool split) {
  int cases = 0, on = 0;
  for (int w : AGES)
    for (int d : AGES) {
      Engine engine;
      engine.setTheme(kind.theme, 0);
      engine.setValues(ages(w, d));
      const tm t = noonClock();
      engine.update(0, &t);
      const auto found = wipesOn(kind, engine);
      const bool want = stale(w) || (split && stale(d));
      const std::string what = "w.age " + num(w) + ", d.age " + num(d) + " (-1: none yet)";
      expect(found.size() == (want ? 1u : 0u), what + ": " + num((long)found.size()) + " wipe layers on the screen, expected " + (want ? "1" : "0"));
      for (int at : found) {
        const auto& r = engine.states()[at].resolved;
        expect(r.x == 0 && r.y == 148 && r.width == 240 && r.height == 92,
               what + ": " + kind.ids[at] + " is at " + num(r.x) + ", " + num(r.y) + ", it must cover the strip");
      }
      ++cases;
      on += !found.empty();
    }
  printf("wipe: %d pairs of ages, on the screen in %d\n", cases, on);
}

// ---- U3: the wipe on a running engine -------------------------------------------------------------------
static void testRunningWipe(const Loaded& kind, bool split) {
  Engine engine;
  engine.setTheme(kind.theme, 0);
  engine.setValues(ages(0, 0));
  const tm t = noonClock();
  engine.update(0, &t);
  const struct { int w, d; } steps[] = {{0, 0}, {0, 30}, {30, 31}, {31, 0}, {0, 1}, {0, 45}, {1, 2}, {90, 2}, {2, 3}};
  uint32_t ms = 0;
  bool before = false;
  for (const auto& s : steps) {
    engine.setValues(ages(s.w, s.d));
    const auto dirty = engine.update(ms += 100, &t);
    const bool want = stale(s.w) || (split && stale(s.d));
    const auto found = wipesOn(kind, engine);
    const std::string what = "running: w.age " + num(s.w) + ", d.age " + num(s.d);
    expect(found.size() == (want ? 1u : 0u), what + ": " + num((long)found.size()) + " wipe layers, expected " + (want ? "1" : "0"));
    if (want != before) expect(!dirty.empty(), what + ": the wipe changed, the engine must ask for a repaint");
    before = want;
  }
}

// ---- U4: nothing else differs ---------------------------------------------------------------------------
static void testSameWeather(const Loaded& kind, const Loaded& standard) {
  std::vector<std::pair<int, int>> pairs;
  for (size_t i = 0; i < standard.ids.size(); ++i) {
    const std::string& id = standard.ids[i];
    if (id.rfind("stale-wipe", 0) == 0) continue;
    const int at = kind.indexOf(id);
    expect(at >= 0, "the layer " + id + " of the standard kind is there");
    if (at >= 0) pairs.push_back({(int)i, at});
  }
  int cases = 0, wrong = 0;
  for (int code = -1; code <= 99; ++code)
    for (int day : {1, 0, -1})
      for (int mid : {-1, 0, 49, 50, 100})
        for (const char* wind : {"0", "25", "45"}) {
          V v{{"w.wind", wind}};
          if (code >= 0) v.push_back({"w.code", num(code)});
          if (day >= 0) v.push_back({"w.day", num(day)});
          if (mid >= 0) v.push_back({"w.mid", num(mid)});
          Engine a, b;
          a.setTheme(standard.theme, 0);
          b.setTheme(kind.theme, 0);
          a.setValues(v);
          b.setValues(v);
          const tm t = noonClock();
          a.update(0, &t);
          b.update(0, &t);
          for (const auto& p : pairs)
            if (a.states()[p.first].resolved.visible != b.states()[p.second].resolved.visible && ++wrong <= 5)
              printf("FAIL code %d day %d mid %d wind %s: %s differs from the standard kind\n", code, day, mid, wind,
                     standard.ids[p.first].c_str());
          ++cases;
        }
  expect(wrong == 0, "layers shown as in the standard kind: " + num(wrong) + " differences in " + num(cases) + " weathers");
}

int main(int argc, char** argv) {
  if (argc != 6 || (strcmp(argv[3], "celsius") && strcmp(argv[3], "fahrenheit")) || (strcmp(argv[4], "mm") && strcmp(argv[4], "inch"))) {
    fprintf(stderr, "usage: %s theme.json standard-theme.json celsius|fahrenheit mm|inch replies-folder\n", argv[0]);
    return 2;
  }
  static Loaded kind, standard;
  load(argv[1], kind);
  load(argv[2], standard);
  const bool fahrenheit = !strcmp(argv[3], "fahrenheit"), inch = !strcmp(argv[4], "inch"), split = fahrenheit || inch;
  expect(kind.ids.size() <= 40, "at most 40 layers");
  expect(kind.theme.data.size() == 2, "two data sources, no third request");
  expect(kind.indexOf("stale-wipe") >= 0, "the layer stale-wipe");
  testTexts(kind, fahrenheit, inch, argv[5]);
  testWipe(kind, split);
  testRunningWipe(kind, split);
  testSameWeather(kind, standard);
  printf("%s: sky units %s %s, %d checks, %d failures\n", failures ? "FAILED" : "PASS", argv[3], argv[4], checks, failures);
  return failures ? 1 : 0;
}
