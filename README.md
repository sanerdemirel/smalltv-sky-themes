# Sky Hills and Sky City

Two weather themes for the **GeekMagic SmallTV** with the [smalltv-mod](https://github.com/giovi321/smalltv-mod) firmware. The sky on the screen follows the weather and the light outside.

[**Download**](https://sanerdemirel.github.io/smalltv-sky-themes/) · [Install](#install) · [What the weather pictures mean](#what-the-weather-pictures-mean) · [Technical details](TECHNICAL.md)

| Sky Hills | Sky City |
| --- | --- |
| ![Sky Hills, partly cloudy day](pictures/sky-hills/partly-cloudy-day.gif) | ![Sky City, partly cloudy day](pictures/sky-city/partly-cloudy-day.gif) |
| ![Sky Hills, clear night](pictures/sky-hills/clear-night.gif) | ![Sky City, clear night](pictures/sky-city/clear-night.gif) |
| ![Sky Hills, rain](pictures/sky-hills/rain.gif) | ![Sky City, rain](pictures/sky-city/rain.gif) |
| ![Sky Hills, snow](pictures/sky-hills/snow.gif) | ![Sky City, snow](pictures/sky-city/snow.gif) |

## What you see

- The time, the date and the week number
- The temperature now, the high and low of the day (in °C or °F), and the rain (in mm or inch)
- Sun, clouds, fog, rain, snow, thunderstorms and wind, as they are at your place
- At night: stars, the moon in about its real phase, and lit windows in Sky City
- A 24-hour clock, or a 12-hour clock with AM and PM

![Sky City with the 12-hour clock](pictures/sky-city/12-hour-clock.png)

## Install

You need smalltv-mod **3.19.0** or newer. The "lean" version of the firmware cannot show themes.

1. Get **one** file from the [download page](https://sanerdemirel.github.io/smalltv-sky-themes/): pick the theme, the clock, °C or °F and mm or inch. Or take a file with °C and mm from the [Releases page](https://github.com/sanerdemirel/smalltv-sky-themes/releases/latest): `sky-hills.stheme` or `sky-city.stheme` for a 24-hour clock, `sky-hills-12h.stheme` or `sky-city-12h.stheme` for a 12-hour clock. The SmallTV Ultra has room for one only.
2. Open the web page of your TV and go to **Display**. Under **Clock & night mode**, set your **Timezone** and your **Device location**, then click **Save settings**.
3. Under **Theme clocks**, choose the file and click **Install .stheme**.
4. Choose the theme in the list, tick **Send the device location to api.open-meteo.com** and click **Use theme**.

The weather appears within a few minutes. If it does not, close the web page of your TV. The weather then comes by itself, within about 10 minutes (the high and low can take longer).

**Yellow sky and `--` instead of numbers?** The TV has no weather yet. Check that the box is ticked, the location is set and the TV is online.

**Want the other theme?** Switch to another clock, remove the first theme, then install the second.

**Update to a newer version of a theme?** Switch to another clock, click **Remove**, install the new file as above, and tick the box again. The TV asks again after every new install.

**Change between 24 and 12 hours?** That is another file of the same theme. Switch to another clock in the list, click **Remove**, install the other file and tick the box again. The same goes for a change between °C and °F or mm and inch.

## What the weather pictures mean

The weather service [Open-Meteo](https://open-meteo.com/) decides which weather it is at your place. The theme draws it.

### Sky and clouds

| Weather | On the screen |
| --- | --- |
| Clear | Sun, or moon and stars |
| Mainly clear | The same, with one small cloud drifting by |
| Partly cloudy | The same, with two clouds drifting by |
| Overcast | Grey sky with big clouds, no sun or moon |
| Fog | Fog in front of the hills or the city. The sun or the moon shines through, unless there are many clouds above the fog: then the sky is grey |

### Rain, snow and thunderstorms

| Weather | On the screen |
| --- | --- |
| Drizzle | Big clouds, the lightest rain |
| Light or moderate rain | Big clouds, more rain |
| Heavy rain | Big clouds, the strongest rain |
| Rain showers | Two separate clouds, and rain that stops and starts. The sun or the moon stays visible |
| Light or moderate snow | Big clouds, some snow |
| Heavy snow | Big clouds, a lot of snow |
| Snow showers | Like rain showers, with snow |
| Thunderstorm, with or without hail | Big clouds, lightning and heavy rain |

Freezing rain and freezing drizzle look like normal rain and drizzle.
With showers, the sky is blue when there are few clouds at middle height (3 to 8 km), and grey when they cover half of the sky or more. Fog follows the same rule.

### Wind

| Wind speed | On the screen |
| --- | --- |
| Below about 20 km/h | Calm: no wind lines, the trees or antennas stand still |
| From about 20 km/h | Windy: pale lines cross the sky, the trees or antennas sway, the windsock or flag flies |
| From about 39 km/h | Strong wind: all of this gets stronger |

Wind can appear together with any other weather. Short gusts do not count.

### Colour of the sky

The colour shows how high the sun is: orange and pink when it is low, light blue and then deeper blue when it is higher, dark at night.

### The numbers

- **Big yellow number:** the temperature now, in °C, or in °F if you chose that.
- **Two numbers with a slash:** the high and the low of today.
- **mm** (or **in** for inch): the rain of the **last 15 minutes**, not of the whole day. Snow counts too, as melted water.

The weather is updated every 10 minutes, the high and low every hour. **A soft bar that moves over the text** means that the weather is at least 30 minutes old, or has not arrived yet.

## Your location

The TV sends your location to the weather service Open-Meteo, rounded to about 1 km and without encryption. It does this only after you tick the box.

## Credits and licence

- Weather data by [Open-Meteo.com](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Their free service is for non-commercial use.
- Font: Arvo Bold by Anton Koovit, [SIL Open Font License](generator/fonts/OFL-arvo.txt). The 12-hour clock uses a changed copy of it, called Sky Clock, for the time.
- The themes: © sanerdemirel, [CC BY-NC 4.0](LICENSE). You may share and change them with credit, but not use them commercially. To ask about commercial use, open an issue.

Want to change the themes or build them yourself? See the [technical details](TECHNICAL.md).
