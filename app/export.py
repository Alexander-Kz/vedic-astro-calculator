"""
Markdown Export for Vedic Astrology Calculator
===============================================
Generates LLM-optimized markdown from engine result dicts.
"""

import sys
from pathlib import Path

from .engine import PLANETS, VARGA_FUNCS, MAIN_VARGAS, DASA_LEVEL_NAMES, SIGNS


def _load_system_prompt():
    """Load the Vedic analysis system prompt from the prompts directory."""
    if getattr(sys, "frozen", False):
        # PyInstaller bundle
        base = Path(sys._MEIPASS) / "prompts"
    else:
        base = Path(__file__).resolve().parent.parent / "prompts"
    prompt_path = base / "vedic_analysis_system_prompt.md"
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8")
    return ""


def _fmt_varga_md(chart):
    lines = []
    lines.append(f"Ascendant: {chart['lagna_sign']} {round(chart['lagna_longitude'] % 30, 2)}°\n")
    lines.append("| Planet | Sign | House | Degree in Sign | Retrograde |")
    lines.append("|--------|------|-------|----------------|------------|")
    for pname, pd in chart["planets"].items():
        retro = "Yes" if pd.get("Retrograde") else "No"
        lines.append(f"| {pname} | {pd['Sign']} | {pd['House']} | {round(pd['DegreeInSign'], 2)}° | {retro} |")
    lines.append("\n**Houses:** " + ", ".join(
        f"H{i}: {chart['houses'][str(i)]['HouseSignName']} (lord: {chart['houses'][str(i)]['SignLord']})"
        for i in range(1, 13)
    ))
    return "\n".join(lines)


def _fmt_annual_chart_md(chart):
    lines = []
    asc = chart.get("ascendant", {})
    lines.append(f"Ascendant: {asc.get('sign', '?')}")
    lines.append("| Planet | Sign | House | Retrograde |")
    lines.append("|--------|------|-------|------------|")
    for pname, pd in chart.get("planets", {}).items():
        retro = "Yes" if pd.get("retrograde") else "No"
        lines.append(f"| {pname} | {pd['sign']} | {pd['house']} | {retro} |")
    return "\n".join(lines)


def _generate_dasha_md(dasa_data):
    """Generate dasha section of markdown. Handles levels 1-5."""
    md = []
    tl = dasa_data.get("full_timeline", [])
    levels = dasa_data.get("levels", 2)
    detail_range = dasa_data.get("detail_range")

    if not tl:
        return md

    md.append("\n---")
    md.append("## Vimshottari Dasa (Planetary Period System)")
    md.append(
        "The Vimshottari Dasa is the primary Vedic timing system. Life is divided into "
        "major periods (Mahadasha, 6–20 years each) ruled by a planet, and progressively "
        "finer sub-periods within each. The starting period is determined by the Moon's "
        "Nakshatra at birth.\n"
    )
    md.append(f"**Depth:** {levels} ({DASA_LEVEL_NAMES.get(levels, '?')})")
    if detail_range and detail_range.get("start"):
        md.append(
            f"**Detail range (levels 3+):** {detail_range['start']} to {detail_range['end']}"
        )
    md.append("")

    # Level 1: Mahadasha table (always full timeline)
    md.append("### Mahadasha Timeline (Major Periods)")
    md.append("| Planet | Start Date | End Date |")
    md.append("|--------|------------|----------|")
    for ev in tl:
        if ev["level"] == 1:
            md.append(f"| {ev['lords'][0]} | {ev['start_date']} | {ev['end_date']} |")

    # Level 2: Antardasha grouped by Mahadasha
    if levels >= 2:
        md.append("\n### Antardasha Detail (Sub-Periods)")
        md.append("Format: Mahadasha / Antardasha: start – end\n")
        cur_md = None
        for ev in tl:
            if ev["level"] == 1:
                cur_md = ev["lords"][0]
                md.append(
                    f"\n**{cur_md} Mahadasha ({ev['start_date']} – {ev['end_date']})**"
                )
            elif ev["level"] == 2:
                md.append(
                    f"- {'/'.join(ev['lords'])}: {ev['start_date']} – {ev['end_date']}"
                )

    # Levels 3+: compact hierarchical format (only events in detail range)
    if levels >= 3:
        deep_events = [ev for ev in tl if ev["level"] >= 3]
        if deep_events:
            max_deep = max(ev["level"] for ev in deep_events)
            min_deep = 3
            if min_deep == max_deep:
                level_label = DASA_LEVEL_NAMES.get(min_deep, f"Level {min_deep}")
            else:
                level_label = (
                    f"{DASA_LEVEL_NAMES.get(min_deep, f'L{min_deep}')} through "
                    f"{DASA_LEVEL_NAMES.get(max_deep, f'L{max_deep}')}"
                )
            md.append(f"\n### Deep Dasha Detail ({level_label})")
            if detail_range and detail_range.get("start"):
                md.append(
                    f"Showing {level_label} for "
                    f"{detail_range['start']} to {detail_range['end']}.\n"
                )
            else:
                md.append(f"Showing {level_label} for default ±3 years from today.\n")

            md.append(
                "Each line shows the full lord chain (Mahadasha/Antardasha/Pratyantara/...) "
                "with start and end dates. Indentation indicates nesting depth.\n"
            )

            for ev in deep_events:
                indent = "  " * (ev["level"] - 2)
                lords_str = "/".join(ev["lords"])
                if ev["level"] >= 4 and "start_datetime" in ev:
                    time_str = f"{ev['start_datetime']} – {ev['end_datetime']}"
                else:
                    time_str = f"{ev['start_date']} – {ev['end_date']}"
                md.append(f"{indent}- {lords_str}: {time_str}")

    return md


