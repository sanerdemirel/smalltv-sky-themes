// The place of a sky theme that takes it from the TV: the data URLs, filled in as the firmware fills them.
//
// A data source with "location": true has {lat} and {lon} in its URL. The firmware's fillLocationUrl() (ThemeData.h of
// smalltv-mod) puts the device location there, with 2 decimals (about 1 km), at each fetch. This test loads a theme.json with the
// engine's own parser and, for each data source, does what the firmware does:
//   L1 the engine accepts the manifest, and each data source has "location": true and exactly one {lat} and one {lon}
//   L2 the host the TV shows next to the tick box is api.open-meteo.com, once (locationHosts())
//   L3 for a list of made-up places, fillLocationUrl() says Ok, no {, } or space is left, the URL is at most 200 bytes
//      (MaxDataUrl) and it holds latitude=<2 decimals>&longitude=<2 decimals>& in this order (L3 also counts the decimals)
//   L4 the worst place (-89.9999, -179.9999: sent as -90.00 and -180.00, 6 and 7 bytes) gives a URL of at most 200 bytes, and no
//      place at all (0, 0) gives NoLocation (the firmware then makes no request)
//   L5 the URL with the placeholders is at most 200 - (6 + 7) + 10 = 197 bytes, the way the package check counts them
//      ({lat} as 6 bytes, {lon} as 7)
// It prints one line per source and place: "URL <source id> <lat> <lon> <filled URL>", so that a Python test can compare them
// with the URLs of a build that has the place written in.
//
// Run it with tests/run.sh (it is built with the engine of smalltv-mod). The places are made up.
#include "ThemeData.h"
#include <ArduinoJson.h>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
using namespace smalltv;

static int failures = 0, checks = 0;

static void expect(bool ok, const std::string& what) {
  ++checks;
  if (!ok) {
    printf("FAIL %s\n", what.c_str());
    ++failures;
  }
}

struct Place {
  float lat, lon;
  const char* name;
};

// Made-up places, none of them is a real address. The last two are the corners of the ranges.
static const Place places[] = {
    {51.5f, -0.1f, "one decimal, west"},
    {48.9f, 2.4f, "one decimal, east"},
    {-33.75f, -70.6667f, "south and west"},
    {0.0001f, 0.0001f, "just off zero"},
    {0.0f, 12.3456f, "equator"},
    {12.3456f, 0.0f, "meridian"},
    {89.9999f, 179.9999f, "north-east corner"},
    {-89.9999f, -179.9999f, "south-west corner (the longest)"},
};

int main(int argc, char** argv) {
  if (argc != 2) {
    fprintf(stderr, "usage: %s theme.json\n", argv[0]);
    return 2;
  }
  std::ifstream file(argv[1]);
  std::stringstream text;
  text << file.rdbuf();
  Theme theme;
  std::string error;
  if (!parseTheme(text.str(), theme, error)) {
    printf("FAIL L1 the engine does not accept the theme: %s\n", error.c_str());
    return 1;
  }
  expect(theme.spec == 2, "L1 the theme is spec 2 (location needs it)");
  expect(!theme.data.empty(), "L1 the theme has data sources");
  for (const ThemeDataSource& source : theme.data) {
    size_t lats = 0, lons = 0;
    const bool clean = urlPlaceholders(source.url, lats, lons);
    expect(source.location, "L1 source " + source.id + " has \"location\": true");
    expect(clean && lats == 1 && lons == 1, "L1 source " + source.id + " has one {lat} and one {lon} and nothing else in braces");
    expect(source.url.size() <= MaxDataUrl - (LocationLatBytes + LocationLonBytes) + 10,
           "L5 source " + source.id + " URL with placeholders is at most 197 bytes (is " + std::to_string(source.url.size()) + ")");
    expect(LocationLatBytes == 6 && LocationLonBytes == 7, "L5 the firmware counts {lat} as 6 bytes and {lon} as 7 (-90.00 and -180.00)");
    expect(source.url.rfind("http://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&", 0) == 0,
           "L1 source " + source.id + " asks api.open-meteo.com over http with the place first");
  }
  expect(locationHosts(theme) == "api.open-meteo.com", "L2 the host shown to the owner is api.open-meteo.com, once (is \"" + locationHosts(theme) + "\")");

  for (const ThemeDataSource& source : theme.data) {
    for (const Place& place : places) {
      std::string url = source.url;
      const UrlFill result = fillLocationUrl(url, place.lat, place.lon);
      expect(result == UrlFill::Ok, std::string("L3 ") + source.id + ": " + place.name + " is filled in");
      if (result != UrlFill::Ok) continue;
      char latText[10], lonText[10];
      const std::string lat(latText, locationText(place.lat, latText)), lon(lonText, locationText(place.lon, lonText));
      expect(url.size() <= MaxDataUrl, std::string("L3 ") + source.id + ": " + place.name + " is at most 200 bytes (is " + std::to_string(url.size()) + ")");
      expect(lat.size() - lat.find('.') == 3 && lon.size() - lon.find('.') == 3, std::string("L3 ") + source.id + ": " + place.name + " has 2 decimals (" + lat + ", " + lon + ")");
      expect(lat.size() <= LocationLatBytes && lon.size() <= LocationLonBytes, std::string("L3 ") + source.id + ": " + place.name + " fits the 6 and 7 bytes the package check counts");
      expect(url.find_first_of("{} ") == std::string::npos, std::string("L3 ") + source.id + ": " + place.name + " has no brace or space left");
      expect(url.find("?latitude=" + lat + "&longitude=" + lon + "&") != std::string::npos,
             std::string("L3 ") + source.id + ": " + place.name + " has latitude=" + lat + "&longitude=" + lon);
      printf("URL %s %s %s %s\n", source.id.c_str(), lat.c_str(), lon.c_str(), url.c_str());
    }
    std::string url = source.url;
    expect(fillLocationUrl(url, 0.0f, 0.0f) == UrlFill::NoLocation, "L4 " + source.id + ": no place (0, 0) is NoLocation");
    expect(url == source.url, "L4 " + source.id + ": the URL is left as it was when there is no place");
  }
  if (failures) {
    printf("FAIL: %d of %d checks\n", failures, checks);
    return 1;
  }
  printf("PASS: sky location URLs, %d checks, 0 failures\n", checks);
  return 0;
}
