"""
Ashtakavarga Calculation Module
================================
Computes Bhinnashtakavarga (BAV) for 7 planets + Lagna and
Sarvashtakavarga (SAV) based on BPHS bindu contribution tables.

Reference: Maharishi Parashara, Brihat Parashara Hora Shastra, Chapter 66.
Verified against: jyotish-master/src/Bala/AshtakaVarga.php
"""

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]

AV_PLANETS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]

# ─── BPHS BINDU CONTRIBUTION TABLES ────────────────────────────────────────
# Each entry: offsets (1-indexed from contributing source's sign) that give a bindu.
# BPHS Chapter 66, Verses 43-68.

BINDU_TABLE = {
    "Sun": {  # Verses 43-45
        "Sun":     [1, 2, 4, 7, 8, 9, 10, 11],
        "Moon":    [3, 6, 10, 11],
        "Mars":    [1, 2, 4, 7, 8, 9, 10, 11],
        "Mercury": [3, 5, 6, 9, 10, 11, 12],
        "Jupiter": [5, 6, 9, 11],
        "Venus":   [6, 7, 12],
        "Saturn":  [1, 2, 4, 7, 8, 9, 10, 11],
        "Lagna":   [3, 4, 6, 10, 11, 12],
    },
    "Moon": {  # Verses 46-48
        "Sun":     [3, 6, 7, 8, 10, 11],
        "Moon":    [1, 3, 6, 7, 9, 10, 11],
        "Mars":    [2, 3, 5, 6, 10, 11],
        "Mercury": [1, 3, 4, 5, 7, 8, 10, 11],
        "Jupiter": [1, 2, 4, 7, 8, 10, 11],
        "Venus":   [3, 4, 5, 7, 9, 10, 11],
        "Saturn":  [3, 5, 6, 11],
        "Lagna":   [3, 6, 10, 11],
    },
    "Mars": {  # Verses 49-50
        "Sun":     [3, 5, 6, 10, 11],
        "Moon":    [3, 6, 11],
        "Mars":    [1, 2, 4, 7, 8, 10, 11],
        "Mercury": [3, 5, 6, 11],
        "Jupiter": [6, 10, 11, 12],
        "Venus":   [6, 8, 11, 12],
        "Saturn":  [1, 4, 7, 8, 9, 10, 11],
        "Lagna":   [1, 3, 6, 10, 11],
    },
    "Mercury": {  # Verses 51-52
        "Sun":     [5, 6, 9, 11, 12],
        "Moon":    [2, 4, 6, 8, 10, 11],
        "Mars":    [1, 2, 4, 7, 8, 9, 10, 11],
        "Mercury": [1, 3, 5, 6, 9, 10, 11, 12],
        "Jupiter": [6, 8, 11, 12],
        "Venus":   [1, 2, 3, 4, 5, 8, 9, 11],
        "Saturn":  [1, 2, 4, 7, 8, 9, 10, 11],
        "Lagna":   [1, 2, 4, 6, 8, 10, 11],
    },
    "Jupiter": {  # Verses 53-55
        "Sun":     [1, 2, 3, 4, 7, 8, 9, 10, 11],
        "Moon":    [2, 5, 7, 9, 11],
        "Mars":    [1, 2, 4, 7, 8, 10, 11],
        "Mercury": [1, 2, 4, 5, 6, 9, 10, 11],
        "Jupiter": [1, 2, 3, 4, 7, 8, 10, 11],
        "Venus":   [2, 5, 6, 9, 10, 11],
        "Saturn":  [3, 5, 6, 12],
        "Lagna":   [1, 2, 4, 5, 6, 7, 9, 10, 11],
    },
    "Venus": {  # Verses 56-58
        "Sun":     [8, 11, 12],
        "Moon":    [1, 2, 3, 4, 5, 8, 9, 11, 12],
        "Mars":    [3, 4, 6, 9, 11, 12],
        "Mercury": [3, 5, 6, 9, 11],
        "Jupiter": [5, 8, 9, 10, 11],
        "Venus":   [1, 2, 3, 4, 5, 8, 9, 10, 11],
        "Saturn":  [3, 4, 5, 8, 9, 10, 11],
        "Lagna":   [1, 2, 3, 4, 5, 8, 9, 11],
    },
    "Saturn": {  # Verses 59-60
        "Sun":     [1, 2, 4, 7, 8, 10, 11],
        "Moon":    [3, 6, 11],
        "Mars":    [3, 5, 6, 10, 11, 12],
        "Mercury": [6, 8, 9, 10, 11, 12],
        "Jupiter": [5, 6, 11, 12],
        "Venus":   [6, 11, 12],
        "Saturn":  [3, 5, 6, 11],
        "Lagna":   [1, 3, 4, 6, 10, 11],
    },
    "Lagna": {  # Verses 65-68
        "Sun":     [3, 4, 6, 10, 11, 12],
        "Moon":    [3, 6, 10, 11, 12],
        "Mars":    [1, 3, 6, 10, 11],
        "Mercury": [1, 2, 4, 6, 8, 10, 11],
        "Jupiter": [1, 2, 4, 5, 6, 7, 9, 10, 11],
        "Venus":   [1, 2, 3, 4, 5, 8, 9],
        "Saturn":  [1, 3, 4, 6, 10, 11],
        "Lagna":   [3, 6, 10, 11],
    },
}


def calc_ashtakavarga(positions, asc_sid):
    """
    Calculate Bhinnashtakavarga (BAV) and Sarvashtakavarga (SAV).

    Args:
        positions: dict mapping planet name -> sidereal longitude (float, 0-360)
        asc_sid: sidereal ascendant longitude (float, 0-360)

    Returns:
        dict with keys:
        - "bav": {planet: [12 ints]} — bindu count per sign for each planet
        - "bav_lagna": [12 ints] — Lagna BAV per sign
        - "sav": [12 ints] — SAV per sign (sum of 7 planet BAVs, excludes Lagna)
        - "sav_total": int — must always equal 337
        - "sign_names": [12 str] — sign names for reference
    """
    # Source signs (0-indexed: 0=Aries ... 11=Pisces)
    source_signs = {}
    for planet in AV_PLANETS:
        source_signs[planet] = int(positions[planet] % 360 / 30) % 12
    source_signs["Lagna"] = int(asc_sid % 360 / 30) % 12

    sources = AV_PLANETS + ["Lagna"]
    bav = {}
    bav_lagna = None

    for receiving in AV_PLANETS + ["Lagna"]:
        table = [0] * 12

        for source in sources:
            src_sign = source_signs[source]
            for offset in BINDU_TABLE[receiving][source]:
                # offset is 1-indexed: 1 = source's own sign
                actual_sign = (src_sign + offset - 1) % 12
                table[actual_sign] += 1

        if receiving == "Lagna":
            bav_lagna = table
        else:
            bav[receiving] = table

    # SAV = sum of 7 planet BAVs only (Lagna BAV excluded per tradition)
    sav = [0] * 12
    for planet in AV_PLANETS:
        for i in range(12):
            sav[i] += bav[planet][i]

    return {
        "bav": bav,
        "bav_lagna": bav_lagna,
        "sav": sav,
        "sav_total": sum(sav),
        "sign_names": list(SIGNS),
    }