def _fmt_current_dasha_md(current_dasa):
    """Format current dasha chain as a single line."""
    if not current_dasa:
        return ""
    chain = []
    for i in range(1, 6):
        key = f"PD{i}"
        if key in current_dasa:
            chain.append(current_dasa[key])
    if chain:
        return f"**Current Dasha:** {'/'.join(chain)}"
    return ""


def _fmt_ashtakavarga_md(av_data, natal):
    """Format Ashtakavarga as SAV table + BAV highlights."""
    if not av_data:
        return []
    md = []
    md.append("\n---")
    md.append("## Ashtakavarga (Planetary Strength by Sign)")
    md.append(
        "Ashtakavarga assigns bindu (benefic points, 0-8) to each sign for each planet. "
        "SAV (Sarvashtakavarga) is the sum of all 7 planet BAVs per sign (range 18-35, "
        "total always = 337). Signs with SAV ≥ 30 are strong for transits; ≤ 25 are weak.\n"
    )

    sav = av_data.get("sav", [])
    bav = av_data.get("bav", {})
    signs = av_data.get("sign_names", SIGNS)

    # SAV table with natal planets
    planets_in_sign = {}
    if natal:
        for pname, pd in natal.get("planets", {}).items():
            si = int(pd["NirayanaLongitude"] % 360 / 30) % 12
            planets_in_sign.setdefault(si, []).append(pname)

    md.append("### SAV (Sarvashtakavarga) — Combined Strength per Sign")
    md.append("| Sign | SAV Bindus | Natal Planets |")
    md.append("|------|-----------|---------------|")
    for i in range(12):
        plist = ", ".join(planets_in_sign.get(i, [])) or "—"
        md.append(f"| {signs[i]} | {sav[i]} | {plist} |")
    md.append(f"\n**SAV Total:** {av_data.get('sav_total', sum(sav))}")

    # BAV highlights: only extreme values (0-2 and 7-8)
    highlights = []
    for planet, table in bav.items():
        for i, val in enumerate(table):
            if val <= 2:
                highlights.append(f"- {planet} in {signs[i]}: **{val}** bindus (weak)")
            elif val >= 7:
                highlights.append(f"- {planet} in {signs[i]}: **{val}** bindus (very strong)")

    if highlights:
        md.append("\n### BAV Highlights (Extreme Values)")
        md.append("Individual planet strength in specific signs (only showing ≤2 or ≥7 bindus):\n")
        md.extend(highlights)

    return md


def _fmt_yogas_md(yogas):
    """Format detected yogas grouped by category."""
    if not yogas:
        return []
    md = []
    md.append("\n---")
    md.append("## Yogas (Planetary Combinations)")
    md.append(
        "Yogas are specific planetary combinations that modify the chart's overall "
        "promise. They can indicate exceptional talents, wealth, power, challenges, or "
        "spiritual advancement depending on the type.\n"
    )
    md.append(f"**{len(yogas)} yoga(s) detected:**\n")

    # Group by category
    by_cat = {}
    for y in yogas:
        cat = y.get("category", "Other")
        by_cat.setdefault(cat, []).append(y)

    for cat, items in by_cat.items():
        md.append(f"### {cat}")
        for y in items:
            planets = ", ".join(y.get("planets", []))
            houses = ", ".join(str(h) for h in y.get("houses", []))
            strength = y.get("strength", "")
            md.append(f"**{y['name']}** [{strength}]")
            md.append(f"- Planets: {planets} | Houses: {houses}")
            md.append(f"- {y['description']}\n")

    return md


