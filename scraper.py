import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import requests
from bs4 import BeautifulSoup


URL = "https://prosettings.net/lists/valorant/"
OUT_DIR = Path("data")
OUT_FILE = OUT_DIR / "valorant_insights.json"


FALLBACK_TEAM_RESULTS_SCORE = {
    "Edward Gaming": 98,
    "Team Heretics": 95,
    "Gen.G": 93,
    "G2 Esports": 92,
    "Sentinels": 90,
    "Fnatic": 89,
    "Leviatan": 87,
    "Paper Rex": 87,
    "DRX": 84,
    "NRG": 83,
    "LOUD": 82,
    "FUT Esports": 80,
    "Team Liquid": 79,
    "Natus Vincere": 79,
    "100 Thieves": 78,
}


TEAM_NAME_ALIASES = {
    "edward gaming": "Edward Gaming",
    "edwardgaming": "Edward Gaming",
    "edg": "Edward Gaming",
    "team heretics": "Team Heretics",
    "g2 esports": "G2 Esports",
    "fut esports": "FUT Esports",
    "nrg": "NRG",
    "drx": "DRX",
    "loud": "LOUD",
    "leviatan": "Leviatan",
}


def to_float(value):
    if value is None:
        return None
    clean = value.strip().replace(",", ".")
    if clean == "":
        return None
    try:
        return float(clean)
    except ValueError:
        return None


def parse_row_text(cell):
    if cell is None:
        return ""
    text = " ".join(cell.stripped_strings)
    return re.sub(r"\s+", " ", text).strip()


def percentile(sorted_values, p):
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    index = (len(sorted_values) - 1) * p
    low = math.floor(index)
    high = math.ceil(index)
    if low == high:
        return sorted_values[low]
    low_val = sorted_values[low]
    high_val = sorted_values[high]
    return low_val + (high_val - low_val) * (index - low)


def avg(values):
    return round(sum(values) / len(values), 4) if values else None


def fetch_html():
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        )
    }
    response = requests.get(URL, headers=headers, timeout=30)
    response.raise_for_status()
    return response.text


def normalize_team(team_name):
    raw = (team_name or "").replace("\u00a0", " ").strip()
    if not raw:
        return ""
    key = unicodedata.normalize("NFKD", raw)
    key = "".join(ch for ch in key if not unicodedata.combining(ch))
    key = re.sub(r"\s+", " ", key).strip().lower()
    canonical = TEAM_NAME_ALIASES.get(key)
    if canonical:
        return canonical
    return raw


def build_results_score_map(soup):
    top_teams = []
    for span in soup.find_all("span"):
        if parse_row_text(span).lower() == "top teams":
            menu = span.find_parent("div")
            if menu is not None:
                ol = menu.find_next("ol", {"class": re.compile(r"menu--teams")})
                if ol is not None:
                    for li in ol.find_all("li"):
                        team_name = normalize_team(parse_row_text(li))
                        if team_name:
                            top_teams.append(team_name)
            if top_teams:
                break

    scores = {}
    if top_teams:
        max_score = 100
        min_score = 75
        span_size = max(1, len(top_teams) - 1)
        for idx, team in enumerate(top_teams):
            score = round(max_score - (idx * (max_score - min_score) / span_size))
            scores[team] = score

    for team, score in FALLBACK_TEAM_RESULTS_SCORE.items():
        scores.setdefault(team, score)

    return scores


def parse_players(html):
    soup = BeautifulSoup(html, "html.parser")
    results_score_map = build_results_score_map(soup)
    table = soup.find("table", {"id": "pro-list-table"})
    if table is None:
        raise RuntimeError("No se encontró la tabla pro-list-table en la página")

    players = []
    for tr in table.find_all("tr")[1:]:
        tds = tr.find_all("td")
        if len(tds) < 16:
            continue

        team = normalize_team(parse_row_text(tds[1]))
        player = parse_row_text(tds[2])
        hz = to_float(parse_row_text(tds[4]))
        dpi = to_float(parse_row_text(tds[5]))
        sens = to_float(parse_row_text(tds[6]))
        edpi = to_float(parse_row_text(tds[7]))
        scoped_sens = to_float(parse_row_text(tds[8]))
        resolution = parse_row_text(tds[10])

        if not player or (sens is None and edpi is None):
            continue

        if edpi is None and dpi is not None and sens is not None:
            edpi = round(dpi * sens, 2)
        if sens is None and dpi not in (None, 0) and edpi is not None:
            sens = round(edpi / dpi, 4)

        players.append(
            {
                "team": team,
                "player": player,
                "hz": hz,
                "dpi": dpi,
                "sens": sens,
                "edpi": edpi,
                "scopedSens": scoped_sens,
                "resolution": resolution,
                "resultsScore": results_score_map.get(team),
            }
        )

    return players, results_score_map


