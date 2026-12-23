"""Extra sources that fix gaps in the main dataset. Writes four tidy files to data/raw.

  transfer_history.csv.gz    a second transfer log that includes retired players
  contract_snapshots.csv.gz  contract end dates as they stood on ~25 past dates
  ea_ratings.csv.gz          EA player ratings and contract years, one row per player and edition
  pl_squad_lists.csv.gz      official Premier League lists with homegrown marks

Downloads are cached in data/raw/cache. The raw files are not redistributed with this project.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import html
import io
import re
import time
import urllib.request
import zipfile

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
CACHE = RAW / "cache"
KAGGLE = "https://www.kaggle.com/api/v1/datasets/download/"
HISTORY = "https://media.githubusercontent.com/media/salimt/football-datasets/main/datalake/transfermarkt/transfer_history/transfer_history.csv"
# Past versions of the main dataset and the day each was published. Contract dates first appear in version 200.
SNAPSHOTS = {200: "2022-12-23", 210: "2023-01-02", 220: "2023-02-05", 230: "2023-05-16", 240: "2023-05-23", 250: "2023-08-08", 260: "2023-09-19",
             300: "2023-12-05", 330: "2024-01-05", 340: "2024-01-23", 400: "2024-04-16", 440: "2024-06-04", 450: "2024-06-29", 460: "2024-08-06",
             470: "2024-08-23", 490: "2024-10-08", 520: "2024-11-22", 540: "2024-12-20", 550: "2025-01-07", 560: "2025-01-24", 570: "2025-02-18",
             600: "2025-04-11", 610: "2026-02-14", 640: "2026-03-17", 660: "2026-05-26", 670: "2026-06-26"}
EA = {"fc24": "stefanoleone992/ea-sports-fc-24-complete-player-dataset", "fc25": "nyagami/ea-sports-fc-25-database-ratings-and-stats",
      "fc25_june": "aniss7/fifa-player-data-from-sofifa-2025-06-03", "fc26": "justdhia/ea-sports-fc-26-player-ratings"}
SQUADS = {2019: "1335777", 2022: "2786707", 2025: "4407896/202526-premier-league-squad-lists", 2026: "4706139/see-all-the-202627-premier-league-squad-lists"}


def download(url, target, tries=4):
    """Download to a temporary name first, so a broken download never looks complete."""
    partial = target.with_name(target.name + ".part")
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r, open(partial, "wb") as out:
                size = 0
                while chunk := r.read(1 << 20):
                    size += out.write(chunk)
                if r.length:   # bytes the server promised but never sent
                    raise OSError(f"{target.name} stopped after {size:,} bytes")
            partial.rename(target)
            return
        except OSError as e:
            if attempt == tries - 1:
                raise
            print(f"retrying {target.name}: {e}")
            time.sleep(2 ** (attempt + 1))


def fetch(url, name):
    f = CACHE / name
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        download(url, f)
    return f


def member(path, name=None):
    """A file inside a zip, or the file itself when it was served unzipped."""
    if not zipfile.is_zipfile(path):
        return path
    z = zipfile.ZipFile(path)
    return io.BytesIO(z.read(name or z.namelist()[0]))


def transfer_history():
    # Club names contain stray quotes, which break a normal CSV reader
    rows = []
    with open(fetch(HISTORY, "history.csv"), encoding="utf-8") as f:
        next(f)
        for line in f:
            p = line.rstrip("\n").split(",")
            if len(p) == 10:   # about one line in 100,000 has a comma inside a club name; skip those
                rows.append(p)
    d = pd.DataFrame(rows, columns=["player_id", "season_name", "transfer_date", "from_club_id", "from_club_name", "to_club_id", "to_club_name", "kind", "tm_value", "fee"])
    d["transfer_date"] = pd.to_datetime(d.transfer_date, errors="coerce")
    for c in ["player_id", "from_club_id", "to_club_id", "fee"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d.transfer_date.between("1990-01-01", "2026-07-06") & d.kind.isin(["Transfer", "Loan", "Return from loan", "Draft"])]
    d = d.dropna(subset=["player_id", "from_club_id", "to_club_id"]).astype({"player_id": int, "from_club_id": int, "to_club_id": int})
    yy = pd.to_numeric(d.season_name.str.extract(r"^(\d\d)/")[0], errors="coerce")
    by_date = d.transfer_date.dt.year - (d.transfer_date.dt.month < 7)
    d["season"] = (yy + 2000 - 100 * (yy > 50)).fillna(by_date).astype(int)
    return d.drop(columns=["season_name", "tm_value"])


def contract_snapshots():
    def one(item):
        version, day = item
        f = fetch(f"{KAGGLE}davidcariboo/player-scores/players.csv?datasetVersionNumber={version}", f"players_v{version}.bin")
        d = pd.read_csv(member(f), usecols=["player_id", "current_club_id", "contract_expiration_date"], low_memory=False).dropna()
        return d.assign(snapshot=day)
    with ThreadPoolExecutor(4) as pool:
        d = pd.concat(pool.map(one, SNAPSHOTS.items()))
    d["contract_end"] = d.contract_expiration_date.str[:10]   # the archive switches between dates and timestamps
    return d.rename(columns={"current_club_id": "club_id"})[["snapshot", "player_id", "club_id", "contract_end"]].astype({"club_id": int})


def ea_ratings():
    z = {k: fetch(KAGGLE + v, f"ea_{k}.zip") for k, v in EA.items()}
    a = pd.read_csv(member(z["fc24"], "male_players.csv"), low_memory=False, usecols=["player_id", "update_as_of", "short_name", "long_name", "dob", "club_joined_date",
        "club_contract_valid_until_year", "overall", "potential", "defending", "goalkeeping_reflexes", "goalkeeping_diving", "goalkeeping_positioning", "goalkeeping_handling", "player_positions"])
    a["gk"] = a[["goalkeeping_reflexes", "goalkeeping_diving", "goalkeeping_positioning", "goalkeeping_handling"]].mean(axis=1).where(a.player_positions.str.startswith("GK"))
    a = a.rename(columns={"player_id": "ea_id", "update_as_of": "as_of", "club_contract_valid_until_year": "contract_year"})
    b = pd.read_csv(member(z["fc25"], "male_players.csv"))
    b["ea_id"], b["as_of"] = b.url.str.extract(r"/(\d+)/?$")[0].astype(float), "2024-09-26"
    b["gk"] = b[["GK Diving", "GK Handling", "GK Positioning", "GK Reflexes"]].mean(axis=1).where(b.Position == "GK")
    b = b.rename(columns={"OVR": "overall", "DEF": "defending"})
    c = pd.read_csv(member(z["fc25_june"]), low_memory=False)
    c = c.rename(columns={"player_id": "ea_id", "version": "as_of", "name": "short_name", "full_name": "long_name", "overall_rating": "overall",
                          "club_contract_valid_until": "contract_year", "club_joined": "club_joined_date"})
    c["contract_year"] = pd.to_numeric(c.contract_year.astype(str).str.extract(r"(20\d\d)")[0], errors="coerce")
    d = pd.read_csv(member(z["fc26"], "ea_fc26_players.csv"), low_memory=False)
    d["as_of"], d["dob"] = "2026-03-18", pd.to_datetime(d.birthdate, format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")
    d["long_name"], d["short_name"] = d.firstName.fillna("") + " " + d.lastName.fillna(""), d.commonName
    d["gk"] = d[["gkDiving", "gkHandling", "gkPositioning", "gkReflexes"]].mean(axis=1).where(d.position == "GK")
    d = d.rename(columns={"id": "ea_id", "overallRating": "overall", "def": "defending"})
    cols = ["ea_id", "as_of", "short_name", "long_name", "dob", "club_joined_date", "contract_year", "overall", "potential", "defending", "gk"]
    out = pd.concat([x.reindex(columns=cols) for x in (a, b, c, d)]).dropna(subset=["ea_id", "overall"])
    out.loc[out.gk.notna(), "defending"] = float("nan")   # keepers' face stats mean something else
    return out.astype({"ea_id": int}).drop_duplicates(["ea_id", "as_of"])


def squad_lists():
    rows = []
    for season, page in SQUADS.items():
        text = html.unescape(re.sub(r"<[^>]+>", "\n", fetch(f"https://www.premierleague.com/en/news/{page}", f"squads_{season}.html").read_text(errors="ignore")))
        for part in re.split(r"25 Squad players", text)[1:]:
            for line in re.split(r"(?i)under-?\s?21|U21", part)[0].split("\n"):
                line = line.strip()
                if "," in line and len(line) < 70 and "Home grown" not in line:
                    last, first = line.replace("*", "").split(",", 1)
                    rows.append((season, last.strip(), first.strip(), "*" in line))
    return pd.DataFrame(rows, columns=["season", "last_name", "first_names", "homegrown"])


def main():
    for name, make in {"transfer_history": transfer_history, "contract_snapshots": contract_snapshots, "ea_ratings": ea_ratings, "pl_squad_lists": squad_lists}.items():
        target = RAW / f"{name}.csv.gz"
        if not target.exists():
            d = make()
            d.to_csv(target, index=False, compression={"method": "gzip", "compresslevel": 4})
            print(f"{name:<20} {len(d):>10,} rows")


if __name__ == "__main__":
    main()