def _fmt_doshas_md(doshas):
    """Format detected doshas."""
    if not doshas:
        return []
    md = []
    md.append("\n---")
    md.append("## Doshas (Afflictions)")
    md.append(
        "Doshas are planetary configurations indicating specific challenges or karmic "
        "patterns. Their presence doesn't guarantee negative outcomes — remedies exist, "
        "and severity varies based on chart context.\n"
    )

    for d in doshas:
        present = d.get("present", True)
        severity = d.get("severity", "Unknown")
        if present is False and severity == "Absent":
            md.append(f"**{d['name']}:** {severity}")
            md.append(f"- {d['details']}\n")
        else:
            md.append(f"**{d['name']}** — Severity: {severity}")
            md.append(f"- Planets: {', '.join(d.get('planets_involved', []))}")
            md.append(f"- {d['details']}\n")

    return md


def _fmt_bhava_chalit_md(bc):
    """Format Bhava Chalit shifted planets."""
    if not bc:
        return []
    md = []
    shifted = bc.get("shifted_planets", [])
    md.append("\n---")
    md.append("## Bhava Chalit (Midpoint House Chart)")
    md.append(
        "In the Bhava Chalit system, the Ascendant degree is the midpoint (not cusp) of "
        "the 1st house. Planets near sign boundaries may shift to a different house than "
        "in the Rasi chart. This affects event prediction — use Rasi for personality traits, "
        "Bhava Chalit for timing events.\n"
    )

    if shifted:
        md.append("**Planets that shift houses:**\n")
        md.append("| Planet | Rasi House | Bhava House | Rasi Sign | Bhava Sign |")
        md.append("|--------|-----------|------------|-----------|-----------|")
        for s in shifted:
            md.append(
                f"| {s['planet']} | {s['rasi_house']} | {s['bhava_house']} "
                f"| {s['rasi_sign']} | {s['bhava_sign']} |"
            )
    else:
        md.append("No planets shift between Rasi and Bhava houses in this chart.")

    return md


def _fmt_transits_v2_md(transits):
    """Format reformed transit data: slow planet ingresses + Sade Sati."""
    if not transits:
        return []
    md = []
    tr = transits.get("range", {})
    md.append("\n---")
    md.append(f"## Transits ({tr.get('from', '?')} to {tr.get('to', '?')})")
    md.append(
        "Transit analysis shows when slow-moving planets (Jupiter, Saturn, Rahu, Ketu) "
        "change signs. These are the primary timing triggers in Vedic astrology. SAV bindus "
        "indicate how favorable each transit sign is (higher = more benefic results). "
        "Natal aspects show which natal planets are activated by the transit.\n"
    )

    spi = transits.get("slow_planet_ingresses", {})
    for planet in ["Jupiter", "Saturn", "Rahu", "Ketu"]:
        periods = spi.get(planet, [])
        if not periods:
            continue
        md.append(f"\n### {planet} Transits")
        md.append("| Sign | House | Entry | Exit | SAV | Natal Aspects |")
        md.append("|------|-------|-------|------|-----|---------------|")
        for p in periods:
            sav_str = str(p.get("sav_bindus", "?")) if p.get("sav_bindus") is not None else "—"
            aspects = p.get("natal_aspects", [])
            if aspects:
                asp_str = ", ".join(
                    f"{a['natal_planet']} ({a['aspect_type']})" for a in aspects
                )
            else:
                asp_str = "—"
            md.append(
                f"| {p['sign']} | {p['house']} | {p['entry_date']} | {p['exit_date']} "
                f"| {sav_str} | {asp_str} |"
            )

    # Sade Sati
    ss = transits.get("sade_sati", {})
    if ss:
        md.append("\n### Sade Sati (Saturn's 7.5-Year Transit)")
        md.append(
            "Sade Sati occurs when Saturn transits the 12th, 1st, and 2nd houses from "
            "the natal Moon sign. It is a period of major life restructuring lasting ~7.5 years.\n"
        )
        md.append(f"- **Moon sign:** {ss.get('moon_sign', '?')}")
        md.append(f"- **Currently active:** {'Yes' if ss.get('active') else 'No'}")
        if ss.get("active") and ss.get("current_phase"):
            md.append(f"- **Current phase:** {ss['current_phase']}")

        periods = ss.get("periods", [])
        if periods:
            md.append("\n| Phase | Saturn Sign | Start | End |")
            md.append("|-------|------------|-------|-----|")
            for p in periods:
                md.append(
                    f"| {p['phase']} | {p['saturn_sign']} | {p['start']} | {p['end']} |"
                )

    return md


