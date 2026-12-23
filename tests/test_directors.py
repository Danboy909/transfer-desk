"""Checks on the sporting director grades. Run after src/directors.py."""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
if not (ROOT / "data" / "transfers.duckdb").exists():
    pytest.skip("database not built", allow_module_level=True)
import directors as D  # noqa: E402

out = json.loads((ROOT / "results" / "directors.json").read_text())


@pytest.fixture(scope="module")
def scored():
    return D.signings()


def test_every_spell_has_a_source_and_makes_sense():
    s = D.spells()
    assert s.source.str.startswith("https://").all() and (s.to > s.start).all()
    for _, g in s.groupby("director"):      # nobody runs two clubs at once
        g = g.sort_values("start")
        assert (g.start.iloc[1:].to_numpy() >= g.to.iloc[:-1].to_numpy()).all()


def test_club_ids_match_the_names():
    c = D.con()
    names = dict(c.execute("SELECT club_id, name FROM clubs").fetchall())
    c.close()
    alias = {"PSG": "Paris", "AC Milan": "Milan", "Inter": "Inter", "Atlético Madrid": "Atlético", "Leverkusen": "Leverkusen"}
    bad = [(r.club, names[r.club_id]) for r in D.spells().itertuples() if alias.get(r.club, r.club).split()[0] not in names[r.club_id]]
    assert not bad


def test_peers_are_similar_and_from_other_clubs(scored):
    d, peers = scored
    for i in range(0, len(d), 97):
        p = d.iloc[peers[i]]
        assert (p.club_id != d.club_id[i]).all() and (p.season - d.season[i]).abs().max() <= 2 and (p.age - d.age[i]).abs().max() <= 3.5
        assert p.group.eq(d.group[i]).all() and np.log(p.cost / d.cost[i]).abs().max() <= np.log(4) + 1e-9


def test_scores_are_fair_on_average(scored):
    d, _ = scored
    assert d.score.mean() == pytest.approx(0.5, abs=0.01) and d.play.dropna().mean() == pytest.approx(0.5, abs=0.02)
    assert (d.groupby("league_id").score.mean() - 0.5).abs().max() < 0.03      # no league gets a head start


def test_one_grade_by_hand(scored):
    d, _ = scored
    x = d[(d.club_id == 31) & d.transfer_date.between("2016-11-04", "2022-06-30") & d.score.notna()]
    r = next(p for p in out["people"] if p["name"] == "Michael Edwards")
    assert r["signings"] == len(x) and r["score"] == pytest.approx(x.score.mean(), abs=0.001) and r["spent_m"] == round(x.cost.sum() / 1e6)


def test_players_who_died_are_left_out(scored):
    d, _ = scored
    gone = pd.read_csv(ROOT / "data" / "ref" / "deaths.csv")
    assert not d.merge(gone, on=["player_id", "club_id"]).shape[0]
    assert "Diogo Jota" not in json.dumps([p["worst"] for p in out["people"]])


def test_made_up_directors_average_half(scored):
    d, _ = scored
    fake = D.stretches(d, [10, 25], np.random.default_rng(1), 3000)
    assert fake.mean() == pytest.approx(0.5, abs=0.02) and 0.03 < fake.std() < 0.12


def test_what_the_site_says():
    g, c = out["group"], out["same_clubs"]
    assert len(out["people"]) == g["people"] and g["p_average"] < 0.01 and c["lo"] > 0          # better than average, together
    assert g["p_best"] > 0.1 and g["p_stretches"] > 0.1                                          # but no provable winner
    assert min(p["p_stretches_holm"] for p in out["people"]) > 0.05
    assert abs(out["persistence"]["next_three_years"]["r"]) < 0.1
