"""Build data/transfers.duckdb from the open Transfermarkt dataset.

    python src/build.py            # downloads any missing files, then builds
"""
from pathlib import Path
import os
import time
import urllib.request

import duckdb

import sources

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data"
TABLES = ["players", "clubs", "competitions", "games", "appearances", "player_valuations", "transfers"]
DB = ROOT / "data" / "transfers.duckdb"


def download() -> None:
    raw = ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for t in TABLES:
        target = raw / f"{t}.csv.gz"
        if target.exists():
            continue
        print(f"downloading {t} ...")
        partial = target.with_suffix(".part")
        req = urllib.request.Request(f"{SOURCE}/{t}.csv.gz", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r, open(partial, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        partial.rename(target)


def build() -> None:
    os.chdir(ROOT)  # the SQL uses paths relative to the project root
    tmp = DB.with_name("building.duckdb")
    tmp.unlink(missing_ok=True)
    con = duckdb.connect(str(tmp))
    for f in sorted((ROOT / "sql").glob("0*.sql")):
        t0 = time.time()
        con.execute(f.read_text())
        print(f"{f.name:<20} {time.time() - t0:5.1f}s")
    for (name,) in con.execute(
        "SELECT table_name FROM duckdb_tables() WHERE schema_name = 'main' ORDER BY 1").fetchall():
        print(f"  {name:<20} {con.execute(f'SELECT count(*) FROM {name}').fetchall()[0][0]:>10,}")
    con.close()
    tmp.replace(DB)  # only swap in a database that built completely


if __name__ == "__main__":
    download()
    sources.main()
    build()