def generate_main_md(cfg, result):
    """Generate LLM-optimized Markdown for main charts. Returns string."""
    md = []

    md.append(f"# {cfg['name']} — Vedic Astrology (Main Charts)")
    md.append(f"Birth: {cfg['birth_date']} {cfg['birth_time']} UTC{cfg['timezone']}, {cfg['city']} ({cfg['latitude']}, {cfg['longitude']})")
    md.append("")
    md.append("> This file contains Vedic (Jyotish) sidereal astrology data.")
    md.append("> All planetary positions are **sidereal** (not tropical), calculated using the **True Chitrapaksha** ayanamsa (compatible with Jagannatha Hora).")
    md.append("> House numbers are counted from the Ascendant sign as the 1st house (Whole Sign house system).")

    # Current Dasha
    current_dasa = result.get("current_dasa")
    if current_dasa:
        md.append("")
        md.append(_fmt_current_dasha_md(current_dasa))

    # D1 Natal
    n = result.get("natal")
    if n:
        rc = n.get("rasi_chakra", {})
        asc = rc.get("ascendant", {})
        md.append(f"\nAyanamsa: True Chitrapaksha | Julian Day: {n.get('julian_day', '?')}")

        md.append(f"\n## D1 Rasi Chart (Natal Horoscope)")
        md.append("The D1 chart is the primary birth chart showing planetary positions at the moment of birth.\n")
        md.append(f"Ascendant: {asc.get('sign', '?')} {asc.get('degree', 0)}°\n")
        md.append("| Planet | Sign | House | Degree in Sign | Sidereal Longitude | Nakshatra | Pada | Retrograde |")
        md.append("|--------|------|-------|----------------|--------------------|-----------| -----|------------|")
        for pname, pd in n["planets"].items():
            sign = pd["PlanetRasiSign"]["Name"]
            h = pd["HousePlanetOccupiesBasedOnLongitudes"].replace("House", "")
            retro = "Yes" if pd.get("Retrograde") else "No"
            md.append(f"| {pname} | {sign} | {h} | {round(pd['DegreeInSign'], 2)}° | {round(pd['NirayanaLongitude'], 2)}° | {pd['Nakshatra']} | {pd['Pada']} | {retro} |")

        md.append("\n**Houses (sign = lord):**")
        for i in range(1, 13):
            h = n["houses"][str(i)]
            md.append(f"- House {i}: {h['HouseSignName']} (lord: {h['SignLord']})")

        # Panchanga
        p = n.get("panchanga", {})
        ti = p.get("tithi", {})
        na = p.get("nakshatra", {})
        day_birth = "Yes" if p.get("is_day_birth") else "No"
        md.append(f"\n### Panchanga (Vedic Calendar Elements)")
        md.append("Panchanga consists of five elements: Tithi (lunar day), Nakshatra (lunar mansion), Yoga (Sun-Moon angular relationship), Karana (half-tithi), and weekday.\n")
        md.append(f"- **Tithi:** {ti.get('name', '?')} (#{ti.get('number', '?')})")
        md.append(f"- **Nakshatra:** {na.get('name', '?')}, Pada {na.get('pada', '?')}")
        md.append(f"- **Yoga:** {p.get('yoga', '?')}")
        md.append(f"- **Karana:** {p.get('karana', '?')}")
        md.append(f"- **Day of week:** {p.get('day_of_week', '?')}")
        md.append(f"- **Day birth (Sun above horizon):** {day_birth}")

        # Dignities
        digs = rc.get("dignities", {})
        if digs:
            md.append(f"\n### Planetary Dignities")
            md.append("Dignity shows the strength of a planet based on its sign placement: Exalted (strongest), Own Sign / Mooltrikona (strong), Normal (neutral), Debilitated (weakest).\n")
            for pl, statuses in digs.items():
                md.append(f"- **{pl}:** {', '.join(statuses)}")

        # Aspects
        asps = rc.get("aspects", {})
        if asps:
            md.append(f"\n### Graha Drishti (Planetary Aspects)")
            md.append("Vedic planetary aspects — each planet casts its influence on the listed signs.\n")
            for pl, signs in asps.items():
                md.append(f"- **{pl}** aspects: {', '.join(signs)}")

        # Chara Karakas
        ck = rc.get("chara_karakas", {})
        if ck:
            md.append(f"\n### Chara Karakas (Variable Significators)")
            md.append("Chara Karakas assign life-role significators based on planetary degrees in this specific birth chart.\n")
            karaka_desc = {
                "Atmakaraka": "soul, self (highest degree planet)",
                "Amatyakaraka": "mind, career",
                "Bhratrikaraka": "siblings, courage",
                "Matrikaraka": "mother, nurturing",
                "Putrakaraka": "children, creativity",
                "Gnatikaraka": "rivals, diseases",
                "Darakaraka": "spouse (lowest degree planet)",
            }
            for kname, kdata in ck.items():
                desc = karaka_desc.get(kname, "")
                desc_str = f" — {desc}" if desc else ""
                md.append(f"- **{kname}**{desc_str}: {kdata['planet']} ({kdata['degree_in_sign']}°)")

        # Yogi
        yp = rc.get("yogi_planets", {})
        if yp:
            md.append(f"\n### Yogi Planets")
            md.append("Yogi planets are derived from the Sun-Moon degree sum. The Yogi planet brings prosperity, the Avayogi obstructs, and the Sahayogi supports the Yogi.\n")
            md.append(f"- **Yogi:** {yp['yogi_planet']} (nakshatra: {yp['yogi_nakshatra']}, point: {yp['yogi_point_sign']} {yp['yogi_point']}°)")
            md.append(f"- **Avayogi:** {yp['avayogi_planet']} (nakshatra: {yp['avayogi_nakshatra']})")
            md.append(f"- **Sahayogi:** {yp['sahayogi_planet']}")

    # Ashtakavarga
    av_data = result.get("ashtakavarga")
    if av_data:
        md.extend(_fmt_ashtakavarga_md(av_data, result.get("natal")))

    # Yogas
    yogas = result.get("yogas")
    if yogas:
        md.extend(_fmt_yogas_md(yogas))

    # Doshas
    doshas = result.get("doshas")
    if doshas:
        md.extend(_fmt_doshas_md(doshas))

    # Bhava Chalit
    bc = result.get("bhava_chalit")
    if bc:
        md.extend(_fmt_bhava_chalit_md(bc))

    # Divisional Charts (main: D2, D3, D9, D10)
    main_vargas = result.get("main_vargas", {})
    varga_order = ["D2", "D3", "D9", "D10"]
    first_varga = True
    for vkey in varga_order:
        if vkey in main_vargas:
            if first_varga:
                md.append("\n---")
                md.append("## Divisional Charts (Vargas)")
                md.append("Divisional charts subdivide each zodiac sign to reveal details about specific life areas. Planets may change signs in divisional charts compared to D1.\n")
                first_varga = False
            desc = VARGA_FUNCS[vkey][0]
            md.append(f"\n### {vkey} {desc}")
            md.append(_fmt_varga_md(main_vargas[vkey]))

    # Vimshottari Dasa
    dasa = result.get("dasa", {})
    md.extend(_generate_dasha_md(dasa))

    # Transits v2
    trans = result.get("transits")
    if trans:
        md.extend(_fmt_transits_v2_md(trans))

    return "\n".join(md)


