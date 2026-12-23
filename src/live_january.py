"""The running January 2027 scoreboard. Forecasts were fixed on 23 December 2026 and are never touched here.

    python src/live_january.py find                 # moves on Wikipedia by players we have a forecast for
    python src/live_january.py add --player 536835 --buyer Sunderland --league GB1 --fee 25 --currency GBP --date 2027-01-08 --source https://...
    python src/live_january.py build                # score what is in the log, write results/january_live.json
    python src/live_january.py rehearse             # the same scoreboard for January 2026 (needs the database)

`find` only suggests. A deal counts once someone has read a source and added it. Fees here come from
the press, so this score is provisional: the final one uses Transfermarkt on 15 February (predictions/README.md).
"""
from datetime import date
from pathlib import Path
import argparse
import io
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

from score_january import PRICE, score

ROOT = Path(__file__).resolve().parent.parent
P, LOG = ROOT / "predictions", ROOT / "predictions" / "live" / "deals.csv"
COLUMNS = ["player_id", "name", "date", "buyer", "buyer_league", "fee", "currency", "fee_m", "note", "source_url", "logged_on"]
OPENS, CLOSES = date(2027, 1, 1), date(2027, 2, 3)      # the eight leagues close on 1, 2 or 3 February
PAGES = {"English": "GB1", "Spanish": "ES1", "Italian": "IT1", "German": "L1", "French": "FR1", "Dutch": "NL1", "Portuguese": "PO1", "Belgian": "BE1"}


def get_json(url):
    for wait in (3, 8, 20, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "transfer-study/1.0"}), timeout=20) as r:
                return json.load(r)
        except OSError as e:
            error = e
            time.sleep(wait)
    raise error


# ---------- spotting moves ----------

def wiki_pages(window="winter 2026–27"):
    titles = {f"List of {n} football transfers {window}": k for n, k in PAGES.items()}
    q = dict(action="query", format="json", formatversion=2, prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles))
    pages = get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(q))["query"]["pages"]
    return {titles[p["title"]]: p["revisions"][0]["slots"]["main"]["content"] for p in pages if "revisions" in p}


