// The time of a 12-hour sky theme on the firmware's own engine.
//
// What it prints: all 1440 minutes, midnight, noon, and before the clock is set. These are the texts tests/test_fit12.py
// places on the screen.
//
// Which of the two time layers is drawn: "time" (14 px AM/PM) or "time-cold" (11 px AM/PM). The rule of each reads the
// fetched high of the day, the high/low line prints it rounded. So for every tenth from -60.0 to 60.0, fed to the engine
// as a reply of the weather service: exactly one of the two is drawn, and it is "time-cold" exactly while the line prints
// -10 or lower. With no high (before the first fetch) it is "time".
//
// A kind in °F (second argument "fahrenheit"): the fetched high is in °F, so the same rule follows what is printed, and
// "time-cold" also takes over while the line prints 100 or higher (a three-digit high reaches into AM/PM too). Swept up to
// 130.0.
//
// Run it with tests/run.sh (it builds this file with the engine of smalltv-mod and makes the 12-hour folders).
#include "ThemeEngine.h"
#include <ArduinoJson.h>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
using namespace smalltv;

static int failures = 0, checks = 0;

int main(int argc, char** argv) {
  if (argc < 2 || argc > 3 || (argc == 3 && std::string(argv[2]) != "fahrenheit")) {
    fprintf(stderr, "usage: %s theme.json [fahrenheit]\n", argv[0]);
    return 2;
  }
  const bool fahrenheit = argc == 3;
  std::ifstream file(argv[1]);
  std::stringstream text;
  text << file.rdbuf();
  const std::string source = text.str();
  static Theme theme;
  std::string error;
  if (!parseTheme(source, theme, error)) { printf("FAIL theme does not parse: %s\n", error.c_str()); return 1; }
  JsonDocument doc;
  deserializeJson(doc, source);
  int index = -1, cold = -1, hilo = -1, at = 0;
  for (JsonObjectConst layer : doc["layers"].as<JsonArrayConst>()) {
    const std::string id = layer["id"] | "";
    if (id == "time") index = at;
    if (id == "time-cold") cold = at;
    if (id == "hilo") hilo = at;
    ++at;
  }
  if (index < 0 || cold < 0 || hilo < 0) {
    printf("FAIL the layers \"time\", \"time-cold\" and \"hilo\": %d, %d, %d\n", index, cold, hilo);
    return 1;
  }
  const ThemeDataSource* daily = nullptr;
  for (const auto& item : theme.data) if (item.id == "d") daily = &item;
  if (!daily) { printf("FAIL no data source \"d\"\n"); return 1; }

  int layer = index;   // the time layer whose text printed() reads
  const auto printed = [&](const tm* time) {
    Engine engine;
    engine.setTheme(theme, 0);
    engine.setValues({});
    engine.update(0, time);
    return std::string(engine.states()[layer].text);
  };
  const auto expect = [&](const std::string& got, const std::string& want, const std::string& when) {
    ++checks;
    if (got != want) {
      printf("FAIL %s: the time reads \"%s\", expected \"%s\"\n", when.c_str(), got.c_str(), want.c_str());
      ++failures;
    }
  };
  const auto clockAt = [](int hour, int minute) {
    tm t{};
    t.tm_year = 2026 - 1900; t.tm_mon = 10; t.tm_mday = 24;
    t.tm_hour = hour; t.tm_min = minute; t.tm_sec = 30;
    timegm(&t);
    return t;
  };
  const tm midnight = clockAt(0, 0), noon = clockAt(12, 0);
  for (const int which : {index, cold}) {
    layer = which;
    const std::string name = which == index ? "time " : "time-cold ";
    for (int hour = 0; hour < 24; ++hour) {
      for (int minute = 0; minute < 60; ++minute) {
        const int shown = hour % 12 ? hour % 12 : 12;
        char want[32];
        snprintf(want, sizeof(want), "%02d:%02d %s", shown, minute, hour < 12 ? "AM" : "PM");
        const tm t = clockAt(hour, minute);
        expect(printed(&t), want, name + std::to_string(hour) + ":" + std::to_string(minute));
      }
    }
    expect(printed(&midnight), "12:00 AM", name + "midnight");
    expect(printed(&noon), "12:00 PM", name + "noon");
    expect(printed(nullptr), "--:-- --", name + "before the clock is set");
  }

  // What the engine draws after a reply of the daily source: {the two time layers as "time", "time-cold", "both" or
  // "none", the high/low line}.
  struct Drawn { std::string time, line; };
  const auto drawn = [&](const std::string& reply, const tm* time) {
    std::vector<ThemeValue> values;
    if (!reply.empty()) extractThemeValues(reply, *daily, values);
    Engine engine;
    engine.setTheme(theme, 0);
    engine.setValues(values);
    engine.update(0, time);
    const bool normal = engine.states()[index].resolved.visible, small = engine.states()[cold].resolved.visible;
    return Drawn{normal && small ? "both" : normal ? "time" : small ? "time-cold" : "none",
                 std::string(engine.states()[hilo].text)};
  };
  const auto reply = [](const std::string& high) {
    return "{\"daily\":{\"temperature_2m_max\":[" + high + "],\"temperature_2m_min\":[-70]}}";
  };
  // One raw high: the line must print a number, and the layer drawn must follow it.
  const auto follows = [&](const std::string& raw) {
    const Drawn got = drawn(reply(raw), &noon);
    char* end = nullptr;
    const long high = std::strtol(got.line.c_str(), &end, 10);
    const bool number = end != got.line.c_str() && *end == '/';
    ++checks;
    if (!number) {
      printf("FAIL high %s: the high/low line reads \"%s\"\n", raw.c_str(), got.line.c_str());
      ++failures;
      return got;
    }
    const bool small = high <= -10 || (fahrenheit && high >= 100);
    expect(got.time, small ? "time-cold" : "time", "high " + raw + " (the line reads " + got.line + "), layer drawn");
    return got;
  };
  const int top = fahrenheit ? 1300 : 600;
  int swept = 0, coldTenths = 0, hotTenths = 0;
  std::string warmestCold, coolestHot;
  for (int tenth = -600; tenth <= top; ++tenth) {
    char raw[16];
    snprintf(raw, sizeof(raw), "%s%d.%d", tenth < 0 ? "-" : "", std::abs(tenth) / 10, std::abs(tenth) % 10);
    const Drawn got = follows(raw);
    ++swept;
    if (got.time != "time-cold") continue;
    if (tenth < 0) { ++coldTenths; warmestCold = raw; }
    else if (!hotTenths++) coolestHot = raw;
  }
  // Both sides of the hot step (in °C no real place gets there, and the rule of those kinds has no such step).
  if (fahrenheit) {
    expect(follows("99.5").line, "100/-70", "high 99.5, the line");
    expect(follows("99.4").line, "99/-70", "high 99.4, the line");
  }
  for (const char* raw : {"99.45", "99.49", "99.499", "99.4999", "99.51", "99.55", "100", "99", "122"}) follows(raw);
  // Both sides of the step, and values with more decimals than the weather service sends.
  expect(follows("-9.5").line, "-10/-70", "high -9.5, the line");
  expect(follows("-9.4").line, "-9/-70", "high -9.4, the line");
  for (const char* raw : {"-9.45", "-9.49", "-9.499", "-9.4999", "-9.51", "-9.55", "-10", "-9", "0", "-0.4", "-273", "1000"}) follows(raw);
  // No high: before the first fetch, and a reply without a usable high.
  expect(drawn("", &noon).time, "time", "no reply, layer drawn");
  expect(drawn("", &noon).line, "--/--", "no reply, the line");
  expect(drawn("", nullptr).time, "time", "no reply and no clock, layer drawn");
  expect(drawn("{\"daily\":{\"temperature_2m_min\":[-30]}}", &noon).time, "time", "a low but no high, layer drawn");
  expect(drawn(reply("null"), &noon).time, "time", "high null, layer drawn");
  expect(drawn(reply("-20"), nullptr).time, "time-cold", "high -20 before the clock is set, layer drawn");
  printf("sky 12-hour layers: %d tenths from -60.0 to %d.0, %d draw time-cold at the cold end, the warmest of them %s\n",
         swept, top / 10, coldTenths, warmestCold.c_str());
  if (fahrenheit) printf("sky 12-hour layers: %d draw time-cold at the hot end, the coolest of them %s\n", hotTenths, coolestHot.c_str());
  printf("%s: sky 12-hour time, %d checks, %d failures\n", failures ? "FAIL" : "PASS", checks, failures);
  return failures ? 1 : 0;
}