def generate_additional_md(cfg, result):
    """Generate LLM-optimized Markdown for additional charts. Returns string."""
    md = []
    md.append(f"# {cfg['name']} — Vedic Astrology (Additional Charts)")
    md.append(f"Birth: {cfg['birth_date']} {cfg['birth_time']} UTC{cfg['timezone']}, {cfg['city']} ({cfg['latitude']}, {cfg['longitude']})")
    md.append("")
    md.append("> This file contains additional divisional charts and annual prediction charts.")
    md.append("> All positions are sidereal (True Chitrapaksha ayanamsa). See the main charts file for D1 natal data.")

    # Additional divisional charts
    add_vargas = result.get("additional_vargas", {})
    add_keys = [k for k in VARGA_FUNCS if k not in MAIN_VARGAS]
    first_varga = True
    for vkey in add_keys:
        if vkey in add_vargas:
            if first_varga:
                md.append("\n## Additional Divisional Charts (Vargas)")
                md.append("These charts subdivide zodiac signs further to reveal details about specific life areas. The \"D\" number indicates the subdivision factor (e.g. D12 divides each sign into 12 parts).\n")
                first_varga = False
            desc = VARGA_FUNCS[vkey][0]
            md.append(f"\n### {vkey} {desc}")
            md.append(_fmt_varga_md(add_vargas[vkey]))

    # Tajaka
    tajaka = result.get("tajaka", {})
    if tajaka:
        md.append(f"\n---")
        md.append(f"## Tajaka Varshaphal (Solar Return Annual Charts)")
        md.append("A Tajaka chart is cast for the exact moment when the Sun returns to its natal sidereal longitude each year (solar return). It is used for annual predictions — the planetary positions in each year's chart indicate the themes and events for that year.\n")
        for year in sorted(tajaka.keys()):
            ch = tajaka[year]
            dt = ch.get("solar_return_datetime", "?")
            md.append(f"\n### Year {year} — Solar return: {dt}")
            md.append(_fmt_annual_chart_md(ch))

    # Tithi Pravesha
    tp = result.get("tithi_pravesha", {})
    if tp:
        md.append(f"\n---")
        md.append(f"## Tithi Pravesha (Annual Tithi Return Charts)")
        md.append("Tithi Pravesha is a Vedic annual chart cast for the moment when the Sun-Moon angular relationship (tithi) returns to the same tithi as at birth. It is used as an alternative annual prediction method, especially in the tradition of Pt. Sanjay Rath.\n")
        for year in sorted(tp.keys()):
            ch = tp[year]
            dt = ch.get("tithi_pravesha_datetime", "?")
            md.append(f"\n### Year {year} — Tithi return: {dt}")
            md.append(_fmt_annual_chart_md(ch))

    return "\n".join(md)


