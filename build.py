"""Build static Stremio catalogs. The upstream repository is read-only."""
import datetime as dt
import json
import os
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

SOURCE = "https://raw.githubusercontent.com/FlyingLinguineCoder/kodi-streaming-charts/main/charts/"
TODAY = dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
OUT = Path("public")
SERVICES = {
    "netflix": ("Netflix", {8, 1796}), "max": ("HBO Max", {1899, 384}),
    "disney-plus": ("Disney+", {337}), "apple-tv": ("Apple TV+", {350}),
    "amazon-prime-video": ("Amazon Prime Video", {9, 119, 2100}),
    "hulu": ("Hulu", {15}), "peacock": ("Peacock", {386, 387}),
    "paramount-plus": ("Paramount+", {531, 582, 1853}),
}


def fetch(url, headers=None):
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers=headers or {}), timeout=18) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404:
                return {}
            if error.code in (401, 403):
                raise RuntimeError("Check TMDB_API_KEY or provider permissions") from None
            if error.code != 429 and error.code < 500:
                raise RuntimeError(f"HTTP {error.code}") from None
        except (URLError, TimeoutError, ValueError):
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError("Source unavailable, keeping previous deployment")


def tmdb(path, **params):
    key = os.environ["TMDB_API_KEY"].strip()
    headers = {}
    if re.fullmatch("[0-9a-fA-F]{32}", key):
        params["api_key"] = key
    else:
        headers["Authorization"] = "Bearer " + key
    time.sleep(0.085)
    return fetch("https://api.themoviedb.org/3/" + path + "?" +
                 urlencode(dict(params, language="en-US")), headers)


def valid_date(value):
    try:
        return dt.date.fromisoformat(value).isoformat() == value
    except (ValueError, TypeError):
        return False


def eligible(item, kind):
    if kind == "tv":
        return 16 not in item.get("genre_ids", []) and not item.get("adult")
    date = item.get("release_date")
    return valid_date(date) and date <= TODAY and not item.get("adult")


def card(detail, kind):
    imdb = detail.get("imdb_id") or (detail.get("external_ids") or {}).get("imdb_id")
    poster = detail.get("poster_path")
    if not re.fullmatch(r"tt\d{7,12}", imdb or "") or not poster or detail.get("adult"):
        return None
    title = detail.get("title") or detail.get("name")
    if not title or not re.fullmatch(r"/[\w.-]+", poster):
        return None
    return dict(id=imdb, type="movie" if kind == "movie" else "series",
                name=title, poster="https://image.tmdb.org/t/p/w500" + poster,
                description=detail.get("overview") or "")


def trending(kind):
    items = []
    for page in range(1, 5):
        rows = tmdb(f"trending/{kind}/week", page=page)["results"]
        for row in rows:
            if not eligible(row, kind):
                continue
            info = tmdb(f"{kind}/{int(row['id'])}", append_to_response="external_ids,release_dates")
            if kind == "movie":
                if info.get("status") != "Released":
                    continue
                us = [d for country in info.get("release_dates", {}).get("results", [])
                      if country["iso_3166_1"] == "US" for d in country["release_dates"]]
                if us and not any(d["type"] in (2, 3, 4, 5, 6) and
                                  valid_date(d["release_date"][:10]) and
                                  d["release_date"][:10] <= TODAY for d in us):
                    continue
            elif any(g["id"] == 16 for g in info.get("genres", [])):
                continue
            item = card(info, kind)
            if item and item["id"] not in {m["id"] for m in items}:
                items.append(item)
            if len(items) == 40:
                return items
    return items


def premieres(kind):
    suffix = "movies" if kind == "movie" else "shows"
    rows = fetch(SOURCE + "upcoming_" + suffix + ".json")
    result = {}
    for row in sorted(rows, key=lambda r: r["premiere_date"]):
        date = row["premiere_date"]
        if not valid_date(date) or date < TODAY:
            continue
        providers = [s for s in row["services"] if s in SERVICES]
        if not providers:
            continue
        detail = tmdb(f"{kind}/{int(row['id'])}", append_to_response="external_ids,watch/providers")
        item = card(detail, kind)
        if not item or item["id"] in result:
            continue
        label = "US subscription premiere"
        if kind == "tv":
            if item["id"] != row.get("imdb_id"):
                continue
            us = detail.get("watch/providers", {}).get("results", {}).get("US", {})
            available = {p["provider_id"] for p in us.get("flatrate", [])}
            providers = [s for s in providers if available & SERVICES[s][1]]
            season = row.get("season") or 1
            if not providers or not any(s["season_number"] == season and s.get("air_date") == date
                                        for s in detail.get("seasons", [])):
                continue
            label = f"Season {season} scheduled (US service carries series, date unconfirmed)"
        service = ", ".join(SERVICES[s][0] for s in providers)
        item["description"] = f"{label} on {service}, {date}.\n\n" + item["description"]
        result[item["id"]] = item
    return list(result.values())


def write(path, data):
    dest = OUT / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def build():
    if not os.getenv("TMDB_API_KEY", "").strip():
        raise SystemExit("Missing TMDB_API_KEY in this repository's Actions secrets")
    catalogs = []
    for group, fn in (("weekly", trending), ("premieres", premieres)):
        for kind, typ in (("movie", "movie"), ("tv", "series")):
            name = (("Trending Movies" if typ == "movie" else "Trending TV Shows")
                    if group == "weekly" else
                    ("Upcoming Movie Premieres" if typ == "movie" else "Upcoming TV Premieres"))
            cid = "flc." + group + "." + typ
            data = fn(kind)
            print(name, len(data), flush=True)
            if not data or any(m["type"] != typ for m in data):
                raise RuntimeError("Empty or invalid catalog. Retaining previous deployment.")
            catalogs.append(dict(id=cid, name=name, type=typ))
            write(f"catalog/{typ}/{cid}.json", {"metas": data})
    write("manifest.json", dict(id="org.flyinglinguine.uscharts", version="1.0.0",
          name="US Streaming Charts", resources=["catalog"], types=["movie", "series"],
          catalogs=catalogs, description="TMDb weekly rankings and US subscription schedules. TV dates are provisional."))
    (OUT / "index.html").write_text('<title>US Streaming Charts</title><h1>US Streaming Charts</h1>'
        '<p><a href="manifest.json">Stremio manifest</a></p><p>TV premiere dates are provisional. '
        'US provider information via JustWatch. This product uses the TMDB API but is not endorsed or certified by TMDB.</p>')


if __name__ == "__main__":
    build()

