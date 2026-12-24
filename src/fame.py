"""How famous was a player before he moved? Monthly Wikipedia page views, from July 2015.

Covers everyone who joined a Premier League club for a fee since 2016, or played in the league
in 2015/16 and 2016/17 (needed to link fame to club income). Players are matched to their
articles through the Transfermarkt number stored on Wikidata, so no name matching is involved.
Writes data/raw/pageviews.csv.gz. Wikipedia allows anonymous scripts 10 requests a minute, so the
most expensive signings come first, on the English Wikipedia. Finished downloads are cached: it can
be stopped at any time, and `python src/fame.py collect` writes the file from what is there.
"""
from pathlib import Path
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "raw" / "cache" / "pageviews"
LANGS = ["en", "es", "fr", "de", "it", "pt", "ar"]
UA = {"User-Agent": "football-research-script/1.0"}
PAUSE = 6.5   # seconds between requests, to stay under the limit


def get(url, data=None, headers=(), tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**UA, **dict(headers)}), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None      # no views recorded in the period
            if k == tries - 1:
                raise
            time.sleep(float(e.headers.get("Retry-After") or 2 ** k))
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(2 ** k)


def players():
    """The 200 most expensive signings, then the regulars of 2016/17 (the season with club accounts), then the other signings."""
    c = duckdb.connect(str(ROOT / "data" / "transfers.duckdb"), read_only=True)
    buys = [r[0] for r in c.execute("SELECT player_id FROM paid_transfers WHERE to_league = 'GB1' AND season >= 2016 GROUP BY 1 ORDER BY max(fee_eur) DESC, 1").fetchall()]
    regulars = [r[0] for r in c.execute("SELECT player_id FROM player_seasons WHERE league_id = 'GB1' AND season = 2016 AND minutes >= 900 ORDER BY minutes DESC, 1").fetchall()]
    return list(dict.fromkeys(buys[:200] + regulars + buys))


def articles(ids):
    f = CACHE / "articles.json"
    known = json.loads(f.read_text()) if f.exists() else {}
    todo = [i for i in ids if str(i) not in known]
    wikis = " ".join(f"<https://{x}.wikipedia.org/>" for x in LANGS)
    for k in range(0, len(todo), 150):
        part = todo[k:k + 150]
        q = f"""SELECT ?t ?w ?a WHERE {{ VALUES ?t {{ {' '.join(f'"{i}"' for i in part)} }} ?p wdt:P2446 ?t .
                VALUES ?w {{ {wikis} }} ?a schema:about ?p ; schema:isPartOf ?w . }}"""
        rows = get("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": q}).encode(), {"Accept": "application/sparql-results+json"})["results"]["bindings"]
        for i in part:
            known[str(i)] = {}
        for r in rows:
            known[r["t"]["value"]][r["w"]["value"][8:10]] = r["a"]["value"].split("/wiki/")[1]
        f.write_text(json.dumps(known))
    return known


def fetch(pid, lang, title):
    f = CACHE / f"{pid}_{lang}.json"
    if f.exists():
        return
    d = get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/all-access/user/{urllib.parse.quote(urllib.parse.unquote(title), safe='')}/monthly/2015070100/2026070100")
    f.write_text(json.dumps([[x["timestamp"][:6], x["views"]] for x in (d or {}).get("items", [])]))
    time.sleep(PAUSE)


def collect():
    rows = [(int(f.stem.split("_")[0]), f.stem.split("_")[1], m, v) for f in sorted(CACHE.glob("*_*.json")) for m, v in json.loads(f.read_text())]
    pd.DataFrame(rows, columns=["player_id", "lang", "month", "views"]).to_csv(ROOT / "data" / "raw" / "pageviews.csv.gz", index=False)
    print(f"{len(rows):,} rows", flush=True)


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    ids = players()
    links = articles(ids)
    print(f"{len(ids)} players, {sum(bool(links[str(i)]) for i in ids)} with an article", flush=True)
    for i in ids:
        if "en" in links[str(i)]:
            fetch(i, "en", links[str(i)]["en"])
    collect()


if __name__ == "__main__":
    collect() if "collect" in sys.argv[1:] else main()