def generate_combined_md(cfg, result):
    """Generate combined markdown (main + additional)."""
    main = generate_main_md(cfg, result)
    additional = generate_additional_md(cfg, result)
    # Replace the additional header to avoid duplicate birth info
    additional_body = additional.split("\n", 5)
    if len(additional_body) > 5:
        additional_trimmed = "\n---\n\n" + "\n".join(additional_body[5:])
    else:
        additional_trimmed = "\n\n---\n\n" + additional
    return main + additional_trimmed


def generate_full_md(cfg, result, embed_prompt=False):
    """
    Generate a single comprehensive markdown file (main + additional combined).
    Used by the GUI app for single-file output.

    Args:
        embed_prompt: If True, prepend the system prompt for LLM analysis.
    """
    md = []

    if embed_prompt:
        prompt_text = _load_system_prompt()
        if prompt_text:
            md.append(prompt_text)
            md.append("\n\n---\n\n"
                      "# НАЧАЛО ДАННЫХ КАРТЫ\n"
                      "Ниже — данные натальной карты для анализа.\n"
                      "Используй инструкции выше для проведения консультации.\n\n---\n")

    # Header
    md.append(f"# {cfg['name']} — Vedic Astrology")
    md.append(f"Birth: {cfg['birth_date']} {cfg['birth_time']} UTC{cfg['timezone']}, {cfg['city']} ({cfg['latitude']}, {cfg['longitude']})")
    md.append("")
    md.append("> This file contains complete Vedic (Jyotish) sidereal astrology data.")
    md.append("> All planetary positions are **sidereal** (not tropical), calculated using the **True Chitrapaksha** ayanamsa (compatible with Jagannatha Hora).")
    md.append("> House numbers are counted from the Ascendant sign as the 1st house (Whole Sign house system).")

    # Current Dasha
    current_dasa = result.get("current_dasa")
    if current_dasa:
        md.append("")
        md.append(_fmt_current_dasha_md(current_dasa))

    # D1 Natal
    n = result.get("natal")
    if n:
        rc = n.get("rasi_chakra", {})
        asc = rc.get("ascendant", {})
        md.append(f"\nAyanamsa: True Chitrapaksha | Julian Day: {n.get('julian_day', '?')}")

        md.append(f"\n## D1 Rasi Chart (Natal Horoscope)")
        md.append("The D1 chart is the primary birth chart showing planetary positions at the moment of birth.\n")
        md.append(f"Ascendant: {asc.get('sign', '?')} {asc.get('degree', 0)}°\n")
        md.append("| Planet | Sign | House | Degree in Sign | Sidereal Longitude | Nakshatra | Pada | Retrograde |")
        md.append("|--------|------|-------|----------------|--------------------|-----------| -----|------------|")
        for pname, pd in n["planets"].items():
            sign = pd["PlanetRasiSign"]["Name"]
            h = pd["HousePlanetOccupiesBasedOnLongitudes"].replace("House", "")
            retro = "Yes" if pd.get("Retrograde") else "No"
            md.append(f"| {pname} | {sign} | {h} | {round(pd['DegreeInSign'], 2)}° | {round(pd['NirayanaLongitude'], 2)}° | {pd['Nakshatra']} | {pd['Pada']} | {retro} |")

        md.append("\n**Houses (sign = lord):**")
        for i in range(1, 13):
            h = n["houses"][str(i)]
            md.append(f"- House {i}: {h['HouseSignName']} (lord: {h['SignLord']})")

        # Panchanga
        p = n.get("panchanga", {})
        ti = p.get("tithi", {})
        na = p.get("nakshatra", {})
        day_birth = "Yes" if p.get("is_day_birth") else "No"
        md.append(f"\n### Panchanga (Vedic Calendar Elements)")
        md.append("Panchanga consists of five elements: Tithi (lunar day), Nakshatra (lunar mansion), Yoga (Sun-Moon angular relationship), Karana (half-tithi), and weekday.\n")
        md.append(f"- **Tithi:** {ti.get('name', '?')} (#{ti.get('number', '?')})")
        md.append(f"- **Nakshatra:** {na.get('name', '?')}, Pada {na.get('pada', '?')}")
        md.append(f"- **Yoga:** {p.get('yoga', '?')}")
        md.append(f"- **Karana:** {p.get('karana', '?')}")
        md.append(f"- **Day of week:** {p.get('day_of_week', '?')}")
        md.append(f"- **Day birth (Sun above horizon):** {day_birth}")

        # Dignities
        digs = rc.get("dignities", {})
        if digs:
            md.append(f"\n### Planetary Dignities")
            md.append("Dignity shows the strength of a planet based on its sign placement: Exalted (strongest), Own Sign / Mooltrikona (strong), Normal (neutral), Debilitated (weakest).\n")
            for pl, statuses in digs.items():
                md.append(f"- **{pl}:** {', '.join(statuses)}")

        # Aspects
        asps = rc.get("aspects", {})
        if asps:
            md.append(f"\n### Graha Drishti (Planetary Aspects)")
            md.append("Vedic planetary aspects — each planet casts its influence on the listed signs.\n")
            for pl, signs in asps.items():
                md.append(f"- **{pl}** aspects: {', '.join(signs)}")

        # Chara Karakas
        ck = rc.get("chara_karakas", {})
        if ck:
            md.append(f"\n### Chara Karakas (Variable Significators)")
            md.append("Chara Karakas assign life-role significators based on planetary degrees in this specific birth chart.\n")
            karaka_desc = {
                "Atmakaraka": "soul, self (highest degree planet)",
                "Amatyakaraka": "mind, career",
                "Bhratrikaraka": "siblings, courage",
                "Matrikaraka": "mother, nurturing",
                "Putrakaraka": "children, creativity",
                "Gnatikaraka": "rivals, diseases",
                "Darakaraka": "spouse (lowest degree planet)",
            }
            for kname, kdata in ck.items():
                desc = karaka_desc.get(kname, "")
                desc_str = f" — {desc}" if desc else ""
                md.append(f"- **{kname}**{desc_str}: {kdata['planet']} ({kdata['degree_in_sign']}°)")

        # Yogi
        yp = rc.get("yogi_planets", {})
        if yp:
            md.append(f"\n### Yogi Planets")
            md.append("Yogi planets are derived from the Sun-Moon degree sum. The Yogi planet brings prosperity, the Avayogi obstructs, and the Sahayogi supports the Yogi.\n")
            md.append(f"- **Yogi:** {yp['yogi_planet']} (nakshatra: {yp['yogi_nakshatra']}, point: {yp['yogi_point_sign']} {yp['yogi_point']}°)")
            md.append(f"- **Avayogi:** {yp['avayogi_planet']} (nakshatra: {yp['avayogi_nakshatra']})")
            md.append(f"- **Sahayogi:** {yp['sahayogi_planet']}")

    # Ashtakavarga
    av_data = result.get("ashtakavarga")
    if av_data:
        md.extend(_fmt_ashtakavarga_md(av_data, result.get("natal")))

    # Yogas
    yogas = result.get("yogas")
    if yogas:
        md.extend(_fmt_yogas_md(yogas))

    # Doshas
    doshas = result.get("doshas")
    if doshas:
        md.extend(_fmt_doshas_md(doshas))

    # Bhava Chalit
    bc = result.get("bhava_chalit")
    if bc:
        md.extend(_fmt_bhava_chalit_md(bc))

    # ALL Divisional Charts (main + additional)
    all_vargas = {}
    all_vargas.update(result.get("main_vargas", {}))
    all_vargas.update(result.get("additional_vargas", {}))
    first_varga = True
    for vkey in VARGA_FUNCS:
        if vkey in all_vargas:
            if first_varga:
                md.append("\n---")
                md.append("## Divisional Charts (Vargas)")
                md.append("Divisional charts subdivide each zodiac sign to reveal details about specific life areas. Planets may change signs in divisional charts compared to D1.\n")
                first_varga = False
            desc = VARGA_FUNCS[vkey][0]
            md.append(f"\n### {vkey} {desc}")
            md.append(_fmt_varga_md(all_vargas[vkey]))

    # Vimshottari Dasa
    dasa = result.get("dasa", {})
    md.extend(_generate_dasha_md(dasa))

    # Transits v2
    trans = result.get("transits")
    if trans:
        md.extend(_fmt_transits_v2_md(trans))

    # Tajaka
    tajaka = result.get("tajaka", {})
    if tajaka:
        md.append(f"\n---")
        md.append(f"## Tajaka Varshaphal (Solar Return Annual Charts)")
        md.append("A Tajaka chart is cast for the exact moment when the Sun returns to its natal sidereal longitude each year (solar return). It is used for annual predictions — the planetary positions in each year's chart indicate the themes and events for that year.\n")
        for year in sorted(tajaka.keys()):
            ch = tajaka[year]
            dt = ch.get("solar_return_datetime", "?")
            md.append(f"\n### Year {year} — Solar return: {dt}")
            md.append(_fmt_annual_chart_md(ch))

    # Tithi Pravesha
    tp = result.get("tithi_pravesha", {})
    if tp:
        md.append(f"\n---")
        md.append(f"## Tithi Pravesha (Annual Tithi Return Charts)")
        md.append("Tithi Pravesha is a Vedic annual chart cast for the moment when the Sun-Moon angular relationship (tithi) returns to the same tithi as at birth. It is used as an alternative annual prediction method, especially in the tradition of Pt. Sanjay Rath.\n")
        for year in sorted(tp.keys()):
            ch = tp[year]
            dt = ch.get("tithi_pravesha_datetime", "?")
            md.append(f"\n### Year {year} — Tithi return: {dt}")
            md.append(_fmt_annual_chart_md(ch))

    return "\n".join(md)