def build_metrics(players, results_score_map):
    edpi_values = sorted([p["edpi"] for p in players if p["edpi"] is not None])
    sens_values = sorted([p["sens"] for p in players if p["sens"] is not None])
    dpi_values = sorted([int(round(p["dpi"])) for p in players if p["dpi"] is not None])

    if not edpi_values:
        raise RuntimeError("No se pudieron obtener eDPI válidos")

    p10_edpi = percentile(edpi_values, 0.10)
    p25_edpi = percentile(edpi_values, 0.25)
    p50_edpi = percentile(edpi_values, 0.50)
    p75_edpi = percentile(edpi_values, 0.75)
    p90_edpi = percentile(edpi_values, 0.90)

    mean_edpi = sum(edpi_values) / len(edpi_values)
    variance_edpi = sum((x - mean_edpi) ** 2 for x in edpi_values) / len(edpi_values)
    std_edpi = math.sqrt(variance_edpi)
    mad = percentile(sorted([abs(x - p50_edpi) for x in edpi_values]), 0.50)

    rounded_edpi = [int(round(v / 5) * 5) for v in edpi_values]
    top_edpi = [{"edpi": k, "count": v} for k, v in Counter(rounded_edpi).most_common(14)]

    def edpi_band(v):
        if v is None:
            return None
        if v < 160:
            return "muy baja (<160)"
        if v < 200:
            return "baja (160-199)"
        if v < 240:
            return "media-baja (200-239)"
        if v < 280:
            return "media (240-279)"
        if v < 320:
            return "media-alta (280-319)"
        return "alta (>=320)"

    edpi_distribution = {
        "muy baja (<160)": len([x for x in edpi_values if x < 160]),
        "baja (160-199)": len([x for x in edpi_values if 160 <= x < 200]),
        "media-baja (200-239)": len([x for x in edpi_values if 200 <= x < 240]),
        "media (240-279)": len([x for x in edpi_values if 240 <= x < 280]),
        "media-alta (280-319)": len([x for x in edpi_values if 280 <= x < 320]),
        "alta (>=320)": len([x for x in edpi_values if x >= 320]),
    }

    band_stats = defaultdict(list)
    for p in players:
        band = edpi_band(p["edpi"])
        if band:
            band_stats[band].append(p)

    edpi_band_summary = []
    for band, grouped in band_stats.items():
        edpi_band_summary.append(
            {
                "band": band,
                "players": len(grouped),
                "avgResultsScore": avg([g["resultsScore"] for g in grouped if g["resultsScore"] is not None]),
            }
        )
    edpi_band_summary.sort(key=lambda x: x["players"], reverse=True)

    team_stats = defaultdict(lambda: {"count": 0, "edpiTotal": 0.0, "edpiCount": 0})
    for p in players:
        team = p["team"] or "Sin equipo"
        t = team_stats[team]
        t["count"] += 1
        if p["edpi"] is not None:
            t["edpiTotal"] += p["edpi"]
            t["edpiCount"] += 1

    teams = []
    for team, values in team_stats.items():
        teams.append(
            {
                "team": team,
                "players": values["count"],
                "avgEdpi": round(values["edpiTotal"] / values["edpiCount"], 2) if values["edpiCount"] else None,
                "resultsScore": results_score_map.get(team),
            }
        )
    teams_sorted = sorted(teams, key=lambda x: (x["players"], x["avgEdpi"] or 0), reverse=True)

    top_results_players = [p for p in players if p["resultsScore"] is not None and p["resultsScore"] >= 90]
    elite_players = [
        p
        for p in top_results_players
        if p["edpi"] is not None and p25_edpi is not None and p75_edpi is not None and p25_edpi <= p["edpi"] <= p75_edpi
    ]

    max_results = max([p["resultsScore"] for p in players if p["resultsScore"] is not None], default=100)
    pros_rank = []
    for p in players:
        if p["edpi"] is None:
            continue
        results_norm = (p["resultsScore"] or 70) / max_results
        edpi_meta_alignment = 1 - min(abs(p["edpi"] - p50_edpi) / max(1, (p75_edpi - p25_edpi)), 1)
        pro_index = 0.75 * results_norm + 0.25 * edpi_meta_alignment
        pros_rank.append(
            {
                "player": p["player"],
                "team": p["team"],
                "edpi": p["edpi"],
                "resultsScore": p["resultsScore"],
                "proIndex": round(pro_index * 100, 2),
            }
        )
    pros_rank.sort(key=lambda x: x["proIndex"], reverse=True)

    dpi_counter = Counter(dpi_values)
    top_dpi = [{"dpi": k, "count": v} for k, v in dpi_counter.most_common(10)]

    dpi_groups = defaultdict(list)
    for p in players:
        if p["dpi"] is not None:
            dpi_groups[int(round(p["dpi"]))].append(p)

    pros_by_dpi = []
    for dpi_key, grouped in dpi_groups.items():
        pros_by_dpi.append(
            {
                "dpi": dpi_key,
                "players": len(grouped),
                "avgEdpi": avg([g["edpi"] for g in grouped if g["edpi"] is not None]),
                "avgResultsScore": avg([g["resultsScore"] for g in grouped if g["resultsScore"] is not None]),
                "samplePlayers": [g["player"] for g in sorted(grouped, key=lambda x: (x["resultsScore"] or 0, x["edpi"] or 0), reverse=True)[:8]],
            }
        )
    pros_by_dpi.sort(key=lambda x: x["players"], reverse=True)

    def build_sens_options(target_edpi):
        if target_edpi is None:
            return []
        return [
            {"dpi": 400, "sens": round(target_edpi / 400, 3)},
            {"dpi": 800, "sens": round(target_edpi / 800, 3)},
            {"dpi": 1600, "sens": round(target_edpi / 1600, 3)},
        ]

    def find_player(name):
        name_lower = name.lower()
        for p in players:
            if p["player"].lower() == name_lower:
                return {
                    "player": p["player"],
                    "team": p["team"],
                    "dpi": p["dpi"],
                    "sens": p["sens"],
                    "edpi": p["edpi"],
                }
        return None

    return {
        "totalPlayers": len(players),
        "edpiSummary": {
            "mean": round(mean_edpi, 2),
            "median": round(p50_edpi, 2) if p50_edpi is not None else None,
            "min": round(edpi_values[0], 2),
            "max": round(edpi_values[-1], 2),
            "p10": round(p10_edpi, 2) if p10_edpi is not None else None,
            "p25": round(p25_edpi, 2) if p25_edpi is not None else None,
            "p75": round(p75_edpi, 2) if p75_edpi is not None else None,
            "p90": round(p90_edpi, 2) if p90_edpi is not None else None,
            "iqr": round((p75_edpi - p25_edpi), 2) if p75_edpi is not None and p25_edpi is not None else None,
            "stdDev": round(std_edpi, 2),
            "cvPercent": round((std_edpi / mean_edpi) * 100, 2) if mean_edpi else None,
            "mad": round(mad, 2) if mad is not None else None,
        },
        "avgEdpi": avg(edpi_values),
        "dpiSummary": {
            "uniqueDpiCount": len(dpi_counter),
            "topDpi": top_dpi,
            "prosByDpi": pros_by_dpi,
        },
        "topEdpi": top_edpi,
        "edpiDistribution": edpi_distribution,
        "edpiBandSummary": edpi_band_summary,
        "topTeamsByPlayerCount": teams_sorted[:12],
        "topProsByIndex": pros_rank[:20],
        "topResultsSegment": {
            "count": len(top_results_players),
            "avgEdpi": avg([p["edpi"] for p in top_results_players if p["edpi"] is not None]),
            "edpiP25": round(percentile(sorted([p["edpi"] for p in top_results_players if p["edpi"] is not None]), 0.25), 2)
            if top_results_players
            else None,
            "edpiP75": round(percentile(sorted([p["edpi"] for p in top_results_players if p["edpi"] is not None]), 0.75), 2)
            if top_results_players
            else None,
            "samplePlayers": [p["player"] for p in top_results_players[:12]],
            "teamsConsideredTop": sorted([t for t, score in results_score_map.items() if score >= 90]),
            "note": "resultsScore se aproxima con ranking de Top Teams de la misma página (con fallback manual)",
        },
        "eliteSegment": {
            "count": len(elite_players),
            "avgEdpi": avg([p["edpi"] for p in elite_players if p["edpi"] is not None]),
            "samplePlayers": [p["player"] for p in elite_players[:12]],
            "criteria": "Team top + eDPI en rango intercuartil global",
        },
        "recommendation": {
            "focus": "edpi",
            "safeRange": {
                "min": round(p25_edpi, 1) if p25_edpi is not None else None,
                "max": round(p75_edpi, 1) if p75_edpi is not None else None,
            },
            "proRange": {
                "min": round(p10_edpi, 1) if p10_edpi is not None else None,
                "max": round(p90_edpi, 1) if p90_edpi is not None else None,
            },
            "center": round(p50_edpi, 1) if p50_edpi is not None else None,
            "startPoints": [
                {
                    "profile": "Control y precisión",
                    "edpi": round(p25_edpi, 1) if p25_edpi is not None else None,
                    "sensOptions": build_sens_options(p25_edpi),
                },
                {
                    "profile": "Balanceado",
                    "edpi": round(p50_edpi, 1) if p50_edpi is not None else None,
                    "sensOptions": build_sens_options(p50_edpi),
                },
                {
                    "profile": "Agresivo/flick",
                    "edpi": round(p75_edpi, 1) if p75_edpi is not None else None,
                    "sensOptions": build_sens_options(p75_edpi),
                },
            ],
            "microAdjustments": {
                "slowDownPercent": -7,
                "speedUpPercent": 7,
                "note": "ajusta en bloques de ±5% a ±7% de eDPI y prueba 3-5 días antes de volver a tocar",
            },
        },
        "sanityChecks": {
            "wo0t": find_player("Wo0t"),
        },
    }


def main():
    html = fetch_html()
    players, results_score_map = parse_players(html)
    metrics = build_metrics(players, results_score_map)

    payload = {
        "source": URL,
        "generatedAt": __import__("datetime").datetime.now().isoformat(),
        "players": players,
        "metrics": metrics,
        "notes": {
            "resultsScore": "score por ranking Top Teams en la página + fallback manual",
        },
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: {len(players)} jugadores guardados en {OUT_FILE}")


if __name__ == "__main__":
    main()
