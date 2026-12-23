"""Checks on the running January scoreboard: what may be logged, how it is scored, and how moves are spotted."""
from argparse import Namespace
from datetime import date
from pathlib import Path
import json
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import live_january as J  # noqa: E402

f = pd.read_csv(ROOT / "predictions" / "january_2027.csv")
A, B = f.iloc[100], f.iloc[200]
TODAY = date(2027, 1, 20)


def deal(**k):
    return Namespace(**{"player": int(A.player_id), "buyer": "X", "league": "GB1", "fee": 10.0, "currency": "GBP", "date": "2027-01-08", "source": "https://example.com/a", "note": None, **k})


def log(path, **k):
    return J.add(deal(**k), path, rate=lambda c, on: {"GBP": 1.15, "EUR": 1.0}[c], today=TODAY)


def test_pounds_become_euros_and_the_score_adds_up(tmp_path):
    p = tmp_path / "d.csv"
    assert log(p)["fee_m"] == 11.5
    log(p, player=int(B.player_id), league="NL1", fee=float(B.fee_ned_por_bel_m), currency="EUR")
    b = J.build(p, TODAY)
    assert b["deals"] == 2 and b["model_wins"] + b["june_wins"] <= 2
    row = {r["name"]: r for r in b["rows"]}
    assert row[B["name"]]["forecast"] == B.fee_ned_por_bel_m and row[B["name"]]["closer"] == "model"
    assert row[A["name"]]["forecast"] == A.fee_premier_league_m and row[A["name"]]["model_error_pct"] == pytest.approx(100 * abs(A.fee_premier_league_m / 11.5 - 1), abs=0.1)


def test_a_deal_waits_until_its_fee_is_known(tmp_path):
    p = tmp_path / "d.csv"
    log(p, fee=None)
    b = J.build(p, TODAY)
    assert b["deals"] == 0 and b["waiting"][0]["name"] == A["name"] and b["waiting"][0]["forecast"] == A.fee_premier_league_m
    log(p, fee=12.0)
    b = J.build(p, TODAY)
    assert b["deals"] == 1 and not b["waiting"]


@pytest.mark.parametrize("bad", [{"player": -1}, {"league": "SA1"}, {"source": "a friend"}, {"date": "2026-12-20"}, {"date": "2027-01-25"}, {"fee": 0.0}, {"fee": 25_000_000.0}])
def test_bad_deals_are_refused(tmp_path, bad):
    with pytest.raises(AssertionError):
        log(tmp_path / "d.csv", **bad)
    assert not (tmp_path / "d.csv").exists()


TABLE = """{| class="wikitable"
!Date
|-
|2 January 2026
|{{flagg|cxx|WAL}} {{sortname|Brennan|Johnson|dab=footballer}}
|[[Tottenham Hotspur F.C.|Tottenham Hotspur]]
|[[Crystal Palace F.C.|Crystal Palace]]
|{{ntsh|35000000}}£35m<ref>{{cite web|title=On loan no more}}</ref>
|-
|{{Sort|Füllkrug, Niclas|{{flagicon|GER}} [[Niclas Füllkrug]]}}
|[[West Ham United F.C.|West Ham]]
|[[AC Milan|Milan]]
|Loan<ref>x</ref>
|}
== Loans ==
|-
|1 January 2026
|{{sortname|Not|Counted}}
|[[A]]
|[[B]]
|£1m
"""
LISTS = """==Bundesliga==
===Mainz 05===
'''In:'''
{{fs player|no=20|nat=GER|pos=FW|name=[[Phillip Tietz]]|other=from {{flagg|cxxlo|GER}} [[FC Augsburg|Augsburg]]}}<ref>x</ref>
{{fs player|no=|nat=GER|pos=FW|name=[[Some Loanee]]|other=on loan from [[FC Augsburg|Augsburg]]}}
{{fs player|no=|nat=GER|pos=FW|name=Free Man|other=free agent}}
'''Out:'''
{{fs player|no=|nat=GER|pos=FW|name=[[Gone Player]]|other=from [[Nowhere]]}}
==2. Bundesliga==
===Schalke 04===
'''In:'''
{{fs player|no=|nat=GER|pos=FW|name=[[Second Tier]]|other=from [[Somewhere]]}}
"""


def test_only_permanent_top_flight_arrivals_are_spotted():
    assert J.parse(TABLE, "GB1") == [{"name": "Brennan Johnson", "from": "Tottenham Hotspur", "buyer": "Crystal Palace", "fee": "£35m", "league": None}]
    assert J.parse(LISTS, "L1") == [{"name": "Phillip Tietz", "from": "Augsburg", "buyer": "Mainz 05", "fee": None, "league": "L1"}]


def test_names_match_despite_accents():
    who = pd.DataFrame({"player_id": [1, 2], "name": ["Jørgen Strand Larsen", "Adama Traoré"]})
    assert [m["ids"] for m in J.match([{"name": "Jorgen Strand Larsen"}, {"name": "Adama Traore"}, {"name": "Adama Diallo"}], who)] == [[1], [2]]


def test_published_files_agree():
    live, past = (json.loads((ROOT / "results" / f"january_{n}.json").read_text()) for n in ("live", "rehearsal"))
    now = J.build(today=date.fromisoformat(live["updated"]))
    assert now == live
    assert past["deals"] == 41 and past["model_error_pct"] < past["june_error_pct"] and past["model_wins"] + past["june_wins"] <= 41
