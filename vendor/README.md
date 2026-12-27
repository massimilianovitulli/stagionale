# Files of other projects, served from our own site

The app used to load these from Google Fonts and jsDelivr; they are here so that a phone opening Foreclime contacts no font or script host.

| file | from (npm) | licence |
|---|---|---|
| inter-latin-wght-normal.woff2, inter-latin-ext-wght-normal.woff2 | @fontsource-variable/inter 5.2.8 (Inter by Rasmus Andersson, variable weight, latin and latin-ext subsets) | SIL Open Font License 1.1, LICENSE-inter.txt |
| TwemojiCountryFlags.woff2 | country-flag-emoji-polyfill 0.1.8 (flags from Twemoji, for systems without flag emoji) | MIT, LICENSE-country-flag-emoji-polyfill.md; Twemoji graphics CC BY 4.0 |
| maplibre-gl.js, maplibre-gl.css | maplibre-gl 4.7.1 (the map of "Meteo in viaggio", loaded only there) | BSD 3-Clause, LICENSE-maplibre-gl.txt |

To update: `npm pack <package>@<version>`, copy the same files, change the version here.
- maplibre-gl-globe.js: MapLibre GL JS 5.24.2 (BSD-3-Clause, same licence file), only for the globe of Deep Dive
