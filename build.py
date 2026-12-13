"""Public Stremio premiere catalogs. No account credentials or write access."""
import datetime as dt
import json
import re
import time
import unicodedata
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SOURCE = "https://raw.githubusercontent.com/FlyingLinguineCoder/kodi-streaming-charts/main/charts/"
TODAY = dt.datetime.now(ZoneInfo("America/New_York")).date()
OUT = Path("public")
SERVICES = {
    "netflix": "Netflix", "max": "HBO Max", "disney-plus": "Disney+",
    "apple-tv": "Apple TV+", "amazon-prime-video": "Amazon Prime Video",
    "hulu": "Hulu", "peacock": "Peacock", "paramount-plus": "Paramount+",
}


def fetch(url):
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "USPremieres/1.0 (github.com/FlyingLinguineCoder/stremio-streaming-charts)"})
            with urlopen(req, timeout=15) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 404:
                return {}
            if exc.code not in (429, 500, 502, 503, 504):
                break
        except (ValueError, URLError, TimeoutError):
            pass
        time.sleep(2 ** attempt)
    return None


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum())


def film(row):
    # Search supplies identity and a fallback image only. Never use a cinema date.
    title = row["title"]
    year = int(row["premiere_date"][:4])
    matches = {}
    result = fetch("https://v3-cinemeta.strem.io/catalog/movie/top/search=" + quote(title, safe="") + ".json")
    for item in (result or {}).get("metas", []):
        if normalize(item.get("name", "")) != normalize(title):
            continue
        y = str(item.get("releaseInfo") or item.get("year") or item.get("released") or "")[:4]
        if y.isdigit() and year - 2 <= int(y) <= year:
            matches[item["id"]] = item.get("poster")
    if not matches:
        # A unique exact film title and recent year are required.
        q = quote(title, safe="")
        data = fetch("https://v3.sg.media-imdb.com/suggestion/x/" + q + ".json")
        for item in (data or {}).get("d", []):
            if item.get("qid") not in ("movie", "tvMovie", "tvSpecial", "short"):
                continue
            if normalize(item.get("l", "")) != normalize(title):
                continue
            if year - 2 <= (item.get("y") or 0) <= year:
                matches[item["id"]] = (item.get("i") or {}).get("imageUrl")
    if len(matches) == 1:
        return next(iter(matches.items()))


def tv(row):
    # Only US local subscription channels qualify. Global schedule alone is insufficient.
    match = re.match(r"https://www\.tvmaze\.com/episodes/(\d+)/", row.get("source", ""))
    if not match:
        return
    ep = fetch("https://api.tvmaze.com/episodes/" + match[1] + "?embed=show") or {}
    show = ep.get("_embedded", {}).get("show") or {}
    chan = show.get("webChannel") or {}
    if (chan.get("country") or {}).get("code") != "US":
        return
    if ep.get("airdate") != row["premiere_date"] or ep.get("number") != 1 or ep.get("season") != row.get("season"):
        return
    if (show.get("externals") or {}).get("imdb") != row.get("imdb_id"):
        return
    aliases = {"max": "hbomax", "peacocktv": "peacock", "appletvplus": "appletv",
               "primevideo": "amazonprimevideo", "paramountplus": "paramount", "disneyplus": "disney"}
    slug = normalize(chan.get("name", ""))
    if aliases.get(slug, slug) not in [normalize(SERVICES[s]) for s in row["services"] if s in SERVICES]:
        return
    return row["imdb_id"], (show.get("image") or {}).get("medium")


def catalog(kind, rows):
    cards = {}
    for row in sorted(rows, key=lambda r: r["premiere_date"]):
        date = row["premiere_date"]
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", date) or dt.date.fromisoformat(date) < TODAY:
            continue
        providers = [SERVICES[s] for s in row.get("services", []) if s in SERVICES]
        if not providers:
            continue
        time.sleep(0.6)
        hit = film(row) if kind == "movie" else tv(row)
        if not hit:
            continue
        imdb, poster = hit
        if not re.fullmatch(r"tt\d{7,12}", imdb or "") or not (poster or "").startswith("https://"):
            continue
        label = "US subscription premiere" if kind == "movie" else f"US season {row['season']} premiere (TVmaze schedule)"
        description = f"{label} on {', '.join(providers)}, {date}."
        cards.setdefault(imdb, dict(id=imdb, type=kind, name=row["title"], poster=poster, description=description))
    return list(cards.values())


def write(path, data):
    dest = OUT / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def build():
    catalogs = []
    for typ, suffix, label in (("movie", "movies", "Movie"), ("series", "shows", "TV")):
        rows = fetch(SOURCE + "upcoming_" + suffix + ".json")
        if not isinstance(rows, list):
            raise RuntimeError("Public feed unavailable")
        cards = catalog(typ, rows)
        print(typ, len(cards), "matched out of", len(rows), flush=True)
        if not cards:
            raise RuntimeError("No eligible titles, retaining previous deployment")
        cid = "flc.premieres." + typ
        catalogs.append(dict(id=cid, name=f"Upcoming {label} Premieres", type=typ))
        write(f"catalog/{typ}/{cid}.json", {"metas": cards})
    write("manifest.json", dict(id="org.flyinglinguine.uscharts", version="1.1.0",
          name="US Streaming Premieres", resources=["catalog"], types=["movie", "series"],
          catalogs=catalogs, description="US subscription premieres. TV schedule via TVmaze (CC BY-SA)."))
    (OUT / "index.html").write_text('<title>US Streaming Premieres</title><h1>US Streaming Premieres</h1>'
        '<a href="manifest.json">Stremio manifest</a><p>TV schedule adapted from '
        '<a href="https://www.tvmaze.com/">TVmaze</a> under '
        '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA</a>. '
        'Movie IDs and artwork via Cinemeta and IMDb. Dates may change.</p>')


if __name__ == "__main__":
    build()
