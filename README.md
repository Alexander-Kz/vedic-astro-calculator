# Vedic Astrology Calculator

> A comprehensive offline Vedic (Jyotish) sidereal astrology calculator with a
> polished macOS desktop GUI. Computes the full classical chart and exports it
> as LLM-optimized Markdown for AI interpretation.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Swiss Ephemeris](https://img.shields.io/badge/Swiss%20Ephemeris-pyswisseph-1f6feb)
![Platform](https://img.shields.io/badge/macOS-.app%20%2F%20.dmg-000000?logo=apple)
![License](https://img.shields.io/badge/License-MIT-green)

This calculator computes every data point of a Vedic horoscope — planetary
positions, dashas five levels deep, 30+ classical yogas, doshas, ashtakavarga,
bhava chalit houses, transits, Sade Sati, Tajaka solar returns, divisional
charts — entirely offline, using the Swiss Ephemeris. The output is a single
Markdown file structured for a large language model to read and interpret.

## Why it exists

I wanted a Jyotish tool that did four things at once, and none existed:

- Run **fully offline** — no API calls, no internet dependency.
- Have a **real desktop GUI**, not a CLI plus manual table lookups.
- Produce **LLM-optimized output** — so an AI can deliver the actual reading.
- Handle **historical timezones correctly** — USSR-era decree time and DST
  reforms break naive timezone lookups for anyone born in the 20th century.

So I built one.

## What it computes

- **Core chart** — sidereal planetary positions (Lahiri ayanamsha), house cusps,
  nakshatras, tithi
- **Dashas** — Vimshottari, up to 5 levels deep (Mahadasha → Prana)
- **Yogas** — 30+ classical combinations
- **Doshas** — 5 classical afflictions
- **Ashtakavarga** — BAV / SAV scoring
- **Bhava Chalit** — house-based chart
- **Transits** — current planetary transits, Sade Sati
- **Tajaka** — annual solar-return charts
- **Divisional charts** — the full set of vargas (D-1 through D-60)

## Two interfaces

### macOS desktop app

A `customtkinter` GUI bundled into a native `.app` / `.dmg` via PyInstaller:

- **City autocomplete** — offline search across 33,000+ cities (Latin & Cyrillic)
- **Automatic timezone** — IANA tz database with full historical accuracy
  (Soviet decree time, DST, time-zone reforms)
- **Detail periods** — zoom into a life period for deeper dasha analysis
- **System-prompt embedding** — optionally prepend a professional Vedic-analysis
  prompt to the output file
- **Russian help tooltips** on every setting

Prebuilt installer: see the [Releases](https://github.com/Alexander-Kz/vedic-astro-calculator/releases) page.

### CLI

Batch calculation from a JSON birth-data config:

```bash
python scripts/calculate_all_v5.py --config scripts/sample_config.json
```

## Run from source

```bash
git clone https://github.com/Alexander-Kz/vedic-astro-calculator
cd vedic-astro-calculator
pip install -r app/requirements.txt

# Launch the GUI
python app/gui.py

# Rebuild the macOS .app / .dmg
python app/build.py
```

## Repository layout

```
app/
  gui.py              customtkinter desktop interface
  engine.py           Core ephemeris / chart computation
  yogas.py            30+ classical yoga detection
  doshas.py           Dosha detection
  ashtakavarga.py     BAV / SAV scoring
  bhava_chalit.py     House-based chart
  transits_v2.py      Transits, Sade Sati, Tajaka
  astro_geo.py        Geocoding + historical timezone resolution
  export.py           LLM-optimized Markdown export
  build.py            PyInstaller .app / .dmg builder
  build_cities_db.py  City database builder
  data/cities.db      Offline city database (33K+ cities)
scripts/
  calculate_all_v5.py CLI batch calculator
  sample_config.json  Example birth-data config
prompts/
  vedic_analysis_system_prompt.md   Embedded LLM analysis prompt
```

## Tech stack

Python 3.12, `pyswisseph` (Swiss Ephemeris), `customtkinter`,
`timezonefinder`, `zoneinfo`, SQLite (offline city database), PyInstaller
(`.app` / `.dmg` packaging), `codesign`.

## A note on the design choice

I don't practice Vedic astrology myself. The project's premise is deliberate:
compute *every* classical data point exhaustively and accurately, then let a
language model handle the interpretation. The hard, verifiable part —
astronomical calculation, timezone history, classical rule sets — is what
software should own; the interpretive part is what a language model is good at.

## Author

**Alex Kuzin** — independent AI engineer.

- GitHub: [@Alexander-Kz](https://github.com/Alexander-Kz)
- LinkedIn: [Alexander Kuzin](https://www.linkedin.com/in/alexander-kuzin-baa57a403/)
- Email: alexander.kz.mail@gmail.com

## License

Released under the [MIT License](./LICENSE).