def generate_dasha_detail_md(cfg, detail_timeline, detail_range, depth_level,
                             embed_prompt=False):
    """
    Generate a standalone markdown file for a single dasha detail period.

    Args:
        cfg: Birth data config dict
        detail_timeline: List of dasha events from vimshottari_timeline()
        detail_range: {"start": "DD/MM/YYYY", "end": "DD/MM/YYYY"}
        depth_level: int (3-5)
        embed_prompt: If True, prepend the system prompt for LLM analysis.
    """
    md = []

    if embed_prompt:
        prompt_text = _load_system_prompt()
        if prompt_text:
            md.append(prompt_text)
            md.append("\n\n---\n\n"
                      "# НАЧАЛО ДАННЫХ КАРТЫ\n"
                      "Ниже — детализация Даши для анализа конкретного периода.\n"
                      "Используй инструкции выше для проведения консультации.\n\n---\n")
    start = detail_range.get("start", "?")
    end = detail_range.get("end", "?")
    level_name = DASA_LEVEL_NAMES.get(depth_level, f"Level {depth_level}")

    md.append(f"# {cfg['name']} — Dasha Detail: {start} to {end}")
    md.append(f"Birth: {cfg['birth_date']} {cfg['birth_time']} UTC{cfg['timezone']}, {cfg['city']} ({cfg['latitude']}, {cfg['longitude']})")
    md.append(f"\n**Depth:** {depth_level} ({level_name})")
    md.append(f"**Period:** {start} to {end}\n")

    if not detail_timeline:
        md.append("No dasha events found for this period.")
        return "\n".join(md)

    # Format as dasha data dict for reuse
    dasa_data = {
        "full_timeline": detail_timeline,
        "levels": depth_level,
        "detail_range": detail_range,
    }
    md.extend(_generate_dasha_md(dasa_data))

    return "\n".join(md)


def save_prompt_file(save_dir):
    """
    Save the system prompt as a separate file in the given directory.
    Returns the path if successful, None otherwise.
    """
    prompt_text = _load_system_prompt()
    if not prompt_text:
        return None
    path = Path(save_dir) / "Vedic_Astrology_System_Prompt.md"
    path.write_text(prompt_text, encoding="utf-8")
    return path