def plain(s):
    """Wikitext to words."""
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"\{\{sortname\|([^|}]*)\|([^|}]*)[^}]*\}\}", r"\1 \2", s, flags=re.I)
    s = re.sub(r"\{\{(?:flag\w*|ntsh)[^{}]*\}\}", "", s, flags=re.I)
    s = re.sub(r"\{\{sort\|[^|{}]*\|((?:[^{}])*)\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}|&nbsp;", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def parse(text, league):
    """Permanent arrivals on one page. England and Italy use tables with fees; the others list players under each club, without fees."""
    if "wikitable" in text and not re.search(r"\{\{fs player", text, re.I):
        out = []
        for row in re.split(r"\n\|-", re.split(r"\n==\s*Loans", text)[0]):
            cells = [plain(re.sub(r'^\s*(?:(?:row|col)span="?\d+"?|align="?\w+"?)\s*\|', "", c)) for c in re.split(r"\n\|(?![-}])", row)[1:]]
            if len(cells) == 5:
                cells = cells[1:]       # the first cell is the date, shared by several rows on the Italian page
            if len(cells) == 4 and not re.search(r"loan", cells[3], re.I):
                out.append({"name": cells[0], "from": cells[1], "buyer": cells[2], "fee": cells[3], "league": None})
        return out
    out, tier, club, side = [], 0, None, None
    for line in text.split("\n"):
        if head := re.match(r"(={2,4})\s*(.*?)\s*\1", line):
            if len(head[1]) == 2 and "sorted" not in head[2].lower():
                tier += 1
            club = plain(head[2])
        elif re.match(r"'''\s*(In|Out)", line, re.I):
            side = re.match(r"'''\s*(In|Out)", line, re.I)[1].lower()
        elif side == "in" and tier <= 1 and (hit := re.search(r"\{\{fs player.*?\|\s*name\s*=\s*(\[\[.*?\]\]|[^|}]*).*?\|\s*other\s*=\s*(.*?)\}\}(?:<ref|\s*$)", line, re.I)):
            other = plain(hit[2])
            if other.lower().startswith("from") and "loan" not in other.lower().split(",")[0]:
                out.append({"name": plain(hit[1]), "from": other[4:].strip(), "buyer": club, "fee": None, "league": league})
    return out


def key(name):
    s = "".join(c for c in unicodedata.normalize("NFKD", str(name).translate(str.maketrans("øØłŁđĐıß", "oOlLdDis"))) if not unicodedata.combining(c))
    return frozenset(re.findall(r"[a-z]+", s.lower()))


def match(moves, players):
    """Attach forecast ids by name. Shorter or longer versions of a name count when only one player fits."""
    keys = [(key(n), i) for i, n in zip(players.player_id, players.name)]
    out = []
    for m in moves:
        k = key(m["name"])
        ids = [i for q, i in keys if q == k] or [i for q, i in keys if len(q & k) >= 2 and (q <= k or k <= q)]
        if ids:
            out.append({**m, "ids": ids})
    return out


def find():
    pages, f, log = wiki_pages(), pd.read_csv(P / "january_2027.csv"), read_log()
    names, clubs = f.set_index("player_id").name, f.set_index("player_id").club_2025_26
    missing = [n for n, k in PAGES.items() if k not in pages]
    new = [m for k, t in pages.items() for m in match(parse(t, k), f) if not set(m["ids"]) & set(log.player_id)]
    for m in new:
        who = " or ".join(f"{i} {names[i]} ({clubs[i]})" for i in m["ids"])
        print(f"{who}: {m['from']} to {m['buyer']} [{m['league'] or 'check league'}] fee: {m['fee'] or 'not on Wikipedia'}")
    print(f"{len(new)} new. No Wikipedia page yet for: {', '.join(missing) or 'none'}. Check those leagues in the news.")


# ---------- the log ----------

def read_log(path=None):
    path = path or LOG
    return pd.read_csv(path) if path.exists() else pd.DataFrame(columns=COLUMNS)


def euro_rate(currency, on):
    """European Central Bank reference rate for that day (the last one before it, on weekends)."""
    if currency == "EUR":
        return 1.0
    return float(get_json(f"https://api.frankfurter.dev/v1/{on}?base={currency}&symbols=EUR")["rates"]["EUR"])


def add(a, path=None, rate=euro_rate, today=None):
    """Log one permanent deal. Without --fee it waits, unscored, until a fee is known; adding it again fills the fee in."""
    path, today, f, log = path or LOG, today or date.today(), pd.read_csv(P / "january_2027.csv").set_index("player_id"), read_log(path)
    assert a.player in f.index, f"No forecast for player {a.player}: this deal can't be scored"
    assert a.league in PRICE, f"{a.league} is not one of the eight leagues, so it doesn't count"
    assert a.source.startswith("https://"), "Every deal needs a source link"
    on = date.fromisoformat(a.date)
    assert OPENS <= on <= CLOSES and on <= today, "The date must be inside the window and not in the future"
    fee_m = None
    if a.fee is not None:
        assert 0.01 <= a.fee <= 300, "Fee in millions"
        fee_m = round(a.fee * rate(a.currency, a.date), 3)
    row = {"player_id": a.player, "name": f.name[a.player], "date": a.date, "buyer": a.buyer, "buyer_league": a.league, "fee": a.fee, "currency": a.currency if a.fee is not None else None,
           "fee_m": fee_m, "note": a.note, "source_url": a.source, "logged_on": today.isoformat()}
    log = pd.concat([log[log.player_id != a.player].astype(object), pd.DataFrame([row], dtype=object)]).sort_values(["date", "player_id"])
    path.parent.mkdir(exist_ok=True)
    log[COLUMNS].to_csv(path, index=False)
    return row


# ---------- the score ----------

def scoreboard(deals, lo, hi):
    """deals: name, club, buyer, league, date, fee, forecast, june, source."""
    d = pd.DataFrame(deals)
    err, base = (d.forecast / d.fee - 1).abs(), (d.june / d.fee - 1).abs()
    rows = [{**r, "model_error_pct": round(100 * e, 1), "june_error_pct": round(100 * b, 1), "closer": "model" if e < b else "june" if b < e else "tie", "in_range": bool(r["forecast"] * lo <= r["fee"] <= r["forecast"] * hi)}
            for r, e, b in zip(deals, err, base)]
    return {"deals": len(d), "model_error_pct": round(100 * float(err.median()), 1), "june_error_pct": round(100 * float(base.median()), 1),
            "model_wins": sum(r["closer"] == "model" for r in rows), "june_wins": sum(r["closer"] == "june" for r in rows), "in_range": sum(r["in_range"] for r in rows), "rows": rows}


def multipliers():
    return json.loads((P / "january_2027_meta.json").read_text())["replay_of_past_januaries"]["range_80_multipliers"]


def build(path=None, today=None):
    log, today = read_log(path), today or date.today()
    known, waiting = log[log.fee_m.notna()], log[log.fee_m.isna()]
    f = pd.read_csv(P / "january_2027.csv").set_index("player_id")
    board = {"deals": 0, "rows": []}
    if len(known):
        table, official = score(io.StringIO(known.to_csv(index=False)))      # the locked scoring code, which also checks the fingerprint
        board = scoreboard([{"name": r.name_y, "club": r.club_2025_26, "buyer": r.buyer, "league": r.buyer_league, "date": r.date, "fee": r.fee_m, "forecast": r.forecast_m, "june": r.june_2026_value_m,
                             "source": r.source_url, "note": None if pd.isna(r.note) else r.note} for r in table.itertuples()], *multipliers())
        assert board["model_error_pct"] == official["model_typical_error_pct"] and board["june_error_pct"] == official["june_value_typical_error_pct"]
    board["waiting"] = [{"name": r.name, "club": f.club_2025_26[r.player_id], "buyer": r.buyer, "date": r.date, "forecast": float(f.loc[r.player_id, PRICE[r.buyer_league]]), "source": r.source_url} for r in waiting.itertuples(index=False)]
    board |= {"opens": OPENS.isoformat(), "closes": CLOSES.isoformat(), "updated": today.isoformat()}
    return board


def rehearse():
    """January 2026 exactly as it would have looked: trained on earlier seasons, using data from the June before."""
    from models import con, prep
    from predict_january import CAT, NUM, predict
    c = con()
    d = c.execute("""SELECT s.*, p.name, k.name AS buyer, f.name AS club FROM stale_transfer_features s JOIN transfers t USING (transfer_id) JOIN players p USING (player_id)
                     JOIN clubs k ON k.club_id = t.to_club_id JOIN clubs f ON f.club_id = t.from_club_id ORDER BY transfer_id""").df()
    c.close()
    d["ln_fee"], d["ln_june"], d["winter"] = np.log(d.fee_eur), np.log(d.june_value_eur), d.is_winter.astype(float)
    d["pl_buyer"], d["big5_buyer"] = (d.to_league == "GB1").astype(float), d.to_league.isin(["GB1", "ES1", "IT1", "L1", "FR1"]).astype(float)
    d = prep(d, NUM, CAT)
    t = d[(d.season == 2025) & (d.winter == 1)].copy()
    t["forecast"] = np.exp(predict(d[d.season < 2025], t)) / 1e6
    deals = [{"name": r.name, "club": r.club, "buyer": r.buyer, "league": r.to_league, "date": str(r.transfer_date)[:10], "fee": round(r.fee_eur / 1e6, 2), "forecast": round(r.forecast, 2), "june": round(r.june_value_eur / 1e6, 2)} for r in t.itertuples(index=False)]
    return scoreboard(sorted(deals, key=lambda r: r["date"]), *multipliers())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="do", required=True)
    for n in ("find", "build", "rehearse"):
        sub.add_parser(n)
    s = sub.add_parser("add")
    for n, t in (("player", int), ("buyer", str), ("league", str), ("date", str), ("source", str)):
        s.add_argument(f"--{n}", type=t, required=True)
    s.add_argument("--fee", type=float, help="millions, add-ons left out")
    s.add_argument("--currency", default="EUR", choices=["EUR", "GBP", "USD"])
    s.add_argument("--note")
    a = ap.parse_args()
    if a.do == "find":
        find()
    elif a.do == "add":
        print(add(a))
    else:
        out = build() if a.do == "build" else rehearse()
        (ROOT / "results" / f"january_{'live' if a.do == 'build' else 'rehearsal'}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
        print({k: v for k, v in out.items() if k != "rows"})
